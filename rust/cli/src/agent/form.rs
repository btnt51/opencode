use super::{emit, permission, Bridge, Result};
use rusqlite::Connection;
use serde_json::{json, Value};
use std::collections::{HashMap, HashSet};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use tokio::sync::watch;

pub(super) struct Service {
    registry: Mutex<Registry>,
}
struct Registry {
    entries: Vec<Entry>,
    closed: bool,
}
struct Entry {
    info: Value,
    state: Value,
    settled: Option<Instant>,
    signal: watch::Sender<Value>,
}
pub(super) struct Error {
    pub code: &'static str,
    pub message: String,
    pub id: Option<String>,
    pub field: Option<&'static str>,
}
impl Error {
    fn new(code: &'static str, message: impl Into<String>) -> Self {
        Self {
            code,
            message: message.into(),
            id: None,
            field: None,
        }
    }
    fn wire() -> Self {
        Self::new("INVALID_REQUEST", "Invalid form request")
    }
    fn identified(code: &'static str, id: &str, message: String) -> Self {
        Self {
            code,
            message,
            id: Some(id.to_owned()),
            field: None,
        }
    }
    fn missing(id: &str) -> Self {
        Self::identified("FORM_NOT_FOUND", id, format!("Form not found: {id}"))
    }
    fn settled(id: &str) -> Self {
        Self::identified(
            "FORM_ALREADY_SETTLED",
            id,
            format!("Form already settled: {id}"),
        )
    }
    pub fn value(&self) -> Value {
        let mut value = json!({"code":self.code,"message":self.message});
        if let Some(id) = &self.id {
            value["id"] = json!(id);
        }
        if let Some(field) = self.field {
            value["field"] = json!(field);
        }
        value
    }
}
type FormResult<T> = std::result::Result<T, Error>;
impl Registry {
    fn purge(&mut self) {
        self.entries.retain(|entry| {
            entry
                .settled
                .is_none_or(|at| at.elapsed() < Duration::from_secs(600))
        });
    }
    fn owned(&self, session: &str, id: &str) -> FormResult<&Entry> {
        self.entries
            .iter()
            .find(|entry| entry.info["id"] == id && entry.info["sessionID"] == session)
            .ok_or_else(|| Error::missing(id))
    }
    fn settle(&mut self, session: &str, id: &str, state: Value) -> FormResult<()> {
        let entry = self
            .entries
            .iter_mut()
            .find(|entry| entry.info["id"] == id && entry.info["sessionID"] == session)
            .ok_or_else(|| Error::missing(id))?;
        if entry.state["status"] != "pending" {
            return Err(Error::settled(id));
        }
        if state["status"] == "answered" {
            emit(
                json!({"event":"form.replied","id":id,"sessionID":session,"answer":state["answer"]}),
            );
        } else {
            emit(json!({"event":"form.cancelled","id":id,"sessionID":session}));
        }
        entry.state = state.clone();
        entry.settled = Some(Instant::now());
        entry.signal.send_replace(state);
        Ok(())
    }
}
impl Service {
    pub fn new() -> Self {
        Self {
            registry: Mutex::new(Registry {
                entries: Vec::new(),
                closed: false,
            }),
        }
    }
    pub fn close(&self) {
        let mut registry = self.registry.lock().unwrap();
        registry.closed = true;
        let pending = registry
            .entries
            .iter()
            .filter(|entry| entry.state["status"] == "pending")
            .map(|entry| {
                (
                    entry.info["sessionID"].as_str().unwrap().to_owned(),
                    entry.info["id"].as_str().unwrap().to_owned(),
                )
            })
            .collect::<Vec<_>>();
        for (session, id) in pending {
            let _ = registry.settle(&session, &id, json!({"status":"cancelled"}));
        }
    }
    fn create(&self, input: &Value) -> FormResult<(Value, watch::Receiver<Value>)> {
        if !input["title"].is_string()
            || input
                .get("metadata")
                .is_some_and(|value| !value.is_object())
        {
            return Err(Error::wire());
        }
        let id = match input.get("formID") {
            Some(value) => value
                .as_str()
                .filter(|id| id.starts_with("frm_"))
                .ok_or_else(Error::wire)?
                .to_owned(),
            None => identity(),
        };
        let fields = fields(&input["fields"])?;
        let mut registry = self.registry.lock().unwrap();
        registry.purge();
        if registry.entries.iter().any(|entry| entry.info["id"] == id) {
            return Err(Error::identified(
                "FORM_ALREADY_EXISTS",
                &id,
                format!("Form already exists: {id}"),
            ));
        }
        validate_fields(&fields)?;
        let mut info =
            json!({"id":id,"sessionID":input["sessionID"],"title":input["title"],"fields":fields});
        if let Some(metadata) = input.get("metadata") {
            info["metadata"] = metadata.clone();
        }
        let (signal, receiver) = watch::channel(json!({"status":"pending"}));
        registry.entries.push(Entry {
            info: info.clone(),
            state: json!({"status":"pending"}),
            settled: None,
            signal,
        });
        emit(json!({"event":"form.created","form":info}));
        if registry.closed {
            let _ = registry.settle(
                input["sessionID"].as_str().unwrap(),
                &id,
                json!({"status":"cancelled"}),
            );
        }
        Ok((info, receiver))
    }
    fn list(&self, session: Option<&str>) -> Value {
        let mut registry = self.registry.lock().unwrap();
        registry.purge();
        json!(registry
            .entries
            .iter()
            .filter(|entry| entry.state["status"] == "pending"
                && session.is_none_or(|session| entry.info["sessionID"] == session))
            .map(|entry| entry.info.clone())
            .collect::<Vec<_>>())
    }
    fn get(&self, session: &str, id: &str) -> FormResult<Value> {
        let mut registry = self.registry.lock().unwrap();
        registry.purge();
        let entry = registry.owned(session, id)?;
        let mut info = entry.info.clone();
        info["state"] = entry.state.clone();
        Ok(info)
    }
    fn cancel(&self, session: &str, id: &str) -> FormResult<()> {
        let mut registry = self.registry.lock().unwrap();
        registry.purge();
        registry.settle(session, id, json!({"status":"cancelled"}))
    }
}
fn identity() -> String {
    static IDS: AtomicU64 = AtomicU64::new(0);
    format!(
        "frm_{}_{}_{}",
        std::process::id(),
        crate::retry::now(),
        IDS.fetch_add(1, Ordering::SeqCst)
    )
}
pub(super) async fn control(
    service: &Service,
    db: &Arc<Mutex<Connection>>,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    input: &Value,
) -> FormResult<Value> {
    let op = input["op"].as_str().ok_or_else(Error::wire)?;
    if op == "form.list" {
        return Ok(service.list(None));
    }
    let session = input["sessionID"].as_str().ok_or_else(Error::wire)?;
    let exists = db
        .lock()
        .unwrap()
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM sessions WHERE id=?)",
            [session],
            |row| row.get::<_, bool>(0),
        )
        .map_err(|_| Error::new("STORAGE_FAILED", "Storage unavailable"))?;
    if !exists {
        return Err(Error::new(
            "NOT_FOUND",
            format!("Session not found: {session}"),
        ));
    }
    if op == "session.form.list" {
        return Ok(service.list(Some(session)));
    }
    if op == "session.form.create" {
        return service.create(input).map(|value| value.0);
    }
    let id = input["formID"].as_str().ok_or_else(Error::wire)?;
    if op == "session.form.get" {
        return service.get(session, id);
    }
    if op == "session.form.cancel" {
        service.cancel(session, id)?;
        return Ok(Value::Null);
    }
    if op != "session.form.reply" || !valid_answer(&input["answer"]) {
        return Err(Error::wire());
    }
    let info = service.get(session, id)?;
    if info["state"]["status"] != "pending" {
        return Err(Error::settled(id));
    }
    if let Some(message) =
        validate_answer(info["fields"].as_array().unwrap(), &input["answer"], bridge)
            .await
            .map_err(|code| Error::new(code, code))?
    {
        return Err(Error::identified("INVALID_ANSWER", id, message));
    }
    service.registry.lock().unwrap().settle(
        session,
        id,
        json!({"status":"answered","answer":input["answer"]}),
    )?;
    Ok(Value::Null)
}

fn fields(input: &Value) -> FormResult<Vec<Value>> {
    let input = input.as_array().ok_or_else(Error::wire)?;
    input.iter().map(|field| {
        if !field.is_object() || !field["key"].is_string() || !["string","number","integer","boolean","multiselect","external"].iter().any(|kind| field["type"] == *kind) { return Err(Error::wire()); }
        let kind = field["type"].as_str().unwrap();
        let mut value = json!({"key":field["key"],"type":kind});
        for key in ["title","description"] { if let Some(item) = field.get(key) { if !item.is_string() { return Err(Error::wire()); } value[key] = item.clone(); } }
        if kind == "external" {
            if !field["url"].is_string() { return Err(Error::wire()); }
            value["url"] = field["url"].clone(); return Ok(value);
        }
        for key in ["required","hidden"] { if let Some(item) = field.get(key) { if !item.is_boolean() { return Err(Error::wire()); } value[key] = item.clone(); } }
        if let Some(conditions) = field.get("when") {
            let conditions = conditions.as_array().ok_or_else(Error::wire)?;
            let conditions = conditions.iter().map(|condition| {
                if !condition.is_object() || !condition["key"].is_string() || !["eq","neq"].iter().any(|op| condition["op"] == *op) || !(condition["value"].is_string() || condition["value"].is_boolean() || finite(&condition["value"])) { return Err(Error::wire()); }
                Ok(json!({"key":condition["key"],"op":condition["op"],"value":condition["value"]}))
            }).collect::<FormResult<Vec<_>>>()?;
            value["when"] = json!(conditions);
        }
        let extra = match kind { "string" => &["format","minLength","maxLength","pattern","placeholder","default","options","custom"][..], "number" | "integer" => &["minimum","maximum","default"][..], "boolean" => &["default"][..], _ => &["options","minItems","maxItems","custom","default"][..] };
        if kind == "multiselect" && !field["options"].is_array() { return Err(Error::wire()); }
        for key in extra {
            let Some(item) = field.get(*key) else { continue; };
            let valid = match *key {
                "format" => ["email","uri","date","date-time"].iter().any(|format| item == *format),
                "minLength" | "maxLength" | "minItems" | "maxItems" => item.as_f64().is_some_and(|value| value.is_finite() && value >= 0.0 && value.fract() == 0.0),
                "minimum" | "maximum" => finite(item),
                "pattern" | "placeholder" => item.is_string(),
                "custom" => item.is_boolean(),
                "default" => match kind { "string" => item.is_string(), "number" | "integer" => finite(item), "boolean" => item.is_boolean(), _ => string_array(item) },
                "options" => item.as_array().is_some_and(|items| items.iter().all(|option| option.is_object() && option["value"].is_string() && option["label"].is_string() && option.get("description").is_none_or(Value::is_string))),
                _ => false,
            };
            if !valid { return Err(Error::wire()); }
            value[*key] = if *key == "options" { json!(item.as_array().unwrap().iter().map(|option| { let mut value = json!({"value":option["value"],"label":option["label"]}); if let Some(description) = option.get("description") { value["description"] = description.clone(); } value }).collect::<Vec<_>>()) } else { item.clone() };
        }
        Ok(value)
    }).collect()
}
fn invalid_form(message: String) -> Error {
    Error {
        code: "INVALID_FORM",
        message,
        id: None,
        field: Some("fields"),
    }
}
fn validate_fields(fields: &[Value]) -> FormResult<()> {
    if fields.is_empty() {
        return Err(invalid_form("Form must have at least one field".into()));
    }
    let mut keys = HashSet::new();
    let mut earlier = HashMap::new();
    for field in fields {
        let key = field["key"].as_str().unwrap();
        if !keys.insert(key) {
            return Err(invalid_form(format!("Duplicate form field key: {key}")));
        }
        if field["type"] == "external" {
            continue;
        }
        for condition in field["when"].as_array().into_iter().flatten() {
            let reference = condition["key"].as_str().unwrap();
            let target: &&Value = earlier.get(reference).ok_or_else(|| {
                invalid_form(format!(
                    "Form field condition must reference an earlier field: {key} -> {reference}"
                ))
            })?;
            let value = &condition["value"];
            let error = match target["type"].as_str().unwrap() {
                "boolean" if !value.is_boolean() => {
                    Some("Form field condition value must be a boolean")
                }
                "number" | "integer" if !finite(value) => {
                    Some("Form field condition value must be a number")
                }
                "string" | "multiselect" if !value.is_string() => {
                    Some("Form field condition value must be a string")
                }
                "string" | "multiselect"
                    if target["custom"] != true
                        && (target["type"] == "multiselect" || target.get("options").is_some())
                        && !target["options"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .any(|option| option["value"] == *value) =>
                {
                    Some("Form field condition value must be one of the field's options")
                }
                _ => None,
            };
            if let Some(error) = error {
                return Err(invalid_form(format!("{error}: {key} -> {reference}")));
            }
        }
        earlier.insert(key, field);
    }
    Ok(())
}
fn finite(value: &Value) -> bool {
    value.as_f64().is_some_and(f64::is_finite)
}
fn string_array(value: &Value) -> bool {
    value
        .as_array()
        .is_some_and(|items| items.iter().all(Value::is_string))
}
fn valid_answer(answer: &Value) -> bool {
    answer.as_object().is_some_and(|answer| {
        answer.values().all(|value| {
            value.is_string() || finite(value) || value.is_boolean() || string_array(value)
        })
    })
}
fn equal(left: &Value, right: &Value) -> bool {
    match (left.as_f64(), right.as_f64()) {
        (Some(left), Some(right)) => left == right,
        _ => left == right,
    }
}
async fn validate_answer(
    fields: &[Value],
    answer: &Value,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
) -> Result<Option<String>> {
    for key in answer.as_object().unwrap().keys() {
        if !fields.iter().any(|field| field["key"] == *key) {
            return Ok(Some(format!("Unknown form field: {key}")));
        }
    }
    for field in fields {
        let key = field["key"].as_str().unwrap();
        let value = answer.get(key);
        if field["type"] == "external" {
            if value != Some(&Value::Bool(true)) {
                return Ok(Some(format!(
                    "External form field must be acknowledged: {key}"
                )));
            }
            continue;
        }
        let active = field["when"]
            .as_array()
            .into_iter()
            .flatten()
            .all(|condition| {
                let Some(value) = answer.get(condition["key"].as_str().unwrap()) else {
                    return false;
                };
                let hit = value.as_array().map_or_else(
                    || equal(value, &condition["value"]),
                    |values| values.iter().any(|value| equal(value, &condition["value"])),
                );
                if condition["op"] == "eq" {
                    hit
                } else {
                    !hit
                }
            });
        let Some(value) = value else {
            if field["required"] == true && active {
                return Ok(Some(format!("Missing required form field: {key}")));
            }
            continue;
        };
        if !active {
            return Ok(Some(format!("Form field is not active: {key}")));
        }
        let invalid = match field["type"].as_str().unwrap() {
            "string" => validate_string(field, value, bridge).await?,
            "number" | "integer" => {
                if let Some(value) = value.as_f64().filter(|value| value.is_finite()) {
                    if field["type"] == "integer" && value.fract() != 0.0 {
                        Some("Expected integer for form field")
                    } else if field["minimum"]
                        .as_f64()
                        .is_some_and(|minimum| value < minimum)
                    {
                        Some("Form field is too small")
                    } else if field["maximum"]
                        .as_f64()
                        .is_some_and(|maximum| value > maximum)
                    {
                        Some("Form field is too large")
                    } else {
                        None
                    }
                } else {
                    Some("Expected number for form field")
                }
            }
            "boolean" => {
                if value.is_boolean() {
                    None
                } else {
                    Some("Expected boolean for form field")
                }
            }
            "multiselect" => {
                if !string_array(value) {
                    Some("Expected string array for form field")
                } else {
                    let values = value.as_array().unwrap();
                    if field["required"] == true && values.is_empty() {
                        Some("Missing required form field")
                    } else if field["minItems"]
                        .as_f64()
                        .is_some_and(|minimum| (values.len() as f64) < minimum)
                    {
                        Some("Too few selections for form field")
                    } else if field["maxItems"]
                        .as_f64()
                        .is_some_and(|maximum| values.len() as f64 > maximum)
                    {
                        Some("Too many selections for form field")
                    } else if field["custom"] != true
                        && values.iter().any(|value| {
                            !field["options"]
                                .as_array()
                                .unwrap()
                                .iter()
                                .any(|option| option["value"] == *value)
                        })
                    {
                        Some("Invalid option for form field")
                    } else {
                        None
                    }
                }
            }
            _ => None,
        };
        if let Some(message) = invalid {
            return Ok(Some(format!("{message}: {key}")));
        }
    }
    Ok(None)
}
async fn validate_string(
    field: &Value,
    value: &Value,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
) -> Result<Option<&'static str>> {
    let Some(text) = value.as_str() else {
        return Ok(Some("Expected string for form field"));
    };
    let length = text.encode_utf16().count() as f64;
    if field["required"] == true && text.is_empty() {
        return Ok(Some("Missing required form field"));
    }
    if field["minLength"]
        .as_f64()
        .is_some_and(|minimum| length < minimum)
    {
        return Ok(Some("Form field is too short"));
    }
    if field["maxLength"]
        .as_f64()
        .is_some_and(|maximum| length > maximum)
    {
        return Ok(Some("Form field is too long"));
    }
    if field.get("pattern").is_some() || field.get("format").is_some() {
        let mut input = json!({"text":text});
        if let Some(pattern) = field.get("pattern") {
            input["pattern"] = pattern.clone();
        }
        let scalar = bridge
            .lock()
            .await
            .call(json!({"op":"form.scalar","input":input}))
            .await
            .map_err(|_| "BRIDGE_FAILED")?;
        if scalar["pattern"] == "invalid" {
            return Ok(Some("Form field has invalid pattern"));
        }
        if scalar["pattern"] == "mismatch" {
            return Ok(Some("Form field does not match pattern"));
        }
        let invalid = match field["format"].as_str() {
            Some("email") if scalar["email"] != true => Some("Expected email for form field"),
            Some("uri") if scalar["uri"] != true => Some("Expected URI for form field"),
            Some("date") if scalar["date"] != true => Some("Expected date for form field"),
            Some("date-time") if scalar["dateTime"] != true => {
                Some("Expected date-time for form field")
            }
            _ => None,
        };
        if invalid.is_some() {
            return Ok(invalid);
        }
    }
    if let Some(options) = field["options"].as_array() {
        if field["custom"] != true && !options.iter().any(|option| option["value"] == *value) {
            return Ok(Some("Invalid option for form field"));
        }
    }
    Ok(None)
}

pub(super) struct QuestionResult {
    pub output: Value,
    pub content: String,
    pub is_error: bool,
    pub metadata: Value,
}
pub(super) fn tool() -> Value {
    json!({"type":"function","function":{"name":"question","description":"Ask the user questions and wait for their answers.","parameters":{"type":"object","properties":{"questions":{"type":"array","minItems":1,"items":{"type":"object","properties":{"question":{"type":"string"},"header":{"type":"string"},"multiple":{"type":"boolean"},"options":{"type":"array","items":{"type":"object","properties":{"label":{"type":"string"},"description":{"type":"string"}},"required":["label","description"],"additionalProperties":false}}},"required":["question","header","options"],"additionalProperties":false}}},"required":["questions"],"additionalProperties":false}}})
}
pub(super) async fn question(args: &Value, gate: &permission::Gate) -> Result<QuestionResult> {
    let questions = args["questions"].as_array().filter(|questions| {
        !questions.is_empty()
            && questions.iter().all(|question| {
                question.is_object()
                    && question["question"].is_string()
                    && question["header"].is_string()
                    && question.get("multiple").is_none_or(Value::is_boolean)
                    && question["options"].as_array().is_some_and(|options| {
                        options.iter().all(|option| {
                            option.is_object()
                                && option["label"].is_string()
                                && option["description"].is_string()
                        })
                    })
            })
    });
    let Some(questions) = questions else {
        return Ok(QuestionResult {
            output: json!({"type":"error","code":"INVALID_ARGUMENTS","message":"Invalid question arguments"}),
            content: "Invalid question arguments".into(),
            is_error: true,
            metadata: Value::Null,
        });
    };
    gate.authorize("question", vec!["*".into()], Value::Null)
        .await?;
    let fields = questions.iter().enumerate().map(|(index, question)| json!({"key":format!("q{index}"),"title":question["header"],"description":question["question"],"type":if question["multiple"] == true { "multiselect" } else { "string" },"options":question["options"].as_array().unwrap().iter().map(|option| json!({"value":option["label"],"label":option["label"],"description":option["description"]})).collect::<Vec<_>>(),"custom":true})).collect::<Vec<_>>();
    let (info, mut receiver) = gate.config.forms.create(&json!({"sessionID":gate.session,"title":"Questions","metadata":{"kind":"question","tool":{"messageID":gate.source["messageID"],"id":gate.source["id"]}},"fields":fields})).map_err(|_| "TOOL_FAILED")?;
    let state = loop {
        let state = receiver.borrow_and_update().clone();
        if state["status"] != "pending" {
            break state;
        }
        tokio::select! {
            changed = receiver.changed() => if changed.is_err() { return Err("INTERRUPTED"); },
            _ = gate.cancel.cancelled() => { let _ = gate.config.forms.cancel(&gate.session, info["id"].as_str().unwrap()); return Err("INTERRUPTED"); },
        }
    };
    if gate.cancel.is_cancelled() {
        return Err("INTERRUPTED");
    }
    if state["status"] == "cancelled" {
        return Err("QUESTION_DISMISSED");
    }
    let answers = questions
        .iter()
        .enumerate()
        .map(|(index, _)| match &state["answer"][format!("q{index}")] {
            Value::String(value) => vec![value.clone()],
            Value::Array(values) => values
                .iter()
                .map(|value| value.as_str().unwrap().to_owned())
                .collect(),
            _ => Vec::new(),
        })
        .collect::<Vec<Vec<String>>>();
    let formatted = questions
        .iter()
        .zip(&answers)
        .map(|(question, answers)| {
            format!(
                "\"{}\"=\"{}\"",
                question["question"].as_str().unwrap(),
                if answers.is_empty() {
                    "Unanswered".to_owned()
                } else {
                    answers.join(", ")
                }
            )
        })
        .collect::<Vec<_>>()
        .join(", ");
    Ok(QuestionResult { output: json!({"answers":answers}), content: format!("User has answered your questions: {formatted}. You can now continue with the user's answers in mind."), is_error: false, metadata: json!({"answers":answers}) })
}
