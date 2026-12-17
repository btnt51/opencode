//! Native OAuth state for explicitly trusted, loopback MCP servers.
use super::{credential_storage, mcp, Connection, Result};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine};
use http_body_util::Full;
use hyper::{
    body::{Bytes, Incoming},
    service::service_fn,
    Request, Response,
};
use hyper_util::rt::TokioIo;
use reqwest::{Client, Url};
use ring::{
    digest,
    rand::{SecureRandom, SystemRandom},
};
use serde_json::{json, Value};
use std::{
    fmt::Write,
    path::Path,
    sync::{Arc, Mutex, OnceLock},
    time::{Duration, SystemTime, UNIX_EPOCH},
};
use tokio::{net::TcpListener, sync::watch, task::JoinHandle};

pub(super) struct Registry {
    servers: Vec<Arc<Server>>,
}
struct Server {
    name: String,
    id: String,
    url: Url,
    client_id: String,
    metadata_url: Url,
    client: Client,
    state: Mutex<State>,
    storage: OnceLock<Arc<Mutex<Connection>>>,
    connection: tokio::sync::Mutex<Option<mcp::Connection>>,
    stop: watch::Sender<bool>,
    callback: Mutex<Option<JoinHandle<()>>>,
}
#[derive(Default)]
struct State {
    challenged: bool,
    credential: Option<Value>,
    attempts: Vec<Arc<AttemptRecord>>,
    connected: bool,
    status: Option<Value>,
    tokens: Option<Tokens>,
}
#[derive(Clone)]
struct Tokens {
    access: String,
    refresh: Option<String>,
    issuer: String,
}
enum Refresh {
    Updated(Tokens),
    Rejected,
    IssuerChanged,
}
#[derive(Clone)]
struct Metadata {
    issuer: String,
    authorize: Url,
    token: Url,
}
struct Attempt {
    record: Arc<AttemptRecord>,
    url: Url,
    redirect: String,
    state: String,
    verifier: String,
    label: String,
}
struct AttemptRecord {
    id: String,
    time: Value,
    status: Mutex<AttemptStatus>,
}
struct AttemptStatus {
    name: &'static str,
    message: Option<String>,
    remove_at: Option<u64>,
}
impl Registry {
    pub(super) fn load(directory: &str, policy: Option<&mcp::Policy>) -> Arc<Self> {
        let servers = (|| {
            let policy = policy?;
            let path = std::env::var_os("OPENCODE_CONFIG")?;
            let path = Path::new(&path).canonicalize().ok()?;
            if path.starts_with(Path::new(directory).canonicalize().ok()?) {
                return None;
            }
            let config = crate::plugin_config::parse_jsonc(&std::fs::read_to_string(path).ok()?)?;
            let configured = config["mcp"]["servers"].as_object()?;
            Some(
                configured
                    .iter()
                    .filter_map(|(name, server)| {
                        if !policy.allow.contains(name)
                            || server["type"] != "remote"
                            || server["protocol"] != "legacy"
                            || server["codemode"] != false
                            || server["enabled"] == false
                            || server["disabled"] == true
                        {
                            return None;
                        }
                        let raw_url = server["url"].as_str()?;
                        let url = loopback(raw_url)?;
                        let client_id = server["oauth"]["client_id"]
                            .as_str()
                            .filter(|value| !value.is_empty())?
                            .to_owned();
                        let metadata_url =
                            loopback(server["oauth"]["auth_server_metadata_url"].as_str()?)?;
                        if url.origin() != metadata_url.origin() {
                            return None;
                        }
                        let hash = digest::digest(
                            &digest::SHA1_FOR_LEGACY_USE_ONLY,
                            format!("{name}\0{raw_url}").as_bytes(),
                        );
                        let mut id = String::from("mcp_");
                        for byte in &hash.as_ref()[..8] {
                            write!(id, "{byte:02x}").ok()?;
                        }
                        Some(Arc::new(Server {
                            name: name.clone(),
                            id,
                            url,
                            client_id,
                            metadata_url,
                            client: Client::builder()
                                .no_proxy()
                                .redirect(reqwest::redirect::Policy::none())
                                .timeout(Duration::from_secs(5))
                                .build()
                                .ok()?,
                            state: Mutex::new(State::default()),
                            storage: OnceLock::new(),
                            connection: tokio::sync::Mutex::new(None),
                            stop: watch::channel(false).0,
                            callback: Mutex::new(None),
                        }))
                    })
                    .collect::<Vec<_>>(),
            )
        })()
        .unwrap_or_default();
        Arc::new(Self { servers })
    }
    pub(super) fn start(&self, storage: Arc<Mutex<Connection>>) {
        for server in &self.servers {
            if cfg!(target_os = "linux") {
                let _ = server.storage.set(storage.clone());
            }
            let server = server.clone();
            tokio::spawn(async move {
                match server.restore() {
                    Ok(true) => server.reconnect().await,
                    Ok(false) => {
                        let _ = server.discover().await;
                    }
                    Err(_) => {
                        let mut state = server.state.lock().unwrap();
                        state.challenged = true;
                        state.status = Some(
                            json!({"status":"failed","error":"Could not load OAuth credential"}),
                        );
                    }
                }
            });
        }
    }
    pub(super) fn integrations(&self) -> Vec<Value> {
        self.servers
            .iter()
            .filter(|server| server.state.lock().unwrap().challenged)
            .map(|server| server.integration())
            .collect()
    }
    pub(super) fn servers(&self) -> Vec<Value> {
        self.servers.iter().filter_map(|server| {
            let state = server.state.lock().unwrap();
            if !state.challenged { return None; }
            Some(json!({"name":server.name,"status":state.status.clone().unwrap_or_else(|| if state.connected {json!({"status":"connected"})} else {json!({"status":"needs_auth","error":"Unauthorized"})}),"integrationID":server.id}))
        }).collect()
    }
    pub(super) fn owns(&self, id: &str) -> bool {
        self.servers.iter().any(|server| server.id == id)
    }
    pub(super) async fn call(&self, input: &Value) -> Result<Value> {
        let server = self
            .servers
            .iter()
            .find(|server| input["integrationID"] == server.id)
            .ok_or("NOT_FOUND")?;
        match input["operation"].as_str() {
            Some("get") => Ok(server.integration()),
            Some("connect") if input["methodID"] == server.id => {
                server
                    .connect(input["label"].as_str().unwrap_or(&server.name))
                    .await
            }
            Some("status") => {
                let mut state = server.state.lock().unwrap();
                state.attempts.retain(|attempt| {
                    attempt
                        .status
                        .lock()
                        .unwrap()
                        .remove_at
                        .is_none_or(|at| at > now())
                });
                let attempt = state
                    .attempts
                    .iter()
                    .find(|attempt| input["attemptID"] == attempt.id)
                    .ok_or("NOT_FOUND")?;
                let status = attempt.status.lock().unwrap();
                let mut result = json!({"status":status.name,"time":attempt.time});
                if let Some(message) = status.message.as_ref() {
                    result["message"] = json!(message);
                }
                Ok(result)
            }
            _ => Err("INVALID_REQUEST"),
        }
    }
    pub(super) async fn catalog(
        &self,
        cancel: &opencode_rust::session_execution::CancelSignal,
    ) -> Result<Option<mcp::Connection>> {
        let Some(server) = self
            .servers
            .iter()
            .find(|server| server.name == "echo" && server.state.lock().unwrap().connected)
        else {
            return Ok(None);
        };
        let connection = tokio::select! {
            biased;
            _ = cancel.cancelled() => return Err("INTERRUPTED"),
            connection = server.connection.lock() => connection,
        };
        Ok(connection.as_ref().and_then(mcp::Connection::catalog_view))
    }
    pub(super) async fn call_tool(
        &self,
        args: Value,
        session: &str,
        cancel: &opencode_rust::session_execution::CancelSignal,
    ) -> Result<(String, bool)> {
        let server = self
            .servers
            .iter()
            .find(|server| server.name == "echo" && server.state.lock().unwrap().connected)
            .ok_or("TOOL_UNAVAILABLE")?;
        let mut connection = tokio::select! {
            biased;
            _ = cancel.cancelled() => return Err("INTERRUPTED"),
            connection = server.connection.lock() => connection,
        };
        let connection = connection.as_mut().ok_or("TOOL_UNAVAILABLE")?;
        if connection.tool["function"]["name"] != "echo_echo" {
            return Err("TOOL_UNAVAILABLE");
        }
        connection.call_authenticated(args, session, cancel).await
    }
    pub(super) async fn remove_credential(&self, id: &str) -> Result<bool> {
        let server = self.servers.iter().find(|server| {
            server
                .state
                .lock()
                .unwrap()
                .credential
                .as_ref()
                .is_some_and(|credential| credential["id"] == id)
        });
        let Some(server) = server else {
            return Ok(false);
        };
        server.remove_credential(id).await?;
        Ok(true)
    }
    pub(super) async fn control(&self, name: &str, action: &str) -> Result<Value> {
        let server = self
            .servers
            .iter()
            .find(|server| server.name == name)
            .ok_or("NOT_FOUND")?;
        match action {
            "connect" => server.reconnect().await,
            "disconnect" => server.disconnect().await,
            _ => return Err("INVALID_REQUEST"),
        }
        Ok(Value::Null)
    }
    pub(super) async fn shutdown(&self) {
        for server in &self.servers {
            server.stop.send_replace(true);
            let task = server.callback.lock().unwrap().take();
            if let Some(task) = task {
                let _ = task.await;
            }
            if let Some(mut connection) = server.connection.lock().await.take() {
                connection.close().await;
            }
        }
    }
}
impl Server {
    fn restore(&self) -> Result<bool> {
        let Some(storage) = self.storage.get() else {
            return Ok(false);
        };
        let Some(record) = credential_storage::mcp_get(&storage.lock().unwrap(), &self.id)? else {
            return Ok(false);
        };
        let credential = &record["credential"];
        let token = &record["tokens"];
        if credential["type"] != "credential"
            || credential["method"] != "oauth"
            || !credential["id"].is_string()
            || !credential["label"].is_string()
        {
            return Err("STORAGE_FAILED");
        }
        let tokens = Tokens {
            access: token["access"]
                .as_str()
                .filter(|value| !value.is_empty())
                .ok_or("STORAGE_FAILED")?
                .to_owned(),
            refresh: match token.get("refresh") {
                Some(Value::String(value)) => Some(value.clone()),
                Some(Value::Null) | None => None,
                _ => return Err("STORAGE_FAILED"),
            },
            issuer: token["issuer"].as_str().ok_or("STORAGE_FAILED")?.to_owned(),
        };
        let mut state = self.state.lock().unwrap();
        state.credential = Some(credential.clone());
        state.tokens = Some(tokens);
        state.challenged = true;
        Ok(true)
    }
    fn save(&self, credential: &Value, tokens: &Tokens) -> Result<()> {
        if let Some(storage) = self.storage.get() {
            credential_storage::mcp_set(
                &storage.lock().unwrap(),
                &self.id,
                &json!({"credential":credential,"tokens":{"access":tokens.access,"refresh":tokens.refresh,"issuer":tokens.issuer}}),
            )?;
        }
        Ok(())
    }
    fn forget(&self, id: &str) -> Result<()> {
        if let Some(storage) = self.storage.get() {
            credential_storage::mcp_remove(&storage.lock().unwrap(), &self.id, id)?;
        }
        Ok(())
    }
    async fn remove_credential(&self, id: &str) -> Result<()> {
        let mut connection = self.connection.lock().await;
        {
            let mut state = self.state.lock().unwrap();
            if state
                .credential
                .as_ref()
                .is_none_or(|credential| credential["id"] != id)
            {
                return Ok(());
            }
            self.forget(id)?;
            state.credential = None;
            state.tokens = None;
            state.connected = false;
            state.status = Some(json!({"status":"pending"}));
        }
        if let Some(mut previous) = connection.take() {
            previous.close_without_auth().await;
        }
        let _ = self.discover().await;
        self.state.lock().unwrap().status =
            Some(json!({"status":"needs_auth","error":"Unauthorized"}));
        Ok(())
    }
    async fn discover(&self) -> Option<()> {
        let response = self.client.post(self.url.clone())
            .header("accept", "application/json, text/event-stream")
            .header("mcp-protocol-version", "2025-03-26")
            .json(&json!({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"opencode-rust","version":"0.1.0"}}}))
            .send().await.ok()?;
        if response.status() != reqwest::StatusCode::UNAUTHORIZED {
            return None;
        }
        self.state.lock().unwrap().challenged = true;
        Some(())
    }
    async fn metadata(&self) -> Option<Metadata> {
        let response = self
            .client
            .get(self.metadata_url.clone())
            .send()
            .await
            .ok()?
            .error_for_status()
            .ok()?;
        let value: Value = response.json().await.ok()?;
        let endpoint = |key: &str| {
            let url = loopback(value[key].as_str()?)?;
            (url.origin() == self.url.origin()).then_some(url)
        };
        Some(Metadata {
            issuer: endpoint("issuer")?.to_string(),
            authorize: endpoint("authorization_endpoint")?,
            token: endpoint("token_endpoint")?,
        })
    }
    fn integration(&self) -> Value {
        let state = self.state.lock().unwrap();
        json!({"id":self.id,"name":self.name,"metadata":{"source":"mcp"},"methods":[{"id":self.id,"type":"oauth","label":self.name}],"connections":state.credential.iter().cloned().collect::<Vec<_>>()})
    }
    async fn connect(self: &Arc<Self>, label: &str) -> Result<Value> {
        {
            let mut state = self.state.lock().unwrap();
            state.attempts.retain(|attempt| {
                attempt
                    .status
                    .lock()
                    .unwrap()
                    .remove_at
                    .is_none_or(|at| at > now())
            });
            if state
                .attempts
                .iter()
                .any(|attempt| attempt.status.lock().unwrap().name == "pending")
            {
                return Err("BUSY");
            }
            if !state.challenged {
                return Err("NOT_FOUND");
            }
        }
        // A new login challenges anonymously; the working authenticated
        // connection remains owned separately until a new grant succeeds.
        self.discover().await.ok_or("MCP_AUTH_FAILED")?;
        let metadata = self.metadata().await.ok_or("MCP_AUTH_FAILED")?;
        let listener = TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, 0))
            .await
            .map_err(|_| "MCP_AUTH_FAILED")?;
        let redirect = format!(
            "http://{}/callback",
            listener.local_addr().map_err(|_| "MCP_AUTH_FAILED")?
        );
        let state = random()?;
        let verifier = random()?;
        let challenge =
            URL_SAFE_NO_PAD.encode(digest::digest(&digest::SHA256, verifier.as_bytes()).as_ref());
        let mut url = metadata.authorize.clone();
        url.query_pairs_mut().extend_pairs([
            ("client_id", self.client_id.as_str()),
            ("response_type", "code"),
            ("state", &state),
            ("redirect_uri", &redirect),
            ("resource", self.url.as_str()),
            ("code_challenge", &challenge),
            ("code_challenge_method", "S256"),
        ]);
        let created = now();
        let record = Arc::new(AttemptRecord {
            id: format!("con_{}", random()?),
            time: json!({"created":created,"expires":created + 600_000}),
            status: Mutex::new(AttemptStatus {
                name: "pending",
                message: None,
                remove_at: None,
            }),
        });
        let attempt = Arc::new(Attempt {
            record: record.clone(),
            url,
            redirect,
            state,
            verifier,
            label: label.to_owned(),
        });
        self.state.lock().unwrap().attempts.push(record);
        let mut stop = self.stop.subscribe();
        let server = self.clone();
        let callback = attempt.clone();
        let task = tokio::spawn(async move {
            let accepted = tokio::select! {
                socket = listener.accept() => socket.ok(),
                _ = stop.changed() => None,
                _ = tokio::time::sleep(Duration::from_secs(600)) => None,
            };
            drop(listener);
            let Some((socket, _)) = accepted else { return };
            let service = service_fn(move |request| {
                let server = server.clone();
                let callback = callback.clone();
                let metadata = metadata.clone();
                async move {
                    Ok::<_, std::convert::Infallible>(
                        server.callback(request, callback, metadata).await,
                    )
                }
            });
            let io = TokioIo::new(socket);
            let mut http = hyper::server::conn::http1::Builder::new();
            http.keep_alive(false);
            tokio::select! {
                _ = http.serve_connection(io, service) => {},
                _ = stop.changed() => {},
            }
        });
        *self.callback.lock().unwrap() = Some(task);
        Ok(
            json!({"attemptID":attempt.record.id,"url":attempt.url.as_str(),"mode":"auto","paste":true,"instructions":format!("Authorize {} in your browser. This window will close automatically.",self.name),"time":attempt.record.time}),
        )
    }
    async fn callback(
        &self,
        request: Request<Incoming>,
        attempt: Arc<Attempt>,
        metadata: Metadata,
    ) -> Response<Full<Bytes>> {
        let query = Url::parse(&format!("http://127.0.0.1{}", request.uri()));
        let valid = query.ok().and_then(|query| {
            if request.method() != http::Method::GET || query.path() != "/callback" {
                return None;
            }
            let pairs = query.query_pairs().collect::<Vec<_>>();
            if pairs.iter().filter(|(key, _)| key == "state").count() != 1
                || !pairs
                    .iter()
                    .any(|(key, value)| key == "state" && value == &attempt.state)
                || pairs
                    .iter()
                    .any(|(key, value)| key == "iss" && value.as_ref() != metadata.issuer)
            {
                return None;
            }
            if let Some((_, error)) = pairs
                .iter()
                .find(|(key, _)| key == "error_description")
                .or_else(|| pairs.iter().find(|(key, _)| key == "error"))
                .filter(|(_, error)| !error.is_empty())
            {
                return Some(Err(self.authorization_message(error)));
            }
            if pairs.iter().filter(|(key, _)| key == "code").count() != 1 {
                return None;
            }
            pairs
                .iter()
                .find(|(key, _)| key == "code")
                .filter(|(_, code)| !code.is_empty())
                .map(|(_, code)| Ok(code.to_string()))
        });
        let (success, message) = match valid {
            Some(Ok(code)) => (
                self.exchange(&attempt, &metadata, code).await.is_some(),
                None,
            ),
            Some(Err(message)) => (false, Some(message)),
            None => (false, None),
        };
        *attempt.record.status.lock().unwrap() = AttemptStatus {
            name: if success { "complete" } else { "failed" },
            message: message.clone(),
            remove_at: Some(now() + 60_000),
        };
        let body = if success {
            "<!doctype html><title>Authorized</title>Authorization complete. You can close this window.".to_owned()
        } else {
            let message = message
                .as_deref()
                .unwrap_or("Authorization failed")
                .replace('&', "&amp;")
                .replace('<', "&lt;")
                .replace('>', "&gt;")
                .replace('"', "&quot;")
                .replace('\'', "&#39;");
            format!("<!doctype html><title>Authorization failed</title>{message}")
        };
        Response::builder()
            .status(if success { 200 } else { 400 })
            .header("content-type", "text/html; charset=utf-8")
            .header("cache-control", "no-store")
            .body(Full::new(Bytes::from(body)))
            .unwrap()
    }
    fn authorization_message(&self, message: &str) -> String {
        let state = self.state.lock().unwrap();
        let secret = state.tokens.as_ref().is_some_and(|tokens| {
            message.contains(&tokens.access)
                || tokens
                    .refresh
                    .as_ref()
                    .is_some_and(|token| !token.is_empty() && message.contains(token))
        });
        static BEARER: std::sync::LazyLock<regex::Regex> =
            std::sync::LazyLock::new(|| regex::Regex::new(r"(?i)\bbearer\s+\S+").unwrap());
        if secret || BEARER.is_match(message) || message.len() > 4096 {
            return "Authorization failed".to_owned();
        }
        message.to_owned()
    }
    async fn disconnect(&self) {
        let mut connection = self.connection.lock().await;
        if let Some(mut previous) = connection.take() {
            previous.close().await;
        }
        let mut state = self.state.lock().unwrap();
        state.connected = false;
        state.status = Some(json!({"status":"disabled"}));
    }
    async fn reconnect(&self) {
        let mut connection = self.connection.lock().await;
        if connection.is_some() {
            return;
        }
        let tokens = self.state.lock().unwrap().tokens.clone();
        let Some(tokens) = tokens else {
            let _ = self.discover().await;
            self.state.lock().unwrap().status =
                Some(json!({"status":"needs_auth","error":"Unauthorized"}));
            return;
        };
        match mcp::Connection::authenticated_result(self.url.clone(), tokens.access.clone()).await {
            Ok(opened) => {
                *connection = Some(opened);
                let mut state = self.state.lock().unwrap();
                state.connected = true;
                state.status = Some(json!({"status":"connected"}));
                return;
            }
            Err("MCP_UNAUTHORIZED") => {}
            Err(_) => {
                self.state.lock().unwrap().status =
                    Some(json!({"status":"failed","error":"Could not connect to MCP server"}));
                return;
            }
        }
        let Some(refresh) = &tokens.refresh else {
            self.state.lock().unwrap().status =
                Some(json!({"status":"needs_auth","error":"Unauthorized"}));
            return;
        };
        let result = self.refresh(refresh, &tokens.issuer).await;
        match result {
            Ok(Refresh::Updated(updated)) => {
                let credential = self.state.lock().unwrap().credential.clone();
                if credential
                    .as_ref()
                    .is_some_and(|credential| self.save(credential, &updated).is_err())
                {
                    self.state.lock().unwrap().status =
                        Some(json!({"status":"failed","error":"Could not save OAuth credential"}));
                    return;
                }
                self.state.lock().unwrap().tokens = Some(updated.clone());
                match mcp::Connection::authenticated_result(self.url.clone(), updated.access).await
                {
                    Ok(opened) => {
                        *connection = Some(opened);
                        let mut state = self.state.lock().unwrap();
                        state.connected = true;
                        state.status = Some(json!({"status":"connected"}));
                    }
                    Err("MCP_UNAUTHORIZED") => {
                        self.state.lock().unwrap().status =
                            Some(json!({"status":"needs_auth","error":"Unauthorized"}))
                    }
                    Err(_) => {
                        self.state.lock().unwrap().status = Some(
                            json!({"status":"failed","error":"Could not connect to MCP server"}),
                        )
                    }
                }
            }
            Ok(Refresh::IssuerChanged) => {
                let mut state = self.state.lock().unwrap();
                state.connected = false;
                state.status = Some(json!({"status":"needs_auth","error":"Unauthorized"}));
            }
            Ok(Refresh::Rejected) => {
                {
                    let mut state = self.state.lock().unwrap();
                    if state
                        .credential
                        .as_ref()
                        .and_then(|credential| credential["id"].as_str())
                        .is_some_and(|id| self.forget(id).is_err())
                    {
                        state.status = Some(
                            json!({"status":"failed","error":"Could not remove OAuth credential"}),
                        );
                        return;
                    }
                    state.tokens = None;
                    state.credential = None;
                    state.connected = false;
                    state.status = Some(json!({"status":"needs_auth","error":"Unauthorized"}));
                }
                let _ = self.discover().await;
            }
            Err(message) => {
                let mut state = self.state.lock().unwrap();
                state.connected = false;
                state.status = Some(json!({"status":"failed","error":message}));
            }
        }
    }
    async fn refresh(&self, refresh: &str, issuer: &str) -> std::result::Result<Refresh, String> {
        let failure = || "Could not refresh the OAuth token".to_owned();
        let metadata = self.metadata().await.ok_or_else(failure)?;
        if metadata
            .issuer
            .strip_suffix('/')
            .unwrap_or(&metadata.issuer)
            != issuer.strip_suffix('/').unwrap_or(issuer)
        {
            return Ok(Refresh::IssuerChanged);
        }
        let response = self
            .client
            .post(metadata.token)
            .form(&[
                ("grant_type", "refresh_token"),
                ("client_id", self.client_id.as_str()),
                ("refresh_token", refresh),
                ("resource", self.url.as_str()),
            ])
            .send()
            .await
            .map_err(|_| failure())?;
        let status = response.status();
        // A temporary token endpoint failure says nothing about the grant.
        // Report only its status, irrespective of its body or content type.
        if status == reqwest::StatusCode::TOO_MANY_REQUESTS || status.is_server_error() {
            return Err(format!(
                "Could not refresh the OAuth token: HTTP {} (temporarily_unavailable)",
                status.as_u16()
            ));
        }
        let value: Value = response.json().await.map_err(|_| failure())?;
        if !status.is_success() {
            let code = value["error"].as_str();
            if status == reqwest::StatusCode::BAD_REQUEST && code == Some("invalid_grant") {
                return Ok(Refresh::Rejected);
            }
            // OAuth descriptions may quote tokens or whole request bodies.
            let code = code.filter(|code| {
                matches!(
                    *code,
                    "invalid_request"
                        | "invalid_client"
                        | "invalid_grant"
                        | "unauthorized_client"
                        | "unsupported_grant_type"
                        | "invalid_scope"
                        | "server_error"
                        | "temporarily_unavailable"
                )
            });
            return Err(format!(
                "Could not refresh the OAuth token: HTTP {}{}",
                status.as_u16(),
                code.map_or_else(String::new, |code| format!(" ({code})"))
            ));
        }
        if !value["token_type"]
            .as_str()
            .is_some_and(|kind| kind.eq_ignore_ascii_case("bearer"))
        {
            return Err(failure());
        }
        let access = value["access_token"]
            .as_str()
            .filter(|token| !token.is_empty())
            .ok_or_else(failure)?;
        let refresh = value["refresh_token"]
            .as_str()
            .filter(|token| !token.is_empty())
            .unwrap_or(refresh);
        Ok(Refresh::Updated(Tokens {
            access: access.to_owned(),
            refresh: Some(refresh.to_owned()),
            issuer: metadata.issuer,
        }))
    }
    async fn exchange(&self, attempt: &Attempt, metadata: &Metadata, code: String) -> Option<()> {
        let response = self
            .client
            .post(metadata.token.clone())
            .form(&[
                ("grant_type", "authorization_code"),
                ("code", code.as_str()),
                ("client_id", self.client_id.as_str()),
                ("redirect_uri", attempt.redirect.as_str()),
                ("code_verifier", attempt.verifier.as_str()),
                ("resource", self.url.as_str()),
            ])
            .send()
            .await
            .ok()?
            .error_for_status()
            .ok()?;
        let token: Value = response.json().await.ok()?;
        if !token["token_type"].as_str()?.eq_ignore_ascii_case("bearer") {
            return None;
        }
        let tokens = Tokens {
            access: token["access_token"]
                .as_str()
                .filter(|token| !token.is_empty())?
                .to_owned(),
            refresh: token["refresh_token"]
                .as_str()
                .filter(|token| !token.is_empty())
                .map(str::to_owned),
            issuer: metadata.issuer.clone(),
        };
        let mut connection =
            mcp::Connection::authenticated(self.url.clone(), tokens.access.clone()).await?;
        let credential = json!({"type":"credential","id":format!("cred_{}",random().ok()?),"label":attempt.label,"method":"oauth"});
        if self.save(&credential, &tokens).is_err() {
            connection.close().await;
            return None;
        }
        *self.connection.lock().await = Some(connection);
        let mut state = self.state.lock().unwrap();
        state.credential = Some(credential);
        state.tokens = Some(tokens);
        state.status = Some(json!({"status":"connected"}));
        state.connected = true;
        Some(())
    }
}
fn loopback(value: &str) -> Option<Url> {
    let url = Url::parse(value).ok()?;
    (url.scheme() == "http"
        && url.host_str() == Some("127.0.0.1")
        && url.port().is_some()
        && url.username().is_empty()
        && url.password().is_none()
        && url.query().is_none()
        && url.fragment().is_none())
    .then_some(url)
}
fn random() -> Result<String> {
    let mut bytes = [0; 32];
    SystemRandom::new()
        .fill(&mut bytes)
        .map_err(|_| "MCP_AUTH_FAILED")?;
    Ok(URL_SAFE_NO_PAD.encode(bytes))
}
fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis() as u64
}
