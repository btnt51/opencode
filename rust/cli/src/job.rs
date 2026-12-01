use futures_util::FutureExt;
use rusqlite::{params, Connection, OpenFlags, OptionalExtension};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::future::Future;
use std::path::{Path, PathBuf};
use std::pin::Pin;
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

pub type Work = Pin<Box<dyn Future<Output = Result<String, String>> + Send + 'static>>;
pub type Cancel = Pin<Box<dyn Future<Output = ()> + Send + 'static>>;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Status {
    Running,
    Completed,
    Error,
    Cancelled,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Recovery {
    Shell {
        session_id: String,
        shell_id: String,
        command: String,
    },
}
#[derive(Clone, Debug, PartialEq)]
pub struct StartInput {
    pub id: String,
    pub job_type: String,
    pub title: Option<String>,
    pub metadata: Option<BTreeMap<String, Value>>,
    pub recovery: Option<Recovery>,
}
#[derive(Clone, Debug, PartialEq)]
pub struct Info {
    pub id: String,
    pub job_type: String,
    pub title: Option<String>,
    pub status: Status,
    pub started_at: u64,
    pub completed_at: Option<u64>,
    pub output: Option<String>,
    pub error: Option<String>,
    pub metadata: Option<BTreeMap<String, Value>>,
    pub notification_id: Option<String>,
}
#[derive(Clone, Debug, PartialEq)]
pub struct WaitResult {
    pub info: Option<Info>,
    pub timed_out: bool,
}
#[derive(Clone, Debug, PartialEq)]
pub struct Background {
    pub id: String,
    pub notification_id: String,
    pub recovery: Recovery,
    pub status: Status,
    pub output: Option<String>,
    pub error: Option<String>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum JobError {
    InvalidInput,
    Storage,
}
impl std::fmt::Display for JobError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(match self {
            Self::InvalidInput => "Invalid job input",
            Self::Storage => "Job storage failed",
        })
    }
}
impl std::error::Error for JobError {}

#[derive(Clone)]
pub struct JobRuntime {
    inner: Arc<Mutex<Store>>,
}
struct Store {
    db: Connection,
    jobs: BTreeMap<String, Active>,
}
#[derive(Clone)]
struct Active {
    changed: tokio::sync::watch::Sender<Result<Info, JobError>>,
    recovery: Option<Recovery>,
    backgrounded: bool,
    acknowledged: bool,
    pending: Option<Info>,
    generation: Arc<()>,
    cancel: tokio::sync::watch::Sender<bool>,
}
impl JobRuntime {
    pub fn open(profile: &Path) -> Result<Self, JobError> {
        if !profile.is_absolute() || !profile.is_file() {
            return Err(JobError::InvalidInput);
        }
        let db = Connection::open(companion(profile)).map_err(|_| JobError::Storage)?;
        db.busy_timeout(Duration::from_secs(5))
            .map_err(|_| JobError::Storage)?;
        db.execute_batch("CREATE TABLE IF NOT EXISTS job_records(id TEXT PRIMARY KEY, info TEXT NOT NULL, recovery TEXT NOT NULL, notification_id TEXT UNIQUE NOT NULL, outstanding INTEGER NOT NULL DEFAULT 1 CHECK(outstanding=1));").map_err(|_| JobError::Storage)?;
        Ok(Self {
            inner: Arc::new(Mutex::new(Store {
                db,
                jobs: BTreeMap::new(),
            })),
        })
    }
    pub async fn start(&self, input: StartInput, work: Work) -> Result<Info, JobError> {
        self.start_owned(input, work, None).await
    }
    pub async fn start_with_cancel(
        &self,
        input: StartInput,
        work: Work,
        cancel: Cancel,
    ) -> Result<Info, JobError> {
        self.start_owned(input, work, Some(cancel)).await
    }
    async fn start_owned(
        &self,
        input: StartInput,
        work: Work,
        cancel: Option<Cancel>,
    ) -> Result<Info, JobError> {
        if input.id.is_empty()
            || input.job_type.is_empty()
            || tokio::runtime::Handle::try_current().is_err()
        {
            return Err(JobError::InvalidInput);
        }
        if let Some(Recovery::Shell {
            session_id,
            shell_id,
            ..
        }) = &input.recovery
        {
            if input.job_type != "shell" || session_id.is_empty() || shell_id.is_empty() {
                return Err(JobError::InvalidInput);
            }
        }
        let info = Info {
            id: input.id,
            job_type: input.job_type,
            title: input.title,
            status: Status::Running,
            started_at: now(),
            completed_at: None,
            output: None,
            error: None,
            metadata: input.metadata,
            notification_id: None,
        };
        let generation = Arc::new(());
        let (request_cancel, mut cancelled) = tokio::sync::watch::channel(false);
        {
            let mut store = self.store()?;
            if let Some(active) = store.jobs.get(&info.id) {
                return active.changed.borrow().clone();
            }
            if let Some(info) = read(&store.db, &info.id)? {
                return Ok(info);
            }
            store.jobs.insert(
                info.id.clone(),
                Active {
                    changed: tokio::sync::watch::channel(Ok(info.clone())).0,
                    recovery: input.recovery,
                    backgrounded: false,
                    acknowledged: false,
                    pending: None,
                    generation: generation.clone(),
                    cancel: request_cancel,
                },
            );
        }
        let owner = self.clone();
        let id = info.id.clone();
        tokio::spawn(async move {
            let mut work = std::panic::AssertUnwindSafe(work).catch_unwind();
            let outcome = tokio::select! {
                biased;
                _ = cancelled.changed() => {
                    if let Some(cancel) = cancel {
                        let _ = std::panic::AssertUnwindSafe(cancel).catch_unwind().await;
                    }
                    None
                }
                outcome = &mut work => Some(outcome.unwrap_or_else(|_| Err("Job owner panicked".into()))),
            };
            // Drop the owned future and all of its guards before exposing cancellation.
            drop(work);
            if let Ok(mut store) = owner.inner.lock() {
                let Some(active) = store.jobs.get(&id).cloned() else {
                    return;
                };
                if !Arc::ptr_eq(&active.generation, &generation) {
                    return;
                }
                let Ok(mut info) = active.changed.borrow().clone() else {
                    return;
                };
                info.completed_at = Some(now());
                match outcome {
                    Some(Ok(output)) => {
                        info.status = Status::Completed;
                        info.output = Some(output);
                    }
                    Some(Err(error)) => {
                        info.status = Status::Error;
                        info.error = Some(error);
                    }
                    None => {
                        info.status = Status::Cancelled;
                        info.output = None;
                        info.error = None;
                    }
                }
                // Retain the actual outcome before attempting durable publication.
                // A failed write must never discard output or rerun the callback.
                if let Some(active) = store.jobs.get_mut(&id) {
                    active.pending = Some(info);
                }
                let _ = reconcile(&mut store, &id);
                if active.acknowledged {
                    store.jobs.remove(&id);
                }
            }
        });
        Ok(info)
    }
    pub async fn cancel(&self, id: &str) -> Result<Option<Info>, JobError> {
        let mut changed = {
            let mut store = self.store()?;
            reconcile(&mut store, id)?;
            let Some(active) = store.jobs.get(id) else {
                return Ok(read(&store.db, id)?.filter(|info| info.status != Status::Running));
            };
            let info = active.changed.borrow().clone()?;
            if info.status != Status::Running {
                return Ok(Some(info));
            }
            let changed = active.changed.subscribe();
            active.cancel.send_replace(true);
            changed
        };
        loop {
            let info = changed.borrow_and_update().clone()?;
            if info.status != Status::Running {
                return Ok(Some(info));
            }
            changed.changed().await.map_err(|_| JobError::Storage)?;
        }
    }
    pub async fn get(&self, id: &str) -> Result<Option<Info>, JobError> {
        self.snapshot(id, None)
    }
    pub async fn wait(&self, id: &str, timeout: Option<Duration>) -> Result<WaitResult, JobError> {
        let active = self.store()?.jobs.get(id).cloned();
        let mut changed = active.as_ref().map(|active| active.changed.subscribe());
        let waiting = async {
            loop {
                let info = match &mut changed {
                    Some(changed) => {
                        let snapshot = changed.borrow_and_update().clone();
                        match snapshot {
                            Ok(info) => Some(info),
                            Err(_) => self.snapshot(id, active.as_ref())?,
                        }
                    }
                    None => self.get(id).await?,
                };
                if info
                    .as_ref()
                    .is_none_or(|value| value.status != Status::Running)
                {
                    self.consume(id, active.as_ref(), info.as_ref())?;
                    return Ok(WaitResult {
                        info,
                        timed_out: false,
                    });
                }
                match &mut changed {
                    Some(changed) => changed.changed().await.map_err(|_| JobError::Storage)?,
                    // A cold reader has no process-local owner signal. It only observes
                    // committed background records, without claiming or recovering work.
                    None => tokio::time::sleep(Duration::from_millis(10)).await,
                }
            }
        };
        if timeout == Some(Duration::ZERO) {
            let info = self.snapshot(id, active.as_ref())?;
            self.consume(id, active.as_ref(), info.as_ref())?;
            return Ok(WaitResult {
                timed_out: info
                    .as_ref()
                    .is_some_and(|info| info.status == Status::Running),
                info,
            });
        }
        match timeout {
            None => waiting.await,
            Some(timeout) => match tokio::time::timeout(timeout, waiting).await {
                Ok(result) => result,
                Err(_) => {
                    let info = self.snapshot(id, active.as_ref())?;
                    self.consume(id, active.as_ref(), info.as_ref())?;
                    Ok(WaitResult {
                        timed_out: info
                            .as_ref()
                            .is_some_and(|info| info.status == Status::Running),
                        info,
                    })
                }
            },
        }
    }
    pub async fn background(&self, id: &str) -> Result<Option<Info>, JobError> {
        let mut store = self.store()?;
        let Some(active) = store.jobs.get(id).cloned() else {
            return read(&store.db, id);
        };
        let mut info = active.changed.borrow().clone()?;
        if active.backgrounded {
            return Ok(Some(info));
        }
        let Some(descriptor) = &active.recovery else {
            return Ok(None);
        };
        let notification_id = format!("job-background-{id}");
        info.notification_id = Some(notification_id.clone());
        store
            .db
            .execute(
                "INSERT INTO job_records(id,info,recovery,notification_id) VALUES (?,?,?,?)",
                params![
                    id,
                    encode(&info).to_string(),
                    recovery(descriptor).to_string(),
                    notification_id
                ],
            )
            .map_err(|_| JobError::Storage)?;
        store
            .jobs
            .get_mut(id)
            .ok_or(JobError::Storage)?
            .backgrounded = true;
        let _ = active.changed.send_replace(Ok(info.clone()));
        Ok(Some(info))
    }
    pub async fn pending_background(&self) -> Result<Vec<Background>, JobError> {
        backgrounds(&self.store()?.db)
    }
    pub async fn complete_background(&self, notification_id: &str) -> Result<(), JobError> {
        let mut store = self.store()?;
        if store.jobs.values().any(|active| {
            active
                .pending
                .as_ref()
                .is_some_and(|info| info.notification_id.as_deref() == Some(notification_id))
        }) {
            return Err(JobError::Storage);
        }
        let id = store
            .db
            .query_row(
                "SELECT id FROM job_records WHERE notification_id=?",
                [notification_id],
                |row| row.get::<_, String>(0),
            )
            .optional()
            .map_err(|_| JobError::Storage)?;
        store
            .db
            .execute(
                "DELETE FROM job_records WHERE notification_id=?",
                [notification_id],
            )
            .map_err(|_| JobError::Storage)?;
        if let Some(id) = id {
            if let Some(active) = store.jobs.get_mut(&id) {
                active.acknowledged = true;
                if active
                    .changed
                    .borrow()
                    .as_ref()
                    .is_ok_and(|info| info.status != Status::Running)
                {
                    store.jobs.remove(&id);
                }
            }
        }
        Ok(())
    }
    fn snapshot(&self, id: &str, observed: Option<&Active>) -> Result<Option<Info>, JobError> {
        let mut store = self.store()?;
        if let Some(observed) = observed {
            if store
                .jobs
                .get(id)
                .is_some_and(|current| Arc::ptr_eq(&current.generation, &observed.generation))
            {
                reconcile(&mut store, id)?;
            }
            return observed.changed.borrow().clone().map(Some);
        }
        reconcile(&mut store, id)?;
        if let Some(active) = store.jobs.get(id) {
            return active.changed.borrow().clone().map(Some);
        }
        read(&store.db, id)
    }
    fn consume(
        &self,
        id: &str,
        observed: Option<&Active>,
        info: Option<&Info>,
    ) -> Result<(), JobError> {
        if info.is_none_or(|info| info.status != Status::Cancelled) {
            return Ok(());
        }
        let mut store = self.store()?;
        if store
            .jobs
            .get(id)
            .zip(observed)
            .is_some_and(|(current, old)| {
                !current.backgrounded
                    && current.pending.is_none()
                    && Arc::ptr_eq(&current.generation, &old.generation)
            })
        {
            store.jobs.remove(id);
        }
        Ok(())
    }
    fn store(&self) -> Result<std::sync::MutexGuard<'_, Store>, JobError> {
        self.inner.lock().map_err(|_| JobError::Storage)
    }
}

fn reconcile(store: &mut Store, id: &str) -> Result<(), JobError> {
    let Some(active) = store.jobs.get(id).cloned() else {
        return Ok(());
    };
    let Some(info) = active.pending else {
        return Ok(());
    };
    let saved = (|| {
        if active.backgrounded && !active.acknowledged {
            let updated = store
                .db
                .execute(
                    "UPDATE job_records SET info=? WHERE id=?",
                    params![encode(&info).to_string(), id],
                )
                .map_err(|_| JobError::Storage)?;
            if updated != 1 {
                return Err(JobError::Storage);
            }
        }
        Ok(info)
    })();
    let result = saved.as_ref().map(|_| ()).map_err(Clone::clone);
    if result.is_ok() {
        store.jobs.get_mut(id).ok_or(JobError::Storage)?.pending = None;
    }
    let _ = active.changed.send_replace(saved);
    result
}

fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis() as u64
}
fn companion(profile: &Path) -> PathBuf {
    let mut name = profile.as_os_str().to_os_string();
    name.push(".jobs.sqlite");
    PathBuf::from(name)
}
fn status(value: &Status) -> &'static str {
    match value {
        Status::Running => "running",
        Status::Completed => "completed",
        Status::Error => "error",
        Status::Cancelled => "cancelled",
    }
}
fn encode(info: &Info) -> Value {
    json!({"id":info.id,"job_type":info.job_type,"title":info.title,"status":status(&info.status),"started_at":info.started_at,"completed_at":info.completed_at,"output":info.output,"error":info.error,"metadata":info.metadata,"notification_id":info.notification_id})
}
fn decode(raw: &str) -> Result<Info, JobError> {
    let value: Value = serde_json::from_str(raw).map_err(|_| JobError::Storage)?;
    let string = |key| {
        value[key]
            .as_str()
            .map(str::to_owned)
            .ok_or(JobError::Storage)
    };
    Ok(Info {
        id: string("id")?,
        job_type: string("job_type")?,
        title: value["title"].as_str().map(str::to_owned),
        status: match string("status")?.as_str() {
            "running" => Status::Running,
            "completed" => Status::Completed,
            "error" => Status::Error,
            "cancelled" => Status::Cancelled,
            _ => return Err(JobError::Storage),
        },
        started_at: value["started_at"].as_u64().ok_or(JobError::Storage)?,
        completed_at: value["completed_at"].as_u64(),
        output: value["output"].as_str().map(str::to_owned),
        error: value["error"].as_str().map(str::to_owned),
        metadata: value["metadata"].as_object().map(|value| {
            value
                .iter()
                .map(|(key, value)| (key.clone(), value.clone()))
                .collect()
        }),
        notification_id: value["notification_id"].as_str().map(str::to_owned),
    })
}
fn recovery(value: &Recovery) -> Value {
    match value {
        Recovery::Shell {
            session_id,
            shell_id,
            command,
        } => json!({"kind":"shell","sessionID":session_id,"shellID":shell_id,"command":command}),
    }
}
fn decode_recovery(raw: &str) -> Result<Recovery, JobError> {
    let value: Value = serde_json::from_str(raw).map_err(|_| JobError::Storage)?;
    let string = |key| {
        value[key]
            .as_str()
            .map(str::to_owned)
            .ok_or(JobError::Storage)
    };
    if value["kind"] != "shell" {
        return Err(JobError::Storage);
    }
    Ok(Recovery::Shell {
        session_id: string("sessionID")?,
        shell_id: string("shellID")?,
        command: string("command")?,
    })
}
fn read(db: &Connection, id: &str) -> Result<Option<Info>, JobError> {
    db.query_row("SELECT info FROM job_records WHERE id=?", [id], |row| {
        row.get::<_, String>(0)
    })
    .optional()
    .map_err(|_| JobError::Storage)?
    .map(|raw| decode(&raw))
    .transpose()
}
fn backgrounds(db: &Connection) -> Result<Vec<Background>, JobError> {
    let mut statement = db
        .prepare("SELECT info,recovery FROM job_records WHERE outstanding=1 ORDER BY rowid")
        .map_err(|_| JobError::Storage)?;
    let rows = statement
        .query_map([], |row| {
            Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
        })
        .map_err(|_| JobError::Storage)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| JobError::Storage)?;
    rows.into_iter()
        .map(|(raw, descriptor)| {
            let info = decode(&raw)?;
            Ok(Background {
                id: info.id,
                notification_id: info.notification_id.ok_or(JobError::Storage)?,
                recovery: decode_recovery(&descriptor)?,
                status: info.status,
                output: info.output,
                error: info.error,
            })
        })
        .collect()
}

/// Read the same committed outstanding records without creating storage or acknowledging work.
pub fn list(profile: &Path) -> Result<Vec<Value>, JobError> {
    if !companion(profile).exists() {
        return Ok(Vec::new());
    }
    let db = Connection::open_with_flags(companion(profile), OpenFlags::SQLITE_OPEN_READ_ONLY)
        .map_err(|_| JobError::Storage)?;
    db.busy_timeout(Duration::from_secs(5))
        .map_err(|_| JobError::Storage)?;
    let mut statement = db
        .prepare("SELECT info,recovery FROM job_records WHERE outstanding=1 ORDER BY rowid")
        .map_err(|_| JobError::Storage)?;
    let rows = statement
        .query_map([], |row| {
            Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
        })
        .map_err(|_| JobError::Storage)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| JobError::Storage)?;
    rows.into_iter().map(|(raw, descriptor)| {
        let info = decode(&raw)?;
        let Recovery::Shell { session_id, shell_id, command } = decode_recovery(&descriptor)?;
        let mut time = json!({"started":info.started_at});
        if let Some(completed) = info.completed_at { time["completed"] = json!(completed); }
        let mut item = json!({"kind":"shell","id":info.id,"sessionID":session_id,"shellID":shell_id,"command":command,"status":status(&info.status),"time":time});
        if let Some(title) = info.title { item["title"] = json!(title); }
        Ok(item)
    }).collect()
}
