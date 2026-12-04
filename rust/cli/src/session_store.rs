//! Trusted local admission into an existing, exclusively owned Session profile.
use crate::session_storage::{self, projection};
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use serde_json::{json, Map, Value};
use std::path::Path;
use std::sync::Mutex;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PromotionScope {
    Input,
    Steer,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Delivery {
    Queue,
    Steer,
}
impl Delivery {
    fn name(self) -> &'static str {
        match self {
            Self::Queue => "queue",
            Self::Steer => "steer",
        }
    }
}
#[derive(Clone, Debug, PartialEq)]
pub struct SyntheticInput {
    pub id: String,
    pub text: String,
    pub description: Option<String>,
    pub metadata: Option<Map<String, Value>>,
    pub delivery: Delivery,
}
#[derive(Clone, Debug, PartialEq)]
pub struct SyntheticPayload {
    pub text: String,
    pub description: Option<String>,
    pub metadata: Option<Map<String, Value>>,
}
#[derive(Clone, Debug, PartialEq)]
pub struct Admission {
    pub id: String,
    pub session_id: String,
    pub created: u64,
    pub delivery: Delivery,
    pub payload: SyntheticPayload,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum SessionError {
    NotFound,
    InvalidInput,
    Conflict,
    Storage,
}
impl std::fmt::Display for SessionError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for SessionError {}
impl From<rusqlite::Error> for SessionError {
    fn from(_: rusqlite::Error) -> Self {
        Self::Storage
    }
}

pub struct SessionStore {
    db: Mutex<Connection>,
}
pub struct SessionHandle<'a> {
    store: &'a SessionStore,
    session_id: String,
}
impl SessionStore {
    pub fn open(path: &Path) -> Result<Self, SessionError> {
        if !path.is_absolute() || !path.is_file() || path.to_str().is_none() {
            return Err(SessionError::InvalidInput);
        }
        let mut db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        db.busy_timeout(Duration::ZERO)?;
        let app: i64 = db.pragma_query_value(None, "application_id", |row| row.get(0))?;
        let version: i64 = db.pragma_query_value(None, "user_version", |row| row.get(0))?;
        if app != 0x4d324131 || version != 1 {
            return Err(SessionError::InvalidInput);
        }
        db.pragma_update(None, "locking_mode", "EXCLUSIVE")?;
        let transaction = db.transaction_with_behavior(TransactionBehavior::Exclusive)?;
        projection::initialize(&transaction).map_err(storage)?;
        transaction.commit()?;
        Ok(Self { db: Mutex::new(db) })
    }
    pub fn for_session(&self, session_id: &str) -> SessionHandle<'_> {
        SessionHandle {
            store: self,
            session_id: session_id.to_owned(),
        }
    }
}
impl SessionHandle<'_> {
    pub fn next_promotable(&self, scope: PromotionScope) -> Result<Option<Value>, SessionError> {
        let db = self.store.db.lock().map_err(|_| SessionError::Storage)?;
        session_storage::directory(&db, &self.session_id).map_err(storage)?;
        session_storage::control::next(&db, &self.session_id, scope == PromotionScope::Steer)
            .map_err(storage)
    }

    pub fn synthetic(&self, input: SyntheticInput) -> Result<Admission, SessionError> {
        let mut db = self.store.db.lock().map_err(|_| SessionError::Storage)?;
        let transaction = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let directory =
            session_storage::directory(&transaction, &self.session_id).map_err(storage)?;
        if input.id.is_empty()
            || input.id.len() > 64
            || !input
                .id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
        {
            return Err(SessionError::InvalidInput);
        }
        if session_storage::released(&transaction, &input.id).map_err(storage)? {
            session_storage::retire_cancelled(&transaction, &input.id).map_err(storage)?;
        }
        let old = transaction
            .query_row(
                "SELECT session,event FROM admission_events WHERE item=?",
                [&input.id],
                |row| Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?)),
            )
            .optional()?;
        if let Some((owner, raw)) = old {
            let event: Value = serde_json::from_str(&raw).map_err(|_| SessionError::Storage)?;
            if owner != self.session_id || event["data"]["item"]["type"] != "synthetic" {
                return Err(SessionError::Conflict);
            }
            let projected =
                projection::view(&transaction, &self.session_id, &input.id).map_err(storage)?;
            return receipt(
                &self.session_id,
                &input.id,
                &event,
                projected.as_ref().map(|view| &view["user"]),
                input.delivery,
            );
        }
        let occupied: bool = transaction.query_row(
            "SELECT EXISTS(SELECT 1 FROM items WHERE id=?1) OR EXISTS(SELECT 1 FROM job_notifications WHERE notification_id=?1) OR EXISTS(SELECT 1 FROM sessions s,json_each(s.history) h WHERE json_extract(h.value,'$.itemID')=?1 OR json_extract(h.value,'$.id')=?1)",
            [&input.id], |row| row.get(0),
        )?;
        if occupied {
            return Err(SessionError::Conflict);
        }
        if input.text.is_empty() || input.text.len() > 65536 {
            return Err(SessionError::InvalidInput);
        }
        let capacity: bool = transaction.query_row(
            "SELECT COUNT(*)<32 AND COALESCE(SUM(length(CAST(text AS BLOB))),0)+?2<=262144 FROM items WHERE session=?1 AND pending IN (1,2)",
            params![self.session_id, input.text.len()], |row| row.get(0),
        )?;
        if !capacity {
            return Err(SessionError::InvalidInput);
        }
        let mut payload = json!({"text":input.text});
        if let Some(description) = input.description {
            payload["description"] = json!(description);
        }
        if let Some(metadata) = input.metadata {
            payload["metadata"] = json!(metadata);
        }
        let seq = projection::sequence(&transaction, &self.session_id, 0).map_err(storage)?;
        let id: String =
            transaction.query_row("SELECT 'evt_' || lower(hex(randomblob(16)))", [], |row| {
                row.get(0)
            })?;
        let created = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| SessionError::Storage)?
            .as_millis() as u64;
        let event = json!({"id":id,"created":created,"type":"session.inbox.enqueued",
            "data":{"sessionID":self.session_id,"inboxID":input.id,"item":{"type":"synthetic","delivery":input.delivery.name(),"payload":payload}},
            "location":{"directory":directory},"durable":{"aggregateID":self.session_id,"seq":seq,"version":1}});
        transaction.execute(
            "INSERT INTO items VALUES (?,?,?,?)",
            params![
                input.id,
                self.session_id,
                input.text,
                if input.delivery == Delivery::Queue {
                    1
                } else {
                    2
                }
            ],
        )?;
        transaction.execute(
            "INSERT INTO admission_events VALUES (?,?,?,?)",
            params![input.id, self.session_id, seq, event.to_string()],
        )?;
        projection::admitted(&transaction, &self.session_id, &input.id, &id).map_err(storage)?;
        let admission = receipt(&self.session_id, &input.id, &event, None, input.delivery)?;
        transaction.commit()?;
        Ok(admission)
    }
}
fn receipt(
    session: &str,
    id: &str,
    event: &Value,
    projected: Option<&Value>,
    requested: Delivery,
) -> Result<Admission, SessionError> {
    let payload = projected.unwrap_or(&event["data"]["item"]["payload"]);
    let created = projected
        .map(|value| &value["time"]["created"])
        .unwrap_or(&event["created"])
        .as_u64()
        .ok_or(SessionError::Storage)?;
    let delivery = if projected.is_some() {
        requested
    } else {
        match event["data"]["item"]["delivery"].as_str() {
            Some("queue") => Delivery::Queue,
            Some("steer") => Delivery::Steer,
            _ => return Err(SessionError::Storage),
        }
    };
    Ok(Admission {
        id: id.to_owned(),
        session_id: session.to_owned(),
        created,
        delivery,
        payload: SyntheticPayload {
            text: payload["text"]
                .as_str()
                .ok_or(SessionError::Storage)?
                .to_owned(),
            description: payload
                .get("description")
                .and_then(Value::as_str)
                .map(str::to_owned),
            metadata: payload.get("metadata").and_then(Value::as_object).cloned(),
        },
    })
}
fn storage(error: &'static str) -> SessionError {
    match error {
        "NOT_FOUND" => SessionError::NotFound,
        _ => SessionError::Storage,
    }
}
