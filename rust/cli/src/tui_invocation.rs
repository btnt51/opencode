//! Validation and native admission for command and skill invocations.
use super::{admission_value, failure, reply, rpc, Api, Body, State};
use http::Response;
use http_body_util::{BodyExt, Full};
use hyper::body::Bytes;
use rusqlite::params;
use serde_json::{json, Value};
use std::sync::{atomic::Ordering, Arc};

pub(super) fn matches(path: &str) -> bool {
    path.strip_prefix("/api/session/").is_some_and(|path| {
        path.split_once('/')
            .is_some_and(|(_, action)| action == "command")
    }) || path
        .strip_prefix("/api/experimental/session/")
        .is_some_and(|path| {
            path.split_once('/')
                .is_some_and(|(_, action)| action == "skill")
        })
}

pub(super) async fn route(
    state: &Arc<State>,
    api: &Api,
    sid: &str,
    action: &str,
    body: &Value,
) -> Response<Body> {
    if let Err(message) = validate(action, body) {
        return reply(
            400,
            json!({"_tag":"InvalidRequestError","message":message,"kind":"Payload"}),
        );
    }
    if action == "skill" {
        let id = body["id"].as_str().unwrap();
        let skill = api
            .discovery
            .skills
            .lock()
            .unwrap()
            .iter()
            .find(|skill| skill["id"] == id)
            .cloned();
        let Some(skill) = skill else {
            return reply(
                404,
                json!({"_tag":"SkillNotFoundError","skill":id,"message":format!("Skill not found: {id}")}),
            );
        };
        let request = json!({"op":"session.skill.admit","sessionID":sid,"messageID":api.id("msg"),"skill":id,"name":skill["name"],"text":skill["content"],"resume":body["resume"] != false});
        if let Err(status) = rpc(state, request).await {
            return failure(status, "Skill admission failed");
        }
        return empty();
    }
    let name = body["name"].as_str().unwrap();
    if !api
        .discovery
        .commands
        .iter()
        .any(|command| command["name"] == name)
    {
        return reply(
            404,
            json!({"_tag":"CommandNotFoundError","command":name,"message":format!("Command not found: {name}")}),
        );
    }
    let Some(template) = api.discovery.templates.get(name).and_then(Value::as_str) else {
        return failure(501, "Command execution unsupported");
    };
    if let Some(agent) = api
        .discovery
        .command_agents
        .get(name)
        .and_then(Value::as_str)
    {
        if !api.agents().iter().any(|entry| entry["id"] == agent) {
            return reply(
                500,
                json!({"_tag":"CommandExecutionError","command":name,"message":format!("Agent not found: {agent}")}),
            );
        }
    }
    if let Some(skills) = body["skills"].as_array() {
        let available = api.discovery.skills.lock().unwrap();
        if skills.iter().any(|attachment| {
            !available
                .iter()
                .any(|skill| skill["id"] == attachment["id"])
        }) {
            return reply(
                500,
                json!({"_tag":"CommandExecutionError","command":name,"message":""}),
            );
        }
    }
    if ["files", "agents", "skills"]
        .iter()
        .any(|key| body[*key].as_array().is_some_and(|items| !items.is_empty()))
    {
        return failure(501, "Attachments unsupported");
    }
    if name == "goal" && api.discovery.builtin_commands.contains(name) {
        if let Err(status) = rpc(
            state,
            json!({"op":"session.goal.start","sessionID":sid,"text":body["text"]}),
        )
        .await
        {
            return failure(status, "Goal admission failed");
        }
        return empty();
    }
    let text = body["text"].as_str().unwrap();
    let rendered = if api.discovery.builtin_commands.contains(name) {
        crate::command_render::builtin(
            template,
            text,
            api.project["directory"].as_str().unwrap_or(&api.directory),
        )
    } else {
        match crate::command_render::render(template, text) {
            Some(rendered) => rendered,
            None => {
                if !api.discovery.trusted_commands.contains(name) {
                    return failure(403, "Command execution not permitted");
                }
                match rpc(state, json!({"op":"session.command.render","sessionID":sid,"name":name,"template":template,"text":text})).await {
                    Ok(value) => match value.as_str() { Some(text) => text.to_owned(), None => return failure(400, "Command execution failed") },
                    Err(_) => return failure(403, "Command execution not permitted"),
                }
            }
        }
    };
    let item = api.id("msg");
    let delivery = body["delivery"].as_str().unwrap_or("steer");
    let event = match rpc(state, json!({"op":"session.enqueue","sessionID":sid,"itemID":item,"text":rendered,"admission":true,"delivery":delivery,"admissionSeq":api.sequence.fetch_add(1, Ordering::SeqCst)})).await {
        Ok(event) => event,
        Err(status) => return failure(status, "Command admission failed"),
    };
    if let Some(seq) = event["durable"]["seq"].as_u64() {
        api.advance_sequence(seq);
        api.save_sequence(seq);
    }
    let value = admission_value(&event);
    let _ = api.db.lock().unwrap().execute("INSERT INTO tui_items VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data", params![item,sid,value.to_string()]);
    if event.get("legacy").is_none() {
        let _ = api.events.send(event.to_string());
    }
    if rpc(state, json!({"op":"session.wake","sessionID":sid}))
        .await
        .is_err()
    {
        eprintln!("warning: committed command advisory wake unavailable");
    }
    empty()
}
fn empty() -> Response<Body> {
    Response::builder()
        .status(204)
        .body(Full::new(Bytes::new()).boxed_unsync())
        .unwrap()
}
fn error(expected: &str, path: &str) -> String {
    format!("{expected}\n  at {path}")
}
fn required(
    value: &Value,
    key: &str,
    path: &str,
    expected: &str,
    valid: impl FnOnce(&Value) -> bool,
) -> Result<(), String> {
    let path = format!("{path}[{}]", json!(key));
    let Some(value) = value.get(key) else {
        return Err(error("Missing key", &path));
    };
    if !valid(value) {
        return Err(error(expected, &path));
    }
    Ok(())
}
fn validate(action: &str, body: &Value) -> Result<(), String> {
    if !body.is_object() {
        return Err("Expected object".into());
    }
    if action == "skill" {
        required(body, "id", "", "Expected Skill.ID", Value::is_string)?;
        if body
            .get("resume")
            .is_some_and(|value| !value.is_null() && !value.is_boolean())
        {
            return Err(error("Expected boolean | null", "[\"resume\"]"));
        }
        return Ok(());
    }
    required(body, "name", "", "Expected string", Value::is_string)?;
    required(body, "text", "", "Expected string", Value::is_string)?;
    for (key, identifier, field, expected) in [
        (
            "files",
            "PromptInput.FileAttachment",
            "uri",
            "Expected string",
        ),
        (
            "agents",
            "Prompt.AgentAttachment",
            "name",
            "Expected string",
        ),
        (
            "skills",
            "PromptInput.SkillAttachment",
            "id",
            "Expected Skill.ID",
        ),
    ] {
        let Some(items) = body.get(key) else { continue };
        let path = format!("[{}]", json!(key));
        let Some(items) = items.as_array() else {
            return Err(error("Expected array", &path));
        };
        for (index, item) in items.iter().enumerate() {
            let path = format!("{path}[{index}]");
            if !item.is_object() {
                return Err(error(&format!("Expected {identifier}"), &path));
            }
            required(item, field, &path, expected, Value::is_string)?;
            if key == "files" {
                if let Some(source) = item.get("source") {
                    let source_path = format!("{path}[\"source\"]");
                    if !source.is_object()
                        || !matches!(source["type"].as_str(), Some("inline" | "uri"))
                    {
                        return Err(error("Expected Prompt.FileSource", &source_path));
                    }
                    if source["type"] == "uri" {
                        required(
                            source,
                            "uri",
                            &source_path,
                            "Expected string",
                            Value::is_string,
                        )?;
                    }
                }
                for key in ["name", "description"] {
                    if item.get(key).is_some_and(|value| !value.is_string()) {
                        return Err(error("Expected string", &format!("{path}[{}]", json!(key))));
                    }
                }
            }
            if let Some(mention) = item.get("mention") {
                let path = format!("{path}[\"mention\"]");
                if !mention.is_object() {
                    return Err(error("Expected Prompt.Mention", &path));
                }
                required(mention, "start", &path, "Expected number", Value::is_number)?;
                required(mention, "end", &path, "Expected number", Value::is_number)?;
                required(mention, "text", &path, "Expected string", Value::is_string)?;
            }
        }
    }
    if body
        .get("delivery")
        .is_some_and(|value| !value.is_null() && !matches!(value.as_str(), Some("queue" | "steer")))
    {
        return Err(error("Expected Session.Inbox.Delivery", "[\"delivery\"]"));
    }
    Ok(())
}
