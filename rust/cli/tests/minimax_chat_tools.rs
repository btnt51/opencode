use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const FIXTURE: &str =
    include_str!("fixtures/minimax-chat/m3-continues-a-tool-loop-with-default-thinking.json");

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn fixture() -> Value {
    serde_json::from_str(FIXTURE).unwrap()
}

async fn mock(
    body: Vec<u8>,
    content_type: &str,
) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let content_type = content_type.to_owned();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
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

fn assert_post(request: &Request, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(request.body, *expected_body);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
}

fn expected_bodies(fixture: &Value) -> Vec<Value> {
    fixture["interactions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|interaction| {
            serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap()
        })
        .collect()
}

fn response_frames(interaction: &Value) -> (Vec<Value>, String, Value) {
    let mut frames = Vec::new();
    let mut reasoning = String::new();
    let body = interaction["response"]["body"].as_str().unwrap();
    for line in body.lines() {
        if let Some(data) = line.strip_prefix("data: ") {
            let frame: Value = serde_json::from_str(data).unwrap();
            for choice in frame["choices"].as_array().into_iter().flatten() {
                if let Some(text) = choice["delta"]["reasoning_content"].as_str() {
                    reasoning.push_str(text);
                }
            }
            frames.push(frame);
        }
    }
    let usage = frames
        .iter()
        .rev()
        .find_map(|frame| {
            frame
                .get("usage")
                .filter(|usage| usage.is_object())
                .cloned()
        })
        .unwrap();
    (frames, reasoning, usage)
}

fn caller_for_first(body: &Value, tool_choice: Value) -> Value {
    json!({
        "model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},
        "messages":[body["messages"][0].clone()],
        "tools":body["tools"],
        "generation":{"maxTokens":1536},
        "toolChoice":tool_choice
    })
}

async fn generate(caller: &Value, interaction: &Value) -> (Value, Request, bool) {
    let response_body = interaction["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let content_type = interaction["response"]["headers"]["content-type"]
        .as_str()
        .unwrap();
    let (base_url, server) = mock(response_body, content_type).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    (result, request, extra)
}

#[tokio::test(flavor = "current_thread")]
async fn minimax_m3_tool_loop_uses_actual_assistant_message_and_id() {
    let fixture = fixture();
    let interactions = fixture["interactions"].as_array().unwrap();
    let expected = expected_bodies(&fixture);
    let caller1 = caller_for_first(&expected[0], json!({"type":"auto"}));
    let (result1, request1, extra1) = generate(&caller1, &interactions[0]).await;
    assert_post(&request1, &expected[0]);
    assert!(!extra1);
    assert_eq!(
        result1["finishReason"],
        json!({"normalized":"tool-calls","raw":"tool_calls"})
    );
    assert_eq!(
        result1["tool_calls"],
        json!([
            {"id":"call_b20d520207124ba0917031bd","name":"get_weather","input":{"city":"Paris"}}
        ])
    );
    assert_eq!(result1["usage"]["inputTokens"], 428);
    assert_eq!(result1["usage"]["outputTokens"], 75);
    assert_eq!(result1["usage"]["totalTokens"], 503);
    assert!(result1["usage"].get("reasoningTokens").is_none());

    let assembled1 =
        opencode_rust::openai_chat::from_events(result1["events"].as_array().unwrap()).unwrap();
    let (_, expected_reasoning1, raw_usage1) = response_frames(&interactions[0]);
    assert_eq!(assembled1["reasoning"], expected_reasoning1);
    assert_eq!(result1["usage"]["providerMetadata"]["minimax"], raw_usage1);
    let assistant = assembled1["message"].clone();
    let call_id = result1["tool_calls"][0]["id"].as_str().unwrap();
    let user = expected[0]["messages"][0].clone();
    let tool_result = json!({
        "role":"tool",
        "content":[{"type":"tool-result","id":call_id,"name":"get_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]
    });
    let mut caller2 = caller1.clone();
    caller2["messages"] = json!([user, assistant, tool_result]);
    caller2["toolChoice"] = json!({"type":"none"});

    let (result2, request2, extra2) = generate(&caller2, &interactions[1]).await;
    assert_post(&request2, &expected[1]);
    assert!(!extra2);
    assert_eq!(
        result2["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert!(
        result2.get("tool_calls").is_none()
            || result2["tool_calls"]
                .as_array()
                .is_some_and(|calls| calls.is_empty())
    );
    assert_eq!(
        result2["text"],
        "The weather in Paris is currently sunny with a temperature of 18°C."
    );
    assert_eq!(result2["usage"]["inputTokens"], 304);
    assert_eq!(result2["usage"]["outputTokens"], 40);
    assert_eq!(result2["usage"]["totalTokens"], 344);
    assert!(result2["usage"].get("reasoningTokens").is_none());
    let (_, expected_reasoning2, raw_usage2) = response_frames(&interactions[1]);
    let assembled2 =
        opencode_rust::openai_chat::from_events(result2["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled2["reasoning"], expected_reasoning2);
    assert_eq!(result2["usage"]["providerMetadata"]["minimax"], raw_usage2);
}
