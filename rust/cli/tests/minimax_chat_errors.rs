use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

#[path = "support/chat_error_checks.rs"]
mod chat_error_checks;

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn read_request(stream: &mut TcpStream) -> io::Result<Request> {
    let mut bytes = Vec::new();
    let mut chunk = [0_u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let head = std::str::from_utf8(&bytes[..position])
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
            let content_length = head
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>())
                .transpose()
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?
                .unwrap_or(0);
            break (header_end, content_length);
        }
        let count = stream.read(&mut chunk).await?;
        if count == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "request headers ended early",
            ));
        }
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + content_length {
        let count = stream.read(&mut chunk).await?;
        if count == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "request body ended early",
            ));
        }
        bytes.extend_from_slice(&chunk[..count]);
    }
    let head = std::str::from_utf8(&bytes[..header_end - 4])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    let mut lines = head.lines();
    let mut request_line = lines.next().unwrap_or_default().split_whitespace();
    let method = request_line.next().unwrap_or_default().to_owned();
    let target = request_line.next().unwrap_or_default().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(Request {
        method,
        target,
        headers,
        body,
    })
}

async fn mock_response(
    status: u16,
    content_type: &str,
    body: Vec<u8>,
) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let content_type = content_type.to_owned();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let reason = if status == 200 { "OK" } else { "Error" };
        let headers = format!(
            "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(headers.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
        stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}"), task)
}

fn caller(prompt: &str) -> Value {
    json!({
        "model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},
        "prompt":prompt,
        "generation":{"maxTokens":20},
        "providerOptions":{"thinking":{"type":"disabled"}}
    })
}

fn expected_body(prompt: &str) -> Value {
    json!({
        "model":"MiniMax-M3",
        "messages":[{"role":"user","content":prompt}],
        "stream":true,
        "stream_options":{"include_usage":true},
        "max_completion_tokens":20,
        "thinking":{"type":"disabled"},
        "reasoning_split":true
    })
}

fn assert_post(request: &Request, prompt: &str) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(request.body, expected_body(prompt));
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
    assert!(request.body.get("tools").is_none());
    assert!(request.body.get("store").is_none());
}

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
        body.extend_from_slice(b"\n\n");
    }
    body.extend_from_slice(b"data: [DONE]\n\n");
    body
}

#[tokio::test(flavor = "current_thread")]
async fn minimax_http_400_does_not_retry_and_explicit_call_recovers() {
    let bad_body =
        br#"{"error":{"message":"Bad request","type":"invalid_request_error"}}"#.to_vec();
    let (url, server) = mock_response(400, "application/json", bad_body).await;
    let error = opencode_rust::openai_chat::generate(
        &format!("{url}/v1"),
        None,
        &caller("Say hello."),
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, "Say hello.");
    assert!(!extra, "failed request was retried");
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.status, Some(400));
    assert_eq!(error.message, "Bad request");

    let recovery_prompt = "MINIMAX_RECOVERY_UNIQUE_PROMPT";
    let recovery_answer = "MINIMAX_RECOVERY_UNIQUE_ANSWER";
    let frames = [
        json!({"choices":[{"index":0,"delta":{"content":recovery_answer},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (url, server) = mock_response(200, "text/event-stream", sse(&frames)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{url}/v1"),
        None,
        &caller(recovery_prompt),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, recovery_prompt);
    assert!(!extra);
    assert_eq!(result["text"], recovery_answer);
}

#[tokio::test(flavor = "current_thread")]
async fn minimax_stream_cancel_closes_socket_then_same_process_recovers() {
    let cancel_prompt = "Say hello.";
    let recovery_prompt = "MINIMAX_RECOVERY_AFTER_CANCEL_UNIQUE";
    let recovery_text = "MINIMAX_CANCEL_RECOVERY";
    chat_error_checks::run_cancel_case(chat_error_checks::CancelCase {
        test_name: "minimax_stream_cancel_closes_socket_then_same_process_recovers",
        api_path: "/v1",
        cancel_caller: caller(cancel_prompt),
        cancel_body: expected_body(cancel_prompt),
        recovery_caller: caller(recovery_prompt),
        recovery_body: expected_body(recovery_prompt),
        recovery_text,
    })
    .await;
}
