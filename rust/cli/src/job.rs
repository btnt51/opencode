use futures_util::FutureExt;
use rusqlite::{params, Connection, OpenFlags, OptionalExtension};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::fs::{File, OpenOptions};
use std::future::Future;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::path::{Path, PathBuf};
use std::pin::Pin;
use std::sync::{Arc, Mutex, OnceLock, Weak};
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
    profile: PathBuf,
    witness: Option<Arc<Witness>>,
}
#[derive(Clone)]
struct Active {
    changed: tokio::sync::watch::Sender<Result<Info, JobError>>,
    recovery: Option<Recovery>,
    backgrounded: bool,
    acknowledged: bool,
    pending: Option<Info>,
    generation: Arc<()>,
    durable_generation: String,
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
        initialize(&db)?;
        Ok(Self {
            inner: Arc::new(Mutex::new(Store {
                db,
                jobs: BTreeMap::new(),
                profile: profile.to_path_buf(),
                witness: None,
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
            let durable_generation = random(&store.db)?;
            store.jobs.insert(
                info.id.clone(),
                Active {
                    changed: tokio::sync::watch::channel(Ok(info.clone())).0,
                    recovery: input.recovery,
                    backgrounded: false,
                    acknowledged: false,
                    pending: None,
                    generation: generation.clone(),
                    durable_generation,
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
        let witness = match &store.witness {
            Some(witness) => witness.clone(),
            None => witness(&store.profile, &store.db)?,
        };
        store.witness = Some(witness.clone());
        let notification_id = format!("job-background-{}", active.durable_generation);
        info.notification_id = Some(notification_id.clone());
        store
            .db
            .execute(
                "INSERT INTO job_records(id,info,recovery,notification_id,owner_generation,job_generation) VALUES (?,?,?,?,?,?)",
                params![
                    id,
                    encode(&info).to_string(),
                    recovery(descriptor).to_string(),
                    notification_id,
                    witness.generation,
                    active.durable_generation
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

struct Witness {
    generation: String,
    _file: File,
}
fn random(db: &Connection) -> Result<String, JobError> {
    db.query_row("SELECT lower(hex(randomblob(16)))", [], |row| row.get(0))
        .map_err(|_| JobError::Storage)
}
fn initialize(db: &Connection) -> Result<(), JobError> {
    db.execute_batch("BEGIN IMMEDIATE; CREATE TABLE IF NOT EXISTS job_records(id TEXT PRIMARY KEY, info TEXT NOT NULL, recovery TEXT NOT NULL, notification_id TEXT UNIQUE NOT NULL, outstanding INTEGER NOT NULL DEFAULT 1 CHECK(outstanding=1));").map_err(|_| JobError::Storage)?;
    let saved = (|| {
        let mut statement = db
            .prepare("PRAGMA table_info(job_records)")
            .map_err(|_| JobError::Storage)?;
        let columns = statement
            .query_map([], |row| row.get::<_, String>(1))
            .map_err(|_| JobError::Storage)?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| JobError::Storage)?;
        for (name, definition) in [
            ("owner_generation", "TEXT"),
            ("job_generation", "TEXT"),
            ("restart_cancelled", "INTEGER NOT NULL DEFAULT 0"),
        ] {
            if !columns.iter().any(|column| column == name) {
                db.execute_batch(&format!(
                    "ALTER TABLE job_records ADD COLUMN {name} {definition}"
                ))
                .map_err(|_| JobError::Storage)?;
            }
        }
        db.execute_batch("COMMIT;").map_err(|_| JobError::Storage)
    })();
    if saved.is_err() {
        let _ = db.execute_batch("ROLLBACK;");
    }
    saved
}
fn witness_path(profile: &Path, generation: &str) -> PathBuf {
    let mut name = companion(profile).into_os_string();
    name.push(format!(".owner-{generation}"));
    PathBuf::from(name)
}
fn witness(profile: &Path, db: &Connection) -> Result<Arc<Witness>, JobError> {
    // Only actual owners/callbacks retain file descriptors. A process fingerprint
    // distinguishes registry teardown from death after the last handle is dropped.
    // Cold readers never create witnesses.
    static OWNERS: OnceLock<Mutex<BTreeMap<PathBuf, Weak<Witness>>>> = OnceLock::new();
    let mut owners = OWNERS
        .get_or_init(|| Mutex::new(BTreeMap::new()))
        .lock()
        .map_err(|_| JobError::Storage)?;
    owners.retain(|_, owner| owner.strong_count() > 0);
    if let Some(owner) = owners.get(profile).and_then(Weak::upgrade) {
        return Ok(owner);
    }
    let generation = random(db)?;
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(witness_path(profile, &generation))
        .map_err(|_| JobError::Storage)?;
    // flock is released by the kernel on genuine process death, even after SIGKILL.
    if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
        return Err(JobError::Storage);
    }
    let pid = std::process::id();
    let (birth, _) = process_identity(pid).ok_or(JobError::Storage)?;
    file.write_all(format!("{pid}:{birth}").as_bytes())
        .map_err(|_| JobError::Storage)?;
    file.sync_data().map_err(|_| JobError::Storage)?;
    let owner = Arc::new(Witness {
        generation,
        _file: file,
    });
    owners.insert(profile.to_path_buf(), Arc::downgrade(&owner));
    Ok(owner)
}
fn process_identity(pid: u32) -> Option<(String, bool)> {
    let raw = match std::fs::read_to_string(format!("/proc/{pid}/stat")) {
        Ok(raw) => raw,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            return Some((String::new(), false))
        }
        Err(_) => return None,
    };
    let fields = raw
        .rsplit_once(')')?
        .1
        .split_whitespace()
        .collect::<Vec<_>>();
    let birth = fields.get(19)?.parse::<u64>().ok()?.to_string();
    Some((birth, !matches!(*fields.first()?, "Z" | "X")))
}
fn dead_witness(profile: &Path, generation: &str) -> Option<File> {
    if generation.len() != 32 || !generation.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return None;
    }
    // Absence is ambiguous: never create a missing witness or treat it as death.
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(witness_path(profile, generation))
        .ok()?;
    let identity = std::fs::read_to_string(witness_path(profile, generation)).ok()?;
    let (pid, birth) = identity.split_once(':')?;
    let pid = pid.parse().ok()?;
    if pid == 0 {
        return None;
    }
    let (current, alive) = process_identity(pid)?;
    if alive && current == birth {
        return None;
    }
    (unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } == 0).then_some(file)
}

/// Recover only native Job-owned restart notices into the already exclusively owned Session database.
/// Descriptors are data; no callback, shell, or model is executed by this sweep.
#[doc(hidden)]
pub fn recover_notifications(profile: &Path, sessions: &Connection) -> Result<(), JobError> {
    // The binary and library are separate crates. This internal adapter accepts
    // only the native exclusive connection for this very profile, never a second DB.
    let path = sessions.path().ok_or(JobError::InvalidInput)?;
    if std::fs::canonicalize(path).map_err(|_| JobError::InvalidInput)?
        != std::fs::canonicalize(profile).map_err(|_| JobError::InvalidInput)?
        || !sessions.is_autocommit()
    {
        return Err(JobError::InvalidInput);
    }
    let mode: String = sessions
        .pragma_query_value(None, "locking_mode", |row| row.get(0))
        .map_err(|_| JobError::Storage)?;
    let application: i64 = sessions
        .pragma_query_value(None, "application_id", |row| row.get(0))
        .map_err(|_| JobError::Storage)?;
    if mode != "exclusive" || application != 0x4d324131 {
        return Err(JobError::InvalidInput);
    }
    sessions
        .execute_batch("BEGIN EXCLUSIVE; COMMIT;")
        .map_err(|_| JobError::Storage)?;
    if !companion(profile).exists() {
        return Ok(());
    }
    let db = Connection::open(companion(profile)).map_err(|_| JobError::Storage)?;
    db.busy_timeout(Duration::from_secs(5))
        .map_err(|_| JobError::Storage)?;
    initialize(&db)?;
    let mut statement = db.prepare("SELECT id,owner_generation,job_generation FROM job_records WHERE owner_generation IS NOT NULL AND job_generation IS NOT NULL ORDER BY rowid").map_err(|_| JobError::Storage)?;
    let rows = statement
        .query_map([], |row| {
            Ok((
                row.get::<_, String>(0)?,
                row.get::<_, String>(1)?,
                row.get::<_, String>(2)?,
            ))
        })
        .map_err(|_| JobError::Storage)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| JobError::Storage)?;
    drop(statement);
    for (id, owner, generation) in rows {
        let Some(_lock) = dead_witness(profile, &owner) else {
            continue;
        };
        // Per-record errors retain the owner's marker and leave unrelated Sessions usable.
        let _ = recover_notice(&db, sessions, &id, &generation);
    }
    // Dead producers that left no markers must not accumulate witness files forever.
    let path = companion(profile);
    if let (Some(parent), Some(name)) = (
        path.parent(),
        path.file_name().and_then(|name| name.to_str()),
    ) {
        if let Ok(entries) = std::fs::read_dir(parent) {
            for entry in entries.flatten() {
                let filename = entry.file_name();
                let Some(owner) = filename
                    .to_str()
                    .and_then(|filename| filename.strip_prefix(&format!("{name}.owner-")))
                else {
                    continue;
                };
                let Some(_lock) = dead_witness(profile, owner) else {
                    continue;
                };
                let remaining: bool = db
                    .query_row(
                        "SELECT EXISTS(SELECT 1 FROM job_records WHERE owner_generation=?)",
                        [owner],
                        |row| row.get(0),
                    )
                    .map_err(|_| JobError::Storage)?;
                if !remaining {
                    let _ = std::fs::remove_file(entry.path());
                }
            }
        }
    }
    Ok(())
}
fn recover_notice(
    db: &Connection,
    sessions: &Connection,
    id: &str,
    generation: &str,
) -> Result<(), JobError> {
    let Some(mut info) = read(db, id)? else {
        return Ok(());
    };
    let (descriptor, mut restarted, notification): (String, bool, String) = db
        .query_row(
            "SELECT recovery,restart_cancelled,notification_id FROM job_records WHERE id=? AND job_generation=?",
            params![id, generation],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        )
        .map_err(|_| JobError::Storage)?;
    if generation.len() != 32
        || !generation.bytes().all(|byte| byte.is_ascii_hexdigit())
        || info.id != id
        || info.notification_id.as_deref() != Some(notification.as_str())
        || notification != format!("job-background-{generation}")
    {
        return Err(JobError::Storage);
    }
    if info.status == Status::Running {
        info.status = Status::Cancelled;
        info.completed_at = Some(now());
        info.output = None;
        info.error = None;
        db.execute(
            "UPDATE job_records SET info=?,restart_cancelled=1 WHERE id=? AND job_generation=?",
            params![encode(&info).to_string(), id, generation],
        )
        .map_err(|_| JobError::Storage)?;
        restarted = true;
    }
    let Recovery::Shell {
        session_id,
        shell_id,
        command,
    } = decode_recovery(&descriptor)?;
    let notification = info.notification_id.as_deref().ok_or(JobError::Storage)?;
    let state = status(&info.status);
    let body = if restarted {
        "Command cancelled because the server restarted"
    } else {
        match info.status {
            Status::Completed => info.output.as_deref().unwrap_or("Command completed"),
            Status::Error => info.error.as_deref().unwrap_or("Command failed"),
            _ => "Command cancelled",
        }
    };
    let text =
        format!("<shell id=\"{id}\" state=\"{state}\" command=\"{command}\">\n{body}\n</shell>");
    let payload = json!({"text":text,"description":command,"metadata":{"source":"shell","jobID":id,"shellID":shell_id,"state":state}});
    admit_notice(sessions, generation, &session_id, notification, &payload)?;
    db.execute(
        "DELETE FROM job_records WHERE id=? AND job_generation=? AND notification_id=?",
        params![id, generation, notification],
    )
    .map_err(|_| JobError::Storage)?;
    Ok(())
}
fn admit_notice(
    db: &Connection,
    generation: &str,
    session: &str,
    notification: &str,
    payload: &Value,
) -> Result<(), JobError> {
    let present: bool = db
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
            [session],
            |row| row.get(0),
        )
        .map_err(|_| JobError::Storage)?;
    if !present {
        return Ok(());
    }
    db.execute_batch("SAVEPOINT job_notice;")
        .map_err(|_| JobError::Storage)?;
    let saved = (|| {
        let old = db.query_row("SELECT session,notification_id,enqueue_event FROM job_notifications WHERE generation=?", [generation], |row| Ok((row.get::<_,String>(0)?,row.get::<_,String>(1)?,row.get::<_,String>(2)?))).optional().map_err(|_| JobError::Storage)?;
        if let Some((owner, id, raw)) = old {
            let event: Value = serde_json::from_str(&raw).map_err(|_| JobError::Storage)?;
            let consistent: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM items i JOIN admission_events a ON a.item=i.id AND a.session=i.session WHERE i.id=? AND i.session=? AND i.text=? AND a.event=? AND ((i.pending=2 AND NOT EXISTS(SELECT 1 FROM sessions s,json_each(s.history) h WHERE json_extract(h.value,'$.itemID')=i.id OR json_extract(h.value,'$.id')=i.id)) OR (i.pending=0 AND (SELECT COUNT(*) FROM sessions s,json_each(s.history) h WHERE s.id=i.session AND json_extract(h.value,'$.itemID')=i.id AND json_extract(h.value,'$.id')=i.id AND json_extract(h.value,'$.type')='synthetic' AND json_extract(h.value,'$.role')='user' AND json_extract(h.value,'$.content')=i.text)=1 AND EXISTS(SELECT 1 FROM job_notifications n WHERE n.notification_id=i.id AND n.delivered_event IS NOT NULL))))", params![notification,session,payload["text"].as_str(),raw], |row| row.get(0)).map_err(|_| JobError::Storage)?;
            if owner != session
                || id != notification
                || event["data"]["item"]["type"] != "synthetic"
                || event["data"]["item"]["payload"] != *payload
                || !consistent
            {
                return Err(JobError::Storage);
            }
            return Ok(());
        }
        let idle: bool = db.query_row("SELECT NOT EXISTS(SELECT 1 FROM claims WHERE session=?1) AND NOT EXISTS(SELECT 1 FROM sessions WHERE id=?1 AND json_extract(execution,'$.status')='running')", [session], |row| row.get(0)).map_err(|_| JobError::Storage)?;
        if !idle {
            return Err(JobError::Storage);
        }
        let occupied: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM items WHERE id=?1) OR EXISTS(SELECT 1 FROM admission_events WHERE item=?1) OR EXISTS(SELECT 1 FROM job_notifications WHERE notification_id=?1) OR EXISTS(SELECT 1 FROM sessions s,json_each(s.history) h WHERE json_extract(h.value,'$.itemID')=?1 OR json_extract(h.value,'$.id')=?1)", [notification], |row| row.get(0)).map_err(|_| JobError::Storage)?;
        if occupied
            || payload["text"]
                .as_str()
                .is_none_or(|text| text.len() > 65536)
        {
            return Err(JobError::Storage);
        }
        let capacity: bool = db.query_row("SELECT COUNT(*)<32 AND COALESCE(SUM(length(CAST(text AS BLOB))),0)+?2<=262144 FROM items WHERE session=?1 AND pending IN (1,2)", params![session,payload["text"].as_str().ok_or(JobError::Storage)?.len()], |row| row.get(0)).map_err(|_| JobError::Storage)?;
        if !capacity {
            return Err(JobError::Storage);
        }
        let seq: u64 = db.query_row("SELECT COALESCE(MAX(seq),0)+1 FROM (SELECT seq FROM admission_events WHERE session=?1 UNION ALL SELECT seq FROM inbox_events WHERE session=?1)", [session], |row| row.get(0)).map_err(|_| JobError::Storage)?;
        let directory: String = db
            .query_row("SELECT directory FROM identity LIMIT 1", [], |row| {
                row.get(0)
            })
            .map_err(|_| JobError::Storage)?;
        let event = json!({"id":format!("evt_{}",random(db)?),"created":now(),"type":"session.inbox.enqueued","data":{"sessionID":session,"inboxID":notification,"item":{"type":"synthetic","delivery":"steer","payload":payload}},"location":{"directory":directory},"durable":{"aggregateID":session,"seq":seq,"version":1}});
        db.execute(
            "INSERT INTO items VALUES (?,?,?,2)",
            params![notification, session, payload["text"].as_str()],
        )
        .map_err(|_| JobError::Storage)?;
        db.execute(
            "INSERT INTO admission_events VALUES (?,?,?,?)",
            params![notification, session, seq, event.to_string()],
        )
        .map_err(|_| JobError::Storage)?;
        db.execute("INSERT INTO job_notifications(generation,session,notification_id,enqueue_event) VALUES (?,?,?,?)", params![generation,session,notification,event.to_string()]).map_err(|_| JobError::Storage)?;
        Ok(())
    })();
    if saved.is_err() {
        let _ = db.execute_batch("ROLLBACK TO job_notice; RELEASE job_notice;");
        return saved;
    }
    db.execute_batch("RELEASE job_notice;")
        .map_err(|_| JobError::Storage)
}
