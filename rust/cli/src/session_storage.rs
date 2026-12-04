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

// Explicit Session placement overrides the legacy database directory.
// Resolve through the Session each time execution starts, including legacy rows.
pub(crate) fn directory(db: &Connection, session: &str) -> Result<String> {
    let placed: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name='session_locations')", [], |row| row.get(0)).map_err(|_| "STORAGE_FAILED")?;
    db.query_row(
        if placed { "SELECT COALESCE((SELECT directory FROM session_locations WHERE session=?1),(SELECT directory FROM identity)) FROM sessions WHERE id=?1" } else { "SELECT (SELECT directory FROM identity) FROM sessions WHERE id=?1" },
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

// Preserve the cancelled generation before replacing its current read model.
pub(crate) fn retire_cancelled(db: &Connection, item: &str) -> Result<()> {
    db.execute(
        "INSERT INTO inbox_events SELECT item,session,seq,'session.inbox.enqueued',event FROM admission_events WHERE item=?",
        [item],
    ).map_err(|_| "STORAGE_FAILED")?;
    db.execute("DELETE FROM admission_events WHERE item=?", [item])
        .map_err(|_| "STORAGE_FAILED")?;
    db.execute("DELETE FROM items WHERE id=?", [item])
        .map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}

// Keep adapter identity separate from the model-visible native restart notice.
pub(crate) fn append_restart_notice(db: &Connection, session: &str) -> Result<()> {
    db.execute_batch("CREATE TABLE IF NOT EXISTS restart_notices(session TEXT NOT NULL, seq INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(session,seq)); SAVEPOINT restart_notice;")
        .map_err(|_| "STORAGE_FAILED")?;
    let saved = (|| {
        let seq = raw_messages(db, session)?.len() + 1;
        let id: String = db
            .query_row("SELECT 'msg_' || lower(hex(randomblob(16)))", [], |row| {
                row.get(0)
            })
            .map_err(|_| "STORAGE_FAILED")?;
        let created = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_err(|_| "STORAGE_FAILED")?
            .as_millis() as u64;
        let text = "The server restarted while you were working. Continue from where you left off without repeating completed work.";
        let value = serde_json::json!({"seq":seq,"id":id,"type":"synthetic","metadata":{"notice":"restart"},"description":"Continuing after restart","text":text,"time":{"created":created}});
        append_json(
            db,
            session,
            vec![Json::from_value(
                &serde_json::json!({"role":"system","content":text}),
            )],
        )?;
        db.execute(
            "INSERT INTO restart_notices VALUES (?,?,?)",
            params![session, seq, value.to_string()],
        )
        .map_err(|_| "STORAGE_FAILED")?;
        db.execute_batch("RELEASE restart_notice;")
            .map_err(|_| "STORAGE_FAILED")
    })();
    if saved.is_err() {
        let _ = db.execute_batch("ROLLBACK TO restart_notice; RELEASE restart_notice;");
    }
    saved
}

pub(crate) fn restart_notice_sequences(
    db: &Connection,
    session: &str,
) -> Result<std::collections::HashSet<u64>> {
    let exists: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name='restart_notices')", [], |row| row.get(0))
        .map_err(|_| "STORAGE_FAILED")?;
    if !exists {
        return Ok(std::collections::HashSet::new());
    }
    let mut statement = db
        .prepare("SELECT seq FROM restart_notices WHERE session=?")
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = statement
        .query_map([session], |row| row.get::<_, u64>(0))
        .map_err(|_| "STORAGE_FAILED")?;
    rows.map(|row| row.map_err(|_| "STORAGE_FAILED")).collect()
}

pub(crate) fn restart_notices(db: &Connection, session: &str) -> Result<serde_json::Value> {
    let exists: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name='restart_notices')", [], |row| row.get(0))
        .map_err(|_| "STORAGE_FAILED")?;
    if !exists {
        return Ok(serde_json::json!([]));
    }
    let mut statement = db
        .prepare("SELECT data FROM restart_notices WHERE session=? ORDER BY seq")
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = statement
        .query_map([session], |row| row.get::<_, String>(0))
        .map_err(|_| "STORAGE_FAILED")?;
    let values = rows
        .map(|row| {
            let mut value =
                serde_json::from_str::<serde_json::Value>(&row.map_err(|_| "STORAGE_FAILED")?)
                    .map_err(|_| "STORAGE_FAILED")?;
            // Intermediate sidecar rows already preserve identity and time.
            value
                .as_object_mut()
                .ok_or("STORAGE_FAILED")?
                .entry("metadata")
                .or_insert_with(|| serde_json::json!({"notice":"restart"}));
            Ok(value)
        })
        .collect::<Result<Vec<_>>>()?;
    Ok(serde_json::json!(values))
}
