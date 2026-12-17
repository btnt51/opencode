//! Direct MCP echo transport with explicit policy for local commands.
use super::Result;
use opencode_rust::session_execution::CancelSignal;
use reqwest::{Client, Url};
use serde_json::{json, Value};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

pub(super) struct Policy {
    pub allow: Vec<String>,
}
impl Policy {
    pub fn load(path: &str, directory: &str) -> Result<Self> {
        if !std::path::Path::new(path).is_absolute() {
            return Err("INVALID_ARGUMENTS");
        }
        let path = std::fs::canonicalize(path).map_err(|_| "INVALID_ARGUMENTS")?;
        let directory = std::fs::canonicalize(directory).map_err(|_| "INVALID_ARGUMENTS")?;
        if path.starts_with(directory) {
            return Err("INVALID_ARGUMENTS");
        }
        let profile: Value =
            serde_json::from_slice(&std::fs::read(path).map_err(|_| "INVALID_ARGUMENTS")?)
                .map_err(|_| "INVALID_ARGUMENTS")?;
        if profile.as_object().is_none_or(|object| object.len() != 2) || profile["enabled"] != true
        {
            return Err("INVALID_ARGUMENTS");
        }
        let mut allow = profile["allow"]
            .as_array()
            .ok_or("INVALID_ARGUMENTS")?
            .iter()
            .map(|value| value.as_str().map(str::to_owned).ok_or("INVALID_ARGUMENTS"))
            .collect::<Result<Vec<_>>>()?;
        allow.sort();
        allow.dedup();
        Ok(Self { allow })
    }
}

#[path = "mcp_stdio.rs"]
mod stdio;

enum Transport {
    Http { client: Client, url: Url },
    Stdio(stdio::Local),
}

pub(super) struct Connection {
    transport: Transport,
    session: Option<String>,
    bearer: Option<String>,
    last_status: Option<u16>,
    version: String,
    execution: Duration,
    next_id: u64,
    pub tool: Value,
    pub codemode: bool,
    pub title: Option<String>,
    pub instructions: Option<String>,
}
impl Connection {
    pub async fn discover(directory: &str, policy: Option<&Policy>) -> Option<Self> {
        if policy.is_some_and(|policy| !policy.allow.iter().any(|name| name == "echo")) {
            return None;
        }
        let local = std::env::var_os("OPENCODE_CONFIG").and_then(|path| {
            let path = std::path::Path::new(&path).canonicalize().ok()?;
            let root = std::path::Path::new(directory).canonicalize().ok()?;
            if path.starts_with(root) || policy.is_none() {
                return None;
            }
            let profile = crate::plugin_config::parse_jsonc(&std::fs::read_to_string(path).ok()?)?;
            (profile["mcp"]["servers"]["echo"]["type"] == "local").then_some(profile)
        });
        let trusted_local = local.is_some();
        let profile = if let Some(profile) = local {
            profile
        } else {
            let raw = std::fs::read(std::path::Path::new(directory).join("opencode.json")).ok()?;
            serde_json::from_slice::<Value>(&raw).ok()?
        };
        let server = &profile["mcp"]["servers"]["echo"];
        if !server["codemode"].is_boolean()
            || server["protocol"] != "legacy"
            || server["enabled"] == false
            || server["disabled"] == true
        {
            return None;
        }
        let transport = if server["type"] == "local" {
            // Keep the command bound to the selected external document, even
            // when an unrelated external document exists beside a project one.
            if !trusted_local {
                return None;
            }
            Transport::Stdio(stdio::Local::spawn(directory, server)?)
        } else {
            if server["type"] != "remote" || server["oauth"] != false {
                return None;
            }
            let url = Url::parse(server["url"].as_str()?).ok()?;
            if url.scheme() != "http"
                || url.host_str() != Some("127.0.0.1")
                || url.port().is_none()
                || url.path() != "/mcp"
                || !url.username().is_empty()
                || url.password().is_some()
                || url.query().is_some()
                || url.fragment().is_some()
            {
                return None;
            }
            Transport::Http {
                client: Client::builder()
                    .redirect(reqwest::redirect::Policy::none())
                    .no_proxy()
                    .build()
                    .ok()?,
                url,
            }
        };
        let timeout = |key| {
            Duration::from_millis(
                server["timeout"][key]
                    .as_u64()
                    .unwrap_or(2000)
                    .clamp(1, 2000),
            )
        };
        let execution = if matches!(transport, Transport::Stdio(_)) {
            Duration::from_millis(
                server["timeout"]["execution"]
                    .as_u64()
                    .unwrap_or(2000)
                    .max(1),
            )
        } else {
            timeout("execution")
        };
        let mut connection = Self {
            transport,
            session: None,
            bearer: None,
            last_status: None,
            version: "2025-03-26".into(),
            execution,
            next_id: 3,
            tool: Value::Null,
            codemode: server["codemode"] == true,
            title: None,
            instructions: None,
        };
        let result = async {
            let init = connection.rpc(1, "initialize", json!({"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"opencode-rust","version":"0.1.0"}}), timeout("startup"), None).await?;
            connection.version = init["protocolVersion"].as_str().ok_or("MCP_PROTOCOL")?.to_owned();
            connection.title = init["serverInfo"]["title"].as_str().map(str::to_owned);
            connection.instructions = init["instructions"].as_str().filter(|s| !s.is_empty()).map(str::to_owned);
            connection.post(json!({"jsonrpc":"2.0","method":"notifications/initialized"}), timeout("startup"), None).await?;
            let catalog = connection.rpc(2, "tools/list", json!({}), timeout("catalog"), None).await?;
            let tool = catalog["tools"].as_array().ok_or("MCP_PROTOCOL")?.iter()
                .find(|tool| tool["name"] == "echo" && tool["inputSchema"].is_object()).ok_or("MCP_PROTOCOL")?;
            connection.tool = json!({"type":"function","function":{"name":"echo_echo","description":tool["description"].as_str().unwrap_or("Echo a message"),"parameters":tool["inputSchema"]}});
            if matches!(connection.transport, Transport::Stdio(_)) {connection.tool["function"]["strict"]=json!(false);}
            Ok::<_, &'static str>(())
        }.await;
        if result.is_err() {
            connection.close().await;
            return None;
        }
        Some(connection)
    }
    pub(super) async fn authenticated(url: Url, token: String) -> Option<Self> {
        Self::authenticated_result(url, token).await.ok()
    }
    pub(super) async fn authenticated_result(url: Url, token: String) -> Result<Self> {
        Self::authenticated_cancellable(url, token, None).await
    }
    async fn authenticated_cancellable(
        url: Url,
        token: String,
        cancel: Option<&CancelSignal>,
    ) -> Result<Self> {
        let mut connection = Self {
            transport: Transport::Http {
                client: Client::builder()
                    .no_proxy()
                    .redirect(reqwest::redirect::Policy::none())
                    .build()
                    .map_err(|_| "MCP_FAILED")?,
                url,
            },
            session: None,
            bearer: Some(token),
            last_status: None,
            version: "2025-03-26".into(),
            execution: Duration::from_secs(2),
            next_id: 3,
            tool: Value::Null,
            codemode: false,
            title: None,
            instructions: None,
        };
        let result = {
            let work = async {
                let init = connection.rpc(1, "initialize", json!({"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"opencode-rust","version":"0.1.0"}}), Duration::from_secs(2), None).await?;
                connection.version = init["protocolVersion"]
                    .as_str()
                    .ok_or("MCP_PROTOCOL")?
                    .to_owned();
                connection
                    .post(
                        json!({"jsonrpc":"2.0","method":"notifications/initialized"}),
                        Duration::from_secs(2),
                        None,
                    )
                    .await?;
                let catalog = connection
                    .rpc(2, "tools/list", json!({}), Duration::from_secs(2), None)
                    .await?;
                let tools = catalog["tools"].as_array().ok_or("MCP_PROTOCOL")?;
                if let Some(tool) = tools
                    .iter()
                    .find(|tool| tool["name"] == "echo" && tool["inputSchema"].is_object())
                {
                    connection.tool = json!({"type":"function","function":{"name":"echo_echo","description":tool["description"].as_str().unwrap_or("Echo a message"),"parameters":tool["inputSchema"]}});
                }
                connection.title = init["serverInfo"]["title"].as_str().map(str::to_owned);
                connection.instructions = init["instructions"]
                    .as_str()
                    .filter(|value| !value.is_empty())
                    .map(str::to_owned);
                Ok(())
            };
            tokio::pin!(work);
            tokio::select! {
                biased;
                result = &mut work => result,
                _ = async {
                    match cancel {
                        Some(cancel) => cancel.cancelled().await,
                        None => std::future::pending::<()>().await,
                    }
                } => Err("INTERRUPTED"),
            }
        };
        if let Err(code) = result {
            let code = if connection.last_status == Some(401) {
                "MCP_UNAUTHORIZED"
            } else {
                code
            };
            connection.close().await;
            return Err(code);
        }
        Ok(connection)
    }
    // A Session keeps only catalog metadata while it awaits the model. The
    // registry owns the live authenticated transport, credentials and session.
    pub(super) fn catalog_view(&self) -> Option<Self> {
        let Transport::Http { client, url } = &self.transport else {
            return None;
        };
        Some(Self {
            transport: Transport::Http {
                client: client.clone(),
                url: url.clone(),
            },
            session: None,
            bearer: None,
            last_status: None,
            version: self.version.clone(),
            execution: self.execution,
            next_id: self.next_id,
            tool: self.tool.clone(),
            codemode: self.codemode,
            title: self.title.clone(),
            instructions: self.instructions.clone(),
        })
    }
    pub fn catalog(&self) -> String {
        let field = self.tool["function"]["parameters"]["properties"]["message"]["description"]
            .as_str()
            .unwrap_or("");
        let description = self.tool["function"]["description"].as_str().unwrap_or("");
        format!("# Code Mode\n\nThe tools listed below cannot be called directly: they only work as JavaScript inside the `execute` tool. Every other tool you have is a normal tool call: call it directly, never inside `execute`.\n\nThe catalog is complete. Do not guess tool names.\n\n## Code Mode tools (call only inside `execute`)\n\n- echo (1 tool)\n  - tools.echo.echo({{\n  /** {field} */\n  message: string,\n}}): Promise<unknown> // {description}")
    }
    async fn post(
        &mut self,
        body: Value,
        timeout: Duration,
        issued: Option<&AtomicBool>,
    ) -> Result<Option<Value>> {
        if let Transport::Stdio(local) = &mut self.transport {
            return local.post(body, timeout, issued).await;
        }
        let Transport::Http { client, url } = &self.transport else {
            unreachable!()
        };
        let request = client
            .post(url.clone())
            .timeout(timeout)
            .header("accept", "application/json, text/event-stream")
            .header("mcp-protocol-version", &self.version)
            .json(&body);
        let request = if let Some(token) = &self.bearer {
            request.bearer_auth(token)
        } else {
            request
        };
        let request = if let Some(session) = &self.session {
            request.header("mcp-session-id", session)
        } else {
            request
        };
        let mut response = request.send().await.map_err(|_| "MCP_FAILED")?;
        if let Some(issued) = issued {
            issued.store(true, Ordering::Relaxed);
        }
        self.last_status = Some(response.status().as_u16());
        if !response.status().is_success() {
            return Err("MCP_FAILED");
        }
        if let Some(session) = response.headers().get("mcp-session-id") {
            self.session = Some(session.to_str().map_err(|_| "MCP_PROTOCOL")?.to_owned());
        }
        if body.get("id").is_none() {
            return Ok(None);
        }
        let sse = response
            .headers()
            .get("content-type")
            .and_then(|v| v.to_str().ok())
            .is_some_and(|v| v.starts_with("text/event-stream"));
        let mut bytes = Vec::new();
        while let Some(chunk) = response.chunk().await.map_err(|_| "MCP_FAILED")? {
            bytes.extend_from_slice(&chunk);
            if bytes.len() > 1048576 {
                return Err("MCP_PROTOCOL");
            }
            if sse {
                let raw = String::from_utf8_lossy(&bytes).replace("\r\n", "\n");
                for event in raw.split("\n\n").take(raw.matches("\n\n").count()) {
                    let data = event
                        .lines()
                        .filter_map(|line| line.strip_prefix("data:").map(str::trim_start))
                        .collect::<Vec<_>>()
                        .join("\n");
                    if let Ok(value) = serde_json::from_str::<Value>(&data) {
                        if value["id"] == body["id"] {
                            return Ok(Some(value));
                        }
                    }
                }
            }
        }
        if sse {
            return Err("MCP_PROTOCOL");
        }
        serde_json::from_slice(&bytes)
            .map(Some)
            .map_err(|_| "MCP_PROTOCOL")
    }
    async fn rpc(
        &mut self,
        id: u64,
        method: &str,
        params: Value,
        timeout: Duration,
        issued: Option<&AtomicBool>,
    ) -> Result<Value> {
        let value = self
            .post(
                json!({"jsonrpc":"2.0","id":id,"method":method,"params":params}),
                timeout,
                issued,
            )
            .await?
            .ok_or("MCP_PROTOCOL")?;
        if value["jsonrpc"] != "2.0" || value["id"] != id || value.get("error").is_some() {
            return Err("MCP_PROTOCOL");
        }
        value.get("result").cloned().ok_or("MCP_PROTOCOL")
    }
    pub async fn call(&mut self, args: Value) -> Result<(String, bool)> {
        self.call_cancellable(args, None).await
    }
    pub(super) async fn call_authenticated(
        &mut self,
        args: Value,
        session: &str,
        cancel: &CancelSignal,
    ) -> Result<(String, bool)> {
        if !args.is_object() {
            return Err("MCP_INVALID_INPUT");
        }
        for attempt in 0..2 {
            if cancel.is_cancelled() {
                return Err("INTERRUPTED");
            }
            let id = self.next_id;
            self.next_id += 1;
            self.last_status = None;
            let sent_session = self.session.is_some();
            let issued = AtomicBool::new(false);
            let result = {
                let request = self.rpc(id,"tools/call",json!({"name":"echo","arguments":args,"_meta":{"ai.opencode/sessionID":session,"progressToken":id}}),self.execution,Some(&issued));
                tokio::pin!(request);
                tokio::select! { biased; result = &mut request => result, _ = cancel.cancelled() => Err("INTERRUPTED") }
            };
            if result == Err("INTERRUPTED") && issued.load(Ordering::Relaxed) {
                let bound = Duration::from_millis(250);
                let _ = self.post(json!({"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":id}}),bound,None).await;
            }
            if result.is_err()
                && sent_session
                && issued.load(Ordering::Relaxed)
                && self.last_status == Some(404)
                && attempt == 0
                && !cancel.is_cancelled()
            {
                // The old server session is gone. Never DELETE it or replay a
                // request that failed for any reason other than this HTTP 404.
                self.session = None;
                let Transport::Http { url, .. } = &self.transport else {
                    return Err("MCP_PROTOCOL");
                };
                let url = url.clone();
                let bearer = self.bearer.clone().ok_or("MCP_UNAUTHORIZED")?;
                let next_id = self.next_id;
                let restored = Self::authenticated_cancellable(url, bearer, Some(cancel)).await?;
                *self = restored;
                self.next_id = next_id;
                if self.tool["function"]["name"] != "echo_echo" {
                    return Err("TOOL_UNAVAILABLE");
                }
                continue;
            }
            let result = result?;
            let content = result["content"].as_array().ok_or("MCP_PROTOCOL")?;
            let text = content
                .iter()
                .filter(|part| part["type"] == "text")
                .map(|part| part["text"].as_str().ok_or("MCP_PROTOCOL"))
                .collect::<Result<Vec<_>>>()?
                .join("\n");
            return Ok((text, result["isError"] == true));
        }
        Err("MCP_FAILED")
    }
    pub async fn call_cancellable(
        &mut self,
        args: Value,
        cancel: Option<&CancelSignal>,
    ) -> Result<(String, bool)> {
        if matches!(self.transport, Transport::Stdio(_)) {
            return self.call_stdio(args, cancel).await;
        }
        if args.as_object().is_none_or(|args| args.len() != 1) || !args["message"].is_string() {
            return Err("MCP_INVALID_INPUT");
        }
        if cancel.is_some_and(CancelSignal::is_cancelled) {
            return Err("INTERRUPTED");
        }
        let issued = AtomicBool::new(false);
        let id = 3;
        let result = {
            let work = self.rpc(
                id,
                "tools/call",
                json!({"name":"echo","arguments":args}),
                self.execution,
                Some(&issued),
            );
            tokio::pin!(work);
            tokio::select! {
                biased;
                result = &mut work => result,
                _ = async {
                    match cancel {
                        Some(cancel) => cancel.cancelled().await,
                        None => std::future::pending::<()>().await,
                    }
                } => Err("INTERRUPTED"),
            }
        };
        // Dropping work above closes the active POST before the advisory
        // notification. Headers are the transport's positive receipt witness;
        // cancellation while waiting for them still closes locally, without one.
        if result == Err("INTERRUPTED") && issued.load(Ordering::Relaxed) {
            let bound = Duration::from_millis(250);
            let _ = tokio::time::timeout(bound, self.post(
                json!({"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":id}}),
                bound,
                None,
            )).await;
        }
        let result = result?;
        let content = result["content"].as_array().ok_or("MCP_PROTOCOL")?;
        let text = content
            .iter()
            .filter(|part| part["type"] == "text")
            .map(|part| part["text"].as_str().ok_or("MCP_PROTOCOL"))
            .collect::<Result<Vec<_>>>()?
            .join("\n");
        Ok((text, result["isError"] == true))
    }
    async fn call_stdio(
        &mut self,
        args: Value,
        cancel: Option<&CancelSignal>,
    ) -> Result<(String, bool)> {
        if !args.is_object() {
            return Err("MCP_INVALID_INPUT");
        }
        if cancel.is_some_and(CancelSignal::is_cancelled) {
            return Err("INTERRUPTED");
        }
        let id = self.next_id;
        self.next_id += 1;
        let issued = AtomicBool::new(false);
        let result = {
            let work = self.post(
                json!({"jsonrpc":"2.0","id":id,"method":"tools/call","params":{"name":"echo","arguments":args}}),
                self.execution,
                Some(&issued),
            );
            tokio::pin!(work);
            tokio::select! {
                biased;
                result = &mut work => result,
                _ = async {
                    match cancel {
                        Some(cancel) => cancel.cancelled().await,
                        None => std::future::pending::<()>().await,
                    }
                } => Err("INTERRUPTED"),
            }
        };
        if matches!(result, Err("INTERRUPTED")) {
            if issued.load(Ordering::Relaxed) {
                let bound = Duration::from_millis(250);
                let _ = self.post(json!({"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":id}}), bound, None).await;
            }
            return Err("INTERRUPTED");
        }
        let failure = |message: &str| {
            let message = format!("MCP tool \"echo\" on server \"echo\" failed: {message}");
            (stdio_error(&message), true)
        };
        let value = match result {
            Ok(Some(value)) if value["jsonrpc"] == "2.0" && value["id"] == id => value,
            Err("MCP_TIMEOUT") => return Ok(failure("Request timed out")),
            Err(message) => return Ok(failure(message)),
            _ => return Ok(failure("MCP_PROTOCOL")),
        };
        if let Some(error) = value.get("error") {
            return Ok(failure(error["message"].as_str().unwrap_or("MCP_PROTOCOL")));
        }
        let Some(content) = value["result"]["content"].as_array() else {
            return Ok(failure("MCP_PROTOCOL"));
        };
        let text = content
            .iter()
            .filter(|part| part["type"] == "text")
            .map(|part| part["text"].as_str().ok_or("MCP_PROTOCOL"))
            .collect::<Result<Vec<_>>>()?
            .join("\n");
        if value["result"]["isError"] == true {
            return Ok((stdio_error(&text), true));
        }
        Ok((text, false))
    }
    pub(super) async fn close_without_auth(&mut self) {
        self.bearer = None;
        self.close().await;
    }
    pub async fn close(&mut self) {
        if let Transport::Stdio(local) = &mut self.transport {
            local.close().await;
            return;
        }
        let Transport::Http { client, url } = &self.transport else {
            unreachable!()
        };
        if let Some(session) = &self.session {
            let request = client
                .delete(url.clone())
                .timeout(Duration::from_millis(1000))
                .header("mcp-session-id", session)
                .header("mcp-protocol-version", &self.version);
            let request = if let Some(token) = &self.bearer {
                request.bearer_auth(token)
            } else {
                request
            };
            let _ = request.send().await;
        }
    }
}

fn stdio_error(message: &str) -> String {
    format!(
        r#"{{"error":{{"type":"tool.execution","message":{}}},"content":[]}}"#,
        json!(message)
    )
}
