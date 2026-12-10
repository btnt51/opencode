use super::{instruction_json::Json, raw_messages, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Map, Value};
use std::collections::hash_map::Entry;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::Path;

pub(crate) fn initialize(db: &Connection) -> Result<()> {
    db.execute_batch("CREATE TABLE IF NOT EXISTS inbox_delivery_heads(enqueue_id TEXT PRIMARY KEY, event_id TEXT NOT NULL); CREATE TABLE IF NOT EXISTS job_notifications(generation TEXT PRIMARY KEY, session TEXT NOT NULL, notification_id TEXT UNIQUE NOT NULL, enqueue_event TEXT NOT NULL, delivered_event TEXT); CREATE TABLE IF NOT EXISTS inbox_generations(enqueue_id TEXT PRIMARY KEY, session TEXT NOT NULL, item TEXT NOT NULL, mode TEXT NOT NULL CHECK(mode IN ('recoverable','baseline')), native_rowid INTEGER NOT NULL, native_pending INTEGER NOT NULL CHECK(native_pending IN (1,2)), terminal_id TEXT); CREATE INDEX IF NOT EXISTS inbox_generations_item ON inbox_generations(item); CREATE INDEX IF NOT EXISTS inbox_generations_owner ON inbox_generations(session,item,mode);")
        .map_err(|_| "STORAGE_FAILED")
}

pub(crate) fn sequence(db: &Connection, session: &str, minimum: u64) -> Result<u64> {
    db.query_row(
        "SELECT COALESCE(MAX(seq),0)+1 FROM (SELECT MAX(seq) AS seq FROM admission_events WHERE session=?1 UNION ALL SELECT MAX(seq) AS seq FROM inbox_events WHERE session=?1)",
        [session], |row| row.get::<_, u64>(0),
    ).map(|seq| seq.max(minimum)).map_err(|_| "STORAGE_FAILED")
}

pub(crate) fn admitted(db: &Connection, session: &str, item: &str, id: &str) -> Result<()> {
    db.execute("INSERT INTO inbox_generations(enqueue_id,session,item,mode,native_rowid,native_pending) SELECT ?,session,id,'recoverable',rowid,pending FROM items WHERE id=? AND session=?",
        params![id,item,session]).map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}

struct Generation {
    id: String,
    mode: String,
    terminal: Option<String>,
}
fn generation(db: &Connection, session: &str, item: &str) -> Result<Option<Generation>> {
    db.query_row("SELECT g.enqueue_id,g.mode,g.terminal_id FROM inbox_generations g JOIN admission_events a ON a.item=g.item AND a.session=g.session AND json_extract(a.event,'$.id')=g.enqueue_id WHERE g.item=? AND g.session=?",
        params![item,session], |row| Ok(Generation { id:row.get(0)?,mode:row.get(1)?,terminal:row.get(2)? }))
        .optional().map_err(|_| "STORAGE_FAILED")
}

pub(crate) fn baseline(db: &Connection, session: &str, item: &str) -> Result<()> {
    if let Some(generation) = generation(db, session, item)? {
        db.execute(
            "UPDATE inbox_generations SET mode='baseline' WHERE enqueue_id=?",
            [generation.id],
        )
        .map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}

pub(crate) fn delivery_changed(
    db: &Connection,
    session: &str,
    item: &str,
    event: &Value,
) -> Result<()> {
    if let Some(generation) = generation(db, session, item)? {
        if generation.terminal.is_some() {
            return Err("STORAGE_FAILED");
        }
        db.execute("INSERT INTO inbox_delivery_heads VALUES (?,?) ON CONFLICT(enqueue_id) DO UPDATE SET event_id=excluded.event_id",
            params![generation.id,event["id"].as_str().ok_or("STORAGE_FAILED")?])
            .map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}

pub(crate) fn terminal(db: &Connection, session: &str, item: &str, event: &Value) -> Result<()> {
    if let Some(generation) = generation(db, session, item)? {
        if generation.terminal.is_some() {
            return Err("STORAGE_FAILED");
        }
        db.execute(
            "UPDATE inbox_generations SET terminal_id=? WHERE enqueue_id=?",
            params![event["id"].as_str().ok_or("STORAGE_FAILED")?, generation.id],
        )
        .map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}

pub(crate) fn delivered(db: &Connection, session: &str, item: &str) -> Result<()> {
    let notice: bool = db
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM job_notifications WHERE notification_id=? AND session=?)",
            params![item, session],
            |row| row.get(0),
        )
        .map_err(|_| "STORAGE_FAILED")?;
    if !notice {
        let Some(generation) = generation(db, session, item)? else {
            return Ok(());
        };
        if generation.mode != "recoverable" {
            return Ok(());
        }
        if generation.terminal.is_some() {
            return Err("STORAGE_FAILED");
        }
    }
    let seq = sequence(db, session, 0)?;
    let id: String = db
        .query_row("SELECT 'evt_' || lower(hex(randomblob(16)))", [], |row| {
            row.get(0)
        })
        .map_err(|_| "STORAGE_FAILED")?;
    let directory: String = db
        .query_row("SELECT directory FROM identity LIMIT 1", [], |row| {
            row.get(0)
        })
        .map_err(|_| "STORAGE_FAILED")?;
    let created = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| "STORAGE_FAILED")?
        .as_millis() as u64;
    let event = json!({"id":id,"created":created,"type":"session.inbox.delivered",
        "data":{"sessionID":session,"inboxID":item},"location":{"directory":directory},
        "durable":{"aggregateID":session,"seq":seq,"version":1}});
    db.execute(
        "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
        params![
            item,
            session,
            seq,
            "session.inbox.delivered",
            event.to_string()
        ],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    if notice {
        let updated = db.execute("UPDATE job_notifications SET delivered_event=? WHERE notification_id=? AND session=? AND delivered_event IS NULL", params![event.to_string(),item,session]).map_err(|_| "STORAGE_FAILED")?;
        if updated != 1 {
            return Err("STORAGE_FAILED");
        }
        return Ok(());
    }
    terminal(db, session, item, &event)
}

struct Fact {
    item: String,
    session: String,
    seq: u64,
    kind: String,
    event: Value,
}
impl Fact {
    fn validate(&self) -> Result<()> {
        if self.event["id"].as_str().is_none_or(str::is_empty)
            || self.event["type"] != self.kind
            || self.event["created"].as_u64().is_none()
            || self.event["durable"]["aggregateID"] != self.session
            || self.event["durable"]["seq"].as_u64() != Some(self.seq)
            || self.event["durable"]["version"] != 1
            || self.event["data"]["sessionID"] != self.session
            || self.event["data"]["inboxID"] != self.item
        {
            return Err("STORAGE_FAILED");
        }
        Ok(())
    }
}

fn payload(enqueue: &Value) -> Result<&Value> {
    let payload = &enqueue["data"]["item"]["payload"];
    payload["text"]
        .as_str()
        .filter(|text| !text.is_empty() && text.len() <= 65536)
        .ok_or("STORAGE_FAILED")?;
    if !matches!(
        enqueue["data"]["item"]["type"].as_str(),
        Some("user" | "synthetic")
    ) || !matches!(
        enqueue["data"]["item"]["delivery"].as_str(),
        Some("queue" | "steer")
    ) || payload
        .get("metadata")
        .is_some_and(|metadata| !metadata.is_object())
    {
        return Err("STORAGE_FAILED");
    }
    Ok(payload)
}
fn user(enqueue: &Value, delivered: &Value) -> Result<Value> {
    let payload = payload(enqueue)?;
    let text = &payload["text"];
    let mut value = json!({"id":enqueue["data"]["inboxID"],"type":enqueue["data"]["item"]["type"],"text":text,
        "time":{"created":delivered["created"]}});
    if let Some(metadata) = payload.get("metadata") {
        value["metadata"] = metadata.clone();
    }
    if let Some(description) = payload.get("description") {
        value["description"] = description.clone();
    }
    Ok(value)
}

pub(crate) fn view(db: &Connection, session: &str, item: &str) -> Result<Option<Value>> {
    let notice = db.query_row("SELECT enqueue_event,delivered_event FROM job_notifications WHERE notification_id=? AND session=?", params![item,session], |row| Ok((row.get::<_,String>(0)?,row.get::<_,Option<String>>(1)?))).optional().map_err(|_| "STORAGE_FAILED")?;
    if let Some((enqueue, delivered)) = notice {
        let Some(delivered) = delivered else {
            return Ok(None);
        };
        let enqueue: Value = serde_json::from_str(&enqueue).map_err(|_| "STORAGE_FAILED")?;
        let event: Value = serde_json::from_str(&delivered).map_err(|_| "STORAGE_FAILED")?;
        let payload = &enqueue["data"]["item"]["payload"];
        return Ok(Some(
            json!({"user":{"id":item,"type":"synthetic","text":payload["text"],"description":payload["description"],"metadata":payload["metadata"],"time":{"created":event["created"]}},"event":event}),
        ));
    }
    let Some(generation) = generation(db, session, item)? else {
        return Ok(None);
    };
    let Some(terminal) = generation.terminal else {
        return Ok(None);
    };
    let raw: String = db
        .query_row(
            "SELECT event FROM admission_events WHERE item=? AND session=?",
            params![item, session],
            |row| row.get(0),
        )
        .map_err(|_| "STORAGE_FAILED")?;
    let enqueue: Value = serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED")?;
    let (kind, raw): (String, String) = db.query_row(
        "SELECT kind,event FROM inbox_events WHERE item=? AND session=? AND seq>? AND kind IN ('session.inbox.delivered','session.inbox.cancelled') ORDER BY seq LIMIT 1",
        params![item,session,enqueue["durable"]["seq"].as_u64().ok_or("STORAGE_FAILED")?],
        |row| Ok((row.get(0)?,row.get(1)?))).map_err(|_| "STORAGE_FAILED")?;
    let event: Value = serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED")?;
    if event["id"] != terminal {
        return Err("STORAGE_FAILED");
    }
    if kind == "session.inbox.cancelled" {
        return Ok(None);
    }
    if kind != "session.inbox.delivered" {
        return Err("STORAGE_FAILED");
    }
    Ok(Some(json!({"user":user(&enqueue,&event)?,"event":event})))
}

pub(crate) fn users(db: &Connection, session: &str, items: &[Value]) -> Result<Value> {
    let mut result = Map::new();
    for item in items {
        if let Some(id) = item.as_str() {
            if let Some(view) = view(db, session, id)? {
                result.insert(id.to_owned(), view);
            }
        }
    }
    Ok(Value::Object(result))
}

struct Placement {
    index: usize,
    seq: Option<u64>,
    content: Option<Json>,
}

pub(crate) fn recover(db: &Connection, path: &str) -> Result<()> {
    let mut statement = db.prepare("SELECT enqueue_id,session,item,native_rowid,native_pending,terminal_id FROM inbox_generations WHERE mode='recoverable' ORDER BY native_rowid")
        .map_err(|_| "STORAGE_FAILED")?;
    let generations = statement
        .query_map([], |row| {
            Ok((
                row.get::<_, String>(0)?,
                row.get::<_, String>(1)?,
                row.get::<_, String>(2)?,
                row.get::<_, i64>(3)?,
                row.get::<_, i64>(4)?,
                row.get::<_, Option<String>>(5)?,
            ))
        })
        .map_err(|_| "STORAGE_FAILED")?
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| "STORAGE_FAILED")?;
    if generations.is_empty() {
        return Ok(());
    }
    // Read only pairs governed by rollout metadata. Unmarked legacy streams are
    // baseline, including incomplete prefixes; opening them imposes no replay.
    let mut statement = db.prepare("WITH selected AS (SELECT DISTINCT session,item FROM inbox_generations WHERE mode='recoverable') SELECT a.item,a.session,a.seq,'session.inbox.enqueued',a.event FROM selected g JOIN admission_events a ON a.item=g.item AND a.session=g.session UNION ALL SELECT a.item,a.session,a.seq,a.kind,a.event FROM selected g JOIN inbox_events a ON a.item=g.item AND a.session=g.session ORDER BY 2,3")
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = statement
        .query_map([], |row| {
            Ok((
                row.get::<_, String>(0)?,
                row.get::<_, String>(1)?,
                row.get::<_, u64>(2)?,
                row.get::<_, String>(3)?,
                row.get::<_, String>(4)?,
            ))
        })
        .map_err(|_| "STORAGE_FAILED")?;
    let mut facts = BTreeMap::<(String, String), Vec<Fact>>::new();
    let mut identities = HashMap::new();
    let mut duplicates = HashSet::new();
    for row in rows {
        let (item, session, seq, kind, raw) = row.map_err(|_| "STORAGE_FAILED")?;
        let key = (session.clone(), item.clone());
        let group = facts.entry(key.clone()).or_default();
        // Decode adjacent baseline facts only enough to identify a boundary;
        // their unsupported payloads are not required by this generation.
        let event: Value = serde_json::from_str(&raw).unwrap_or(Value::Null);
        if let Some(id) = event["id"].as_str() {
            if identities
                .insert(id.to_owned(), (key, group.len()))
                .is_some()
            {
                duplicates.insert(id.to_owned());
            }
        }
        group.push(Fact {
            item,
            session,
            seq,
            kind,
            event,
        });
    }
    let mut placements = HashMap::<(String, String), Vec<Placement>>::new();
    let mut loaded = HashSet::new();
    for (_, session, _, _, _, _) in &generations {
        if !loaded.insert(session.clone()) {
            continue;
        }
        // Native history is placement/baseline only. Preserve its UTF-16/tool
        // values and bytes; event payloads, never this history, rebuild Users.
        for (index, message) in raw_messages(db, session)
            .map_err(|_| "STORAGE_FAILED")?
            .iter()
            .enumerate()
        {
            if !message.get("role").is_some_and(|role| role.is("user")) {
                continue;
            }
            if let Some(item) = message.get("itemID").and_then(Json::text) {
                placements
                    .entry((session.clone(), item))
                    .or_default()
                    .push(Placement {
                        index,
                        seq: message.get("seq").and_then(Json::integer),
                        content: message.get("content").cloned(),
                    });
            }
        }
    }
    let mut current = HashMap::new();
    let mut plans = Vec::new();
    let mut rowids = HashSet::new();
    for (id, session, item, rowid, pending, terminal_id) in generations {
        if rowid <= 0 || !matches!(pending, 1 | 2) || duplicates.contains(&id) {
            return Err("STORAGE_FAILED");
        }
        let (key, index) = identities.get(&id).ok_or("STORAGE_FAILED")?;
        let group = facts.get(key).ok_or("STORAGE_FAILED")?;
        let enqueue = &group[*index];
        enqueue.validate()?;
        if enqueue.kind != "session.inbox.enqueued"
            || enqueue.session != session
            || enqueue.item != item
        {
            return Err("STORAGE_FAILED");
        }
        if let Entry::Vacant(entry) = current.entry(item.clone()) {
            let raw: String = db
                .query_row(
                    "SELECT event FROM admission_events WHERE item=?",
                    [&item],
                    |row| row.get(0),
                )
                .map_err(|_| "STORAGE_FAILED")?;
            let event: Value = serde_json::from_str(&raw).unwrap_or(Value::Null);
            entry.insert(event["id"].as_str().map(str::to_owned));
        }
        // These disjoint generation spans are visited once, not rescanned for
        // every generation in the Session.
        let mut mode = pending;
        let mut previous_seq = enqueue.seq;
        let mut changed_id = None;
        let mut terminal = None;
        for fact in group[*index + 1..]
            .iter()
            .take_while(|fact| fact.kind != "session.inbox.enqueued")
        {
            fact.validate()?;
            if fact.seq <= previous_seq
                || terminal.is_some()
                || duplicates.contains(fact.event["id"].as_str().ok_or("STORAGE_FAILED")?)
            {
                return Err("STORAGE_FAILED");
            }
            previous_seq = fact.seq;
            if fact.kind == "session.inbox.delivery.changed" {
                let next = match fact.event["data"]["delivery"].as_str() {
                    Some("queue") => 1,
                    Some("steer") => 2,
                    _ => return Err("STORAGE_FAILED"),
                };
                if next == mode
                    || fact.event["data"]
                        .as_object()
                        .is_none_or(|data| data.len() != 3)
                {
                    return Err("STORAGE_FAILED");
                }
                mode = next;
                changed_id = fact.event["id"].as_str();
                continue;
            }
            if !matches!(
                fact.kind.as_str(),
                "session.inbox.delivered" | "session.inbox.cancelled"
            ) || fact.event["data"]
                .as_object()
                .is_none_or(|data| data.len() != 2)
            {
                return Err("STORAGE_FAILED");
            }
            terminal = Some(fact);
        }
        let head: Option<String> = db
            .query_row(
                "SELECT event_id FROM inbox_delivery_heads WHERE enqueue_id=?",
                [&id],
                |row| row.get(0),
            )
            .optional()
            .map_err(|_| "STORAGE_FAILED")?;
        if changed_id != head.as_deref()
            || terminal.map(|fact| fact.event["id"].as_str()) != terminal_id.as_deref().map(Some)
        {
            return Err("STORAGE_FAILED");
        }
        let cancelled = terminal.is_some_and(|fact| fact.kind == "session.inbox.cancelled");
        if current.get(&item).and_then(Option::as_deref) != Some(id.as_str()) {
            if !cancelled {
                return Err("STORAGE_FAILED");
            }
            continue;
        }
        let delivered = terminal.filter(|fact| fact.kind == "session.inbox.delivered");
        let payload = payload(&enqueue.event)?;
        let projected = delivered
            .map(|fact| user(&enqueue.event, &fact.event))
            .transpose()?;
        let matches = placements
            .get(&(session.clone(), item.clone()))
            .map(Vec::as_slice)
            .unwrap_or(&[]);
        if delivered.is_some() {
            if matches.len() != 1
                || matches[0].seq != Some(matches[0].index as u64 + 1)
                || !matches[0]
                    .content
                    .as_ref()
                    .is_some_and(|content| content.is(payload["text"].as_str().unwrap()))
            {
                return Err("STORAGE_FAILED");
            }
        } else if !matches.is_empty() {
            return Err("STORAGE_FAILED");
        }
        let state = if cancelled {
            -1
        } else if delivered.is_some() {
            0
        } else {
            mode
        };
        let existing = db
            .query_row(
                "SELECT rowid,session,text,pending FROM items WHERE id=?",
                [&item],
                |row| {
                    Ok((
                        row.get::<_, i64>(0)?,
                        row.get::<_, String>(1)?,
                        row.get::<_, String>(2)?,
                        row.get::<_, i64>(3)?,
                    ))
                },
            )
            .optional()
            .map_err(|_| "STORAGE_FAILED")?;
        if let Some((actual_rowid, owner, text, actual_state)) = existing {
            if actual_rowid != rowid
                || owner != session
                || payload["text"] != text
                || actual_state != state
            {
                return Err("STORAGE_FAILED");
            }
        } else if db
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM items WHERE rowid=?)",
                [rowid],
                |row| row.get::<_, bool>(0),
            )
            .map_err(|_| "STORAGE_FAILED")?
        {
            return Err("STORAGE_FAILED");
        }
        if !rowids.insert(rowid) {
            return Err("STORAGE_FAILED");
        }
        plans.push((
            item,
            session,
            rowid,
            state,
            enqueue.event.clone(),
            projected,
        ));
    }
    // Validate the entire selected prefix before repairing either projection.
    let mut sidecar = if Path::new(&format!("{path}.tui.sqlite")).exists() {
        Some(Connection::open(format!("{path}.tui.sqlite")).map_err(|_| "STORAGE_FAILED")?)
    } else {
        None
    };
    let transaction = sidecar
        .as_mut()
        .map(Connection::transaction)
        .transpose()
        .map_err(|_| "STORAGE_FAILED")?;
    for (item, session, rowid, state, enqueue, projected) in plans {
        db.execute(
            "INSERT OR IGNORE INTO items(rowid,id,session,text,pending) VALUES (?,?,?,?,?)",
            params![
                rowid,
                item,
                session,
                enqueue["data"]["item"]["payload"]["text"]
                    .as_str()
                    .ok_or("STORAGE_FAILED")?,
                state
            ],
        )
        .map_err(|_| "STORAGE_FAILED")?;
        if let Some(sidecar) = &transaction {
            if state == -1 {
                sidecar
                    .execute(
                        "DELETE FROM tui_items WHERE id=? AND session=?",
                        params![item, session],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                sidecar.execute("DELETE FROM tui_messages WHERE id=? AND session=? AND json_extract(data,'$.type')='user'", params![item,session])
                    .map_err(|_| "STORAGE_FAILED")?;
                continue;
            }
            let admission = json!({"id":item,"sessionID":session,"time":{"created":enqueue["created"]},"type":enqueue["data"]["item"]["type"],"payload":enqueue["data"]["item"]["payload"],"delivery":enqueue["data"]["item"]["delivery"]});
            sidecar.execute("INSERT INTO tui_items VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data WHERE tui_items.session!=excluded.session OR tui_items.data!=excluded.data",
                params![item,session,admission.to_string()]).map_err(|_| "STORAGE_FAILED")?;
            if let Some(projected) = projected {
                sidecar.execute("INSERT INTO tui_messages VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data WHERE tui_messages.session!=excluded.session OR tui_messages.data!=excluded.data",
                    params![item,session,projected.to_string()]).map_err(|_| "STORAGE_FAILED")?;
            }
        }
    }
    if let Some(transaction) = transaction {
        transaction.commit().map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}

pub(crate) fn message(db: &Connection, session: &str, item: &Value) -> Result<Value> {
    let mut message = json!({"role":"user","content":item["text"],"itemID":item["itemID"]});
    let notice = db
        .query_row(
            "SELECT enqueue_event FROM job_notifications WHERE notification_id=?1 AND session=?2 UNION ALL SELECT event FROM admission_events WHERE item=?1 AND session=?2 AND json_extract(event,'$.data.item.type')='synthetic' LIMIT 1",
            params![item["itemID"].as_str().ok_or("STORAGE_FAILED")?, session],
            |row| row.get::<_, String>(0),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    if let Some(raw) = notice {
        let event: Value = serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED")?;
        let payload = &event["data"]["item"]["payload"];
        if event["data"]["item"]["type"] != "synthetic" || payload["text"] != item["text"] {
            return Err("STORAGE_FAILED");
        }
        message["id"] = item["itemID"].clone();
        message["type"] = json!("synthetic");
        for key in ["description", "metadata"] {
            if let Some(value) = payload.get(key) {
                message[key] = value.clone();
            }
        }
    }
    Ok(message)
}
