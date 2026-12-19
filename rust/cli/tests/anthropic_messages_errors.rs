use opencode_rust::anthropic_messages;
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::ops::ControlFlow;
use std::path::PathBuf;
use std::process::Stdio;
use std::thread;
use std::time::{Duration, Instant};
use tokio::process::Command;

const API_KEY: &str = "anthropic-errors-synthetic-key";
const CHILD_ENV: &str = "ANTHROPIC_MESSAGES_ERRORS_CANCEL_CHILD";
const CHILD_URL_ENV: &str = "ANTHROPIC_MESSAGES_ERRORS_CANCEL_URL";
const CHILD_ROOT_ENV: &str = "ANTHROPIC_MESSAGES_ERRORS_CANCEL_ROOT";
const CHILD_PROFILE_ENV: &str = "ANTHROPIC_MESSAGES_ERRORS_CANCEL_PROFILE";

#[derive(Clone, Copy)]
enum AuthHeader {
    XApiKey,
    Bearer,
}

#[derive(Clone, Copy)]
struct Profile {
    name: &'static str,
    model: &'static str,
    provider: &'static str,
    route: &'static str,
    base_path: &'static str,
    request_target: &'static str,
    auth_header: AuthHeader,
    has_anthropic_version: bool,
}

const ANTHROPIC: Profile = Profile {
    name: "anthropic",
    model: "claude-sonnet-4-5",
    provider: "anthropic",
    route: "anthropic-messages",
    base_path: "/v1",
    request_target: "/v1/messages?beta=true",
    auth_header: AuthHeader::XApiKey,
    has_anthropic_version: true,
};

const ALIBABA: Profile = Profile {
    name: "alibaba",
    model: "qwen3.8-max",
    provider: "alibaba",
    route: "alibaba-messages",
    base_path: "/apps/anthropic/v1",
    request_target: "/apps/anthropic/v1/messages",
    auth_header: AuthHeader::Bearer,
    has_anthropic_version: true,
};

const ZAI: Profile = Profile {
    name: "zai",
    model: "glm-5.3",
    provider: "zai-coding-plan",
    route: "zai-coding-messages",
    base_path: "/api/anthropic/v1",
    request_target: "/api/anthropic/v1/messages",
    auth_header: AuthHeader::Bearer,
    has_anthropic_version: true,
};

const META: Profile = Profile {
    name: "meta",
    model: "muse-spark-1.3",
    provider: "meta",
    route: "meta-messages",
    base_path: "/v1",
    request_target: "/v1/messages",
    auth_header: AuthHeader::Bearer,
    has_anthropic_version: false,
};

const PROFILES: [Profile; 4] = [ANTHROPIC, ALIBABA, ZAI, META];

fn profile_named(name: &str) -> Profile {
    PROFILES
        .iter()
        .copied()
        .find(|profile| profile.name == name)
        .expect("known public API profile")
}

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

struct ResponsePlan {
    status: u16,
    content_type: &'static str,
    body: Vec<u8>,
}

struct OwnedTempRoot(PathBuf);

impl OwnedTempRoot {
    fn create() -> Self {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "anthropic-messages-cancel-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&path).expect("create uniquely owned cancellation root");
        Self(path)
    }

    fn path(&self) -> &std::path::Path {
        &self.0
    }

    fn remove(&self) {
        std::fs::remove_dir_all(&self.0).expect("remove owned cancellation root");
        assert!(
            !self.0.exists(),
            "owned cancellation root remained after cleanup"
        );
    }
}

impl Drop for OwnedTempRoot {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn caller(profile: Profile, prompt: &str) -> Value {
    json!({
        "model":{"id":profile.model,"provider":profile.provider,"route":{"id":profile.route}},
        "prompt":prompt,
        "cache":"none",
        "generation":{"maxTokens":20}
    })
}

fn anthropic_sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        if let Some(kind) = frame.get("type").and_then(Value::as_str) {
            body.extend_from_slice(format!("event: {kind}\n").as_bytes());
        }
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
}

fn sse_data(frame: &Value) -> Vec<u8> {
    [
        b"data: ".as_slice(),
        serde_json::to_string(frame).unwrap().as_bytes(),
        b"\n\n",
    ]
    .concat()
}

fn successful_frames(text: &str) -> Vec<Value> {
    vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":5}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":text}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}),
        json!({"type":"message_stop"}),
    ]
}

fn read_request(stream: &mut TcpStream) -> Request {
    let mut bytes = Vec::new();
    let mut chunk = [0u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let header = std::str::from_utf8(&bytes[..position]).unwrap();
            let content_length = header
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>().unwrap())
                .unwrap_or(0);
            break (header_end, content_length);
        }
        let count = stream.read(&mut chunk).unwrap();
        assert_ne!(count, 0, "client closed before HTTP headers completed");
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + content_length {
        let count = stream.read(&mut chunk).unwrap();
        assert_ne!(count, 0, "client closed before HTTP body completed");
        bytes.extend_from_slice(&chunk[..count]);
    }
    let header = std::str::from_utf8(&bytes[..header_end - 4]).unwrap();
    let mut lines = header.lines();
    let mut request_line = lines.next().unwrap().split_whitespace();
    let method = request_line.next().unwrap().to_owned();
    let target = request_line.next().unwrap().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length]).unwrap();
    Request {
        method,
        target,
        headers,
        body,
    }
}

fn write_response(stream: &mut TcpStream, plan: &ResponsePlan) {
    let reason = if plan.status == 200 { "OK" } else { "Error" };
    let header = format!(
        "HTTP/1.1 {} {reason}\r\nContent-Type: {}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        plan.status,
        plan.content_type,
        plan.body.len()
    );
    stream.write_all(header.as_bytes()).unwrap();
    stream.write_all(&plan.body).unwrap();
    stream.shutdown(std::net::Shutdown::Both).unwrap();
}

fn serve_sequence(
    profile: Profile,
    plans: Vec<ResponsePlan>,
) -> (String, thread::JoinHandle<(Vec<Request>, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let join = thread::spawn(move || {
        let mut requests = Vec::new();
        for plan in plans {
            let (mut stream, _) = listener.accept().unwrap();
            requests.push(read_request(&mut stream));
            write_response(&mut stream, &plan);
        }
        listener.set_nonblocking(true).unwrap();
        let deadline = Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while Instant::now() < deadline {
            match listener.accept() {
                Ok((mut stream, _)) => {
                    let _ = stream.set_read_timeout(Some(Duration::from_millis(200)));
                    let mut byte = [0u8; 1];
                    let _ = stream.read(&mut byte);
                    extra = true;
                    break;
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("loopback accept failed during retry check: {error}"),
            }
        }
        (requests, extra)
    });
    (format!("http://{address}{}", profile.base_path), join)
}

fn validate_request(request: &Request, profile: Profile, key: &str) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, profile.request_target);
    let version_headers = request
        .headers
        .iter()
        .filter(|(name, _)| name == "anthropic-version")
        .count();
    if profile.has_anthropic_version {
        assert_eq!(
            request
                .headers
                .iter()
                .filter(|(name, value)| name == "anthropic-version" && value == "2023-06-01")
                .count(),
            1,
            "Anthropic version header"
        );
    } else {
        assert_eq!(
            version_headers, 0,
            "Meta profile must omit anthropic-version"
        );
    }
    if profile.name == "meta" {
        assert_eq!(
            request.body["thinking"],
            json!({"type":"adaptive","display":"omitted"}),
            "Meta default thinking configuration"
        );
    }
    match profile.auth_header {
        AuthHeader::XApiKey => {
            let keys: Vec<&str> = request
                .headers
                .iter()
                .filter(|(name, _)| name == "x-api-key")
                .map(|(_, value)| value.as_str())
                .collect();
            assert!(
                keys.len() == 1 && keys[0] == key,
                "x-api-key header mismatch"
            );
            assert!(
                request
                    .headers
                    .iter()
                    .all(|(name, _)| name != "authorization"),
                "Anthropic profile must not use Authorization"
            );
        }
        AuthHeader::Bearer => {
            let values: Vec<&str> = request
                .headers
                .iter()
                .filter(|(name, _)| name == "authorization")
                .map(|(_, value)| value.as_str())
                .collect();
            let expected = format!("Bearer {key}");
            assert!(
                values.len() == 1 && values[0] == expected,
                "Bearer header mismatch"
            );
            assert!(
                request.headers.iter().all(|(name, _)| name != "x-api-key"),
                "Bearer profile must not use x-api-key"
            );
        }
    }
}

macro_rules! assert_error {
    ($error:expr, $reason:expr, $message:expr) => {{
        assert_eq!($error.code, "PROVIDER_FAILED");
        assert_eq!($error.reason, $reason);
        assert_eq!($error.message, $message);
    }};
}

macro_rules! assert_key_redacted {
    ($error:expr, $secret:expr) => {{
        assert_eq!($error.code, "PROVIDER_FAILED");
        assert_eq!($error.reason, "InvalidRequest");
        assert!(!$error.message.trim().is_empty());
        let exposed = format!(
            "{} {} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
            $error.code,
            $error.message,
            $error.reason,
            $error.classification,
            $error.provider_code,
            $error.status,
            $error.is_retryable,
            $error.retry_after_ms,
            $error.safe_body
        );
        assert!(
            !exposed.contains($secret),
            "public error fields exposed the synthetic key"
        );
        assert!(
            !format!("{}", $error).contains($secret),
            "Display exposed the synthetic key"
        );
        assert!(
            !format!("{:?}", $error).contains($secret),
            "Debug exposed the synthetic key"
        );
    }};
}

fn error_plan(status: u16, content_type: &'static str, body: Vec<u8>) -> ResponsePlan {
    ResponsePlan {
        status,
        content_type,
        body,
    }
}

#[tokio::test(flavor = "current_thread")]
async fn anthropic_sse_and_http_errors_map_to_public_codes_without_retry() {
    for profile in PROFILES {
        let cases = [
            (
                "provider-internal",
                json!({"type":"error","error":{"type":"overloaded_error","message":"Overloaded"}}),
                "ProviderInternal",
                None,
                "overloaded_error: Overloaded",
            ),
            (
                "context-overflow",
                json!({"type":"error","error":{"type":"invalid_request_error","message":"prompt is too long: 210000 tokens"}}),
                "InvalidRequest",
                Some("context-overflow"),
                "invalid_request_error: prompt is too long: 210000 tokens",
            ),
            (
                "unknown-provider",
                json!({"type":"error"}),
                "UnknownProvider",
                None,
                "Anthropic Messages stream error",
            ),
        ];
        for (name, frame, reason, classification, message) in cases {
            let (base, server) = serve_sequence(
                profile,
                vec![error_plan(200, "text/event-stream", sse_data(&frame))],
            );
            let error = anthropic_messages::generate(
                &base,
                Some(API_KEY),
                &caller(profile, "Hello"),
                Duration::from_secs(5),
            )
            .await
            .unwrap_err();
            assert_error!(&error, reason, message);
            if let Some(classification) = classification {
                assert_eq!(
                    error.classification.as_deref(),
                    Some(classification),
                    "{name} classification"
                );
            }
            let (requests, extra) = server.join().unwrap();
            assert_eq!(requests.len(), 1, "{} {name} request count", profile.name);
            validate_request(&requests[0], profile, API_KEY);
            assert!(!extra, "{} {name} response was retried", profile.name);
        }

        let (base, server) = serve_sequence(
            profile,
            vec![error_plan(
                400,
                "application/json",
                br#"{"type":"error","error":{"type":"invalid_request_error","message":"Bad request"}}"#
                    .to_vec(),
            )],
        );
        let error = anthropic_messages::generate(
            &base,
            Some(API_KEY),
            &caller(profile, "Hello"),
            Duration::from_secs(5),
        )
        .await
        .unwrap_err();
        assert_error!(&error, "InvalidRequest", "Bad request");
        assert_eq!(error.status, Some(400));
        let (requests, extra) = server.join().unwrap();
        assert_eq!(requests.len(), 1, "{} HTTP 400 request count", profile.name);
        validate_request(&requests[0], profile, API_KEY);
        assert!(!extra, "{} HTTP 400 was retried", profile.name);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn zai_provider_code_1261_maps_to_context_overflow_without_retry() {
    let response = br#"{"type":"error","error":{"type":"invalid_request_error","code":"1261","message":"[1261][Prompt too long][2026092913]"}}"#.to_vec();
    let (base, server) = serve_sequence(ZAI, vec![error_plan(400, "application/json", response)]);
    let error = anthropic_messages::generate(
        &base,
        Some(API_KEY),
        &caller(ZAI, "Hello"),
        Duration::from_secs(5),
    )
    .await
    .unwrap_err();
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.classification.as_deref(), Some("context-overflow"));
    assert_eq!(error.provider_code.as_deref(), Some("1261"));
    assert_eq!(error.status, Some(400));
    assert!(
        !error.is_retryable,
        "context overflow must not be retryable"
    );
    assert!(
        error
            .message
            .contains("[1261][Prompt too long][2026092913]"),
        "public error message omitted the safe provider text"
    );
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1, "Z.AI 1261 request count");
    validate_request(&requests[0], ZAI, API_KEY);
    assert!(!extra, "Z.AI 1261 response was retried");
}

#[tokio::test(flavor = "current_thread")]
async fn echoed_key_is_redacted_and_explicit_recovery_succeeds() {
    for profile in PROFILES {
        let secret = format!(
            "{}_ECHO_{}",
            profile.name.to_ascii_uppercase(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        );
        let plans = vec![
            error_plan(
                400,
                "application/json",
                serde_json::to_vec(&json!({"type":"error","error":{"type":"invalid_request_error","message":secret.clone()}})).unwrap(),
            ),
            error_plan(
                200,
                "text/event-stream",
                sse_data(
                    &json!({"type":"error","error":{"type":"invalid_request_error","message":secret.clone()}}),
                ),
            ),
            error_plan(
                200,
                "text/event-stream",
                anthropic_sse(&successful_frames("Recovered")),
            ),
        ];
        let (base, server) = serve_sequence(profile, plans);
        let first = anthropic_messages::generate(
            &base,
            Some(&secret),
            &caller(profile, "Hello"),
            Duration::from_secs(5),
        )
        .await
        .unwrap_err();
        assert_key_redacted!(&first, &secret);
        assert_eq!(first.status, Some(400));

        let echoed = anthropic_messages::generate(
            &base,
            Some(&secret),
            &caller(profile, "Echo key"),
            Duration::from_secs(5),
        )
        .await
        .unwrap_err();
        assert_key_redacted!(&echoed, &secret);

        let recovered = anthropic_messages::generate(
            &base,
            Some(&secret),
            &caller(profile, "Recover"),
            Duration::from_secs(5),
        )
        .await
        .unwrap();
        assert_eq!(recovered["text"], "Recovered");
        assert_eq!(recovered["finishReason"]["normalized"], "stop");
        assert_eq!(recovered["finishReason"]["raw"], "end_turn");
        let (requests, extra) = server.join().unwrap();
        assert_eq!(
            requests.len(),
            3,
            "{} error/recovery request count",
            profile.name
        );
        for request in &requests {
            validate_request(request, profile, &secret);
            assert!(
                !request.body.to_string().contains(&secret),
                "synthetic key appeared in request body"
            );
        }
        assert!(!extra, "{} recovery emitted an extra request", profile.name);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn anthropic_stream_cancellation_child_is_reaped_and_recovers_after_eof() {
    if std::env::var_os(CHILD_ENV).is_some() {
        let name = std::env::var(CHILD_PROFILE_ENV).expect("parent-provided profile name");
        cancellation_child(profile_named(&name)).await;
        return;
    }

    for profile in PROFILES {
        cancellation_parent(profile).await;
    }
}

async fn cancellation_parent(profile: Profile) {
    let started = Instant::now();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let root = OwnedTempRoot::create();
    let server_root = root.path().to_path_buf();
    let server = thread::spawn(move || {
        let accept_until = Instant::now() + Duration::from_secs(10);
        let (mut first_stream, _) = loop {
            match listener.accept() {
                Ok(accepted) => break accepted,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    assert!(
                        Instant::now() < accept_until,
                        "child did not connect for cancellation stream"
                    );
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("listener accept failed: {error}"),
            }
        };
        let first_request = read_request(&mut first_stream);
        let headers = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n";
        first_stream.write_all(headers.as_bytes()).unwrap();
        let first_frame = json!({"type":"message_start","message":{"usage":{"input_tokens":5}}});
        let second_frame = json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}});
        for (index, frame) in [first_frame, second_frame].into_iter().enumerate() {
            let data = anthropic_sse(&[frame]);
            let write = (|| -> std::io::Result<()> {
                first_stream.write_all(format!("{:X}\r\n", data.len()).as_bytes())?;
                first_stream.write_all(&data)?;
                first_stream.write_all(b"\r\n")?;
                first_stream.flush()
            })();
            if let Err(error) = write {
                let expected_closed_peer = matches!(
                    error.kind(),
                    std::io::ErrorKind::BrokenPipe
                        | std::io::ErrorKind::ConnectionReset
                        | std::io::ErrorKind::ConnectionAborted
                );
                if index == 1 && expected_closed_peer {
                    break;
                }
                panic!("loopback stream write failed");
            }
        }
        first_stream
            .set_read_timeout(Some(Duration::from_secs(3)))
            .unwrap();
        let mut byte = [0u8; 1];
        let closed = match first_stream.read(&mut byte) {
            Ok(0) => true,
            Err(error) if error.kind() == std::io::ErrorKind::ConnectionReset => true,
            _ => false,
        };
        if closed {
            std::fs::write(server_root.join("first-stream-closed"), b"observed").unwrap();
        } else {
            return (first_request, None, false, false, address);
        }

        let recovery_deadline = Instant::now() + Duration::from_secs(7);
        let (mut recovery_stream, _) = loop {
            match listener.accept() {
                Ok(accepted) => break accepted,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    if Instant::now() >= recovery_deadline {
                        return (first_request, None, true, false, address);
                    }
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("listener accept failed waiting for recovery: {error}"),
            }
        };
        let recovery_request = read_request(&mut recovery_stream);
        let body = anthropic_sse(&successful_frames("Recovered"));
        let response = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        recovery_stream.write_all(response.as_bytes()).unwrap();
        recovery_stream.write_all(&body).unwrap();
        recovery_stream.shutdown(std::net::Shutdown::Both).unwrap();
        let extra_deadline = Instant::now() + Duration::from_millis(100);
        let mut extra = false;
        while Instant::now() < extra_deadline {
            match listener.accept() {
                Ok((_stream, _)) => {
                    extra = true;
                    break;
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("listener accept failed during extra request check: {error}"),
            }
        }
        (first_request, Some(recovery_request), true, extra, address)
    });

    let url = format!("http://{address}{}", profile.base_path);
    let executable = std::env::current_exe().unwrap();
    let mut child = Command::new(executable)
        .arg("--exact")
        .arg("anthropic_stream_cancellation_child_is_reaped_and_recovers_after_eof")
        .arg("--nocapture")
        .env(CHILD_ENV, "1")
        .env(CHILD_URL_ENV, &url)
        .env(CHILD_PROFILE_ENV, profile.name)
        .env(CHILD_ROOT_ENV, root.path())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();

    let child_status = match tokio::time::timeout(Duration::from_secs(10), child.wait()).await {
        Ok(status) => Some(status.unwrap()),
        Err(_) => {
            let _ = child.kill().await;
            let _ = child.wait().await;
            None
        }
    };
    let server_result = server.join();
    let eof_marker = root.path().join("first-stream-closed").exists();
    root.remove();
    assert!(
        child_status.is_some(),
        "cancellation child exceeded ten-second deadline"
    );
    assert!(
        child_status.unwrap().success(),
        "cancellation child exited unsuccessfully"
    );
    let (first, recovery, closed, extra, address) =
        server_result.expect("cancellation listener thread failed");
    assert!(eof_marker, "EOF marker missing before recovery");
    assert!(
        closed,
        "receiver did not observe EOF/reset within three seconds"
    );
    assert!(!extra, "unexpected request after recovery");
    assert_request(&first, profile, "Hello");
    let recovery = recovery.expect("same child did not issue explicit recovery request");
    assert_request(&recovery, profile, "Recover");
    let refused = tokio::time::timeout(Duration::from_secs(3), async {
        loop {
            match tokio::net::TcpStream::connect(address).await {
                Err(error) if error.kind() == std::io::ErrorKind::ConnectionRefused => break true,
                Err(_) => tokio::time::sleep(Duration::from_millis(20)).await,
                Ok(stream) => {
                    drop(stream);
                    break false;
                }
            }
        }
    })
    .await
    .unwrap_or(false);
    assert!(refused, "stopped listener did not refuse a new connection");
    assert!(
        started.elapsed() <= Duration::from_secs(40),
        "cancellation exceeded the shared watchdog"
    );
}

fn assert_request(request: &Request, profile: Profile, prompt: &str) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, profile.request_target);
    assert_eq!(request.body["model"], profile.model);
    assert_eq!(request.body["max_tokens"], 20);
    assert_eq!(request.body["stream"], true);
    let messages = request.body["messages"].as_array().unwrap();
    assert_eq!(messages.len(), 1);
    assert_eq!(messages[0]["role"], "user");
    assert_eq!(messages[0]["content"][0]["text"], prompt);
    validate_request(request, profile, API_KEY);
}

async fn cancellation_child(profile: Profile) {
    let url = std::env::var(CHILD_URL_ENV).expect("parent-provided loopback URL");
    let root = PathBuf::from(std::env::var(CHILD_ROOT_ENV).expect("parent-owned temporary root"));
    let input = caller(profile, "Hello");
    let mut events = Vec::new();
    anthropic_messages::stream(
        &url,
        Some(API_KEY),
        &input,
        Duration::from_secs(3),
        |event| {
            events.push(event.clone());
            if event["type"] == "step-start" {
                ControlFlow::Break(())
            } else {
                ControlFlow::Continue(())
            }
        },
    )
    .await
    .unwrap();
    assert_eq!(events, vec![json!({"type":"step-start","index":0})]);
    tokio::time::timeout(Duration::from_secs(3), async {
        while !root.join("first-stream-closed").exists() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("parent has not confirmed EOF/reset before recovery");
    let recovered = anthropic_messages::generate(
        &url,
        Some(API_KEY),
        &caller(profile, "Recover"),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    assert_eq!(recovered["text"], "Recovered");
    assert_eq!(recovered["finishReason"]["normalized"], "stop");
    assert_eq!(recovered["finishReason"]["raw"], "end_turn");
}
