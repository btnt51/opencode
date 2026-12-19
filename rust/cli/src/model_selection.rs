//! Rust-owned catalog selection and the transport identity behind a public model ref.
use crate::serve::tui_config;
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
type Result<T> = std::result::Result<T, &'static str>;

pub(crate) struct Catalog {
    models: Vec<Value>,
    entries: Vec<Value>,
    agents: Vec<Value>,
    default_agent: String,
    preferred: Option<Value>,
}
impl Catalog {
    pub(crate) fn load(directory: &str) -> Self {
        let config = tui_config::Config::load(directory);
        Self::new(&config.entries, &config.models)
    }
    pub(crate) fn load_base(directory: &str) -> Self {
        let config = tui_config::Config::load_base(directory);
        Self::new(&config.entries, &config.models)
    }
    pub(crate) fn new(entries: &[Value], models: &[Value]) -> Self {
        let mut agents = serde_json::Map::new();
        let mut default_agent = None;
        let mut preferred = None;
        for entry in entries {
            if entry["type"] != "document" {
                continue;
            }
            let info = &entry["info"];
            if let Some(value) = info["default_agent"].as_str() {
                default_agent = Some(value.to_owned());
            }
            if let Some(value) = info.get("model") {
                preferred = reference(value);
            }
            if let Some(items) = info["agents"].as_object() {
                for (id, value) in items {
                    let target = agents.entry(id.clone()).or_insert_with(|| json!({}));
                    if let (Some(target), Some(value)) = (target.as_object_mut(), value.as_object())
                    {
                        target.extend(value.clone());
                    }
                }
            }
        }
        let agents = agents
            .into_iter()
            .filter(|(_, definition)| definition["disabled"] != true)
            .map(|(id, mut definition)| {
                definition["id"] = json!(id);
                definition["name"] = json!(id);
                if let Some(model) = definition.get("model").and_then(reference) {
                    definition["model"] = model;
                }
                definition
            })
            .collect::<Vec<_>>();
        let default_agent = default_agent.unwrap_or_else(|| {
            agents
                .first()
                .and_then(|agent| agent["id"].as_str())
                .unwrap_or("rust")
                .to_owned()
        });
        Self {
            models: models.to_vec(),
            entries: entries.to_vec(),
            agents,
            default_agent,
            preferred,
        }
    }
    pub(crate) fn configured(&self) -> bool {
        !self.models.is_empty()
    }
    pub(crate) fn agents(&self) -> &[Value] {
        &self.agents
    }
    pub(crate) fn default_agent(&self) -> &str {
        &self.default_agent
    }
    pub(crate) fn valid_agent(&self, agent: &str) -> bool {
        if self.agents.is_empty() {
            agent == "rust"
        } else {
            self.agents.iter().any(|entry| entry["id"] == agent)
        }
    }
    pub(crate) fn find(&self, model: &Value) -> Option<&Value> {
        self.models
            .iter()
            .find(|entry| entry["id"] == model["id"] && entry["providerID"] == model["providerID"])
    }
    pub(crate) fn default_model(&self) -> Option<&Value> {
        self.preferred
            .as_ref()
            .and_then(|model| self.find(model))
            .or_else(|| self.models.first())
    }
    pub(crate) fn select(&self, agent: &str, model: Option<&Value>) -> Result<Option<Selected>> {
        if !self.configured() {
            return Ok(None);
        }
        let preferred = self
            .agents
            .iter()
            .find(|entry| entry["id"] == agent)
            .and_then(|entry| entry.get("model"))
            .filter(|model| self.find(model).is_some());
        if let Some(model) = model.filter(|model| self.find(model).is_none()) {
            return Ok(Some(Selected {
                public: model.clone(),
                info: Value::Null,
                agent: agent.to_owned(),
                system: None,
                key: None,
            }));
        }
        let info = match model {
            Some(model) => self.find(model).ok_or("PROVIDER_DISABLED")?,
            None => preferred
                .and_then(|model| self.find(model))
                .or_else(|| self.default_model())
                .ok_or("PROVIDER_DISABLED")?,
        };
        let mut public = json!({"id":info["id"],"providerID":info["providerID"]});
        if let Some(variant) = model.or(preferred).and_then(|model| model.get("variant")) {
            public["variant"] = variant.clone();
        }
        let agent_info = self.agents.iter().find(|entry| entry["id"] == agent);
        Ok(Some(Selected {
            public,
            info: info.clone(),
            agent: agent.to_owned(),
            system: agent_info
                .and_then(|agent| agent["system"].as_str())
                .map(str::to_owned),
            key: self.bound_key(info),
        }))
    }
    // Credentials remain bound to the endpoint at the document that supplied them.
    // A later endpoint override cannot inherit a key for another recipient.
    fn bound_key(&self, model: &Value) -> Option<String> {
        let effective = model["settings"]["apiKey"].as_str()?;
        let provider = model["providerID"].as_str()?;
        let alias = model["id"].as_str()?;
        let mut provider_url = None;
        let mut model_url = None;
        let mut provider_key = None;
        let mut model_key = None;
        for entry in &self.entries {
            let definition = &entry["info"]["providers"][provider];
            if let Some(url) = definition["settings"]["baseURL"].as_str() {
                provider_url = Some(url.to_owned());
            }
            if let Some(key) = definition["settings"]["apiKey"].as_str() {
                provider_key = Some((key.to_owned(), provider_url.clone()));
            }
            let definition = &definition["models"][alias];
            if let Some(url) = definition["settings"]["baseURL"].as_str() {
                model_url = Some(url.to_owned());
            }
            if let Some(key) = definition["settings"]["apiKey"].as_str() {
                model_key = Some((
                    key.to_owned(),
                    model_url.clone().or_else(|| provider_url.clone()),
                ));
            }
        }
        let (key, endpoint) = model_key.or(provider_key)?;
        let source = reqwest::Url::parse(endpoint.as_deref()?).ok()?;
        let target = reqwest::Url::parse(model["settings"]["baseURL"].as_str()?).ok()?;
        (source.origin() == target.origin() && !key.is_empty() && key == effective).then_some(key)
    }
}
fn reference(value: &Value) -> Option<Value> {
    if let Some(value) = value.as_str() {
        let (provider, id) = value.split_once('/')?;
        return Some(json!({"id":id,"providerID":provider}));
    }
    (value["id"].is_string() && value["providerID"].is_string()).then(|| value.clone())
}
pub(crate) fn explicit(value: &Value) -> Result<Value> {
    let mut value = reference(value).ok_or("INVALID_REQUEST")?;
    if value.get("variant").is_none() {
        value["variant"] = json!("default");
    }
    Ok(value)
}
pub(crate) struct Selected {
    pub public: Value,
    pub info: Value,
    pub agent: String,
    system: Option<String>,
    key: Option<String>,
}
pub(crate) fn initialize(db: &Connection) -> Result<()> {
    db.execute_batch("CREATE TABLE IF NOT EXISTS session_model_selection(session TEXT PRIMARY KEY,agent TEXT NOT NULL,model TEXT);").map_err(|_| "STORAGE_FAILED")
}
pub(crate) fn create(
    db: &Connection,
    catalog: &Catalog,
    session: &str,
    agent: Option<&str>,
    model: Option<&Value>,
) -> Result<()> {
    let agent = agent.unwrap_or(catalog.default_agent());
    if !catalog.valid_agent(agent) {
        return Err("INVALID_REQUEST");
    }
    let model = model.map(explicit).transpose()?;
    catalog.select(agent, model.as_ref())?;
    db.execute(
        "INSERT INTO session_model_selection VALUES (?,?,?)",
        params![session, agent, model.map(|model| model.to_string())],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}
pub(crate) fn resolve(
    db: &Connection,
    catalog: &Catalog,
    session: &str,
) -> Result<Option<Selected>> {
    if !catalog.configured() {
        return Ok(None);
    }
    let saved: Option<(String, Option<String>)> = db
        .query_row(
            "SELECT agent,model FROM session_model_selection WHERE session=?",
            [session],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .optional()
        .map_err(|_| "STORAGE_FAILED")?;
    let Some((agent, model)) = saved else {
        return Ok(None);
    };
    let model: Option<Value> = model
        .map(|model| serde_json::from_str(&model).map_err(|_| "STORAGE_FAILED"))
        .transpose()?;
    catalog.select(&agent, model.as_ref())
}
pub(crate) fn switch(
    db: &Connection,
    catalog: &Catalog,
    session: &str,
    model: &Value,
) -> Result<(Value, Value)> {
    let previous = resolve(db, catalog, session)?
        .ok_or("INVALID_REQUEST")?
        .public;
    let agent: String = db
        .query_row(
            "SELECT agent FROM session_model_selection WHERE session=?",
            [session],
            |row| row.get(0),
        )
        .map_err(|_| "STORAGE_FAILED")?;
    let model = explicit(model)?;
    catalog.select(&agent, Some(&model))?;
    db.execute(
        "UPDATE session_model_selection SET model=? WHERE session=?",
        params![model.to_string(), session],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    Ok((previous, model))
}
pub(crate) fn prepare(selected: &Selected, input: &mut Value) -> Result<()> {
    prepare_context(selected, input, false)
}
pub(crate) fn prepare_stateless(selected: &Selected, input: &mut Value) -> Result<()> {
    prepare_context(selected, input, true)
}
fn prepare_context(selected: &Selected, input: &mut Value, stateless: bool) -> Result<()> {
    if selected.info["enabled"] == false || selected.info["disabled"] == true {
        return Err("PROVIDER_DISABLED");
    }
    let url = selected.info["settings"]["baseURL"]
        .as_str()
        .ok_or("PROVIDER_DISABLED")?;
    let parsed = reqwest::Url::parse(url).map_err(|_| "PROVIDER_DISABLED")?;
    if !matches!(parsed.scheme(), "http" | "https")
        || !parsed.username().is_empty()
        || parsed.password().is_some()
    {
        return Err("PROVIDER_DISABLED");
    }
    let route = match selected.info["package"].as_str() {
        Some(
            "@opencode/ai/providers/openai-compatible/responses"
            | "@opencode/ai/providers/openai-compatible-responses",
        ) if stateless => "openai-compatible-responses",
        Some("@opencode/ai/providers/xai") if stateless => "xai-responses",
        Some("@opencode/ai/providers/meta/messages") if stateless => "meta-messages",
        Some("@opencode/ai/providers/meta" | "@opencode/ai/providers/meta/responses")
            if stateless =>
        {
            "meta-responses"
        }
        Some("@opencode/ai/providers/zai-coding-plan/messages") if stateless => {
            "zai-coding-messages"
        }
        Some("@opencode/ai/providers/alibaba/messages") if stateless => "alibaba-messages",
        Some("@opencode/ai/providers/anthropic") if stateless => "anthropic-messages",
        Some("@opencode/ai/providers/openrouter") if stateless => "openrouter",
        Some("@opencode/ai/providers/mistral") if stateless => "mistral-chat",
        Some("@opencode/ai/providers/zai" | "@opencode/ai/providers/zai/chat") if stateless => {
            "zai-chat"
        }
        Some(
            "@opencode/ai/providers/zai-coding-plan"
            | "@opencode/ai/providers/zai-coding-plan/chat",
        ) if stateless => "zai-coding-chat",
        Some("@opencode/ai/providers/alibaba/chat") if stateless => "alibaba-chat",
        Some("@opencode/ai/providers/groq") if stateless => "groq-chat",
        Some("@opencode/ai/providers/minimax/chat") if stateless => "minimax-chat",
        Some("@opencode/ai/providers/moonshot" | "@opencode/ai/providers/moonshot/chat")
            if stateless =>
        {
            "moonshot-chat"
        }
        Some(
            "@opencode/ai/providers/openai-compatible"
            | "@opencode/ai/providers/openai/chat"
            | "@ai-sdk/openai-compatible",
        ) => "openai-chat",
        Some(
            "@opencode/ai/providers/openai"
            | "@opencode/ai/providers/openai/responses"
            | "@ai-sdk/openai",
        ) => "openai-responses",
        _ => return Err("PROVIDER_DISABLED"),
    };
    input["route"] = json!(route);
    input["baseURL"] = json!(url);
    input["event"]["model"] =
        json!({"id":selected.info["modelID"],"providerID":selected.public["providerID"]});
    input["event"]["agent"] = json!(selected.agent);
    if let Some(system) = &selected.system {
        input["event"]["system"]
            .as_array_mut()
            .ok_or("PROVIDER_PROTOCOL")?
            .push(json!({"type":"text","text":system}));
    }
    if let Some(headers) = selected.info["headers"].as_object() {
        input["headers"]
            .as_object_mut()
            .ok_or("PROVIDER_PROTOCOL")?
            .extend(headers.clone());
    }
    if let Some(key) = &selected.key {
        input["headers"]["authorization"] = json!(format!("Bearer {key}"));
    }
    Ok(())
}
