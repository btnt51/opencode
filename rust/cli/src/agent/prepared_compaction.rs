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
    let selected = {
        let db = db.lock().unwrap();
        input["nativeSession"] = native_snapshot(c, &db, session)?;
        selection(&db, session)?
    };
    let selected = if selected.is_null() {
        json!({"mode":"effect","paths":[]})
    } else {
        selected
    };
    let mut bridge = bridge.lock().await;
    let instance = bridge.instance(c, &selected).await?;
    let mut request = json!({"op":operation,"input":input,"timeoutMs":c.timeout});
    if let Some(instance) = instance {
        request["instance"] = json!(instance);
    }
    let result = bridge
        .cancellable_call(request, cancel.clone(), "session.retry.cancel")
        .await;
    if cancel.is_cancelled() {
        return Err("INTERRUPTED");
    }
    result
}

pub(super) async fn compact(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    session: &str,
    input: Value,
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
    let prepared = call(
        c,
        db,
        bridge,
        session,
        "model.prepare",
        input,
        cancel.clone(),
    )
    .await
    .map_err(error)?;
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
    let response = call(c,db,bridge,session,"model.http",json!({"scope":{"sessionID":session,"agent":event["agent"],"model":event["model"],"kind":"compaction"},"url":wire.url,"headers":headers,"body":wire.body.to_string()}),cancel).await.map_err(error)?;
    let status = response["status"]
        .as_u64()
        .and_then(|status| u16::try_from(status).ok())
        .ok_or_else(|| error("BRIDGE_FAILED"))?;
    session_compaction::decode(
        route,
        status,
        response["body"]
            .as_str()
            .ok_or_else(|| error("BRIDGE_FAILED"))?,
    )
}

fn native_snapshot(c: &Config, db: &Connection, session: &str) -> Result<Value> {
    let placement = super::session_storage::control::placement(db, session)?;
    let mut messages = super::raw_messages(db, session)?
        .into_iter()
        .map(|message| message.well_formed().value())
        .collect::<Result<Vec<_>>>()?;
    let (created,updated): (u64,u64) = db.query_row("SELECT MIN(created),MAX(created) FROM (SELECT CAST(json_extract(event,'$.created') AS INTEGER) AS created FROM admission_events WHERE session=?1 UNION ALL SELECT CAST(json_extract(event,'$.created') AS INTEGER) FROM inbox_events WHERE session=?1)",[session],|row| Ok((row.get(0)?,row.get(1)?))).map_err(|_| "STORAGE_FAILED")?;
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
        .filter_map(|message| message["cost"].as_f64())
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
