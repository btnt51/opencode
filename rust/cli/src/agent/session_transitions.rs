use super::{instructions, raw_messages, session_storage, Json, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
use std::collections::HashMap;

pub(super) fn command(
    db: &mut Connection,
    session: &str,
    op: &str,
    request: &Value,
    active: bool,
) -> Result<Value> {
    command_files(db, session, op, request, active, None, false)
}
fn command_files(
    db: &mut Connection,
    session: &str,
    op: &str,
    request: &Value,
    active: bool,
    files: Option<&Value>,
    tui: bool,
) -> Result<Value> {
    let messages = raw_messages(db, session)?;
    if op != "session.fork" && active {
        return Err("BUSY");
    }
    if op == "session.revert.stage" {
        match request.get("files") {
            None | Some(Value::Bool(true)) => return Err("UNSUPPORTED_FILES"),
            Some(Value::Bool(false)) => (),
            _ => return Err("INVALID_REQUEST"),
        }
    }
    let cutoff = if op == "session.fork" {
        request.get("before")
    } else if op == "session.revert.stage" {
        Some(&request["messageID"])
    } else {
        None
    };
    let boundary = cutoff
        .map(|value| {
            if !super::identifier(value) {
                return Err("INVALID_REQUEST");
            }
            let id = value.as_str().unwrap();
            messages
                .iter()
                .position(|message| {
                    ["id", "itemID"]
                        .iter()
                        .any(|key| message.get(key).is_some_and(|value| value.is(id)))
                })
                .ok_or("NOT_FOUND")
        })
        .transpose()?;
    if op == "session.fork" && cutoff.is_none() && messages.is_empty() {
        return Err("FORK_EMPTY");
    }
    let tx = db.transaction().map_err(|_| "STORAGE_FAILED")?;
    tx.execute_batch("CREATE TABLE IF NOT EXISTS session_revert_boundaries(session TEXT PRIMARY KEY, boundary INTEGER NOT NULL, message TEXT NOT NULL);").map_err(|_| "STORAGE_FAILED")?;
    tx.execute_batch("CREATE TABLE IF NOT EXISTS session_revert_files(session TEXT PRIMARY KEY, data TEXT NOT NULL);").map_err(|_| "STORAGE_FAILED")?;
    let mut published = None;
    let result = if op == "session.fork" {
        fork(
            &tx,
            session,
            &messages[..boundary.unwrap_or(messages.len())],
        )?
    } else if op == "session.revert.stage" {
        tx.execute("INSERT INTO session_revert_boundaries VALUES (?,?,?) ON CONFLICT(session) DO UPDATE SET boundary=excluded.boundary,message=excluded.message",params![session,boundary.ok_or("INVALID_REQUEST")? + 1,request["messageID"].as_str().unwrap()]).map_err(|_| "STORAGE_FAILED")?;
        if let Some(files) = files {
            tx.execute("INSERT INTO session_revert_files VALUES (?,?) ON CONFLICT(session) DO UPDATE SET data=excluded.data",params![session,files.to_string()]).map_err(|_| "STORAGE_FAILED")?;
        } else {
            tx.execute(
                "DELETE FROM session_revert_files WHERE session=?",
                [session],
            )
            .map_err(|_| "STORAGE_FAILED")?;
        }
        published = Some(transition(
            &tx,
            session,
            if tui { "session.revert.staged" } else { op },
            if tui {
                json!({"revert":{"messageID":request["messageID"],"files":files.map(|value| &value["diff"]).unwrap_or(&json!([]))}})
            } else {
                json!({"messageID":request["messageID"]})
            },
        )?);
        json!({"messageID":request["messageID"]})
    } else {
        let staged = tx
            .query_row(
                "SELECT boundary,message FROM session_revert_boundaries WHERE session=?",
                [session],
                |row| Ok((row.get::<_, usize>(0)?, row.get::<_, String>(1)?)),
            )
            .optional()
            .map_err(|_| "STORAGE_FAILED")?;
        if let Some((boundary, message)) = staged {
            if op == "session.revert.commit" {
                commit_projection(&tx, session, &messages, boundary)?;
            }
            tx.execute(
                "DELETE FROM session_revert_files WHERE session=?",
                [session],
            )
            .map_err(|_| "STORAGE_FAILED")?;
            tx.execute(
                "DELETE FROM session_revert_boundaries WHERE session=?",
                [session],
            )
            .map_err(|_| "STORAGE_FAILED")?;
            published = Some(transition(
                &tx,
                session,
                if !tui {
                    op
                } else if op == "session.revert.commit" {
                    "session.revert.committed"
                } else {
                    "session.revert.cleared"
                },
                if !tui {
                    json!({"messageID":message,"boundary":boundary})
                } else if op == "session.revert.commit" {
                    json!({"to":message})
                } else {
                    json!({})
                },
            )?);
        }
        Value::Null
    };
    tx.commit().map_err(|_| "STORAGE_FAILED")?;
    if let (true, Some(event)) = (tui, published) {
        publish(event);
    }
    Ok(result)
}
fn table(db: &Connection, name: &str) -> Result<bool> {
    db.query_row(
        "SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name=?)",
        [name],
        |row| row.get(0),
    )
    .map_err(|_| "STORAGE_FAILED")
}
fn fresh(db: &Connection, prefix: &str) -> Result<String> {
    db.query_row("SELECT ? || lower(hex(randomblob(16)))", [prefix], |row| {
        row.get(0)
    })
    .map_err(|_| "STORAGE_FAILED")
}
fn fork(db: &Connection, parent: &str, messages: &[Json]) -> Result<Value> {
    let child = fresh(db, "ses_")?;
    let mut ids = HashMap::new();
    for message in messages {
        for key in ["id", "itemID"] {
            if let Some(id) = message.get(key).and_then(Json::text) {
                if let std::collections::hash_map::Entry::Vacant(entry) = ids.entry(id) {
                    entry.insert(fresh(db, "msg_")?);
                }
            }
        }
    }
    let mut history = messages.to_vec();
    for message in &mut history {
        remap(message, &ids);
    }
    db.execute(
        "INSERT INTO sessions(id,history) VALUES (?,?)",
        params![child, Json::Array(history).compact()],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    db.execute(
        "INSERT INTO session_locations VALUES (?,?)",
        params![child, session_storage::directory(db, parent)?],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    db.execute(
        "INSERT INTO plugin_selections SELECT ?1,selection FROM plugin_selections WHERE session=?2",
        params![child, parent],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    if table(db, "session_permission")? {
        db.execute("INSERT INTO session_permission SELECT ?1,rules FROM session_permission WHERE session=?2",params![child,parent]).map_err(|_| "STORAGE_FAILED")?;
    }
    for message in messages {
        if let Some(item) = message.get("itemID").and_then(Json::text) {
            db.execute("INSERT INTO items SELECT ?1,?2,text,0 FROM items WHERE id=?3 AND session=?4 AND pending=0",params![ids[&item],child,item,parent]).map_err(|_| "STORAGE_FAILED")?;
            copy_receipt(db, parent, &child, &item, &ids[&item])?;
        }
    }
    if table(db, "instruction_entries")? {
        instructions::seed(db, parent, &child)?;
    }
    let placement = session_storage::control::placement(db, parent)?;
    if placement.get("projectID").is_some() || placement.get("subpath").is_some() {
        transition(db, &child, "session.moved", placement)?;
    }
    transition(db, &child, "session.fork", json!({"parentID":parent}))?;
    Ok(json!({"id":child}))
}
fn remap(value: &mut Json, ids: &HashMap<String, String>) {
    match value {
        Json::Array(values) => values.iter_mut().for_each(|value| remap(value, ids)),
        Json::Object(fields) => {
            for (key, value) in fields {
                if ["id", "itemID", "messageID", "parentID"]
                    .iter()
                    .any(|name| key.iter().copied().eq(name.encode_utf16()))
                {
                    if let Some(next) = value.text().and_then(|id| ids.get(&id)) {
                        *value = Json::string(next);
                    }
                } else if !key.iter().copied().eq("content".encode_utf16()) {
                    remap(value, ids);
                }
            }
        }
        _ => (),
    }
}
fn transition(db: &Connection, session: &str, kind: &str, mut data: Value) -> Result<Value> {
    let seq = super::projection::sequence(db, session, 0)?;
    data["sessionID"] = json!(session);
    let created = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| "STORAGE_FAILED")?
        .as_millis() as u64;
    let event = json!({"id":fresh(db,"evt_")?,"created":created,"type":kind,"data":data,"location":{"directory":session_storage::directory(db,session)?},"durable":{"aggregateID":session,"seq":seq,"version":1}});
    db.execute(
        "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
        params![session, session, seq, kind, event.to_string()],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    Ok(event)
}

// Forked messages retain their original admission and delivery metadata, while
// owning distinct event and item identities. Baseline generations never replay.
fn copy_receipt(
    db: &Connection,
    parent: &str,
    child: &str,
    item: &str,
    copied: &str,
) -> Result<()> {
    let source = session_storage::stored_admission(db, parent, item, false)?;
    if source.is_null() {
        return Ok(());
    }
    if let Some(legacy) = source.get("legacy") {
        let mut legacy = legacy.clone();
        legacy["id"] = json!(copied);
        legacy["sessionID"] = json!(child);
        db.execute(
            "INSERT INTO legacy_admissions VALUES (?,?)",
            params![copied, legacy.to_string()],
        )
        .map_err(|_| "STORAGE_FAILED")?;
        return Ok(());
    }
    let mut enqueue = source;
    enqueue
        .as_object_mut()
        .ok_or("STORAGE_FAILED")?
        .remove("_delivered_user");
    let enqueue_id = fresh(db, "evt_")?;
    let seq = super::projection::sequence(db, child, 0)?;
    enqueue["id"] = json!(enqueue_id);
    enqueue["data"]["sessionID"] = json!(child);
    enqueue["data"]["inboxID"] = json!(copied);
    enqueue["durable"]["aggregateID"] = json!(child);
    enqueue["durable"]["seq"] = json!(seq);
    db.execute(
        "INSERT INTO admission_events VALUES (?,?,?,?)",
        params![copied, child, seq, enqueue.to_string()],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    if let Some(view) = super::projection::view(db, parent, item)? {
        let mut delivered = view["event"].clone();
        let terminal = fresh(db, "evt_")?;
        let seq = super::projection::sequence(db, child, 0)?;
        delivered["id"] = json!(terminal);
        delivered["data"]["sessionID"] = json!(child);
        delivered["data"]["inboxID"] = json!(copied);
        delivered["durable"]["aggregateID"] = json!(child);
        delivered["durable"]["seq"] = json!(seq);
        db.execute(
            "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
            params![
                copied,
                child,
                seq,
                "session.inbox.delivered",
                delivered.to_string()
            ],
        )
        .map_err(|_| "STORAGE_FAILED")?;
        db.execute("INSERT INTO inbox_generations(enqueue_id,session,item,mode,native_rowid,native_pending,terminal_id) SELECT ?1,session,id,'baseline',rowid,?2,?3 FROM items WHERE id=?4 AND session=?5",params![enqueue_id,if enqueue["data"]["item"]["delivery"] == "steer" {2} else {1},terminal,copied,child]).map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}

pub(super) async fn file_command(
    db: &std::sync::Arc<std::sync::Mutex<Connection>>,
    bridge: &std::sync::Arc<tokio::sync::Mutex<super::Bridge>>,
    config: &super::Config,
    session: &str,
    op: &str,
    request: &Value,
    active: bool,
) -> Result<Value> {
    let (previous, pairs, directory) = {
        let db = db.lock().unwrap();
        let messages = raw_messages(&db, session)?;
        if active {
            return Err("BUSY");
        }
        let restoring = if op == "session.revert.stage" {
            match request.get("files") {
                None | Some(Value::Bool(true)) if config.snapshots => true,
                None | Some(Value::Bool(true)) => return Err("UNSUPPORTED_FILES"),
                Some(Value::Bool(false)) => false,
                _ => return Err("INVALID_REQUEST"),
            }
        } else {
            false
        };
        let cutoff = if op == "session.revert.stage" {
            if !super::identifier(&request["messageID"]) {
                return Err("INVALID_REQUEST");
            }
            Some(
                messages
                    .iter()
                    .position(|message| {
                        ["id", "itemID"].iter().any(|key| {
                            message
                                .get(key)
                                .is_some_and(|id| id.is(request["messageID"].as_str().unwrap()))
                        })
                    })
                    .ok_or("NOT_FOUND")?,
            )
        } else {
            None
        };
        let previous = if table(&db, "session_revert_files")? {
            db.query_row(
                "SELECT data FROM session_revert_files WHERE session=?",
                [session],
                |row| row.get::<_, String>(0),
            )
            .optional()
            .map_err(|_| "STORAGE_FAILED")?
            .map(|raw| serde_json::from_str::<Value>(&raw).map_err(|_| "STORAGE_FAILED"))
            .transpose()?
        } else {
            None
        };
        let directory = session_storage::directory(&db, session)?;
        let pairs = if restoring {
            let moved: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM inbox_events WHERE session=? AND kind='session.moved')",[session],|row|row.get(0)).map_err(|_| "STORAGE_FAILED")?;
            if moved {
                return Err("INVALID_REQUEST");
            }
            messages[cutoff.unwrap()..].iter().filter_map(|message| message.get("snapshot"))
                .map(|snapshot| Ok(json!({"from":snapshot.get("start").and_then(Json::text).ok_or("INVALID_REQUEST")?,"to":snapshot.get("end").and_then(Json::text).ok_or("INVALID_REQUEST")?})))
                .collect::<Result<Vec<_>>>()?
        } else {
            Vec::new()
        };
        (previous, pairs, directory)
    };
    if previous
        .as_ref()
        .is_some_and(|previous| previous["directory"] != directory)
    {
        return Err("INVALID_REQUEST");
    }
    let mut plain = request.clone();
    if op == "session.revert.stage" {
        plain["files"] = json!(false);
    }
    if op == "session.revert.commit" || previous.is_none() && pairs.is_empty() {
        return command_files(
            &mut db.lock().unwrap(),
            session,
            op,
            &plain,
            false,
            None,
            config.tui_compat,
        );
    }
    let projection = bridge.lock().await.call(json!({"op":"snapshot.project","directory":directory,"database":config.db,"pairs":pairs,"previous":previous.as_ref().map(|value| &value["files"]).unwrap_or(&Value::Null)})).await.map_err(|_| "RESTORE_FAILED")?;
    let files = if op == "session.revert.stage"
        && request["files"] != false
        && !projection["files"].as_array().is_none_or(Vec::is_empty)
    {
        Some(json!({"directory":directory,"files":projection["files"],"diff":projection["diff"]}))
    } else {
        None
    };
    let result = command_files(
        &mut db.lock().unwrap(),
        session,
        op,
        &plain,
        false,
        files.as_ref(),
        config.tui_compat,
    );
    if result.is_err() {
        bridge.lock().await.call(json!({"op":"snapshot.restore","directory":directory,"database":config.db,"files":projection["rollback"]})).await.map_err(|_| "RESTORE_FAILED")?;
    }
    result
}

fn publish(mut event: Value) {
    event["event"] = event["type"].clone();
    event["sessionID"] = event["data"]["sessionID"].clone();
    super::emit(event);
}

pub(super) fn staged(db: &Connection, session: &str) -> Result<Option<Value>> {
    if !table(db, "session_revert_boundaries")? {
        return Ok(None);
    }
    let message = db
        .query_row(
            "SELECT message FROM session_revert_boundaries WHERE session=?",
            [session],
            |row| row.get::<_, String>(0),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    let Some(message) = message else {
        return Ok(None);
    };
    let files = db
        .query_row(
            "SELECT data FROM session_revert_files WHERE session=?",
            [session],
            |row| row.get::<_, String>(0),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?
        .map(|raw| serde_json::from_str::<Value>(&raw).map_err(|_| "STORAGE_FAILED"))
        .transpose()?;
    Ok(Some(
        json!({"messageID":message,"files":files.and_then(|value| value.get("diff").cloned()).unwrap_or(json!([]))}),
    ))
}

fn commit_projection(
    db: &Connection,
    session: &str,
    messages: &[Json],
    boundary: usize,
) -> Result<()> {
    if table(db, "instruction_state")? {
        instructions::rewind(db, session, boundary)?;
    }
    db.execute(
        "UPDATE sessions SET history=?,execution=NULL WHERE id=?",
        params![
            Json::Array(messages[..boundary - 1].to_vec()).compact(),
            session
        ],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    for message in &messages[boundary - 1..] {
        if let Some(item) = message.get("itemID").and_then(Json::text) {
            db.execute("DELETE FROM inbox_delivery_heads WHERE enqueue_id IN (SELECT enqueue_id FROM inbox_generations WHERE session=? AND item=?)",params![session,item]).map_err(|_| "STORAGE_FAILED")?;
            db.execute(
                "DELETE FROM inbox_generations WHERE session=? AND item=?",
                params![session, item],
            )
            .map_err(|_| "STORAGE_FAILED")?;
        }
    }
    db.execute("DELETE FROM claims WHERE session=?", [session])
        .map_err(|_| "STORAGE_FAILED")?;
    if table(db, "restart_notices")? {
        db.execute(
            "DELETE FROM restart_notices WHERE session=? AND seq>=?",
            params![session, boundary],
        )
        .map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}

pub(super) fn commit_admission(db: &Connection, session: &str) -> Result<Option<Value>> {
    if !table(db, "session_revert_boundaries")? {
        return Ok(None);
    }
    let staged = db
        .query_row(
            "SELECT boundary,message FROM session_revert_boundaries WHERE session=?",
            [session],
            |row| Ok((row.get::<_, usize>(0)?, row.get::<_, String>(1)?)),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    let Some((boundary, message)) = staged else {
        return Ok(None);
    };
    commit_projection(db, session, &raw_messages(db, session)?, boundary)?;
    db.execute(
        "DELETE FROM session_revert_files WHERE session=?",
        [session],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    db.execute(
        "DELETE FROM session_revert_boundaries WHERE session=?",
        [session],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    transition(
        db,
        session,
        "session.revert.committed",
        json!({"to":message}),
    )
    .map(Some)
}

pub(super) fn publish_admission(event: Option<Value>) {
    if let Some(event) = event {
        publish(event);
    }
}
