use super::{raw_messages, session_storage, Json, Result};
use rusqlite::Connection;
use serde_json::{json, Value};

pub(super) fn select(db: &Connection, session: &str, request: &Value) -> Result<Option<Value>> {
    if request.as_object().is_none_or(|object| {
        object
            .keys()
            .any(|key| !["id", "op", "sessionID", "from"].contains(&key.as_str()))
    }) || request
        .get("from")
        .is_some_and(|from| !super::identifier(from))
    {
        return Err("INVALID_REQUEST");
    }
    let messages = raw_messages(db, session)?;
    let selected = match request.get("from").and_then(Value::as_str) {
        Some(item) => Some(
            messages
                .iter()
                .position(|message| {
                    message.get("role").is_some_and(|role| role.is("user"))
                        && message.get("itemID").is_some_and(|id| id.is(item))
                })
                .ok_or("NOT_FOUND")?,
        ),
        None => messages.iter().rposition(|message| {
            message.get("role").is_some_and(|role| role.is("user"))
                && message.get("itemID").and_then(Json::text).is_some()
        }),
    };
    let moved: bool = db
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM inbox_events WHERE session=? AND kind='session.moved')",
            [session],
            |row| row.get(0),
        )
        .map_err(|_| "STORAGE_FAILED")?;
    if moved {
        return Err("INVALID_REQUEST");
    }
    let Some(selected) = selected else {
        return Ok(None);
    };
    let end = messages[selected + 1..]
        .iter()
        .position(|message| {
            message.get("role").is_some_and(|role| role.is("user"))
                && message.get("itemID").and_then(Json::text).is_some()
        })
        .map_or(messages.len(), |offset| selected + 1 + offset);
    let snapshots = messages[selected + 1..end]
        .iter()
        .filter(|message| message.get("role").is_some_and(|role| role.is("assistant")))
        .filter_map(|message| message.get("snapshot"))
        .collect::<Vec<_>>();
    let from = snapshots
        .iter()
        .find_map(|snapshot| snapshot.get("start").and_then(Json::text));
    let to = snapshots
        .iter()
        .rev()
        .find_map(|snapshot| snapshot.get("end").and_then(Json::text));
    match (from, to) {
        (None, None) => Ok(None),
        (Some(from), Some(to)) => Ok(Some(json!({
            "directory":session_storage::directory(db, session)?,
            "from":from,
            "to":to,
        }))),
        _ => Err("INVALID_REQUEST"),
    }
}
