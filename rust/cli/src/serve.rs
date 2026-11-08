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

type Body = http_body_util::combinators::UnsyncBoxBody<Bytes, Infallible>;
struct Pending {
    id: Value,
    reply: oneshot::Sender<Value>,
    close: bool,
    drain: bool,
    session: String,
    _permit: tokio::sync::OwnedSemaphorePermit,
    _dispatch: tokio::sync::OwnedSemaphorePermit,
}
struct Subscriber {
    send: mpsc::Sender<Vec<u8>>,
    bytes: Arc<std::sync::atomic::AtomicUsize>,
}
struct State {
    token: String,
    input: std::sync::mpsc::SyncSender<Vec<u8>>,
    pending: Mutex<HashMap<u64, Pending>>,
    subscribers: Mutex<Vec<Subscriber>>,
    dispatch: Arc<Semaphore>,
    commands: Arc<Semaphore>,
    stopping: std::sync::atomic::AtomicBool,
    failed: std::sync::atomic::AtomicBool,
}
use std::sync::atomic::Ordering;

pub fn main(args: &[OsString]) -> ExitCode {
    let invalid = || {
        eprintln!("error: INVALID_ARGUMENTS");
        ExitCode::from(2)
    };
    let mut agent_args = Vec::new();
    let mut port = None;
    if args.len() % 2 != 0 {
        return invalid();
    }
    for pair in args.chunks_exact(2) {
        if pair[0] == "--port" {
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
        .arg("agent")
        .args(agent_args)
        .env_remove("OPENCODE_RUST_HTTP_TOKEN")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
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
        let _ = super::forward(BufReader::new(output), |frame| {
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
                            frame = frames.recv() => return frame.and_then(|f| serde_json::from_slice::<Value>(&f).ok()).is_some_and(|v| v["event"] == "ready" && v["protocol"] == "m2a/1"),
                            _ = tokio::time::sleep(Duration::from_millis(20)) => if super::interrupted() { return false; }
                        }
                    }
                }).await.unwrap_or(false);
                if !ready || super::interrupted() { return false; }
                if listener.set_nonblocking(true).is_err() { return false; }
                let Ok(listener) = tokio::net::TcpListener::from_std(listener) else { return false };
                let Ok(address) = listener.local_addr() else { return false };
                let state = Arc::new(State {
                    token, input: input.clone(), pending: Mutex::new(HashMap::new()), subscribers: Mutex::new(Vec::new()),
                    dispatch: Arc::new(Semaphore::new(10)), commands: Arc::new(Semaphore::new(16)),
                    stopping: std::sync::atomic::AtomicBool::new(false), failed: std::sync::atomic::AtomicBool::new(false),
                });
                tokio::spawn(route(state.clone(), frames));
                if super::interrupted() { return false; }
                println!("{}", json!({"event":"ready","protocol":"m2b/1","url":format!("http://{address}")}));
                let _ = io::stdout().flush();
                let connections = Arc::new(Semaphore::new(32));
                loop {
                    tokio::select! {
                        accepted = listener.accept() => {
                            let Ok((socket, _)) = accepted else { state.failed.store(true, Ordering::SeqCst); break };
                            let Ok(permit) = connections.clone().try_acquire_owned() else { continue };
                            let state = state.clone();
                            tokio::spawn(async move {
                                let _permit = permit;
                                let io = TokioIo::new(WriteDeadline { socket, timer: None });
                                let mut builder = http1::Builder::new();
                                builder.timer(TokioTimer::new()).header_read_timeout(Duration::from_secs(5)).max_buf_size(16384);
                                let _ = builder.serve_connection(io, service_fn(move |request| handle(state.clone(), request))).await;
                            });
                        }
                        _ = tokio::time::sleep(Duration::from_millis(20)) => {}
                    }
                    if state.stopping.load(Ordering::SeqCst) || super::interrupted() { break; }
                }
                state.stopping.store(true, Ordering::SeqCst);
                state.subscribers.lock().unwrap().clear();
                // Give the close response a bounded opportunity to reach its socket.
                tokio::time::sleep(Duration::from_millis(100)).await;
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
    let mut drains = HashMap::<String, (u64, Value)>::new();
    while let Some(frame) = frames.recv().await {
        let Ok(mut value) = serde_json::from_slice::<Value>(&frame) else {
            break;
        };
        if let Some(id) = value["id"].as_u64() {
            let pending = state.pending.lock().unwrap().remove(&id);
            if let Some(pending) = pending {
                if pending.drain && value["ok"] == true {
                    drains.insert(pending.session.clone(), (id, pending.id.clone()));
                }
                value["id"] = pending.id;
                let closed = pending.close && value["ok"] == true;
                let _ = pending.reply.send(value);
                if closed {
                    state.stopping.store(true, Ordering::SeqCst);
                }
            }
            continue;
        }
        if matches!(
            value["event"].as_str(),
            Some("drain.started" | "drain.stopped")
        ) {
            let Some(session) = value["sessionID"].as_str().map(str::to_owned) else {
                continue;
            };
            let Some((private, public)) = drains.get(&session) else {
                continue;
            };
            if value["drainID"].as_u64() != Some(*private) {
                continue;
            }
            value["drainID"] = public.clone();
            if value["event"] == "drain.stopped" {
                drains.remove(&session);
            }
        }
        if let Some(event) = value["event"].as_str().filter(|event| {
            event.starts_with("execution.")
                || matches!(
                    *event,
                    "text.delta"
                        | "tool.completed"
                        | "drain.started"
                        | "drain.stopped"
                        | "inbox.promoted"
                )
        }) {
            let frame = format!("event: {event}\ndata: {value}\n\n").into_bytes();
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
    let status = if value["ok"] == true {
        200
    } else {
        match value["error"]["code"].as_str().unwrap_or("") {
            "UNAUTHORIZED" => 401,
            "FORBIDDEN" => 403,
            "NOT_FOUND" => 404,
            "METHOD_NOT_ALLOWED" => 405,
            "UNSUPPORTED_MEDIA_TYPE" => 415,
            "REQUEST_TIMEOUT" => 408,
            "BUSY" | "CONFLICT" => 409,
            "LIMIT_EXCEEDED" => 413,
            "STORAGE_FAILED" => 500,
            "SERVER_FAILED" => 503,
            _ => 400,
        }
    };
    Response::builder()
        .status(status)
        .header("content-type", "application/json")
        .body(Full::new(Bytes::from(value.to_string())).boxed_unsync())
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
) -> Result<Response<Body>, Infallible> {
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
                    b"event: connected\ndata: {\"protocol\":\"m2b/1\"}\n\n".to_vec()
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
    let mut value = match serde_json::from_slice::<Value>(&data) {
        Ok(value) if value.is_object() => value,
        _ => return Ok(response(error("INVALID_REQUEST"))),
    };
    let id = value["id"].clone();
    if id.as_str().is_none_or(|s| s.is_empty()) && !super::safe_integer(&id, false) {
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
    let private = (0..10)
        .find(|id| !state.pending.lock().unwrap().contains_key(id))
        .expect("dispatch slot");
    value["id"] = json!(private);
    let close = value["op"] == "close";
    // One-byte private IDs and omitted unknown fields never enlarge a command.
    // Invalid replacement types remain invalid without retaining large objects;
    // the agent still decides durable retry precedence before inspecting them.
    for key in ["op", "sessionID", "itemID", "text", "delivery"] {
        if value.get(key).is_some_and(|field| !field.is_string()) {
            value[key] = json!(0);
        }
    }
    if value
        .get("resume")
        .is_some_and(|resume| !resume.is_boolean())
    {
        value["resume"] = json!(0);
    }
    if value
        .get("maxItems")
        .is_some_and(|limit| limit.as_u64().is_none())
    {
        value["maxItems"] = json!(0);
    }
    value
        .as_object_mut()
        .expect("command object")
        .retain(|key, _| {
            matches!(
                key.as_str(),
                "id" | "op" | "sessionID" | "itemID" | "text" | "resume" | "maxItems" | "delivery"
            )
        });
    let mut frame = value.to_string().into_bytes();
    frame.push(b'\n');
    let (send, receive) = oneshot::channel();
    state.pending.lock().unwrap().insert(
        private,
        Pending {
            id,
            reply: send,
            close,
            drain: value["op"] == "session.drain",
            session: value["sessionID"].as_str().unwrap_or("").to_owned(),
            _permit: permit,
            _dispatch: dispatch,
        },
    );
    if state.input.try_send(frame).is_err() {
        state.pending.lock().unwrap().remove(&private);
        return Ok(busy());
    }
    Ok(response(
        receive.await.unwrap_or_else(|_| error("SERVER_FAILED")),
    ))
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
