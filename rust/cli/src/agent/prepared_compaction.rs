//! Prepared HTTP model requests use the same Location plugin owner as other Session hooks.
use super::{selection, Bridge, Config, Json, Result};
use opencode_rust::session_execution::CancelSignal;
use rusqlite::Connection;
use serde_json::{json, Value};
use std::sync::{Arc, Mutex};

pub(super) fn input(
    c: &Config,
    session: &str,
    messages: Vec<Json>,
    tools: &Value,
    kind: &str,
) -> Result<Value> {
    let (system, history) = conversation(messages)?;
    let definitions = tools.as_array().ok_or("PROVIDER_PROTOCOL")?.iter().map(|tool| {
        Ok((tool["function"]["name"].as_str().ok_or("PROVIDER_PROTOCOL")?.to_owned(),json!({"description":tool["function"]["description"].as_str().unwrap_or(""),"input":tool["function"]["parameters"]})))
    }).collect::<Result<serde_json::Map<String,Value>>>()?;
    Ok(
        json!({"route":c.model_route,"kind":kind,"baseURL":c.url.as_str(),"headers":{"x-opencode-session-id":session},"event":{"sessionID":session,"agent":"m2a","model":{"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}},"system":system,"messages":history,"options":{"maxTokens":256},"tools":definitions}}),
    )
}

pub(super) async fn call(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    session: &str,
    operation: &str,
    mut input: Value,
    cancel: CancelSignal,
) -> Result<Value> {
    let (selected, model) = {
        let db = db.lock().unwrap();
        input["nativeSession"] = native_snapshot(c, &db, session)?;
        input["captureError"] = json!(
            c.tui_compat
                && c.logical
                && c.instructions.is_some()
                && super::plugin_storage::goal(&db, session)?["status"] == "active"
        );
        (
            selection(&db, session)?,
            crate::model_selection::resolve(&db, &c.catalog, session)?,
        )
    };
    if let Some(model) = &model {
        crate::model_selection::prepare(model, &mut input)?;
        input["nativeSession"]["model"] = model.public.clone();
        input["nativeSession"]["agent"] = json!(model.agent);
    }
    let selected = if selected.is_null() {
        json!({"mode":"effect","paths":[]})
    } else {
        selected
    };
    let request = json!({"op":operation,"input":input,"timeoutMs":c.timeout});
    let result = if c.max_active_sessions > 1 {
        Bridge::shared_call(bridge, c, &selected, request, cancel.clone()).await
    } else {
        let mut bridge = bridge.lock().await;
        let instance = bridge.instance(c, &selected).await?;
        let mut request = request;
        if let Some(instance) = instance {
            request["instance"] = json!(instance);
        }
        bridge
            .cancellable_call(request, cancel.clone(), "session.retry.cancel")
            .await
    };
    if cancel.is_cancelled() {
        return Err("INTERRUPTED");
    }
    result.map(|mut result| {
        if let Some(model) = model {
            result["provenance"]["model"] = model.public;
            result["provenance"]["agent"] = json!(model.agent);
        }
        result
    })
}

pub(super) async fn compact(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    session: &str,
    input: Value,
    cancel: CancelSignal,
) -> std::result::Result<Value, opencode_rust::session_step::SessionError> {
    let error = |message: &'static str| opencode_rust::session_step::SessionError {
        r#type: "provider.error".into(),
        message: message.into(),
        status: None,
    };
    let (original, lead, tail_start) = {
        let db = db.lock().unwrap();
        let original = super::raw_messages(&db, session).map_err(error)?;
        let model = json!({"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}});
        let (boundary, lead) =
            super::session_storage::native_window(&db, session, &model, &original)
                .map_err(error)?
                .unwrap_or_default();
        let suffix = super::normalize_provider_messages(
            &db,
            session,
            true,
            c.tui_compat,
            true,
            original[boundary..].to_vec(),
        )
        .map_err(error)?;
        let (_, suffix) = conversation(suffix).map_err(error)?;
        let tail_start = input["event"]["messages"]
            .as_array()
            .ok_or_else(|| error("PROVIDER_PROTOCOL"))?
            .len()
            .saturating_sub(suffix.len());
        let lead = lead
            .into_iter()
            .map(|message| message.well_formed().value())
            .collect::<Result<Vec<_>>>()
            .map_err(error)?;
        (original, lead, tail_start)
    };
    bounded_requests(
        c,
        db,
        bridge,
        session,
        CompactionHistory {
            draft: input,
            original: &original,
            lead: &lead,
            tail_start,
            overflow: false,
        },
        cancel,
    )
    .await
    .map_err(|value| opencode_rust::session_step::SessionError {
        r#type: value["type"].as_str().unwrap_or("provider.error").into(),
        message: value["message"]
            .as_str()
            .unwrap_or("Compaction failed")
            .into(),
        status: value["status"]
            .as_u64()
            .and_then(|status| u16::try_from(status).ok()),
    })
}

async fn send_prepared(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    session: &str,
    prepared: Value,
    policy: &mut CompactionRetry,
    cancel: CancelSignal,
) -> std::result::Result<Value, opencode_rust::session_step::SessionError> {
    use opencode_rust::session_compaction::{self, Request, Route};
    let error = |message: &'static str| opencode_rust::session_step::SessionError {
        r#type: "provider.error".into(),
        message: message.into(),
        status: None,
    };
    let route = match c.model_route.as_deref() {
        Some("openai-responses") => Route::OpenAIResponses,
        Some("xai-responses") => Route::XAIResponses,
        _ => Route::OpenAIChat,
    };
    if let Some(result) = prepared.get("result") {
        return Ok(
            json!({"mechanism":"hook","summary":result["summary"],"native":result["native"],"metadata":result["metadata"],"tokens":result["tokens"]}),
        );
    }
    let event = &prepared["event"];
    let wire = session_compaction::prepare(
        &Request {
            route,
            model: c.model.clone(),
            base_url: prepared["baseURL"]
                .as_str()
                .ok_or_else(|| error("BRIDGE_FAILED"))?
                .into(),
            messages: event["messages"]
                .as_array()
                .ok_or_else(|| error("BRIDGE_FAILED"))?
                .clone(),
        },
        event["system"]
            .as_array()
            .ok_or_else(|| error("BRIDGE_FAILED"))?,
        &event["tools"],
        &event["options"],
    )?;
    let mut headers = prepared["headers"].clone();
    headers["content-type"] = json!("application/json");
    loop {
        let response = call(c,db,bridge,session,"model.http",json!({"scope":{"sessionID":session,"agent":event["agent"],"model":event["model"],"kind":"compaction"},"url":wire.url,"headers":headers,"body":wire.body.to_string()}),cancel.clone()).await.map_err(error)?;
        let (mut failure, message) = if let Some(failure) = response.get("failure") {
            (
                crate::retry::Failure::new(
                    "PROVIDER_FAILED",
                    if failure["type"] == "provider.timeout" {
                        crate::retry::Class::Timeout
                    } else {
                        crate::retry::Class::Transport
                    },
                    reqwest::header::HeaderMap::new(),
                    true,
                ),
                failure["message"]
                    .as_str()
                    .unwrap_or("Provider transport failed")
                    .to_owned(),
            )
        } else {
            let status = response["status"]
                .as_u64()
                .and_then(|status| u16::try_from(status).ok())
                .ok_or_else(|| error("BRIDGE_FAILED"))?;
            let body = response["body"]
                .as_str()
                .ok_or_else(|| error("BRIDGE_FAILED"))?;
            if (200..300).contains(&status) {
                let mut result = session_compaction::decode(route, status, body)?;
                let prices = c
                    .catalog
                    .find(&event["model"])
                    .and_then(|model| model.get("cost"))
                    .unwrap_or(&Value::Null);
                opencode_rust::session_usage::record(&mut result, prices);
                return Ok(result);
            }
            let parsed = serde_json::from_str::<Value>(body).ok();
            let message = parsed
                .as_ref()
                .and_then(|value| {
                    value["error"]["message"]
                        .as_str()
                        .or_else(|| value["message"].as_str())
                })
                .unwrap_or(body);
            let classified = crate::retry::classify(Some(status), message, body, parsed.as_ref());
            let payload = classified != crate::retry::Class::Context
                && (status == 413
                    || [
                        "request entity too large",
                        "payload too large",
                        "request too large",
                    ]
                    .iter()
                    .any(|pattern| {
                        format!("{message}\n{body}")
                            .to_ascii_lowercase()
                            .contains(pattern)
                    }));
            if classified == crate::retry::Class::Context || payload {
                return Err(opencode_rust::session_step::SessionError {
                    r#type: if payload {
                        "provider.payload-too-large"
                    } else {
                        "provider.context-overflow"
                    }
                    .into(),
                    message: message.to_owned(),
                    status: Some(status),
                });
            }
            let mut headers = reqwest::header::HeaderMap::new();
            if let Some(values) = response["headers"].as_object() {
                for (name, value) in values {
                    if let (Ok(name), Some(value)) = (
                        reqwest::header::HeaderName::from_bytes(name.as_bytes()),
                        value.as_str(),
                    ) {
                        if let Ok(value) = reqwest::header::HeaderValue::from_str(value) {
                            headers.insert(name, value);
                        }
                    }
                }
            }
            let mut failure =
                crate::retry::Failure::new("PROVIDER_FAILED", classified, headers, true);
            failure.status = Some(status);
            (failure, message.to_owned())
        };
        if failure.class == crate::retry::Class::Timeout {
            failure.eligible = false;
        }
        let mut typed = super::logical::failure(&failure, false).error;
        typed.message = message;
        if !retry_compaction(
            c,
            db,
            bridge,
            event,
            policy,
            (&failure, &typed),
            cancel.clone(),
        )
        .await?
        {
            return Err(typed);
        }
    }
}

struct CompactionRetry {
    attempts: u32,
}

async fn retry_compaction(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    event: &Value,
    policy: &mut CompactionRetry,
    rejected: (
        &crate::retry::Failure,
        &opencode_rust::session_step::SessionError,
    ),
    cancel: CancelSignal,
) -> std::result::Result<bool, opencode_rust::session_step::SessionError> {
    let (failure, error) = rejected;
    if policy.attempts >= 10 || cancel.is_cancelled() {
        return Ok(false);
    }
    policy.attempts += 1;
    let delay = opencode_rust::session_step::scheduled_delay(policy.attempts)
        .max(crate::retry::hint(failure).ceil() as u64);
    let selected = selection(
        &db.lock().unwrap(),
        event["sessionID"].as_str().unwrap_or(""),
    )
    .map_err(|message| opencode_rust::session_step::SessionError {
        r#type: "provider.error".into(),
        message: message.into(),
        status: None,
    })?;
    let selected = if selected.is_null() {
        json!({"mode":"effect","paths":[]})
    } else {
        selected
    };
    let decision = if failure.retryable() {
        json!({"retry":true,"delay":delay})
    } else {
        json!({"retry":false})
    };
    let mut request = json!({"op":"session.retry","event":{"sessionID":event["sessionID"],"agent":event["agent"],"model":event["model"],"error":{"type":error.r#type,"message":error.message},"attempt":policy.attempts+1,"decision":decision},"timeoutMs":c.timeout});
    if let Some(status) = error.status {
        request["event"]["error"]["status"] = json!(status);
    }
    let result = {
        let mut bridge = bridge.lock().await;
        let instance = bridge.instance(c, &selected).await.map_err(|message| {
            opencode_rust::session_step::SessionError {
                r#type: "provider.error".into(),
                message: message.into(),
                status: None,
            }
        })?;
        if let Some(instance) = instance {
            request["instance"] = json!(instance);
        }
        bridge.retry_call(request, cancel.clone()).await
    }
    .map_err(|message| opencode_rust::session_step::SessionError {
        r#type: "provider.error".into(),
        message: message.into(),
        status: None,
    })?;
    if cancel.is_cancelled() || result["decision"]["retry"] != true {
        return Ok(false);
    }
    let delay = result["decision"]["delay"]
        .as_f64()
        .filter(|delay| delay.is_finite() && *delay >= 0.0)
        .map(|delay| delay.ceil() as u64)
        .unwrap_or(delay);
    tokio::select! { _ = cancel.cancelled() => Ok(false), _ = tokio::time::sleep(std::time::Duration::from_millis(delay)) => Ok(!cancel.is_cancelled()) }
}

pub(super) async fn recover_overflow(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    session: &str,
    tools: &Value,
    cancel: CancelSignal,
) -> Result<bool> {
    if cancel.is_cancelled() {
        return Ok(false);
    }
    let model = json!({"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}});
    let (original, draft, lead, tail_start, operation) = {
        let db = db.lock().unwrap();
        let original = super::raw_messages(&db, session)?;
        let replay = super::session_storage::native_window(&db, session, &model, &original)?;
        let (boundary, lead) = replay.unwrap_or_default();
        let suffix = super::normalize_provider_messages(
            &db,
            session,
            true,
            c.tui_compat,
            true,
            original[boundary..].to_vec(),
        )?;
        let (_, suffix) = conversation(suffix)?;
        let mut messages = super::provider_messages_for_model(c, &db, session)?;
        if c.instructions.is_some() {
            if let Some(baseline) = super::instructions::baseline(&db, session)? {
                messages.insert(0, baseline);
            }
        }
        let draft = input(c, session, messages, tools, "compaction")?;
        let tail_start = draft["event"]["messages"]
            .as_array()
            .ok_or("PROVIDER_PROTOCOL")?
            .len()
            .saturating_sub(suffix.len());
        let lead = lead
            .into_iter()
            .map(|message| message.well_formed().value())
            .collect::<Result<Vec<_>>>()?;
        let operation: String = db
            .query_row("SELECT 'auto_' || lower(hex(randomblob(16)))", [], |row| {
                row.get(0)
            })
            .map_err(|_| "STORAGE_FAILED")?;
        let mut started =
            super::session_storage::control::begin_auto_compaction(&db, session, &operation)?;
        started["event"] = started["type"].clone();
        started["sessionID"] = json!(session);
        super::emit(started);
        (original, draft, lead, tail_start, operation)
    };
    let outcome = bounded_requests(
        c,
        db,
        bridge,
        session,
        CompactionHistory {
            draft,
            original: &original,
            lead: &lead,
            tail_start,
            overflow: true,
        },
        cancel.clone(),
    )
    .await;
    if let Ok(result) = &outcome {
        super::session_storage::control::record_compaction_usage(
            &db.lock().unwrap(),
            session,
            &operation,
            result,
        )?;
    }
    let outcome = if cancel.is_cancelled() {
        Err(json!({"type":"compaction.interrupted","message":"Compaction was interrupted"}))
    } else {
        outcome.and_then(|mut result| {
            if result["mechanism"] != "hook" {
                result["nativeMessages"] = native_window(&original, &result).map_err(
                    |message| json!({"type":"provider.invalid-output","message":message}),
                )?;
            }
            Ok(result)
        })
    };
    let succeeded = outcome.is_ok();
    let mut event = {
        let mut db = db.lock().unwrap();
        let transaction = db.transaction().map_err(|_| "STORAGE_FAILED")?;
        let event = super::session_storage::control::finish_auto_compaction(
            &transaction,
            session,
            &operation,
            model,
            super::session_storage::history_boundary(&original),
            outcome,
        )?;
        if succeeded {
            super::instructions::advance_epoch(&transaction, session, original.len())?;
        }
        transaction.commit().map_err(|_| "STORAGE_FAILED")?;
        event
    };
    event["event"] = event["type"].clone();
    event["sessionID"] = json!(session);
    super::emit(event);
    Ok(succeeded)
}

struct CompactionHistory<'a> {
    draft: Value,
    original: &'a [Json],
    lead: &'a [Value],
    tail_start: usize,
    overflow: bool,
}

async fn bounded_requests(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    session: &str,
    history: CompactionHistory<'_>,
    cancel: CancelSignal,
) -> std::result::Result<Value, Value> {
    let prepared = call(
        c,
        db,
        bridge,
        session,
        "model.prepare",
        history.draft,
        cancel.clone(),
    )
    .await
    .map_err(|message| json!({"type":"provider.error","message":message}))?;
    let messages = prepared["event"]["messages"]
        .as_array()
        .ok_or_else(
            || json!({"type":"provider.invalid-output","message":"Missing compaction messages"}),
        )?
        .clone();
    let estimated = estimate_request(&prepared["event"]);
    let measured = reported_prompt(
        history.original,
        if c.model_route.as_deref() == Some("xai-responses") {
            "xai"
        } else {
            "openai"
        },
    );
    let size = measured.map_or(estimated, |(anchor, tokens)| {
        let tail = history.original[anchor + 1..].to_vec();
        tokens
            + conversation(tail).map_or(0, |(_, messages)| {
                messages.iter().map(estimate_message).sum::<usize>()
            })
    });
    let mut target = if history.overflow {
        170_000.min((size as f64 * 0.85).floor() as usize)
    } else {
        usize::MAX
    };
    let mut as_text = false;
    let mut policy = CompactionRetry { attempts: 0 };
    let mut rejected = None;
    let mut shrink = [0.85, 0.70, 0.50, 0.35].into_iter();
    loop {
        if cancel.is_cancelled() {
            return Err(
                json!({"type":"compaction.interrupted","message":"Compaction was interrupted"}),
            );
        }
        let flatten = |budget| {
            shrink_transcript(
                &messages[history.tail_start.min(messages.len())..],
                history.lead,
                &prepared["event"]["system"],
                budget,
            )
        };
        let transcript = if prepared.get("result").is_none()
            && (as_text || rejected.is_some() || estimated > target)
        {
            flatten(target).or_else(|| {
                if rejected.is_none() && as_text {
                    return flatten(usize::MAX);
                }
                None
            })
        } else {
            None
        };
        let (request, flattened) = match transcript {
            Some(transcript) => {
                let mut request = prepared.clone();
                request["event"]["messages"] = Value::Array(transcript);
                request["event"]["tools"] = json!({});
                (request, true)
            }
            None if rejected.is_some() || as_text => {
                return Err(
                    json!({"type":"compaction.failed","message":"The compaction request cannot be reduced further without losing the latest exchange or checkpoint"}),
                );
            }
            None => (prepared.clone(), false),
        };
        let request_size = estimate_request(&request["event"]);
        match send_prepared(c, db, bridge, session, request, &mut policy, cancel.clone()).await {
            Ok(result) => return Ok(result),
            Err(error) if error.r#type == "provider.payload-too-large" && !flattened => {
                as_text = true;
            }
            Err(error)
                if error.r#type == "provider.context-overflow"
                    || error.r#type == "provider.payload-too-large" =>
            {
                let Some(factor) = shrink.next() else {
                    return Err(compaction_error(error));
                };
                target = (*rejected.get_or_insert(request_size) as f64 * factor).floor() as usize;
            }
            Err(error) => return Err(compaction_error(error)),
        }
    }
}

fn compaction_error(error: opencode_rust::session_step::SessionError) -> Value {
    let mut value = json!({"type":error.r#type,"message":error.message});
    if let Some(status) = error.status {
        value["status"] = json!(status);
    }
    value
}

fn reported_prompt(original: &[Json], provider: &str) -> Option<(usize, usize)> {
    original
        .iter()
        .enumerate()
        .rev()
        .find_map(|(index, message)| {
            let value = message.clone().well_formed().value().ok()?;
            if value["role"] != "assistant"
                || value["model"]["providerID"] != provider
                || !value["error"].is_null()
                || value["finish"] == "error"
            {
                return None;
            }
            let usage = value.get("usage")?.as_object()?;
            let number = |name| usage.get(name).and_then(Value::as_u64).unwrap_or(0) as usize;
            let input = usage
                .get("inputTokens")
                .and_then(Value::as_u64)
                .map_or_else(
                    || {
                        number("nonCachedInputTokens")
                            + number("cacheReadInputTokens")
                            + number("cacheWriteInputTokens")
                    },
                    |value| value as usize,
                );
            let output = usage
                .get("outputTokens")
                .and_then(Value::as_u64)
                .map_or_else(
                    || number("visibleOutputTokens") + number("reasoningTokens"),
                    |value| value as usize,
                );
            (input > 0).then_some((index, input + output))
        })
}

fn estimate_text(text: &str) -> usize {
    (text.encode_utf16().count() + 2) / 4
}

fn estimate_request(event: &Value) -> usize {
    let tools = event["tools"].as_object().map_or(0, |tools| {
        tools
            .iter()
            .map(|(name, tool)| {
                estimate_text(&format!(
                    "{}{}{}",
                    name,
                    tool["description"].as_str().unwrap_or(""),
                    tool["input"]
                ))
            })
            .sum::<usize>()
    });
    tools
        + event["system"].as_array().map_or(0, |system| {
            system
                .iter()
                .map(|part| estimate_text(part["text"].as_str().unwrap_or("")))
                .sum::<usize>()
        })
        + event["messages"].as_array().map_or(0, |messages| {
            messages.iter().map(estimate_message).sum::<usize>()
        })
}

fn estimate_message(message: &Value) -> usize {
    message["content"].as_array().map_or(0, |parts| {
        parts
            .iter()
            .map(|part| match part["type"].as_str() {
                Some("text" | "reasoning") => estimate_text(part["text"].as_str().unwrap_or("")),
                Some("compaction") => estimate_text(part["text"].as_str().unwrap_or("")),
                Some("tool-call") => estimate_text(&format!(
                    "{}{}",
                    part["name"].as_str().unwrap_or(""),
                    part["input"]
                )),
                Some("tool-result") => estimate_text(&part["result"]["value"].to_string()),
                Some("media") => {
                    let media = &part["media"];
                    let mime = media["source"]["mediaType"]
                        .as_str()
                        .or_else(|| media["mediaType"].as_str())
                        .unwrap_or("");
                    if mime.starts_with("image/") {
                        1500
                    } else if mime == "application/pdf" {
                        2000
                    } else {
                        0
                    }
                }
                _ => 0,
            })
            .sum()
    })
}

fn shrink_transcript(
    messages: &[Value],
    lead: &[Value],
    system: &Value,
    target: usize,
) -> Option<Vec<Value>> {
    let mut groups: Vec<Vec<&Value>> = Vec::new();
    for message in messages {
        if message["role"] == "user" || groups.is_empty() {
            groups.push(Vec::new());
        }
        groups.last_mut()?.push(message);
    }
    let render = |group: &[&Value], level| {
        group
            .iter()
            .map(|message| flatten_message(message, level))
            .filter(|text| !text.is_empty())
            .collect::<Vec<_>>()
            .join("\n")
    };
    let mut exchanges = groups
        .into_iter()
        .filter_map(|group| {
            let text = render(&group, 0);
            (!text.is_empty()).then_some((group, text))
        })
        .collect::<Vec<_>>();
    if exchanges.is_empty() {
        return None;
    }
    let note = |count| {
        if count == 0 {
            String::new()
        } else {
            format!(
                "[{count} older {} omitted]\n\n",
                if count == 1 { "exchange" } else { "exchanges" }
            )
        }
    };
    let fixed = estimate_request(&json!({"system":system,"messages":lead}))
        + estimate_text(&note(exchanges.len()));
    let room = target.checked_sub(fixed)?;
    let size = |text: &str| {
        if text.is_empty() {
            0
        } else {
            estimate_text(text) + 1
        }
    };
    let mut total = exchanges.iter().map(|(_, text)| size(text)).sum::<usize>();
    let last = exchanges.len() - 1;
    for level in 1..5 {
        if total <= room {
            break;
        }
        for (index, (group, text)) in exchanges.iter_mut().enumerate() {
            if total <= room {
                break;
            }
            let rendered = render(group, level);
            if index == last && rendered.is_empty() {
                continue;
            }
            total = total - size(text) + size(&rendered);
            *text = rendered;
        }
    }
    if total > room {
        return None;
    }
    let omitted = exchanges.iter().filter(|(_, text)| text.is_empty()).count();
    let text = exchanges
        .iter()
        .map(|(_, text)| text.as_str())
        .filter(|text| !text.is_empty())
        .collect::<Vec<_>>()
        .join("\n\n");
    let mut result = lead.to_vec();
    result.push(json!({"role":"user","content":[{"type":"text","text":note(omitted)+&text}]}));
    Some(result)
}

fn flatten_message(message: &Value, level: usize) -> String {
    if message["role"] == "system" || level == 4 || level >= 3 && message["role"] != "user" {
        return String::new();
    }
    message["content"]
        .as_array()
        .map_or_else(String::new, |parts| {
            parts
                .iter()
                .filter_map(|part| match part["type"].as_str() {
                    Some("text") => {
                        let text = part["text"].as_str().filter(|text| !text.is_empty())?;
                        Some(format!(
                            "[{}]: {}",
                            if message["role"] == "user" {
                                "User"
                            } else {
                                "Assistant"
                            },
                            if level >= 3 {
                                clip_transcript(text)
                            } else {
                                text.to_owned()
                            }
                        ))
                    }
                    Some("media") if level < 3 => {
                        let media = &part["media"];
                        Some(format!(
                            "[{} omitted]",
                            media["source"]["mediaType"]
                                .as_str()
                                .or_else(|| media["mediaType"].as_str())
                                .unwrap_or("media")
                        ))
                    }
                    Some("tool-call") if level < 3 => {
                        let input = part["input"].to_string();
                        Some(format!(
                            "[Assistant tool call]: {}({})",
                            part["name"].as_str().unwrap_or(""),
                            if level >= 2 {
                                clip_transcript(&input)
                            } else {
                                input
                            }
                        ))
                    }
                    Some("tool-result") if level < 3 => {
                        let result = &part["result"];
                        let label = if result["type"] == "error" {
                            "Tool error"
                        } else {
                            "Tool result"
                        };
                        if level >= 2 {
                            return Some(format!("[{label} omitted]"));
                        }
                        let output = result["value"]
                            .as_str()
                            .map(str::to_owned)
                            .unwrap_or_else(|| result["value"].to_string());
                        Some(format!(
                            "[{label}]: {}",
                            if level >= 1 {
                                clip_transcript(&output)
                            } else {
                                output
                            }
                        ))
                    }
                    _ => None,
                })
                .collect::<Vec<_>>()
                .join("\n")
        })
}

fn clip_transcript(text: &str) -> String {
    if text.encode_utf16().count() <= 2000 {
        return text.to_owned();
    }
    let chars = text.chars().collect::<Vec<_>>();
    if chars.len() <= 2000 {
        return text.to_owned();
    }
    format!(
        "{}\n[… {} characters omitted …]\n{}",
        chars[..1000].iter().collect::<String>(),
        chars.len() - 2000,
        chars[chars.len() - 1000..].iter().collect::<String>()
    )
}

fn native_snapshot(c: &Config, db: &Connection, session: &str) -> Result<Value> {
    let placement = super::session_storage::control::placement(db, session)?;
    let mut messages = super::raw_messages(db, session)?
        .into_iter()
        .map(|message| message.well_formed().value())
        .collect::<Result<Vec<_>>>()?;
    let (created,updated): (Option<u64>,Option<u64>) = db.query_row("SELECT MIN(created),MAX(created) FROM (SELECT CAST(json_extract(event,'$.created') AS INTEGER) AS created FROM admission_events WHERE session=?1 UNION ALL SELECT CAST(json_extract(event,'$.created') AS INTEGER) FROM inbox_events WHERE session=?1)",[session],|row| Ok((row.get(0)?,row.get(1)?))).map_err(|_| "STORAGE_FAILED")?;
    // A skill or synthetic instruction can start a Session without inbox admission.
    // Authoritative history carries its actual creation time.
    let skill_times = || {
        messages
            .iter()
            .filter(|message| message["type"] == "skill" || message["type"] == "synthetic")
            .filter_map(|message| message["time"]["created"].as_u64())
    };
    let created = created
        .or_else(|| skill_times().min())
        .ok_or("STORAGE_FAILED")?;
    let updated = updated
        .or_else(|| skill_times().max())
        .ok_or("STORAGE_FAILED")?;
    messages.extend(super::session_storage::compaction_usage(db, session)?.into_iter().map(|data| json!({"usage":{"nonCachedInputTokens":data["tokens"]["input"],"visibleOutputTokens":data["tokens"]["output"],"reasoningTokens":data["tokens"]["reasoning"],"cacheReadInputTokens":data["tokens"]["cache"]["read"],"cacheWriteInputTokens":data["tokens"]["cache"]["write"]},"cost":data["cost"]})));
    let usages = messages
        .iter()
        .filter_map(|message| message.get("usage"))
        .collect::<Vec<_>>();
    let sum = |canonical: &str, legacy: &str| {
        usages
            .iter()
            .map(|usage| {
                usage[canonical]
                    .as_f64()
                    .or_else(|| usage[legacy].as_f64())
                    .unwrap_or(0.0)
                    .max(0.0)
            })
            .sum::<f64>()
    };
    let read = sum("cacheReadInputTokens", "cached_tokens");
    let write = sum("cacheWriteInputTokens", "cache_write_tokens");
    let reasoning = sum("reasoningTokens", "reasoning_tokens");
    let input = usages
        .iter()
        .map(|usage| {
            usage["nonCachedInputTokens"].as_f64().unwrap_or_else(|| {
                (usage["inputTokens"]
                    .as_f64()
                    .or_else(|| usage["prompt_tokens"].as_f64())
                    .unwrap_or(0.0)
                    - usage["cacheReadInputTokens"].as_f64().unwrap_or(0.0)
                    - usage["cacheWriteInputTokens"].as_f64().unwrap_or(0.0))
                .max(0.0)
            })
        })
        .sum::<f64>();
    let output = usages
        .iter()
        .map(|usage| {
            usage["visibleOutputTokens"].as_f64().unwrap_or_else(|| {
                (usage["outputTokens"]
                    .as_f64()
                    .or_else(|| usage["completion_tokens"].as_f64())
                    .unwrap_or(0.0)
                    - usage["reasoningTokens"].as_f64().unwrap_or(0.0))
                .max(0.0)
            })
        })
        .sum::<f64>();
    let cost = messages
        .iter()
        .filter_map(|message| {
            message["cost"]
                .as_f64()
                .or_else(|| message["usage"]["cost"].as_f64())
        })
        .sum::<f64>();
    let mut snapshot = json!({"id":session,"projectID":placement["projectID"].as_str().unwrap_or("prj_rust"),"agent":"m2a","model":{"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}},"location":placement["location"],"time":{"created":created,"updated":updated},"cost":cost,"tokens":{"input":input,"output":output,"reasoning":reasoning,"cache":{"read":read,"write":write}}});
    if let Some(subpath) = placement.get("subpath") {
        snapshot["subpath"] = subpath.clone();
    }
    Ok(snapshot)
}

fn conversation(messages: Vec<Json>) -> Result<(Vec<Value>, Vec<Value>)> {
    let mut system = Vec::new();
    let mut history = Vec::new();
    for message in messages {
        let message = message.well_formed().value()?;
        let role = message["role"].as_str().ok_or("PROVIDER_PROTOCOL")?;
        if role == "system"
            && message["type"] != "instructions"
            && history.is_empty()
            && message["content"].is_string()
        {
            system.push(json!({"type":"text","text":message["content"].as_str().ok_or("PROVIDER_PROTOCOL")?}));
            continue;
        }
        if role == "tool" && message["content"].is_string() {
            let value = message["content"].as_str().ok_or("PROVIDER_PROTOCOL")?;
            history.push(json!({"role":"tool","content":[{"type":"tool-result","id":message["tool_call_id"],"name":message["name"],"result":{"type":"text","value":value}}]}));
            continue;
        }
        let mut content = match &message["content"] {
            Value::String(text) if !text.is_empty() => vec![json!({"type":"text","text":text})],
            Value::String(_) | Value::Null => Vec::new(),
            Value::Array(parts) => parts.clone(),
            _ => return Err("PROVIDER_PROTOCOL"),
        };
        if let Some(calls) = message["tool_calls"].as_array() {
            for call in calls {
                let arguments: Value = serde_json::from_str(
                    call["function"]["arguments"]
                        .as_str()
                        .ok_or("PROVIDER_PROTOCOL")?,
                )
                .map_err(|_| "PROVIDER_PROTOCOL")?;
                content.push(json!({"type":"tool-call","id":call["id"],"name":call["function"]["name"],"input":arguments}));
            }
        }
        let mut canonical = json!({"role":role,"content":content});
        if let Some(id) = message.get("id").or_else(|| message.get("itemID")) {
            canonical["id"] = id.clone();
        }
        if let Some(metadata) = message.get("providerMetadata") {
            canonical["providerMetadata"] = metadata.clone();
        }
        history.push(canonical);
    }
    Ok((system, history))
}

pub(super) fn native_window(original: &[Json], result: &Value) -> Result<Value> {
    if result["mechanism"] == "endpoint" {
        return result["replacement"]
            .as_array()
            .cloned()
            .map(Value::Array)
            .ok_or("PROVIDER_PROTOCOL");
    }
    let users = original
        .iter()
        .filter(|message| {
            message.get("role").is_some_and(|role| role.is("user"))
                && !message.get("type").is_some_and(|kind| {
                    kind.is("synthetic") || kind.is("instructions") || kind.is("compaction")
                })
        })
        .cloned()
        .collect();
    let (_, mut retained) = conversation(users)?;
    let mut budget = 0;
    let mut start = retained.len();
    while start > 0 {
        let size = retained[start - 1]["content"]
            .as_array()
            .ok_or("PROVIDER_PROTOCOL")?
            .iter()
            .map(|part| {
                if let Some(text) = part["text"].as_str() {
                    return (text.encode_utf16().count() + 2) / 4;
                }
                let mime = part["media"]["mediaType"]
                    .as_str()
                    .or_else(|| part["media"]["source"]["mediaType"].as_str())
                    .unwrap_or("")
                    .to_ascii_lowercase();
                if mime.starts_with("image/") {
                    1500
                } else if mime == "application/pdf" {
                    2000
                } else {
                    0
                }
            })
            .sum::<usize>();
        if budget + size > 15_000 {
            break;
        }
        budget += size;
        start -= 1;
    }
    retained.drain(..start);
    retained.push(json!({"role":"assistant","content":[result["checkpoint"]]}));
    Ok(Value::Array(retained))
}
