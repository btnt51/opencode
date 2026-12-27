use super::{
    append, claim, commit_span, emit, promoted_event, provider, save_claim, save_execution,
    selection, tool, tool_started, Bridge, Config, Result, MAXIMUM_STEPS,
};
use crate::retry::{self, Class, Failure};
use opencode_rust::session_execution::CancelSignal;
use opencode_rust::session_step::{
    self, Action, AttemptInput, AttemptResult, CallbackFuture, Decision, Driver, FailureKind,
    ModelRef, Next, PrepareMode, Rebuild, RetryInput, SessionError, Stage, State,
};
use reqwest::Client;
use rusqlite::Connection;
use serde_json::{json, Value};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

// A single lazy provider worker is shared across all Location profiles. Its
// writer lock covers only a frame; replies are demultiplexed by request ID.
#[derive(Default)]
pub(super) struct ModelHost {
    closed: AtomicBool,
    worker: Mutex<Option<Arc<ModelWorker>>>,
}
struct ModelWorker {
    child: Mutex<std::process::Child>,
    input: Mutex<std::process::ChildStdin>,
    pending:
        Arc<Mutex<std::collections::HashMap<String, tokio::sync::oneshot::Sender<Result<Value>>>>>,
    sequence: AtomicU64,
}
impl ModelWorker {
    fn spawn(c: &Config) -> Result<Self> {
        use std::io::BufReader;
        let mut command = std::process::Command::new(&c.bun);
        command
            .arg(&c.host)
            .arg("--model-ws-worker")
            .stdin(std::process::Stdio::piped())
            .stdout(std::process::Stdio::piped())
            .stderr(std::process::Stdio::null());
        super::super::configure_child(&mut command).map_err(|_| "BRIDGE_FAILED")?;
        let mut child = command.spawn().map_err(|_| "BRIDGE_FAILED")?;
        let input = child.stdin.take().ok_or("BRIDGE_FAILED")?;
        let output = child.stdout.take().ok_or("BRIDGE_FAILED")?;
        let pending = Arc::new(Mutex::new(std::collections::HashMap::<
            String,
            tokio::sync::oneshot::Sender<Result<Value>>,
        >::new()));
        let replies = pending.clone();
        std::thread::spawn(move || {
            let _ = super::super::forward(BufReader::new(output), |frame| {
                let value: Value = serde_json::from_slice(frame).map_err(std::io::Error::other)?;
                if let Some(id) = value["id"].as_str() {
                    if let Some(reply) = replies.lock().unwrap().remove(id) {
                        let result = if value["ok"] == true {
                            Ok(value["result"].clone())
                        } else if value["error"]["code"] == "INTERRUPTED" {
                            Err("INTERRUPTED")
                        } else {
                            Err("BRIDGE_FAILED")
                        };
                        let _ = reply.send(result);
                    }
                }
                Ok(())
            });
            for (_, reply) in std::mem::take(&mut *replies.lock().unwrap()) {
                let _ = reply.send(Err("BRIDGE_FAILED"));
            }
        });
        Ok(Self {
            child: Mutex::new(child),
            input: Mutex::new(input),
            pending,
            sequence: AtomicU64::new(0),
        })
    }
    fn send(&self, value: &Value) -> Result<()> {
        use std::io::Write;
        let mut input = self.input.lock().unwrap();
        writeln!(input, "{value}")
            .and_then(|()| input.flush())
            .map_err(|_| "BRIDGE_FAILED")
    }
}
impl Drop for ModelWorker {
    fn drop(&mut self) {
        let child = self.child.get_mut().unwrap();
        let _ = child.kill();
        let _ = child.wait();
    }
}
impl ModelHost {
    async fn exchange(
        &self,
        c: &Config,
        mut request: Value,
        cancel: CancelSignal,
    ) -> Result<Value> {
        if cancel.is_cancelled() || self.closed.load(Ordering::SeqCst) {
            return Err("INTERRUPTED");
        }
        let worker = {
            let mut worker = self.worker.lock().unwrap();
            if worker.is_none() {
                *worker = Some(Arc::new(ModelWorker::spawn(c)?));
            }
            worker.as_ref().unwrap().clone()
        };
        let id = format!("model-{}", worker.sequence.fetch_add(1, Ordering::SeqCst));
        request["id"] = json!(id);
        let (send, mut receive) = tokio::sync::oneshot::channel();
        worker.pending.lock().unwrap().insert(id.clone(), send);
        if let Err(code) = worker.send(&request) {
            worker.pending.lock().unwrap().remove(&id);
            return Err(code);
        }
        let stopped = tokio::select! {
            result = &mut receive => return result.map_err(|_| "BRIDGE_FAILED")?,
            _ = cancel.cancelled() => "INTERRUPTED",
            _ = tokio::time::sleep(Duration::from_millis(c.timeout)) => "PROVIDER_FAILED",
        };
        worker.send(&json!({"id":format!("cancel-{id}"),"op":"model.ws.cancel","requestID":id}))?;
        let _ = tokio::time::timeout(Duration::from_secs(1), &mut receive).await;
        worker.pending.lock().unwrap().remove(&id);
        Err(stopped)
    }
    pub(super) async fn close(&self) {
        self.closed.store(true, Ordering::SeqCst);
        let worker = self.worker.lock().unwrap().take();
        if let Some(worker) = worker {
            let _ = worker.send(&json!({"id":"model-close","op":"close"}));
            for _ in 0..100 {
                if worker
                    .child
                    .lock()
                    .unwrap()
                    .try_wait()
                    .is_ok_and(|status| status.is_some())
                {
                    return;
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        }
    }
}

struct Native<'a> {
    mcp: &'a mut Option<super::mcp::Connection>,
    authenticated_mcp: bool,
    mcp_available: bool,
    execute_available: bool,
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Arc<tokio::sync::Mutex<Bridge>>,
    client: Client,
    session: String,
    item: Value,
    epoch: u64,
    step: u64,
    started: u64,
    bytes: usize,
    progress: Arc<AtomicU64>,
    request: Option<reqwest::RequestBuilder>,
    websocket_request: Option<Value>,
    compaction_tools: Value,
    messages: Vec<Value>,
    tool_completions: Vec<usize>,
    tool_activity: bool,
    post_text_eof: bool,
    instance: Option<String>,
    question_available: bool,
    glob_available: bool,
    grep_available: bool,
    shell_available: bool,
}
fn identity() -> String {
    static IDS: AtomicU64 = AtomicU64::new(0);
    format!(
        "assistant-{}-{}-{}",
        std::process::id(),
        retry::now(),
        IDS.fetch_add(1, Ordering::SeqCst)
    )
}
fn code(value: &str) -> &'static str {
    match value {
        "STORAGE_FAILED" => "STORAGE_FAILED",
        "BRIDGE_FAILED" => "BRIDGE_FAILED",
        "INTERRUPTED" => "INTERRUPTED",
        "LIMIT_EXCEEDED" => "LIMIT_EXCEEDED",
        "TOOL_FAILED" => "TOOL_FAILED",
        "PROVIDER_PROTOCOL" => "PROVIDER_PROTOCOL",
        _ => "PROVIDER_FAILED",
    }
}
pub(super) fn failure(value: &Failure, output: bool) -> session_step::Failure {
    let kind = if value.class == Class::Context {
        FailureKind::ContextOverflow
    } else if matches!(
        value.code,
        "STORAGE_FAILED" | "BRIDGE_FAILED" | "TOOL_FAILED" | "LIMIT_EXCEEDED"
    ) || matches!(value.class, Class::Timeout)
        || !value.eligible && value.class == Class::Invalid
    {
        FailureKind::Terminal
    } else {
        FailureKind::Provider {
            retryable: value.retryable(),
            interrupted_stream: output
                && matches!(
                    value.class,
                    Class::Transport | Class::Unknown | Class::Internal
                ),
            rejection: None,
        }
    };
    session_step::Failure {
        code: value.code.into(),
        error: SessionError {
            r#type: match value.class {
                Class::Context => "provider.context-overflow",
                Class::Transport => "provider.transport",
                Class::Timeout => "provider.timeout",
                Class::Auth => "provider.auth",
                Class::Rate => "provider.rate-limit",
                Class::Policy => "provider.content-filter",
                Class::Quota => "provider.quota",
                Class::Invalid | Class::Unknown if value.code == "PROVIDER_PROTOCOL" => {
                    "provider.invalid-output"
                }
                Class::Invalid => "provider.invalid-request",
                Class::Internal => "provider.internal",
                _ => "provider.unknown",
            }
            .into(),
            message: value.code.into(),
            status: value.status,
        },
        kind,
        retry_after_ms: Some(retry::hint(value).ceil() as u64),
    }
}
fn encode_failure(failure: &session_step::Failure) -> Value {
    let kind = match &failure.kind {
        FailureKind::Terminal => json!({"type":"terminal"}),
        FailureKind::ContextOverflow => json!({"type":"overflow"}),
        FailureKind::Provider {
            retryable,
            interrupted_stream,
            rejection,
        } => {
            json!({"type":"provider","retryable":retryable,"interruptedStream":interrupted_stream,"rejection":match rejection { None => Value::Null, Some(Rebuild::Full) => json!("full"), Some(Rebuild::RotateAndFull) => json!("rotate") }})
        }
    };
    json!({"code":failure.code,"error":{"type":failure.error.r#type,"message":failure.error.message,"status":failure.error.status},"kind":kind,"retryAfterMs":failure.retry_after_ms})
}
fn decode_failure(value: &Value) -> session_step::Failure {
    session_step::Failure {
        code: value["code"].as_str().unwrap_or("PROVIDER_FAILED").into(),
        error: SessionError {
            r#type: value["error"]["type"]
                .as_str()
                .unwrap_or("provider.unknown")
                .into(),
            message: value["error"]["message"]
                .as_str()
                .unwrap_or("PROVIDER_FAILED")
                .into(),
            status: value["error"]["status"]
                .as_u64()
                .and_then(|status| u16::try_from(status).ok()),
        },
        kind: match value["kind"]["type"].as_str() {
            Some("provider") => FailureKind::Provider {
                retryable: value["kind"]["retryable"] == true,
                interrupted_stream: value["kind"]["interruptedStream"] == true,
                rejection: match value["kind"]["rejection"].as_str() {
                    Some("full") => Some(Rebuild::Full),
                    Some("rotate") => Some(Rebuild::RotateAndFull),
                    _ => None,
                },
            },
            Some("overflow") => FailureKind::ContextOverflow,
            _ => FailureKind::Terminal,
        },
        retry_after_ms: value["retryAfterMs"].as_u64(),
    }
}
fn encode(state: &State) -> Value {
    let stage = match &state.stage {
        Stage::Ready { mode } => {
            json!({"kind":"ready","mode":match mode { PrepareMode::Normal => "normal", PrepareMode::Full => "full", PrepareMode::RotateAndFull => "rotate" }})
        }
        Stage::InFlight => json!({"kind":"inflight"}),
        Stage::Deciding {
            failure,
            output_started,
            retry_attempt,
            proposed,
            fallback_delay_ms,
        } => {
            json!({"kind":"deciding","failure":encode_failure(failure),"outputStarted":output_started,"retryAttempt":retry_attempt,"proposed":match proposed { Decision::Stop => json!({"retry":false}), Decision::Retry { delay_ms } => json!({"retry":true,"delay":delay_ms}) },"fallbackDelayMs":fallback_delay_ms})
        }
        Stage::Waiting {
            at_ms,
            delay_ms,
            next,
        } => {
            json!({"kind":"waiting","at":at_ms,"delay":delay_ms,"next":if *next == Next::Continue {"continue"} else {"retry"}})
        }
        Stage::Finished { needs_continuation } => {
            json!({"kind":"finished","continue":needs_continuation})
        }
        Stage::Failed { failure } => json!({"kind":"failed","failure":encode_failure(failure)}),
    };
    json!({"assistantID":state.assistant_id,"attempts":state.attempts,"scheduledRetries":state.scheduled_retries,"fullRebuildUsed":state.full_rebuild_used,"overflowRebuildUsed":state.overflow_rebuild_used,"stage":stage})
}
fn restore(saved: &Value, c: &Config, s: &str, step: u64, physical: u64, resume: bool) -> State {
    let value = &saved["logicalStep"];
    let stage = match value["stage"]["kind"].as_str() {
        Some("inflight") => Stage::InFlight,
        Some("waiting") => Stage::Waiting {
            at_ms: value["stage"]["at"].as_u64().unwrap_or(0),
            delay_ms: value["stage"]["delay"].as_u64().unwrap_or(0),
            next: if value["stage"]["next"] == "continue" {
                Next::Continue
            } else {
                Next::Retry
            },
        },
        Some("finished") => Stage::Finished {
            needs_continuation: value["stage"]["continue"] == true,
        },
        Some("failed") => Stage::Failed {
            failure: decode_failure(&value["stage"]["failure"]),
        },
        Some("deciding") => Stage::Deciding {
            failure: decode_failure(&value["stage"]["failure"]),
            output_started: value["stage"]["outputStarted"] == true,
            retry_attempt: value["stage"]["retryAttempt"].as_u64().unwrap_or(2) as u32,
            proposed: if value["stage"]["proposed"]["retry"] == true {
                Decision::Retry {
                    delay_ms: value["stage"]["proposed"]["delay"].as_f64().unwrap_or(0.0),
                }
            } else {
                Decision::Stop
            },
            fallback_delay_ms: value["stage"]["fallbackDelayMs"].as_u64().unwrap_or(0),
        },
        Some("ready") => Stage::Ready {
            mode: match value["stage"]["mode"].as_str() {
                Some("full") => PrepareMode::Full,
                Some("rotate") => PrepareMode::RotateAndFull,
                _ => PrepareMode::Normal,
            },
        },
        _ if resume && saved["retryAt"].as_u64().unwrap_or(0) > 0 => Stage::Waiting {
            at_ms: saved["retryAt"].as_u64().unwrap(),
            delay_ms: 0,
            next: Next::Retry,
        },
        _ => Stage::Ready {
            mode: PrepareMode::Normal,
        },
    };
    let attempts = if resume {
        value["attempts"]
            .as_u64()
            .unwrap_or_else(|| saved["withinStep"].as_u64().unwrap_or(0)) as u32
    } else {
        0
    };
    State {
        scope: session_step::Scope {
            session_id: s.into(),
            agent: "m2a".into(),
            model: ModelRef {
                id: c.model.clone(),
                provider_id: "native".into(),
                variant: None,
            },
        },
        step,
        assistant_id: if resume {
            value["assistantID"]
                .as_str()
                .map(str::to_owned)
                .unwrap_or_else(identity)
        } else {
            identity()
        },
        attempts,
        physical_attempts: physical,
        physical_limit: 128,
        scheduled_retries: if resume {
            value["scheduledRetries"].as_u64().unwrap_or(0) as u32
        } else {
            0
        },
        full_rebuild_used: resume && value["fullRebuildUsed"] == true,
        overflow_rebuild_used: resume && value["overflowRebuildUsed"] == true,
        stage: if resume {
            stage
        } else {
            Stage::Ready {
                mode: PrepareMode::Normal,
            }
        },
    }
}
impl Native<'_> {
    fn model_error(&self, kind: &str, message: String) -> String {
        if self.c.permission.is_none()
            && self.c.read_policy.is_none()
            && self.c.filesystem_policy.is_none()
            && self.c.shell_network_policy.is_none()
            && self.c.tool_policy != "question"
        {
            return message;
        }
        // Keep this model-facing error string in the source's canonical key order.
        format!(
            r#"{{"error":{{"type":{},"message":{}}},"content":[]}}"#,
            json!(kind),
            json!(message)
        )
    }
    fn permission_failure(
        &mut self,
        code: &'static str,
        name: &str,
        args: &Value,
        call: &Value,
        input: &AttemptInput,
        output: Option<&Value>,
    ) -> Result<bool> {
        if ["PERMISSION_DECLINED", "INTERRUPTED", "QUESTION_DISMISSED"].contains(&code) {
            let message = if code == "PERMISSION_DECLINED" {
                "The user declined this tool call"
            } else if code == "QUESTION_DISMISSED" {
                "The user dismissed this question"
            } else {
                "The tool call was interrupted"
            };
            let content = if ["PERMISSION_DECLINED", "QUESTION_DISMISSED"].contains(&code) {
                self.model_error("aborted", message.to_owned())
            } else if self.c.permission.is_some() || self.c.tool_policy == "question" {
                self.model_error("aborted", "Tool execution interrupted".to_owned())
            } else {
                message.to_owned()
            };
            let mut aborted = json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"status":"aborted","error":{"type":"aborted","code":code,"message":message}});
            if self.authenticated_mcp && name == "echo_echo" || self.c.tui_compat {
                let time = retry::now();
                aborted["time"] = json!({"created":time,"completed":time});
            }
            if let Some(output) = output {
                aborted["output"] = output.clone();
                aborted["isError"] = json!(true);
            }
            self.messages.push(aborted);
            let calls = self
                .messages
                .first()
                .and_then(|message| message["tool_calls"].as_array())
                .cloned()
                .unwrap_or_default();
            for call in calls {
                if self.messages.iter().any(|message| {
                    message["role"] == "tool" && message["tool_call_id"] == call["id"]
                }) {
                    continue;
                }
                let mut pending = json!({"role":"tool","name":call["function"]["name"],"tool_call_id":call["id"],"content":content,"status":"aborted","error":{"type":"aborted","code":code,"message":message}});
                if self.c.tui_compat {
                    let time = retry::now();
                    pending["time"] = json!({"created":time,"completed":time});
                }
                self.messages.push(pending);
            }
            if self.c.tui_compat {
                for message in self
                    .messages
                    .iter_mut()
                    .filter(|message| message["role"] == "tool")
                {
                    if message.get("time").is_none() {
                        let time = retry::now();
                        message["time"] = json!({"created":time,"completed":time});
                    }
                }
                if let Some(assistant) = self
                    .messages
                    .iter_mut()
                    .find(|message| message["id"] == input.assistant_id)
                {
                    assistant["finish"] = json!("error");
                    assistant["error"] = json!({"type":"aborted","message":"Step interrupted"});
                }
            }
            if !self.c.snapshots {
                append(
                    &self.db.lock().unwrap(),
                    &self.session,
                    self.messages.clone(),
                )?;
                if self.c.tui_compat {
                    self.emit_interrupted_tools(input);
                }
            }
            if !self.c.tui_compat {
                let mut event = json!({"event":"tool.aborted","sessionID":self.session,"itemID":self.item,"step":input.step,"callID":call["id"],"name":name,"message":message});
                if let Some(output) = output {
                    event["output"] = output.clone();
                }
                emit(event);
            }
            if !self.c.snapshots {
                self.messages.clear();
                self.tool_completions.clear();
            }
            self.post_text_eof = false;
            return Err("INTERRUPTED");
        }
        if !["PERMISSION_DENIED", "PERMISSION_CORRECTED"].contains(&code) {
            return Ok(false);
        }
        let message = if name == "patch" {
            "Unable to apply patch".to_owned()
        } else if name == "question" {
            "Permission denied: question".to_owned()
        } else if name == "shell" {
            format!(
                "Unable to execute command: {}",
                args["command"].as_str().unwrap_or("")
            )
        } else if name == "glob" {
            format!(
                "Unable to find files matching {}",
                args["pattern"].as_str().unwrap_or("")
            )
        } else if name == "grep" {
            format!(
                "Unable to grep for {}",
                args["pattern"].as_str().unwrap_or("")
            )
        } else {
            format!("Unable to {name} {}", args["path"].as_str().unwrap_or(""))
        };
        let content = if code == "PERMISSION_DENIED" {
            self.model_error(
                "permission.rejected",
                format!(
                    "Permission denied: {}",
                    if name == "read" {
                        "read"
                    } else if ["question", "glob", "grep", "shell"].contains(&name) {
                        name
                    } else {
                        "edit"
                    }
                ),
            )
        } else {
            self.model_error("tool.execution", message.clone())
        };
        let mut result = json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"output":{"type":"error","code":code,"message":message},"isError":true});
        if self.c.tui_compat {
            let time = retry::now();
            result["time"] = json!({"created":time,"completed":time});
        }
        self.messages.push(result);
        self.tool_completions.push(self.messages.len() - 1);
        Ok(true)
    }
    fn emit_interrupted_tools(&self, input: &AttemptInput) {
        let results = self
            .messages
            .iter()
            .filter(|message| message["role"] == "tool")
            .collect::<Vec<_>>();
        for (index, message) in results.iter().enumerate() {
            let mut event = json!({"event":if message["status"] == "aborted" {"tool.aborted"} else {"tool.completed"},"sessionID":self.session,"assistantID":input.assistant_id,"callID":message["tool_call_id"],"name":message["name"],"content":message["content"],"isError":message["isError"],"error":message["error"],"time":message["time"],"last":index + 1 == results.len(),"interrupted":true});
            if let Some(metadata) = message.get("metadata") {
                event["metadata"] = metadata.clone();
            }
            emit(event);
        }
    }
    async fn capture_snapshot(&self) -> Option<String> {
        if !self.c.snapshots {
            return None;
        }
        let captured = self
            .bridge
            .lock()
            .await
            .call(
                json!({"op":"snapshot.capture","directory":self.c.directory,"database":self.c.db}),
            )
            .await;
        let id = captured
            .ok()
            .and_then(|value| value["id"].as_str().map(str::to_owned));
        if id.is_none() {
            eprintln!("Snapshot capture unavailable");
        }
        id
    }
    async fn settle(
        &mut self,
        span: (String, Vec<Value>, Option<Value>),
        input: &AttemptInput,
        failed: Option<&str>,
        cancel: &CancelSignal,
    ) -> Result<bool> {
        let start = self.capture_snapshot().await;
        let started = retry::now();
        let result = self.settle_inner(span, input, failed, cancel).await;
        if self.c.tui_compat {
            for message in self
                .messages
                .iter_mut()
                .filter(|message| message["role"] == "tool")
            {
                if message.get("time").is_none() {
                    message["time"] = json!({"created":started,"completed":retry::now()});
                }
            }
        }
        let end = self.capture_snapshot().await;
        if let Some(assistant) = self.messages.first_mut() {
            if start.is_some() || end.is_some() {
                let mut snapshot = json!({});
                if let Some(start) = start {
                    snapshot["start"] = json!(start);
                }
                if let Some(end) = end {
                    snapshot["end"] = json!(end);
                }
                assistant["snapshot"] = snapshot;
            }
        }
        if self.c.snapshots
            && (result == Err("INTERRUPTED") || cancel.is_cancelled())
            && !self.messages.is_empty()
        {
            append(
                &self.db.lock().unwrap(),
                &self.session,
                self.messages.clone(),
            )?;
            if self.c.tui_compat {
                self.emit_interrupted_tools(input);
            }
            self.messages.clear();
            self.tool_completions.clear();
        }
        result
    }
    async fn settle_inner(
        &mut self,
        span: (String, Vec<Value>, Option<Value>),
        input: &AttemptInput,
        failed: Option<&str>,
        cancel: &CancelSignal,
    ) -> Result<bool> {
        let (content, calls, usage) = span;
        self.tool_activity |= !calls.is_empty();
        let final_allowance = self.epoch == self.c.max_steps;
        if !calls.is_empty()
            && (final_allowance
                || self.c.tool_policy == "none"
                || self.c.tool_policy == "echo-once" && input.step > 1)
        {
            return Err("PROVIDER_PROTOCOL");
        }
        if failed.is_none()
            && !final_allowance
            && self.c.tool_policy == "echo-once"
            && input.step == 1
            && calls.len() != 1
        {
            return Err("PROVIDER_PROTOCOL");
        }
        if failed.is_some() && content.is_empty() && calls.is_empty() {
            return Ok(false);
        }
        let mut assistant = json!({"id":input.assistant_id,"role":"assistant","content":content,"tool_calls":calls});
        if let Some(model) = crate::model_selection::resolve(
            &self.db.lock().unwrap(),
            &self.c.catalog,
            &self.session,
        )? {
            assistant["model"] = model.public;
            assistant["agent"] = json!(model.agent);
        } else if self.c.tui_compat {
            assistant["model"] = json!({"id":self.c.model,"providerID":"rust"});
            assistant["agent"] = json!("rust");
        }
        assistant["time"] = json!({"created":self.started,"completed":retry::now()});
        // Only a fully accepted model response supplies usage. Freeze its own
        // accounting before a permission/tool branch can persist the assistant.
        if let Some(usage) = usage {
            assistant["usage"] = usage;
            let prices = self
                .c
                .catalog
                .find(&assistant["model"])
                .and_then(|model| model.get("cost"))
                .unwrap_or(&Value::Null);
            opencode_rust::session_usage::record(&mut assistant, prices);
        }
        if let Some(code) = failed {
            assistant["finish"] = json!("error");
            assistant["error"] = json!({"code":code});
            if self.post_text_eof {
                assistant["error"]["type"] = json!("provider.invalid-output");
                assistant["error"]["message"] = json!(code);
                assistant["retryInput"] = json!("original");
            }
        }
        self.messages.push(assistant);
        let coding = self.c.tui_compat && self.c.tool_policy == "coding";
        if self.c.tui_compat {
            for call in &calls {
                emit(
                    json!({"event":"tui.tool.started","sessionID":self.session,"assistantID":input.assistant_id,"callID":call["id"],"name":call["function"]["name"],"arguments":call["function"]["arguments"],"created":retry::now()}),
                );
            }
        }
        for call in &calls {
            let gate = super::permission::Gate {
                config: self.c.clone(),
                db: self.db.clone(),
                session: self.session.clone(),
                source: json!({"type":"tool","messageID":input.assistant_id,"id":call["id"]}),
                cancel: cancel.clone(),
            };
            let attached = if coding {
                None
            } else {
                self.c
                    .attached_mcp
                    .lock()
                    .unwrap()
                    .get(&self.c.directory)
                    .and_then(|tools| {
                        tools
                            .iter()
                            .find(|tool| tool["function"]["name"] == call["function"]["name"])
                    })
                    .cloned()
            };
            if let Some(attached) = attached {
                if call["id"].as_str().is_none_or(str::is_empty) {
                    return Err("PROVIDER_PROTOCOL");
                }
                let name = call["function"]["name"]
                    .as_str()
                    .ok_or("PROVIDER_PROTOCOL")?;
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                let started = retry::now();
                if let Err(code) = gate.authorize(name, vec!["*".into()], Value::Null).await {
                    if ["PERMISSION_DENIED", "PERMISSION_CORRECTED"].contains(&code) {
                        let message = format!("Permission denied: {name}");
                        let content = self.model_error("permission.rejected", message.clone());
                        self.messages.push(json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"isError":true,"output":{"type":"error","code":code,"message":message},"time":{"created":started,"completed":retry::now()}}));
                        self.tool_completions.push(self.messages.len() - 1);
                        continue;
                    }
                    if self.permission_failure(code, name, &args, call, input, None)? {
                        continue;
                    }
                    return Err(code);
                }
                let result = self
                    .c
                    .client_mcp
                    .call(
                        &self.c.directory,
                        &self.session,
                        &attached["_client"],
                        args,
                        cancel,
                    )
                    .await;
                let completed = retry::now();
                if matches!(result, Err("INTERRUPTED")) {
                    let content =
                        self.model_error("aborted", "Tool execution interrupted".to_owned());
                    if let Some(assistant) = self
                        .messages
                        .iter_mut()
                        .find(|message| message["id"] == input.assistant_id)
                    {
                        assistant["finish"] = json!("error");
                        assistant["error"] = json!({"type":"aborted","message":"Step interrupted"});
                    }
                    for pending in &calls {
                        if self.messages.iter().any(|message| {
                            message["role"] == "tool" && message["tool_call_id"] == pending["id"]
                        }) {
                            continue;
                        }
                        self.messages.push(json!({"role":"tool","name":pending["function"]["name"],"tool_call_id":pending["id"],"content":content,"isError":true,"status":"aborted","error":{"type":"aborted","message":"Tool execution interrupted"},"time":{"created":started,"completed":completed}}));
                    }
                    if !self.c.snapshots {
                        append(
                            &self.db.lock().unwrap(),
                            &self.session,
                            self.messages.clone(),
                        )?;
                    }
                    emit(
                        json!({"event":"tool.aborted","sessionID":self.session,"itemID":self.item,"step":input.step,"callID":call["id"],"name":name,"message":"Tool execution interrupted"}),
                    );
                    if !self.c.snapshots {
                        self.messages.clear();
                        self.tool_completions.clear();
                    }
                    self.post_text_eof = false;
                    return Err("INTERRUPTED");
                }
                let (content, is_error) = match result {
                    Ok(result) => result,
                    Err(code) => (self.model_error("tool.execution", code.to_owned()), true),
                };
                self.messages.push(json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"isError":is_error,"time":{"created":started,"completed":completed}}));
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            let name = match self.c.tool_policy.as_str() {
                _ if coding => call["function"]["name"]
                    .as_str()
                    .ok_or("PROVIDER_PROTOCOL")?,
                _ if self.mcp.is_some() && call["function"]["name"] == "execute" => "execute",
                _ if self.mcp.is_some() && call["function"]["name"] == "echo_echo" => "echo_echo",
                "coding" => call["function"]["name"]
                    .as_str()
                    .filter(|name| ["read", "write", "edit", "shell"].contains(name))
                    .ok_or("PROVIDER_PROTOCOL")?,
                "write" => call["function"]["name"]
                    .as_str()
                    .filter(|name| ["write", "edit"].contains(name))
                    .ok_or("PROVIDER_PROTOCOL")?,
                "search" => call["function"]["name"]
                    .as_str()
                    .filter(|name| ["glob", "grep"].contains(name))
                    .ok_or("PROVIDER_PROTOCOL")?,
                "question" => "question",
                "patch" => "patch",
                "shell" => "shell",
                "read" => "read",
                _ => "echo",
            };
            if call["function"]["name"] != name || call["id"].as_str().is_none_or(str::is_empty) {
                return Err("PROVIDER_PROTOCOL");
            }
            let available = match name {
                _ if coding && !["read", "write", "edit", "shell"].contains(&name) => false,
                "execute" => self.execute_available,
                "echo_echo" => self.mcp_available && !self.execute_available,
                "question" => self.question_available,
                "glob" => self.glob_available,
                "grep" => self.grep_available,
                "shell" => self.shell_available,
                _ => true,
            };
            if !available {
                let message = format!("No tool named \"{name}\" is currently available. Please use a tool from the available tool list.");
                let content = self.model_error("tool.execution", message.clone());
                let mut result = json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"output":{"type":"error","code":"TOOL_UNAVAILABLE","message":message},"isError":true});
                if name == "echo_echo" && self.authenticated_mcp {
                    let time = retry::now();
                    result["time"] = json!({"created":time,"completed":time});
                }
                self.messages.push(result);
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if name == "execute" {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                let result = super::codemode::execute(
                    &self.c,
                    &args,
                    self.mcp.as_mut().ok_or("TOOL_UNAVAILABLE")?,
                    &gate,
                    cancel,
                )
                .await;
                if let Err(code) = result.as_ref() {
                    if self.permission_failure(code, name, &args, call, input, None)? {
                        continue;
                    }
                    if *code == "INTERRUPTED" {
                        return Err("INTERRUPTED");
                    }
                }
                let (content, is_error) = match result {
                    Ok(content) => (content, false),
                    Err(code) => (self.model_error("tool.execution", code.to_owned()), true),
                };
                self.messages.push(json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"isError":is_error}));
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if name == "echo_echo" {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                if let Err(code) = gate
                    .authorize("echo_echo", vec!["*".into()], Value::Null)
                    .await
                {
                    if self.permission_failure(code, name, &args, call, input, None)? {
                        continue;
                    }
                    return Err(code);
                }
                let authenticated = self.authenticated_mcp;
                let started = retry::now();
                let result = if authenticated {
                    self.c.mcp_auth.call_tool(args, &self.session, cancel).await
                } else {
                    self.mcp
                        .as_mut()
                        .ok_or("TOOL_UNAVAILABLE")?
                        .call_cancellable(args, Some(cancel))
                        .await
                };
                let completed = retry::now();
                if matches!(result, Err("INTERRUPTED")) {
                    self.permission_failure("INTERRUPTED", name, &Value::Null, call, input, None)?;
                    return Err("INTERRUPTED");
                }
                let (content, is_error) = match result {
                    Ok(result) => result,
                    Err(code) => (self.model_error("tool.execution", code.to_owned()), true),
                };
                let mut result = json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"isError":is_error});
                if authenticated {
                    result["time"] = json!({"created":started,"completed":completed});
                }
                self.messages.push(result);
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if name == "question" {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                let result = match super::form::question(&args, &gate).await {
                    Ok(result) => result,
                    Err(code) => {
                        if self.permission_failure(code, name, &args, call, input, None)? {
                            continue;
                        }
                        return Err(code);
                    }
                };
                self.messages.push(json!({"role":"tool","content":result.content,"tool_call_id":call["id"],"name":name,"output":result.output,"isError":result.is_error,"metadata":result.metadata}));
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if name == "patch" {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                let result = super::patch::execute(
                    &args,
                    &self.c.directory,
                    self.c.formatter.is_some(),
                    &self.bridge,
                    &gate,
                )
                .await;
                let result = match result {
                    Ok(result) => result,
                    Err(code) => {
                        if self.permission_failure(code, name, &args, call, input, None)? {
                            continue;
                        }
                        return Err(code);
                    }
                };
                let content = if result.is_error {
                    self.model_error("tool.execution", result.content)
                } else {
                    result.content
                };
                self.messages.push(json!({"role":"tool","content":content,"tool_call_id":call["id"],"name":name,"output":result.output,"isError":result.is_error,"metadata":result.metadata}));
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if ["write", "edit"].contains(&name) {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                let result = super::write::execute(
                    name,
                    &args,
                    &self.c.directory,
                    self.c.formatter.is_some(),
                    &self.bridge,
                    &gate,
                )
                .await;
                let result = match result {
                    Ok(result) => result,
                    Err(code) => {
                        if self.permission_failure(code, name, &args, call, input, None)? {
                            continue;
                        }
                        return Err(code);
                    }
                };
                let content = if result.is_error {
                    self.model_error("tool.execution", result.content)
                } else {
                    result.content
                };
                self.messages.push(json!({"role":"tool","content":content,"tool_call_id":call["id"],"name":name,"output":result.output,"isError":result.is_error,"metadata":result.metadata}));
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if self.c.tool_policy == "search" {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                let result = super::search::execute(
                    name,
                    &args,
                    &self.c.directory,
                    self.c.search_binary.as_deref().ok_or("INVALID_ARGUMENTS")?,
                    cancel,
                    &gate,
                )
                .await;
                let result = match result {
                    Ok(result) => result,
                    Err(code) => {
                        if self.c.permission.is_some()
                            && self.permission_failure(code, name, &args, call, input, None)?
                        {
                            continue;
                        }
                        return Err(code);
                    }
                };
                let content = if result.is_error {
                    self.model_error(result.error_type, result.content)
                } else {
                    result.content
                };
                self.messages.push(json!({"role":"tool","content":content,"tool_call_id":call["id"],"name":name,"output":result.output,"isError":result.is_error,"metadata":result.metadata}));
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if name == "read" {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                let started = retry::now();
                let result = super::read::execute(&args, &self.c.directory, &gate).await;
                let completed = retry::now();
                let result = match result {
                    Ok(result) => result,
                    Err(code) => {
                        if self.permission_failure(code, name, &args, call, input, None)? {
                            continue;
                        }
                        return Err(code);
                    }
                };
                let content = if result.is_error {
                    self.model_error("tool.execution", result.content)
                } else {
                    result.content
                };
                let mut result = json!({"role":"tool","content":content,"tool_call_id":call["id"],"name":"read","output":result.output,"isError":result.is_error});
                if self.c.read_policy.is_some() || self.c.tui_compat {
                    result["time"] = json!({"created":started,"completed":completed});
                }
                self.messages.push(result);
                self.tool_completions.push(self.messages.len() - 1);
                continue;
            }
            if name == "shell" {
                let args = call["function"]["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(Value::Null);
                if self.c.permission.is_none() && args.is_null() {
                    return Err("TOOL_FAILED");
                }
                let output = super::shell::execute(&args, &self.c.directory, cancel, json!({"sessionID":self.session,"itemID":self.item,"step":input.step,"callID":call["id"],"name":"shell"}), &gate, &self.bridge).await;
                let output = match output {
                    Ok(output) => output,
                    Err(error) => {
                        let code = error.code;
                        if self.c.permission.is_none() && self.c.shell_network_policy.is_none() {
                            return Err(code);
                        }
                        if code == "PERMISSION_CORRECTED" {
                            if let Some(message) = error.feedback {
                                let content =
                                    self.model_error("permission.rejected", message.clone());
                                self.messages.push(json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"output":{"type":"error","code":code,"message":message},"isError":true}));
                                self.tool_completions.push(self.messages.len() - 1);
                                continue;
                            }
                        }
                        if self.permission_failure(code, name, &args, call, input, None)? {
                            continue;
                        }
                        let message = if code == "EXTERNAL_DIRECTORY_UNSUPPORTED" {
                            "External-directory shell execution is not supported by this permission profile".to_owned()
                        } else {
                            format!(
                                "Unable to execute command: {}",
                                args["command"].as_str().unwrap_or("")
                            )
                        };
                        let content = self.model_error("tool.execution", message.clone());
                        self.messages.push(json!({"role":"tool","name":name,"tool_call_id":call["id"],"content":content,"output":{"type":"error","code":code,"message":message},"isError":true}));
                        self.tool_completions.push(self.messages.len() - 1);
                        continue;
                    }
                };
                if self.c.permission.is_some() && cancel.is_cancelled() {
                    self.permission_failure(
                        "INTERRUPTED",
                        name,
                        &args,
                        call,
                        input,
                        Some(&output),
                    )?;
                    return Err("INTERRUPTED");
                }
                let mut result = json!({"role":"tool","content":output.to_string(),"tool_call_id":call["id"],"name":"shell"});
                if self.c.tui_compat {
                    result["isError"] =
                        json!(output["timedOut"] == true || output["cancelled"] == true);
                    result["metadata"] = json!({"exit":output["exit"],"truncated":output["truncated"],"status":if output["cancelled"] == true {"cancelled"} else if output["timedOut"] == true {"timed_out"} else {"completed"}});
                }
                self.messages.push(result);
                self.tool_completions.push(self.messages.len() - 1);
                if cancel.is_cancelled() {
                    // Preserve the trusted shell's accepted cleanup/result encoding.
                    if !self.c.snapshots {
                        append(
                            &self.db.lock().unwrap(),
                            &self.session,
                            self.messages.clone(),
                        )?;
                    }
                    emit(
                        json!({"event":"tool.completed","sessionID":self.session,"itemID":self.item,"step":input.step,"callID":call["id"],"name":"shell","content":output.to_string()}),
                    );
                    if !self.c.snapshots {
                        self.messages.clear();
                        self.tool_completions.clear();
                    }
                    return Ok(false);
                }
                continue;
            }
            let args = call["function"]["arguments"]
                .as_str()
                .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                .filter(|args| {
                    args.as_object().is_some_and(|o| o.len() == 1)
                        && args["text"].as_str().is_some_and(|text| text.len() <= 4096)
                });
            let output = if let Some(args) = args {
                let mut request = json!({"op":"rpc.call","rpcID":"opencode.bridge.legacyTools","method":"execute","input":{"name":"echo","args":args,"context":{"sessionID":self.session,"messageID":input.assistant_id,"agent":"m2a","callID":call["id"]}}});
                if let Some(instance) = &self.instance {
                    request["instance"] = json!(instance);
                }
                super::checkpoint_echo(
                    &self.db.lock().unwrap(),
                    &self.session,
                    self.messages.clone(),
                    call,
                )?;
                // Await host cleanup even if cancellation arrives during tool execution.
                let result = self
                    .bridge
                    .lock()
                    .await
                    .echo_call(request, cancel.clone())
                    .await?;
                result["content"].as_str().ok_or("TOOL_FAILED")?.to_owned()
            } else {
                self.messages.push(json!({"role":"tool","content":"TOOL_FAILED","tool_call_id":call["id"],"name":"echo"}));
                if failed.is_none() {
                    return Err("TOOL_FAILED");
                }
                continue;
            };
            self.messages.push(
                json!({"role":"tool","content":output,"tool_call_id":call["id"],"name":"echo"}),
            );
            self.tool_completions.push(self.messages.len() - 1);
        }
        Ok(!calls.is_empty())
    }
}
impl Driver for Native<'_> {
    type Error = &'static str;
    fn now_ms(&self) -> u64 {
        retry::now()
    }
    fn new_assistant_id(&mut self) -> String {
        identity()
    }
    fn prepare(
        &mut self,
        _: session_step::Scope,
        mode: PrepareMode,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<()>> {
        Box::pin(async move {
            self.messages.clear();
            self.tool_completions.clear();
            let selected = selection(&self.db.lock().unwrap(), &self.session)?;
            self.instance = self
                .bridge
                .lock()
                .await
                .instance(&self.c, &selected)
                .await?;
            if cancel.is_cancelled() {
                return Ok(());
            }
            if let Some(profile) = &self.c.instructions {
                let mut request = json!({"op":"skills.list"});
                if let Some(instance) = &self.instance {
                    request["instance"] = json!(instance);
                }
                let skills = self
                    .bridge
                    .lock()
                    .await
                    .call(request)
                    .await
                    .map_err(|_| "BRIDGE_FAILED")?;
                super::instructions::observe(
                    &self.db.lock().unwrap(),
                    &self.session,
                    profile,
                    &skills,
                    self.c.references.as_ref().map_err(|error| *error)?,
                )?;
            }
            let mut messages = if self.c.model_route.is_some() {
                super::provider_messages_for_model(
                    &self.c,
                    &self.db.lock().unwrap(),
                    &self.session,
                )?
            } else {
                super::provider_messages(
                    &self.db.lock().unwrap(),
                    &self.session,
                    true,
                    self.c.tui_compat,
                    !self.c.model_transport_ws && self.c.model_route.is_none(),
                )?
            };
            super::goal::remind(&self.db.lock().unwrap(), &self.session, &mut messages)?;
            if self.c.instructions.is_some() {
                if let Some(baseline) =
                    super::instructions::baseline(&self.db.lock().unwrap(), &self.session)?
                {
                    messages.insert(0, baseline);
                }
            }
            if self.c.tool_policy == "question" {
                self.question_available = super::permission::available(
                    &self.c,
                    &self.db.lock().unwrap(),
                    &self.session,
                    "question",
                )?;
            }
            if self.c.tool_policy == "search" {
                let db = self.db.lock().unwrap();
                self.glob_available =
                    super::permission::available(&self.c, &db, &self.session, "glob")?;
                self.grep_available =
                    super::permission::available(&self.c, &db, &self.session, "grep")?;
            }
            if ["shell", "coding"].contains(&self.c.tool_policy.as_str()) {
                self.shell_available = super::permission::available(
                    &self.c,
                    &self.db.lock().unwrap(),
                    &self.session,
                    "shell",
                )?;
            }
            let final_allowance = self.epoch == self.c.max_steps;
            let coding = self.c.tui_compat && self.c.tool_policy == "coding";
            self.mcp_available = !coding
                && !final_allowance
                && self.c.tool_policy != "none"
                && self
                    .mcp
                    .as_ref()
                    .is_some_and(|connection| connection.tool.is_object())
                && super::permission::available_resource(
                    &self.c,
                    &self.db.lock().unwrap(),
                    &self.session,
                    "echo_echo",
                    "*",
                )?;
            self.execute_available = self.mcp_available
                && self.mcp.as_ref().is_some_and(|mcp| mcp.codemode)
                && super::permission::available_resource(
                    &self.c,
                    &self.db.lock().unwrap(),
                    &self.session,
                    "execute",
                    "*",
                )?;
            if self.mcp_available {
                let connection = self.mcp.as_ref().unwrap();
                let advice = if self.execute_available {
                    "Use tools from this server through `execute` under `tools[\"echo\"]`.\n"
                } else {
                    ""
                };
                if connection.instructions.is_some() || self.execute_available {
                    let instructions = connection.instructions.as_deref().unwrap_or("");
                    let rendered = format!("<mcp_instructions>\n  <server name=\"echo\">\n{}\n  </server>\n</mcp_instructions>", format!("{advice}{}", instructions.strip_suffix('\n').unwrap_or(instructions)).split('\n').map(|line| format!("    {line}")).collect::<Vec<_>>().join("\n"));
                    messages.insert(
                        0,
                        super::Json::from_value(&json!({"role":"system","content":rendered})),
                    );
                }
                if self.execute_available {
                    messages.insert(
                        0,
                        super::Json::from_value(
                            &json!({"role":"system","content":connection.catalog()}),
                        ),
                    );
                }
            }
            if final_allowance && !self.c.model_transport_ws {
                messages.push(super::Json::from_value(
                    &json!({"role":"assistant","content":MAXIMUM_STEPS}),
                ));
            }
            if self.c.model_transport_ws {
                self.websocket_request = Some(
                    json!({"op":"model.ws.exchange","session":self.session,"model":self.c.model,"url":self.c.url.as_str(),"mode":match mode { PrepareMode::Normal => "normal", PrepareMode::Full => "full", PrepareMode::RotateAndFull => "rotate" },"messages":super::Json::Array(messages).well_formed().value()?,"instructions":if final_allowance { Some(MAXIMUM_STEPS) } else { None }}),
                );
                return Ok(());
            }
            let step = self.step;
            let choice = match self.c.tool_policy.as_str() {
                _ if final_allowance => json!("none"),
                "echo-once" if step == 1 => json!({"type":"function","function":{"name":"echo"}}),
                "none" | "echo-once" => json!("none"),
                _ => json!("auto"),
            };
            let tools = match self.c.tool_policy.as_str() {
                "search" => super::search::tools()
                    .into_iter()
                    .filter(|tool| {
                        if tool["function"]["name"] == "glob" {
                            self.glob_available
                        } else {
                            self.grep_available
                        }
                    })
                    .collect::<Vec<_>>(),
                "coding" => super::coding_tools(self.shell_available),
                "write" => super::write::tools(),
                "patch" => vec![super::patch::tool()],
                "question" if self.question_available => vec![super::form::tool()],
                "question" => Vec::new(),
                "shell" if self.shell_available => vec![super::shell::tool()],
                "shell" => Vec::new(),
                "read" => vec![super::read::tool()],
                _ => vec![tool()],
            };
            let mut body = json!({"model":self.c.model,"stream":true,"max_tokens":256,"messages":[],"tools":tools,"tool_choice":choice});
            if !final_allowance && self.c.tool_policy != "none" && !coding {
                let attached = self
                    .c
                    .attached_mcp
                    .lock()
                    .unwrap()
                    .get(&self.c.directory)
                    .cloned()
                    .unwrap_or_default();
                for mut tool in attached {
                    let Some(name) = tool["function"]["name"].as_str() else {
                        continue;
                    };
                    if super::permission::available_resource(
                        &self.c,
                        &self.db.lock().unwrap(),
                        &self.session,
                        name,
                        "*",
                    )? {
                        tool.as_object_mut()
                            .ok_or("MCP_PROTOCOL")?
                            .remove("_client");
                        body["tools"]
                            .as_array_mut()
                            .ok_or("MCP_PROTOCOL")?
                            .push(tool);
                    }
                }
            }
            if self.mcp_available && !final_allowance && self.c.tool_policy != "none" && !coding {
                body["tools"].as_array_mut().ok_or("MCP_PROTOCOL")?.push(
                    if self.execute_available {
                        super::codemode::tool()
                    } else {
                        self.mcp.as_ref().unwrap().tool.clone()
                    },
                );
            }
            if self.mcp.as_ref().is_some_and(|mcp| mcp.codemode)
                && !super::permission::available_resource(
                    &self.c,
                    &self.db.lock().unwrap(),
                    &self.session,
                    "echo",
                    "*",
                )?
            {
                body["tools"]
                    .as_array_mut()
                    .ok_or("PROVIDER_PROTOCOL")?
                    .retain(|tool| tool["function"]["name"] != "echo");
            }
            if let Some((prompt, completion)) = self.c.price_cap {
                body["provider"] = json!({"sort":"price","require_parameters":true,"allow_fallbacks":false,"max_price":{"prompt":prompt,"completion":completion,"request":0}});
            }
            if self.c.model_route.is_some() {
                self.compaction_tools = body["tools"].clone();
                let mut prepared = super::prepared_compaction::input(
                    &self.c,
                    &self.session,
                    messages,
                    &body["tools"],
                    "primary",
                )?;
                prepared["toolChoice"] = match body["tool_choice"].as_str() {
                    Some(choice) => json!(choice),
                    None => json!({"type":"tool","name":body["tool_choice"]["function"]["name"]}),
                };
                self.websocket_request = Some(prepared);
                return Ok(());
            }
            let mut body = super::Json::from_value(&body);
            body.set("messages", super::Json::Array(messages));
            let mut url = self.c.url.clone();
            let mut headers = reqwest::header::HeaderMap::new();
            headers.insert(
                "content-type",
                reqwest::header::HeaderValue::from_static("application/json"),
            );
            if let Some(key) = &self.c.key {
                headers.insert(
                    "authorization",
                    reqwest::header::HeaderValue::from_str(&format!("Bearer {key}"))
                        .map_err(|_| "BRIDGE_FAILED")?,
                );
            }
            if let Some(instance) = self
                .instance
                .as_ref()
                .filter(|_| selected["mode"] == "effect")
            {
                let mut base = self.c.url.clone();
                let path = base
                    .path()
                    .strip_suffix("/chat/completions")
                    .ok_or("BRIDGE_FAILED")?
                    .to_owned();
                base.set_path(&path);
                let values = headers
                    .iter()
                    .map(|(name, value)| {
                        value
                            .to_str()
                            .map(|value| (name.as_str().to_owned(), json!(value)))
                            .map_err(|_| "BRIDGE_FAILED")
                    })
                    .collect::<Result<serde_json::Map<String, Value>>>()?;
                let result = self.bridge.lock().await.call(json!({"op":"model.request","instance":instance,"event":{"sessionID":self.session,"agent":"m2a","model":{"id":self.c.model,"providerID":"native"},"kind":"primary","headers":values,"baseURL":base.as_str()}})).await.map_err(|_| "BRIDGE_FAILED")?;
                if result["authorizationError"]["type"] == "provider.auth"
                    && result["authorizationError"]["message"].is_string()
                {
                    let db = self.db.lock().unwrap();
                    let mut state = super::claim(&db, &self.session)?.ok_or("STORAGE_FAILED")?;
                    state["providerError"] = result["authorizationError"].clone();
                    super::save_claim(&db, &self.session, &state)?;
                    return Err("PROVIDER_AUTH");
                }
                let base = result["baseURL"].as_str().ok_or("BRIDGE_FAILED")?;
                url = reqwest::Url::parse(base).map_err(|_| "BRIDGE_FAILED")?;
                if !["http", "https"].contains(&url.scheme())
                    || url.host_str().is_none()
                    || !url.username().is_empty()
                    || url.password().is_some()
                    || url.query().is_some()
                    || url.fragment().is_some()
                {
                    return Err("BRIDGE_FAILED");
                }
                url.set_path(&format!(
                    "{}/chat/completions",
                    url.path().trim_end_matches('/')
                ));
                headers.clear();
                for (name, value) in result["headers"].as_object().ok_or("BRIDGE_FAILED")? {
                    headers.insert(
                        reqwest::header::HeaderName::from_bytes(name.as_bytes())
                            .map_err(|_| "BRIDGE_FAILED")?,
                        reqwest::header::HeaderValue::from_str(
                            value.as_str().ok_or("BRIDGE_FAILED")?,
                        )
                        .map_err(|_| "BRIDGE_FAILED")?,
                    );
                }
            }
            let request = self
                .client
                .post(url)
                .headers(headers)
                .body(body.well_formed().compact());
            self.request = Some(request);
            Ok(())
        })
    }
    fn attempt(
        &mut self,
        input: AttemptInput,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<AttemptResult>> {
        Box::pin(async move {
            if self.c.model_transport_ws || self.c.model_route.is_some() {
                let request = self.websocket_request.take().ok_or("PROVIDER_PROTOCOL")?;
                let result = if self.c.model_route.is_some() {
                    super::prepared_compaction::call(
                        &self.c,
                        &self.db,
                        &self.bridge,
                        &self.session,
                        "model.execute",
                        request,
                        cancel.clone(),
                    )
                    .await?
                } else {
                    self.c
                        .model_host
                        .exchange(&self.c, request, cancel.clone())
                        .await?
                };
                if self.c.model_route.is_some() && result["completed"] == false {
                    let mut result = result;
                    let context_overflow = result["error"]["classification"] == "context-overflow";
                    let goal_failure = self.c.tui_compat
                        && self.c.instructions.is_some()
                        && super::plugin_storage::goal(&self.db.lock().unwrap(), &self.session)?
                            ["status"]
                            == "active";
                    if goal_failure {
                        let raw = &result["error"];
                        let mut error = json!({"type":match raw["type"].as_str() {
                            Some("provider.InvalidRequest") => "provider.invalid-request",
                            Some("provider.Authentication") => "provider.auth",
                            Some("provider.RateLimit") => "provider.rate-limit",
                            Some("provider.Transport") => "provider.transport",
                            Some(kind) if kind.starts_with("provider.") => kind,
                            _ => "provider.unknown",
                        },"message":raw["message"].as_str().unwrap_or("Provider request failed")});
                        if let Some(status) = raw.get("status").filter(|status| status.is_u64()) {
                            error["status"] = status.clone();
                        }
                        if let Some(response) = raw.get("response") {
                            error["response"] = response.clone();
                        }
                        result["error"] = error;
                    }
                    let failure = decode_failure(
                        &json!({"code":"PROVIDER_FAILED","error":result["error"],"kind":{"type":if context_overflow {"overflow"} else {"terminal"}}}),
                    );
                    let content = result["content"].as_str().unwrap_or("").to_owned();
                    let output_started = !content.is_empty() || result["toolActivity"] == true;
                    self.tool_activity |= result["toolActivity"] == true;
                    self.bytes += content.len();
                    if self.bytes > 65536 {
                        return Err("LIMIT_EXCEEDED");
                    }
                    if !content.is_empty() {
                        emit(
                            json!({"event":"text.delta","sessionID":self.session,"itemID":self.item,"step":input.step,"content":content}),
                        );
                    }
                    self.settle(
                        (content, Vec::new(), None),
                        &input,
                        Some("PROVIDER_FAILED"),
                        &cancel,
                    )
                    .await?;
                    if goal_failure && self.messages.is_empty() {
                        self.messages.push(json!({"id":input.assistant_id,"role":"assistant","content":"","tool_calls":[],"finish":"error","error":result["error"]}));
                    } else if let Some(assistant) = self.messages.first_mut() {
                        assistant["error"] = result["error"].clone();
                    }
                    return Ok(AttemptResult::Failed {
                        failure,
                        output_started,
                        tools_interrupted: false,
                    });
                }
                let content = result["content"]
                    .as_str()
                    .ok_or("PROVIDER_PROTOCOL")?
                    .to_owned();
                self.bytes += content.len();
                if self.bytes > 65536 {
                    return Err("LIMIT_EXCEEDED");
                }
                if !content.is_empty() {
                    emit(
                        json!({"event":"text.delta","sessionID":self.session,"itemID":self.item,"step":input.step,"content":content}),
                    );
                }
                let calls = result["calls"].as_array().cloned().unwrap_or_default();
                let output_started = !content.is_empty() || !calls.is_empty();
                if result["completed"] == true {
                    let needs_continuation = self
                        .settle(
                            (content, calls, result.get("usage").cloned()),
                            &input,
                            None,
                            &cancel,
                        )
                        .await?;
                    if !cancel.is_cancelled()
                        && self.c.model_route.is_some()
                        && result.get("usage").is_some()
                    {
                        if let Some(assistant) = self.messages.first_mut() {
                            for key in ["model", "agent"] {
                                if assistant.get(key).is_none() {
                                    assistant[key] = result["provenance"][key].clone();
                                }
                            }
                        }
                    }
                    return Ok(AttemptResult::Completed { needs_continuation });
                }
                let failure = if self.c.model_route.is_some() {
                    decode_failure(
                        &json!({"code":"PROVIDER_FAILED","error":result["error"],"kind":{"type":if result["error"]["classification"] == "context-overflow" {"overflow"} else {"terminal"}}}),
                    )
                } else {
                    decode_failure(&result["failure"])
                };
                self.settle(
                    (content, Vec::new(), None),
                    &input,
                    Some("PROVIDER_FAILED"),
                    &cancel,
                )
                .await?;
                return Ok(AttemptResult::Failed {
                    failure,
                    output_started,
                    tools_interrupted: false,
                });
            }
            let mut partial = super::PartialStream::default();
            let request = self.request.take().ok_or("PROVIDER_PROTOCOL")?;
            let result = {
                let work = provider(
                    request,
                    &self.session,
                    &self.item,
                    input.step,
                    (&mut self.bytes, Some(&mut partial)),
                    &self.db,
                    true,
                );
                tokio::pin!(work);
                tokio::select! {
                    result = tokio::time::timeout(Duration::from_millis(self.c.timeout), &mut work) => result.unwrap_or_else(|_| Err(Failure::new("PROVIDER_FAILED",Class::Timeout,Default::default(),false))),
                    _ = cancel.cancelled() => return Ok(AttemptResult::Completed { needs_continuation:false }),
                }
            };
            match result {
                Ok((content, calls, usage)) => match self
                    .settle((content, calls, usage), &input, None, &cancel)
                    .await
                {
                    Ok(needs_continuation) => Ok(AttemptResult::Completed { needs_continuation }),
                    Err("INTERRUPTED") => Err("INTERRUPTED"),
                    Err(error) => {
                        if let Some(assistant) = self.messages.first_mut() {
                            assistant["finish"] = json!("error");
                            assistant["error"] = json!({"code":error});
                        }
                        Ok(AttemptResult::Failed {
                            failure: failure(&Failure::terminal(error), !self.messages.is_empty()),
                            output_started: !self.messages.is_empty(),
                            tools_interrupted: true,
                        })
                    }
                },
                Err(error) => {
                    if error.code == "STORAGE_FAILED" {
                        return Err("STORAGE_FAILED");
                    }
                    self.post_text_eof = self.c.tui_compat
                        && partial.eof
                        && !partial.text.is_empty()
                        && partial.calls.is_empty()
                        && !self.tool_activity;
                    let output_started = !partial.text.is_empty() || tool_started(&partial.calls);
                    let typed = failure(&error, output_started);
                    let settled = if output_started {
                        self.settle(
                            (partial.text, partial.calls, None),
                            &input,
                            Some(error.code),
                            &cancel,
                        )
                        .await
                    } else {
                        Ok(false)
                    };
                    let tools_interrupted = settled.is_err();
                    Ok(AttemptResult::Failed {
                        failure: if let Err(error) = settled {
                            failure(&Failure::terminal(error), output_started)
                        } else {
                            typed
                        },
                        output_started,
                        tools_interrupted,
                    })
                }
            }
        })
    }
    fn retry(
        &mut self,
        input: RetryInput,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<Decision>> {
        Box::pin(async move {
            let selected = selection(&self.db.lock().unwrap(), &self.session)?;
            self.instance = self
                .bridge
                .lock()
                .await
                .instance(&self.c, &selected)
                .await?;
            let decision = match input.proposed {
                Decision::Stop => json!({"retry":false}),
                Decision::Retry { delay_ms } => json!({"retry":true,"delay":delay_ms}),
            };
            let mut request = json!({"op":"session.retry","event":{"sessionID":input.scope.session_id,"agent":input.scope.agent,"model":{"id":input.scope.model.id,"providerID":input.scope.model.provider_id},"error":{"type":input.error.r#type,"message":input.error.message},"attempt":input.attempt,"decision":decision}});
            if let Some(status) = input.error.status {
                request["event"]["error"]["status"] = json!(status);
            }
            if let Some(instance) = &self.instance {
                request["instance"] = json!(instance);
            }
            let mut bridge = self.bridge.lock().await;
            if cancel.is_cancelled() {
                return Ok(Decision::Stop);
            }
            let result = bridge
                .retry_call(request, cancel)
                .await
                .map_err(|_| "BRIDGE_FAILED")?;
            match result["decision"]["retry"].as_bool() {
                Some(false) => Ok(Decision::Stop),
                Some(true) => Ok(Decision::Retry {
                    delay_ms: result["decision"]["delay"].as_f64().unwrap_or(f64::NAN),
                }),
                None => Err("BRIDGE_FAILED"),
            }
        })
    }
    fn compact(
        &mut self,
        _: session_step::Scope,
        cancel: CancelSignal,
    ) -> CallbackFuture<'_, Result<bool>> {
        Box::pin(async move {
            if self.c.model_route.is_none() {
                return Ok(false);
            }
            super::prepared_compaction::recover_overflow(
                &self.c,
                &self.db,
                &self.bridge,
                &self.session,
                &self.compaction_tools,
                cancel,
            )
            .await
        })
    }
    fn commit(&mut self, state: State, action: Action) -> CallbackFuture<'_, Result<()>> {
        Box::pin(async move {
            let db = self.db.lock().unwrap();
            db.execute_batch("SAVEPOINT logical_step;")
                .map_err(|_| "STORAGE_FAILED")?;
            let saved = (|| {
                if matches!(
                    action,
                    Action::Completed { .. }
                        | Action::Failed { .. }
                        | Action::RetryOffered { .. }
                        | Action::RecoveryScheduled { .. }
                ) {
                    append(&db, &self.session, self.messages.clone())?;
                }
                if let Action::AppendContinuation { text, .. } = &action {
                    if !self.post_text_eof {
                        append(
                            &db,
                            &self.session,
                            vec![json!({"role":"user","content":text,"type":"synthetic"})],
                        )?;
                    }
                }
                let mut saved = claim(&db, &self.session)?.ok_or("STORAGE_FAILED")?;
                if matches!(
                    action,
                    Action::Completed { .. }
                        | Action::Failed { .. }
                        | Action::RetryOffered { .. }
                        | Action::RecoveryScheduled { .. }
                ) {
                    saved["pendingEcho"] = Value::Null;
                }
                saved["postTextRetry"] = json!(self.post_text_eof);
                if self.tool_activity {
                    saved["logicalToolsStep"] = json!(state.step);
                }
                if matches!(action, Action::AttemptStarted { .. }) && state.attempts <= 1 {
                    self.started = retry::now();
                }
                saved["logicalStarted"] = json!(self.started);
                saved["logicalStep"] = encode(&state);
                saved["steps"] = json!(state.step);
                saved["epoch"] = json!(self.epoch);
                saved["phase"] = json!("attempt");
                saved["withinStep"] = json!(state.attempts);
                saved["physicalAttempts"] = json!(state.physical_attempts);
                save_claim(&db, &self.session, &saved)?;
                save_execution(
                    &db,
                    &self.session,
                    &json!({"itemID":self.item,"status":"running","reason":null,"steps":state.step,"physicalAttempts":state.physical_attempts}),
                )?;
                db.execute_batch("RELEASE logical_step;")
                    .map_err(|_| "STORAGE_FAILED")
            })();
            if saved.is_err() {
                let _ = db.execute_batch("ROLLBACK TO logical_step; RELEASE logical_step;");
            }
            saved?;
            self.progress.store(state.step, Ordering::SeqCst);
            match action {
                Action::AttemptStarted { input } => {
                    let mut event = json!({"event":"attempt.started","sessionID":self.session,"itemID":self.item,"step":input.step,"attempt":input.attempt,"physicalAttempt":input.physical_attempt});
                    if self.c.tui_compat {
                        event["assistantID"] = json!(input.assistant_id);
                    }
                    emit(event);
                }
                Action::RecoveryScheduled {
                    failure,
                    attempt,
                    retry_attempt,
                    delay_ms,
                    at_ms,
                    next,
                    ..
                } => emit(
                    json!({"event":"retry.scheduled","sessionID":self.session,"itemID":self.item,"step":state.step,"attempt":attempt,"retryAttempt":retry_attempt,"delay":delay_ms,"at":at_ms,"code":failure.code,"mode":if next == Next::Continue {"continue"} else {"retry"}}),
                ),
                _ => {}
            }
            if matches!(
                state.stage,
                Stage::Deciding { .. }
                    | Stage::Waiting { .. }
                    | Stage::Finished { .. }
                    | Stage::Failed { .. }
            ) {
                for message in self
                    .messages
                    .iter()
                    .filter(|message| message["retryInput"] == "original")
                {
                    emit(
                        json!({"event":"attempt.text.failed","sessionID":self.session,"itemID":self.item,"assistantID":message["id"],"content":message["content"],"error":message["error"]}),
                    );
                }
                for index in &self.tool_completions {
                    let message = &self.messages[*index];
                    let mut event = json!({"event":"tool.completed","sessionID":self.session,"itemID":self.item,"step":state.step,"callID":message["tool_call_id"],"name":message["name"],"content":message["content"]});
                    if ["read", "glob", "grep", "write", "edit", "patch", "question"]
                        .iter()
                        .any(|name| message["name"] == *name)
                        || message["name"] == "shell" && message.get("output").is_some()
                    {
                        event["output"] = message["output"].clone();
                        event["isError"] = message["isError"].clone();
                    }
                    if self.c.tui_compat {
                        event["assistantID"] = self
                            .messages
                            .iter()
                            .find(|value| value["role"] == "assistant")
                            .map(|value| value["id"].clone())
                            .unwrap_or(Value::Null);
                        event["time"] = message["time"].clone();
                        event["isError"] = message["isError"].clone();
                        event["last"] = json!(Some(index) == self.tool_completions.last());
                    }
                    if let Some(metadata) = message.get("metadata") {
                        event["metadata"] = metadata.clone();
                    }
                    emit(event);
                }
                self.messages.clear();
                self.tool_completions.clear();
            }
            Ok(())
        })
    }
    fn wait_until(&mut self, at_ms: u64, cancel: CancelSignal) -> CallbackFuture<'_, Result<()>> {
        Box::pin(async move {
            loop {
                let remaining = at_ms.saturating_sub(retry::now());
                if remaining == 0 {
                    return Ok(());
                }
                tokio::select! { _ = tokio::time::sleep(Duration::from_millis(remaining.min(60000))) => {}, _ = cancel.cancelled() => return Ok(()) }
            }
        })
    }
}
async fn execute_connected(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Arc<tokio::sync::Mutex<Bridge>>,
    transport: (Client, &mut Option<super::mcp::Connection>, bool),
    s: &str,
    item: &Value,
    progress: (Arc<AtomicU64>, CancelSignal),
) -> Result<()> {
    let (client, mcp, authenticated_mcp) = transport;
    let cancel = progress.1;
    let saved = claim(&db.lock().unwrap(), s)?.ok_or("STORAGE_FAILED")?;
    if saved["phase"] == "done" {
        return Ok(());
    }
    let mut resume = saved["phase"] == "attempt";
    let first = saved["steps"].as_u64().unwrap_or(0) + u64::from(!resume);
    let mut epoch = saved["epoch"].as_u64().unwrap_or(0);
    let mut physical = saved["physicalAttempts"].as_u64().unwrap_or(0);
    let mut promotions = saved["promotions"].as_u64().unwrap_or(0) as usize;
    let mut native = Native {
        mcp,
        authenticated_mcp,
        mcp_available: false,
        execute_available: false,
        c: c.clone(),
        db: db.clone(),
        bridge,
        client,
        session: s.into(),
        item: item.clone(),
        epoch,
        step: first,
        started: saved["logicalStarted"].as_u64().unwrap_or_else(retry::now),
        bytes: saved["bytes"].as_u64().unwrap_or(0) as usize,
        progress: progress.0,
        request: None,
        websocket_request: None,
        compaction_tools: json!([]),
        messages: Vec::new(),
        tool_completions: Vec::new(),
        tool_activity: resume && saved["logicalToolsStep"].as_u64() == Some(first),
        post_text_eof: resume && saved["postTextRetry"] == true,
        instance: None,
        question_available: true,
        glob_available: true,
        grep_available: true,
        shell_available: true,
    };
    for step in first..=128 {
        if !resume && epoch >= c.max_steps {
            return Err("LIMIT_EXCEEDED");
        }
        if !resume {
            epoch += 1;
        }
        native.epoch = epoch;
        if native.step != step {
            native.tool_activity = false;
        }
        native.step = step;
        // Preparation uses the upcoming logical number even before admission.
        let current = claim(&db.lock().unwrap(), s)?.ok_or("STORAGE_FAILED")?;
        let mut state = restore(&current, &c, s, step, physical, resume);
        if !resume {
            state.stage = Stage::Ready {
                mode: PrepareMode::Normal,
            };
        }
        let result = session_step::run_step(state, &mut native, cancel.clone()).await;
        let current = claim(&db.lock().unwrap(), s)?.ok_or("STORAGE_FAILED")?;
        physical = current["physicalAttempts"].as_u64().unwrap_or(physical);
        let needs_continuation = match result {
            session_step::Outcome::Completed { needs_continuation } => needs_continuation,
            session_step::Outcome::Failed(failure) => return Err(code(&failure.code)),
            session_step::Outcome::DriverFailed(error) => return Err(error),
            session_step::Outcome::Interrupted => return Err("INTERRUPTED"),
            session_step::Outcome::LimitExceeded => return Err("LIMIT_EXCEEDED"),
        };
        let promoted = commit_span(&db, s, &mut promotions, Vec::new(), !needs_continuation)?;
        if claim(&db.lock().unwrap(), s)?.is_some_and(|state| state["phase"] == "parked") {
            return Ok(());
        }
        if !promoted.is_empty() {
            promoted_event(&db.lock().unwrap(), c.transport, s, item, &promoted, step)?;
            epoch = 0;
        }
        if !needs_continuation && promoted.is_empty() {
            return Ok(());
        }
        resume = false;
    }
    Err("LIMIT_EXCEEDED")
}

pub(super) async fn execute(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Arc<tokio::sync::Mutex<Bridge>>,
    client: Client,
    s: &str,
    item: &Value,
    progress: (Arc<AtomicU64>, CancelSignal),
) -> Result<()> {
    if c.tui_compat && c.tool_policy == "coding" {
        let mut mcp = None;
        return execute_connected(c, db, bridge, (client, &mut mcp, false), s, item, progress)
            .await;
    }
    if c.instructions.is_some() && !c.model_transport_ws {
        if let Some(connection) = c.mcp_auth.catalog(&progress.1).await? {
            let mut catalog = Some(connection);
            return execute_connected(
                c,
                db,
                bridge,
                (client, &mut catalog, true),
                s,
                item,
                progress,
            )
            .await;
        }
    }
    let mut mcp = if c.instructions.is_some() && !c.model_transport_ws {
        super::mcp::Connection::discover(&c.directory, c.mcp_policy.as_ref()).await
    } else {
        None
    };
    let result =
        execute_connected(c, db, bridge, (client, &mut mcp, false), s, item, progress).await;
    if let Some(mut mcp) = mcp {
        mcp.close().await;
    }
    result
}
