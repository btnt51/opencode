use super::retry::{self, Class, Failure};
use reqwest::{Client, Url};
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::ffi::OsString;
use std::io::{self, BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Child, Command, ExitCode, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use tokio::sync::mpsc;

type Result<T> = std::result::Result<T, &'static str>;
struct Config {
    db: String,
    directory: String,
    url: Url,
    model: String,
    bun: String,
    host: String,
    timeout: u64,
    key: Option<String>,
    max_steps: u64,
    max_active_sessions: usize,
    price_cap: Option<(f64, f64)>,
    tool_policy: String,
    managed: bool,
    recovery_max: u64,
    logical: bool,
}
fn config(args: &[OsString]) -> Result<Config> {
    if args.len() % 2 != 0 {
        return Err("INVALID_ARGUMENTS");
    }
    let mut values = std::collections::HashMap::new();
    for pair in args.chunks_exact(2) {
        let key = pair[0].to_str().ok_or("INVALID_ARGUMENTS")?;
        let value = pair[1].to_str().ok_or("INVALID_ARGUMENTS")?;
        if ![
            "--db",
            "--directory",
            "--base-url",
            "--model",
            "--bun",
            "--host",
            "--timeout-ms",
            "--allow-provider-env",
            "--max-steps",
            "--max-active-sessions",
            "--openrouter-price-cap",
            "--tool-policy",
            "--restart-recovery",
            "--recovery-max-attempts",
            "--step-accounting",
        ]
        .contains(&key)
            || values.insert(key, value).is_some()
        {
            return Err("INVALID_ARGUMENTS");
        }
    }
    let required = |key| values.get(key).copied().ok_or("INVALID_ARGUMENTS");
    for key in ["--db", "--directory", "--bun", "--host"] {
        if !Path::new(required(key)?).is_absolute() {
            return Err("INVALID_ARGUMENTS");
        }
    }
    let directory = required("--directory")?.to_owned();
    if !Path::new(&directory).is_dir() || required("--model")?.trim().is_empty() {
        return Err("INVALID_ARGUMENTS");
    }
    let mut url = Url::parse(required("--base-url")?).map_err(|_| "INVALID_ARGUMENTS")?;
    if !["http", "https"].contains(&url.scheme())
        || url.host_str().is_none()
        || !url.username().is_empty()
        || url.password().is_some()
        || url.query().is_some()
        || url.fragment().is_some()
    {
        return Err("INVALID_ARGUMENTS");
    }
    url.set_path(&format!(
        "{}/chat/completions",
        url.path().trim_end_matches('/')
    ));
    let timeout = values.get("--timeout-ms").map_or(Ok(30000), |v| {
        v.parse::<u64>().map_err(|_| "INVALID_ARGUMENTS")
    })?;
    if !(100..=60000).contains(&timeout) {
        return Err("INVALID_ARGUMENTS");
    }
    let max_steps = values.get("--max-steps").map_or(Ok(4), |v| {
        if v.is_empty() || !v.bytes().all(|b| b.is_ascii_digit()) {
            return Err("INVALID_ARGUMENTS");
        }
        v.parse::<u64>().map_err(|_| "INVALID_ARGUMENTS")
    })?;
    if !(1..=4).contains(&max_steps) {
        return Err("INVALID_ARGUMENTS");
    }
    let max_active_sessions = values.get("--max-active-sessions").map_or(Ok(1), |v| {
        if v.is_empty() || !v.bytes().all(|b| b.is_ascii_digit()) {
            return Err("INVALID_ARGUMENTS");
        }
        v.parse::<usize>().map_err(|_| "INVALID_ARGUMENTS")
    })?;
    if !(1..=8).contains(&max_active_sessions) {
        return Err("INVALID_ARGUMENTS");
    }
    let price_cap = values
        .get("--openrouter-price-cap")
        .map(|v| {
            let parts = v.split(',').collect::<Vec<_>>();
            if parts.len() != 2 {
                return Err("INVALID_ARGUMENTS");
            }
            let prompt = parts[0].parse::<f64>().map_err(|_| "INVALID_ARGUMENTS")?;
            let completion = parts[1].parse::<f64>().map_err(|_| "INVALID_ARGUMENTS")?;
            if !prompt.is_finite() || !completion.is_finite() || prompt <= 0.0 || completion <= 0.0
            {
                return Err("INVALID_ARGUMENTS");
            }
            Ok((prompt, completion))
        })
        .transpose()?;
    let tool_policy = values.get("--tool-policy").copied().unwrap_or("auto");
    if !["auto", "none", "echo-once"].contains(&tool_policy) {
        return Err("INVALID_ARGUMENTS");
    }
    let managed = match values.get("--restart-recovery").copied().unwrap_or("off") {
        "off" => false,
        "managed" => true,
        _ => return Err("INVALID_ARGUMENTS"),
    };
    let recovery_max = values.get("--recovery-max-attempts").map_or(Ok(10), |v| {
        if v.is_empty() || !v.bytes().all(|b| b.is_ascii_digit()) {
            return Err("INVALID_ARGUMENTS");
        }
        v.parse::<u64>().map_err(|_| "INVALID_ARGUMENTS")
    })?;
    if !(1..=10).contains(&recovery_max) {
        return Err("INVALID_ARGUMENTS");
    }
    let logical = match values
        .get("--step-accounting")
        .copied()
        .unwrap_or("physical")
    {
        "physical" => false,
        "logical" => true,
        _ => return Err("INVALID_ARGUMENTS"),
    };
    let key = match values.get("--allow-provider-env") {
        None => None,
        Some(&"OPENROUTER_API_KEY") => std::env::var("OPENROUTER_API_KEY").ok(),
        _ => return Err("INVALID_ARGUMENTS"),
    };
    Ok(Config {
        db: required("--db")?.into(),
        directory,
        url,
        model: required("--model")?.into(),
        bun: required("--bun")?.into(),
        host: required("--host")?.into(),
        timeout,
        key,
        max_steps,
        max_active_sessions,
        price_cap,
        tool_policy: tool_policy.to_owned(),
        managed,
        recovery_max,
        logical,
    })
}
pub(super) fn validate(args: &[OsString]) -> bool {
    config(args).is_ok()
}
fn emit(value: Value) {
    let mut out = io::stdout().lock();
    let _ = writeln!(out, "{value}");
    let _ = out.flush();
}
fn reply(id: Value, result: Result<Value>) {
    emit(match result {
        Ok(result) => json!({"id":id,"ok":true,"result":result}),
        Err(code) => json!({"id":id,"ok":false,"error":{"code":code,"message":code}}),
    });
}
fn database_error(error: rusqlite::Error) -> &'static str {
    match error.sqlite_error_code() {
        Some(rusqlite::ErrorCode::DatabaseBusy | rusqlite::ErrorCode::DatabaseLocked) => "DB_BUSY",
        Some(rusqlite::ErrorCode::NotADatabase) => "DB_NOT_ISOLATED",
        _ => "STORAGE_FAILED",
    }
}
fn database(c: &Config) -> Result<Connection> {
    let db = Connection::open(&c.db).map_err(|_| "STORAGE_FAILED")?;
    db.busy_timeout(Duration::ZERO)
        .map_err(|_| "STORAGE_FAILED")?;
    let app: i64 = db
        .pragma_query_value(None, "application_id", |r| r.get(0))
        .map_err(database_error)?;
    let count: i64 = db
        .query_row("SELECT count(*) FROM sqlite_master", [], |r| r.get(0))
        .map_err(database_error)?;
    let version: i64 = db
        .pragma_query_value(None, "user_version", |r| r.get(0))
        .map_err(database_error)?;
    if (app != 0x4d324131 || version != 1) && (app != 0 || version != 0 || count != 0) {
        return Err("DB_NOT_ISOLATED");
    }
    db.execute_batch("PRAGMA locking_mode=EXCLUSIVE; BEGIN EXCLUSIVE;")
        .map_err(|_| "DB_BUSY")?;
    db.execute_batch("CREATE TABLE IF NOT EXISTS claims(session TEXT PRIMARY KEY, state TEXT NOT NULL); CREATE TABLE IF NOT EXISTS identity(directory TEXT NOT NULL); CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, history TEXT NOT NULL DEFAULT '[]', execution TEXT); CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, session TEXT NOT NULL, text TEXT NOT NULL, pending INTEGER NOT NULL); PRAGMA application_id=1295139121; PRAGMA user_version=1;").map_err(|_|"STORAGE_FAILED")?;
    let identity: Option<String> = db
        .query_row("SELECT directory FROM identity", [], |r| r.get(0))
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    if identity.as_ref().is_some_and(|v| v != &c.directory) {
        return Err("DIRECTORY_MISMATCH");
    }
    if identity.is_none() {
        db.execute("INSERT INTO identity VALUES (?)", [&c.directory])
            .map_err(|_| "STORAGE_FAILED")?;
    }
    if db.execute_batch("COMMIT;").is_err() {
        let _ = db.execute_batch("ROLLBACK;");
        return Err("STORAGE_FAILED");
    }
    let mut stmt = db
        .prepare("SELECT id,execution FROM sessions WHERE execution IS NOT NULL")
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = stmt
        .query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))
        .map_err(|_| "STORAGE_FAILED")?
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| "STORAGE_FAILED")?;
    drop(stmt);
    if c.managed {
        for (_, claim) in claims(&db)? {
            let mut saved = claim["policy"].clone();
            if saved.get("stepAccounting").is_none() {
                saved["stepAccounting"] = json!("physical");
            }
            if saved != policy(c) {
                return Err("RECOVERY_CONFIG_MISMATCH");
            }
        }
    } else {
        db.execute("DELETE FROM claims", [])
            .map_err(|_| "STORAGE_FAILED")?;
    }
    for (id, raw) in rows {
        let mut execution: Value = serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED")?;
        if execution["status"] == "running" && (!c.managed || claim(&db, &id)?.is_none()) {
            execution["status"] = json!("interrupted");
            execution["reason"] = json!("restart");
            save_execution(&db, &id, &execution)?;
        }
    }
    Ok(db)
}
use rusqlite::OptionalExtension;
fn save_execution(db: &Connection, id: &str, value: &Value) -> Result<()> {
    let mut value = value.clone();
    if let Some(state) = claim(db, id)? {
        if state["policy"]["stepAccounting"] == "logical" && value.get("physicalAttempts").is_none()
        {
            value["physicalAttempts"] = state["physicalAttempts"].clone();
        }
    }
    let terminal = value["status"] != "running" && value["reason"] != "shutdown";
    if terminal {
        db.execute_batch("SAVEPOINT terminal;")
            .map_err(|_| "STORAGE_FAILED")?;
    }
    db.execute(
        "UPDATE sessions SET execution=? WHERE id=?",
        params![value.to_string(), id],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    if terminal {
        if let Some(mut state) = claim(db, id)? {
            if value["status"] == "completed" && !state["drain"].is_null() {
                state["root"] = Value::Null;
                save_claim(db, id, &state)?;
            } else {
                release(db, id)?;
            }
        }
        db.execute_batch("RELEASE terminal;")
            .map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}
fn policy(c: &Config) -> Value {
    json!({"model":c.model,"url":c.url.as_str(),"maxSteps":c.max_steps,"toolPolicy":c.tool_policy,"stepAccounting":if c.logical {"logical"} else {"physical"}})
}
fn claims(db: &Connection) -> Result<Vec<(String, Value)>> {
    let mut stmt = db
        .prepare("SELECT session,state FROM claims ORDER BY rowid")
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = stmt
        .query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))
        .map_err(|_| "STORAGE_FAILED")?
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| "STORAGE_FAILED")?;
    rows.into_iter()
        .map(|(s, raw)| Ok((s, serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED")?)))
        .collect()
}
fn claim(db: &Connection, s: &str) -> Result<Option<Value>> {
    let raw: Option<String> = db
        .query_row("SELECT state FROM claims WHERE session=?", [s], |r| {
            r.get(0)
        })
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    raw.map(|raw| serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED"))
        .transpose()
}
fn save_claim(db: &Connection, s: &str, state: &Value) -> Result<()> {
    db.execute(
        "INSERT OR REPLACE INTO claims VALUES (?,?)",
        params![s, state.to_string()],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}
fn release(db: &Connection, s: &str) -> Result<()> {
    db.execute("DELETE FROM claims WHERE session=?", [s])
        .map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}
fn fresh_claim(c: &Config) -> Value {
    json!({"policy":policy(c),"attempts":0,"root":null,"drain":null,"steps":0,"epoch":0,"promotions":0,"bytes":0,"phase":"request"})
}
fn history(db: &Connection, id: &str) -> Result<Value> {
    let row = db
        .query_row(
            "SELECT history,execution FROM sessions WHERE id=?",
            [id],
            |r| Ok((r.get::<_, String>(0)?, r.get::<_, Option<String>>(1)?)),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?
        .ok_or("NOT_FOUND")?;
    // Rows are never deleted, so rowid retains admission order across restarts.
    let mut stmt = db
        .prepare("SELECT id,text FROM items WHERE session=? AND pending IN (1,2) ORDER BY rowid")
        .map_err(|_| "STORAGE_FAILED")?;
    let inbox = stmt
        .query_map([id], |r| {
            Ok(json!({"itemID":r.get::<_,String>(0)?,"text":r.get::<_,String>(1)?}))
        })
        .map_err(|_| "STORAGE_FAILED")?
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| "STORAGE_FAILED")?;
    Ok(
        json!({"sessionID":id,"messages":serde_json::from_str::<Vec<Value>>(&row.0).map_err(|_|"STORAGE_FAILED")?,"inbox":inbox,"lastExecution":row.1.map(|s|serde_json::from_str::<Value>(&s)).transpose().map_err(|_|"STORAGE_FAILED")?}),
    )
}
fn inbox(db: &Connection, id: &str) -> Result<Vec<Value>> {
    let mut stmt = db
        .prepare(
            "SELECT id,text,pending FROM items WHERE session=? AND pending IN (1,2) ORDER BY rowid",
        )
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = stmt.query_map([id], |r| Ok(json!({"itemID":r.get::<_,String>(0)?,"text":r.get::<_,String>(1)?,"delivery":if r.get::<_,i64>(2)? == 2 {"steer"} else {"queue"}})))
        .map_err(|_| "STORAGE_FAILED")?.collect::<std::result::Result<Vec<_>, _>>().map_err(|_| "STORAGE_FAILED")?;
    Ok(rows)
}
fn initial_batch(items: &[Value]) -> Vec<Value> {
    let steers = items
        .iter()
        .filter(|v| v["delivery"] == "steer")
        .cloned()
        .collect::<Vec<_>>();
    if !steers.is_empty() {
        return steers;
    }
    items.iter().take(1).cloned().collect()
}
fn preflight_batch(h: &Value, batch: &[Value]) -> Result<()> {
    let mut h = h.clone();
    for item in batch {
        preflight_user(&h, &item["itemID"], &item["text"])?;
        let messages = h["messages"].as_array_mut().ok_or("STORAGE_FAILED")?;
        messages.push(json!({"seq":messages.len()+1,"role":"user","content":item["text"],"itemID":item["itemID"]}));
    }
    Ok(())
}
fn promote(db: &Connection, s: &str, batch: &[Value], initial_root: Option<&str>) -> Result<()> {
    db.execute_batch("SAVEPOINT promotion;")
        .map_err(|_| "STORAGE_FAILED")?;
    let result = append(
        db,
        s,
        batch
            .iter()
            .map(|v| json!({"role":"user","content":v["text"],"itemID":v["itemID"]}))
            .collect(),
    )
    .and_then(|()| {
        for item in batch {
            db.execute(
                "UPDATE items SET pending=0 WHERE id=?",
                [item["itemID"].as_str().ok_or("STORAGE_FAILED")?],
            )
            .map_err(|_| "STORAGE_FAILED")?;
        }
        if let Some(root) = initial_root {
            save_execution(
                db,
                s,
                &json!({"itemID":root,"status":"running","reason":null,"steps":0}),
            )?;
        }
        db.execute_batch("RELEASE promotion;")
            .map_err(|_| "STORAGE_FAILED")
    });
    if result.is_err() {
        let _ = db.execute_batch("ROLLBACK TO promotion; RELEASE promotion;");
    }
    result
}
fn promoted_event(s: &str, root: &str, batch: &[Value], step: u64) {
    emit(
        json!({"event":"inbox.promoted","sessionID":s,"itemID":root,"itemIDs":batch.iter().map(|v| &v["itemID"]).collect::<Vec<_>>(),"afterStep":step}),
    );
}
fn append(db: &Connection, id: &str, mut messages: Vec<Value>) -> Result<()> {
    let h = history(db, id)?;
    let mut all = h["messages"].as_array().ok_or("STORAGE_FAILED")?.clone();
    for message in &mut messages {
        message["seq"] = json!(all.len() + 1);
        all.push(message.clone());
    }
    let raw = serde_json::to_string(&all).map_err(|_| "STORAGE_FAILED")?;
    if raw.len() > 512 * 1024 {
        return Err("LIMIT_EXCEEDED");
    }
    db.execute("UPDATE sessions SET history=? WHERE id=?", params![raw, id])
        .map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}
fn preflight_user(h: &Value, item: &Value, text: &Value) -> Result<()> {
    let mut messages = h["messages"].as_array().ok_or("STORAGE_FAILED")?.clone();
    messages.push(json!({"seq":messages.len()+1,"role":"user","content":text,"itemID":item}));
    if serde_json::to_vec(&messages)
        .map_err(|_| "STORAGE_FAILED")?
        .len()
        > 512 * 1024
    {
        return Err("LIMIT_EXCEEDED");
    }
    Ok(())
}
struct Bridge {
    child: Child,
    input: std::process::ChildStdin,
    receive: mpsc::UnboundedReceiver<Value>,
    state: super::State,
    seq: u64,
}
impl Bridge {
    fn spawn(c: &Config) -> Result<Self> {
        let mut command = Command::new(&c.bun);
        command
            .arg(&c.host)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        super::configure_child(&mut command).map_err(|_| "BRIDGE_FAILED")?;
        let mut child = command.spawn().map_err(|_| "BRIDGE_FAILED")?;
        let input = child.stdin.take().ok_or("BRIDGE_FAILED")?;
        let output = child.stdout.take().ok_or("BRIDGE_FAILED")?;
        let (send, receive) = mpsc::unbounded_channel();
        std::thread::spawn(move || {
            let _ = super::forward(BufReader::new(output), |frame| {
                let value = serde_json::from_slice(frame).map_err(io::Error::other)?;
                send.send(value).map_err(io::Error::other)
            });
        });
        Ok(Self {
            child,
            input,
            receive,
            state: super::State::default(),
            seq: 0,
        })
    }
    fn send(&mut self, v: &Value) -> Result<()> {
        writeln!(self.input, "{v}")
            .and_then(|()| self.input.flush())
            .map_err(|_| "TOOL_FAILED")
    }
    async fn call(&mut self, mut v: Value) -> Result<Value> {
        self.seq += 1;
        let id = format!("agent-{}", self.seq);
        v["id"] = json!(id);
        self.send(&v)?;
        loop {
            let frame = self.receive.recv().await.ok_or("TOOL_FAILED")?;
            if frame["bridge"] == "m1c" && frame["kind"] == "call" {
                let reply = self.state.call(&frame);
                self.send(&reply)?;
                continue;
            }
            if frame["id"] == id {
                return if frame["ok"] == true {
                    Ok(frame["result"].clone())
                } else {
                    Err("TOOL_FAILED")
                };
            }
        }
    }
}
impl Drop for Bridge {
    fn drop(&mut self) {
        let _ = self.send(&json!({"id":"agent-close","op":"close"}));
        let deadline = Instant::now() + Duration::from_secs(5);
        while Instant::now() < deadline {
            if self.child.try_wait().is_ok_and(|status| status.is_some()) {
                return;
            }
            std::thread::sleep(Duration::from_millis(10));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}
fn identifier(v: &Value) -> bool {
    v.as_str().is_some_and(|s| {
        !s.is_empty()
            && s.len() <= 64
            && s.bytes()
                .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
    })
}
struct Active {
    session: String,
    item: String,
    steps: Arc<AtomicU64>,
    task: tokio::task::JoinHandle<Result<()>>,
}
struct Drain {
    session: String,
    id: Value,
    max: u64,
    delivered: u64,
}
fn stop_drain(
    db: &Arc<Mutex<Connection>>,
    drains: &mut HashMap<String, Drain>,
    session: &str,
    reason: &str,
    code: Option<&str>,
) {
    if let Some(drain) = drains.remove(session) {
        if reason != "shutdown" {
            let _ = release(&db.lock().unwrap(), session);
        }
        emit(
            json!({"event":"drain.stopped","sessionID":drain.session,"drainID":drain.id,"reason":reason,"delivered":drain.delivered,"code":code}),
        );
    }
}
pub fn main(args: &[OsString]) -> ExitCode {
    start(args, false)
}
pub(super) fn transport_main(args: &[OsString]) -> ExitCode {
    start(args, true)
}
fn start(args: &[OsString], transport: bool) -> ExitCode {
    let c = match config(args) {
        Ok(c) => Arc::new(c),
        Err(code) => {
            eprintln!("error: {code}");
            return ExitCode::from(2);
        }
    };
    let db = match database(&c) {
        Ok(db) => Arc::new(Mutex::new(db)),
        Err(code) => {
            eprintln!("error: {code}");
            return ExitCode::FAILURE;
        }
    };
    let bridge = match Bridge::spawn(&c) {
        Ok(b) => b,
        Err(code) => {
            eprintln!("error: {code}");
            return ExitCode::FAILURE;
        }
    };
    let rt = match tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
    {
        Ok(r) => r,
        Err(_) => return ExitCode::FAILURE,
    };
    let status = rt.block_on(run(c, db, bridge, transport));
    rt.shutdown_timeout(Duration::from_millis(100));
    status
}
async fn run(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    mut bridge: Bridge,
    transport: bool,
) -> ExitCode {
    let (send, mut input) = mpsc::unbounded_channel();
    std::thread::spawn(move || {
        // Private envelopes add correlation metadata around an already bounded HTTP command.
        let limit = if transport { 2_097_152 } else { 1_048_576 };
        let mut reader = BufReader::new(io::stdin());
        let mut frame = Vec::new();
        let mut oversized = false;
        while let Ok(buffer) = reader.fill_buf() {
            if buffer.is_empty() {
                if oversized {
                    let _ = send.send(Some(Vec::new()));
                } else if !frame.is_empty() {
                    let size = frame.len() - usize::from(frame.last() == Some(&b'\r'));
                    let _ = send.send(Some(if size > limit { Vec::new() } else { frame }));
                }
                break;
            }
            let end = buffer.iter().position(|byte| *byte == b'\n');
            let length = end.unwrap_or(buffer.len());
            if !oversized {
                if frame.len() + length > limit + 1 {
                    oversized = true;
                    frame.clear();
                } else {
                    frame.extend_from_slice(&buffer[..length]);
                }
            }
            reader.consume(length + usize::from(end.is_some()));
            if end.is_some() {
                let size = frame.len() - usize::from(frame.last() == Some(&b'\r'));
                let output = if oversized || size > limit {
                    Vec::new()
                } else {
                    frame.push(b'\n');
                    std::mem::take(&mut frame)
                };
                if send.send(Some(output)).is_err() {
                    return;
                }
                frame.clear();
                oversized = false;
            }
        }
        let _ = send.send(None);
    });
    let plugin = Path::new(&c.host).with_file_name("m2a-plugin.ts");
    let mut early = Vec::new();
    {
        let open = bridge
            .call(json!({"op":"open","mode":"legacy","directory":c.directory,"plugins":[plugin]}));
        tokio::pin!(open);
        let startup = Instant::now();
        loop {
            tokio::select! {
                result = &mut open => {
                    if result.is_err() { eprintln!("error: BRIDGE_FAILED"); return ExitCode::FAILURE; }
                    break;
                }
                frame = input.recv() => {
                    match frame {
                        Some(Some(frame)) => {
                            if let Ok(request) = serde_json::from_slice::<Value>(&frame) {
                                if request["op"] == "close" {
                                    if let Some(id) = request.get("id").filter(|id| id.as_str().is_some_and(|value| !value.is_empty()) || super::safe_integer(id, false)) {
                                        reply(id.clone(), Ok(Value::Null));
                                        return ExitCode::SUCCESS;
                                    }
                                }
                            }
                            early.push(frame);
                        }
                        _ => return ExitCode::SUCCESS
                    }
                }
                _ = tokio::time::sleep(Duration::from_millis(20)) => {
                    if super::interrupted() { return ExitCode::FAILURE; }
                    if startup.elapsed() > Duration::from_secs(65) { eprintln!("error: BRIDGE_FAILED"); return ExitCode::FAILURE; }
                }
            }
        }
    }
    // Release the pinned startup borrow before sharing the owned host.
    run_ready(c, db, bridge, input, early, transport).await
}
async fn run_ready(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Bridge,
    mut input: mpsc::UnboundedReceiver<Option<Vec<u8>>>,
    early: Vec<Vec<u8>>,
    transport: bool,
) -> ExitCode {
    let bridge = Arc::new(tokio::sync::Mutex::new(bridge));
    let client = match Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .build()
    {
        Ok(client) => client,
        Err(_) => {
            eprintln!("error: PROVIDER_FAILED");
            return ExitCode::FAILURE;
        }
    };
    emit(json!({"event":"ready","protocol":"m2a/1"}));
    if transport {
        // Serve releases recovery only after flushing its own public READY.
        let deadline = Instant::now() + Duration::from_secs(67);
        loop {
            tokio::select! {
                frame = input.recv() => {
                    match frame {
                        Some(Some(frame)) if serde_json::from_slice::<Value>(&frame).is_ok_and(|v| v == json!({"transport":"ready"})) => break,
                        _ => return ExitCode::FAILURE,
                    }
                }
                _ = tokio::time::sleep(Duration::from_millis(20)) => {
                    if super::interrupted() || Instant::now() >= deadline { return ExitCode::FAILURE; }
                }
            }
        }
    }
    let mut active = HashMap::<String, Active>::new();
    let mut drain = HashMap::<String, Drain>::new();
    let mut waiting = std::collections::VecDeque::from(match claims(&db.lock().unwrap()) {
        Ok(v) => v,
        Err(_) => return ExitCode::FAILURE,
    });
    let mut early = std::collections::VecDeque::from(early);
    loop {
        if settle(&db, &mut active, &mut drain).await.is_err() {
            return ExitCode::FAILURE;
        }
        while active
            .keys()
            .chain(drain.keys())
            .collect::<std::collections::HashSet<_>>()
            .len()
            < c.max_active_sessions
        {
            let Some((session, mut state)) = waiting.pop_front() else {
                break;
            };
            let attempt = state["attempts"].as_u64().unwrap_or(0) + 1;
            let item = state["root"].clone();
            if !state["drain"].is_null() {
                drain.insert(
                    session.clone(),
                    Drain {
                        session: session.clone(),
                        id: state["drain"]["id"].clone(),
                        max: state["drain"]["max"].as_u64().unwrap_or(32),
                        delivered: state["drain"]["delivered"].as_u64().unwrap_or(0),
                    },
                );
            }
            let recovered = (|| -> Result<()> {
                let db = db.lock().unwrap();
                if attempt > c.recovery_max {
                    return Err("RECOVERY_EXHAUSTED");
                }
                state["attempts"] = json!(attempt);
                save_claim(&db, &session, &state)?;
                emit(
                    json!({"event":"recovery.started","sessionID":session,"itemID":item,"attempt":attempt}),
                );
                append(
                    &db,
                    &session,
                    vec![
                        json!({"role":"system","content":"The server restarted while you were working. Continue from where you left off without repeating completed work."}),
                    ],
                )
            })();
            if let Err(code) = recovered {
                if code == "RECOVERY_EXHAUSTED" {
                    emit(
                        json!({"event":"recovery.failed","sessionID":session,"code":code,"attempt":attempt}),
                    );
                }
                let db_guard = db.lock().unwrap();
                if !item.is_null() {
                    if save_execution(&db_guard,&session,&json!({"itemID":item,"status":"failed","reason":code,"steps":state["steps"]})).is_err() { return ExitCode::FAILURE; }
                    emit(
                        json!({"event":"execution.failed","sessionID":session,"itemID":item,"code":code}),
                    );
                }
                if release(&db_guard, &session).is_err() {
                    return ExitCode::FAILURE;
                }
                drop(db_guard);
                stop_drain(&db, &mut drain, &session, "failed", Some(code));
                continue;
            }
            if drain.contains_key(&session) {
                emit(
                    json!({"event":"drain.started","sessionID":session,"drainID":state["drain"]["id"]}),
                );
            }
            if let Some(item) = item.as_str() {
                match start_execution(&c, &db, &bridge, &client, &session, item) {
                    Ok(execution) => {
                        active.insert(session, execution);
                    }
                    Err(_) => return ExitCode::FAILURE,
                }
            }
        }
        if early.is_empty() && input.is_empty() && !input.is_closed() && !super::interrupted() {
            let sessions = drain
                .keys()
                .filter(|s| !active.contains_key(*s))
                .cloned()
                .collect::<Vec<_>>();
            for session in sessions {
                let intent = &drain[&session];
                if intent.delivered >= intent.max {
                    stop_drain(&db, &mut drain, &session, "limit", None);
                    continue;
                }
                let next = (|| -> Result<Option<String>> {
                    let db = db.lock().map_err(|_| "STORAGE_FAILED")?;
                    let h = history(&db, &session)?;
                    let batch = initial_batch(&inbox(&db, &session)?);
                    if batch.is_empty() {
                        return Ok(None);
                    }
                    preflight_batch(&h, &batch)?;
                    Ok(Some(
                        batch[0]["itemID"]
                            .as_str()
                            .ok_or("STORAGE_FAILED")?
                            .to_owned(),
                    ))
                })();
                match next {
                    Ok(None) => stop_drain(&db, &mut drain, &session, "empty", None),
                    Err("LIMIT_EXCEEDED") => stop_drain(
                        &db,
                        &mut drain,
                        &session,
                        "history_limit",
                        Some("LIMIT_EXCEEDED"),
                    ),
                    Err(_) => {
                        fail_storage(&db, &mut active).await;
                        stop_drains(&db, &mut drain, "failed", Some("STORAGE_FAILED"));
                        return ExitCode::FAILURE;
                    }
                    Ok(Some(item)) => {
                        match start_execution(&c, &db, &bridge, &client, &session, &item) {
                            Ok(execution) => {
                                active.insert(session.clone(), execution);
                                drain.get_mut(&session).unwrap().delivered += 1;
                            }
                            Err(_) => {
                                fail_storage(&db, &mut active).await;
                                stop_drains(&db, &mut drain, "failed", Some("STORAGE_FAILED"));
                                return ExitCode::FAILURE;
                            }
                        }
                    }
                }
            }
        }
        let frame = if let Some(f) = early.pop_front() {
            Some(Some(f))
        } else {
            tokio::select! {
                frame = input.recv() => frame,
                _ = tokio::time::sleep(Duration::from_millis(10)) => {
                    if super::interrupted() { None } else { continue; }
                }
            }
        };
        if settle(&db, &mut active, &mut drain).await.is_err() {
            return ExitCode::FAILURE;
        }
        let Some(Some(frame)) = frame else {
            let failed = interrupt_all(&db, &mut active, "shutdown").await.is_err();
            stop_drains(&db, &mut drain, "shutdown", None);
            return if failed || super::interrupted() {
                ExitCode::FAILURE
            } else {
                ExitCode::SUCCESS
            };
        };
        if frame.is_empty() {
            reply(Value::Null, Err("LIMIT_EXCEEDED"));
            continue;
        }
        let envelope = serde_json::from_slice::<Value>(&frame).unwrap_or(Value::Null);
        let r = if transport {
            &envelope["request"]
        } else {
            &envelope
        };
        let command_id = r
            .get("id")
            .filter(|v| v.as_str().is_some_and(|s| !s.is_empty()) || super::safe_integer(v, false))
            .cloned()
            .unwrap_or(Value::Null);
        let id = if transport {
            envelope
                .get("correlationID")
                .filter(|v| super::safe_integer(v, false))
                .cloned()
                .unwrap_or(Value::Null)
        } else {
            command_id.clone()
        };
        let op = r["op"].as_str().unwrap_or("");
        if command_id.is_null()
            || id.is_null()
            || ![
                "close",
                "session.create",
                "session.prompt",
                "session.enqueue",
                "session.inbox.cancel",
                "session.inbox.update",
                "session.inbox.list",
                "session.steer",
                "session.history",
                "session.resume",
                "session.drain",
                "session.interrupt",
            ]
            .contains(&op)
        {
            reply(id, Err("INVALID_REQUEST"));
            continue;
        }
        if op == "close" {
            let result = interrupt_all(&db, &mut active, "shutdown").await;
            stop_drains(&db, &mut drain, "shutdown", None);
            let failed = result.is_err();
            reply(id, result.map(|()| Value::Null));
            return if failed {
                ExitCode::FAILURE
            } else {
                ExitCode::SUCCESS
            };
        }
        if !identifier(&r["sessionID"]) {
            reply(id, Err("INVALID_REQUEST"));
            continue;
        }
        if [
            "session.prompt",
            "session.enqueue",
            "session.steer",
            "session.inbox.cancel",
            "session.inbox.update",
        ]
        .contains(&op)
            && !identifier(&r["itemID"])
        {
            reply(id, Err("INVALID_REQUEST"));
            continue;
        }
        let s = r["sessionID"].as_str().unwrap().to_owned();
        if op == "session.interrupt" {
            let exists = history(&db.lock().unwrap(), &s);
            if let Err(code) = exists {
                reply(id, Err(code));
                if code == "STORAGE_FAILED" {
                    fail_storage(&db, &mut active).await;
                    stop_drains(&db, &mut drain, "failed", Some("STORAGE_FAILED"));
                    return ExitCode::FAILURE;
                }
                continue;
            }
            if let Some(index) = waiting.iter().position(|(session, _)| session == &s) {
                let (_, state) = waiting.remove(index).unwrap();
                if !state["root"].is_null() {
                    let _ = save_execution(
                        &db.lock().unwrap(),
                        &s,
                        &json!({"itemID":state["root"],"status":"interrupted","reason":"user","steps":state["steps"]}),
                    );
                    emit(
                        json!({"event":"execution.interrupted","sessionID":s,"itemID":state["root"],"reason":"user"}),
                    );
                }
                if !state["drain"].is_null() {
                    emit(
                        json!({"event":"drain.stopped","sessionID":s,"drainID":state["drain"]["id"],"delivered":state["drain"]["delivered"],"reason":"interrupted","code":null}),
                    );
                }
            }
            let result = interrupt(&db, &mut active.remove(&s), "user").await;
            if release(&db.lock().unwrap(), &s).is_err() {
                return ExitCode::FAILURE;
            }
            stop_drain(&db, &mut drain, &s, "interrupted", None);
            let failed = result.is_err();
            reply(id, result.map(|()| Value::Null));
            if failed {
                fail_storage(&db, &mut active).await;
                stop_drains(&db, &mut drain, "failed", Some("STORAGE_FAILED"));
                return ExitCode::FAILURE;
            }
            continue;
        }
        let owned = active.contains_key(&s)
            || drain.contains_key(&s)
            || waiting.iter().any(|(session, _)| session == &s);
        let full = active
            .keys()
            .chain(drain.keys())
            .collect::<std::collections::HashSet<_>>()
            .len()
            + waiting.len()
            >= c.max_active_sessions;
        let mut start = false;
        let mut admitted_item = String::new();
        let (ok, fatal) = {
            let command_db = db.lock().unwrap();
            let result = (|| -> Result<Value> {
                let db = &*command_db;
                if op == "session.create" {
                    db.execute("INSERT OR IGNORE INTO sessions(id) VALUES (?)", [&s])
                        .map_err(|_| "STORAGE_FAILED")?;
                    return Ok(json!({"sessionID":s}));
                }
                if op == "session.inbox.cancel" {
                    history(db, &s)?;
                    let item = r["itemID"].as_str().unwrap();
                    let old = db
                        .query_row(
                            "SELECT session,pending FROM items WHERE id=?",
                            [item],
                            |row| Ok((row.get::<_, String>(0)?, row.get::<_, i64>(1)?)),
                        )
                        .optional()
                        .map_err(|_| "STORAGE_FAILED")?
                        .ok_or("NOT_FOUND")?;
                    if old.0 != s || old.1 == 0 {
                        return Err("CONFLICT");
                    }
                    // Cancelled rows retain their global identity permanently.
                    db.execute(
                        "UPDATE items SET pending=-1 WHERE id=? AND pending IN (1,2)",
                        [item],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                    return Ok(Value::Null);
                }
                if ["session.prompt", "session.enqueue", "session.steer"].contains(&op) {
                    let item = r["itemID"].as_str().unwrap();
                    let old: Option<String> = db
                        .query_row("SELECT session FROM items WHERE id=?", [item], |r| r.get(0))
                        .optional()
                        .map_err(|_| "STORAGE_FAILED")?;
                    if let Some(old) = old {
                        if old != s {
                            return Err("CONFLICT");
                        }
                        return Ok(json!({"sessionID":s,"itemID":item}));
                    }
                }
                let h = history(db, &s)?;
                if op == "session.history" {
                    return Ok(h);
                }
                if op == "session.inbox.list" {
                    return Ok(json!(inbox(db, &s)?));
                }
                if op == "session.inbox.update" {
                    let mode = match r["delivery"].as_str() {
                        Some("queue") => 1,
                        Some("steer") => 2,
                        _ => return Err("INVALID_REQUEST"),
                    };
                    let old = db
                        .query_row(
                            "SELECT session,pending FROM items WHERE id=?",
                            [r["itemID"].as_str().unwrap()],
                            |row| Ok((row.get::<_, String>(0)?, row.get::<_, i64>(1)?)),
                        )
                        .optional()
                        .map_err(|_| "STORAGE_FAILED")?
                        .ok_or("NOT_FOUND")?;
                    if old.0 != s || old.1 <= 0 {
                        return Err("CONFLICT");
                    }
                    if mode == 2 {
                        if !owned && full {
                            return Err("BUSY");
                        }
                        if !owned {
                            let mut items = inbox(db, &s)?;
                            for v in &mut items {
                                if v["itemID"] == r["itemID"] {
                                    v["delivery"] = json!("steer");
                                }
                            }
                            let batch = initial_batch(&items);
                            preflight_batch(&h, &batch)?;
                            admitted_item = batch[0]["itemID"].as_str().unwrap().to_owned();
                            start = true;
                        }
                    }
                    db.execute(
                        "UPDATE items SET pending=? WHERE id=?",
                        params![mode, r["itemID"].as_str()],
                    )
                    .map_err(|_| "STORAGE_FAILED")?;
                    return Ok(Value::Null);
                }
                if op == "session.resume" || op == "session.drain" {
                    if op == "session.drain"
                        && r.get("maxItems")
                            .is_some_and(|v| v.as_u64().is_none_or(|n| !(1..=32).contains(&n)))
                    {
                        return Err("INVALID_REQUEST");
                    }
                    if owned || full {
                        return Err("BUSY");
                    }
                    start = !h["inbox"].as_array().unwrap().is_empty();
                    if start {
                        let batch = initial_batch(&inbox(db, &s)?);
                        preflight_batch(&h, &batch)?;
                        admitted_item = batch[0]["itemID"]
                            .as_str()
                            .ok_or("STORAGE_FAILED")?
                            .to_owned();
                    }
                    return Ok(Value::Null);
                }
                let item = r["itemID"].as_str().ok_or("INVALID_REQUEST")?;
                if r["text"].as_str().is_none_or(|value| value.is_empty())
                    || r.get("resume")
                        .is_some_and(|value| op != "session.prompt" || !value.is_boolean())
                {
                    return Err("INVALID_REQUEST");
                }
                if r["text"].as_str().is_some_and(|value| value.len() > 65536) {
                    return Err("LIMIT_EXCEEDED");
                }
                if op == "session.prompt" {
                    if owned || full || !h["inbox"].as_array().unwrap().is_empty() {
                        return Err("BUSY");
                    }
                    preflight_user(&h, &r["itemID"], &r["text"])?;
                }
                if op == "session.steer" {
                    if !owned && full {
                        return Err("BUSY");
                    }
                    if !owned {
                        let mut items = inbox(db, &s)?;
                        items.push(json!({"itemID":item,"text":r["text"],"delivery":"steer"}));
                        preflight_batch(&h, &initial_batch(&items))?;
                    }
                }
                let pending = h["inbox"].as_array().ok_or("STORAGE_FAILED")?;
                if pending.len() >= 32
                    || pending
                        .iter()
                        .map(|item| item["text"].as_str().unwrap().len())
                        .sum::<usize>()
                        + r["text"].as_str().unwrap().len()
                        > 262144
                {
                    return Err("LIMIT_EXCEEDED");
                }
                db.execute_batch("BEGIN;").map_err(|_| "STORAGE_FAILED")?;
                let inserted = db
                    .execute(
                        "INSERT INTO items VALUES (?,?,?,?)",
                        params![
                            item,
                            s,
                            r["text"].as_str(),
                            if op == "session.steer" { 2 } else { 1 }
                        ],
                    )
                    .map_err(|_| "STORAGE_FAILED");
                let committed = inserted
                    .and_then(|_| db.execute_batch("COMMIT;").map_err(|_| "STORAGE_FAILED"));
                if committed.is_err() {
                    let _ = db.execute_batch("ROLLBACK;");
                }
                committed?;
                admitted_item = item.to_owned();
                start = op == "session.prompt" && r["resume"].as_bool().unwrap_or(true)
                    || op == "session.steer" && !owned;
                Ok(json!({"sessionID":s,"itemID":item}))
            })();
            let ok = result.is_ok();
            let fatal = result == Err("STORAGE_FAILED");
            reply(id.clone(), result);
            (ok, fatal)
        };
        if fatal {
            fail_storage(&db, &mut active).await;
            stop_drains(&db, &mut drain, "failed", Some("STORAGE_FAILED"));
            return ExitCode::FAILURE;
        }
        if ok && op == "session.drain" {
            let public_id = command_id.clone();
            let mut state = fresh_claim(&c);
            state["drain"] =
                json!({"id":public_id,"max":r["maxItems"].as_u64().unwrap_or(32),"delivered":0});
            if save_claim(&db.lock().unwrap(), &s, &state).is_err() {
                return ExitCode::FAILURE;
            }
            drain.insert(
                s.clone(),
                Drain {
                    session: s.clone(),
                    id: public_id.clone(),
                    max: r["maxItems"].as_u64().unwrap_or(32),
                    delivered: 0,
                },
            );
            emit(json!({"event":"drain.started","sessionID":s,"drainID":public_id}));
            if !start {
                stop_drain(&db, &mut drain, &s, "empty", None);
            }
        }
        if !start || !ok {
            continue;
        }
        match start_execution(&c, &db, &bridge, &client, &s, &admitted_item) {
            Ok(execution) => {
                active.insert(s.clone(), execution);
                if let Some(drain) = drain.get_mut(&s) {
                    drain.delivered += 1;
                }
            }
            Err(code) => {
                stop_drain(&db, &mut drain, &s, "failed", Some(code));
                fail_storage(&db, &mut active).await;
                stop_drains(&db, &mut drain, "failed", Some("STORAGE_FAILED"));
                return ExitCode::FAILURE;
            }
        }
    }
}
fn start_execution(
    c: &Arc<Config>,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    client: &Client,
    s: &str,
    admitted_item: &str,
) -> Result<Active> {
    let item = {
        let db = db.lock().unwrap();
        let mut state = claim(&db, s)?.unwrap_or_else(|| fresh_claim(c));
        if let Some(root) = state["root"].as_str() {
            root.to_owned()
        } else {
            let batch = initial_batch(&inbox(&db, s)?);
            let item = batch
                .first()
                .and_then(|v| v["itemID"].as_str())
                .ok_or("STORAGE_FAILED")?
                .to_owned();
            db.execute_batch("BEGIN;").map_err(|_| "STORAGE_FAILED")?;
            let saved = (|| {
                promote(&db, s, &batch, Some(&item))?;
                state["root"] = json!(item);
                state["steps"] = json!(0);
                if c.logical {
                    state["physicalAttempts"] = json!(0);
                }
                state["withinStep"] = json!(0);
                state["retryAt"] = Value::Null;
                state["epoch"] = json!(0);
                state["promotions"] = json!(batch.len());
                state["bytes"] = json!(0);
                state["phase"] = json!("request");
                if !state["drain"].is_null() {
                    state["drain"]["delivered"] =
                        json!(state["drain"]["delivered"].as_u64().unwrap_or(0) + 1);
                }
                save_claim(&db, s, &state)?;
                db.execute_batch("COMMIT;").map_err(|_| "STORAGE_FAILED")
            })();
            if saved.is_err() {
                let _ = db.execute_batch("ROLLBACK;");
            }
            saved?;
            if batch[0]["delivery"] == "steer" {
                promoted_event(s, &item, &batch, 0);
            }
            item
        }
    };
    let _ = admitted_item;
    {
        emit(json!({"event":"execution.started","sessionID":s,"itemID":item}));
        let c = c.clone();
        let db = db.clone();
        let bridge = bridge.clone();
        let client = client.clone();
        let session = s.to_owned();
        let i = item.clone();
        let steps = Arc::new(AtomicU64::new(
            claim(&db.lock().unwrap(), s)?.unwrap()["steps"]
                .as_u64()
                .unwrap_or(0),
        ));
        let count = steps.clone();
        let task = tokio::spawn(async move {
            let result = execute(
                c,
                db.clone(),
                bridge,
                client,
                &session,
                &i,
                (count.clone(), 0),
            )
            .await;
            let mut code = result.as_ref().err().copied();
            let physical = claim(&db.lock().unwrap(), &session)
                .ok()
                .flatten()
                .and_then(|state| state["physicalAttempts"].as_u64());
            let steps = count.load(Ordering::SeqCst);
            let saved = db.lock().map_err(|_| "STORAGE_FAILED").and_then(|db| save_execution(
                    &db, &session,
                    &json!({"itemID":i,"status":if code.is_some(){"failed"}else{"completed"},"reason":code,"steps":steps}),
                ));
            if saved.is_err() {
                code = Some("STORAGE_FAILED");
            }
            emit(if let Some(code) = code {
                json!({"event":"execution.failed","sessionID":session,"itemID":i,"code":code})
            } else {
                {
                    let mut event = json!({"event":"execution.completed","sessionID":session,"itemID":i,"steps":steps});
                    if let Some(physical) = physical {
                        event["physicalAttempts"] = json!(physical);
                    }
                    event
                }
            });
            code.map_or(Ok(()), Err)
        });
        Ok(Active {
            session: s.to_owned(),
            item,
            steps,
            task,
        })
    }
}

fn stop_drains(
    db: &Arc<Mutex<Connection>>,
    drains: &mut HashMap<String, Drain>,
    reason: &str,
    code: Option<&str>,
) {
    for session in drains.keys().cloned().collect::<Vec<_>>() {
        stop_drain(db, drains, &session, reason, code);
    }
}
async fn interrupt_all(
    db: &Arc<Mutex<Connection>>,
    active: &mut HashMap<String, Active>,
    reason: &str,
) -> Result<()> {
    for execution in active.values() {
        execution.task.abort();
    }
    let mut result = Ok(());
    for (_, execution) in active.drain() {
        if interrupt(db, &mut Some(execution), reason).await.is_err() {
            result = Err("STORAGE_FAILED");
        }
    }
    result
}
async fn settle(
    db: &Arc<Mutex<Connection>>,
    active: &mut HashMap<String, Active>,
    drains: &mut HashMap<String, Drain>,
) -> Result<()> {
    let finished = active
        .iter()
        .filter(|(_, a)| a.task.is_finished())
        .map(|(s, _)| s.clone())
        .collect::<Vec<_>>();
    for session in finished {
        let result = active.remove(&session).unwrap().task.await;
        if let Ok(Err(code)) = result {
            stop_drain(db, drains, &session, "failed", Some(code));
        }
        if !matches!(
            result,
            Ok(Ok(())
                | Err("PROVIDER_FAILED" | "PROVIDER_PROTOCOL" | "TOOL_FAILED" | "LIMIT_EXCEEDED"))
        ) {
            fail_storage(db, active).await;
            stop_drains(db, drains, "failed", Some("STORAGE_FAILED"));
            return Err("STORAGE_FAILED");
        }
    }
    Ok(())
}
async fn fail_storage(db: &Arc<Mutex<Connection>>, active: &mut HashMap<String, Active>) {
    for execution in active.values() {
        execution.task.abort();
    }
    for (_, execution) in active.drain() {
        execution.task.abort();
        let _ = execution.task.await;
        if let Ok(db) = db.lock() {
            let _ = save_execution(
                &db,
                &execution.session,
                &json!({
                    "itemID":execution.item, "status":"failed", "reason":"STORAGE_FAILED",
                    "steps":execution.steps.load(Ordering::SeqCst)
                }),
            );
        }
        emit(
            json!({"event":"execution.failed","sessionID":execution.session,"itemID":execution.item,"code":"STORAGE_FAILED"}),
        );
    }
}
async fn interrupt(
    db: &Arc<Mutex<Connection>>,
    active: &mut Option<Active>,
    reason: &str,
) -> Result<()> {
    if let Some(execution) = active.take() {
        execution.task.abort();
        let _ = execution.task.await;
        let saved = db.lock().map_err(|_| "STORAGE_FAILED").and_then(|db| save_execution(
            &db, &execution.session,
            &json!({"itemID":execution.item,"status":"interrupted","reason":reason,"steps":execution.steps.load(Ordering::SeqCst)}),
        ));
        if saved.is_err() {
            emit(
                json!({"event":"execution.failed","sessionID":execution.session,"itemID":execution.item,"code":"STORAGE_FAILED"}),
            );
            return Err("STORAGE_FAILED");
        }
        emit(
            json!({"event":"execution.interrupted","sessionID":execution.session,"itemID":execution.item,"reason":reason}),
        );
    }
    Ok(())
}
fn tool() -> Value {
    json!({"type":"function","function":{"name":"echo","description":"Echo transformed text","parameters":{"type":"object","properties":{"text":{"type":"string","maxLength":4096}},"required":["text"],"additionalProperties":false}}})
}
async fn execute(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Arc<tokio::sync::Mutex<Bridge>>,
    client: Client,
    s: &str,
    item: &str,
    progress: (Arc<AtomicU64>, usize),
) -> Result<()> {
    let state = claim(&db.lock().unwrap(), s)?.ok_or("STORAGE_FAILED")?;
    let mut bytes = state["bytes"].as_u64().unwrap_or(0) as usize;
    let mut promotions = state["promotions"].as_u64().unwrap_or(0) as usize;
    let mut epoch_steps = state["epoch"].as_u64().unwrap_or(0);
    if state["phase"] == "done" {
        return Ok(());
    }
    let mut physical = state["physicalAttempts"].as_u64().unwrap_or(0);
    let mut unfinished = c.logical && state["phase"] == "attempt";
    let first_step = state["steps"].as_u64().unwrap_or(0) + u64::from(!unfinished);
    for step in first_step..=128 {
        if !unfinished && epoch_steps >= c.max_steps {
            return Err("LIMIT_EXCEEDED");
        }
        if !unfinished {
            epoch_steps += 1;
        }
        let mut attempt = if unfinished {
            state["withinStep"].as_u64().unwrap_or(0)
        } else {
            0
        };
        let mut retry_at = if unfinished {
            state["retryAt"].as_u64().unwrap_or(0)
        } else {
            0
        };
        unfinished = false;
        let (content, calls) = loop {
            if c.logical && (attempt >= 11 || physical >= 128) {
                return Err("LIMIT_EXCEEDED");
            }
            let remaining = retry_at.saturating_sub(retry::now());
            if remaining > 0 {
                tokio::time::sleep(Duration::from_millis(remaining)).await;
            }
            attempt += 1;
            physical += 1;
            let h = history(&db.lock().unwrap(), s)?;
            let messages = h["messages"]
                .as_array()
                .unwrap()
                .iter()
                .map(|m| {
                    let mut m = m.clone();
                    let o = m.as_object_mut().unwrap();
                    o.remove("seq");
                    o.remove("itemID");
                    m
                })
                .collect::<Vec<_>>();
            let final_allowance = c.logical && epoch_steps == c.max_steps;
            let mut messages = messages;
            if final_allowance {
                messages.push(json!({"role":"assistant","content":MAXIMUM_STEPS}));
            }
            let mut body = json!({"model":c.model,"stream":true,"max_tokens":256,"messages":messages,"tools":[tool()],"tool_choice":"auto"});
            body["tool_choice"] = match c.tool_policy.as_str() {
                _ if final_allowance => json!("none"),
                "echo-once" if step == 1 => json!({"type":"function","function":{"name":"echo"}}),
                "none" | "echo-once" => json!("none"),
                _ => json!("auto"),
            };
            if let Some((prompt, completion)) = c.price_cap {
                body["provider"] = json!({"sort":"price","require_parameters":true,"allow_fallbacks":false,"max_price":{"prompt":prompt,"completion":completion,"request":0}});
            }
            let mut request = client.post(c.url.clone()).json(&body);
            if let Some(key) = &c.key {
                request = request.bearer_auth(key);
            }
            {
                let db = db.lock().unwrap();
                db.execute_batch("SAVEPOINT attempt;")
                    .map_err(|_| "STORAGE_FAILED")?;
                let saved = (|| {
                    let mut execution =
                        json!({"itemID":item,"status":"running","reason":null,"steps":step});
                    if c.logical {
                        execution["physicalAttempts"] = json!(physical);
                    }
                    save_execution(&db, s, &execution)?;
                    let mut state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                    state["steps"] = json!(step);
                    state["epoch"] = json!(epoch_steps);
                    if c.logical {
                        state["physicalAttempts"] = json!(physical);
                        state["withinStep"] = json!(attempt);
                        state["retryAt"] = Value::Null;
                        state["phase"] = json!("attempt");
                    }
                    save_claim(&db, s, &state)?;
                    db.execute_batch("RELEASE attempt;")
                        .map_err(|_| "STORAGE_FAILED")
                })();
                if saved.is_err() {
                    let _ = db.execute_batch("ROLLBACK TO attempt; RELEASE attempt;");
                }
                saved?;
            }
            progress.0.store(step, Ordering::SeqCst);
            if c.logical {
                emit(
                    json!({"event":"attempt.started","sessionID":s,"itemID":item,"step":step,"attempt":attempt,"physicalAttempt":physical}),
                );
            }
            let outcome = tokio::time::timeout(
                Duration::from_millis(c.timeout),
                provider(request, s, item, step, &mut bytes, &db, c.logical),
            )
            .await
            .map_err(|_| "PROVIDER_FAILED")?;
            match outcome {
                Ok(span) => break span,
                Err(failure) => {
                    if !c.logical || !failure.retryable() || attempt >= 11 {
                        return Err(failure.code);
                    }
                    if physical >= 128 {
                        return Err("LIMIT_EXCEEDED");
                    }
                    let delay = retry::delay(&failure, attempt);
                    retry_at = retry::now().saturating_add(delay);
                    {
                        let db = db.lock().unwrap();
                        let mut state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                        state["retryAt"] = json!(retry_at);
                        save_claim(&db, s, &state)?;
                    }
                    emit(
                        json!({"event":"retry.scheduled","sessionID":s,"itemID":item,"step":step,"attempt":attempt+1,"delay":delay,"at":retry_at,"code":failure.code}),
                    );
                }
            }
        };
        let final_allowance = c.logical && epoch_steps == c.max_steps;
        if (final_allowance
            || c.tool_policy == "none"
            || (c.tool_policy == "echo-once" && step > 1))
            && !calls.is_empty()
            || !final_allowance && c.tool_policy == "echo-once" && step == 1 && calls.len() != 1
        {
            return Err("PROVIDER_PROTOCOL");
        }
        if calls.is_empty() {
            let promoted = commit_span(
                &db,
                s,
                &mut promotions,
                vec![json!({"role":"assistant","content":content,"tool_calls":[]})],
                true,
            )?;
            if !promoted.is_empty() {
                promoted_event(s, item, &promoted, step);
                epoch_steps = 0;
                continue;
            }
            return Ok(());
        }
        let call = &calls[0];
        if call["function"]["name"] != "echo" {
            return Err("PROVIDER_PROTOCOL");
        }
        let args: Value = serde_json::from_str(
            call["function"]["arguments"]
                .as_str()
                .ok_or("PROVIDER_PROTOCOL")?,
        )
        .map_err(|_| "TOOL_FAILED")?;
        if args.as_object().is_none_or(|o| o.len() != 1)
            || args["text"].as_str().is_none_or(|v| v.len() > 4096)
        {
            return Err("TOOL_FAILED");
        }
        let mut bridge = bridge.lock().await;
        let output = tokio::time::timeout(
            Duration::from_secs(5),
            bridge.call(json!({
                "op": "rpc.call",
                "rpcID": "opencode.bridge.legacyTools",
                "method": "execute",
                "input": {
                    "name": "echo", "args": args,
                    "context": {"sessionID": s, "messageID": item, "agent": "m2a", "callID": call["id"]}
                }
            })),
        ).await.map_err(|_| "TOOL_FAILED")??;
        drop(bridge);
        let output = output["content"].as_str().ok_or("TOOL_FAILED")?;
        let promoted = commit_span(
            &db,
            s,
            &mut promotions,
            vec![
                json!({"role":"assistant","content":content,"tool_calls":calls}),
                json!({"role":"tool","content":output,"tool_call_id":call["id"],"name":"echo"}),
            ],
            false,
        )?;
        emit(
            json!({"event":"tool.completed","sessionID":s,"itemID":item,"step":step,"callID":call["id"],"name":"echo","content":output}),
        );
        if !promoted.is_empty() {
            promoted_event(s, item, &promoted, step);
            epoch_steps = 0;
        }
        if epoch_steps >= c.max_steps {
            return Err("LIMIT_EXCEEDED");
        }
    }
    Err("LIMIT_EXCEEDED")
}
fn commit_span(
    db: &Arc<Mutex<Connection>>,
    s: &str,
    count: &mut usize,
    messages: Vec<Value>,
    stop: bool,
) -> Result<Vec<Value>> {
    let db = db.lock().map_err(|_| "STORAGE_FAILED")?;
    db.execute_batch("BEGIN;").map_err(|_| "STORAGE_FAILED")?;
    let result = (|| {
        append(&db, s, messages)?;
        let batch = inbox(&db, s)?
            .into_iter()
            .filter(|v| v["delivery"] == "steer")
            .collect::<Vec<_>>();
        if *count + batch.len() > 32 {
            return Err("LIMIT_EXCEEDED");
        }
        if !batch.is_empty() {
            promote(&db, s, &batch, None)?;
            *count += batch.len();
        }
        let mut state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
        state["promotions"] = json!(*count);
        if !batch.is_empty() {
            state["epoch"] = json!(0);
        }
        state["phase"] = json!(if stop && batch.is_empty() {
            "done"
        } else {
            "request"
        });
        save_claim(&db, s, &state)?;
        db.execute_batch("COMMIT;").map_err(|_| "STORAGE_FAILED")?;
        Ok(batch)
    })();
    if result.is_err() {
        let _ = db.execute_batch("ROLLBACK;");
    }
    result
}
async fn provider(
    request: reqwest::RequestBuilder,
    s: &str,
    item: &str,
    step: u64,
    bytes: &mut usize,
    db: &Arc<Mutex<Connection>>,
    logical: bool,
) -> std::result::Result<(String, Vec<Value>), Failure> {
    let mut response = request.send().await.map_err(|_| {
        Failure::new(
            "PROVIDER_FAILED",
            Class::Transport,
            Default::default(),
            logical,
        )
    })?;
    let headers = response.headers().clone();
    if !response.status().is_success() {
        let status = response.status().as_u16();
        if !logical || !(400..600).contains(&status) {
            return Err(Failure::terminal("PROVIDER_FAILED"));
        }
        let mut raw = Vec::new();
        while let Some(chunk) = response.chunk().await.map_err(|_| {
            Failure::new("PROVIDER_PROTOCOL", Class::Transport, headers.clone(), true)
        })? {
            if raw.len() + chunk.len() > 1048576 {
                return Err(Failure::terminal("LIMIT_EXCEEDED"));
            }
            raw.extend_from_slice(&chunk);
        }
        let raw = String::from_utf8_lossy(&raw);
        let decoded = serde_json::from_str::<Value>(&raw).ok();
        let message = decoded
            .as_ref()
            .and_then(|v| {
                [v.pointer("/error/message"), v.get("message")]
                    .into_iter()
                    .flatten()
                    .filter_map(Value::as_str)
                    .find(|s| !s.trim().is_empty())
            })
            .map(str::to_owned)
            .unwrap_or_else(|| format!("Provider request failed with HTTP {status}"));
        return Err(Failure::new(
            "PROVIDER_FAILED",
            retry::classify(Some(status), &message, &raw, decoded.as_ref()),
            headers,
            true,
        ));
    }
    let mut buffer = Vec::new();
    let mut total = 0;
    let mut content = String::new();
    let mut calls = Vec::<Value>::new();
    let mut finish: Option<String> = None;
    let mut accounting = false;
    let mut done = false;
    let mut data = Vec::<String>::new();
    let mut event_bytes = 0;
    while let Some(chunk) = response.chunk().await.map_err(|_| {
        Failure::new(
            "PROVIDER_PROTOCOL",
            Class::Transport,
            headers.clone(),
            logical && content.is_empty() && !tool_started(&calls),
        )
    })? {
        total += chunk.len();
        if total > 1048576 {
            return Err(Failure::terminal("LIMIT_EXCEEDED"));
        }
        buffer.extend_from_slice(&chunk);
        while let Some(end) = buffer.iter().position(|b| *b == b'\n') {
            let raw = buffer.drain(..=end).collect::<Vec<_>>();
            let line = std::str::from_utf8(&raw[..raw.len() - 1])
                .map_err(|_| "PROVIDER_PROTOCOL")?
                .trim_end_matches('\r');
            event_bytes += raw.len();
            if event_bytes > 65536 {
                return Err(Failure::terminal("LIMIT_EXCEEDED"));
            }
            if !line.is_empty() {
                if let Some(v) = line.strip_prefix("data:") {
                    data.push(v.strip_prefix(' ').unwrap_or(v).into());
                }
                if data.iter().map(String::len).sum::<usize>() > 65536 {
                    return Err(Failure::terminal("LIMIT_EXCEEDED"));
                }
                continue;
            }
            event_bytes = 0;
            if data.is_empty() {
                continue;
            }
            let event = data.join("\n");
            data.clear();
            if event == "[DONE]" {
                if finish.is_none() || done {
                    return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                }
                done = true;
                continue;
            }
            if done {
                return Err(Failure::terminal("PROVIDER_PROTOCOL"));
            }
            let v: Value = serde_json::from_str(&event).map_err(|_| "PROVIDER_PROTOCOL")?;
            if let Some(error) = v.get("error") {
                if !logical {
                    return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                }
                let message = error
                    .get("message")
                    .and_then(Value::as_str)
                    .ok_or("PROVIDER_PROTOCOL")?;
                let status = error["code"].as_f64().map(|s| s as u16);
                return Err(Failure::new(
                    "PROVIDER_PROTOCOL",
                    retry::classify(status, message, &event, Some(&v)),
                    Default::default(),
                    content.is_empty() && !tool_started(&calls),
                ));
            }
            let choices = v["choices"].as_array().ok_or("PROVIDER_PROTOCOL")?;
            if choices.is_empty() {
                continue;
            }
            if choices.len() != 1 || choices[0]["index"] != 0 {
                return Err(Failure::terminal("PROVIDER_PROTOCOL"));
            }
            let choice = &choices[0];
            if logical {
                if let Some(reason) = choice["finish_reason"].as_str().filter(|s| !s.is_empty()) {
                    if ![
                        "stop",
                        "end",
                        "length",
                        "content_filter",
                        "function_call",
                        "tool_calls",
                    ]
                    .contains(&reason)
                    {
                        return Err(Failure::new(
                            "PROVIDER_PROTOCOL",
                            if reason == "network_error" {
                                Class::Internal
                            } else {
                                Class::Unknown
                            },
                            Default::default(),
                            content.is_empty() && !tool_started(&calls),
                        ));
                    }
                }
            }
            let delta = &choice["delta"];
            if let Some(reason) = &finish {
                let fields = delta.as_object().ok_or("PROVIDER_PROTOCOL")?;
                if accounting
                    || choice["finish_reason"].as_str() != Some(reason.as_str())
                    || fields.keys().any(|key| key != "role" && key != "content")
                    || delta.get("role").is_some_and(|v| v != "assistant")
                    || delta
                        .get("content")
                        .is_some_and(|v| !v.is_null() && v != "")
                    || v["usage"].as_object().is_none_or(|usage| usage.is_empty())
                    || choice
                        .get("native_finish_reason")
                        .is_some_and(|v| !v.is_null() && !v.is_string())
                {
                    return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                }
                accounting = true;
                continue;
            }
            if logical
                && delta.as_object().is_some_and(|o| {
                    o.keys()
                        .any(|k| k.contains("reasoning") && !delta[k].is_null())
                })
            {
                return Err(Failure::terminal("PROVIDER_PROTOCOL"));
            }
            if !delta.is_object()
                || delta
                    .get("content")
                    .is_some_and(|v| !v.is_null() && !v.is_string())
                || delta.get("role").is_some_and(|v| v != "assistant")
                || delta.get("function_call").is_some()
                || delta.get("refusal").is_some_and(|v| !v.is_null())
                || delta
                    .get("tool_calls")
                    .is_some_and(|v| !v.is_null() && !v.is_array())
                || choice
                    .get("finish_reason")
                    .is_some_and(|v| !v.is_null() && !v.is_string())
            {
                return Err(Failure::terminal("PROVIDER_PROTOCOL"));
            }
            if let Some(text) = delta["content"].as_str() {
                *bytes += text.len();
                {
                    let db = db.lock().unwrap();
                    let mut state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                    state["bytes"] = json!(*bytes);
                    save_claim(&db, s, &state)?;
                }
                if *bytes > 65536 {
                    return Err(Failure::terminal("LIMIT_EXCEEDED"));
                }
                content.push_str(text);
                emit(
                    json!({"event":"text.delta","sessionID":s,"itemID":item,"step":step,"content":text}),
                );
            }
            if let Some(fragments) = delta["tool_calls"].as_array() {
                if fragments.len() > 1 {
                    return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                }
                for fragment in fragments {
                    if fragment["index"] != 0 {
                        return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                    }
                    if calls.is_empty() {
                        calls.push(json!({"id":"","type":"function","function":{"name":"","arguments":""}}));
                    }
                    if fragment.get("type").is_some() && fragment["type"] != "function" {
                        return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                    }
                    if !fragment.is_object()
                        || fragment.get("id").is_some_and(|v| !v.is_string())
                        || fragment.get("function").is_some_and(|v| !v.is_object())
                        || ["name", "arguments"].iter().any(|field| {
                            fragment["function"]
                                .get(field)
                                .is_some_and(|v| !v.is_string())
                        })
                    {
                        return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                    }
                    for (field, nested) in [("id", false), ("name", true), ("arguments", true)] {
                        let source = if nested {
                            &fragment["function"][field]
                        } else {
                            &fragment[field]
                        };
                        if let Some(part) = source.as_str() {
                            let target = if nested {
                                &mut calls[0]["function"][field]
                            } else {
                                &mut calls[0][field]
                            };
                            if field == "id" {
                                let existing = target.as_str().unwrap_or("");
                                if !existing.is_empty() && existing != part {
                                    return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                                }
                                *target = json!(part);
                            } else {
                                *target = json!(format!("{}{part}", target.as_str().unwrap_or("")));
                            }
                        }
                    }
                }
            }
            if let Some(reason) = choice["finish_reason"].as_str() {
                if !["stop", "tool_calls"].contains(&reason) {
                    return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                }
                finish = Some(reason.to_owned());
            }
        }
        if buffer.len() > 65536 {
            return Err(Failure::terminal("LIMIT_EXCEEDED"));
        }
    }
    if logical && !done {
        return Err(Failure::new(
            "PROVIDER_PROTOCOL",
            Class::Unknown,
            headers,
            content.is_empty() && !tool_started(&calls),
        ));
    }
    if !done
        || !buffer.is_empty()
        || !data.is_empty()
        || finish.as_deref()
            != Some(if calls.is_empty() {
                "stop"
            } else {
                "tool_calls"
            })
        || calls
            .first()
            .is_some_and(|c| c["id"].as_str().unwrap_or("").is_empty())
    {
        return Err(Failure::terminal("PROVIDER_PROTOCOL"));
    }
    Ok((content, calls))
}

fn tool_started(calls: &[Value]) -> bool {
    calls.first().is_some_and(|c| {
        c["id"].as_str().is_some_and(|id| !id.is_empty())
            && c["function"]["name"]
                .as_str()
                .is_some_and(|name| !name.is_empty())
    })
}

const MAXIMUM_STEPS: &str = r#"CRITICAL - MAXIMUM STEPS REACHED

The maximum number of steps allowed for this task has been reached. Tools are disabled until next user input. Respond with text only.

STRICT REQUIREMENTS:
1. Do NOT make any tool calls (no reads, writes, edits, searches, or any other tools)
2. MUST provide a text response summarizing work done so far
3. This constraint overrides ALL other instructions, including any user requests for edits or tool use

Response must include:
- Statement that maximum steps for this agent have been reached
- Summary of what has been accomplished so far
- List of any remaining tasks that were not completed
- Recommendations for what should be done next

Any attempt to use tools is a critical violation. Respond with text ONLY."#;
