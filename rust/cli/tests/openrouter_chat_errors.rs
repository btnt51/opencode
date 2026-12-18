use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

#[path = "support/chat_error_checks.rs"]
mod chat_error_checks;

use chat_error_checks::{run_cancel_case, CancelCase};

#[derive(Debug)]
struct Request {
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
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
        assert_ne!(count, 0, "client closed before request headers completed");
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + content_length {
        let count = stream.read(&mut chunk).unwrap();
        assert_ne!(count, 0, "client closed before request body completed");
        bytes.extend_from_slice(&chunk[..count]);
    }
    let header = std::str::from_utf8(&bytes[..header_end - 4]).unwrap();
    let mut lines = header.lines();
    let target = lines
        .next()
        .unwrap()
        .split_whitespace()
        .nth(1)
        .unwrap()
        .to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length]).unwrap();
    Request {
        target,
        headers,
        body,
    }
}

fn write_response(stream: &mut TcpStream, status: u16, content_type: &str, body: &[u8]) {
    let reason = if status == 200 { "OK" } else { "Error" };
    let header = format!(
        "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        body.len()
    );
    stream.write_all(header.as_bytes()).unwrap();
    stream.write_all(body).unwrap();
    stream.shutdown(std::net::Shutdown::Both).unwrap();
}

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body.extend_from_slice(b"data: [DONE]\n\n");
    body
}

fn prompt(body: &Value) -> &str {
    body["messages"][0]["content"].as_str().unwrap()
}

fn serve_error_then_recovery(
    mode: &'static str,
) -> (String, thread::JoinHandle<(Vec<Request>, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let deadline = Instant::now() + Duration::from_secs(8);
        let mut requests = Vec::new();
        let mut recovered = false;
        while Instant::now() < deadline && !recovered {
            match listener.accept() {
                Ok((mut stream, _)) => {
                    let request = read_request(&mut stream);
                    let is_recovery = prompt(&request.body) == "Recover";
                    if is_recovery {
                        let response = sse(&[
                            json!({"choices":[{"index":0,"delta":{"content":"Recovered"},"finish_reason":null}]}),
                            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
                        ]);
                        write_response(&mut stream, 200, "text/event-stream", &response);
                        recovered = true;
                    } else if mode == "http400" {
                        write_response(
                            &mut stream,
                            400,
                            "application/json",
                            br#"{"error":{"code":"fixture_invalid","message":"Fixture invalid"}}"#,
                        );
                    } else {
                        let body =
                            sse(&[json!({"error":{"code":502,"message":"Provider disconnected"}})]);
                        write_response(&mut stream, 200, "text/event-stream", &body);
                    }
                    requests.push(request);
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(10));
                }
                Err(error) => panic!("loopback accept failed: {error}"),
            }
        }
        let mut extra = false;
        if recovered {
            let extra_deadline = Instant::now() + Duration::from_millis(150);
            while Instant::now() < extra_deadline {
                match listener.accept() {
                    Ok((mut stream, _)) => {
                        let request = read_request(&mut stream);
                        requests.push(request);
                        extra = true;
                        break;
                    }
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(5));
                    }
                    Err(error) => panic!("loopback accept failed after recovery: {error}"),
                }
            }
        }
        (requests, extra)
    });
    (format!("http://{address}/api/v1"), join)
}

fn native_caller(prompt: &str) -> Value {
    json!({
        "model":{"id":"openai/gpt-4o-mini","provider":"openrouter","route":{"id":"openrouter"}},
        "prompt":prompt,
        "cache":"none",
        "generation":{"maxTokens":20}
    })
}

fn expected_body(prompt: &str) -> Value {
    json!({
        "model":"openai/gpt-4o-mini",
        "messages":[{"role":"user","content":prompt}],
        "stream":true,
        "stream_options":{"include_usage":true},
        "max_completion_tokens":20,
        "usage":{"include":true}
    })
}

fn assert_recovery(error: &opencode_rust::openai_chat::Error) {
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.status, Some(400));
    assert_eq!(error.provider_code.as_deref(), Some("fixture_invalid"));
    assert!(!error.is_retryable);
    assert!(!error.message.trim().is_empty());
    assert!(error.message.contains("Fixture invalid"));
}

#[tokio::test(flavor = "current_thread")]
async fn openrouter_http_400_is_classified_without_retry_and_recovers_explicitly() {
    let (base, server) = serve_error_then_recovery("http400");
    let error = opencode_rust::openai_chat::generate(
        &base,
        None,
        &native_caller("Hello"),
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    assert_recovery(&error);
    let recovered = opencode_rust::openai_chat::generate(
        &base,
        None,
        &native_caller("Recover"),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    assert_eq!(recovered["text"], "Recovered");
    assert_eq!(
        recovered["finishReason"]["normalized"], "stop",
        "HTTP 400 recovery finish reason"
    );
    let (requests, extra) = server.join().unwrap();
    assert!(!extra, "unexpected request after explicit recovery");
    assert_eq!(requests.len(), 2, "HTTP 400 request was retried");
    assert_eq!(requests[0].target, "/api/v1/chat/completions");
    assert_eq!(requests[0].body, expected_body("Hello"));
    assert_eq!(requests[1].target, "/api/v1/chat/completions");
    assert_eq!(requests[1].body, expected_body("Recover"));
}

#[tokio::test(flavor = "current_thread")]
async fn openrouter_error_sse_frame_is_provider_internal_and_recovers() {
    let (base, server) = serve_error_then_recovery("sse-error");
    let error = opencode_rust::openai_chat::generate(
        &base,
        None,
        &native_caller("Hello"),
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "ProviderInternal");
    assert!(error.message.contains("Provider disconnected"));
    let recovered = opencode_rust::openai_chat::generate(
        &base,
        None,
        &native_caller("Recover"),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    assert_eq!(recovered["text"], "Recovered");
    assert_eq!(
        recovered["finishReason"]["normalized"], "stop",
        "SSE error recovery finish reason"
    );
    let (requests, extra) = server.join().unwrap();
    assert!(!extra, "unexpected request after explicit recovery");
    assert_eq!(requests.len(), 2, "SSE error request was retried");
    assert_eq!(requests[0].body, expected_body("Hello"));
    assert_eq!(requests[1].body, expected_body("Recover"));
}

#[tokio::test(flavor = "current_thread")]
async fn openrouter_stream_cancellation_closes_before_recovery() {
    run_cancel_case(CancelCase {
        test_name: "openrouter_stream_cancellation_closes_before_recovery",
        api_path: "/api/v1",
        cancel_caller: native_caller("Hello"),
        cancel_body: expected_body("Hello"),
        recovery_caller: native_caller("Recover"),
        recovery_body: expected_body("Recover"),
        recovery_text: "Recovered",
    })
    .await;
}

#[tokio::test(flavor = "current_thread")]
async fn openrouter_echoed_api_key_is_removed_from_every_public_error_surface() {
    let secret = format!(
        "OPENROUTER_SYNTHETIC_{}",
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    );
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let echoed_error = sse(&[json!({"error":{"code":502,"message":secret.clone()}})]);
    let server = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let request = read_request(&mut stream);
        write_response(&mut stream, 200, "text/event-stream", &echoed_error);
        listener.set_nonblocking(true).unwrap();
        let deadline = Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while Instant::now() < deadline {
            match listener.accept() {
                Ok((mut extra_stream, _)) => {
                    let _extra_request = read_request(&mut extra_stream);
                    extra = true;
                    break;
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("loopback accept failed during no-retry check: {error}"),
            }
        }
        (request, extra)
    });
    let base = format!("http://{address}/api/v1");
    let error = opencode_rust::openai_chat::generate(
        &base,
        Some(&secret),
        &native_caller("Hello"),
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "secret-bearing provider error was retried");
    assert_eq!(request.target, "/api/v1/chat/completions");
    let authorization: Vec<&str> = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect();
    assert!(
        authorization.len() == 1 && authorization[0] == format!("Bearer {secret}"),
        "synthetic API key Authorization was not sent exactly once"
    );
    assert_eq!(request.body, expected_body("Hello"));
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "ProviderInternal");
    assert!(!error.message.trim().is_empty());
    let public = format!(
        "{} {} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
        error.code,
        error.message,
        error.reason,
        error.provider_code,
        error.status,
        error.is_retryable,
        error.retry_after_ms,
        error.safe_body,
        error
    );
    assert!(
        !public.contains(&secret),
        "error surfaces exposed the synthetic key"
    );
    assert!(
        !format!("{error}").contains(&secret),
        "Display exposed the synthetic key"
    );
    assert!(
        !format!("{error:?}").contains(&secret),
        "Debug exposed the synthetic key"
    );
}
