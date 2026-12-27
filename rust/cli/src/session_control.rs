use super::{directory, projection, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
use std::path::{Component, Path, PathBuf};

pub(crate) fn pending(db: &Connection, session: &str) -> Result<Vec<Value>> {
    let mut statement = db
        .prepare(
            "SELECT i.id,i.text,i.pending,a.event
         FROM items i LEFT JOIN admission_events a ON a.item=i.id
         WHERE i.session=? AND i.pending IN (1,2) ORDER BY i.rowid",
        )
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = statement
        .query_map([session], |row| {
            Ok((
                row.get::<_, String>(0)?,
                row.get::<_, String>(1)?,
                row.get::<_, i64>(2)?,
                row.get::<_, Option<String>>(3)?,
            ))
        })
        .map_err(|_| "STORAGE_FAILED")?;
    rows.map(|row| {
        let (id, text, mode, raw) = row.map_err(|_| "STORAGE_FAILED")?;
        let event: Value = raw
            .map(|raw| serde_json::from_str(&raw))
            .transpose()
            .map_err(|_| "STORAGE_FAILED")?
            .unwrap_or(Value::Null);
        Ok(json!({
            "id":id,"itemID":id,"sessionID":session,
            "type":event["data"]["item"]["type"].as_str().unwrap_or("user"),
            "payload":event["data"]["item"]["payload"],"time":{"created":event["created"]},
            "text":text,"delivery":if mode==2 {"steer"} else {"queue"}
        }))
    })
    .collect()
}

pub(crate) fn select(items: &[Value], steer_only: bool) -> Option<Value> {
    let steers = items
        .iter()
        .filter(|item| item["delivery"] == "steer")
        .collect::<Vec<_>>();
    let control = steers
        .iter()
        .find(|item| matches!(item["type"].as_str(), Some("move" | "compaction")));
    if control.is_some_and(|item| item["type"] == "compaction") {
        return control.map(|item| (*item).clone());
    }
    steers.first().map(|item| (*item).clone()).or_else(|| {
        if steer_only {
            None
        } else {
            items.first().cloned()
        }
    })
}
pub(crate) fn next(db: &Connection, session: &str, steer_only: bool) -> Result<Option<Value>> {
    let Some(mut item) = select(&pending(db, session)?, steer_only) else {
        return Ok(None);
    };
    if item["payload"].is_null() {
        let event = super::stored_admission(
            db,
            session,
            item["id"].as_str().ok_or("STORAGE_FAILED")?,
            true,
        )?;
        let mut receipt = event["legacy"].clone();
        receipt["delivery"] = item["delivery"].clone();
        return Ok(Some(receipt));
    }
    item.as_object_mut().unwrap().remove("itemID");
    item.as_object_mut().unwrap().remove("text");
    Ok(Some(item))
}

pub(crate) fn admit(
    db: &Connection,
    session: &str,
    id: &str,
    kind: &str,
    payload: Value,
    delivery: &str,
) -> Result<Value> {
    let location = directory(db, session)?;
    if let Some((owner, raw)) = db
        .query_row(
            "SELECT session,event FROM admission_events WHERE item=?",
            [id],
            |row| Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?)),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?
    {
        let event: Value = serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED")?;
        if owner != session || event["data"]["item"]["type"] != kind {
            return Err("CONFLICT");
        }
        if db
            .query_row(
                "SELECT pending IN (1,2) FROM items WHERE id=?",
                [id],
                |row| row.get::<_, bool>(0),
            )
            .map_err(|_| "STORAGE_FAILED")?
        {
            return Ok(event);
        }
        if kind != "compaction" || !super::released(db, id)? {
            return Err("CONFLICT");
        }
        super::retire_cancelled(db, id)?;
    }
    if db
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM items WHERE id=?1)
         OR EXISTS(SELECT 1 FROM job_notifications WHERE notification_id=?1)
         OR EXISTS(SELECT 1 FROM sessions,json_each(history) h
                   WHERE json_extract(h.value,'$.id')=?1 OR json_extract(h.value,'$.itemID')=?1)",
            [id],
            |row| row.get::<_, bool>(0),
        )
        .map_err(|_| "STORAGE_FAILED")?
    {
        return Err("CONFLICT");
    }
    if kind == "compaction" {
        if let Some(raw) = db
            .query_row(
                "SELECT a.event FROM items i JOIN admission_events a ON a.item=i.id
             WHERE i.session=? AND i.pending IN (1,2)
             AND json_extract(a.event,'$.data.item.type')='compaction'
             ORDER BY i.rowid LIMIT 1",
                [session],
                |row| row.get::<_, String>(0),
            )
            .optional()
            .map_err(|_| "STORAGE_FAILED")?
        {
            return serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED");
        }
    }
    let seq = projection::sequence(db, session, 0)?;
    let event_id: String = db
        .query_row("SELECT 'evt_' || lower(hex(randomblob(16)))", [], |row| {
            row.get(0)
        })
        .map_err(|_| "STORAGE_FAILED")?;
    let created = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| "STORAGE_FAILED")?
        .as_millis() as u64;
    let event = json!({"id":event_id,"created":created,"type":"session.inbox.enqueued","data":{"sessionID":session,"inboxID":id,"item":{"type":kind,"payload":payload,"delivery":delivery}},"location":{"directory":location},"durable":{"aggregateID":session,"seq":seq,"version":1}});
    db.execute(
        "INSERT INTO items VALUES (?,?,?,?)",
        params![id, session, "", if delivery == "steer" { 2 } else { 1 }],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    db.execute(
        "INSERT INTO admission_events VALUES (?,?,?,?)",
        params![id, session, seq, event.to_string()],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    Ok(event)
}
fn hash(value: &str) -> String {
    ring::digest::digest(&ring::digest::SHA1_FOR_LEGACY_USE_ONLY, value.as_bytes())
        .as_ref()
        .iter()
        .flat_map(|byte| {
            let digits = b"0123456789abcdef";
            [
                digits[(byte >> 4) as usize] as char,
                digits[(byte & 15) as usize] as char,
            ]
        })
        .collect()
}
fn command(directory: &Path, program: &str, args: &[&str]) -> Option<String> {
    let output = std::process::Command::new(program)
        .current_dir(directory)
        .args(args)
        .output()
        .ok()?;
    output
        .status
        .success()
        .then(|| String::from_utf8_lossy(&output.stdout).trim().to_owned())
        .filter(|value| !value.is_empty())
}
fn identifier(path: &Path) -> Option<String> {
    std::fs::read_to_string(path)
        .ok()
        .map(|value| value.trim().to_owned())
        .filter(|value| !value.is_empty() && !value.bytes().any(|byte| byte < 32 || byte == 127))
}
pub(crate) fn destination(base: &str, input: &str, allowed: &[String]) -> Result<Value> {
    let input = input.trim();
    if input.is_empty() {
        return Err("INVALID_REQUEST");
    }
    let expanded = if input == "~" || input.starts_with("~/") {
        PathBuf::from(
            std::env::var_os("OPENCODE_TEST_HOME")
                .or_else(|| std::env::var_os("HOME"))
                .ok_or("INVALID_REQUEST")?,
        )
        .join(input.strip_prefix("~/").unwrap_or(""))
    } else {
        PathBuf::from(input)
    };
    let mut lexical = PathBuf::new();
    for component in Path::new(base).join(expanded).components() {
        match component {
            Component::ParentDir => {
                lexical.pop();
            }
            Component::CurDir => {}
            other => lexical.push(other.as_os_str()),
        }
    }
    let canonical = lexical.canonicalize().map_err(|_| "INVALID_REQUEST")?;
    if !canonical.is_dir()
        || !allowed
            .iter()
            .any(|location| Path::new(location).canonicalize().ok().as_ref() == Some(&canonical))
    {
        return Err("INVALID_REQUEST");
    }
    let marker = canonical
        .ancestors()
        .find(|path| path.join(".git").exists() || path.join(".hg").exists());
    let root = marker.unwrap_or(&canonical);
    let project = if root.join(".git").exists() {
        let origin = command(root, "git", &["config", "--get", "remote.origin.url"]);
        let remote = origin.and_then(|origin| {
            let (host, path) = if let Ok(url) = reqwest::Url::parse(&origin) {
                if url.scheme() == "file" {
                    return None;
                }
                (url.host_str()?.to_lowercase(), url.path().to_owned())
            } else {
                let captures = regex::Regex::new(r"^(?:[^@/:]+@)?([^/:]+):(.+)$")
                    .ok()?
                    .captures(&origin)?;
                (
                    captures.get(1)?.as_str().to_lowercase(),
                    captures.get(2)?.as_str().to_owned(),
                )
            };
            let path = path
                .trim_matches('/')
                .strip_suffix(".git")
                .unwrap_or(path.trim_matches('/'));
            if host.is_empty() || path.is_empty() {
                return None;
            }
            Some(hash(&format!("git-remote:{host}/{path}")))
        });
        remote
            .or_else(|| {
                command(root, "git", &["rev-parse", "--git-common-dir"])
                    .and_then(|path| identifier(&root.join(path).join("opencode")))
            })
            .or_else(|| {
                command(root, "git", &["rev-list", "--max-parents=0", "HEAD"])
                    .and_then(|value| value.lines().min().map(str::to_owned))
            })
            .unwrap_or_else(|| "global".to_owned())
    } else if root.join(".hg").exists() {
        identifier(&root.join(".hg/opencode"))
            .or_else(|| {
                command(
                    root,
                    "hg",
                    &["log", "-r", "roots(all())", "--template", "{node}\\n"],
                )
                .and_then(|value| value.lines().min().map(str::to_owned))
            })
            .unwrap_or_else(|| "global".to_owned())
    } else {
        hash(&format!("directory:{}", canonical.display()))
    };
    let left = root.components().collect::<Vec<_>>();
    let right = lexical.components().collect::<Vec<_>>();
    let shared = left.iter().zip(&right).take_while(|(a, b)| a == b).count();
    let subpath = std::iter::repeat_n("..".to_owned(), left.len() - shared)
        .chain(
            right[shared..]
                .iter()
                .map(|value| value.as_os_str().to_string_lossy().into_owned()),
        )
        .collect::<Vec<_>>()
        .join("/");
    Ok(
        json!({"location":{"directory":lexical.to_string_lossy()},"projectID":project,"subpath":subpath}),
    )
}

// Called only inside the native owner's write transaction.
pub(crate) fn apply_move(
    db: &Connection,
    session: &str,
    payload: &Value,
    item: Option<&str>,
) -> Result<Vec<Value>> {
    let source = directory(db, session)?;
    let mut events = Vec::new();
    if let Some(item) = item {
        let updated = db
            .execute(
                "UPDATE items SET pending=0 WHERE id=? AND session=? AND pending IN (1,2)",
                params![item, session],
            )
            .map_err(|_| "STORAGE_FAILED")?;
        if updated != 1 {
            return Err("CONFLICT");
        }
        events.push(record(
            db,
            session,
            item,
            "session.inbox.delivered",
            json!({"sessionID":session,"inboxID":item}),
            &source,
        )?);
    }
    let destination = payload["location"]["directory"]
        .as_str()
        .ok_or("STORAGE_FAILED")?;
    db.execute("INSERT INTO session_locations VALUES (?,?) ON CONFLICT(session) DO UPDATE SET directory=excluded.directory",params![session,destination]).map_err(|_| "STORAGE_FAILED")?;
    let runtime = Path::new(destination)
        .canonicalize()
        .map_err(|_| "INVALID_REQUEST")?;
    db.execute_batch("CREATE TABLE IF NOT EXISTS session_runtime_locations(session TEXT PRIMARY KEY,directory TEXT NOT NULL);").map_err(|_| "STORAGE_FAILED")?;
    db.execute("INSERT INTO session_runtime_locations VALUES (?,?) ON CONFLICT(session) DO UPDATE SET directory=excluded.directory",params![session,runtime.to_string_lossy()]).map_err(|_| "STORAGE_FAILED")?;
    events.push(record(db,session,"","session.moved",json!({"sessionID":session,"location":payload["location"],"projectID":payload["projectID"],"subpath":payload["subpath"]}),&source)?);
    Ok(events)
}
pub(crate) fn cancel_moves(db: &Connection, session: &str) -> Result<Vec<Value>> {
    let source = directory(db, session)?;
    pending(db, session)?
        .into_iter()
        .filter(|item| item["type"] == "move")
        .map(|item| {
            let id = item["id"].as_str().ok_or("STORAGE_FAILED")?;
            db.execute(
                "UPDATE items SET pending=-1 WHERE id=? AND session=?",
                params![id, session],
            )
            .map_err(|_| "STORAGE_FAILED")?;
            record(
                db,
                session,
                id,
                "session.inbox.cancelled",
                json!({"sessionID":session,"inboxID":id}),
                &source,
            )
        })
        .collect()
}
fn record(
    db: &Connection,
    session: &str,
    item: &str,
    kind: &str,
    data: Value,
    source: &str,
) -> Result<Value> {
    let sequence = projection::sequence(db, session, 0)?;
    let id: String = db
        .query_row("SELECT 'evt_' || lower(hex(randomblob(16)))", [], |row| {
            row.get(0)
        })
        .map_err(|_| "STORAGE_FAILED")?;
    let created = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| "STORAGE_FAILED")?
        .as_millis() as u64;
    let event = json!({"id":id,"created":created,"type":kind,"data":data,"location":{"directory":source},"durable":{"aggregateID":session,"seq":sequence,"version":1}});
    db.execute(
        "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
        params![item, session, sequence, kind, event.to_string()],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    Ok(event)
}
pub(crate) fn placement(db: &Connection, session: &str) -> Result<Value> {
    let raw=db.query_row("SELECT event FROM inbox_events WHERE session=? AND kind='session.moved' ORDER BY seq DESC LIMIT 1",[session],|row|row.get::<_,String>(0)).optional().map_err(|_| "STORAGE_FAILED")?;
    match raw {
        Some(raw) => {
            Ok(serde_json::from_str::<Value>(&raw).map_err(|_| "STORAGE_FAILED")?["data"].clone())
        }
        None => Ok(json!({"location":{"directory":directory(db,session)?}})),
    }
}

// The coordinator calls these inside a short transaction, outside model I/O.
pub(crate) fn begin_compaction(db: &Connection, session: &str, item: &str) -> Result<Vec<Value>> {
    if db
        .execute(
            "UPDATE items SET pending=0 WHERE id=? AND session=? AND pending IN (1,2)",
            params![item, session],
        )
        .map_err(|_| "STORAGE_FAILED")?
        != 1
    {
        return Err("CONFLICT");
    }
    let source = directory(db, session)?;
    Ok(vec![
        record(
            db,
            session,
            item,
            "session.inbox.delivered",
            json!({"sessionID":session,"inboxID":item}),
            &source,
        )?,
        record(
            db,
            session,
            item,
            "session.compaction.started",
            json!({"sessionID":session,"reason":"manual","inputID":item}),
            &source,
        )?,
    ])
}

pub(crate) fn begin_auto_compaction(
    db: &Connection,
    session: &str,
    operation: &str,
) -> Result<Value> {
    record(
        db,
        session,
        operation,
        "session.compaction.started",
        json!({"sessionID":session,"reason":"auto"}),
        &directory(db, session)?,
    )
}

fn compaction_accounting(result: &Value) -> Option<Value> {
    let supplied = result.get("tokens").filter(|value| value.is_object());
    let usage = result.get("usage").filter(|value| value.is_object());
    if supplied.is_none() && usage.is_none() {
        return None;
    }
    let safe = |value: &Value| {
        value
            .as_f64()
            .filter(|value| value.is_finite() && *value >= 0.0)
            .unwrap_or(0.0)
    };
    let usage = usage.unwrap_or(&Value::Null);
    let read = supplied.map_or_else(
        || safe(&usage["cacheReadInputTokens"]),
        |tokens| safe(&tokens["cache"]["read"]),
    );
    let write = supplied.map_or_else(
        || safe(&usage["cacheWriteInputTokens"]),
        |tokens| safe(&tokens["cache"]["write"]),
    );
    let reasoning = supplied.map_or_else(
        || safe(&usage["reasoningTokens"]),
        |tokens| safe(&tokens["reasoning"]),
    );
    let input = supplied.map_or_else(
        || {
            usage.get("nonCachedInputTokens").map_or_else(
                || (safe(&usage["inputTokens"]) - read - write).max(0.0),
                safe,
            )
        },
        |tokens| safe(&tokens["input"]),
    );
    let output = supplied.map_or_else(
        || {
            usage
                .get("visibleOutputTokens")
                .map_or_else(|| (safe(&usage["outputTokens"]) - reasoning).max(0.0), safe)
        },
        |tokens| safe(&tokens["output"]),
    );
    Some(
        json!({"tokens":{"input":input as u64,"output":output as u64,"reasoning":reasoning as u64,"cache":{"read":read as u64,"write":write as u64}},"cost":result.get("cost").map_or_else(|| safe(&usage["cost"]), safe)}),
    )
}

pub(crate) fn record_compaction_usage(
    db: &Connection,
    session: &str,
    item: &str,
    result: &Value,
) -> Result<()> {
    let Some(mut data) = compaction_accounting(result) else {
        return Ok(());
    };
    let exists: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM inbox_events WHERE session=?1 AND kind='session.usage.recorded' AND item=?2)", rusqlite::params![session,item], |row| row.get(0)).map_err(|_| "STORAGE_FAILED")?;
    if exists {
        return Ok(());
    }
    data["sessionID"] = json!(session);
    data["source"] = json!("compaction");
    let source = directory(db, session)?;
    record(db, session, item, "session.usage.recorded", data, &source)?;
    Ok(())
}

pub(crate) fn finish_compaction(
    db: &Connection,
    session: &str,
    item: &str,
    model: Value,
    boundary: Value,
    outcome: std::result::Result<Value, Value>,
) -> Result<Value> {
    finish_compaction_operation(db, session, (item, "manual"), model, boundary, outcome)
}

pub(crate) fn finish_auto_compaction(
    db: &Connection,
    session: &str,
    operation: &str,
    model: Value,
    boundary: Value,
    outcome: std::result::Result<Value, Value>,
) -> Result<Value> {
    finish_compaction_operation(db, session, (operation, "auto"), model, boundary, outcome)
}

fn finish_compaction_operation(
    db: &Connection,
    session: &str,
    operation: (&str, &str),
    model: Value,
    boundary: Value,
    outcome: std::result::Result<Value, Value>,
) -> Result<Value> {
    let (item, reason) = operation;
    let source = directory(db, session)?;
    let (kind, data) = match outcome {
        Ok(result) => {
            let mut data = json!({"sessionID":session,"reason":reason,"model":model,"text":result["summary"].as_str().unwrap_or(""),"boundary":boundary});
            if let Some(messages) = result.get("nativeMessages") {
                data["native"] = json!({"messages":messages});
            } else if let Some(native) = result.get("native").filter(|native| native.is_object()) {
                data["native"] = native.clone();
            }
            if let Some(metadata) = result
                .get("metadata")
                .filter(|metadata| metadata.is_object())
            {
                data["metadata"] = metadata.clone();
            }
            if let Some(accounting) = compaction_accounting(&result) {
                data["tokens"] = accounting["tokens"].clone();
                data["cost"] = accounting["cost"].clone();
            }
            ("session.compaction.ended", data)
        }
        Err(error) => {
            let mut data = json!({"sessionID":session,"reason":reason,"inputID":item,"error":error,"boundary":boundary});
            if reason == "auto" {
                data.as_object_mut().unwrap().remove("inputID");
            }
            let recorded: Option<String> = db.query_row("SELECT event FROM inbox_events WHERE session=?1 AND kind='session.usage.recorded' AND item=?2 ORDER BY seq DESC LIMIT 1", rusqlite::params![session,item], |row| row.get(0)).optional().map_err(|_| "STORAGE_FAILED")?;
            if let Some(recorded) = recorded {
                let recorded: Value =
                    serde_json::from_str(&recorded).map_err(|_| "STORAGE_FAILED")?;
                data["tokens"] = recorded["data"]["tokens"].clone();
                data["cost"] = recorded["data"]["cost"].clone();
            }
            ("session.compaction.failed", data)
        }
    };
    record(db, session, item, kind, data, &source)
}
