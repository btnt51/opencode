//! Guarded local replay into a closed, exclusively owned native Session profile.
use crate::session_storage::{self, event_log, instruction_json::Json, projection};
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use serde_json::{json, Value};
use std::fmt;
use std::path::Path;
use std::sync::Mutex;
use std::time::Duration;

#[derive(Clone, Debug)]
pub struct SerializedEvent {
    pub id: String,
    pub created: u64,
    pub event_type: String,
    pub aggregate_id: String,
    pub seq: u64,
    pub data: Value,
}
#[derive(Clone, Debug, Default)]
pub struct ReplayOptions {
    pub owner_id: Option<String>,
    pub strict_owner: bool,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ReplayError {
    InvalidInput,
    Storage,
    OwnerConflict,
    SequenceConflict,
    DivergentReplay,
}
impl fmt::Display for ReplayError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for ReplayError {}
impl From<rusqlite::Error> for ReplayError {
    fn from(_: rusqlite::Error) -> Self {
        Self::Storage
    }
}
struct Store {
    db: Connection,
    directory: String,
    sidecar: bool,
}
pub struct ReplayRuntime {
    store: Mutex<Store>,
}

impl ReplayRuntime {
    pub fn open(path: &Path) -> Result<Self, ReplayError> {
        if !path.is_absolute() || !path.is_file() || path.to_str().is_none() {
            return Err(ReplayError::InvalidInput);
        }
        let mut db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        db.busy_timeout(Duration::ZERO)?;
        let app: i64 = db.pragma_query_value(None, "application_id", |row| row.get(0))?;
        let version: i64 = db.pragma_query_value(None, "user_version", |row| row.get(0))?;
        if app != 0x4d324131 || version != 1 {
            return Err(ReplayError::InvalidInput);
        }
        db.pragma_update(None, "locking_mode", "EXCLUSIVE")?;
        let sidecar = std::path::PathBuf::from(format!("{}.tui.sqlite", path.to_str().unwrap()));
        let attached = sidecar.is_file();
        if attached {
            db.execute(
                "ATTACH DATABASE ? AS replay_tui",
                [sidecar.to_str().ok_or(ReplayError::InvalidInput)?],
            )?;
        }
        let transaction = db.transaction_with_behavior(TransactionBehavior::Exclusive)?;
        let directory: String =
            transaction.query_row("SELECT directory FROM identity", [], |row| row.get(0))?;
        if directory.is_empty() {
            return Err(ReplayError::InvalidInput);
        }
        projection::initialize(&transaction).map_err(storage)?;
        transaction.execute_batch("CREATE TABLE IF NOT EXISTS session_replay_owners(aggregate_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL);")?;
        transaction.commit()?;
        // No recovery/runtime/job service is constructed. Connection drop releases
        // the same EXCLUSIVE locking-mode lease used by the native agent.
        Ok(Self {
            store: Mutex::new(Store {
                db,
                directory,
                sidecar: attached,
            }),
        })
    }

    pub fn claim(&self, aggregate_id: &str, owner_id: &str) -> Result<(), ReplayError> {
        if !identifier(aggregate_id) || owner_id.is_empty() {
            return Err(ReplayError::InvalidInput);
        }
        let mut store = self.store.lock().map_err(|_| ReplayError::Storage)?;
        let transaction = store.db.transaction()?;
        require_session(&transaction, aggregate_id)?;
        set_owner(&transaction, aggregate_id, owner_id)?;
        transaction.commit()?;
        Ok(())
    }

    pub fn replay(
        &self,
        event: SerializedEvent,
        options: ReplayOptions,
    ) -> Result<(), ReplayError> {
        let (event_type, version) = match event.event_type.as_str() {
            "session.inbox.enqueued.1" => ("session.inbox.enqueued", 1),
            "session.inbox.cancelled.1" => ("session.inbox.cancelled", 1),
            "session.inbox.delivered.1" => ("session.inbox.delivered", 1),
            "session.inbox.delivery.changed.1" => ("session.inbox.delivery.changed", 1),
            _ => return Err(ReplayError::InvalidInput),
        };
        let item = validate(&event, event_type)?;
        if options.owner_id.as_ref().is_some_and(String::is_empty) {
            return Err(ReplayError::InvalidInput);
        }
        let mut store = self.store.lock().map_err(|_| ReplayError::Storage)?;
        let directory = store.directory.clone();
        let sidecar = store.sidecar;
        let transaction = store.db.transaction()?;
        require_session(&transaction, &event.aggregate_id)?;
        let owner = transaction
            .query_row(
                "SELECT owner_id FROM session_replay_owners WHERE aggregate_id=?",
                [&event.aggregate_id],
                |row| row.get::<_, String>(0),
            )
            .optional()?;
        let mismatch = owner
            .as_ref()
            .is_some_and(|owner| Some(owner) != options.owner_id.as_ref());
        if options.strict_owner && mismatch {
            return Err(ReplayError::OwnerConflict);
        }
        let latest = event_log::latest(&transaction, &event.aggregate_id).map_err(storage)?;
        if latest.is_some_and(|latest| event.seq <= latest) {
            let stored =
                event_log::stored(&transaction, &event.aggregate_id, event.seq).map_err(storage)?;
            if !stored
                .as_ref()
                .is_some_and(|stored| exact(&event, event_type, version, stored))
            {
                return Err(ReplayError::DivergentReplay);
            }
            if owner.is_none() {
                if let Some(owner) = &options.owner_id {
                    set_owner(&transaction, &event.aggregate_id, owner)?;
                }
            }
            transaction.commit()?;
            return Ok(());
        }
        if mismatch {
            return Ok(());
        }
        if event.seq != latest.map_or(0, |seq| seq + 1) {
            return Err(ReplayError::SequenceConflict);
        }
        let occupied: bool = transaction.query_row("SELECT EXISTS(SELECT 1 FROM admission_events WHERE json_extract(event,'$.id')=?1) OR EXISTS(SELECT 1 FROM inbox_events WHERE json_extract(event,'$.id')=?1)", [&event.id], |row| row.get(0))?;
        if occupied {
            return Err(ReplayError::DivergentReplay);
        }
        let envelope = json!({"id":event.id,"created":event.created,"type":event_type,"data":event.data,
            "location":{"directory":directory},"durable":{"aggregateID":event.aggregate_id,"seq":event.seq,"version":version}});
        apply(&transaction, sidecar, &event.aggregate_id, &item, &envelope)?;
        if owner.is_none() {
            if let Some(owner) = &options.owner_id {
                set_owner(&transaction, &event.aggregate_id, owner)?;
            }
        }
        transaction.commit()?;
        Ok(())
    }
}

fn storage(_: &'static str) -> ReplayError {
    ReplayError::Storage
}
fn identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
}
fn require_session(db: &Connection, session: &str) -> Result<(), ReplayError> {
    let exists: bool = db.query_row(
        "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
        [session],
        |row| row.get(0),
    )?;
    if !exists {
        return Err(ReplayError::InvalidInput);
    }
    Ok(())
}
fn set_owner(db: &Connection, session: &str, owner: &str) -> Result<(), ReplayError> {
    db.execute("INSERT INTO session_replay_owners VALUES (?,?) ON CONFLICT(aggregate_id) DO UPDATE SET owner_id=excluded.owner_id", params![session,owner])?;
    Ok(())
}
fn exact(event: &SerializedEvent, event_type: &str, version: u64, stored: &Value) -> bool {
    stored["id"] == event.id
        && stored["type"] == event_type
        && stored["created"].as_u64() == Some(event.created)
        && stored["durable"]["aggregateID"] == event.aggregate_id
        && stored["durable"]["seq"].as_u64() == Some(event.seq)
        && stored["durable"]["version"] == version
        && stored["data"] == event.data
}
fn validate(event: &SerializedEvent, event_type: &str) -> Result<String, ReplayError> {
    if !identifier(&event.aggregate_id)
        || !event.id.starts_with("evt_")
        || event.seq > 9_007_199_254_740_991
        || event.created > 9_007_199_254_740_991
        || event.data["sessionID"] != event.aggregate_id
    {
        return Err(ReplayError::InvalidInput);
    }
    let item = event.data["inboxID"]
        .as_str()
        .filter(|item| identifier(item))
        .ok_or(ReplayError::InvalidInput)?;
    let data = event.data.as_object().ok_or(ReplayError::InvalidInput)?;
    match event_type {
        "session.inbox.enqueued" => {
            let value = &event.data["item"];
            let payload = value["payload"]
                .as_object()
                .ok_or(ReplayError::InvalidInput)?;
            let kind = value["type"].as_str().ok_or(ReplayError::InvalidInput)?;
            if data.len() != 3
                || value.as_object().is_none_or(|value| value.len() != 3)
                || !matches!(value["delivery"].as_str(), Some("queue" | "steer"))
                || !matches!(kind, "user" | "synthetic")
                || payload
                    .get("text")
                    .and_then(Value::as_str)
                    .is_none_or(|text| text.is_empty() || kind == "user" && text.len() > 65536)
                || payload
                    .get("metadata")
                    .is_some_and(|metadata| !metadata.is_object())
                || payload
                    .get("description")
                    .is_some_and(|description| kind != "synthetic" || !description.is_string())
                || payload
                    .keys()
                    .any(|key| !matches!(key.as_str(), "text" | "metadata" | "description"))
            {
                return Err(ReplayError::InvalidInput);
            }
        }
        "session.inbox.delivery.changed"
            if data.len() == 3
                && matches!(
                    data.get("delivery").and_then(Value::as_str),
                    Some("queue" | "steer")
                ) => {}
        "session.inbox.cancelled" | "session.inbox.delivered" if data.len() == 2 => {}
        _ => return Err(ReplayError::InvalidInput),
    }
    Ok(item.to_owned())
}

fn apply(
    db: &Connection,
    sidecar: bool,
    session: &str,
    item: &str,
    event: &Value,
) -> Result<(), ReplayError> {
    if event["type"] == "session.inbox.enqueued" {
        if event["data"]["item"]["type"] != "user" {
            return Err(ReplayError::InvalidInput);
        }
        let released = session_storage::released(db, item).map_err(storage)?;
        let producer_owned: bool = db.query_row(
            "SELECT EXISTS(SELECT 1 FROM job_notifications WHERE notification_id=?)",
            [item],
            |row| row.get(0),
        )?;
        if producer_owned {
            return Err(ReplayError::InvalidInput);
        }
        let occupied: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM items WHERE id=?1) OR EXISTS(SELECT 1 FROM admission_events WHERE item=?1)", [item], |row| row.get(0))?;
        let historical: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM sessions s,json_each(s.history) h WHERE json_extract(h.value,'$.itemID')=?1 OR json_extract(h.value,'$.id')=?1)", [item], |row| row.get(0))?;
        if historical || occupied && !released {
            return Err(ReplayError::InvalidInput);
        }
        if sidecar {
            let conflicting: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM replay_tui.tui_messages WHERE id=? AND json_extract(data,'$.type')!='user')", [item], |row| row.get(0))?;
            if conflicting {
                return Err(ReplayError::InvalidInput);
            }
        }
        if released {
            db.execute("INSERT INTO inbox_events SELECT item,session,seq,'session.inbox.enqueued',event FROM admission_events WHERE item=?", [item])?;
            db.execute("DELETE FROM admission_events WHERE item=?", [item])?;
            db.execute("DELETE FROM items WHERE id=?", [item])?;
        }
        let pending = if event["data"]["item"]["delivery"] == "steer" {
            2
        } else {
            1
        };
        db.execute(
            "INSERT INTO items VALUES (?,?,?,?)",
            params![
                item,
                session,
                event["data"]["item"]["payload"]["text"].as_str(),
                pending
            ],
        )?;
        db.execute(
            "INSERT INTO admission_events VALUES (?,?,?,?)",
            params![
                item,
                session,
                event["durable"]["seq"].as_u64(),
                event.to_string()
            ],
        )?;
        projection::admitted(
            db,
            session,
            item,
            event["id"].as_str().ok_or(ReplayError::InvalidInput)?,
        )
        .map_err(storage)?;
        if sidecar {
            let admission = json!({"id":item,"sessionID":session,"time":{"created":event["created"]},"type":"user","payload":event["data"]["item"]["payload"],"delivery":event["data"]["item"]["delivery"]});
            db.execute("INSERT INTO replay_tui.tui_items VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data", params![item,session,admission.to_string()])?;
            if released {
                db.execute("DELETE FROM replay_tui.tui_messages WHERE id=? AND json_extract(data,'$.type')='user'", [item])?;
            }
        }
        return Ok(());
    }
    let current = db.query_row("SELECT i.session,i.text,i.pending,a.event FROM items i JOIN admission_events a ON a.item=i.id AND a.session=i.session WHERE i.id=?", [item], |row| Ok((row.get::<_,String>(0)?,row.get::<_,String>(1)?,row.get::<_,i64>(2)?,row.get::<_,String>(3)?))).optional()?;
    let (owner, text, pending, raw) = current.ok_or(ReplayError::InvalidInput)?;
    let enqueue: Value = serde_json::from_str(&raw).map_err(|_| ReplayError::Storage)?;
    let original = SerializedEvent {
        id: enqueue["id"]
            .as_str()
            .ok_or(ReplayError::InvalidInput)?
            .to_owned(),
        created: enqueue["created"]
            .as_u64()
            .ok_or(ReplayError::InvalidInput)?,
        event_type: enqueue["type"]
            .as_str()
            .ok_or(ReplayError::InvalidInput)?
            .to_owned(),
        aggregate_id: enqueue["durable"]["aggregateID"]
            .as_str()
            .ok_or(ReplayError::InvalidInput)?
            .to_owned(),
        seq: enqueue["durable"]["seq"]
            .as_u64()
            .ok_or(ReplayError::InvalidInput)?,
        data: enqueue["data"].clone(),
    };
    if validate(&original, &original.event_type)? != item
        || original.aggregate_id != session
        || original.event_type != "session.inbox.enqueued"
        || enqueue["durable"]["version"] != 1
        || original.seq
            >= event["durable"]["seq"]
                .as_u64()
                .ok_or(ReplayError::InvalidInput)?
    {
        return Err(ReplayError::InvalidInput);
    }
    if owner != session
        || !matches!(pending, 1 | 2)
        || enqueue["data"]["item"]["type"] != "user"
        || enqueue["data"]["item"]["payload"]["text"] != text
    {
        return Err(ReplayError::InvalidInput);
    }
    let history = session_storage::raw_messages(db, session).map_err(storage)?;
    if history
        .iter()
        .any(|message| message.get("itemID").is_some_and(|id| id.is(item)))
    {
        return Err(ReplayError::InvalidInput);
    }
    let known: bool = db.query_row(
        "SELECT EXISTS(SELECT 1 FROM inbox_generations WHERE enqueue_id=?)",
        [enqueue["id"].as_str().ok_or(ReplayError::Storage)?],
        |row| row.get(0),
    )?;
    if !known {
        // Explicit application to a proven legacy pending row is legitimate; its
        // old enqueue remains baseline and is never reconstructed as pending.
        projection::admitted(db, session, item, enqueue["id"].as_str().unwrap())
            .map_err(storage)?;
        projection::baseline(db, session, item).map_err(storage)?;
    }
    if event["type"] == "session.inbox.delivery.changed" {
        let mode = if event["data"]["delivery"] == "steer" {
            2
        } else {
            1
        };
        if mode == pending {
            return Err(ReplayError::InvalidInput);
        }
        db.execute(
            "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
            params![
                item,
                session,
                event["durable"]["seq"].as_u64(),
                event["type"].as_str(),
                event.to_string()
            ],
        )?;
        db.execute("UPDATE items SET pending=? WHERE id=?", params![mode, item])?;
        projection::delivery_changed(db, session, item, event).map_err(storage)?;
        return Ok(());
    }
    if event["type"] == "session.inbox.delivered" {
        session_storage::append_json(db,session,vec![Json::from_value(&json!({"role":"user","content":enqueue["data"]["item"]["payload"]["text"],"itemID":item}))])
            .map_err(|error| if error == "LIMIT_EXCEEDED" { ReplayError::InvalidInput } else { ReplayError::Storage })?;
    }
    db.execute(
        "INSERT INTO inbox_events VALUES (?,?,?,?,?)",
        params![
            item,
            session,
            event["durable"]["seq"].as_u64(),
            event["type"].as_str(),
            event.to_string()
        ],
    )?;
    db.execute(
        "UPDATE items SET pending=? WHERE id=?",
        params![
            if event["type"] == "session.inbox.delivered" {
                0
            } else {
                -1
            },
            item
        ],
    )?;
    projection::terminal(db, session, item, event).map_err(storage)?;
    if sidecar {
        if event["type"] == "session.inbox.cancelled" {
            db.execute(
                "DELETE FROM replay_tui.tui_items WHERE id=? AND session=?",
                params![item, session],
            )?;
        } else {
            let view = projection::view(db, session, item)
                .map_err(storage)?
                .ok_or(ReplayError::Storage)?;
            db.execute("INSERT INTO replay_tui.tui_messages VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET session=excluded.session,data=excluded.data", params![item,session,view["user"].to_string()])?;
        }
    }
    Ok(())
}
