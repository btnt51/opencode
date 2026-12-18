//! Native goal instructions and isolated reviews of the current conversation.
use super::{
    append, plugin_storage, prepared_compaction, provider_messages_for_model, raw_messages, retry,
    session_storage, Bridge, Config, Json, Result,
};
use opencode_rust::session_execution::CancelSignal;
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use std::sync::{Arc, Mutex};

const KICKOFF: &str = include_str!("../../assets/goal/kickoff.txt");
const CONTINUATION: &str = include_str!("../../assets/goal/continuation.txt");
const JUDGE: &str = include_str!("../../assets/goal/judge.txt");
const REMINDER: &str = include_str!("../../assets/goal/reminder.txt");
const MAX_STALLS: u64 = 3;
const MAX_ROUNDS: u64 = 50;

fn identity() -> Result<String> {
    use ring::rand::SecureRandom;
    use std::fmt::Write;
    let mut bytes = [0u8; 16];
    ring::rand::SystemRandom::new()
        .fill(&mut bytes)
        .map_err(|_| "STORAGE_FAILED")?;
    let mut text = String::with_capacity(32);
    for byte in bytes {
        write!(&mut text, "{byte:02x}").map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(text)
}
fn space(character: char) -> bool {
    matches!(character, '\u{0009}'..='\u{000d}' | ' ' | '\u{00a0}' | '\u{1680}' | '\u{2000}'..='\u{200a}' | '\u{2028}' | '\u{2029}' | '\u{202f}' | '\u{205f}' | '\u{3000}' | '\u{feff}')
}
fn escaped(text: &str) -> String {
    text.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
}
fn render(template: &str, values: &[(&str, &str)]) -> String {
    static PLACEHOLDER: std::sync::LazyLock<regex::Regex> =
        std::sync::LazyLock::new(|| regex::Regex::new(r"\$\{(\w+)\}").unwrap());
    PLACEHOLDER
        .replace_all(template, |captures: &regex::Captures<'_>| {
            values
                .iter()
                .find(|(key, _)| *key == &captures[1])
                .map_or_else(|| captures[0].to_owned(), |(_, value)| (*value).to_owned())
        })
        .into_owned()
}
fn save(db: &Connection, session: &str, state: &Value) -> Result<()> {
    db.execute("INSERT INTO plugin_storage VALUES ('opencode.goal',?,?) ON CONFLICT(plugin_id,key) DO UPDATE SET value=excluded.value",params![format!("session:{session}"),state.to_string()]).map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}
fn synthetic(
    db: &Connection,
    session: &str,
    state: &Value,
    text: String,
    description: Option<String>,
) -> Result<()> {
    let mut message = json!({"id":format!("msg_goal_{}",identity()?),"type":"synthetic","text":text,"metadata":{"source":"goal","goalID":state["id"]},"time":{"created":retry::now()}});
    if let Some(description) = description {
        message["description"] = json!(description);
    }
    append(db, session, vec![message])
}
pub(super) fn start(db: &Connection, session: &str, text: &str) -> Result<()> {
    let trimmed = text.trim_matches(space);
    let objective = [('"', '"'), ('\'', '\''), ('“', '”'), ('‘', '’')]
        .into_iter()
        .find_map(|(start, end)| {
            trimmed
                .strip_prefix(start)
                .and_then(|text| text.strip_suffix(end))
        })
        .unwrap_or(trimmed)
        .trim_matches(space);
    if objective.is_empty() || objective.encode_utf16().count() > 4000 {
        return Err("INVALID_REQUEST");
    }
    let state = json!({"id":identity()?,"objective":objective,"status":"active","rounds":0,"maxRounds":MAX_ROUNDS,"boot":std::process::id().to_string(),"updatedAt":retry::now()});
    save(db, session, &state)?;
    let line = objective
        .split(space)
        .filter(|part| !part.is_empty())
        .collect::<Vec<_>>()
        .join(" ");
    let description = if line.chars().count() > 120 {
        format!("{}…", line.chars().take(119).collect::<String>())
    } else {
        line
    };
    synthetic(
        db,
        session,
        &state,
        render(KICKOFF, &[("objective", &escaped(objective))]),
        Some(format!("Goal: {description}")),
    )
}
pub(super) fn remind(db: &Connection, session: &str, messages: &mut Vec<Json>) -> Result<()> {
    let goal = plugin_storage::goal(db, session)?;
    if goal["status"] != "active" {
        return Ok(());
    }
    let objective = escaped(goal["objective"].as_str().ok_or("STORAGE_FAILED")?);
    let block = format!("<untrusted_objective>\n{objective}\n</untrusted_objective>");
    if messages.iter().any(|message| message.get("role").is_some_and(|role| role.is("user")) && message.get("content").is_some_and(|content| match content { Json::String(text) => String::from_utf16_lossy(text).contains(&block), Json::Array(parts) => parts.iter().any(|part| matches!(part.get("text"),Some(Json::String(text)) if String::from_utf16_lossy(text).contains(&block))), _ => false })) { return Ok(()); }
    let at = if messages
        .last()
        .is_some_and(|message| message.get("role").is_some_and(|role| role.is("user")))
    {
        messages.len() - 1
    } else {
        messages.len()
    };
    messages.insert(
        at,
        Json::from_value(
            &json!({"role":"user","content":render(REMINDER,&[("objective",&objective)])}),
        ),
    );
    Ok(())
}
// Inspect the visible native window before provider normalization removes metadata.
// A goal marker outside that window counts as progress, matching compacted context.
fn used_tools(c: &Config, db: &Connection, session: &str, goal_id: &Value) -> Result<bool> {
    let original = raw_messages(db, session)?;
    let model = json!({"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}});
    let (length, mut visible) = if c.model_route.is_some() {
        session_storage::native_window(db, session, &model, &original)?.unwrap_or_default()
    } else {
        (0, Vec::new())
    };
    visible.extend(original[length..].iter().cloned());
    let visible = visible
        .into_iter()
        .map(|message| message.well_formed().value())
        .collect::<Result<Vec<_>>>()?;
    let start = visible.iter().rposition(|message| {
        (matches!(message["type"].as_str(), Some("synthetic" | "user"))
            || message["role"] == "user")
            && message["metadata"]["goalID"] == *goal_id
    });
    Ok(start.is_none_or(|start| {
        visible[start + 1..].iter().any(|message| {
            (message["role"] == "assistant" || message["type"] == "assistant")
                && (message["tool_calls"]
                    .as_array()
                    .is_some_and(|calls| !calls.is_empty())
                    || message["content"].as_array().is_some_and(|parts| {
                        parts
                            .iter()
                            .any(|part| matches!(part["type"].as_str(), Some("tool" | "tool-call")))
                    }))
        })
    }))
}
fn normalized_reason(text: &str) -> String {
    text.split(space)
        .filter(|part| !part.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
        .to_lowercase()
}
pub(super) fn failed(db: &Connection, session: &str, message: &str) -> Result<()> {
    let mut state = plugin_storage::goal(db, session)?;
    if state["status"] == "active" {
        state["status"] = json!("paused");
        state["reason"] = json!(format!("The session failed: {message}"));
        state["updatedAt"] = json!(retry::now());
        save(db, session, &state)?;
    }
    Ok(())
}
fn verdict(text: &str) -> Option<Value> {
    let start = text.find('{')?;
    let end = text.rfind('}')?;
    let value: Value = serde_json::from_str(text.get(start..=end)?).ok()?;
    (matches!(
        value["verdict"].as_str(),
        Some("done" | "continue" | "blocked" | "paused")
    ) && value["reason"].is_string()
        && value.get("next_step").is_none_or(Value::is_string))
    .then_some(value)
}
pub(super) async fn review(
    c: &Config,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    session: &str,
    cancel: CancelSignal,
) -> Result<bool> {
    let (state, mut messages) = {
        let db = db.lock().unwrap();
        let state = plugin_storage::goal(&db, session)?;
        if state["status"] != "active" {
            return Ok(false);
        }
        if state["rounds"].as_u64().unwrap_or(0)
            >= state["maxRounds"].as_u64().unwrap_or(MAX_ROUNDS)
        {
            let mut paused = state.clone();
            paused["status"] = json!("paused");
            paused["reason"] = json!(format!(
                "Reached the limit of {} rounds",
                state["maxRounds"].as_u64().unwrap_or(MAX_ROUNDS)
            ));
            paused["updatedAt"] = json!(retry::now());
            save(&db, session, &paused)?;
            return Ok(false);
        }
        (state, provider_messages_for_model(c, &db, session)?)
    };
    let objective = escaped(state["objective"].as_str().ok_or("STORAGE_FAILED")?);
    messages.push(Json::from_value(&json!({"role":"user","content":render(JUDGE,&[("objective",&objective),("background","No background shells are running."),("wait","")])})));
    let mut input = prepared_compaction::input(c, session, messages, &json!([]), "primary")?;
    input["toolChoice"] = json!("none");
    let mut parsed = None;
    for _ in 0..2 {
        let result = prepared_compaction::call(
            c,
            db,
            bridge,
            session,
            "model.execute",
            input.clone(),
            cancel.clone(),
        )
        .await?;
        if result["completed"] == false {
            return Err("PROVIDER_PROTOCOL");
        }
        parsed = result["content"].as_str().and_then(verdict);
        if parsed.is_some() {
            break;
        }
    }
    let db = db.lock().unwrap();
    if plugin_storage::goal(&db, session)? != state {
        return Ok(false);
    }
    let mut next = state.clone();
    let Some(verdict) = parsed else {
        next["status"] = json!("paused");
        next["reason"] = json!("The goal reviewer gave no usable verdict");
        next["updatedAt"] = json!(retry::now());
        save(&db, session, &next)?;
        return Ok(false);
    };
    let reason = verdict["reason"].as_str().ok_or("PROVIDER_PROTOCOL")?;
    next["reason"] = json!(reason);
    next["updatedAt"] = json!(retry::now());
    if verdict["verdict"] == "done" {
        next["status"] = json!("complete");
        save(&db, session, &next)?;
        return Ok(false);
    }
    if verdict["verdict"] != "continue" {
        next["status"] = json!("paused");
        save(&db, session, &next)?;
        return Ok(false);
    }
    let stalled = state["reason"]
        .as_str()
        .is_some_and(|previous| normalized_reason(previous) == normalized_reason(reason))
        || !used_tools(c, &db, session, &state["id"])?;
    let stalls = if stalled {
        state["stalls"].as_u64().unwrap_or(0) + 1
    } else {
        0
    };
    if stalls >= MAX_STALLS {
        next["status"] = json!("paused");
        next["reason"] = json!(format!("Not making progress: {reason}"));
        save(&db, session, &next)?;
        return Ok(false);
    }
    next["stalls"] = json!(stalls);
    next["rounds"] = json!(state["rounds"].as_u64().unwrap_or(0) + 1);
    save(&db, session, &next)?;
    let feedback = verdict["next_step"]
        .as_str()
        .filter(|text| !text.is_empty())
        .map_or_else(
            || reason.to_owned(),
            |step| format!("{reason}\nNext step: {step}"),
        );
    synthetic(
        &db,
        session,
        &next,
        render(
            CONTINUATION,
            &[("objective", &objective), ("feedback", &feedback)],
        ),
        None,
    )?;
    Ok(true)
}
