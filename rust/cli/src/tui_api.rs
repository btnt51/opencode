use super::*;

#[path = "tui_integration.rs"]
mod integration;
#[path = "tui_invocation.rs"]
mod invocation;
#[path = "tui_stats.rs"]
mod stats;
#[path = "tui_vcs.rs"]
mod vcs;
#[path = "tui_worktree.rs"]
mod worktree;
use base64::{engine::general_purpose::STANDARD, Engine};
use rusqlite::{params, Connection, OptionalExtension};
use std::collections::BTreeMap;
use std::sync::atomic::AtomicU64;

pub(super) struct Api {
    db: Mutex<Connection>,
    directory: String,
    model: String,
    bun: String,
    tools: bool,
    coding: bool,
    execution_history: bool,
    max_active_sessions: usize,
    project: Value,
    worktree_access: Box<dyn Fn(&std::path::Path) -> bool + Send + Sync>,
    config: tui_config::Config,
    catalog: crate::model_selection::Catalog,
    base_catalog: crate::model_selection::Catalog,
    discovery: tui_discovery::Catalog,
    pub(super) url: Mutex<String>,
    events: Events,
    active: Mutex<HashMap<String, Value>>,
    watermark: Mutex<Connection>,
    admission: tokio::sync::Mutex<()>,
    sequence: AtomicU64,
}
struct Events(Mutex<Option<tokio::sync::broadcast::Sender<String>>>);
impl Events {
    fn send(
        &self,
        event: String,
    ) -> Result<usize, tokio::sync::broadcast::error::SendError<String>> {
        let sender = self.0.lock().unwrap();
        match sender.as_ref() {
            Some(sender) => sender.send(event),
            None => Err(tokio::sync::broadcast::error::SendError(event)),
        }
    }
    fn subscribe(&self) -> tokio::sync::broadcast::Receiver<String> {
        let sender = self.0.lock().unwrap();
        match sender.as_ref() {
            Some(sender) => sender.subscribe(),
            None => {
                let (_, receive) = tokio::sync::broadcast::channel(1);
                receive
            }
        }
    }
}
fn now() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis() as u64
}
fn tokens() -> Value {
    json!({"input":0,"output":0,"reasoning":0,"cache":{"read":0,"write":0}})
}
impl Api {
    pub(super) fn close_events(&self) {
        // Dropping the last sender wakes receivers; they drain queued frames
        // before reporting Closed and ending the HTTP body normally.
        let _ = self.events.0.lock().unwrap().take();
    }
    pub(super) fn new(args: &[OsString]) -> Result<Self, ()> {
        let get = |key: &str| {
            args.chunks_exact(2)
                .find(|p| p[0] == key)
                .and_then(|p| p[1].to_str())
                .ok_or(())
        };
        let profile = super::super::agent::tui_profile(args).map_err(|_| ())?;
        // The native agent holds its database in SQLite EXCLUSIVE locking mode.
        // Keep this derived public projection beside it so the HTTP process never
        // competes with, or weakens, the native execution owner's storage lock.
        // Construction occurs only after that owner has validated the native DB.
        let db = Connection::open(format!("{}.tui.sqlite", get("--db")?)).map_err(|_| ())?;
        db.busy_timeout(Duration::from_secs(5)).map_err(|_| ())?;
        db.execute_batch("CREATE TABLE IF NOT EXISTS tui_sessions(id TEXT PRIMARY KEY, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS tui_items(id TEXT PRIMARY KEY, session TEXT NOT NULL, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS tui_messages(id TEXT PRIMARY KEY, session TEXT NOT NULL, data TEXT NOT NULL);").map_err(|_| ())?;
        if profile.coding {
            db.execute_batch("CREATE TABLE IF NOT EXISTS tui_shutdown_spans(id TEXT PRIMARY KEY, session TEXT NOT NULL);").map_err(|_| ())?;
        }
        db.execute_batch("CREATE TABLE IF NOT EXISTS tui_sequence(id INTEGER PRIMARY KEY CHECK(id=1), seq INTEGER NOT NULL); INSERT OR IGNORE INTO tui_sequence VALUES (1,0);").map_err(|_| ())?;
        let saved: u64 = db
            .query_row("SELECT seq FROM tui_sequence WHERE id=1", [], |row| {
                row.get(0)
            })
            .map_err(|_| ())?;
        let watermark = Connection::open(format!("{}.tui.sqlite", get("--db")?)).map_err(|_| ())?;
        // Time seeds profiles created before the watermark existed, and keeps
        // progress when a temporarily unwritable projection is later reopened.
        let seed = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap_or_default()
            .as_micros() as u64;
        let config = tui_config::Config::load(get("--directory")?);
        let access =
            super::super::agent::discovery_access(args, get("--directory")?).map_err(|_| ())?;
        let discovery = tui_discovery::Catalog::load(&config.entries, get("--directory")?, access);
        db.execute_batch("CREATE TABLE IF NOT EXISTS tui_worktrees(project TEXT NOT NULL, directory TEXT NOT NULL, PRIMARY KEY(project,directory));").map_err(|_| ())?;
        let project = super::super::agent::worktree_project(get("--directory")?).map_err(|_| ())?;
        let worktree_access = Box::new(
            super::super::agent::discovery_access(args, get("--directory")?).map_err(|_| ())?,
        );
        Ok(Self {
            db: Mutex::new(db),
            directory: get("--directory")?.into(),
            model: profile.model,
            bun: get("--bun")?.into(),
            tools: profile.tools,
            coding: profile.coding,
            execution_history: get("--step-accounting").ok() == Some("logical")
                && get("--instructions").ok() == Some("v2"),
            max_active_sessions: get("--max-active-sessions")
                .unwrap_or("1")
                .parse()
                .map_err(|_| ())?,
            project,
            worktree_access,
            catalog: crate::model_selection::Catalog::new(&config.entries, &config.models),
            base_catalog: crate::model_selection::Catalog::load_base(get("--directory")?),
            config,
            discovery,
            url: Mutex::new(String::new()),
            events: Events(Mutex::new(Some(tokio::sync::broadcast::channel(256).0))),
            active: Mutex::new(HashMap::new()),
            watermark: Mutex::new(watermark),
            admission: tokio::sync::Mutex::new(()),
            sequence: AtomicU64::new(saved.max(seed) + 1),
        })
    }
    fn id(&self, prefix: &str) -> String {
        format!(
            "{prefix}_{:x}_{:x}",
            now(),
            self.sequence.fetch_add(1, Ordering::SeqCst)
        )
    }
    fn model(&self) -> Value {
        json!({"id":self.model,"providerID":"rust"})
    }
    fn location(&self) -> Value {
        json!({"directory":self.directory,"project":self.project})
    }
    fn agents(&self) -> Vec<Value> {
        if !self.catalog.agents().is_empty() {
            return self.catalog.agents().to_vec();
        }
        vec![
            json!({"id":"rust","name":"rust","description":if self.coding { "Experimental native coding backend" } else if self.tools { "Experimental native read backend" } else { "Experimental native text-only backend" },"mode":"primary","hidden":false,"model":self.model(),"request":{"settings":{},"headers":{},"body":{}},"permissions":[]}),
        ]
    }
    fn selected(&self, sid: &str) -> (String, Value) {
        let session = self.session(sid).unwrap_or(Value::Null);
        let agent = session["agent"].as_str().unwrap_or("rust");
        match self.catalog.select(agent, session.get("model")) {
            Ok(Some(model)) => (model.agent, model.public),
            _ => (agent.to_owned(), self.model()),
        }
    }
    fn provider_info(&self) -> Value {
        json!({"id":"rust","name":if self.coding { "Experimental native coding" } else if self.tools { "Experimental native read" } else { "Experimental native text-only" },"activation":"enabled","package":"rust"})
    }
    fn native_profile(&self) -> bool {
        self.config.providers.is_empty()
            && !self.config.entries.iter().any(|entry| {
                entry["info"]["providers"]
                    .as_object()
                    .is_some_and(|providers| !providers.is_empty())
            })
    }
    fn model_info(&self) -> Value {
        json!({"id":self.model,"modelID":self.model,"providerID":"rust","name":format!("{} (experimental{})",self.model, if self.coding { " coding" } else if self.tools { " read" } else { " text-only" }),"capabilities":{"tools":self.tools,"input":["text"],"output":["text"]},"variants":[],"time":{"released":0},"cost":[],"status":"alpha","enabled":true,"limit":{"context":65536,"output":256}})
    }
    fn event(&self, kind: &str, data: Value) {
        let sid = data["sessionID"].as_str().unwrap_or("server");
        let seq = self.sequence.fetch_add(1, Ordering::SeqCst);
        self.advance_sequence(seq);
        if matches!(
            kind,
            "session.created"
                | "session.execution.succeeded"
                | "session.execution.failed"
                | "session.execution.interrupted"
        ) {
            self.save_sequence(seq);
        }
        let version = if matches!(kind, "session.tool.success" | "session.tool.failed") {
            2
        } else {
            1
        };
        let _=self.events.send(json!({"id":format!("evt_{}_{}",now(),seq),"created":now(),"type":kind,"data":data,"location":{"directory":self.directory},"durable":{"aggregateID":sid,"seq":seq,"version":version}}).to_string());
    }
    fn advance_sequence(&self, seq: u64) {
        self.sequence.fetch_max(seq + 1, Ordering::SeqCst);
    }
    fn save_sequence(&self, seq: u64) {
        let _ = self
            .watermark
            .lock()
            .unwrap()
            .execute("UPDATE tui_sequence SET seq=MAX(seq,?) WHERE id=1", [seq]);
    }
    fn save_message(&self, sid: &str, message: Value) -> bool {
        self.db
            .lock()
            .unwrap()
            .execute(
                "INSERT INTO tui_messages VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data WHERE tui_messages.session=excluded.session AND json_extract(tui_messages.data,'$.type')='assistant' AND json_extract(tui_messages.data,'$.finish') IS NULL AND json_extract(excluded.data,'$.type')='assistant' AND json_extract(excluded.data,'$.finish') IN ('stop','error','tool-calls')",
                params![
                    message["id"].as_str().unwrap_or(""),
                    sid,
                    message.to_string()
                ],
            )
            .is_ok()
    }
    fn deliver_user(&self, sid: &str, id: &str, view: Option<&Value>) -> bool {
        if let Some(view) = view {
            let saved = self.db.lock().unwrap().execute(
                "INSERT INTO tui_messages VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data WHERE tui_messages.session!=excluded.session OR tui_messages.data!=excluded.data",
                params![id,sid,view["user"].to_string()],
            );
            return match saved {
                Ok(0) => true,
                Ok(_) => {
                    self.event(
                        "session.inbox.delivered",
                        json!({"sessionID":sid,"inboxID":id}),
                    );
                    true
                }
                Err(_) => false,
            };
        }
        let raw = self
            .db
            .lock()
            .unwrap()
            .query_row(
                "SELECT data FROM tui_items WHERE id=? AND session=?",
                params![id, sid],
                |row| row.get::<_, String>(0),
            )
            .optional();
        let value = match raw {
            Ok(Some(raw)) => match serde_json::from_str::<Value>(&raw) {
                Ok(value) => value,
                Err(_) => return false,
            },
            Ok(None) => return true,
            Err(_) => return false,
        };
        let message =
            json!({"id":id,"type":"user","time":value["time"],"text":value["payload"]["text"]});
        match self.db.lock().unwrap().execute(
            "INSERT OR IGNORE INTO tui_messages VALUES (?,?,?)",
            params![id, sid, message.to_string()],
        ) {
            Ok(0) => true,
            Ok(_) => {
                self.event(
                    "session.inbox.delivered",
                    json!({"sessionID":sid,"inboxID":id}),
                );
                true
            }
            Err(_) => false,
        }
    }
    fn start_span(&self, sid: &str) {
        self.start_span_id(sid, self.id("msg"));
    }
    fn start_span_id(&self, sid: &str, mid: String) {
        let started = now();
        let (agent, model) = self.selected(sid);
        self.active.lock().unwrap().insert(
            sid.into(),
            json!({"id":mid,"text":"","started":started,"agent":agent,"model":model}),
        );
        self.event("session.step.started",json!({"sessionID":sid,"assistantMessageID":mid,"agent":agent,"model":model,"started":started}));
        self.event(
            "session.text.started",
            json!({"sessionID":sid,"assistantMessageID":mid,"ordinal":0}),
        );
    }
    fn succeeded_idle(&self, sid: &str) -> bool {
        if !self.save_message(sid, json!({"id":self.id("msg"),"type":"idle","outcome":"succeeded","time":{"created":now()}})) {
            self.event("session.execution.failed", json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
            return false;
        }
        true
    }
    fn finish_span(&self, sid: &str, span: Value) -> bool {
        let (agent, model) = self.selected(sid);
        let mut message = json!({"id":span["id"],"type":"assistant","agent":agent,"model":model,"time":{"created":span["started"],"completed":now()},"content":[{"type":"text","text":span["text"]}],"finish":"stop"});
        if let Some(first_token) = span.get("firstToken") {
            message["time"]["firstToken"] = first_token.clone();
        }
        if !self.save_message(sid, message) {
            self.event(
                "session.execution.failed",
                json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}),
            );
            return false;
        }
        self.event("session.text.ended",json!({"sessionID":sid,"assistantMessageID":span["id"],"ordinal":0,"text":span["text"]}));
        self.event("session.step.ended",json!({"sessionID":sid,"assistantMessageID":span["id"],"finish":"stop","cost":0,"tokens":tokens()}));
        true
    }
    pub(super) fn native_event(&self, event: &Value) {
        let Some(sid) = event["sessionID"].as_str() else {
            return;
        };
        match event["event"].as_str().unwrap_or("") {
            kind @ ("permission.asked" | "permission.replied") => {
                let mut data = event.clone();
                if let Some(data) = data.as_object_mut() {
                    data.remove("event");
                }
                let seq = self.sequence.fetch_add(1, Ordering::SeqCst);
                let _ = self.events.send(
                    json!({"id":format!("evt_{}_{}",now(),seq),"created":now(),"type":kind,"data":data,"location":{"directory":self.directory}}).to_string(),
                );
            }
            "session.revert.staged" | "session.revert.cleared" | "session.revert.committed" => {
                if !self.project_revert(event) {
                    self.event("session.execution.failed", json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                    return;
                }
                let mut fact = event.clone();
                fact.as_object_mut().unwrap().remove("event");
                fact.as_object_mut().unwrap().remove("sessionID");
                if let Some(seq) = fact["durable"]["seq"].as_u64() {
                    self.advance_sequence(seq);
                    self.save_sequence(seq);
                }
                let _ = self.events.send(fact.to_string());
            }
            "tui.tool.started" => {
                if !self.coding {
                    return;
                }
                let mut active = self.active.lock().unwrap();
                let Some(span) = active.get_mut(sid) else {
                    return;
                };
                let input = event["arguments"]
                    .as_str()
                    .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
                    .unwrap_or(json!({}));
                let data = json!({"sessionID":sid,"assistantMessageID":event["assistantID"],"id":event["callID"]});
                let mut started = data.clone();
                started["name"] = event["name"].clone();
                self.event("session.tool.input.started", started);
                let mut ended = data.clone();
                ended["text"] = event["arguments"].clone();
                self.event("session.tool.input.ended", ended);
                let mut called = data;
                called["input"] = input.clone();
                called["executed"] = json!(false);
                self.event("session.tool.called", called);
                if span.get("tools").is_none() {
                    span["tools"] = json!([]);
                }
                span["tools"].as_array_mut().unwrap().push(json!({"type":"tool","id":event["callID"],"name":event["name"],"executed":false,"state":{"status":"running","input":input},"time":{"created":event["created"]}}));
            }
            "tool.completed" | "tool.aborted" => {
                if !self.coding {
                    return;
                }
                let mut active = self.active.lock().unwrap();
                let Some(span) = active.get_mut(sid) else {
                    return;
                };
                let Some(tool) = span["tools"]
                    .as_array_mut()
                    .and_then(|tools| tools.iter_mut().find(|tool| tool["id"] == event["callID"]))
                else {
                    return;
                };
                let content = event["content"].as_str().unwrap_or("");
                let failed = event["event"] == "tool.aborted" || event["isError"] == true;
                let error = if event["event"] == "tool.aborted" {
                    serde_json::from_str::<Value>(content)
                        .ok()
                        .and_then(|value| value.get("error").cloned())
                        .unwrap_or_else(|| event["error"].clone())
                } else {
                    serde_json::from_str::<Value>(content)
                        .ok()
                        .and_then(|value| value.get("error").cloned())
                        .unwrap_or(json!({"type":"tool.execution","message":content}))
                };
                let mut data = json!({"sessionID":sid,"assistantMessageID":event["assistantID"],"id":event["callID"],"executed":false});
                let input = tool["state"]["input"].clone();
                tool["state"] = if failed {
                    data["error"] = error.clone();
                    json!({"status":"error","input":input,"error":error})
                } else {
                    data["content"] = json!([{"type":"text","text":content}]);
                    json!({"status":"completed","input":input,"content":data["content"]})
                };
                if let Some(metadata) = event.get("metadata") {
                    data["metadata"] = metadata.clone();
                    tool["state"]["metadata"] = metadata.clone();
                }
                tool["time"] = event["time"].clone();
                self.event(
                    if failed {
                        "session.tool.failed"
                    } else {
                        "session.tool.success"
                    },
                    data,
                );
                if event["last"] == true {
                    let span = active.remove(sid).unwrap();
                    let (agent, model) = self.selected(sid);
                    let mut content = vec![];
                    if span["text"].as_str().is_some_and(|text| !text.is_empty()) {
                        content.push(json!({"type":"text","text":span["text"]}));
                    }
                    content.extend(span["tools"].as_array().cloned().unwrap_or_default());
                    if !self.save_message(sid, json!({"id":span["id"],"type":"assistant","agent":agent,"model":model,"time":{"created":span["started"],"completed":now()},"content":content,"finish":if event["interrupted"] == true {"error"} else {"tool-calls"},"error":if event["interrupted"] == true {json!({"type":"aborted","message":"Step interrupted"})} else {Value::Null}})) {
                        self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                        return;
                    }
                    self.event("session.text.ended",json!({"sessionID":sid,"assistantMessageID":span["id"],"ordinal":0,"text":span["text"]}));
                    self.event("session.step.ended",json!({"sessionID":sid,"assistantMessageID":span["id"],"finish":if event["interrupted"] == true {"error"} else {"tool-calls"},"cost":0,"tokens":tokens()}));
                }
            }
            "goal.review.settled" => {
                if self.execution_history && self.succeeded_idle(sid) {
                    self.event("session.execution.succeeded", json!({"sessionID":sid}));
                }
            }
            "inbox.promoted" => {
                // Promotion follows the committed model span in both accounting profiles.
                let continuation = event["afterStep"].as_u64().is_some_and(|step| step > 0);
                if continuation {
                    let span = self.active.lock().unwrap().remove(sid);
                    if let Some(span) = span {
                        if !self.finish_span(sid, span) {
                            return;
                        }
                    }
                }
                if let Some(items) = event["itemIDs"].as_array() {
                    for item in items {
                        if let Some(id) = item.as_str() {
                            if !self.deliver_user(sid, id, event["_users"].get(id)) {
                                self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                                return;
                            }
                        }
                    }
                }
                if continuation && !self.coding {
                    self.start_span(sid);
                }
            }
            "session.moved"
            | "session.inbox.delivered"
            | "session.inbox.cancelled"
            | "session.compaction.started"
            | "session.compaction.ended"
            | "session.compaction.failed" => {
                let mut fact = event.clone();
                fact.as_object_mut().unwrap().remove("event");
                fact.as_object_mut().unwrap().remove("sessionID");
                if event["type"] == "session.moved" {
                    if let Some(mut session) = self.session(sid) {
                        for key in ["location", "projectID", "subpath"] {
                            session[key] = event["data"][key].clone();
                        }
                        let _ = self.db.lock().unwrap().execute(
                            "UPDATE tui_sessions SET data=? WHERE id=?",
                            params![session.to_string(), sid],
                        );
                    }
                }
                if let Some(seq) = event["durable"]["seq"].as_u64() {
                    self.advance_sequence(seq);
                    self.save_sequence(seq);
                }
                let _ = self.events.send(fact.to_string());
            }
            "execution.started" => {
                if let Some(id) = event["itemID"].as_str() {
                    if !self.deliver_user(sid, id, event["_users"].get(id)) {
                        self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                        return;
                    }
                }
                self.event("session.execution.started", json!({"sessionID":sid}));
                if !self.coding {
                    self.start_span(sid);
                }
            }
            "recovery.started" => {
                if !self.coding && !self.active.lock().unwrap().contains_key(sid) {
                    self.start_span(sid);
                }
            }
            "attempt.text.failed" => {
                if let Some(span) = self.active.lock().unwrap().remove(sid) {
                    let mut message = json!({"id":span["id"],"type":"assistant","agent":"rust","model":self.model(),"time":{"created":span["started"],"completed":now()},"content":[{"type":"text","text":event["content"]}],"finish":"error","error":event["error"]});
                    if let Some(first) = span.get("firstToken") {
                        message["time"]["firstToken"] = first.clone();
                    }
                    if !self.save_message(sid, message) {
                        self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                        return;
                    }
                    self.event("session.step.failed",json!({"sessionID":sid,"assistantMessageID":span["id"],"error":event["error"]}));
                }
            }
            "attempt.started" => {
                if self.coding {
                    if let Some(id) = event["assistantID"].as_str() {
                        self.start_span_id(sid, id.to_owned());
                    }
                    return;
                }
                // A failed physical attempt can leave a public started span,
                // but its replacement must not complete that span's identity.
                let started = self
                    .active
                    .lock()
                    .unwrap()
                    .get(sid)
                    .is_none_or(|span| span.get("firstToken").is_some());
                if started {
                    self.start_span(sid);
                }
            }
            "text.delta" => {
                let mut active = self.active.lock().unwrap();
                if let Some(span) = active.get_mut(sid) {
                    let delta = event["content"].as_str().unwrap_or("");
                    if !delta.is_empty() && span.get("firstToken").is_none() {
                        let first_token = now();
                        let (agent, model) = self.selected(sid);
                        if !self.save_message(sid, json!({"id":span["id"],"type":"assistant","agent":agent,"model":model,"time":{"created":span["started"],"firstToken":first_token},"content":[{"type":"text","text":""}]})) {
                            self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                            return;
                        }
                        span["firstToken"] = json!(first_token);
                    }
                    span["text"] = json!(format!("{}{delta}", span["text"].as_str().unwrap_or("")));
                    self.event("session.text.delta",json!({"sessionID":sid,"assistantMessageID":span["id"],"ordinal":0,"delta":delta}));
                }
            }
            "execution.completed" | "execution.failed" | "execution.interrupted" => {
                let span = self.active.lock().unwrap().remove(sid);
                if event["event"] == "execution.completed" {
                    if let Some(span) = span {
                        if !self.finish_span(sid, span) {
                            return;
                        }
                    }
                    if self.execution_history
                        && event["_goalReview"] != true
                        && !self.succeeded_idle(sid)
                    {
                        return;
                    }
                    if event["_goalReview"] != true {
                        self.event("session.execution.succeeded", json!({"sessionID":sid}));
                    }
                } else if event["event"] == "execution.interrupted" {
                    if let (true, Some(span)) =
                        (self.coding && event["reason"] == "shutdown", &span)
                    {
                        let saved = self.db.lock().unwrap().execute(
                            "INSERT OR IGNORE INTO tui_shutdown_spans SELECT id,session FROM tui_messages WHERE id=? AND session=? AND json_extract(data,'$.type')='assistant' AND json_extract(data,'$.finish') IS NULL",
                            params![span["id"].as_str().unwrap_or(""), sid],
                        );
                        if saved.is_err() {
                            self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                            return;
                        }
                    }
                    if event["reason"] != "shutdown" {
                        if let Some(span) = span {
                            // Explicit user interruption discards only this live
                            // span; crash-preserved historical spans stay intact.
                            let deleted = self.db.lock().unwrap().execute(
                                "DELETE FROM tui_messages WHERE id=? AND session=? AND json_extract(data,'$.type')='assistant' AND json_extract(data,'$.finish') IS NULL",
                                params![span["id"].as_str().unwrap_or(""), sid],
                            );
                            if deleted.is_err() {
                                self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                                return;
                            }
                        }
                    }
                    self.event("session.execution.interrupted",json!({"sessionID":sid,"reason":if event["reason"] == "shutdown" {"shutdown"} else {"user"}}));
                } else {
                    let error = if (event["error"]["type"] == "provider.auth"
                        || event["_goalFailure"] == true
                        || event["_modelUnavailable"] == true)
                        && event["error"]["message"].is_string()
                    {
                        event["error"].clone()
                    } else {
                        json!({"type":"provider","message":"Native execution failed"})
                    };
                    if self.execution_history
                        && event["_goalFailure"] == true
                        && event["_modelUnavailable"] != true
                    {
                        if let Some(span) = &span {
                            let (agent, model) = self.selected(sid);
                            if !self.save_message(sid, json!({"id":span["id"],"type":"assistant","agent":agent,"model":model,"time":{"created":span["started"],"completed":now()},"content":[],"finish":"error","error":error})) { return; }
                        }
                    }
                    if self.execution_history && (error["type"] == "provider.auth" || event["_goalFailure"] == true || event["_modelUnavailable"] == true) && !self.save_message(sid,json!({"id":self.id("msg"),"type":"idle","outcome":"failed","error":error,"time":{"created":now()}})) {
                        self.event("session.execution.failed",json!({"sessionID":sid,"error":{"type":"storage","message":"Storage unavailable"}}));
                        return;
                    }
                    if let Some(span) = span {
                        self.event(
                            "session.step.failed",
                            json!({"sessionID":sid,"assistantMessageID":span["id"],"error":error}),
                        );
                    }
                    self.event(
                        "session.execution.failed",
                        json!({"sessionID":sid,"error":error}),
                    );
                }
            }
            _ => {}
        }
    }
    fn project_revert(&self, event: &Value) -> bool {
        let Some(sid) = event["data"]["sessionID"].as_str() else {
            return false;
        };
        let mut db = self.db.lock().unwrap();
        let Ok(Some(mut session)) = raw_session(&db, sid) else {
            return false;
        };
        let Ok(tx) = db.transaction() else {
            return false;
        };
        if event["type"] == "session.revert.committed" {
            if self.coding && tx.execute("DELETE FROM tui_shutdown_spans WHERE session=?1 AND id IN (SELECT id FROM tui_messages WHERE session=?1 AND rowid >= (SELECT rowid FROM tui_messages WHERE session=?1 AND id=?2))", params![sid,event["data"]["to"].as_str().unwrap_or("")]).is_err() { return false; }
            if tx.execute("DELETE FROM tui_messages WHERE session=?1 AND rowid >= (SELECT rowid FROM tui_messages WHERE session=?1 AND id=?2)", params![sid,event["data"]["to"].as_str().unwrap_or("")]).is_err() { return false; }
        }
        if event["type"] == "session.revert.staged" {
            session["revert"] = event["data"]["revert"].clone();
        } else {
            session.as_object_mut().unwrap().remove("revert");
        }
        if tx
            .execute(
                "UPDATE tui_sessions SET data=? WHERE id=?",
                params![session.to_string(), sid],
            )
            .is_err()
        {
            return false;
        }
        tx.commit().is_ok()
    }
    fn session(&self, sid: &str) -> Option<Value> {
        raw_session(&self.db.lock().unwrap(), sid)
            .ok()
            .flatten()
            .map(effective_session)
    }
}

fn raw_session(db: &Connection, sid: &str) -> Result<Option<Value>, ()> {
    db.query_row("SELECT data FROM tui_sessions WHERE id=?", [sid], |row| {
        row.get::<_, String>(0)
    })
    .optional()
    .map_err(|_| ())?
    .map(|raw| serde_json::from_str(&raw).map_err(|_| ()))
    .transpose()
}

fn effective_session(mut session: Value) -> Value {
    // Resolve only the old placeholder from this session's own location. Durable
    // events retain their original facts, and unrelated projects keep their IDs.
    if session["projectID"] == "prj_rust" {
        if let Some(directory) = session["location"]["directory"].as_str() {
            if let Ok(project) = super::super::agent::worktree_project(directory) {
                session["projectID"] = project["id"].clone();
            }
        }
    }
    session
}

fn reply(status: u16, value: Value) -> Response<Body> {
    Response::builder()
        .status(status)
        .header("content-type", "application/json")
        .body(Full::new(Bytes::from(value.to_string())).boxed_unsync())
        .unwrap()
}
pub(super) fn failure(status: u16, message: &str) -> Response<Body> {
    reply(status, json!({"message":message}))
}
async fn rpc_frame(state: &Arc<State>, mut value: Value) -> Result<Value, u16> {
    if state.tui.is_some() && value["op"] == "session.history" {
        value["_revert"] = json!(true);
    }
    let private = state.sequence.fetch_add(1, Ordering::SeqCst);
    value["id"] = json!(private);
    let permit = state
        .commands
        .clone()
        .try_acquire_owned()
        .map_err(|_| 409u16)?;
    let dispatch = state
        .dispatch
        .clone()
        .acquire_owned()
        .await
        .map_err(|_| 503u16)?;
    let (send, receive) = oneshot::channel();
    state.pending.lock().unwrap().insert(
        private,
        Pending {
            id: Json::Number(private as f64),
            reply: send,
            close: false,
            _permit: permit,
            _dispatch: dispatch,
        },
    );
    let _wait = PendingWait {
        state: state.clone(),
        correlation: private,
    };
    state
        .input
        .try_send(
            format!(
                "{}\n",
                json!({"correlationID":private,"request":value,"_tui":true})
            )
            .into_bytes(),
        )
        .map_err(|_| 503u16)?;
    let result = receive.await.map_err(|_| 503u16)?;
    let result: Value = serde_json::from_str(&result.compact()).map_err(|_| 503u16)?;
    Ok(result)
}
async fn rpc(state: &Arc<State>, value: Value) -> Result<Value, u16> {
    let result = rpc_frame(state, value).await?;
    if result["ok"] == true {
        return Ok(result["result"].clone());
    }
    Err(match result["error"]["code"].as_str().unwrap_or("") {
        "NOT_FOUND" | "PERMISSION_NOT_FOUND" => 404,
        "PERMISSION_DISABLED" | "UNSUPPORTED_FILES" => 501,
        "CONFLICT" | "BUSY" => 409,
        "STORAGE_FAILED" | "DB_BUSY" => 503,
        _ => 400,
    })
}

fn admission_value(event: &Value) -> Value {
    if let Some(value) = event.get("legacy") {
        return value.clone();
    }
    json!({"id":event["data"]["inboxID"],"sessionID":event["data"]["sessionID"],
        "time":{"created":event["created"]},"type":event["data"]["item"]["type"],
        "payload":event["data"]["item"]["payload"],"delivery":event["data"]["item"]["delivery"]})
}
async fn admission(
    state: &Arc<State>,
    api: &Api,
    sid: &str,
    id: &str,
) -> Result<Option<Value>, u16> {
    let event = rpc(
        state,
        json!({"op":"session.admission.get","sessionID":sid,"itemID":id}),
    )
    .await?;
    if event.is_null() {
        return Ok(None);
    }
    if let Some(seq) = event["durable"]["seq"].as_u64() {
        api.advance_sequence(seq);
    }
    let item = if event.get("legacy").is_some() {
        // Preserve the full legacy receipt when present: the delivered User
        // does not retain its original delivery mode or every admission field.
        let saved = api
            .db
            .lock()
            .unwrap()
            .query_row(
                "SELECT source,data FROM (SELECT 0 AS source,data FROM tui_items WHERE id=?1 AND session=?2 UNION ALL SELECT 1 AS source,data FROM tui_messages WHERE id=?1 AND session=?2) ORDER BY source LIMIT 1",
                params![id, sid],
                |row| Ok((row.get::<_, u8>(0)?, row.get::<_, String>(1)?)),
            )
            .optional()
            .map_err(|_| 503u16)?
            .map(|(source, raw)| {
                serde_json::from_str::<Value>(&raw).map(|value| (source, value))
            })
            .transpose()
            .map_err(|_| 503u16)?;
        match saved {
            Some((0, value)) => value,
            Some((_, user)) => {
                if user["id"] != id
                    || user["type"] != "user"
                    || user["text"] != event["legacy"]["payload"]["text"]
                    || preserved_time(&user["time"]["created"]).is_none()
                    || user.get("metadata").is_some_and(|value| !value.is_object())
                {
                    return Err(503);
                }
                let mut item = admission_value(&event);
                item["payload"] = json!({"text":user["text"]});
                if let Some(metadata) = user.get("metadata") {
                    item["payload"]["metadata"] = metadata.clone();
                }
                item["time"]["created"] = user["time"]["created"].clone();
                item
            }
            None => admission_value(&event),
        }
    } else {
        let mut item = admission_value(&event);
        // Retry reads of a delivered item use its promoted User timestamp.
        // Initial admission acknowledgements still use admission_value directly.
        if let Some(user) = event.get("_delivered_user") {
            item["time"] = user["time"].clone();
        }
        item
    };
    let _ = api.db.lock().unwrap().execute(
        "INSERT INTO tui_items VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data",
        params![id, sid, item.to_string()],
    );
    Ok(Some(item))
}

fn projection_rows(db: &Connection, sql: &str, sid: &str) -> Result<Vec<Value>, ()> {
    let mut statement = db.prepare(sql).map_err(|_| ())?;
    let rows = statement
        .query_map([sid], |row| {
            Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
        })
        .map_err(|_| ())?;
    rows.map(|row| {
        let (id, raw) = row.map_err(|_| ())?;
        let value: Value = serde_json::from_str(&raw).map_err(|_| ())?;
        if value["id"].as_str() != Some(id.as_str()) {
            return Err(());
        }
        Ok(value)
    })
    .collect()
}

fn preserved_time(value: &Value) -> Option<Value> {
    value
        .as_f64()
        .filter(|time| time.is_finite() && *time >= 0.0)
        .map(|_| value.clone())
}

fn tool_assistant(
    native: &Value,
    following: &[Value],
    session: &Value,
    projected: Option<&Value>,
) -> Result<Value, ()> {
    let calls = native["tool_calls"].as_array().ok_or(())?;
    if calls.is_empty() {
        return Err(());
    }
    let interrupted = native["finish"] == "error";
    if interrupted && native["error"] != json!({"type":"aborted","message":"Step interrupted"}) {
        return Err(());
    }
    let results = following
        .iter()
        .take_while(|message| message["role"] == "tool")
        .collect::<Vec<_>>();
    if results.len() != calls.len()
        || interrupted
            && results.iter().any(|result| {
                result["status"] == "aborted"
                    && !(result["error"]
                        == json!({"type":"aborted","message":"Tool execution interrupted"})
                        || (result["error"] == json!({"type":"aborted","code":"INTERRUPTED","message":"The tool call was interrupted"})
                                || result["error"] == json!({"type":"aborted","code":"PERMISSION_DECLINED","message":"The user declined this tool call"})))
            })
    {
        return Err(());
    }
    let mut content = Vec::new();
    let text = native["content"].as_str().ok_or(())?;
    if !text.is_empty() {
        content.push(json!({"type":"text","text":text}));
    }
    let mut seen = std::collections::HashSet::new();
    for call in calls {
        let id = call["id"].as_str().filter(|id| !id.is_empty()).ok_or(())?;
        if !seen.insert(id) {
            return Err(());
        }
        let name = call["function"]["name"].as_str().ok_or(())?;
        let input: Value = serde_json::from_str(call["function"]["arguments"].as_str().ok_or(())?)
            .map_err(|_| ())?;
        if !input.is_object() {
            return Err(());
        }
        let matched = results
            .iter()
            .filter(|message| message["tool_call_id"] == id)
            .collect::<Vec<_>>();
        if matched.len() != 1 {
            return Err(());
        }
        let result = matched[0];
        if result["name"] != name {
            return Err(());
        }
        let output = result["content"].as_str().ok_or(())?;
        let mut state = if result["isError"] == true {
            let error: Value = serde_json::from_str(output).map_err(|_| ())?;
            if name == "shell" && !error["error"].is_object() {
                json!({"status":"error","input":input,"error":{"type":"tool.execution","message":output}})
            } else {
                if !error["error"].is_object() || error["content"] != json!([]) {
                    return Err(());
                }
                json!({"status":"error","input":input,"error":error["error"]})
            }
        } else if result["status"] == "aborted" {
            let error: Value = serde_json::from_str(output).map_err(|_| ())?;
            if error["error"]["type"] != "aborted"
                || !error["error"]["message"].is_string()
                || error["content"] != json!([])
            {
                return Err(());
            }
            json!({"status":"error","input":input,"error":error["error"]})
        } else {
            if result["isError"] != false {
                return Err(());
            }
            json!({"status":"completed","input":input,"content":[{"type":"text","text":output}]})
        };
        if let Some(metadata) = result.get("metadata") {
            state["metadata"] = metadata.clone();
        }
        content.push(json!({"type":"tool","id":id,"name":name,"executed":false,"state":state,"time":result["time"]}));
    }
    let created = results
        .iter()
        .filter_map(|result| result["time"]["created"].as_u64())
        .min()
        .ok_or(())?;
    let completed = results
        .iter()
        .filter_map(|result| result["time"]["completed"].as_u64())
        .max()
        .ok_or(())?;
    if completed < created {
        return Err(());
    }
    let mut message = json!({"id":native["id"],"type":"assistant","agent":session["agent"],"model":session["model"],"time":{"created":created,"completed":completed},"content":content,"finish":if interrupted {"error"} else {"tool-calls"}});
    for key in ["model", "agent", "usage", "tokens", "cost"] {
        if let Some(value) = native.get(key) {
            message[key] = value.clone();
        }
    }
    // Older tool assistants had no authored native time: their public timestamp
    // is derived from tool results and must remain stable when opening that DB.
    if let Some(time) = native.get("time") {
        message["time"] = projected
            .map(|message| &message["time"])
            .unwrap_or(time)
            .clone();
    }
    if interrupted {
        message["error"] = native["error"].clone();
    }
    Ok(message)
}

// Completed assistants follow native order. Started spans belong only to the
// public projection and remain anchored to their preceding projected message.
fn reconcile_history<'a>(
    native: &Value,
    projected: &'a [Value],
    admissions: &'a [Value],
    authoritative: &'a [Value],
    session: &Value,
    notices: &Value,
    shutdowns: &[Value],
) -> Result<Vec<Value>, ()> {
    let messages = native["messages"].as_array().ok_or(())?;
    let mut completed = projected.iter().filter(|message| {
        message["type"] == "assistant"
            && matches!(message["finish"].as_str(), Some("stop" | "error"))
            && !message["content"]
                .as_array()
                .is_some_and(|content| content.iter().any(|block| block["type"] == "tool"))
    });
    let native_assistants = messages
        .iter()
        .filter(|message| {
            message["role"] == "assistant"
                && message["tool_calls"]
                    .as_array()
                    .is_none_or(|calls| calls.is_empty())
        })
        .collect::<Vec<_>>();
    let mut unfinished = std::collections::HashSet::new();
    let assistants = native_assistants
        .iter()
        .map(|native| {
            let saved = projected.iter().find(|saved| {
                saved["id"] == native["id"]
                    && saved["type"] == "assistant"
                    && saved.get("finish").is_none()
                    && shutdowns
                        .iter()
                        .any(|shutdown| shutdown["id"] == saved["id"])
            });
            if let Some(saved) = saved {
                let id = native["id"]
                    .as_str()
                    .filter(|id| !id.is_empty())
                    .ok_or(())?;
                let content = saved["content"].as_array().ok_or(())?;
                if native.get("finish").is_some()
                    || native.get("error").is_some()
                    || native["content"].as_str().is_none_or(str::is_empty)
                    || native
                        .get("tool_calls")
                        .is_some_and(|calls| calls.as_array().is_none_or(|calls| !calls.is_empty()))
                    || content.len() != 1
                    || content[0]["type"] != "text"
                    || content[0]["text"] != ""
                    || saved.get("error").is_some()
                    || saved.get("usage").is_some()
                    || saved["time"].get("completed").is_some()
                    || preserved_time(&saved["time"]["created"]).is_none()
                    || preserved_time(&saved["time"]["firstToken"]).is_none()
                    || projected.iter().filter(|value| value["id"] == id).count() != 1
                    || !unfinished.insert(id)
                {
                    return Err(());
                }
                return Ok(saved);
            }
            completed.next().ok_or(())
        })
        .collect::<Result<Vec<_>, ()>>()?;
    if completed.next().is_some() {
        return Err(());
    }
    for (native, projected) in native_assistants.iter().zip(&assistants) {
        if native["id"]
            .as_str()
            .is_some_and(|id| unfinished.contains(id))
        {
            continue;
        }
        let text = native["content"].as_str().ok_or(())?;
        let content = projected["content"].as_array().ok_or(())?;
        let rejected = native["finish"] == "error"
            && native["error"]["type"] == "provider.invalid-request"
            && native["error"]["message"].is_string()
            && native["error"]["status"]
                .as_u64()
                .is_some_and(|status| (400..500).contains(&status))
            && text.is_empty()
            && content.is_empty();
        if !rejected
            && (content.len() != 1 || content[0]["type"] != "text" || content[0]["text"] != text)
            || projected["finish"].as_str() != Some(native["finish"].as_str().unwrap_or("stop"))
            || native["finish"] == "error"
                && ((!rejected && native["error"]["type"] != "provider.invalid-output")
                    || projected["error"] != native["error"]
                    || projected.get("usage").is_some())
            || preserved_time(&projected["time"]["created"]).is_none()
            || preserved_time(&projected["time"]["completed"]).is_none()
            || native
                .get("tool_calls")
                .is_some_and(|calls| calls.as_array().is_none_or(|calls| !calls.is_empty()))
        {
            return Err(());
        }
    }
    let index = |values: &'a [Value]| {
        let mut result = std::collections::HashMap::new();
        for value in values {
            if let Some(id) = value["id"].as_str() {
                result.entry(id).or_insert(value);
            }
        }
        result
    };
    let projected_by_id = index(projected);
    let admissions_by_id = index(admissions);
    let authoritative_by_id = index(authoritative);
    let mut assistant = 0;
    let mut ids = std::collections::HashSet::new();
    let mut result = Vec::with_capacity(messages.len());
    for (position, message) in messages.iter().enumerate() {
        let value = match message["role"].as_str() {
            None if message["type"] == "synthetic" && message["metadata"]["source"] == "goal" => {
                if !message["text"].is_string() || !message["metadata"]["goalID"].is_string() || preserved_time(&message["time"]["created"]).is_none() { return Err(()); }
                let mut value = message.clone();
                value.as_object_mut().ok_or(())?.remove("seq");
                value
            }
            None if message["type"] == "skill" => {
                if !message["skill"].is_string() || !message["name"].is_string() || !message["text"].is_string() || preserved_time(&message["time"]["created"]).is_none() { return Err(()); }
                let mut value = message.clone();
                value.as_object_mut().ok_or(())?.remove("seq");
                value
            }
            None if message["type"] == "model-switched" => {
                let mut value = message.clone(); value.as_object_mut().ok_or(())?.remove("seq"); value
            }
            None if message["type"] == "compaction" && matches!(message["status"].as_str(), Some("completed" | "failed")) => message.clone(),
            Some("assistant") if message["tool_calls"].as_array().is_some_and(|calls| !calls.is_empty()) => {
                tool_assistant(message, &messages[position + 1..], session, message["id"].as_str().and_then(|id| projected_by_id.get(id).copied()))?
            }
            Some("tool") => {
                let owner = messages[..position].iter().rfind(|message| message["role"] != "tool").ok_or(())?;
                if owner["role"] != "assistant" || !owner["tool_calls"].as_array().is_some_and(|calls| calls.iter().any(|call| call["id"] == message["tool_call_id"])) { return Err(()) }
                continue;
            },
            Some("assistant") => {
                let mut value = assistants[assistant].clone();
                if message["id"].as_str().is_some_and(|id| unfinished.contains(id)) {
                    value["content"][0]["text"] = message["content"].clone();
                }
                // Preserve the model that actually produced each historical span.
                for key in ["model","agent","usage","tokens","cost"] {
                    if let Some(selected) = message.get(key) { value[key] = selected.clone(); }
                }
                assistant += 1;
                value
            }
            Some("system") if message["content"] == "The server restarted while you were working. Continue from where you left off without repeating completed work." => {
                let notice = notices.as_array().ok_or(())?.iter()
                    .find(|notice| notice["seq"] == message["seq"] && notice["text"] == message["content"])
                    .ok_or(())?;
                if preserved_time(&notice["time"]["created"]).is_none() {
                    return Err(());
                }
                let mut value = notice.clone();
                value.as_object_mut().ok_or(())?.remove("seq");
                value
            }
            Some("user") => {
                let id = message["itemID"]
                    .as_str()
                    .filter(|id| !id.is_empty())
                    .ok_or(())?;
                let text = message["content"].as_str().ok_or(())?;
                let existing = projected_by_id.get(id).copied();
                let current = authoritative_by_id.get(id).copied();
                let admission =
                    current.or_else(|| admissions_by_id.get(id).copied());
                let kind = if current.is_some_and(|value| {
                    value["type"] == "synthetic" && value["_user"]["type"] == "synthetic"
                }) {
                    "synthetic"
                } else {
                    "user"
                };
                if existing.is_some_and(|value| value["type"] != kind)
                    || current.is_none() && existing.is_some_and(|value| value["text"] != text)
                {
                    return Err(());
                }
                if admission.is_some_and(|value| {
                    value["sessionID"] != session["id"]
                        || value["type"] != kind
                        || value["payload"]["text"] != text
                }) {
                    return Err(());
                }
                // Current durable admissions supersede stale generations after
                // readmission. Legacy profiles retain the original HR precedence.
                let created = current
                    .and_then(|value| preserved_time(&value["time"]["created"]))
                    .or_else(|| {
                        existing.and_then(|value| preserved_time(&value["time"]["created"]))
                    })
                    .or_else(|| {
                        admission.and_then(|value| preserved_time(&value["time"]["created"]))
                    })
                    .or_else(|| {
                        assistants
                            .get(assistant)
                            .and_then(|value| preserved_time(&value["time"]["created"]))
                    })
                    .or_else(|| preserved_time(&session["time"]["created"]))
                    .ok_or(())?;
                let mut value = current
                    .and_then(|value| value.get("_user"))
                    .cloned()
                    .or_else(|| existing.filter(|value| value["text"] == text).cloned())
                    .unwrap_or_else(|| json!({"id":id,"type":"user","text":text}));
                value["time"]["created"] = created;
                value
            }
            _ => return Err(()),
        };
        let id = value["id"].as_str().filter(|id| !id.is_empty()).ok_or(())?;
        if !ids.insert(id.to_owned()) {
            return Err(());
        }
        result.push(value);
    }
    // Terminal outcomes are projections of native execution events, anchored
    // to the preceding persisted message rather than the current execution.
    for (index, value) in projected
        .iter()
        .enumerate()
        .filter(|(_, value)| value["type"] == "idle")
    {
        let id = value["id"].as_str().filter(|id| !id.is_empty()).ok_or(())?;
        if preserved_time(&value["time"]["created"]).is_none() || !ids.insert(id.to_owned()) {
            return Err(());
        }
        let at = projected[..index]
            .iter()
            .rev()
            .find_map(|previous| {
                result
                    .iter()
                    .position(|message| message["id"] == previous["id"])
            })
            .map_or(0, |at| at + 1);
        result.insert(at, value.clone());
    }
    for (index, value) in projected
        .iter()
        .enumerate()
        .filter(|(_, value)| value["type"] == "assistant" && value.get("finish").is_none())
    {
        let id = value["id"].as_str().filter(|id| !id.is_empty()).ok_or(())?;
        if unfinished.contains(id) {
            continue;
        }
        let content = value["content"].as_array().ok_or(())?;
        if content.len() != 1
            || content[0]["type"] != "text"
            || content[0]["text"] != ""
            || preserved_time(&value["time"]["created"]).is_none()
            || preserved_time(&value["time"]["firstToken"]).is_none()
            || value.get("usage").is_some()
            || !ids.insert(id.to_owned())
        {
            return Err(());
        }
        let anchor = projected[..index]
            .iter()
            .rev()
            .find_map(|previous| {
                result
                    .iter()
                    .position(|message| message["id"] == previous["id"])
            })
            .ok_or(())?;
        result.insert(anchor + 1, value.clone());
    }
    if projected
        .iter()
        .any(|value| value["id"].as_str().is_none_or(|id| !ids.contains(id)))
    {
        return Err(());
    }
    Ok(result)
}

fn basic(token: &str) -> String {
    const TABLE: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let input = format!("opencode:{token}").into_bytes();
    let mut out = String::from("Basic ");
    for chunk in input.chunks(3) {
        let n = ((chunk[0] as u32) << 16)
            | ((chunk.get(1).copied().unwrap_or(0) as u32) << 8)
            | chunk.get(2).copied().unwrap_or(0) as u32;
        out.push(TABLE[((n >> 18) & 63) as usize] as char);
        out.push(TABLE[((n >> 12) & 63) as usize] as char);
        out.push(if chunk.len() > 1 {
            TABLE[((n >> 6) & 63) as usize] as char
        } else {
            '='
        });
        out.push(if chunk.len() > 2 {
            TABLE[(n & 63) as usize] as char
        } else {
            '='
        });
    }
    out
}
pub(super) async fn handle(state: Arc<State>, request: Request<Incoming>) -> Response<Body> {
    if std::env::var("OPENCODE_RUST_TUI_TRACE").as_deref() != Ok("1") {
        return handle_request(state, request).await;
    }
    let method = request.method().clone();
    let path = request.uri().path().to_owned();
    eprintln!("tui-api request {method} {path}");
    let response = handle_request(state, request).await;
    eprintln!(
        "tui-api response {method} {path} {}",
        response.status().as_u16()
    );
    response
}

async fn handle_request(state: Arc<State>, request: Request<Incoming>) -> Response<Body> {
    let Some(api) = &state.tui else {
        return normal_permissions(state.clone(), request).await;
    };
    if request.headers().get_all("authorization").iter().count() != 1
        || request
            .headers()
            .get("authorization")
            .and_then(|v| v.to_str().ok())
            != Some(basic(&state.token).as_str())
    {
        return failure(401, "Unauthorized");
    }
    if request.headers().contains_key("origin") {
        return failure(403, "Forbidden");
    }
    let path = request.uri().path().to_owned();
    let query = request.uri().query().unwrap_or("").to_owned();
    let method = request.method().as_str().to_owned();
    if path == "/api/event" && method == "GET" {
        let receive = api.events.subscribe();
        let body = stream::unfold((receive, true), |(mut receive, first)| async move {
            let frame = if first {
                "data: {\"id\":\"evt_connected\",\"type\":\"server.connected\",\"data\":{}}\n\n"
                    .into()
            } else {
                match tokio::time::timeout(Duration::from_secs(1), receive.recv()).await {
                    Ok(Ok(v)) => format!("data: {v}\n\n"),
                    Ok(Err(_)) => return None,
                    Err(_) => ": heartbeat\n\n".into(),
                }
            };
            Some((
                Ok::<_, Infallible>(Frame::data(Bytes::from(frame))),
                (receive, false),
            ))
        });
        return Response::builder()
            .header("content-type", "text/event-stream")
            .header("cache-control", "no-cache")
            .body(StreamBody::new(body).boxed_unsync())
            .unwrap();
    }
    if path == "/api/experimental/client-mcp" {
        return super::mcp_client_ws::upgrade(state, request).await;
    }
    let body = if matches!(method.as_str(), "POST" | "PATCH")
        || method == "DELETE" && path == "/api/worktree"
    {
        match request.into_body().collect().await {
            Ok(b) => {
                let bytes = b.to_bytes();
                if bytes.len() > 1_048_576 {
                    return failure(400, "Invalid input");
                }
                if bytes.is_empty() {
                    json!({})
                } else {
                    match serde_json::from_slice::<Value>(&bytes) {
                        Ok(v) if v.is_object() || invocation::matches(&path) => v,
                        _ => return failure(400, "Invalid input"),
                    }
                }
            }
            _ => return failure(400, "Invalid input"),
        }
    } else {
        Value::Null
    };
    if form_path(&path) {
        return form_route(&state, &method, &path, &query, body).await;
    }
    if permission_path(&path) {
        return permission_route(&state, &method, &path, &query, body).await;
    }
    route_api(&state, api, &method, &path, &query, body).await
}
fn session_not_found(sid: &str) -> Response<Body> {
    reply(
        404,
        json!({"_tag":"SessionNotFoundError","sessionID":sid,"message":format!("Session not found: {sid}")}),
    )
}
fn session_id(sid: &str) -> bool {
    sid.strip_prefix("ses_").is_some_and(|id| {
        !id.is_empty()
            && sid.len() <= 64
            && id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_' || byte == b'-')
    })
}
fn permission_path(path: &str) -> bool {
    path.starts_with("/api/permission/")
        || path
            .strip_prefix("/api/session/")
            .is_some_and(|path| path.split('/').nth(1) == Some("permission"))
}
async fn normal_permissions(state: Arc<State>, request: Request<Incoming>) -> Response<Body> {
    let path = request.uri().path().to_owned();
    if !permission_path(&path) && !form_path(&path) {
        return failure(404, "Not found");
    }
    if request.headers().get_all("authorization").iter().count() != 1
        || request
            .headers()
            .get("authorization")
            .and_then(|value| value.to_str().ok())
            != Some(format!("Bearer {}", state.token).as_str())
    {
        return failure(401, "Unauthorized");
    }
    if request.headers().contains_key("origin") {
        return failure(403, "Forbidden");
    }
    let query = request.uri().query().unwrap_or("").to_owned();
    let method = request.method().as_str().to_owned();
    let body = if method == "POST" {
        match request.into_body().collect().await {
            Ok(body) => {
                let bytes = body.to_bytes();
                if bytes.len() > 1048576 {
                    return failure(400, "Invalid input");
                }
                match serde_json::from_slice::<Value>(&bytes) {
                    Ok(value) if value.is_object() => value,
                    _ => return failure(400, "Invalid input"),
                }
            }
            _ => return failure(400, "Invalid input"),
        }
    } else {
        Value::Null
    };
    if form_path(&path) {
        return form_route(&state, &method, &path, &query, body).await;
    }
    permission_route(&state, &method, &path, &query, body).await
}
fn form_path(path: &str) -> bool {
    path == "/api/form"
        || path
            .strip_prefix("/api/session/")
            .is_some_and(|path| path.split('/').nth(1) == Some("form"))
}
async fn form_route(
    state: &Arc<State>,
    method: &str,
    path: &str,
    query: &str,
    body: Value,
) -> Response<Body> {
    let query = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
    if query
        .query_pairs()
        .any(|(key, value)| key == "location[directory]" && value != state.directory)
    {
        return failure(400, "Unsupported location");
    }
    let mut operation = if method == "GET" && path == "/api/form" {
        json!({"op":"form.list"})
    } else if let Some(path) = path.strip_prefix("/api/session/") {
        let parts = path.split('/').collect::<Vec<_>>();
        let op = match (method, parts.as_slice()) {
            ("GET", [_, "form"]) => "session.form.list",
            ("POST", [_, "form"]) => "session.form.create",
            ("GET", [_, "form", _]) => "session.form.get",
            ("POST", [_, "form", _, "reply"]) => "session.form.reply",
            ("DELETE", [_, "form", _]) => "session.form.cancel",
            _ => return failure(404, "Not found"),
        };
        let mut operation = if body.is_object() { body } else { json!({}) };
        if op == "session.form.create" {
            if let Some(id) = operation.as_object_mut().unwrap().remove("id") {
                operation["formID"] = id;
            }
        }
        operation["op"] = json!(op);
        operation["sessionID"] = json!(parts[0]);
        if let Some(id) = parts.get(2) {
            operation["formID"] = json!(id);
        }
        operation
    } else {
        return failure(404, "Not found");
    };
    let no_content =
        operation["op"] == "session.form.reply" || operation["op"] == "session.form.cancel";
    operation.as_object_mut().unwrap().remove("id");
    let session = operation["sessionID"].clone();
    match rpc_frame(state, operation).await {
        Ok(result) if result["ok"] == true => {
            if no_content {
                return reply(204, Value::Null);
            }
            if path == "/api/form" {
                return reply(
                    200,
                    json!({"location":{"directory":state.directory},"data":result["result"]}),
                );
            }
            reply(200, json!({"data":result["result"]}))
        }
        Ok(result) => {
            let error = &result["error"];
            let (status, mut body) = match error["code"].as_str().unwrap_or("") {
                "FORM_NOT_FOUND" => (
                    404,
                    json!({"_tag":"FormNotFoundError","id":error["id"],"message":error["message"]}),
                ),
                "FORM_ALREADY_SETTLED" => (
                    409,
                    json!({"_tag":"FormAlreadySettledError","id":error["id"],"message":error["message"]}),
                ),
                "FORM_ALREADY_EXISTS" => (
                    409,
                    json!({"_tag":"ConflictError","resource":error["id"],"message":error["message"]}),
                ),
                "INVALID_ANSWER" => (
                    400,
                    json!({"_tag":"FormInvalidAnswerError","id":error["id"],"message":error["message"]}),
                ),
                "NOT_FOUND" => (
                    404,
                    json!({"_tag":"SessionNotFoundError","sessionID":session,"message":error["message"]}),
                ),
                "INVALID_FORM" | "INVALID_REQUEST" => (
                    400,
                    json!({"_tag":"InvalidRequestError","message":error["message"]}),
                ),
                _ => (503, json!({"error":error})),
            };
            if body["_tag"] == "InvalidRequestError" {
                if let Some(field) = error.get("field") {
                    body["field"] = field.clone();
                }
            }
            reply(status, body)
        }
        Err(status) => failure(status, "Form service unavailable"),
    }
}

async fn permission_route(
    state: &Arc<State>,
    method: &str,
    path: &str,
    query: &str,
    body: Value,
) -> Response<Body> {
    let query = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
    if query
        .query_pairs()
        .any(|(key, value)| key == "location[directory]" && value != state.directory)
    {
        return failure(400, "Unsupported location");
    }
    let mut operation = if path == "/api/permission/request" && method == "GET" {
        json!({"op":"permission.request.list"})
    } else if path == "/api/permission/saved" && method == "GET" {
        let mut operation = json!({"op":"permission.saved.list"});
        if let Some((_, value)) = query.query_pairs().find(|(key, _)| key == "projectID") {
            operation["projectID"] = json!(value);
        }
        operation
    } else if let Some(id) = path
        .strip_prefix("/api/permission/saved/")
        .filter(|_| method == "DELETE")
    {
        json!({"op":"permission.saved.remove","savedID":id})
    } else if let Some(path) = path.strip_prefix("/api/session/") {
        let parts = path.split('/').collect::<Vec<_>>();
        let op = match (method, parts.as_slice()) {
            ("GET", [_, "permission"]) => "session.permission.list",
            ("POST", [_, "permission"]) => "session.permission.create",
            ("GET", [_, "permission", _]) => "session.permission.get",
            ("POST", [_, "permission", _, "reply"]) => "session.permission.reply",
            _ => return failure(404, "Not found"),
        };
        if op == "session.permission.list" {
            if let Err(status) =
                rpc(state, json!({"op":"session.history","sessionID":parts[0]})).await
            {
                if status == 404
                    && state.tui.as_ref().is_some_and(|api| api.coding)
                    && session_id(parts[0])
                {
                    return session_not_found(parts[0]);
                }
                return failure(status, "Unknown session");
            }
        }
        let mut operation = if body.is_object() { body } else { json!({}) };
        operation["op"] = json!(op);
        operation["sessionID"] = json!(parts[0]);
        if let Some(id) = parts.get(2) {
            operation["requestID"] = json!(id);
        }
        operation
    } else {
        return failure(404, "Not found");
    };
    let no_content = operation["op"] == "permission.saved.remove"
        || operation["op"] == "session.permission.reply";
    operation.as_object_mut().unwrap().remove("id");
    match rpc_frame(state, operation).await {
        Ok(result) if result["ok"] == true => {
            if no_content {
                return reply(204, Value::Null);
            }
            if path == "/api/permission/request" {
                return reply(
                    200,
                    json!({"location":{"directory":state.directory},"data":result["result"]}),
                );
            }
            reply(200, json!({"data":result["result"]}))
        }
        Ok(result) => {
            let code = result["error"]["code"]
                .as_str()
                .unwrap_or("INVALID_REQUEST");
            if code == "PERMISSION_NOT_FOUND" {
                return reply(
                    404,
                    json!({"_tag":"PermissionNotFoundError","requestID":path.split('/').rev().find(|part| *part != "reply").unwrap_or(""),"message":format!("Permission request not found: {}", path.split('/').rev().find(|part| *part != "reply").unwrap_or(""))}),
                );
            }
            reply(
                if code == "PERMISSION_DISABLED" {
                    501
                } else if code == "NOT_FOUND" {
                    404
                } else {
                    400
                },
                json!({"error":{"code":code,"message":code}}),
            )
        }
        Err(status) => failure(status, "Permission service unavailable"),
    }
}

async fn route_api(
    state: &Arc<State>,
    api: &Api,
    method: &str,
    path: &str,
    query: &str,
    body: Value,
) -> Response<Body> {
    if let Some(response) = integration::route(state, api, method, path, &body).await {
        return response;
    }
    if matches!(path, "/api/vcs" | "/api/vcs/diff") && method == "GET" {
        return vcs::route(state, api, path, query).await;
    }
    if path == "/api/worktree" {
        return worktree::route(api, method, query, &body).await;
    }
    if method == "POST" {
        if let Some(method) = path.strip_prefix("/api/rpc/opencode.goal/") {
            let error = |kind: &str, message: String| {
                reply(
                    400,
                    json!({"_tag":"RpcError","type":kind,"message":message}),
                )
            };
            if !tui_config::plugin_enabled(&api.config.entries, "opencode.goal") {
                return error(
                    "rpc.unavailable",
                    "RPC is unavailable: opencode.goal".into(),
                );
            }
            if method != "get" {
                return error(
                    "rpc.method_not_found",
                    format!("Unknown RPC method: opencode.goal.{method}"),
                );
            }
            let Some(session) = body["input"]["sessionID"].as_str() else {
                return error(
                    "rpc.invalid_input",
                    "Invalid input: sessionID must be a string".into(),
                );
            };
            return match rpc(state, json!({"op":"goal.get","sessionID":session})).await {
                Ok(output) => reply(200, json!({"output":output})),
                Err(status) => failure(status, "Goal storage unavailable"),
            };
        }
    }
    if method == "POST" {
        if let Some((id, method)) = path
            .strip_prefix("/api/rpc/")
            .and_then(|path| path.split_once('/'))
            .filter(|(id, method)| !id.is_empty() && !method.is_empty() && !method.contains('/'))
        {
            let value = match rpc(state, json!({"op":"application.call","input":{"operation":"rpc","rpcID":id,"method":method,"input":body["input"]}})).await {
                Ok(value) => value,
                Err(status) => return failure(status, "RPC unavailable"),
            };
            return if value["ok"] == true {
                reply(200, json!({"output":value["output"]}))
            } else {
                reply(
                    400,
                    json!({"_tag":"RpcError","type":value["type"],"message":value["message"]}),
                )
            };
        }
    }
    let location = if matches!(path, "/api/provider" | "/api/model") {
        json!({"directory":api.directory})
    } else {
        api.location()
    };
    if method == "GET" {
        let value = match path {
            "/api/info" => Some(
                json!({"version":env!("CARGO_PKG_VERSION"),"pid":std::process::id(),"urls":[*api.url.lock().unwrap()],"paths":{"tmp":std::env::temp_dir()}}),
            ),
            "/api/location" => Some(location.clone()),
            // Legacy V1 import is not required in the validated native storage domain.
            "/api/experimental/migration/v1" => Some(json!({"status":"completed"})),
            "/api/project" => Some(json!([])),
            "/api/config" => Some(json!(api.config.entries)),

            "/api/reference" => {
                let data = match rpc(state, json!({"op":"reference.list"})).await {
                    Ok(data) => data,
                    Err(status) => return failure(status, "Reference registry unavailable"),
                };
                Some(json!({"location":location,"data":data}))
            }
            "/api/skill" | "/api/command" => {
                let requested = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
                if requested
                    .query_pairs()
                    .any(|(key, value)| key == "location[directory]" && value != api.directory)
                {
                    return failure(400, "Unsupported location");
                }
                let data = if path == "/api/skill" {
                    api.discovery.skills.lock().unwrap().clone()
                } else {
                    let mut commands = api.discovery.commands.clone();
                    let registered = match rpc(
                        state,
                        json!({"op":"application.call","input":{"operation":"commands"}}),
                    )
                    .await
                    {
                        Ok(value) => value,
                        Err(status) => return failure(status, "Command registry unavailable"),
                    };
                    for command in registered.as_array().into_iter().flatten() {
                        commands.retain(|entry| entry["name"] != command["name"]);
                        commands.push(command.clone());
                    }
                    commands
                };
                Some(json!({"location":{"directory":api.directory},"data":data}))
            }
            "/api/model" => {
                let requested = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
                let mut types = Vec::new();
                for (_, kind) in requested.query_pairs().filter(|(key, _)| key == "types") {
                    if !types.contains(&kind.to_string()) {
                        types.push(kind.into_owned());
                    }
                }
                if types.is_empty() {
                    types.push("chat".into());
                }
                let data = if api.native_profile() {
                    if types.iter().any(|kind| kind == "chat") {
                        vec![api.model_info()]
                    } else {
                        Vec::new()
                    }
                } else {
                    types
                        .iter()
                        .flat_map(|kind| {
                            api.config.models.iter().filter(move |model| {
                                model["type"].as_str().unwrap_or("chat") == kind
                                    && model["providerID"] != "claude-agent"
                            })
                        })
                        .cloned()
                        .collect()
                };
                let mut data = data;
                if types.iter().any(|kind| kind == "chat") {
                    match rpc(
                        state,
                        json!({"op":"claude.call","input":{"operation":"models"}}),
                    )
                    .await
                    {
                        Ok(models) => {
                            data.extend(
                                api.config
                                    .claude_models(
                                        models.as_array().map(Vec::as_slice).unwrap_or(&[]),
                                    )
                                    .into_iter()
                                    .filter(|model| {
                                        model["enabled"] != false
                                            && types.iter().any(|kind| {
                                                model["type"].as_str().unwrap_or("chat") == kind
                                            })
                                    }),
                            );
                        }
                        Err(404) | Err(503) => {}
                        Err(status) => return failure(status, "Claude Agent catalog unavailable"),
                    }
                }
                Some(json!({"location":location,"data":data}))
            }
            "/api/model/default" => {
                let mut value = json!({"location":location});
                if let Some(model) = api
                    .catalog
                    .default_model()
                    .cloned()
                    .or_else(|| api.native_profile().then(|| api.model_info()))
                {
                    value["data"] = model;
                }
                Some(value)
            }
            "/api/agent" => Some(json!({"location":location,"data":api.agents()})),
            "/api/provider" => Some(
                json!({"location":location,"data":if api.native_profile() { vec![api.provider_info()] } else { api.config.providers.clone() }}),
            ),
            "/api/mcp/resource" => {
                Some(json!({"location":location,"data":{"resources":[],"templates":[]}}))
            }
            "/api/plugin" => {
                let data = match rpc(state, json!({"op":"plugin.list"})).await {
                    Ok(data) => data,
                    Err(status) => return failure(status, "Plugin registry unavailable"),
                };
                Some(json!({"location":{"directory":api.directory},"data":data}))
            }
            "/api/mcp" => {
                let data = match rpc(state, json!({"op":"mcp.list"})).await {
                    Ok(data) => data,
                    Err(status) => return failure(status, "MCP state unavailable"),
                };
                Some(json!({"location":{"directory":api.directory},"data":data}))
            }
            "/api/fs/list" | "/api/shell" | "/api/websearch/provider" => {
                Some(json!({"location":location,"data":[]}))
            }
            _ => None,
        };
        if let Some(value) = value {
            return reply(200, value);
        }
        if let Some(id) = path.strip_prefix("/api/provider/") {
            let provider = api
                .config
                .providers
                .iter()
                .find(|provider| provider["id"] == id)
                .cloned()
                .or_else(|| (api.native_profile() && id == "rust").then(|| api.provider_info()));
            return match provider {
                Some(provider) => reply(
                    200,
                    json!({"location":{"directory":api.directory},"data":provider}),
                ),
                None => reply(
                    404,
                    json!({"_tag":"ProviderNotFoundError","providerID":id,"message":format!("Provider not found: {id}")}),
                ),
            };
        }
    }
    if method == "POST"
        && matches!(
            path,
            "/api/experimental/generate/text" | "/api/experimental/generate"
        )
    {
        let model = body
            .get("model")
            .cloned()
            .or_else(|| {
                api.base_catalog
                    .default_model()
                    .map(|model| json!({"providerID":model["providerID"],"id":model["id"]}))
            })
            .unwrap_or(Value::Null);
        if model["providerID"] == "claude-agent" {
            let Some(prompt) = body["prompt"].as_str() else {
                return failure(400, "Invalid prompt");
            };
            let catalog = match rpc(
                state,
                json!({"op":"claude.call","input":{"operation":"models"}}),
            )
            .await
            {
                Ok(value) => value,
                Err(status) => return failure(status, "Claude Agent catalog unavailable"),
            };
            let models = api
                .config
                .claude_models(catalog.as_array().map(Vec::as_slice).unwrap_or(&[]));
            let selected = models.iter().find(|entry| entry["id"] == model["id"]);
            let Some(selected) = selected else {
                return reply(
                    404,
                    json!({"_tag":"ModelNotFoundError","providerID":"claude-agent","modelID":model["id"],"message":format!("Model not found: claude-agent/{}", model["id"].as_str().unwrap_or(""))}),
                );
            };
            let mut input =
                json!({"operation":"text","prompt":prompt,"modelID":selected["modelID"]});
            for key in ["settings", "headers", "body"] {
                if let Some(value) = selected.get(key) {
                    input[key] = value.clone();
                }
            }
            return match rpc(state, json!({"op":"claude.call","input":input})).await {
                Ok(value) => reply(200, json!({"data":value})),
                Err(status) => failure(status, "Generation unavailable"),
            };
        }
        if api.base_catalog.find(&model).is_none() {
            return reply(
                404,
                json!({"_tag":"ModelNotFoundError","providerID":model["providerID"],"modelID":model["id"],"message":format!("Model not found: {}/{}",model["providerID"].as_str().unwrap_or(""),model["id"].as_str().unwrap_or(""))}),
            );
        }
        let Some(prompt) = body["prompt"].as_str() else {
            return failure(400, "Invalid prompt");
        };
        return match rpc(
            state,
            json!({"op":"generate.text","model":model,"prompt":prompt}),
        )
        .await
        {
            Ok(value) => reply(200, json!({"data":value})),
            Err(status) => failure(status, "Generation unavailable"),
        };
    }
    if method == "GET" && path == "/api/experimental/session/stats" {
        return stats::route(state, api, query).await;
    }
    session_route(state, api, method, path, query, body).await
}
async fn session_route(
    state: &Arc<State>,
    api: &Api,
    method: &str,
    path: &str,
    query: &str,
    body: Value,
) -> Response<Body> {
    let _admission = api.admission.lock().await;
    if path == "/api/session/active" && method == "GET" {
        let active = rpc(state, json!({"op":"session.execution.active"}))
            .await
            .unwrap_or(json!([]));
        let mut data = serde_json::Map::new();
        if let Some(ids) = active.as_array() {
            for id in ids {
                if let Some(id) = id.as_str() {
                    data.insert(id.into(), json!({"type":"running"}));
                }
            }
        }
        return reply(200, json!({"data":data}));
    }
    if path == "/api/session" && method == "POST" {
        let parent = match body.get("parentID") {
            None => None,
            Some(Value::String(id)) if !id.is_empty() => {
                match raw_session(&api.db.lock().unwrap(), id) {
                    Ok(Some(session)) if session.is_object() => Some(effective_session(session)),
                    Ok(None) => return session_not_found(id),
                    _ => return failure(503, "Session storage failed"),
                }
            }
            Some(_) => return failure(400, "Invalid parent ID"),
        };
        if body.get("agent").is_some_and(|v| {
            v.as_str()
                .is_none_or(|agent| !api.catalog.valid_agent(agent))
        }) || body.get("model").is_some_and(|v| {
            if api.catalog.configured() {
                crate::model_selection::explicit(v).is_err()
            } else {
                v != &api.model()
            }
        }) || body
            .get("location")
            .is_some_and(|v| v["directory"] != api.directory)
        {
            return failure(400, "Unsupported selection");
        }
        if ["attachments", "files", "agents", "skills"]
            .iter()
            .any(|key| {
                body.get(*key)
                    .is_some_and(|v| v.as_array().is_none_or(|a| !a.is_empty()))
            })
        {
            return failure(501, "Attachments unsupported");
        }
        let sid = match body.get("id") {
            Some(Value::String(id)) if !id.is_empty() => id.clone(),
            Some(_) => return failure(400, "Invalid session ID"),
            None => api.id("ses"),
        };
        let mut request = json!({"op":"session.create","sessionID":sid});
        if let Some(parent) = &parent {
            request["location"] = parent["location"].clone();
        }
        if api.catalog.configured() {
            request["agent"] = body
                .get("agent")
                .cloned()
                .unwrap_or_else(|| json!(api.catalog.default_agent()));
            if let Some(model) = body.get("model") {
                request["model"] = model.clone();
            }
        }
        if let Some(rules) = body.get("permissions") {
            request["permissions"] = rules.clone();
        }
        if let Err(status) = rpc(state, request).await {
            if status == 501 {
                return reply(
                    501,
                    json!({"error":{"code":"PERMISSION_DISABLED","message":"PERMISSION_DISABLED"}}),
                );
            }
            return failure(status, "Session creation failed");
        }
        if let Some(session) = api.session(&sid) {
            return reply(200, json!({"data":session}));
        }
        let mut session = json!({"id":sid,"projectID":api.project["id"],"agent":"rust","model":api.model(),"cost":0,"tokens":tokens(),"time":{"created":now(),"updated":now()},"location":{"directory":api.directory},"title":body["title"]});
        if let Some(parent) = &parent {
            session["parentID"] = body["parentID"].clone();
            session["location"] = parent["location"].clone();
            session["projectID"] = parent["projectID"].clone();
        }
        if body.get("title").is_none() {
            session.as_object_mut().unwrap().remove("title");
        }
        if api.catalog.configured() {
            session["agent"] = body
                .get("agent")
                .cloned()
                .unwrap_or_else(|| json!(api.catalog.default_agent()));
            match body.get("model") {
                Some(model) => session["model"] = crate::model_selection::explicit(model).unwrap(),
                None => {
                    session.as_object_mut().unwrap().remove("model");
                }
            }
        }
        if body.get("title").is_some_and(|v| !v.is_string()) {
            return failure(400, "Invalid title");
        }
        if api
            .db
            .lock()
            .unwrap()
            .execute(
                "INSERT INTO tui_sessions VALUES (?,?)",
                params![sid, session.to_string()],
            )
            .is_err()
        {
            return failure(503, "Storage unavailable");
        }
        let mut created = json!({"sessionID":sid,"projectID":api.project["id"],"location":{"directory":api.directory},"slug":sid,"title":body["title"],"agent":"rust","model":api.model(),"version":env!("CARGO_PKG_VERSION")});
        if parent.is_some() {
            created["parentID"] = session["parentID"].clone();
            created["location"] = session["location"].clone();
            created["projectID"] = session["projectID"].clone();
        }
        if body.get("title").is_none() {
            created.as_object_mut().unwrap().remove("title");
        }
        if api.catalog.configured() {
            created["agent"] = session["agent"].clone();
            if let Some(model) = session.get("model") {
                created["model"] = model.clone();
            } else {
                created.as_object_mut().unwrap().remove("model");
            }
        }
        api.event("session.created", created);
        return reply(200, json!({"data":session}));
    }
    if path == "/api/session" && method == "GET" {
        let db = api.db.lock().unwrap();
        let Ok(mut stmt) = db.prepare("SELECT data FROM tui_sessions ORDER BY rowid DESC") else {
            return failure(503, "Storage unavailable");
        };
        let rows = stmt.query_map([], |r| r.get::<_, String>(0));
        let Ok(rows) = rows else {
            return failure(503, "Storage unavailable");
        };
        let mut data = rows
            .filter_map(Result::ok)
            .filter_map(|r| serde_json::from_str::<Value>(&r).ok())
            .map(effective_session)
            .collect::<Vec<_>>();
        let params = reqwest::Url::parse(&format!("http://localhost/?{query}"))
            .unwrap()
            .query_pairs()
            .map(|(k, v)| (k.into_owned(), v.into_owned()))
            .collect::<HashMap<_, _>>();
        if let Some(parent) = params.get("parentID") {
            data.retain(|session| {
                if parent == "null" {
                    return session["parentID"].is_null();
                }
                session["parentID"].as_str() == Some(parent.as_str())
            });
        }
        if params.get("directory").is_some_and(|v| v != &api.directory) {
            data.clear();
        }
        if let Some(project) = params.get("project") {
            data.retain(|session| session["projectID"].as_str() == Some(project.as_str()));
        }
        if let Some(search) = params.get("search") {
            data.retain(|v| v["title"].as_str().unwrap_or("").contains(search));
        }
        if params.get("order").is_some_and(|v| v == "asc") {
            data.reverse();
        }
        if let Some(limit) = params.get("limit").and_then(|v| v.parse::<usize>().ok()) {
            data.truncate(limit);
        }
        return reply(200, json!({"data":data,"cursor":{}}));
    }
    let trimmed = path
        .strip_prefix("/api/session/")
        .or_else(|| path.strip_prefix("/api/experimental/session/"));
    let Some(trimmed) = trimmed else {
        return failure(501, "Unsupported operation");
    };
    let (sid, action) = trimmed.split_once('/').unwrap_or((trimmed, ""));
    let wait =
        method == "POST" && action == "wait" && path.starts_with("/api/experimental/session/");
    let session = if wait {
        match raw_session(&api.db.lock().unwrap(), sid) {
            Ok(Some(session)) if session.is_object() => Some(session),
            Ok(None) => None,
            _ => return failure(503, "Session storage failed"),
        }
    } else {
        api.session(sid)
    };
    let Some(session) = session else {
        if wait
            || method == "POST" && action == "interrupt"
            || api.coding
                && session_id(sid)
                && path.starts_with("/api/session/")
                && matches!(
                    (method, action),
                    ("GET", "message")
                        | ("POST", "revert/stage")
                        | ("DELETE", "revert")
                        | ("POST", "revert/commit")
                )
        {
            return session_not_found(sid);
        }
        return failure(404, "Unknown session");
    };
    if method == "POST" && invocation::matches(path) {
        return invocation::route(state, api, sid, action, &body).await;
    }
    if method == "PATCH" {
        if let Some(item) = action.strip_prefix("inbox/") {
            if !matches!(body["delivery"].as_str(), Some("queue" | "steer")) {
                return failure(400, "Invalid delivery");
            }
            let event = match rpc(
                state,
                json!({"op":"session.inbox.update",
                "sessionID":sid,"itemID":item,"delivery":body["delivery"]}),
            )
            .await
            {
                Ok(event) => event,
                Err(status) => return failure(status, "Pending input cannot change delivery"),
            };
            let seq = event["durable"]["seq"].as_u64().unwrap();
            api.advance_sequence(seq);
            api.save_sequence(seq);
            let _ = api.events.send(event.to_string());
            return Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap();
        }
    }
    if method == "DELETE" {
        if let Some(item) = action.strip_prefix("inbox/") {
            let event = match rpc(
                state,
                json!({"op":"session.inbox.cancel","sessionID":sid,
                "itemID":item,"cancelSeq":api.sequence.fetch_add(1, Ordering::SeqCst)}),
            )
            .await
            {
                Ok(event) => event,
                // The public V2 endpoint treats unavailable items as a no-op.
                Err(409) => Value::Null,
                Err(status) => return failure(status, "Cancellation unavailable"),
            };
            if !event.is_null() {
                let seq = event["durable"]["seq"].as_u64().unwrap();
                api.advance_sequence(seq);
                api.save_sequence(seq);
                let _ = api.db.lock().unwrap().execute(
                    "DELETE FROM tui_items WHERE id=? AND session=?",
                    params![item, sid],
                );
                let _ = api.events.send(event.to_string());
            }
            return Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap();
        }
    }
    match (method, action) {
        ("POST", "revert/stage") | ("DELETE", "revert") | ("POST", "revert/commit") => {
            let op = if method == "DELETE" {
                "session.revert.clear"
            } else if action == "revert/stage" {
                "session.revert.stage"
            } else {
                "session.revert.commit"
            };
            if op == "session.revert.stage"
                && (!body["messageID"].is_string()
                    || body["messageID"].as_str().is_some_and(str::is_empty)
                    || body.get("files").is_some_and(|value| !value.is_boolean()))
            {
                return failure(400, "Invalid revert request");
            }
            let mut request = json!({"op":op,"sessionID":sid});
            if op == "session.revert.stage" {
                request["messageID"] = body["messageID"].clone();
                if let Some(files) = body.get("files") {
                    request["files"] = files.clone();
                }
            }
            if let Err(status) = rpc(state, request).await {
                return match status {
                    501 => reply(
                        501,
                        json!({"_tag":"UnsupportedFilesError","code":"UNSUPPORTED_FILES","message":"File restoration requires snapshots"}),
                    ),
                    404 => reply(
                        404,
                        json!({"_tag":"MessageNotFoundError","sessionID":sid,"messageID":body["messageID"],"message":"Message not found"}),
                    ),
                    409 => reply(
                        409,
                        json!({"_tag":"SessionBusyError","sessionID":sid,"message":"Session is busy"}),
                    ),
                    _ => failure(status, "Revert failed"),
                };
            }
            let native = match rpc(state, json!({"op":"session.history","sessionID":sid})).await {
                Ok(native) => native,
                Err(status) => return failure(status, "Revert storage unavailable"),
            };
            if op == "session.revert.stage" {
                return reply(200, json!({"data":native["revert"]}));
            }
            Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap()
        }
        ("GET", "") => {
            let placement = match rpc(state, json!({"op":"session.history","sessionID":sid})).await
            {
                Ok(value) => value,
                Err(status) => return failure(status, "Session unavailable"),
            };
            let mut session = session;
            session.as_object_mut().unwrap().remove("revert");
            for key in ["location", "projectID", "subpath", "revert"] {
                if let Some(value) = placement.get(key) {
                    session[key] = value.clone();
                }
            }
            reply(200, json!({"data":effective_session(session)}))
        }
        ("POST", "model") if api.catalog.configured() => {
            let model = match rpc(
                state,
                json!({"op":"session.model.set","sessionID":sid,"model":body["model"]}),
            )
            .await
            {
                Ok(model) => model,
                Err(status) => return failure(status, "Model selection failed"),
            };
            let mut session = session;
            session["model"] = model;
            session["time"]["updated"] = json!(now());
            if api
                .db
                .lock()
                .unwrap()
                .execute(
                    "UPDATE tui_sessions SET data=? WHERE id=?",
                    params![session.to_string(), sid],
                )
                .is_err()
            {
                return failure(503, "Storage unavailable");
            }
            Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap()
        }
        ("POST", "agent") | ("POST", "model") => {
            if action == "agent" && body["agent"] != "rust"
                || action == "model" && body["model"] != api.model()
            {
                return failure(400, "Unsupported selection");
            }
            reply(204, Value::Null)
        }
        ("POST", "view") => reply(204, Value::Null),
        ("GET", "terminal") => reply(200, json!({"data":[]})),
        ("GET", "message") => {
            let params = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
            let order = params.query_pairs().find(|(key, _)| key == "order");
            let descending = match order.as_ref().map(|(_, value)| value.as_ref()) {
                Some("asc") => false,
                None | Some("desc") => true,
                _ => return failure(400, "Invalid message order"),
            };
            let native = match rpc(state, json!({"op":"session.history","sessionID":sid})).await {
                Ok(native) => native,
                Err(status) => return failure(status, "History unavailable"),
            };
            let snapshot = {
                let db = api.db.lock().unwrap();
                projection_rows(
                    &db,
                    "SELECT id,data FROM tui_messages WHERE session=? ORDER BY rowid",
                    sid,
                )
                .and_then(|messages| {
                    projection_rows(
                        &db,
                        "SELECT id,data FROM tui_items WHERE session=? ORDER BY rowid",
                        sid,
                    )
                    .and_then(|admissions| {
                        let shutdowns = if api.coding {
                            projection_rows(&db, "SELECT id,json_object('id',id) FROM tui_shutdown_spans WHERE session=?", sid)?
                        } else { Vec::new() };
                        Ok((messages, admissions, shutdowns))
                    })
                })
            };
            let (messages, admissions, shutdowns) = match snapshot {
                Ok(snapshot) => snapshot,
                Err(()) => return failure(503, "History unavailable"),
            };
            let mut authoritative = Vec::new();
            let ids = native["messages"]
                .as_array()
                .into_iter()
                .flatten()
                .filter(|message| message["role"] == "user")
                .filter_map(|message| message["itemID"].as_str())
                .collect::<Vec<_>>();
            let mut position = 0;
            while position < ids.len() {
                let end = (position + 128).min(ids.len());
                let page = match rpc(
                    state,
                    json!({"op":"session.admission.page",
                    "sessionID":sid,"itemIDs":&ids[position..end]}),
                )
                .await
                {
                    Ok(page) => page,
                    Err(status) => return failure(status, "History unavailable"),
                };
                let count = page["next"].as_u64().unwrap_or(0) as usize;
                let events = if count == 0 {
                    match rpc(
                        state,
                        json!({"op":"session.admission.get","sessionID":sid,
                        "itemID":ids[position],"history":true}),
                    )
                    .await
                    {
                        Ok(event) => vec![event],
                        Err(status) => return failure(status, "History unavailable"),
                    }
                } else {
                    match page["items"].as_array() {
                        Some(items) if items.len() == count && count <= end - position => {
                            items.clone()
                        }
                        _ => return failure(503, "History unavailable"),
                    }
                };
                position += events.len();
                for event in events.into_iter().filter(|event| !event.is_null()) {
                    let mut admission = admission_value(&event);
                    if let Some(user) = event.get("_delivered_user") {
                        admission["time"] = user["time"].clone();
                        admission["_user"] = user.clone();
                    }
                    authoritative.push(admission);
                }
            }
            let notices = match rpc(
                state,
                json!({"op":"session.restartNotice.list","sessionID":sid}),
            )
            .await
            {
                Ok(notices) => notices,
                Err(status) => return failure(status, "History unavailable"),
            };
            let data = reconcile_history(
                &native,
                &messages,
                &admissions,
                &authoritative,
                &session,
                &notices,
                &shutdowns,
            );
            let Ok(mut data) = data else {
                return failure(503, "History unavailable");
            };
            if descending {
                data.reverse();
            }
            reply(200, json!({"data":data,"cursor":{}}))
        }
        ("GET", "inbox") => {
            let native = match rpc(state, json!({"op":"session.inbox.list","sessionID":sid})).await
            {
                Ok(v) => v,
                Err(status) => return failure(status, "Inbox unavailable"),
            };
            let mut data = Vec::new();
            for item in native.as_array().into_iter().flatten() {
                let id = item["itemID"].as_str().unwrap_or("");
                match admission(state, api, sid, id).await {
                    Ok(Some(mut receipt)) => {
                        receipt["delivery"] = item["delivery"].clone();
                        data.push(receipt);
                    }
                    Ok(None) => {}
                    Err(status) => return failure(status, "Inbox unavailable"),
                }
            }
            reply(200, json!({"data":data}))
        }
        ("POST", "wait") if wait => {
            // Waiting must leave admission available for replies and interruption.
            drop(_admission);
            match rpc(state, json!({"op":"session.awaitIdle","sessionID":sid})).await {
                Ok(_) => Response::builder()
                    .status(204)
                    .body(Full::new(Bytes::new()).boxed_unsync())
                    .unwrap(),
                Err(409) => failure(503, "Wait capacity unavailable"),
                Err(status) => failure(status, "Wait failed"),
            }
        }
        ("POST", "interrupt") => match rpc(
            state,
            json!({"op":"session.interrupt","sessionID":sid,"awaitSettlement":true}),
        )
        .await
        {
            Ok(result) => reply(200, result),
            Err(status) => failure(status, "Interrupt failed"),
        },
        ("POST", "compact" | "move") => {
            let delivery = body
                .get("delivery")
                .and_then(Value::as_str)
                .unwrap_or("steer");
            if !matches!(delivery, "queue" | "steer")
                || body.get("delivery").is_some_and(|value| !value.is_string())
            {
                return failure(400, "Invalid delivery");
            }
            if action == "move" {
                if let Some(directory) = body["directory"]
                    .as_str()
                    .map(str::trim)
                    .filter(|directory| std::path::Path::new(directory).is_absolute())
                {
                    let path = std::path::Path::new(directory);
                    // Preserve native M4 validation for paths outside its access boundary.
                    if (api.worktree_access)(path) {
                        let message = match std::fs::metadata(path) {
                            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                                Some(format!("Directory does not exist: {directory}"))
                            }
                            Ok(info) if !info.is_dir() => {
                                Some(format!("Not a directory: {directory}"))
                            }
                            _ => None,
                        };
                        if let Some(message) = message {
                            return reply(
                                400,
                                json!({"_tag":"InvalidRequestError","message":message}),
                            );
                        }
                    }
                }
            }
            let item = match if action == "move" {
                None
            } else {
                body.get("id")
            } {
                Some(Value::String(value)) if !value.is_empty() => value.clone(),
                Some(_) => return failure(400, "Invalid item ID"),
                None => api.id("inbox"),
            };
            let result = match rpc(state,json!({"op":"session.control.admit","sessionID":sid,"itemID":item,"type":if action=="compact" {"compaction"} else {"move"},"directory":body["directory"],"delivery":delivery})).await {
                Ok(event)=>event,
                Err(status)=>return failure(status,"Control admission failed"),
            };
            if result.is_null() && action == "move" {
                return Response::builder()
                    .status(204)
                    .body(Full::new(Bytes::new()).boxed_unsync())
                    .unwrap();
            }
            let event = &result["event"];
            let seq = event["durable"]["seq"].as_u64().unwrap();
            api.advance_sequence(seq);
            api.save_sequence(seq);
            if result["admitted"] == true {
                let _ = api.events.send(event.to_string());
            }
            if action == "compact" {
                let mut value = admission_value(event);
                value["delivery"] = result["delivery"].clone();
                return reply(200, json!({"data":value}));
            }
            Response::builder()
                .status(204)
                .body(Full::new(Bytes::new()).boxed_unsync())
                .unwrap()
        }
        ("POST", "prompt") => {
            if body.get("metadata").is_some_and(|value| !value.is_object()) {
                return failure(400, "Invalid metadata");
            }
            if ["attachments", "files", "agents", "skills"]
                .iter()
                .any(|key| {
                    body.get(*key)
                        .is_some_and(|v| v.as_array().is_none_or(|a| !a.is_empty()))
                })
            {
                return failure(501, "Attachments unsupported");
            }
            let item = match body.get("id") {
                Some(Value::String(v)) if !v.is_empty() => v.clone(),
                Some(_) => return failure(400, "Invalid item ID"),
                None => api.id("msg"),
            };
            match admission(state, api, sid, &item).await {
                Ok(Some(value)) if value["type"] != "user" => {
                    return failure(409, "Item type conflict")
                }
                Ok(Some(value)) => return reply(200, json!({"data":value})),
                Ok(None) => {}
                Err(status) => return failure(status, "Admission storage unavailable"),
            }
            let Some(text) = body["text"]
                .as_str()
                .filter(|v| !v.is_empty() && v.len() <= 65536)
            else {
                return failure(400, "Text must contain 1 to 65536 bytes");
            };
            let delivery = body
                .get("delivery")
                .and_then(Value::as_str)
                .unwrap_or("steer");
            if !["steer", "queue"].contains(&delivery)
                || body.get("resume").is_some_and(|v| !v.is_boolean())
            {
                return failure(400, "Invalid delivery");
            }
            let active = rpc(state, json!({"op":"session.execution.active"}))
                .await
                .unwrap_or(json!([]));
            if active.as_array().is_some_and(|sessions| {
                sessions.len() >= api.max_active_sessions
                    && !sessions.iter().any(|session| session == sid)
            }) {
                return failure(409, "Native execution already active");
            }
            // The native admission is authoritative. A retry after projection failure
            // returns its original payload and event identity, without admitting again.
            let mut request = json!({"op":"session.enqueue","sessionID":sid,"itemID":item,
                "text":text,"admission":true,"delivery":delivery,
                "admissionSeq":api.sequence.fetch_add(1, Ordering::SeqCst)});
            if let Some(metadata) = body.get("metadata") {
                request["metadata"] = metadata.clone();
            }
            let event = match rpc(state, request).await {
                Ok(event) => event,
                Err(status) => return failure(status, "Admission failed"),
            };
            if let Some(seq) = event["durable"]["seq"].as_u64() {
                api.advance_sequence(seq);
                api.save_sequence(seq);
            }
            let value = admission_value(&event);
            // This sidecar is only a projection. Its failure cannot undo or reject
            // the committed native admission; reads recover from the native event.
            let _ = api.db.lock().unwrap().execute(
                "INSERT INTO tui_items VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data",
                params![item, sid, value.to_string()],
            );
            if event.get("legacy").is_some() {
                return reply(200, json!({"data":value}));
            }
            let _ = api.events.send(event.to_string());
            if body["resume"] != false
                && rpc(state, json!({"op":"session.wake","sessionID":sid}))
                    .await
                    .is_err()
            {
                eprintln!("warning: committed prompt advisory wake unavailable");
            }
            reply(200, json!({"data":value}))
        }
        _ => failure(501, "Unsupported operation"),
    }
}

pub(super) async fn job_route(state: &Arc<State>, request: Request<Incoming>) -> Response<Body> {
    let auth = if state.tui.is_some() {
        basic(&state.token)
    } else {
        format!("Bearer {}", state.token)
    };
    if request.headers().get_all("authorization").iter().count() != 1
        || request
            .headers()
            .get("authorization")
            .and_then(|value| value.to_str().ok())
            != Some(auth.as_str())
    {
        return failure(401, "Unauthorized");
    }
    if request.headers().contains_key("origin") {
        return failure(403, "Forbidden");
    }
    if request.method() != "GET" {
        return failure(405, "Method not allowed");
    }
    let query = reqwest::Url::parse(&format!(
        "http://localhost/?{}",
        request.uri().query().unwrap_or("")
    ))
    .unwrap();
    let mut filters = BTreeMap::new();
    for (key, value) in query.query_pairs() {
        if !matches!(
            key.as_ref(),
            "sessionID" | "kind" | "status" | "descendants"
        ) || filters.insert(key.to_string(), value.to_string()).is_some()
        {
            return failure(400, "Invalid input");
        }
    }
    let descendants = filters
        .get("descendants")
        .is_some_and(|value| value == "true");
    if descendants && state.tui.is_none() {
        return failure(501, "Descendant jobs are not supported");
    }
    if filters
        .get("descendants")
        .is_some_and(|value| value != "false" && value != "true")
        || filters.get("kind").is_some_and(|value| {
            !matches!(value.as_str(), "shell" | "subagent" | "image" | "codemode")
        })
        || filters.get("status").is_some_and(|value| {
            !matches!(
                value.as_str(),
                "running" | "completed" | "error" | "cancelled"
            )
        })
    {
        return failure(400, "Invalid input");
    }
    if let Some(session) = filters.get("sessionID") {
        if session.is_empty() {
            return failure(400, "Invalid input");
        }
        if let Err(status) = rpc(state, json!({"op":"session.history","sessionID":session})).await {
            return failure(status, "Unknown session");
        }
    }
    let items = match opencode_rust::job::list(&state.profile) {
        Ok(items) => items,
        Err(_) => return failure(503, "Job storage failed"),
    };
    if descendants && filters.contains_key("sessionID") {
        let Some(api) = &state.tui else {
            return failure(501, "Descendant jobs are not supported");
        };
        let db = api.db.lock().unwrap();
        let mut owned = Vec::new();
        for item in items {
            let Some(mut current) = item["sessionID"].as_str().map(str::to_owned) else {
                return failure(501, "Job ownership unavailable");
            };
            let mut seen = std::collections::HashSet::new();
            loop {
                if filters.get("sessionID") == Some(&current) {
                    owned.push(item);
                    break;
                }
                if !seen.insert(current.clone()) {
                    return failure(501, "Job ownership unavailable");
                }
                let session = match raw_session(&db, &current) {
                    Ok(Some(session)) if session.is_object() => session,
                    Ok(None) => return failure(501, "Job ownership unavailable"),
                    _ => return failure(503, "Session storage failed"),
                };
                match session.get("parentID") {
                    None | Some(Value::Null) => break,
                    Some(Value::String(parent)) if !parent.is_empty() => current = parent.clone(),
                    _ => return failure(501, "Job ownership unavailable"),
                }
            }
        }
        return reply(
            200,
            json!({"data":owned.into_iter().filter(|item| filters.iter().all(|(key,value)| matches!(key.as_str(), "sessionID" | "descendants") || item[key].as_str() == Some(value.as_str()))).collect::<Vec<_>>()}),
        );
    }
    reply(
        200,
        json!({"data":items.into_iter().filter(|item| filters.iter().all(|(key,value)| key == "descendants" || item[key].as_str() == Some(value.as_str()))).collect::<Vec<_>>()}),
    )
}

// NumberFromString uses JavaScript Number, followed by Event.Seq's safe integer
// constraint. Keep its numeric spellings (including empty, exponent and radix).
fn log_cursor(input: &str) -> Option<u64> {
    let input = input.trim_matches(|ch| matches!(ch, '\u{0009}'..='\u{000d}' | '\u{0020}' | '\u{00a0}' | '\u{1680}' | '\u{2000}'..='\u{200a}' | '\u{2028}' | '\u{2029}' | '\u{202f}' | '\u{205f}' | '\u{3000}' | '\u{feff}'));
    let number = if input.is_empty() {
        0.0
    } else if let Some((digits, radix)) =
        [("0x", 16), ("0b", 2), ("0o", 8)]
            .iter()
            .find_map(|(prefix, radix)| {
                input
                    .to_ascii_lowercase()
                    .strip_prefix(prefix)
                    .map(|digits| (digits.to_owned(), *radix))
            })
    {
        if digits.is_empty() {
            return None;
        }
        digits.chars().try_fold(0.0, |value, digit| {
            digit
                .to_digit(radix)
                .map(|digit| value * f64::from(radix) + f64::from(digit))
        })?
    } else {
        input.parse::<f64>().ok()?
    };
    (number.is_finite()
        && number.fract() == 0.0
        && (0.0..=9_007_199_254_740_991.0).contains(&number))
    .then_some(number as u64)
}

async fn log_page(
    state: &Arc<State>,
    session: &str,
    after: Option<u64>,
    through: Option<u64>,
    fragment: Option<(u64, u64)>,
) -> Result<Value, u16> {
    let mut request = json!({"op":"session.log.page","sessionID":session});
    if let Some(after) = after {
        request["after"] = json!(after);
    }
    if let Some(through) = through {
        request["through"] = json!(through);
    }
    if let Some((seq, offset)) = fragment {
        request["fragmentSeq"] = json!(seq);
        request["offset"] = json!(offset);
    }
    rpc(state, request).await
}

struct LogRead {
    state: Arc<State>,
    session: String,
    after: Option<u64>,
    watermark: Option<u64>,
    follow: bool,
    replay: bool,
    more: bool,
    events: std::collections::VecDeque<Value>,
    fragment: Option<Value>,
    offset: Option<(u64, u64)>,
}

pub(super) async fn session_log_route(
    state: &Arc<State>,
    request: Request<Incoming>,
) -> Response<Body> {
    let auth = if state.tui.is_some() {
        basic(&state.token)
    } else {
        format!("Bearer {}", state.token)
    };
    if request.headers().get_all("authorization").iter().count() != 1
        || request
            .headers()
            .get("authorization")
            .and_then(|value| value.to_str().ok())
            != Some(auth.as_str())
    {
        return failure(401, "Unauthorized");
    }
    if request.headers().contains_key("origin") {
        return failure(403, "Forbidden");
    }
    if request.method() != "GET" {
        return failure(405, "Method not allowed");
    }
    let Some(session) = request
        .uri()
        .path()
        .strip_prefix("/api/experimental/session/")
        .and_then(|path| path.strip_suffix("/log"))
        .filter(|session| !session.is_empty() && !session.contains('/'))
    else {
        return failure(404, "Unknown route");
    };
    let query = reqwest::Url::parse(&format!(
        "http://localhost/?{}",
        request.uri().query().unwrap_or("")
    ))
    .unwrap();
    let mut params = BTreeMap::new();
    for (key, value) in query.query_pairs() {
        if !matches!(key.as_ref(), "after" | "follow")
            || params.insert(key.to_string(), value.to_string()).is_some()
        {
            return failure(400, "Invalid log query");
        }
    }
    let after = match params.get("after") {
        Some(value) => match log_cursor(value) {
            Some(value) => Some(value),
            None => return failure(400, "Invalid log cursor"),
        },
        None => None,
    };
    let follow = match params.get("follow").map(String::as_str) {
        None | Some("false") => false,
        Some("true") => true,
        _ => return failure(400, "Invalid log follow"),
    };
    let page = match log_page(state, session, after, None, None).await {
        Ok(page) => page,
        Err(status) => return failure(status, "Session log unavailable"),
    };
    let read = LogRead {
        state: state.clone(),
        session: session.to_owned(),
        after,
        follow,
        replay: true,
        watermark: page["watermark"].as_u64(),
        more: page["more"] == true,
        fragment: page.get("fragment").cloned(),
        offset: None,
        events: page["events"]
            .as_array()
            .cloned()
            .unwrap_or_default()
            .into(),
    };
    // No producer task or volatile subscription: backpressure retains one bounded
    // page. Dropping this body also drops its timer/RPC and PendingWait resources.
    let body = stream::unfold(read, |mut read| async move {
        loop {
            if read.state.stopping.load(Ordering::SeqCst) {
                return None;
            }
            if let Some(event) = read.events.pop_front() {
                read.after = event["seq"].as_u64();
                let mut bytes = b"data: ".to_vec();
                bytes.extend(STANDARD.decode(event["body"].as_str()?).ok()?);
                bytes.extend_from_slice(b"\n\n");
                return Some((Ok::<_, Infallible>(Frame::data(Bytes::from(bytes))), read));
            }
            if let Some(fragment) = read.fragment.take() {
                let seq = fragment["seq"].as_u64()?;
                let mut bytes = if fragment["start"] == 0 {
                    b"data: ".to_vec()
                } else {
                    Vec::new()
                };
                bytes.extend(STANDARD.decode(fragment["body"].as_str()?).ok()?);
                if fragment["last"] == true {
                    bytes.extend_from_slice(b"\n\n");
                    read.after = Some(seq);
                    read.offset = None;
                } else {
                    read.offset = Some((seq, fragment["offset"].as_u64()?));
                }
                return Some((Ok(Frame::data(Bytes::from(bytes))), read));
            }
            if read.replay && !read.more {
                read.replay = false;
                let mut marker = json!({"type":"log.synced","aggregateID":read.session});
                if let Some(seq) = read.watermark {
                    marker["seq"] = json!(seq);
                }
                return Some((
                    Ok(Frame::data(Bytes::from(format!("data: {marker}\n\n")))),
                    read,
                ));
            }
            if !read.replay && !read.follow {
                return None;
            }
            // Durable polling starts strictly after the last emitted seq, even
            // when a commit occurred during replay or while the client was slow.
            let through = if read.replay { read.watermark } else { None };
            match log_page(&read.state, &read.session, read.after, through, read.offset).await {
                Ok(page) => {
                    read.more = page["more"] == true;
                    read.fragment = page.get("fragment").cloned();
                    read.events = page["events"]
                        .as_array()
                        .cloned()
                        .unwrap_or_default()
                        .into();
                    if read.events.is_empty() && read.fragment.is_none() && !read.replay {
                        tokio::time::sleep(Duration::from_millis(100)).await;
                    }
                }
                Err(409) => tokio::time::sleep(Duration::from_millis(100)).await,
                Err(_) => return None,
            }
        }
    });
    Response::builder()
        .header("content-type", "text/event-stream")
        .header("cache-control", "no-cache")
        .body(StreamBody::new(body).boxed_unsync())
        .unwrap()
}
