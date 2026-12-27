#[allow(dead_code)]
#[path = "session_storage.rs"]
mod session_storage;
use instruction_json::Json;
use opencode_rust::session_compaction;
pub(super) use session_storage::instruction_json;
use session_storage::{append_json, event_log, projection, raw_messages};
#[path = "agent/client_mcp.rs"]
mod client_mcp;
#[path = "instructions.rs"]
mod instructions;
#[path = "mcp.rs"]
mod mcp;
#[path = "agent/mcp_auth.rs"]
mod mcp_auth;
#[path = "agent/session_transitions.rs"]
mod session_transitions;
use super::retry::{self, Class, Failure};
use reqwest::{Client, Url};
use rusqlite::{params, Connection};
use serde_json::{json, Value};
use std::ffi::OsString;
use std::io::{self, BufRead, BufReader, Write};
use std::path::Path;
use std::process::{Child, Command, ExitCode, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use tokio::sync::mpsc;

pub(super) type Result<T> = std::result::Result<T, &'static str>;

pub(super) fn discovery_access(
    args: &[OsString],
    directory: &str,
) -> Result<impl Fn(&Path) -> bool + Send + Sync + 'static> {
    let profile = args
        .chunks_exact(2)
        .find(|pair| pair[0] == "--filesystem-policy")
        .map(|pair| {
            filesystem_policy::Profile::load(
                pair[1].to_str().ok_or("INVALID_ARGUMENTS")?,
                directory,
            )
        })
        .transpose()?;
    Ok(move |path: &Path| profile.as_ref().is_none_or(|profile| profile.permits(path)))
}

pub(super) fn worktree_project(directory: &str) -> Result<Value> {
    let canonical = Path::new(directory)
        .canonicalize()
        .map_err(|_| "INVALID_REQUEST")?;
    let Some(root) = canonical
        .ancestors()
        .find(|path| path.join(".git").exists())
    else {
        return Ok(json!({"id":"prj_rust","directory":directory,"canonical":directory}));
    };
    let root = root.to_str().ok_or("INVALID_REQUEST")?;
    let placement = session_storage::control::destination(root, root, &[root.to_owned()])?;
    Ok(json!({"id":placement["projectID"],"directory":root,"canonical":root}))
}

struct Config {
    catalog: crate::model_selection::Catalog,
    base_catalog: crate::model_selection::Catalog,
    provider_disabled: bool,
    mcp_policy: Option<mcp::Policy>,
    mcp_auth: Arc<mcp_auth::Registry>,
    model_route: Option<String>,
    model_transport_ws: bool,
    model_host: Arc<logical::ModelHost>,
    attached_mcp: Arc<Mutex<std::collections::HashMap<String, Vec<Value>>>>,
    client_mcp: Arc<client_mcp::Client>,
    locations: std::collections::HashMap<String, Arc<Config>>,
    transport: bool,
    tui_compat: bool,
    db: String,
    directory: String,
    read_policy: Option<read::Policy>,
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
    search_binary: Option<String>,
    formatter: Option<formatter::Profile>,
    filesystem_policy: Option<filesystem_policy::Profile>,
    shell_network_policy: Option<shell_network::Profile>,
    permission: Option<permission::Profile>,
    forms: form::Service,
    managed: bool,
    recovery_max: u64,
    logical: bool,
    snapshots: bool,
    plugins: Value,
    plugin_options: serde_json::Map<String, Value>,
    instructions: Option<instructions::Profile>,
    references: Result<Value>,
}
impl Config {
    fn owns_directory(&self, directory: &str) -> bool {
        directory == self.directory
            || std::fs::canonicalize(&self.directory)
                .ok()
                .is_some_and(|own| std::fs::canonicalize(directory).ok().as_ref() == Some(&own))
    }
    fn location(&self, directory: &str) -> Option<&Arc<Config>> {
        if self.locations.is_empty() {
            return None;
        }
        self.locations.get(directory).or_else(|| {
            let normalized = std::fs::canonicalize(directory).ok()?;
            self.locations.get(normalized.to_str()?)
        })
    }
}
fn validate_selection(value: &Value) -> Result<Value> {
    if !value.is_object()
        || !["promise", "effect"]
            .iter()
            .any(|mode| value["mode"] == *mode)
    {
        return Err("INVALID_REQUEST");
    }
    let paths = value["paths"].as_array().ok_or("INVALID_REQUEST")?;
    if paths.is_empty()
        || paths.iter().any(|value| {
            value
                .as_str()
                .is_none_or(|target| {
                    if Path::new(target).is_absolute() {
                        return !Path::new(target).is_file() && !Path::new(target).is_dir();
                    }
                    if let Some(address) = target.strip_prefix("git+") {
                        if !address.starts_with("http://") && !address.starts_with("https://") {
                            return true;
                        }
                        let Ok(url) = Url::parse(address) else {
                            return true;
                        };
                        return !["http", "https"].contains(&url.scheme())
                            || !url.username().is_empty()
                            || url.password().is_some()
                            || url.query().is_some()
                            || url.fragment().is_none_or(|revision| {
                                revision.len() != 40 || !revision.bytes().all(|byte| byte.is_ascii_hexdigit())
                            });
                    }
                    !regex::Regex::new(r"^(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*@(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$")
                        .is_ok_and(|pattern| pattern.is_match(target))
                })
        })
    {
        return Err("INVALID_REQUEST");
    }
    Ok(json!({"mode":value["mode"],"paths":paths}))
}
fn selection(db: &Connection, session: &str) -> Result<Value> {
    db.query_row(
        "SELECT selection FROM plugin_selections WHERE session=?",
        [session],
        |row| row.get::<_, String>(0),
    )
    .optional()
    .map_err(|_| "STORAGE_FAILED")?
    .map(|raw| serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED"))
    .unwrap_or(Ok(Value::Null))
}
fn config(args: &[OsString]) -> Result<Config> {
    if args.len() % 2 != 0 {
        return Err("INVALID_ARGUMENTS");
    }
    let mut plugins = Vec::new();
    let mut values = std::collections::HashMap::new();
    for pair in args.chunks_exact(2) {
        let key = pair[0].to_str().ok_or("INVALID_ARGUMENTS")?;
        let value = pair[1].to_str().ok_or("INVALID_ARGUMENTS")?;
        if key == "--plugin" {
            plugins.push(value.to_owned());
            continue;
        }
        if ![
            "--model-transport",
            "--model-route",
            "--provider-policy",
            "--mcp-policy",
            "--locations-config",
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
            "--search-binary",
            "--formatter-config",
            "--filesystem-policy",
            "--shell-network-policy",
            "--permission-config",
            "--restart-recovery",
            "--recovery-max-attempts",
            "--step-accounting",
            "--snapshots",
            "--plugin-mode",
            "--instructions",
            "--instruction-config",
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
    let model_transport_ws = match values.get("--model-transport").copied().unwrap_or("http") {
        "http" => false,
        "openai-responses-ws" => true,
        _ => return Err("INVALID_ARGUMENTS"),
    };
    let model_route = values
        .get("--model-route")
        .map(|route| {
            if ["openai-responses", "xai-responses", "openai-chat"].contains(route) {
                Ok((*route).to_owned())
            } else {
                Err("INVALID_ARGUMENTS")
            }
        })
        .transpose()?;
    if !model_transport_ws && model_route.is_none() {
        url.set_path(&format!(
            "{}/chat/completions",
            url.path().trim_end_matches('/')
        ));
    }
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
    if ![
        "auto",
        "none",
        "echo-once",
        "shell",
        "read",
        "search",
        "write",
        "patch",
        "question",
        "coding",
    ]
    .contains(&tool_policy)
    {
        return Err("INVALID_ARGUMENTS");
    }
    let search_binary = values
        .get("--search-binary")
        .map(|value| (*value).to_owned());
    if tool_policy == "search"
        && search_binary
            .as_ref()
            .is_none_or(|path| !Path::new(path).is_absolute() || !Path::new(path).is_file())
    {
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
    let provider_disabled = match values
        .get("--provider-policy")
        .copied()
        .unwrap_or("configured")
    {
        "configured" => false,
        "disabled" => true,
        _ => return Err("INVALID_ARGUMENTS"),
    };
    if values.contains_key("--provider-policy")
        && (!logical || model_transport_ws || model_route.is_some())
    {
        return Err("INVALID_ARGUMENTS");
    }
    let snapshots = match values.get("--snapshots").copied().unwrap_or("false") {
        "false" => false,
        "true" if logical => true,
        _ => return Err("INVALID_ARGUMENTS"),
    };
    if model_route.is_some() && (!logical || model_transport_ws) {
        return Err("INVALID_ARGUMENTS");
    }
    if [
        "shell", "read", "search", "write", "patch", "question", "coding",
    ]
    .contains(&tool_policy)
        && !logical
    {
        return Err("INVALID_ARGUMENTS");
    }
    if model_transport_ws
        && (!logical || tool_policy != "none" || values.contains_key("--allow-provider-env"))
    {
        return Err("INVALID_ARGUMENTS");
    }
    let permission = values
        .get("--permission-config")
        .map(|path| {
            if !logical
                || ![
                    "read", "write", "patch", "none", "question", "search", "shell", "auto",
                    "coding",
                ]
                .contains(&tool_policy)
            {
                return Err("INVALID_ARGUMENTS");
            }
            permission::Profile::load(path)
        })
        .transpose()?;
    let formatter = values
        .get("--formatter-config")
        .map(|path| {
            if !logical || !["write", "patch"].contains(&tool_policy) {
                return Err("INVALID_ARGUMENTS");
            }
            formatter::Profile::load(path)
        })
        .transpose()?;
    let filesystem_policy = values
        .get("--filesystem-policy")
        .map(|path| {
            if !cfg!(target_os = "linux")
                || !logical
                || tool_policy != "write"
                || formatter.is_some()
            {
                return Err("INVALID_ARGUMENTS");
            }
            filesystem_policy::Profile::load(path, &directory)
        })
        .transpose()?;
    let shell_network_policy = values
        .get("--shell-network-policy")
        .map(|path| {
            if !cfg!(target_os = "linux") || !logical || tool_policy != "shell" {
                return Err("INVALID_ARGUMENTS");
            }
            shell_network::Profile::load(path, &directory)
        })
        .transpose()?;
    let mcp_policy = values
        .get("--mcp-policy")
        .map(|path| mcp::Policy::load(path, &directory))
        .transpose()?;
    let instructions = instructions::Profile::resolve(
        values.get("--instructions").copied().unwrap_or("off"),
        values.get("--instruction-config").copied(),
        logical,
        &directory,
    )?;
    let key = match values.get("--allow-provider-env") {
        None => None,
        Some(&"OPENROUTER_API_KEY") => std::env::var("OPENROUTER_API_KEY").ok(),
        _ => return Err("INVALID_ARGUMENTS"),
    };
    let (plugin_options, rejected_plugins) = super::plugin_config::selected(&plugins);
    let plugins = match values.get("--plugin-mode") {
        None if plugins.is_empty() => Value::Null,
        Some(mode) if ["promise", "effect"].contains(mode) && !plugins.is_empty() => {
            let selected = validate_selection(&json!({"mode":mode,"paths":plugins}))
                .map_err(|_| "INVALID_ARGUMENTS")?;
            let paths: Vec<_> = selected["paths"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|path| !rejected_plugins.contains(path.as_str().unwrap()))
                .cloned()
                .collect();
            if paths.is_empty() {
                Value::Null
            } else {
                json!({"mode":mode,"paths":paths})
            }
        }
        _ => return Err("INVALID_ARGUMENTS"),
    };
    let references = super::reference::load(&directory);
    let mut locations = std::collections::HashMap::new();
    if let Some(path) = values.get("--locations-config") {
        if !Path::new(path).is_absolute() {
            return Err("INVALID_ARGUMENTS");
        }
        let manifest: Value =
            serde_json::from_slice(&std::fs::read(path).map_err(|_| "INVALID_ARGUMENTS")?)
                .map_err(|_| "INVALID_ARGUMENTS")?;
        if manifest.as_object().is_none_or(|object| object.len() != 2)
            || manifest["version"].as_u64() != Some(1)
        {
            return Err("INVALID_ARGUMENTS");
        }
        for entry in manifest["locations"]
            .as_array()
            .ok_or("INVALID_ARGUMENTS")?
        {
            if entry.as_object().is_none_or(|object| {
                object.keys().any(|key| {
                    ![
                        "directory",
                        "model",
                        "modelRoute",
                        "toolPolicy",
                        "permissionConfig",
                        "maxSteps",
                    ]
                    .contains(&key.as_str())
                })
            }) {
                return Err("INVALID_ARGUMENTS");
            }
            let path = entry["directory"].as_str().ok_or("INVALID_ARGUMENTS")?;
            if !Path::new(path).is_absolute() || !Path::new(path).is_dir() {
                return Err("INVALID_ARGUMENTS");
            }
            let mut selected = args
                .chunks_exact(2)
                .filter(|pair| pair[0] != "--locations-config")
                .flat_map(|pair| pair.to_vec())
                .collect::<Vec<_>>();
            for (field, flag) in [
                ("directory", "--directory"),
                ("model", "--model"),
                ("modelRoute", "--model-route"),
                ("toolPolicy", "--tool-policy"),
                ("permissionConfig", "--permission-config"),
                ("maxSteps", "--max-steps"),
            ] {
                if let Some(value) = entry.get(field) {
                    let value = if field == "maxSteps" {
                        value.as_u64().ok_or("INVALID_ARGUMENTS")?.to_string()
                    } else if field == "directory" {
                        // Resolve manifest aliases before constructing directory-bound
                        // services or persisting a new Session's placement.
                        std::fs::canonicalize(value.as_str().ok_or("INVALID_ARGUMENTS")?)
                            .map_err(|_| "INVALID_ARGUMENTS")?
                            .to_str()
                            .ok_or("INVALID_ARGUMENTS")?
                            .to_owned()
                    } else {
                        value.as_str().ok_or("INVALID_ARGUMENTS")?.to_owned()
                    };
                    if let Some(index) = selected.chunks_exact(2).position(|pair| pair[0] == flag) {
                        selected[index * 2 + 1] = value.into();
                    } else {
                        selected.extend([OsString::from(flag), value.into()]);
                    }
                }
            }
            let profile = config(&selected)?;
            if locations
                .insert(profile.directory.clone(), Arc::new(profile))
                .is_some()
            {
                return Err("INVALID_ARGUMENTS");
            }
        }
        if !locations.contains_key(
            std::fs::canonicalize(&directory)
                .map_err(|_| "INVALID_ARGUMENTS")?
                .to_str()
                .ok_or("INVALID_ARGUMENTS")?,
        ) {
            return Err("INVALID_ARGUMENTS");
        }
    }
    let model_host = Arc::new(logical::ModelHost::default());
    let attached_mcp = Arc::new(Mutex::new(std::collections::HashMap::new()));
    let client_mcp = Arc::new(client_mcp::Client::default());
    for profile in locations.values_mut() {
        Arc::get_mut(profile).unwrap().model_host = model_host.clone();
        Arc::get_mut(profile).unwrap().attached_mcp = attached_mcp.clone();
        Arc::get_mut(profile).unwrap().client_mcp = client_mcp.clone();
    }
    let mcp_auth = mcp_auth::Registry::load(&directory, mcp_policy.as_ref());
    Ok(Config {
        read_policy: read::Policy::load(&directory)?,
        catalog: crate::model_selection::Catalog::new(&[], &[]),
        base_catalog: crate::model_selection::Catalog::new(&[], &[]),
        provider_disabled,
        mcp_policy,
        mcp_auth,
        model_route,
        model_transport_ws,
        model_host,
        attached_mcp,
        client_mcp,
        locations,
        transport: false,
        tui_compat: false,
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
        search_binary,
        formatter,
        filesystem_policy,
        shell_network_policy,
        permission,
        forms: form::Service::new(),
        managed,
        recovery_max,
        logical,
        snapshots,
        plugins,
        plugin_options,
        instructions,
        references,
    })
}
pub(super) fn validate(args: &[OsString]) -> bool {
    config(args).is_ok()
}
pub(super) struct TuiProfile {
    pub model: String,
    pub tools: bool,
    pub coding: bool,
}
pub(super) fn validate_tui(args: &[OsString], coding: bool) -> bool {
    tui_profile(args).is_ok_and(|profile| profile.coding == coding)
}
pub(super) fn tui_profile(args: &[OsString]) -> Result<TuiProfile> {
    let config = config(args)?;
    let profile = config
        .location(&config.directory)
        .map(Arc::as_ref)
        .unwrap_or(&config);
    let supported = |profile: &Config| {
        profile.tool_policy == "none"
            || profile.model_route.is_some() && profile.logical && profile.tool_policy == "read"
            || profile.tool_policy == "coding"
                && profile.logical
                && profile.instructions.is_some()
                && profile.model_route.as_deref() == Some("openai-chat")
                && profile.permission.is_some()
                && profile.formatter.is_none()
                && profile.filesystem_policy.is_none()
                && profile.shell_network_policy.is_none()
    };
    let valid = if config.locations.is_empty() {
        supported(&config)
    } else {
        config
            .locations
            .values()
            .any(|profile| profile.model_route.is_some())
            && config.locations.values().all(|profile| supported(profile))
            && config.locations.values().all(|location| {
                (location.tool_policy == "coding") == (profile.tool_policy == "coding")
            })
    };
    if !valid {
        return Err("INVALID_ARGUMENTS");
    }
    Ok(TuiProfile {
        model: profile.model.clone(),
        tools: ["read", "coding"].contains(&profile.tool_policy.as_str()),
        coding: profile.tool_policy == "coding",
    })
}
tokio::task_local! { static PERIOD_ID: String; }
fn coding_tools(shell_available: bool) -> Vec<Value> {
    let mut tools = vec![read::tool()];
    tools.extend(write::tools());
    if shell_available {
        tools.push(shell::tool());
    }
    tools
}

fn emit(mut value: Value) {
    if matches!(
        value["event"].as_str(),
        Some(
            "execution.started"
                | "execution.completed"
                | "execution.failed"
                | "execution.interrupted"
                | "attempt.started"
                | "attempt.text.failed"
                | "retry.scheduled"
                | "text.delta"
                | "tool.completed"
                | "inbox.promoted"
        )
    ) && value.get("periodID").is_none()
    {
        value["periodID"] = PERIOD_ID.try_with(|id| json!(id)).unwrap_or(Value::Null);
    }
    let mut out = io::stdout().lock();
    let _ = writeln!(out, "{value}");
    let _ = out.flush();
}
fn emit_json(value: Json) {
    let mut out = io::stdout().lock();
    let _ = writeln!(out, "{}", value.compact());
    let _ = out.flush();
}
fn reply_json(id: Json, result: Result<Json>) {
    let mut envelope = Json::object();
    envelope.set("id", id);
    envelope.set("ok", Json::Bool(result.is_ok()));
    match result {
        Ok(value) => envelope.set("result", value),
        Err(code) => envelope.set(
            "error",
            Json::from_value(&json!({"code":code,"message":code})),
        ),
    }
    emit_json(envelope);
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
    db.execute_batch("CREATE TABLE IF NOT EXISTS plugin_selections(session TEXT PRIMARY KEY, selection TEXT NOT NULL); CREATE TABLE IF NOT EXISTS claims(session TEXT PRIMARY KEY, state TEXT NOT NULL); CREATE TABLE IF NOT EXISTS identity(directory TEXT NOT NULL); CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, history TEXT NOT NULL DEFAULT '[]', execution TEXT); CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, session TEXT NOT NULL, text TEXT NOT NULL, pending INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS admission_events(item TEXT PRIMARY KEY, session TEXT NOT NULL, seq INTEGER NOT NULL, event TEXT NOT NULL, UNIQUE(session,seq)); CREATE TABLE IF NOT EXISTS legacy_admissions(item TEXT PRIMARY KEY, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS inbox_events(item TEXT NOT NULL, session TEXT NOT NULL, seq INTEGER NOT NULL, kind TEXT NOT NULL, event TEXT NOT NULL, PRIMARY KEY(session,seq)); CREATE INDEX IF NOT EXISTS inbox_events_item ON inbox_events(item,seq); PRAGMA application_id=1295139121; PRAGMA user_version=1;").map_err(|_|"STORAGE_FAILED")?;
    db.execute_batch("CREATE TABLE IF NOT EXISTS session_locations(session TEXT PRIMARY KEY, directory TEXT NOT NULL); CREATE TABLE IF NOT EXISTS session_runtime_locations(session TEXT PRIMARY KEY,directory TEXT NOT NULL);").map_err(|_| "STORAGE_FAILED")?;
    projection::initialize(&db)?;
    plugin_storage::initialize(&db)?;
    credential_storage::initialize(&db)?;
    crate::model_selection::initialize(&db)?;
    if c.permission.is_some()
        || c.locations
            .values()
            .any(|profile| profile.permission.is_some())
    {
        permission::initialize(&db)?;
    }
    if c.instructions.is_some() {
        instructions::initialize(&db)?;
    }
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
    {
        let mut statement = db.prepare("SELECT DISTINCT COALESCE(session_runtime_locations.directory,session_locations.directory, identity.directory) FROM sessions CROSS JOIN identity LEFT JOIN session_locations ON session_locations.session=sessions.id LEFT JOIN session_runtime_locations ON session_runtime_locations.session=sessions.id").map_err(|_| "STORAGE_FAILED")?;
        let rows = statement
            .query_map([], |row| row.get::<_, String>(0))
            .map_err(|_| "STORAGE_FAILED")?;
        for row in rows {
            let directory = row.map_err(|_| "STORAGE_FAILED")?;
            if (!c.locations.is_empty() && c.location(&directory).is_none())
                || (c.locations.is_empty() && !c.owns_directory(&directory))
            {
                return Err("DIRECTORY_MISMATCH");
            }
        }
    }
    projection::recover(&db, &c.db)?;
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
    for (session, claim) in claims(&db)? {
        let directory = session_storage::runtime_directory(&db, &session)?;
        let c = c.location(&directory).map(Arc::as_ref).unwrap_or(c);
        let mode = claim["policy"]["instructions"].as_str().unwrap_or("off");
        let config = claim["policy"]
            .get("instructionConfig")
            .cloned()
            .unwrap_or(Value::Null);
        if mode
            != if c.instructions.is_some() {
                "v2"
            } else {
                "off"
            }
            || config != json!(c.instructions.as_ref().map(|profile| &profile.config))
        {
            return Err("RECOVERY_CONFIG_MISMATCH");
        }
    }
    if c.managed {
        for (session, claim) in claims(&db)? {
            let directory = session_storage::runtime_directory(&db, &session)?;
            let c = c.location(&directory).map(Arc::as_ref).unwrap_or(c);
            let mut saved = claim["policy"].clone();
            if saved.get("stepAccounting").is_none() {
                saved["stepAccounting"] = json!("physical");
            }
            if saved.get("instructions").is_none() {
                saved["instructions"] = json!("off");
                saved["instructionConfig"] = Value::Null;
            }
            if saved != policy(c) {
                return Err("RECOVERY_CONFIG_MISMATCH");
            }
        }
    }
    // Only idle notice owners participate; claimed Session restart remains separate.
    opencode_rust::job::recover_notifications(Path::new(&c.db), &db)
        .map_err(|_| "STORAGE_FAILED")?;
    if !c.managed {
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
            if state["m3c"] == true {
                state["rootRunning"] = json!(false);
                if value["status"] == "completed" {
                    state["root"] = Value::Null;
                }
                save_claim(db, id, &state)?;
            } else if value["status"] == "completed" && !state["drain"].is_null() {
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
    let mut value = json!({"model":c.model,"url":c.url.as_str(),"maxSteps":c.max_steps,"toolPolicy":c.tool_policy,"stepAccounting":if c.logical {"logical"} else {"physical"},"instructions":if c.instructions.is_some() {"v2"} else {"off"},"instructionConfig":c.instructions.as_ref().map(|profile| &profile.config)});
    if let Some(policy) = &c.mcp_policy {
        value["mcpPolicy"] = json!({"enabled":true,"allow":policy.allow});
    }
    if c.provider_disabled {
        value["providerPolicy"] = json!("disabled");
    }
    if c.snapshots {
        value["snapshots"] = json!(true);
    }
    if let Some(route) = &c.model_route {
        value["modelRoute"] = json!(route);
    }
    if c.model_transport_ws {
        value["modelTransport"] = json!("openai-responses-ws");
    }
    if c.tool_policy == "search" {
        value["searchBinary"] = json!(c.search_binary);
    }
    if let Some(profile) = &c.shell_network_policy {
        value["shellNetworkPolicy"] = profile.policy.clone();
    }
    if c.filesystem_policy.is_some() {
        value["filesystemPolicy"] = json!({"enabled":true});
    }
    if let Some(profile) = &c.formatter {
        value["formatterConfig"] = profile.config.clone();
    }
    if let Some(profile) = &c.permission {
        value["permissionConfig"] = json!({"projectID":profile.project,"agentRules":profile.rules});
    }
    value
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
    let placement = session_storage::control::placement(db, id)?;
    let mut value = json!({"sessionID":id,"messages":bookkeeping_messages(db,id,&row.0)?,"inbox":inbox,"pluginSelection":selection(db,id)?,"lastExecution":row.1.map(|s|serde_json::from_str::<Value>(&s)).transpose().map_err(|_|"STORAGE_FAILED")?,"location":placement["location"]});
    for key in ["projectID", "subpath"] {
        if let Some(field) = placement.get(key) {
            value[key] = field.clone();
        }
    }
    Ok(value)
}
fn inbox(db: &Connection, id: &str) -> Result<Vec<Value>> {
    session_storage::control::pending(db, id)
}
fn initial_batch(items: &[Value]) -> Vec<Value> {
    let Some(selected) = session_storage::control::select(items, false) else {
        return Vec::new();
    };
    if matches!(selected["type"].as_str(), Some("move" | "compaction")) {
        return vec![selected];
    }
    if selected["delivery"] == "steer" {
        return items
            .iter()
            .filter(|item| item["delivery"] == "steer")
            .take_while(|item| !matches!(item["type"].as_str(), Some("move" | "compaction")))
            .cloned()
            .collect();
    }
    vec![selected]
}

fn preflight_batch(db: &Connection, session: &str, batch: &[Value]) -> Result<()> {
    let messages = raw_messages(db, session)?;
    if batch.is_empty() {
        return Ok(());
    }
    let mut count = messages.len();
    let mut bytes = Json::Array(messages).compact().len();
    for item in batch {
        let mut message = Json::from_value(&projection::message(db, session, item)?);
        message.set("seq", Json::Number((count + 1) as f64));
        bytes += message.compact().len() + usize::from(count != 0);
        count += 1;
        if bytes > 512 * 1024 {
            return Err("LIMIT_EXCEEDED");
        }
    }
    Ok(())
}
fn promote(db: &Connection, s: &str, batch: &[Value], initial_root: Option<&str>) -> Result<()> {
    let messages = batch
        .iter()
        .map(|item| projection::message(db, s, item))
        .collect::<Result<Vec<_>>>()?;
    db.execute_batch("SAVEPOINT promotion;")
        .map_err(|_| "STORAGE_FAILED")?;
    let result = append(db, s, messages).and_then(|()| {
        for item in batch {
            projection::delivered(db, s, item["itemID"].as_str().ok_or("STORAGE_FAILED")?)?;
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
fn promoted_event(
    db: &Connection,
    transport: bool,
    s: &str,
    root: &Value,
    batch: &[Value],
    step: u64,
) -> Result<()> {
    let items = batch
        .iter()
        .map(|item| item["itemID"].clone())
        .collect::<Vec<_>>();
    let mut event = json!({"event":"inbox.promoted","sessionID":s,"itemID":root,"itemIDs":items,"afterStep":step});
    if transport {
        event["_users"] = projection::users(db, s, &items)?;
    }
    emit(event);
    Ok(())
}
// Execution bookkeeping needs inbox/status and ordinary message identities only.
// Public history, budgets and provider requests always read the full UTF-16 history.
fn bookkeeping_messages(db: &Connection, session: &str, raw: &str) -> Result<Vec<Value>> {
    let Json::Array(messages) =
        instruction_json::parse(raw.as_bytes()).map_err(|_| "STORAGE_FAILED")?
    else {
        return Err("STORAGE_FAILED");
    };
    session_storage::projected_history(db, session, messages)?
        .into_iter()
        .filter(|message| {
            !message
                .get("type")
                .is_some_and(|kind| kind.is("instructions"))
        })
        .map(|message| message.value().map_err(|_| "STORAGE_FAILED"))
        .collect()
}
fn public_history(db: &Connection, session: &str) -> Result<Json> {
    let mut value = Json::from_value(&history(db, session)?);
    let mut messages = raw_messages(db, session)?;
    if let Some(pending) =
        claim(db, session)?.and_then(|state| state["pendingEcho"]["messages"].as_array().cloned())
    {
        for message in pending {
            let mut message = Json::from_value(&message);
            message.set("seq", Json::Number((messages.len() + 1) as f64));
            messages.push(message);
        }
    }
    value.set(
        "messages",
        Json::Array(session_storage::projected_history(db, session, messages)?),
    );
    Ok(value)
}
fn provider_messages_for_model(c: &Config, db: &Connection, session: &str) -> Result<Vec<Json>> {
    let original = raw_messages(db, session)?;
    let model = json!({"id":c.model,"providerID":if c.model_route.as_deref()==Some("xai-responses") {"xai"} else {"openai"}});
    let replay = if c.model_route.is_some() {
        session_storage::native_window(db, session, &model, &original)?
    } else {
        None
    };
    let Some((length, window)) = replay else {
        return normalize_provider_messages(
            db,
            session,
            true,
            c.tui_compat,
            c.model_route.is_some(),
            original,
        );
    };
    // Instruction updates remain chronological even when conversation before the boundary is replaced.
    let mut messages = original[..length]
        .iter()
        .filter(|message| {
            message
                .get("type")
                .is_some_and(|kind| kind.is("instructions"))
        })
        .cloned()
        .collect::<Vec<_>>();
    messages.extend(window);
    messages.extend(original[length..].iter().cloned());
    normalize_provider_messages(
        db,
        session,
        true,
        c.tui_compat,
        c.model_route.is_some(),
        messages,
    )
}

fn provider_messages(
    db: &Connection,
    session: &str,
    logical: bool,
    tui_compat: bool,
    instruction_updates: bool,
) -> Result<Vec<Json>> {
    let mut messages = raw_messages(db, session)?;
    if instruction_updates {
        for message in &mut messages {
            if message
                .get("type")
                .is_some_and(|kind| kind.is("instructions"))
            {
                if let Some(Json::String(text)) = message.get("content") {
                    // Match Chat's system-update envelope without round-tripping
                    // durable UTF-16 through a Rust UTF-8 string.
                    let mut wrapped = "<system-update>\n".encode_utf16().collect::<Vec<_>>();
                    for unit in text {
                        match unit {
                            0x26 => wrapped.extend("&amp;".encode_utf16()),
                            0x3c => wrapped.extend("&lt;".encode_utf16()),
                            0x3e => wrapped.extend("&gt;".encode_utf16()),
                            _ => wrapped.push(*unit),
                        }
                    }
                    wrapped.extend("\n</system-update>".encode_utf16());
                    message.set("content", Json::String(wrapped));
                    message.set("role", Json::string("user"));
                }
            }
        }
    }
    normalize_provider_messages(db, session, logical, tui_compat, false, messages)
}

fn normalize_provider_messages(
    db: &Connection,
    session: &str,
    logical: bool,
    tui_compat: bool,
    prepared: bool,
    mut messages: Vec<Json>,
) -> Result<Vec<Json>> {
    if let Some(epoch) = instructions::epoch_start(db, session)? {
        messages.retain(|message| {
            !message
                .get("type")
                .is_some_and(|kind| kind.is("instructions"))
                || message
                    .get("seq")
                    .and_then(Json::integer)
                    .is_none_or(|seq| seq >= epoch)
        });
    }
    messages.retain(|message| {
        !message
            .get("type")
            .is_some_and(|kind| kind.is("model-switched"))
    });
    let restart_notices = if logical && tui_compat {
        session_storage::restart_notice_sequences(db, session)?
    } else {
        std::collections::HashSet::new()
    };
    if logical && tui_compat {
        messages.retain(|message| {
            !(message.get("role").is_some_and(|role| role.is("assistant"))
                && message
                    .get("retryInput")
                    .is_some_and(|value| value.is("original")))
        });
    }
    for message in &mut messages {
        if message
            .get("type")
            .is_some_and(|kind| kind.is("skill") || kind.is("synthetic"))
            && message.get("role").is_none()
        {
            let text = message.get("text").cloned().ok_or("STORAGE_FAILED")?;
            *message = Json::object();
            message.set("role", Json::string("user"));
            message.set("content", text);
            continue;
        }
        if message.get("role").is_some_and(|role| role.is("system"))
            && message
                .get("seq")
                .and_then(Json::integer)
                .is_some_and(|seq| restart_notices.contains(&seq))
        {
            message.set("role", Json::string("user"));
        }
        let instructions = message
            .get("type")
            .is_some_and(|kind| kind.is("instructions"));
        // Attached-call timing belongs to durable history, not provider wire messages.
        if message.get("role").is_some_and(|role| role.is("tool")) {
            message.remove("time");
        }
        for key in [
            "seq", "itemID", "usage", "snapshot", "tokens", "cost", "time", "model", "agent",
        ] {
            message.remove(key);
        }
        let synthetic = message.get("type").is_some_and(|kind| kind.is("synthetic"));
        let canonical = matches!(message.get("content"), Some(Json::Array(_)));
        if logical || instructions || synthetic {
            for key in [
                "id",
                "retryInput",
                "finish",
                "error",
                "type",
                "instructionRevision",
                "description",
                "output",
                "isError",
                "metadata",
                "status",
            ] {
                if (key != "id" || !canonical) && !(prepared && instructions && key == "type") {
                    message.remove(key);
                }
            }
        }
    }
    Ok(messages)
}
fn append(db: &Connection, id: &str, messages: Vec<Value>) -> Result<()> {
    append_json(db, id, messages.iter().map(Json::from_value).collect())
}
// A callback may outlive its owner. Keep its admitted identity durable before
// entering the bridge, separately from the span committed on normal completion.
fn checkpoint_echo(
    db: &Connection,
    session: &str,
    mut messages: Vec<Value>,
    call: &Value,
) -> Result<()> {
    let assistant = messages.first_mut().ok_or("STORAGE_FAILED")?;
    if assistant["content"] == "" {
        assistant["content"] = Value::Null;
    }
    let calls = assistant["tool_calls"]
        .as_array_mut()
        .ok_or("STORAGE_FAILED")?;
    let current = calls
        .iter()
        .position(|candidate| candidate["id"] == call["id"])
        .ok_or("STORAGE_FAILED")?;
    // Later calls have not started; they have no recoverable execution outcome.
    calls.truncate(current + 1);
    let mut state = claim(db, session)?.ok_or("STORAGE_FAILED")?;
    state["pendingEcho"] = json!({"messages":messages,"callID":call["id"]});
    save_claim(db, session, &state)
}
fn recover_echo(db: &Connection, session: &str, state: &mut Value) -> Result<bool> {
    let Some(mut messages) = state["pendingEcho"]["messages"].as_array().cloned() else {
        return Ok(false);
    };
    messages.push(json!({"role":"tool","name":"echo","tool_call_id":state["pendingEcho"]["callID"],"content":json!({"error":{"type":"aborted","message":"Tool execution interrupted: echo"},"content":[]}).to_string()}));
    messages.push(json!({"role":"user","type":"synthetic","content":"The server restarted while you were working. Continue from where you left off without repeating completed work."}));
    db.execute_batch("SAVEPOINT recover_echo;")
        .map_err(|_| "STORAGE_FAILED")?;
    let saved = (|| {
        append(db, session, messages)?;
        state["pendingEcho"] = Value::Null;
        // A logical callback was never committed. Continue with a new step,
        // retaining the accounted steps and physical attempts already admitted.
        state["phase"] = json!("request");
        save_claim(db, session, state)?;
        db.execute_batch("RELEASE recover_echo;")
            .map_err(|_| "STORAGE_FAILED")
    })();
    if saved.is_err() {
        let _ = db.execute_batch("ROLLBACK TO recover_echo; RELEASE recover_echo;");
    }
    saved?;
    Ok(true)
}

struct Bridge {
    child: Child,
    input: std::process::ChildStdin,
    receive: mpsc::UnboundedReceiver<Value>,
    received: Arc<tokio::sync::Notify>,
    idle_received: Option<Arc<tokio::sync::Notify>>,
    pending: std::collections::HashMap<String, tokio::sync::oneshot::Sender<Value>>,
    state: super::State,
    storage: Arc<Mutex<Connection>>,
    close_started: bool,
    parallel_sessions: bool,
    seq: u64,
    instances: Vec<(Value, String)>,
    formatter_instances: std::collections::HashMap<String, String>,
    credential_scopes: std::collections::HashMap<String, String>,
    opening_credentials: Option<String>,
    vcs_selection: Arc<Mutex<std::collections::HashMap<String, bool>>>,
    opening_vcs: Option<(String, Option<String>)>,
}
impl Bridge {
    fn spawn(c: &Config, storage: Arc<Mutex<Connection>>) -> Result<Self> {
        let (mut command, _masks) = storage_guard::command(c)?;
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
        let received = Arc::new(tokio::sync::Notify::new());
        let wake = received.clone();
        let idle_received = c.tui_compat.then(|| Arc::new(tokio::sync::Notify::new()));
        let idle_wake = idle_received.clone();
        std::thread::spawn(move || {
            let _ = super::forward(BufReader::new(output), |frame| {
                let value = serde_json::from_slice(frame).map_err(io::Error::other)?;
                send.send(value).map_err(io::Error::other)?;
                wake.notify_one();
                if let Some(wake) = &idle_wake {
                    wake.notify_one();
                }
                Ok(())
            });
            wake.notify_one();
            if let Some(wake) = &idle_wake {
                wake.notify_one();
            }
        });
        Ok(Self {
            child,
            input,
            receive,
            received,
            idle_received,
            pending: std::collections::HashMap::new(),
            state: super::State::default(),
            storage,
            close_started: false,
            parallel_sessions: c.max_active_sessions > 1,
            seq: 0,
            instances: Vec::new(),
            formatter_instances: std::collections::HashMap::new(),
            credential_scopes: std::collections::HashMap::new(),
            opening_credentials: None,
            vcs_selection: Arc::new(Mutex::new(std::collections::HashMap::new())),
            opening_vcs: None,
        })
    }
    async fn instance(&mut self, c: &Config, selection: &Value) -> Result<Option<String>> {
        // Parallel V2 preparation uses the same empty Effect instance as the
        // model request, including catalog reads and retry hooks before it.
        let implicit =
            (selection.is_null() && c.max_active_sessions > 1 && c.instructions.is_some())
                .then(|| json!({"mode":"effect","paths":[]}));
        let selection = implicit.as_ref().unwrap_or(selection);
        if selection.is_null() {
            return Ok(None);
        }
        if let Some((_, handle)) = self
            .instances
            .iter()
            .find(|(saved, _)| *saved == json!({"directory":c.directory,"plugins":selection}))
        {
            return Ok(Some(handle.clone()));
        }
        if self.instances.len() >= 4 {
            return Err("LIMIT_EXCEEDED");
        }
        let options: serde_json::Map<String, Value> = selection["paths"]
            .as_array()
            .unwrap()
            .iter()
            .filter_map(|path| {
                let target = path.as_str()?;
                c.plugin_options
                    .get(target)
                    .map(|options| (target.to_owned(), options.clone()))
            })
            .collect();
        let binding =
            json!({"directory":c.directory,"plugins":selection,"options":options}).to_string();
        let digest = ring::digest::digest(&ring::digest::SHA256, binding.as_bytes());
        let mut credential_scope = String::with_capacity(64);
        for byte in digest.as_ref() {
            std::fmt::Write::write_fmt(&mut credential_scope, format_args!("{byte:02x}"))
                .map_err(|_| "BRIDGE_FAILED")?;
        }
        let mut request = json!({"op":"instance.open","mode":selection["mode"],"directory":c.directory,"plugins":selection["paths"],"pluginOptions":options,"storage":true});
        // Durable credentials use the Linux descriptor protection below. Other
        // platforms retain the SDK's existing in-memory credential service.
        if cfg!(target_os = "linux") {
            self.opening_credentials = Some(credential_scope.clone());
            request["credentialScope"] = json!(credential_scope);
        }
        let vcs_binding = json!({"directory":c.directory,"plugins":selection}).to_string();
        self.opening_vcs = Some((vcs_binding.clone(), None));
        let result = self.call(request).await;
        self.opening_vcs = None;
        if result.is_err() {
            self.vcs_selection.lock().unwrap().remove(&vcs_binding);
        }
        self.opening_credentials = None;
        let result = result.map_err(|_| "BRIDGE_FAILED")?;
        let handle = result["instance"]
            .as_str()
            .ok_or("BRIDGE_FAILED")?
            .to_owned();
        if cfg!(target_os = "linux") {
            self.credential_scopes
                .insert(handle.clone(), credential_scope);
        }
        self.instances.push((
            json!({"directory":c.directory,"plugins":selection}),
            handle.clone(),
        ));
        Ok(Some(handle))
    }
    fn concurrent_request(&self, request: &mut Value) {
        if self.parallel_sessions
            && request["instance"].is_string()
            && matches!(
                request["op"].as_str(),
                Some(
                    "skills.list"
                        | "agents.list"
                        | "plugins.list"
                        | "model.request"
                        | "model.prepare"
                        | "model.execute"
                        | "model.http"
                        | "session.retry"
                )
            )
        {
            request["nativeConcurrent"] = json!(true);
        }
    }
    fn send(&mut self, v: &Value) -> Result<()> {
        writeln!(self.input, "{v}")
            .and_then(|()| self.input.flush())
            .map_err(|_| "TOOL_FAILED")
    }
    async fn retry_call(
        &mut self,
        request: Value,
        cancel: opencode_rust::session_execution::CancelSignal,
    ) -> Result<Value> {
        self.cancellable_call(request, cancel, "session.retry.cancel")
            .await
    }
    async fn echo_call(
        &mut self,
        request: Value,
        cancel: opencode_rust::session_execution::CancelSignal,
    ) -> Result<Value> {
        if cancel.is_cancelled() {
            return Err("INTERRUPTED");
        }
        let result = self
            .cancellable_call(request, cancel.clone(), "tool.echo.cancel")
            .await;
        if cancel.is_cancelled() {
            return Err("INTERRUPTED");
        }
        result
    }
    async fn cancellable_call(
        &mut self,
        mut request: Value,
        cancel: opencode_rust::session_execution::CancelSignal,
        control_op: &str,
    ) -> Result<Value> {
        self.concurrent_request(&mut request);
        self.seq += 1;
        let id = json!(format!("agent-{}", self.seq));
        request["id"] = id.clone();
        self.send(&request)?;
        let mut control = None;
        let mut result = None;
        let mut acknowledged = false;
        let mut valid_ack = true;
        loop {
            // Keep the bridge reserved until both replies have been consumed. Dropping
            // the hook future or releasing on CALL_FAILED would skip host cleanup.
            let frame = tokio::select! {
                frame = self.receive.recv() => frame.ok_or("TOOL_FAILED")?,
                _ = cancel.cancelled(), if control.is_none() => {
                    self.seq += 1;
                    let control_id = json!(format!("agent-{}", self.seq));
                    self.send(&json!({"id":control_id,"op":control_op,"requestID":id}))?;
                    control = Some(control_id);
                    continue;
                }
            };
            if self.dispatch_pending(&frame) {
                continue;
            }
            if frame["bridge"] == "m1c" && frame["kind"] == "call" {
                let reply = self.reverse(&frame);
                self.send(&reply)?;
                continue;
            }
            if frame.get("id") == Some(&id) {
                result = Some(if frame["ok"] == true {
                    Ok(frame["result"].clone())
                } else {
                    Err("TOOL_FAILED")
                });
            } else if control
                .as_ref()
                .is_some_and(|id| frame.get("id") == Some(id))
            {
                acknowledged = true;
                if frame["ok"] != true || !frame["result"]["cancelled"].is_boolean() {
                    // Drain the original terminal reply even for a malformed ack.
                    valid_ack = false;
                }
            }
            if control.is_none() || acknowledged {
                if let Some(result) = result {
                    return if valid_ack {
                        result
                    } else {
                        Err("TOOL_FAILED")
                    };
                }
            }
        }
    }
    fn dispatch_pending(&mut self, frame: &Value) -> bool {
        if frame["bridge"] == "m1c" && frame["kind"] == "call" {
            return false;
        }
        let Some(id) = frame["id"].as_str() else {
            return false;
        };
        let Some(reply) = self.pending.remove(id) else {
            return false;
        };
        let _ = reply.send(frame.clone());
        true
    }
    fn begin(
        &mut self,
        mut request: Value,
    ) -> Result<(String, tokio::sync::oneshot::Receiver<Value>)> {
        self.seq += 1;
        let id = format!("agent-{}", self.seq);
        request["id"] = json!(id);
        let (send, receive) = tokio::sync::oneshot::channel();
        self.send(&request)?;
        self.pending.insert(id.clone(), send);
        Ok((id, receive))
    }
    async fn shared_call(
        bridge: &Arc<tokio::sync::Mutex<Self>>,
        c: &Config,
        selected: &Value,
        mut request: Value,
        cancel: opencode_rust::session_execution::CancelSignal,
    ) -> Result<Value> {
        let (id, mut reply, received) = {
            let mut bridge = tokio::select! {
                biased;
                _ = cancel.cancelled() => return Err("INTERRUPTED"),
                bridge = bridge.lock() => bridge,
            };
            if let Some(instance) = bridge.instance(c, selected).await? {
                request["instance"] = json!(instance);
            }
            request["nativeConcurrent"] = json!(true);
            let (id, reply) = bridge.begin(request)?;
            (id, reply, bridge.received.clone())
        };
        let mut result = None;
        let mut control: Option<tokio::sync::oneshot::Receiver<Value>> = None;
        let mut acknowledged = false;
        let mut valid_ack = true;
        loop {
            tokio::select! {
                frame = &mut reply, if result.is_none() => {
                    result = Some(frame.map_err(|_| "TOOL_FAILED")?);
                }
                frame = async { control.as_mut().unwrap().await }, if control.is_some() && !acknowledged => {
                    let frame: Value = frame.map_err(|_| "TOOL_FAILED")?;
                    valid_ack = frame["ok"] == true && frame["result"]["cancelled"].is_boolean();
                    acknowledged = true;
                }
                _ = cancel.cancelled(), if control.is_none() => {
                    let mut bridge = bridge.lock().await;
                    let (_, reply) = bridge.begin(json!({"op":"session.retry.cancel","requestID":id}))?;
                    control = Some(reply);
                }
                _ = received.notified() => {
                    let mut bridge = bridge.lock().await;
                    loop {
                        match bridge.receive.try_recv() {
                            Ok(frame) => {
                                if bridge.dispatch_pending(&frame) { continue; }
                                if frame["bridge"] == "m1c" && frame["kind"] == "call" {
                                    let reply = bridge.reverse(&frame);
                                    bridge.send(&reply)?;
                                }
                            }
                            Err(mpsc::error::TryRecvError::Empty) => break,
                            Err(mpsc::error::TryRecvError::Disconnected) => {
                                bridge.pending.clear();
                                return Err("TOOL_FAILED");
                            }
                        }
                    }
                }
            }
            if control.is_none() || acknowledged {
                if let Some(frame) = result.take() {
                    return if !valid_ack {
                        Err("TOOL_FAILED")
                    } else if cancel.is_cancelled() {
                        Err("INTERRUPTED")
                    } else if frame["ok"] == true {
                        Ok(frame["result"].clone())
                    } else {
                        Err("TOOL_FAILED")
                    };
                }
            }
        }
    }
    async fn shutdown(&mut self) -> Result<()> {
        if self.close_started {
            return self
                .child
                .try_wait()
                .map_err(|_| "BRIDGE_FAILED")?
                .filter(|status| status.success())
                .map(|_| ())
                .ok_or("BRIDGE_FAILED");
        }
        self.close_started = true;
        let result = tokio::time::timeout(Duration::from_secs(5), async {
            if !self.call(json!({"op":"close"})).await?.is_null() {
                return Err("BRIDGE_FAILED");
            }
            loop {
                if let Some(status) = self.child.try_wait().map_err(|_| "BRIDGE_FAILED")? {
                    return if status.success() {
                        Ok(())
                    } else {
                        Err("BRIDGE_FAILED")
                    };
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap_or(Err("BRIDGE_FAILED"));
        if result.is_err() {
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
        result.map_err(|_| "BRIDGE_FAILED")
    }
    fn reverse(&mut self, frame: &Value) -> Value {
        if frame["method"] == "vcs.selection" {
            let binding = frame["instance"]
                .as_str()
                .filter(|instance| self.state.stores.contains_key(*instance))
                .and_then(|instance| {
                    self.instances
                        .iter()
                        .find(|(_, handle)| handle == instance)
                        .map(|(binding, _)| binding.to_string())
                        .or_else(|| {
                            self.opening_vcs
                                .as_ref()
                                .filter(|(_, handle)| handle.as_deref() == Some(instance))
                                .map(|(binding, _)| binding.clone())
                        })
                });
            let valid = match (binding, frame["input"]["selected"].as_bool()) {
                (Some(binding), Some(selected)) => {
                    self.vcs_selection.lock().unwrap().insert(binding, selected);
                    true
                }
                _ => false,
            };
            return if valid {
                json!({"bridge":"m1c","kind":"reply","callID":frame["callID"],"ok":true,"result":null})
            } else {
                json!({"bridge":"m1c","kind":"reply","callID":frame["callID"],"ok":false,"error":{"code":"INVALID_REQUEST","message":"INVALID_REQUEST"}})
            };
        }
        if frame["method"]
            .as_str()
            .is_some_and(|method| method.starts_with("credential."))
        {
            let instance = frame["instance"].as_str();
            let scope = frame["input"]["scope"].as_str();
            if let (Some(instance), Some(scope)) = (instance, scope) {
                if !self.credential_scopes.contains_key(instance)
                    && self.opening_credentials.as_deref() == Some(scope)
                {
                    self.credential_scopes
                        .insert(instance.to_owned(), scope.to_owned());
                }
                if self
                    .credential_scopes
                    .get(instance)
                    .is_some_and(|bound| bound == scope)
                {
                    return credential_storage::call(&self.storage.lock().unwrap(), frame, scope);
                }
            }
            return json!({"bridge":"m1c","kind":"reply","callID":frame["callID"],"ok":false,"error":{"code":"INVALID_REQUEST","message":"INVALID_REQUEST"}});
        }
        if matches!(
            frame["method"].as_str(),
            Some("storage.get" | "storage.set" | "storage.remove" | "storage.scan")
        ) {
            return plugin_storage::call(&self.storage.lock().unwrap(), frame);
        }
        let reply = self.state.call(frame);
        if frame["method"] == "instance.create" && reply["ok"] == true {
            if let Some((_, handle)) = self.opening_vcs.as_mut() {
                *handle = reply["result"]["instance"].as_str().map(str::to_owned);
            }
        }
        reply
    }
    async fn call(&mut self, mut v: Value) -> Result<Value> {
        self.concurrent_request(&mut v);
        self.seq += 1;
        let id = format!("agent-{}", self.seq);
        v["id"] = json!(id);
        self.send(&v)?;
        loop {
            let frame = self.receive.recv().await.ok_or("TOOL_FAILED")?;
            if self.dispatch_pending(&frame) {
                continue;
            }
            if frame["bridge"] == "m1c" && frame["kind"] == "call" {
                let reply = self.reverse(&frame);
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
        if self.close_started {
            if !self.child.try_wait().is_ok_and(|status| status.is_some()) {
                let _ = self.child.kill();
                let _ = self.child.wait();
            }
            return;
        }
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
pub fn main(args: &[OsString]) -> ExitCode {
    start(args, false, false)
}
pub(super) fn transport_main(args: &[OsString], tui_compat: bool) -> ExitCode {
    start(args, true, tui_compat)
}
fn start(args: &[OsString], transport: bool, tui_compat: bool) -> ExitCode {
    let c = match config(args) {
        Ok(mut c) => {
            c.transport = transport;
            c.tui_compat = tui_compat;
            if tui_compat {
                c.catalog = crate::model_selection::Catalog::load(&c.directory);
                c.base_catalog = crate::model_selection::Catalog::load_base(&c.directory);
            }
            for profile in c.locations.values_mut() {
                Arc::get_mut(profile).unwrap().transport = transport;
                Arc::get_mut(profile).unwrap().tui_compat = tui_compat;
                if tui_compat {
                    let profile = Arc::get_mut(profile).unwrap();
                    profile.catalog = crate::model_selection::Catalog::load(&profile.directory);
                    profile.base_catalog =
                        crate::model_selection::Catalog::load_base(&profile.directory);
                }
            }
            Arc::new(c)
        }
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
    let bridge = match Bridge::spawn(&c, db.clone()) {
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
    for profile_config in std::iter::once(c.as_ref()).chain(c.locations.values().map(Arc::as_ref)) {
        if let Some(profile) = &profile_config.formatter {
            match bridge.call(json!({"op":"instance.open","mode":"effect","directory":profile_config.directory,"plugins":[],"formatter":profile.config})).await {
                Ok(result) => match result["instance"].as_str() {
                    Some(instance) => { bridge.formatter_instances.insert(profile_config.directory.clone(), instance.to_owned()); },
                    None => { eprintln!("error: BRIDGE_FAILED"); return ExitCode::FAILURE; }
                },
                Err(_) => { eprintln!("error: BRIDGE_FAILED"); return ExitCode::FAILURE; }
            }
        }
    }
    // Release the pinned startup borrow before sharing the owned host.
    run_ready(c, db, bridge, input, early, transport).await
}
mod codemode;
mod command_invocation;
mod credential_storage;
mod execution;
mod filesystem_policy;
mod form;
mod formatter;
mod goal;
mod logical;
mod patch;
mod permission;
#[path = "agent/plugin_storage.rs"]
mod plugin_storage;
mod prepared_compaction;
mod read;
mod search;
mod shell;
mod shell_network;
mod shell_parse;
mod snapshot;
mod stateless;
#[path = "agent/storage_guard.rs"]
mod storage_guard;
mod usage;
mod write;
use execution::run_ready;

fn tool() -> Value {
    json!({"type":"function","function":{"name":"echo","description":"Echo transformed text","parameters":{"type":"object","properties":{"text":{"type":"string","maxLength":4096}},"required":["text"],"additionalProperties":false}}})
}
async fn execute(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    bridge: Arc<tokio::sync::Mutex<Bridge>>,
    client: Client,
    s: &str,
    item: &Value,
    progress: (
        Arc<AtomicU64>,
        opencode_rust::session_execution::CancelSignal,
    ),
) -> Result<()> {
    if c.provider_disabled {
        return Err("PROVIDER_DISABLED");
    }
    if c.logical {
        return logical::execute(c, db, bridge, client, s, item, progress).await;
    }
    let state = claim(&db.lock().unwrap(), s)?.ok_or("STORAGE_FAILED")?;
    let mut bytes = state["bytes"].as_u64().unwrap_or(0) as usize;
    let mut promotions = state["promotions"].as_u64().unwrap_or(0) as usize;
    let mut epoch_steps = state["epoch"].as_u64().unwrap_or(0);
    if state["phase"] == "done" {
        return Ok(());
    }
    let selected = selection(&db.lock().unwrap(), s)?;
    let instance = bridge.lock().await.instance(&c, &selected).await?;
    for step in state["steps"].as_u64().unwrap_or(0) + 1..=128 {
        if claim(&db.lock().unwrap(), s)?.is_some_and(|state| state["phase"] == "parked") {
            return Ok(());
        }
        if progress.1.is_cancelled() {
            return Err("INTERRUPTED");
        }
        if epoch_steps >= c.max_steps {
            return Err("LIMIT_EXCEEDED");
        }
        epoch_steps += 1;
        let messages = provider_messages(&db.lock().unwrap(), s, false, false, false)?;
        let mut body = json!({"model":c.model,"stream":true,"max_tokens":256,"messages":[],"tools":[tool()],"tool_choice":"auto"});
        body["tool_choice"] = match c.tool_policy.as_str() {
            "echo-once" if step == 1 => json!({"type":"function","function":{"name":"echo"}}),
            "none" | "echo-once" => json!("none"),
            _ => json!("auto"),
        };
        if let Some((prompt, completion)) = c.price_cap {
            body["provider"] = json!({"sort":"price","require_parameters":true,"allow_fallbacks":false,"max_price":{"prompt":prompt,"completion":completion,"request":0}});
        }
        let mut body = Json::from_value(&body);
        body.set("messages", Json::Array(messages));
        let mut request = client
            .post(c.url.clone())
            .header("content-type", "application/json")
            .body(body.compact());
        if let Some(key) = &c.key {
            request = request.bearer_auth(key);
        }
        {
            let db = db.lock().unwrap();
            db.execute_batch("SAVEPOINT attempt;")
                .map_err(|_| "STORAGE_FAILED")?;
            let saved = (|| {
                save_execution(
                    &db,
                    s,
                    &json!({"itemID":item,"status":"running","reason":null,"steps":step}),
                )?;
                let mut saved = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
                saved["steps"] = json!(step);
                saved["epoch"] = json!(epoch_steps);
                save_claim(&db, s, &saved)?;
                db.execute_batch("RELEASE attempt;")
                    .map_err(|_| "STORAGE_FAILED")
            })();
            if saved.is_err() {
                let _ = db.execute_batch("ROLLBACK TO attempt; RELEASE attempt;");
            }
            saved?;
        }
        progress.0.store(step, Ordering::SeqCst);
        let (content, calls, usage) = tokio::select! {
            result = tokio::time::timeout(
                Duration::from_millis(c.timeout),
                provider(request, s, item, step, (&mut bytes, None), &db, false),
            ) => result.map_err(|_| "PROVIDER_FAILED")?.map_err(|failure| failure.code)?,
            _ = progress.1.cancelled() => return Err("INTERRUPTED"),
        };
        if (c.tool_policy == "none" || c.tool_policy == "echo-once" && step > 1)
            && !calls.is_empty()
            || c.tool_policy == "echo-once" && step == 1 && calls.len() != 1
        {
            return Err("PROVIDER_PROTOCOL");
        }
        let mut assistant = json!({"role":"assistant","content":content,"tool_calls":calls});
        if let Some(usage) = usage {
            assistant["usage"] = usage;
        }
        if calls.is_empty() {
            let promoted = commit_span(&db, s, &mut promotions, vec![assistant], true)?;
            if !promoted.is_empty() {
                promoted_event(&db.lock().unwrap(), c.transport, s, item, &promoted, step)?;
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
        checkpoint_echo(&db.lock().unwrap(), s, vec![assistant.clone()], call)?;
        let mut bridge = bridge.lock().await;
        let mut request = json!({"op":"rpc.call","rpcID":"opencode.bridge.legacyTools","method":"execute","input":{"name":"echo","args":args,"context":{"sessionID":s,"messageID":item,"agent":"m2a","callID":call["id"]}}});
        if let Some(instance) = &instance {
            request["instance"] = json!(instance);
        }
        let output = bridge.echo_call(request, progress.1.clone()).await?;
        drop(bridge);
        let output = output["content"].as_str().ok_or("TOOL_FAILED")?;
        let promoted = commit_span(
            &db,
            s,
            &mut promotions,
            vec![
                assistant,
                json!({"role":"tool","content":output,"tool_call_id":call["id"],"name":"echo"}),
            ],
            false,
        )?;
        emit(
            json!({"event":"tool.completed","sessionID":s,"itemID":item,"step":step,"callID":call["id"],"name":"echo","content":output}),
        );
        if !promoted.is_empty() {
            promoted_event(&db.lock().unwrap(), c.transport, s, item, &promoted, step)?;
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
        let batch = initial_batch(
            &inbox(&db, s)?
                .into_iter()
                .filter(|v| v["delivery"] == "steer")
                .collect::<Vec<_>>(),
        );
        let parked = batch
            .first()
            .is_some_and(|item| matches!(item["type"].as_str(), Some("move" | "compaction")));
        let continuing_move = parked && !stop && batch[0]["type"] == "move";
        let batch = if parked { Vec::new() } else { batch };
        if *count + batch.len() > 32 {
            return Err("LIMIT_EXCEEDED");
        }
        if !batch.is_empty() {
            promote(&db, s, &batch, None)?;
            *count += batch.len();
        }
        let mut state = claim(&db, s)?.ok_or("STORAGE_FAILED")?;
        state["pendingEcho"] = Value::Null;
        state["promotions"] = json!(*count);
        if !batch.is_empty() {
            state["epoch"] = json!(0);
        }
        state["moveContinuation"] = json!(continuing_move);
        state["phase"] = json!(if parked {
            "parked"
        } else if stop && batch.is_empty() {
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
#[derive(Default)]
struct PartialStream {
    text: String,
    calls: Vec<Value>,
    eof: bool,
}

// Framing owns byte cursors; provider interpretation consumes complete UTF-8 lines.
#[derive(Default)]
struct ProviderLines {
    buffer: Vec<u8>,
    consumed: usize,
    search: usize,
}
impl ProviderLines {
    fn push(&mut self, chunk: &[u8]) {
        if self.consumed >= 65536 || self.consumed >= self.buffer.len() / 2 {
            self.buffer.drain(..self.consumed);
            self.search -= self.consumed;
            self.consumed = 0;
        }
        self.buffer.extend_from_slice(chunk);
    }
    fn next(&mut self) -> Result<Option<(&str, usize)>> {
        let Some(offset) = self.buffer[self.search..]
            .iter()
            .position(|byte| *byte == b'\n')
        else {
            self.search = self.buffer.len();
            return Ok(None);
        };
        let end = self.search + offset;
        let raw = &self.buffer[self.consumed..=end];
        self.consumed = end + 1;
        self.search = self.consumed;
        let line = std::str::from_utf8(&raw[..raw.len() - 1])
            .map_err(|_| "PROVIDER_PROTOCOL")?
            .trim_end_matches('\r');
        Ok(Some((line, raw.len())))
    }
    fn pending(&self) -> usize {
        self.buffer.len() - self.consumed
    }
}

async fn provider(
    request: reqwest::RequestBuilder,
    s: &str,
    item: &Value,
    step: u64,
    progress: (&mut usize, Option<&mut PartialStream>),
    db: &Arc<Mutex<Connection>>,
    logical: bool,
) -> std::result::Result<(String, Vec<Value>, Option<Value>), Failure> {
    let (bytes, mut partial) = progress;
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
        let mut failure = Failure::new(
            "PROVIDER_FAILED",
            retry::classify(Some(status), &message, &raw, decoded.as_ref()),
            headers,
            true,
        );
        failure.status = Some(status);
        return Err(failure);
    }
    let mut lines = ProviderLines::default();
    let mut data_bytes = 0;
    let mut total = 0;
    let mut content = String::new();
    let mut calls = Vec::<Value>::new();
    let mut finish: Option<String> = None;
    let mut accounting = false;
    let mut usage = None;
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
        lines.push(&chunk);
        while let Some((line, line_bytes)) = lines.next()? {
            event_bytes += line_bytes;
            if event_bytes > 65536 {
                return Err(Failure::terminal("LIMIT_EXCEEDED"));
            }
            if !line.is_empty() {
                if let Some(v) = line.strip_prefix("data:") {
                    let value = v.strip_prefix(' ').unwrap_or(v);
                    data_bytes += value.len();
                    data.push(value.into());
                }
                if data_bytes > 65536 {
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
            data_bytes = 0;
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
                let mut failure = Failure::new(
                    "PROVIDER_PROTOCOL",
                    retry::classify(status, message, &event, Some(&v)),
                    Default::default(),
                    content.is_empty() && !tool_started(&calls),
                );
                failure.status = status;
                return Err(failure);
            }
            let choices = v["choices"].as_array().ok_or("PROVIDER_PROTOCOL")?;
            if let Some(snapshot) = v
                .get("usage")
                .filter(|value| value.is_object())
                .or_else(|| {
                    choices
                        .first()
                        .and_then(|choice| choice.get("usage"))
                        .filter(|value| value.is_object())
                })
            {
                usage = Some(usage::normalize(snapshot));
            }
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
                if let Some(span) = partial.as_deref_mut() {
                    span.text = content.clone();
                }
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
            if let Some(span) = partial.as_deref_mut() {
                span.calls = calls.clone();
            }
            if let Some(reason) = choice["finish_reason"].as_str() {
                if !["stop", "tool_calls"].contains(&reason) {
                    return Err(Failure::terminal("PROVIDER_PROTOCOL"));
                }
                finish = Some(reason.to_owned());
            }
        }
        if lines.pending() > 65536 {
            return Err(Failure::terminal("LIMIT_EXCEEDED"));
        }
    }
    if logical && !done {
        if let Some(span) = partial {
            span.eof = true;
        }
        return Err(Failure::new(
            "PROVIDER_PROTOCOL",
            Class::Unknown,
            headers,
            content.is_empty() && !tool_started(&calls),
        ));
    }
    if !done
        || lines.pending() != 0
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
    Ok((content, calls, usage))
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
