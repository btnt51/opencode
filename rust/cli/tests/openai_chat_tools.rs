use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const FIXTURE: &str = include_str!("fixtures/openai-chat/openai-chat-tools.json");

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn fixture() -> Value {
    serde_json::from_str(FIXTURE).unwrap()
}

fn caller_for_interaction(fixture: &Value, index: usize) -> Value {
    let mut caller = fixture["caller"].clone();
    let body = &fixture["interactions"][index]["request"]["body"];
    caller["messages"] = body["messages"].clone();
    caller["tools"] = body["tools"].clone();
    caller
}

fn tool_caller(fixture: &Value) -> Value {
    caller_for_interaction(fixture, 0)
}

fn sse_body(frames: &[Value], crlf: bool) -> Vec<u8> {
    let line_end = if crlf { "\r\n" } else { "\n" };
    let mut body = Vec::new();
    for frame in frames {
        if frame.as_str() == Some("[DONE]") {
            body.extend_from_slice(format!("data: [DONE]{line_end}{line_end}").as_bytes());
        } else {
            body.extend_from_slice(b"data: ");
            body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
            body.extend_from_slice(line_end.as_bytes());
            body.extend_from_slice(line_end.as_bytes());
        }
    }
    body
}

async fn mock_frames(
    status: u16,
    content_type: String,
    frames: Vec<Value>,
    crlf: bool,
    fragmented: bool,
) -> (String, tokio::task::JoinHandle<(CapturedRequest, bool)>) {
    mock_body(status, content_type, sse_body(&frames, crlf), fragmented).await
}

async fn mock_body(
    status: u16,
    content_type: String,
    body: Vec<u8>,
    fragmented: bool,
) -> (String, tokio::task::JoinHandle<(CapturedRequest, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let header = format!(
            "HTTP/1.1 {status} OK\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        if fragmented {
            write_fragmented(&mut stream, &body).await;
        } else {
            let _ = stream.write_all(&body).await;
        }
        let _ = stream.shutdown().await;
        let extra_request = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra_request)
    });
    (format!("http://{address}/v1"), task)
}

async fn write_fragmented(stream: &mut TcpStream, body: &[u8]) {
    let mut cuts = Vec::new();
    for (index, pair) in body.windows(2).enumerate() {
        if pair == b"\r\n" {
            cuts.push(index + 1);
        }
        if pair[0] >= 0xC2 && pair[0] <= 0xF4 && pair[1] & 0xC0 == 0x80 {
            cuts.push(index + 1);
            break;
        }
    }
    cuts.sort_unstable();
    cuts.dedup();
    let mut start = 0;
    for end in cuts.into_iter().chain(std::iter::once(body.len())) {
        if start < end {
            let _ = stream.write_all(&body[start..end]).await;
            tokio::time::sleep(Duration::from_millis(1)).await;
        }
        start = end;
    }
}

async fn read_request(stream: &mut TcpStream) -> io::Result<CapturedRequest> {
    let mut bytes = Vec::new();
    let mut chunk = [0_u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let headers = std::str::from_utf8(&bytes[..position])
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
            let content_length = headers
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
    let text = std::str::from_utf8(&bytes[..header_end - 4])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    let mut lines = text.lines();
    let request_line = lines
        .next()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "request line missing"))?;
    let mut parts = request_line.split_whitespace();
    let method = parts.next().unwrap_or_default().to_owned();
    let target = parts.next().unwrap_or_default().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(CapturedRequest {
        method,
        target,
        headers,
        body,
    })
}

fn assert_request(request: CapturedRequest, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(
        request
            .headers
            .iter()
            .find(|(name, _)| name == "content-type")
            .map(|(_, value)| value.split(';').next().unwrap_or(value).trim()),
        Some("application/json")
    );
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
    assert_eq!(&request.body, expected_body);
}

fn project_result(result: &Value) -> Value {
    let mut projected = result.clone();
    if let Some(events) = projected.get_mut("events").and_then(Value::as_array_mut) {
        for event in events {
            if event.get("type").and_then(Value::as_str) == Some("tool-input-delta") {
                if let Some(object) = event.as_object_mut() {
                    object.remove("input");
                }
            }
        }
    }
    projected
}

async fn call_with_frames(fixture: &Value, interaction_index: usize) {
    let interaction = &fixture["interactions"][interaction_index];
    let request_body = &interaction["request"]["body"];
    let frames = interaction["response"]["frames"]
        .as_array()
        .unwrap()
        .clone();
    let content_type = interaction["response"]["content_type"]
        .as_str()
        .unwrap()
        .to_owned();
    let status = interaction["response"]["status"].as_u64().unwrap() as u16;
    let (base_url, server) = mock_frames(status, content_type, frames, false, false).await;
    let caller = caller_for_interaction(fixture, interaction_index);
    let result =
        opencode_rust::openai_chat::generate(&base_url, None, &caller, Duration::from_secs(3))
            .await
            .unwrap();
    let (request, extra_request) = server.await.unwrap();
    assert_request(request, request_body);
    assert!(!extra_request, "generate sent an additional HTTP request");
    assert_eq!(project_result(&result), interaction["result"]);
}

#[tokio::test(flavor = "current_thread")]
async fn candidate_tools_transformation_matches_both_http_interactions() {
    let fixture = fixture();
    call_with_frames(&fixture, 0).await;
    call_with_frames(&fixture, 1).await;
}

#[tokio::test(flavor = "current_thread")]
async fn fragmented_crlf_utf8_and_interleaved_tools_keep_call_identity() {
    let fixture = fixture();
    let mut caller = caller_for_interaction(&fixture, 0);
    caller["tools"] = json!([
        {"type": "function", "function": {"name": "get_weather", "description": "weather", "parameters": {"type": "object"}}},
        {"type": "function", "function": {"name": "lookup", "description": "lookup", "parameters": {"type": "object"}}},
    ]);
    let weather_parts = [
        r#"{"city":"東"#,
        r#"京","note":"a"#,
        r#"\"quoted\" value"}"#,
    ];
    let lookup_parts = [r#"{"query":"caf"#, r#"é","path":"C:"#, r#"\\tmp"}"#];
    let arguments_weather = weather_parts.concat();
    let arguments_lookup = lookup_parts.concat();
    assert_eq!(
        serde_json::from_str::<Value>(&arguments_weather).unwrap(),
        json!({"city": "東京", "note": "a\"quoted\" value"})
    );
    assert_eq!(
        serde_json::from_str::<Value>(&arguments_lookup).unwrap(),
        json!({"query": "café", "path": "C:\\tmp"})
    );

    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": null,
            "tool_calls": [
                {"index": 0, "id": "call_weather", "type": "function", "function": {"name": "get_weather", "arguments": ""}},
                {"index": 1, "id": "call_lookup", "type": "function", "function": {"name": "lookup", "arguments": ""}}
            ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 1, "function": {"arguments": lookup_parts[0]}}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "function": {"arguments": weather_parts[0]}}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 1, "function": {"arguments": lookup_parts[1]}}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "function": {"arguments": weather_parts[1]}}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 1, "function": {"arguments": lookup_parts[2]}}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "function": {"arguments": weather_parts[2]}}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}),
        json!("[DONE]"),
    ];
    let mut request_body = fixture["interactions"][0]["request"]["body"].clone();
    request_body["tools"] = caller["tools"].clone();
    let content_type = fixture["interactions"][0]["response"]["content_type"]
        .as_str()
        .unwrap()
        .to_owned();
    let (base_url, server) = mock_frames(200, content_type, frames, true, true).await;
    let result =
        opencode_rust::openai_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra_request) = server.await.unwrap();
    assert_request(request, &request_body);
    assert!(
        !extra_request,
        "fragmented call emitted an additional HTTP request"
    );
    assert_eq!(
        result["finishReason"],
        json!({"normalized": "tool-calls", "raw": "tool_calls"})
    );
    assert_eq!(
        result["tool_calls"],
        json!([
            {"id": "call_weather", "name": "get_weather", "input": {"city": "東京", "note": "a\"quoted\" value"}},
            {"id": "call_lookup", "name": "lookup", "input": {"query": "café", "path": "C:\\tmp"}},
        ])
    );
}

fn assert_limit_error(result: Result<Value, opencode_rust::openai_chat::Error>, canary: &str) {
    let error = match result {
        Err(error) => error,
        Ok(_) => panic!("over-limit tool response unexpectedly succeeded"),
    };
    assert_eq!(error.code, "LIMIT_EXCEEDED");
    assert!(
        !error.message.contains(canary),
        "error exposed raw provider payload"
    );
}

async fn assert_limit_and_recover(fixture: &Value, body: Vec<u8>, canary: &str) {
    let request_body = &fixture["interactions"][0]["request"]["body"];
    let content_type = fixture["interactions"][0]["response"]["content_type"]
        .as_str()
        .unwrap()
        .to_owned();
    let (base_url, server) = mock_body(200, content_type, body, false).await;
    let caller = tool_caller(fixture);
    let result =
        opencode_rust::openai_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
            .await;
    let (request, extra_request) = server.await.unwrap();
    assert_request(request, request_body);
    assert!(
        !extra_request,
        "failed tool call emitted an additional HTTP request"
    );
    assert_limit_error(result, canary);
    call_with_frames(fixture, 0).await;
}

#[tokio::test(flavor = "current_thread")]
async fn oversized_tool_events_and_body_fail_safely_then_recover() {
    let fixture = fixture();
    let event_canary = "TOOL_EVENT_LIMIT_CANARY";
    let event_frame = json!({
        "choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "limit-call", "type": "function",
            "function": {"name": "get_weather", "arguments": ""}}]}, "finish_reason": null}],
        "padding": format!("{event_canary}{}", "x".repeat(65_600)),
    });
    let event = [
        b"data: ".as_slice(),
        &serde_json::to_vec(&event_frame).unwrap(),
        b"\n\n",
    ]
    .concat();
    assert!(event.len() > 65_536 && event.len() < 1_048_576);
    assert_limit_and_recover(&fixture, event, event_canary).await;

    let no_lf_canary = "TOOL_NO_LF_CANARY";
    let no_lf_frame =
        json!({"choices": [], "padding": format!("{no_lf_canary}{}", "x".repeat(65_600))});
    let no_lf = [
        b"data: ".as_slice(),
        &serde_json::to_vec(&no_lf_frame).unwrap(),
    ]
    .concat();
    assert!(no_lf.len() > 65_536 && no_lf.len() < 1_048_576);
    assert_limit_and_recover(&fixture, no_lf, no_lf_canary).await;

    let body_canary = "TOOL_BODY_LIMIT_CANARY";
    let body_frame = json!({
        "choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": ""}}]}, "finish_reason": null}],
        "padding": format!("{body_canary}{}", "x".repeat(56_000)),
    });
    let event = [
        b"data: ".as_slice(),
        &serde_json::to_vec(&body_frame).unwrap(),
        b"\n\n",
    ]
    .concat();
    assert!(event.len() < 65_536);
    let body = event
        .repeat(19)
        .into_iter()
        .chain(b"data: [DONE]\n\n".iter().copied())
        .collect::<Vec<_>>();
    assert!(body.len() > 1_048_576);
    assert_limit_and_recover(&fixture, body, body_canary).await;
}
