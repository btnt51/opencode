use super::{emit, Config, Result};
use opencode_rust::session_execution::CancelSignal;
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
use std::path::Path;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use tokio::sync::watch;

pub(super) struct Profile {
    pub project: String,
    pub rules: Value,
    pending: Mutex<Vec<Pending>>,
    closed: AtomicBool,
}
struct Pending {
    request: Value,
    signal: watch::Sender<Option<std::result::Result<(), Failure>>>,
}
#[derive(Clone)]
pub(super) struct Failure {
    pub code: &'static str,
    pub feedback: Option<String>,
}
impl From<&'static str> for Failure {
    fn from(code: &'static str) -> Self {
        Self {
            code,
            feedback: None,
        }
    }
}
pub(super) struct Gate {
    pub config: Arc<Config>,
    pub db: Arc<Mutex<Connection>>,
    pub session: String,
    pub source: Value,
    pub cancel: CancelSignal,
}
impl Profile {
    pub fn load(path: &str) -> Result<Self> {
        if !Path::new(path).is_absolute() {
            return Err("INVALID_ARGUMENTS");
        }
        let value: Value =
            serde_json::from_slice(&std::fs::read(path).map_err(|_| "INVALID_ARGUMENTS")?)
                .map_err(|_| "INVALID_ARGUMENTS")?;
        if value.as_object().is_none_or(|object| object.len() != 2)
            || value["projectID"].as_str().is_none_or(str::is_empty)
            || !valid_rules(&value["agentRules"])
        {
            return Err("INVALID_ARGUMENTS");
        }
        Ok(Self {
            project: value["projectID"].as_str().unwrap().to_owned(),
            rules: value["agentRules"].clone(),
            pending: Mutex::new(Vec::new()),
            closed: AtomicBool::new(false),
        })
    }
    pub fn close(&self) {
        self.closed.store(true, Ordering::SeqCst);
        for pending in self.pending.lock().unwrap().drain(..) {
            resolve(pending, "reject", "PERMISSION_DECLINED", None);
        }
    }
}
pub(super) fn initialize(db: &Connection) -> Result<()> {
    db.execute_batch("CREATE TABLE IF NOT EXISTS session_permission(session TEXT PRIMARY KEY,rules TEXT NOT NULL); CREATE TABLE IF NOT EXISTS permission_saved(id TEXT PRIMARY KEY,project TEXT NOT NULL,action TEXT NOT NULL,resource TEXT NOT NULL,created INTEGER NOT NULL,updated INTEGER NOT NULL,UNIQUE(project,action,resource));").map_err(|_| "STORAGE_FAILED")
}
pub(super) fn valid_rules(value: &Value) -> bool {
    value.as_array().is_some_and(|rules| {
        rules.iter().all(|rule| {
            rule.is_object()
                && rule["action"].is_string()
                && rule["resource"].is_string()
                && ["ask", "allow", "deny"]
                    .iter()
                    .any(|effect| rule["effect"] == *effect)
        })
    })
}
fn identity() -> String {
    static IDS: AtomicU64 = AtomicU64::new(0);
    format!(
        "per_{}_{}_{}",
        std::process::id(),
        crate::retry::now(),
        IDS.fetch_add(1, Ordering::SeqCst)
    )
}
fn matches(input: &str, pattern: &str) -> bool {
    let normalized = input.replace('\\', "/");
    let pattern = pattern.replace('\\', "/");
    let mut escaped = pattern
        .chars()
        .map(|value| match value {
            '*' => ".*".to_owned(),
            '?' => ".".to_owned(),
            _ => regex::escape(&value.to_string()),
        })
        .collect::<String>();
    if escaped.ends_with(" .*") {
        escaped.truncate(escaped.len() - 3);
        escaped.push_str("( .*)?");
    }
    regex::Regex::new(&format!("(?s)^{escaped}$"))
        .is_ok_and(|pattern| pattern.is_match(&normalized))
}
fn evaluate(action: &str, resource: &str, rules: &[Value]) -> &'static str {
    rules
        .iter()
        .rev()
        .find(|rule| {
            matches(action, rule["action"].as_str().unwrap())
                && matches(resource, rule["resource"].as_str().unwrap())
        })
        .map_or("ask", |rule| match rule["effect"].as_str().unwrap() {
            "allow" => "allow",
            "deny" => "deny",
            _ => "ask",
        })
}
fn configured(profile: &Profile, db: &Connection, session_id: &str) -> Result<Vec<Value>> {
    let mut rules = profile.rules.as_array().unwrap().clone();
    let session: Option<String> = db
        .query_row(
            "SELECT rules FROM session_permission WHERE session=?",
            [session_id],
            |row| row.get(0),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    if let Some(session) = session {
        rules.extend(
            serde_json::from_str::<Value>(&session)
                .map_err(|_| "STORAGE_FAILED")?
                .as_array()
                .ok_or("STORAGE_FAILED")?
                .iter()
                .cloned(),
        );
    }
    Ok(rules)
}
pub(super) fn explicitly_allowed(config: &Config, action: &str, resources: &[String]) -> bool {
    config.permission.as_ref().is_some_and(|profile| {
        resources.iter().all(|resource| {
            evaluate(action, resource, profile.rules.as_array().unwrap()) == "allow"
        })
    })
}
pub(super) fn available_resource(
    config: &Config,
    db: &Connection,
    session: &str,
    action: &str,
    resource: &str,
) -> Result<bool> {
    let Some(profile) = &config.permission else {
        return Ok(true);
    };
    Ok(evaluate(action, resource, &configured(profile, db, session)?) != "deny")
}
pub(super) fn available(
    config: &Config,
    db: &Connection,
    session: &str,
    action: &str,
) -> Result<bool> {
    let Some(profile) = &config.permission else {
        return Ok(true);
    };
    let rules = configured(profile, db, session)?;
    Ok(!rules
        .iter()
        .rev()
        .find(|rule| matches(action, rule["action"].as_str().unwrap()))
        .is_some_and(|rule| rule["resource"] == "*" && rule["effect"] == "deny"))
}
fn effect(profile: &Profile, db: &Connection, request: &Value) -> Result<&'static str> {
    let mut rules = configured(profile, db, request["sessionID"].as_str().unwrap())?;
    let action = request["action"].as_str().unwrap();
    let resources = request["resources"].as_array().unwrap();
    if resources
        .iter()
        .any(|resource| evaluate(action, resource.as_str().unwrap(), &rules) == "deny")
    {
        return Ok("deny");
    }
    let saved = saved(db, &profile.project)?;
    rules.extend(saved.into_iter().map(
        |saved| json!({"action":saved["action"],"resource":saved["resource"],"effect":"allow"}),
    ));
    Ok(
        if resources
            .iter()
            .any(|resource| evaluate(action, resource.as_str().unwrap(), &rules) == "ask")
        {
            "ask"
        } else {
            "allow"
        },
    )
}
fn valid_request(request: &Value) -> bool {
    request["action"].is_string()
        && request["resources"]
            .as_array()
            .is_some_and(|items| items.iter().all(Value::is_string))
        && request.get("save").is_none_or(|value| {
            value
                .as_array()
                .is_some_and(|items| items.iter().all(Value::is_string))
        })
        && request.get("metadata").is_none_or(Value::is_object)
        && request.get("message").is_none_or(Value::is_string)
        && request.get("source").is_none_or(|source| {
            source.is_object()
                && source["type"] == "tool"
                && source["messageID"].is_string()
                && source["id"].is_string()
        })
}
fn request(input: &Value) -> Value {
    let mut request = json!({"id":identity(),"sessionID":input["sessionID"],"action":input["action"],"resources":input["resources"]});
    for key in ["save", "metadata", "source", "message"] {
        if let Some(value) = input.get(key) {
            request[key] = value.clone();
        }
    }
    request
}
impl Gate {
    pub fn resource(&self, path: &Path) -> Result<String> {
        let root = super::write::normalize(Path::new(&self.config.directory));
        match path.strip_prefix(root) {
            Ok(path) => Ok(path.to_string_lossy().into_owned()),
            Err(_) if self.config.permission.is_none() => Ok(path.to_string_lossy().into_owned()),
            Err(_) => Err("PERMISSION_DENIED"),
        }
    }
    pub async fn authorize(
        &self,
        action: &str,
        resources: Vec<String>,
        metadata: Value,
    ) -> Result<()> {
        self.authorize_with_save(
            action,
            resources,
            metadata,
            if action == "question" {
                None
            } else {
                Some(vec!["*".into()])
            },
        )
        .await
    }
    pub async fn authorize_with_save(
        &self,
        action: &str,
        resources: Vec<String>,
        metadata: Value,
        save: Option<Vec<String>>,
    ) -> Result<()> {
        self.authorize_with_feedback(action, resources, metadata, save)
            .await
            .map_err(|error| error.code)
    }
    pub async fn authorize_with_feedback(
        &self,
        action: &str,
        resources: Vec<String>,
        metadata: Value,
        save: Option<Vec<String>>,
    ) -> std::result::Result<(), Failure> {
        let Some(profile) = &self.config.permission else {
            return Ok(());
        };
        if profile.closed.load(Ordering::SeqCst) {
            return Err("PERMISSION_DECLINED".into());
        }
        if self.cancel.is_cancelled() {
            return Err("INTERRUPTED".into());
        }
        let mut input = json!({"sessionID":self.session,"action":action,"resources":resources,"source":self.source});
        if let Some(save) = save {
            input["save"] = json!(save);
        }
        if metadata.is_object() {
            input["metadata"] = metadata;
        }
        let request = request(&input);
        let decision = effect(profile, &self.db.lock().unwrap(), &request)?;
        if decision == "deny" {
            return Err("PERMISSION_DENIED".into());
        }
        if decision == "allow" {
            return Ok(());
        }
        let (signal, mut receiver) = watch::channel(None);
        profile.pending.lock().unwrap().push(Pending {
            request: request.clone(),
            signal,
        });
        let mut event = request.clone();
        event["event"] = json!("permission.asked");
        emit(event);
        let result = loop {
            if let Some(result) = receiver.borrow_and_update().clone() {
                break result;
            }
            tokio::select! {
                changed = receiver.changed() => if changed.is_err() { break Err("INTERRUPTED".into()); },
                _ = self.cancel.cancelled() => break Err("INTERRUPTED".into()),
            }
        };
        profile
            .pending
            .lock()
            .unwrap()
            .retain(|item| item.request["id"] != request["id"]);
        result
    }
}
fn saved(db: &Connection, project: &str) -> Result<Vec<Value>> {
    let mut statement = db.prepare("SELECT id,action,resource,created,updated FROM permission_saved WHERE project=? ORDER BY rowid").map_err(|_| "STORAGE_FAILED")?;
    let rows = statement.query_map([project], |row| Ok(json!({"id":row.get::<_,String>(0)?,"projectID":project,"action":row.get::<_,String>(1)?,"resource":row.get::<_,String>(2)?,"time":{"created":row.get::<_,u64>(3)?,"updated":row.get::<_,u64>(4)?}}))).map_err(|_| "STORAGE_FAILED")?;
    rows.collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| "STORAGE_FAILED")
}
fn resolve(item: Pending, reply: &str, code: &'static str, feedback: Option<String>) {
    emit(
        json!({"event":"permission.replied","sessionID":item.request["sessionID"],"requestID":item.request["id"],"reply":reply}),
    );
    item.signal.send_replace(Some(if code == "allow" {
        Ok(())
    } else {
        Err(Failure { code, feedback })
    }));
}
pub(super) fn control(config: &Config, db: &Connection, input: &Value) -> Result<Value> {
    let op = input["op"].as_str().ok_or("INVALID_REQUEST")?;
    let Some(profile) = &config.permission else {
        return if ["permission.request.list", "session.permission.list"].contains(&op) {
            Ok(json!([]))
        } else {
            Err("PERMISSION_DISABLED")
        };
    };
    if op == "permission.saved.list" {
        let project = match input.get("projectID") {
            Some(value) => value.as_str().ok_or("INVALID_REQUEST")?,
            None => &profile.project,
        };
        return Ok(json!(saved(db, project)?));
    }
    if op == "permission.saved.remove" {
        let id = input["savedID"].as_str().ok_or("INVALID_REQUEST")?;
        db.execute("DELETE FROM permission_saved WHERE id=?", [id])
            .map_err(|_| "STORAGE_FAILED")?;
        return Ok(Value::Null);
    }
    if op == "permission.request.list" {
        return Ok(json!(profile
            .pending
            .lock()
            .unwrap()
            .iter()
            .map(|item| item.request.clone())
            .collect::<Vec<_>>()));
    }
    let session = input["sessionID"].as_str().ok_or("INVALID_REQUEST")?;
    if ["session.permission.list", "session.permission.create"].contains(&op)
        && !db
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
                [session],
                |row| row.get::<_, bool>(0),
            )
            .map_err(|_| "STORAGE_FAILED")?
    {
        return Err("NOT_FOUND");
    }
    if op == "session.permission.create" {
        if !valid_request(input) {
            return Err("INVALID_REQUEST");
        }
        let request = request(input);
        let decision = effect(profile, db, &request)?;
        if decision == "ask" {
            profile.pending.lock().unwrap().push(Pending {
                request: request.clone(),
                signal: watch::channel(None).0,
            });
            let mut event = request.clone();
            event["event"] = json!("permission.asked");
            emit(event);
        }
        return Ok(json!({"id":request["id"],"effect":decision}));
    }
    let mut pending = profile.pending.lock().unwrap();
    if op == "session.permission.list" {
        return Ok(json!(pending
            .iter()
            .filter(|item| item.request["sessionID"] == session)
            .map(|item| item.request.clone())
            .collect::<Vec<_>>()));
    }
    let id = input["requestID"].as_str().ok_or("INVALID_REQUEST")?;
    let index = pending
        .iter()
        .position(|item| item.request["id"] == id && item.request["sessionID"] == session)
        .ok_or("PERMISSION_NOT_FOUND")?;
    if op == "session.permission.get" {
        return Ok(pending[index].request.clone());
    }
    if op != "session.permission.reply"
        || !["once", "always", "reject"]
            .iter()
            .any(|decision| input["decision"] == *decision)
        || input.get("message").is_some_and(|value| !value.is_string())
    {
        return Err("INVALID_REQUEST");
    }
    let reply = input["decision"].as_str().unwrap();
    if reply == "always" {
        if let Some(resources) = pending[index].request["save"].as_array() {
            db.execute_batch("SAVEPOINT permission_save;")
                .map_err(|_| "STORAGE_FAILED")?;
            let stored = (|| {
                for resource in resources {
                    let time = crate::retry::now();
                    db.execute("INSERT INTO permission_saved VALUES (?,?,?,?,?,?) ON CONFLICT(project,action,resource) DO UPDATE SET updated=excluded.updated", params![identity(),profile.project,pending[index].request["action"].as_str().unwrap(),resource.as_str().unwrap(),time,time]).map_err(|_| "STORAGE_FAILED")?;
                }
                db.execute_batch("RELEASE permission_save;")
                    .map_err(|_| "STORAGE_FAILED")
            })();
            if stored.is_err() {
                let _ = db.execute_batch("ROLLBACK TO permission_save; RELEASE permission_save;");
            }
            stored?;
        }
    }
    let item = pending.remove(index);
    let outcome = if reply == "reject" {
        if input["message"]
            .as_str()
            .is_some_and(|message| !message.is_empty())
        {
            "PERMISSION_CORRECTED"
        } else {
            "PERMISSION_DECLINED"
        }
    } else {
        "allow"
    };
    resolve(
        item,
        reply,
        outcome,
        (outcome == "PERMISSION_CORRECTED").then(|| input["message"].as_str().unwrap().to_owned()),
    );
    if reply == "reject" {
        let mut index = 0;
        while index < pending.len() {
            if pending[index].request["sessionID"] == session {
                resolve(pending.remove(index), "reject", "PERMISSION_DECLINED", None);
            } else {
                index += 1;
            }
        }
    }
    if reply == "always" {
        let mut index = 0;
        while index < pending.len() {
            if effect(profile, db, &pending[index].request)? == "allow" {
                resolve(pending.remove(index), "always", "allow", None);
            } else {
                index += 1;
            }
        }
    }
    Ok(Value::Null)
}
