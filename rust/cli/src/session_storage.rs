//! Shared private native Session store source for the binary and replay library.
use rusqlite::{params, Connection, OptionalExtension};
pub(crate) type Result<T> = std::result::Result<T, &'static str>;
#[path = "instruction_json.rs"]
pub(crate) mod instruction_json;
use instruction_json::Json;
#[path = "agent/event_log.rs"]
pub(crate) mod event_log;
#[path = "agent/projection.rs"]
pub(crate) mod projection;

// Native profiles bind every Session to the database's durable directory.
// Resolve through the Session each time execution starts, including legacy rows.
pub(crate) fn directory(db: &Connection, session: &str) -> Result<String> {
    db.query_row(
        "SELECT (SELECT directory FROM identity) FROM sessions WHERE id=?",
        [session],
        |row| row.get::<_, Option<String>>(0),
    )
    .optional()
    .map_err(|_| "STORAGE_FAILED")?
    .ok_or("NOT_FOUND")?
    .filter(|directory| !directory.is_empty())
    .ok_or("STORAGE_FAILED")
}

pub(crate) fn raw_messages(db: &Connection, session: &str) -> Result<Vec<Json>> {
    let raw = db
        .query_row(
            "SELECT history FROM sessions WHERE id=?",
            [session],
            |row| row.get::<_, String>(0),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?
        .ok_or("NOT_FOUND")?;
    match instruction_json::parse(raw.as_bytes()).map_err(|_| "STORAGE_FAILED")? {
        Json::Array(messages) => Ok(messages),
        _ => Err("STORAGE_FAILED"),
    }
}
pub(crate) fn append_json(db: &Connection, id: &str, messages: Vec<Json>) -> Result<()> {
    let mut all = raw_messages(db, id)?;
    for mut message in messages {
        message.set("seq", Json::Number((all.len() + 1) as f64));
        all.push(message);
    }
    let raw = Json::Array(all).compact();
    if raw.len() > 512 * 1024 {
        return Err("LIMIT_EXCEEDED");
    }
    db.execute("UPDATE sessions SET history=? WHERE id=?", params![raw, id])
        .map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}

pub(crate) fn released(db: &Connection, item: &str) -> Result<bool> {
    db.query_row(
        "SELECT EXISTS(SELECT 1 FROM items WHERE id=?1 AND pending=-1 AND EXISTS(SELECT 1 FROM inbox_events cancelled WHERE cancelled.item=?1 AND cancelled.session=items.session AND cancelled.kind='session.inbox.cancelled' AND cancelled.seq>COALESCE((SELECT seq FROM admission_events WHERE item=?1),0)))",
        [item], |row| row.get(0),
    ).map_err(|_| "STORAGE_FAILED")
}
