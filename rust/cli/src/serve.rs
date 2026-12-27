use super::agent::instruction_json::{self, Json};
use futures_util::stream;
use http::{Request, Response, StatusCode};
use http_body_util::{BodyExt, Full, StreamBody};
use hyper::body::{Bytes, Frame, Incoming};
use hyper::server::conn::http1;
use hyper::service::service_fn;
use hyper_util::rt::{TokioIo, TokioTimer};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::convert::Infallible;
use std::ffi::OsString;
use std::io::{self, BufReader, Write};
use std::pin::Pin;
use std::process::{Command, ExitCode, Stdio};
use std::sync::{Arc, Mutex};
use std::task::{Context, Poll};
use std::time::Duration;
use tokio::io::{AsyncRead, AsyncWrite, ReadBuf};
use tokio::sync::{mpsc, oneshot, Semaphore};

#[path = "mcp_client_ws.rs"]
mod mcp_client_ws;

#[path = "tui_api.rs"]
mod tui_api;
#[path = "tui_config.rs"]
pub(crate) mod tui_config;
#[path = "tui_discovery.rs"]
mod tui_discovery;

type Body = http_body_util::combinators::UnsyncBoxBody<Bytes, Infallible>;
struct Pending {
    id: Json,
    reply: oneshot::Sender<Json>,
    close: bool,
    _permit: tokio::sync::OwnedSemaphorePermit,
    _dispatch: tokio::sync::OwnedSemaphorePermit,
}
// A service future can be dropped when Hyper observes a dead connection.
// Detaching the RPC waiter must also happen on that path, after intent registration.
struct PendingWait {
    state: Arc<State>,
    correlation: u64,
}
impl Drop for PendingWait {
    fn drop(&mut self) {
        if self
            .state
            .pending
            .lock()
            .unwrap()
            .remove(&self.correlation)
            .is_none()
        {
            return;
        }
        let mut frame = json!({"transport":"detach","correlationID":self.correlation})
            .to_string()
            .into_bytes();
        frame.push(b'\n');
        if let Err(std::sync::mpsc::TrySendError::Full(frame)) = self.state.input.try_send(frame) {
            let input = self.state.input.clone();
            std::thread::spawn(move || {
                let _ = input.send(frame);
            });
        }
    }
}
struct Subscriber {
    send: mpsc::Sender<Vec<u8>>,
    bytes: Arc<std::sync::atomic::AtomicUsize>,
}
struct State {
    token: String,
    attached_mcp: Mutex<HashMap<u64, Vec<Value>>>,
    mcp_calls: Mutex<HashMap<u64, mpsc::Sender<mcp_client_ws::Command>>>,
    directory: String,
    profile: std::path::PathBuf,
    tui: Option<tui_api::Api>,
    input: std::sync::mpsc::SyncSender<Vec<u8>>,
    pending: Mutex<HashMap<u64, Pending>>,
    subscribers: Mutex<Vec<Subscriber>>,
    dispatch: Arc<Semaphore>,
    commands: Arc<Semaphore>,
    stopping: std::sync::atomic::AtomicBool,
    http_stop: tokio::sync::watch::Sender<bool>,
    failed: std::sync::atomic::AtomicBool,
    sequence: std::sync::atomic::AtomicU64,
}
use std::sync::atomic::Ordering;

pub fn main(args: &[OsString]) -> ExitCode {
    let invalid = || {
        eprintln!("error: INVALID_ARGUMENTS");
        ExitCode::from(2)
    };
    let mut agent_args = Vec::new();
    let mut port = None;
    let mut tui = None;
    if args.len() % 2 != 0 {
        return invalid();
    }
    for pair in args.chunks_exact(2) {
        if pair[0] == "--tui-compat" {
            if (pair[1] != "on" && pair[1] != "coding") || tui.is_some() {
                return invalid();
            }
            tui = pair[1].to_str();
        } else if pair[0] == "--port" {
            let Some(value) = pair[1].to_str() else {
                return invalid();
            };
            if port.is_some() || value.is_empty() || !value.bytes().all(|b| b.is_ascii_digit()) {
                return invalid();
            }
            let Ok(value) = value.parse::<u16>() else {
                return invalid();
            };
            port = Some(value);
        } else {
            agent_args.extend_from_slice(pair);
        }
    }
    let Ok(token) = std::env::var("OPENCODE_RUST_HTTP_TOKEN") else {
        return invalid();
    };
    if !(32..=128).contains(&token.len())
        || !token
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
        || !super::agent::validate(&agent_args)
    {
        return invalid();
    }
    let directory = agent_args
        .chunks_exact(2)
        .find(|pair| pair[0] == "--directory")
        .unwrap()[1]
        .to_string_lossy()
        .into_owned();
    let profile = std::path::PathBuf::from(
        &agent_args
            .chunks_exact(2)
            .find(|pair| pair[0] == "--db")
            .unwrap()[1],
    );
    let tui = if let Some(mode) = tui {
        if !super::agent::validate_tui(&agent_args, mode == "coding") {
            return invalid();
        }
        Some(agent_args.clone())
    } else {
        None
    };
    let listener =
        match std::net::TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, port.unwrap_or(0))) {
            Ok(listener) => listener,
            Err(_) => {
                eprintln!("error: SERVER_FAILED");
                return ExitCode::FAILURE;
            }
        };
    let mut command = match std::env::current_exe() {
        Ok(exe) => Command::new(exe),
        Err(_) => return ExitCode::FAILURE,
    };
    command
        .arg(if tui.is_some() {
            "__serve-tui-agent"
        } else {
            "__serve-agent"
        })
        .args(&agent_args)
        .env_remove("OPENCODE_RUST_HTTP_TOKEN")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    if super::configure_child(&mut command).is_err() {
        return ExitCode::FAILURE;
    }
    // Spawn on the stable main thread: Linux PDEATHSIG follows the spawning thread.
    let mut child = match command.spawn() {
        Ok(child) => child,
        Err(_) => {
            eprintln!("error: SERVER_FAILED");
            return ExitCode::FAILURE;
        }
    };
    let mut child_input = child.stdin.take().expect("child stdin");
    let (input, writes) = std::sync::mpsc::sync_channel::<Vec<u8>>(16);
    std::thread::spawn(move || {
        for frame in writes {
            if child_input
                .write_all(&frame)
                .and_then(|()| child_input.flush())
                .is_err()
            {
                break;
            }
        }
    });
    let output = child.stdout.take().expect("child stdout");
    let (send, mut frames) = mpsc::channel(64);
    std::thread::spawn(move || {
        // A valid body-sized caller ID also needs room for durable drain event metadata.
        let _ = super::forward_with_limit(BufReader::new(output), 2_097_152, |frame| {
            send.blocking_send(frame.to_vec()).map_err(io::Error::other)
        });
    });
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build();
    let status = match runtime {
        Ok(runtime) => {
            let result = runtime.block_on(async {
                let ready = tokio::time::timeout(Duration::from_secs(67), async {
                    loop {
                        tokio::select! {
                            frame = frames.recv() => return frame.and_then(|f| serde_json::from_slice::<Value>(&f).ok()).is_some_and(|v| v["event"] == "ready" && v["protocol"] == "m2a/2"),
                            _ = tokio::time::sleep(Duration::from_millis(20)) => if super::interrupted() { return false; }
                        }
                    }
                }).await.unwrap_or(false);
                if !ready || super::interrupted() { return false; }
                if listener.set_nonblocking(true).is_err() { return false; }
                let Ok(listener) = tokio::net::TcpListener::from_std(listener) else { return false };
                let Ok(address) = listener.local_addr() else { return false };
                let tui = match tui { Some(args) => match tui_api::Api::new(&args) { Ok(api) => Some(api), Err(_) => return false }, None => None };
                let state = Arc::new(State {
                    token, attached_mcp: Mutex::new(HashMap::new()), mcp_calls: Mutex::new(HashMap::new()), directory, profile, tui, input: input.clone(), pending: Mutex::new(HashMap::new()), subscribers: Mutex::new(Vec::new()),
                    dispatch: Arc::new(Semaphore::new(10)), commands: Arc::new(Semaphore::new(16)),
                    http_stop: tokio::sync::watch::channel(false).0,
                    stopping: std::sync::atomic::AtomicBool::new(false), failed: std::sync::atomic::AtomicBool::new(false), sequence: std::sync::atomic::AtomicU64::new(1),
                });
                if let Some(api) = &state.tui { *api.url.lock().unwrap() = format!("http://{address}"); }
                tokio::spawn(route(state.clone(), frames));
                if super::interrupted() { return false; }
                println!("{}", json!({"event":"ready","protocol":"m2b/2","url":format!("http://{address}")}));
                if io::stdout().flush().is_err() { return false; }
                if input.try_send(b"{\"transport\":\"ready\"}\n".to_vec()).is_err() { return false; }
                let connections = Arc::new(Semaphore::new(32));
                loop {
                    tokio::select! {
                        accepted = listener.accept() => {
                            let Ok((socket, _)) = accepted else { state.failed.store(true, Ordering::SeqCst); break };
                            let Ok(permit) = connections.clone().try_acquire_owned() else { continue };
                            let state = state.clone();
                            let tui = state.tui.is_some();
                            let connection = async move {
                                let mut shutdown = state.http_stop.subscribe();
                                let _permit = permit;
                                let Ok(socket) = socket.into_std() else { return; };
                                let Ok(monitor) = socket.try_clone().and_then(tokio::net::TcpStream::from_std) else { return; };
                                let Ok(socket) = tokio::net::TcpStream::from_std(socket) else { return; };
                                let (disconnected, disconnect) = tokio::sync::watch::channel(false);
                                let monitor = tokio::spawn(async move {
                                    let mut byte = [0];
                                    loop {
                                        match monitor.peek(&mut byte).await {
                                            Ok(0) | Err(_) => { disconnected.send_replace(true); return; }
                                            _ => tokio::time::sleep(Duration::from_millis(10)).await,
                                        }
                                    }
                                });
                                let io = TokioIo::new(WriteDeadline { socket, timer: None });
                                let mut builder = http1::Builder::new();
                                builder.timer(TokioTimer::new()).header_read_timeout(Duration::from_secs(5)).max_buf_size(16384);
                                let connection = builder.serve_connection(io, service_fn(move |request| handle(state.clone(), request, disconnect.clone()))).with_upgrades();
                                tokio::pin!(connection);
                                if tui {
                                    let stopping = *shutdown.borrow();
                                    if !stopping {
                                        tokio::select! { _ = &mut connection => { monitor.abort(); let _ = monitor.await; return; }, _ = shutdown.changed() => {} }
                                    }
                                    connection.as_mut().graceful_shutdown();
                                    let _ = connection.await;
                                } else {
                                    let _ = connection.await;
                                }
                                monitor.abort();
                                let _ = monitor.await;
                            };
                            tokio::spawn(connection);
                        }
                        _ = tokio::time::sleep(Duration::from_millis(20)) => {}
                    }
                    if state.stopping.load(Ordering::SeqCst) || super::interrupted() { break; }
                }
                state.stopping.store(true, Ordering::SeqCst);
                state.subscribers.lock().unwrap().clear();
                if let Some(api) = &state.tui {
                    api.close_events();
                    state.http_stop.send_replace(true);
                    // A permit is released after Hyper writes the terminating
                    // chunk. Reuse the pool to wait within the existing HTTP bound.
                    let _ = tokio::time::timeout(Duration::from_millis(100), connections.acquire_many(32)).await;
                } else {
                    // Preserve the existing M2-only shutdown behavior.
                    tokio::time::sleep(Duration::from_millis(100)).await;
                }
                !state.failed.load(Ordering::SeqCst) && !super::interrupted()
            });
            runtime.shutdown_timeout(Duration::from_millis(100));
            result
        }
        Err(_) => false,
    };
    drop(input);
    // SIGTERM lets the agent interrupt and reap its Bun child before fallback kill.
    #[cfg(target_os = "linux")]
    unsafe {
        unsafe extern "C" {
            fn kill(pid: i32, signal: i32) -> i32;
        }
        kill(child.id() as i32, 15);
    }
    let deadline = std::time::Instant::now() + Duration::from_secs(8);
    while matches!(child.try_wait(), Ok(None)) && std::time::Instant::now() < deadline {
        std::thread::sleep(Duration::from_millis(20));
    }
    let _ = child.kill();
    let _ = child.wait();
    if status {
        ExitCode::SUCCESS
    } else {
        eprintln!("error: SERVER_FAILED");
        ExitCode::FAILURE
    }
}

async fn route(state: Arc<State>, mut frames: mpsc::Receiver<Vec<u8>>) {
    while let Some(frame) = frames.recv().await {
        if let Ok(value) = serde_json::from_slice::<Value>(&frame) {
            if value["transport"] == "mcp.call" || value["transport"] == "mcp.cancel" {
                mcp_client_ws::dispatch(state.clone(), value);
                continue;
            }
        }
        let Ok(mut value) = instruction_json::parse(&frame) else {
            break;
        };
        if let Some(id) = value.get("id").and_then(Json::integer) {
            let pending = state.pending.lock().unwrap().remove(&id);
            if let Some(pending) = pending {
                value.set("id", pending.id);
                let closed = pending.close && value.get("ok") == Some(&Json::Bool(true));
                if closed {
                    mcp_client_ws::shutdown(&state).await;
                }
                let _ = pending.reply.send(value);
                if closed {
                    state.stopping.store(true, Ordering::SeqCst);
                }
            }
            continue;
        }
        if let Some(api) = &state.tui {
            if let Ok(event) = serde_json::from_str::<Value>(&value.compact()) {
                api.native_event(&event);
            }
        }
        // Goal review only changes the V2 projection, not the native protocol.
        if value
            .get("event")
            .is_some_and(|event| event.is("goal.review.settled"))
        {
            continue;
        }
        value.remove("_goalReview");
        value.remove("_goalFailure");
        value.remove("_modelUnavailable");
        // Committed User views are private to the adapter; preserve public native frames.
        value.remove("_users");
        if let Some(event) = value.get("event").and_then(Json::text).filter(|event| {
            event.starts_with("execution.")
                || event.starts_with("recovery.")
                || matches!(
                    event.as_str(),
                    "instructions.updated" | "instructions.blocked"
                )
                || matches!(
                    event.as_str(),
                    "form.created"
                        | "form.replied"
                        | "form.cancelled"
                        | "permission.asked"
                        | "permission.replied"
                        | "attempt.started"
                        | "attempt.text.failed"
                        | "retry.scheduled"
                        | "text.delta"
                        | "tool.completed"
                        | "session.compaction.started"
                        | "session.compaction.ended"
                        | "session.compaction.failed"
                        | "session.moved"
                        | "session.inbox.delivered"
                        | "session.inbox.cancelled"
                        | "drain.started"
                        | "drain.stopped"
                        | "inbox.promoted"
                )
        }) {
            let frame = format!("event: {event}\ndata: {}\n\n", value.compact()).into_bytes();
            state.subscribers.lock().unwrap().retain(|subscriber| {
                if subscriber.bytes.load(Ordering::SeqCst) + frame.len() > 1_048_576 {
                    return false;
                }
                subscriber.bytes.fetch_add(frame.len(), Ordering::SeqCst);
                if subscriber.send.try_send(frame.clone()).is_err() {
                    subscriber.bytes.fetch_sub(frame.len(), Ordering::SeqCst);
                    return false;
                }
                true
            });
        }
    }
    if !state.stopping.load(Ordering::SeqCst) {
        state.failed.store(true, Ordering::SeqCst);
        state.stopping.store(true, Ordering::SeqCst);
    }
    state.dispatch.close();
    state.pending.lock().unwrap().clear();
    state.subscribers.lock().unwrap().clear();
}
fn error(code: &str) -> Value {
    json!({"id":null,"ok":false,"error":{"code":code,"message":code}})
}
fn response(value: Value) -> Response<Body> {
    response_json(Json::from_value(&value))
}
fn response_json(value: Json) -> Response<Body> {
    let status = if value.get("ok") == Some(&Json::Bool(true)) {
        200
    } else {
        match value
            .get("error")
            .and_then(|value| value.get("code"))
            .and_then(Json::text)
            .as_deref()
            .unwrap_or("")
        {
            "UNAUTHORIZED" => 401,
            "FORBIDDEN" => 403,
            "NOT_FOUND" => 404,
            "METHOD_NOT_ALLOWED" => 405,
            "UNSUPPORTED_MEDIA_TYPE" => 415,
            "REQUEST_TIMEOUT" => 408,
            "BUSY" | "CONFLICT" | "INTERRUPTED" => 409,
            "LIMIT_EXCEEDED" => 413,
            "STORAGE_FAILED" => 500,
            "SERVER_FAILED" | "INSTRUCTIONS_UNAVAILABLE" => 503,
            _ => 400,
        }
    };
    Response::builder()
        .status(status)
        .header("content-type", "application/json")
        .body(Full::new(Bytes::from(value.compact())).boxed_unsync())
        .expect("response")
}
fn busy() -> Response<Body> {
    let mut r = response(error("BUSY"));
    *r.status_mut() = StatusCode::SERVICE_UNAVAILABLE;
    r
}
async fn handle(
    state: Arc<State>,
    request: Request<Incoming>,
    mut disconnect: tokio::sync::watch::Receiver<bool>,
) -> Result<Response<Body>, Infallible> {
    if request
        .uri()
        .path()
        .starts_with("/api/experimental/session/")
        && request.uri().path().ends_with("/log")
    {
        return Ok(tui_api::session_log_route(&state, request).await);
    }
    if request.uri().path() == "/api/experimental/job" {
        return Ok(tui_api::job_route(&state, request).await);
    }
    if request.uri().path().starts_with("/api") {
        return Ok(tui_api::handle(state, request).await);
    }
    let auth = request
        .headers()
        .get_all("authorization")
        .iter()
        .collect::<Vec<_>>();
    if auth.len() != 1 || auth[0].as_bytes() != format!("Bearer {}", state.token).as_bytes() {
        let mut result = response(error("UNAUTHORIZED"));
        result
            .headers_mut()
            .insert("www-authenticate", http::HeaderValue::from_static("Bearer"));
        return Ok(result);
    }
    if request.headers().contains_key("origin") {
        return Ok(response(error("FORBIDDEN")));
    }
    if state.stopping.load(Ordering::SeqCst) {
        return Ok(response(error("SERVER_FAILED")));
    }
    if request.uri().query().is_some() {
        return Ok(response(error("INVALID_REQUEST")));
    }
    let method = match request.uri().path() {
        "/experimental/m2/command" => "POST",
        "/experimental/m2/events" => "GET",
        _ => return Ok(response(error("NOT_FOUND"))),
    };
    if request.method().as_str() != method {
        let mut result = response(error("METHOD_NOT_ALLOWED"));
        result
            .headers_mut()
            .insert("allow", http::HeaderValue::from_static(method));
        return Ok(result);
    }
    if method == "GET" {
        if request
            .headers()
            .get_all("last-event-id")
            .iter()
            .any(|v| !v.as_bytes().is_empty())
        {
            return Ok(response(error("INVALID_REQUEST")));
        }
        let (send, receive) = mpsc::channel(256);
        let bytes = Arc::new(std::sync::atomic::AtomicUsize::new(0));
        {
            let mut subscribers = state.subscribers.lock().unwrap();
            subscribers.retain(|s| !s.send.is_closed());
            if subscribers.len() >= 4 {
                return Ok(busy());
            }
            subscribers.push(Subscriber {
                send,
                bytes: bytes.clone(),
            });
        }
        let body = stream::unfold(
            (receive, bytes, true),
            |(mut receive, bytes, first)| async move {
                if !first && receive.is_closed() {
                    return None;
                }
                let frame = if first {
                    b"event: connected\ndata: {\"protocol\":\"m2b/2\"}\n\n".to_vec()
                } else {
                    match tokio::time::timeout(Duration::from_secs(1), receive.recv()).await {
                        Ok(Some(frame)) => {
                            bytes.fetch_sub(frame.len(), Ordering::SeqCst);
                            frame
                        }
                        Ok(None) => return None,
                        Err(_) => b": heartbeat\n\n".to_vec(),
                    }
                };
                Some((
                    Ok::<_, Infallible>(Frame::data(Bytes::from(frame))),
                    (receive, bytes, false),
                ))
            },
        );
        return Ok(Response::builder()
            .header("content-type", "text/event-stream")
            .header("cache-control", "no-cache")
            .body(StreamBody::new(body).boxed_unsync())
            .expect("SSE response"));
    }
    let types = request
        .headers()
        .get_all("content-type")
        .iter()
        .collect::<Vec<_>>();
    let media = types
        .first()
        .and_then(|v| v.to_str().ok())
        .is_some_and(|value| {
            let mut parts = value.split(';').map(|part| part.trim_matches([' ', '\t']));
            if !parts
                .next()
                .is_some_and(|part| part.eq_ignore_ascii_case("application/json"))
            {
                return false;
            }
            let charset = parts.next().is_none_or(|parameter| {
                parameter.split_once('=').is_some_and(|(name, value)| {
                    name.trim_matches([' ', '\t'])
                        .eq_ignore_ascii_case("charset")
                        && value
                            .trim_matches([' ', '\t'])
                            .eq_ignore_ascii_case("utf-8")
                })
            });
            charset && parts.next().is_none()
        });
    if types.len() != 1
        || !media
        || request
            .headers()
            .get_all("content-encoding")
            .iter()
            .any(|v| !v.as_bytes().eq_ignore_ascii_case(b"identity"))
    {
        return Ok(response(error("UNSUPPORTED_MEDIA_TYPE")));
    }
    let mut body = request.into_body();
    let collected = tokio::time::timeout(Duration::from_secs(5), async {
        let mut data = Vec::new();
        while let Some(frame) = body.frame().await {
            let frame = frame.map_err(|_| "INVALID_REQUEST")?;
            if let Some(chunk) = frame.data_ref() {
                if data.len() + chunk.len() > 1_048_576 {
                    return Err("LIMIT_EXCEEDED");
                }
                data.extend_from_slice(chunk);
            }
        }
        Ok(data)
    })
    .await;
    let data = match collected {
        Err(_) => return Ok(response(error("REQUEST_TIMEOUT"))),
        Ok(Err(code)) => return Ok(response(error(code))),
        Ok(Ok(data)) => data,
    };
    let wire = match instruction_json::parse(&data) {
        Ok(value @ Json::Object(_)) => value,
        _ => return Ok(response(error("INVALID_REQUEST"))),
    };
    let native = wire.get("op").and_then(Json::text).is_some_and(|op| {
        [
            "session.instructions.entry.list",
            "session.instructions.entry.put",
            "session.instructions.entry.remove",
            "session.history",
        ]
        .contains(&op.as_str())
    });
    let mut value = if native {
        json!({})
    } else {
        match serde_json::from_slice::<Value>(&data) {
            Ok(value) if value.is_object() => value,
            _ => return Ok(response(error("INVALID_REQUEST"))),
        }
    };
    let id = wire.get("id").cloned().unwrap_or(Json::Null);
    if !id.identifier() {
        return Ok(response(error("INVALID_REQUEST")));
    }
    let Ok(permit) = state.commands.clone().try_acquire_owned() else {
        return Ok(busy());
    };
    let Ok(dispatch) = state.dispatch.clone().acquire_owned().await else {
        return Ok(response(error("SERVER_FAILED")));
    };
    if state.stopping.load(Ordering::SeqCst) {
        return Ok(response(error("SERVER_FAILED")));
    }
    let private = state.sequence.fetch_add(1, Ordering::SeqCst);
    let close = value["op"] == "close";
    // Omit unknown fields and normalize invalid replacement values before wrapping.
    // Invalid replacement types remain invalid without retaining large objects;
    // the agent still decides durable retry precedence before inspecting them.
    for key in [
        "op",
        "sessionID",
        "itemID",
        "text",
        "delivery",
        "scope",
        "directory",
    ] {
        if value.get(key).is_some_and(|field| !field.is_string()) {
            value[key] = json!(0);
        }
    }
    for key in ["resume", "awaitSettlement"] {
        if value.get(key).is_some_and(|v| !v.is_boolean()) {
            value[key] = json!(0);
        }
    }
    if value
        .get("maxItems")
        .is_some_and(|limit| limit.as_u64().is_none())
    {
        value["maxItems"] = json!(0);
    }
    let fields: &[&str] = match value["op"].as_str().unwrap_or("") {
        "session.create" => &["sessionID", "plugins", "permissions", "location"],
        "session.move" => &["directory"],
        "session.form.create" => &["sessionID", "title", "fields", "metadata", "formID"],
        "session.form.get" | "session.form.cancel" => &["sessionID", "formID"],
        "session.form.reply" => &["sessionID", "formID", "answer"],
        "permission.saved.list" => &["projectID"],
        "permission.saved.remove" => &["savedID"],
        "session.permission.create" => &[
            "sessionID",
            "action",
            "resources",
            "save",
            "metadata",
            "source",
            "message",
        ],
        "session.permission.get" => &["sessionID", "requestID"],
        "session.permission.reply" => &["sessionID", "requestID", "decision", "message"],
        _ => &[],
    };
    // Preserve existing control fields, including invalid retry replacements.
    // Compound fields stay intact for validation by their owning operation.
    value
        .as_object_mut()
        .expect("command object")
        .retain(|key, _| {
            matches!(
                key.as_str(),
                "id" | "op"
                    | "sessionID"
                    | "itemID"
                    | "text"
                    | "resume"
                    | "maxItems"
                    | "delivery"
                    | "scope"
                    | "awaitSettlement"
            ) || fields.contains(&key.as_str())
        });
    let mut frame = if native {
        let mut envelope = Json::object();
        envelope.set("correlationID", Json::Number(private as f64));
        envelope.set("request", wire);
        envelope.compact().into_bytes()
    } else {
        json!({"correlationID":private,"request":value})
            .to_string()
            .into_bytes()
    };
    frame.push(b'\n');
    let (send, receive) = oneshot::channel();
    state.pending.lock().unwrap().insert(
        private,
        Pending {
            id,
            reply: send,
            close,
            _permit: permit,
            _dispatch: dispatch,
        },
    );
    let _wait = PendingWait {
        state: state.clone(),
        correlation: private,
    };
    if state.input.try_send(frame).is_err() {
        state.pending.lock().unwrap().remove(&private);
        return Ok(busy());
    }
    tokio::select! {
        result = receive => Ok(response_json(result.unwrap_or_else(|_| Json::from_value(&error("SERVER_FAILED"))))),
        _ = async {
            while !*disconnect.borrow_and_update() {
                if disconnect.changed().await.is_err() { break; }
            }
        } => {
            Ok(response(error("SERVER_FAILED")))
        }
    }
}

struct WriteDeadline {
    socket: tokio::net::TcpStream,
    timer: Option<Pin<Box<tokio::time::Sleep>>>,
}
impl AsyncRead for WriteDeadline {
    fn poll_read(
        mut self: Pin<&mut Self>,
        cx: &mut Context<'_>,
        buffer: &mut ReadBuf<'_>,
    ) -> Poll<io::Result<()>> {
        Pin::new(&mut self.socket).poll_read(cx, buffer)
    }
}
impl AsyncWrite for WriteDeadline {
    fn poll_write(
        mut self: Pin<&mut Self>,
        cx: &mut Context<'_>,
        buffer: &[u8],
    ) -> Poll<io::Result<usize>> {
        match Pin::new(&mut self.socket).poll_write(cx, buffer) {
            Poll::Pending => {
                use std::future::Future;
                let timer = self
                    .timer
                    .get_or_insert_with(|| Box::pin(tokio::time::sleep(Duration::from_secs(5))));
                if timer.as_mut().poll(cx).is_ready() {
                    return Poll::Ready(Err(io::ErrorKind::TimedOut.into()));
                }
                Poll::Pending
            }
            ready => {
                self.timer = None;
                ready
            }
        }
    }
    fn poll_flush(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(&mut self.socket).poll_flush(cx)
    }
    fn poll_shutdown(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(&mut self.socket).poll_shutdown(cx)
    }
}
