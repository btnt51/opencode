use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const FIXTURE: &str = include_str!("fixtures/groq-chat/streams-qwen-parsed-reasoning.json");

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn mock(body: Vec<u8>) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
        stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}"), task)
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

fn recorded_frames(body: &str) -> (Vec<Value>, String, bool) {
    let mut frames = Vec::new();
    let mut reasoning = String::new();
    let mut sentinel = false;
    for line in body.lines() {
        if let Some(data) = line.strip_prefix("data: ") {
            if data == "[DONE]" {
                sentinel = true;
                continue;
            }
            let frame: Value = serde_json::from_str(data).unwrap();
            for choice in frame["choices"].as_array().into_iter().flatten() {
                if let Some(text) = choice["delta"]["reasoning"].as_str() {
                    reasoning.push_str(text);
                }
            }
            frames.push(frame);
        }
    }
    (frames, reasoning, sentinel)
}

fn caller() -> Value {
    json!({
        "model":{"id":"qwen/qwen3.6-27b","provider":"groq","route":{"id":"groq-chat"}},
        "prompt":"What is 173 multiplied by 219? Think through the arithmetic, then reply with only the final integer.",
        "generation":{"maxTokens":2048},
        "providerOptions":{"reasoningEffort":"default"}
    })
}

#[tokio::test(flavor = "current_thread")]
async fn qwen_reasoning_matches_recorded_stream_and_usage() {
    let fixture: Value = serde_json::from_str(FIXTURE).unwrap();
    let interaction = &fixture["interactions"][0];
    let expected_body: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let response_body = interaction["response"]["body"].as_str().unwrap();
    let (frames, expected_reasoning, has_sentinel) = recorded_frames(response_body);
    assert!(has_sentinel);
    let (base_url, server) = mock(response_body.as_bytes().to_vec()).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        &caller(),
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/openai/v1/chat/completions");
    assert_eq!(request.body, expected_body);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
    assert!(!extra, "generate sent more than one request");
    assert_eq!(result["text"], "37887");
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert_eq!(result["usage"]["inputTokens"], 36);
    assert_eq!(result["usage"]["outputTokens"], 479);
    assert_eq!(result["usage"]["totalTokens"], 515);
    assert_eq!(result["usage"]["reasoningTokens"], 471);
    let usage_frame = frames.last().unwrap();
    assert_eq!(
        result["usage"]["providerMetadata"]["groq"],
        usage_frame["usage"]
    );
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["reasoning"], expected_reasoning);
}
