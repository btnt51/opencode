use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn base_caller() -> Value {
    json!({"model": {"id": "fixture"}, "prompt": "Hello"})
}

fn sse_body(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        if frame.as_str() == Some("[DONE]") {
            body.extend_from_slice(b"data: [DONE]\n\n");
        } else {
            body.extend_from_slice(b"data: ");
            body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
            body.extend_from_slice(b"\n\n");
        }
    }
    body
}

async fn mock_frames(
    frames: Vec<Value>,
) -> (String, tokio::task::JoinHandle<(CapturedRequest, bool)>) {
    mock_body(sse_body(&frames)).await
}

async fn mock_body(body: Vec<u8>) -> (String, tokio::task::JoinHandle<(CapturedRequest, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        let _ = stream.write_all(&body).await;
        let _ = stream.shutdown().await;
        let extra_request = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra_request)
    });
    (format!("http://{address}/v1"), task)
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

fn assert_request(request: &CapturedRequest) {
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
}

async fn generate(caller: &Value, frames: Vec<Value>) -> (Value, CapturedRequest) {
    let (base_url, server) = mock_frames(frames).await;
    let result =
        opencode_rust::openai_chat::generate(&base_url, None, caller, Duration::from_secs(3))
            .await
            .unwrap();
    let (request, extra_request) = server.await.unwrap();
    assert_request(&request);
    assert!(!extra_request, "generate sent an additional HTTP request");
    (result, request)
}

fn frames_with_reasoning(details: Vec<Value>, text: &str) -> Vec<Value> {
    vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "reasoning": "thinking", "reasoning_details": details}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!("[DONE]"),
    ]
}

fn assemble_result_events(result: &Value) -> Value {
    opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap()
}

async fn replay_message(caller: &Value, message: Value, expected_wire: Value) {
    let mut next = caller.clone();
    next["messages"] = json!([message]);
    let usage = json!({"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2});
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Next"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!({"choices": [], "usage": usage}),
        json!("[DONE]"),
    ];
    let (result, request) = generate(&next, frames).await;
    assert_eq!(result["text"], "Next");
    assert_eq!(request.body["messages"], json!([expected_wire]));
}

#[tokio::test(flavor = "current_thread")]
async fn reasoning_and_details_roundtrip_as_reasoning_wire_fields() {
    let d1 = json!({"type": "reasoning.text", "text": "thinking", "format": "anthropic-claude-v1", "index": 0});
    let d2 = json!({"type": "reasoning.text", "signature": "signed", "format": "anthropic-claude-v1", "index": 0});
    let merged = json!({"type": "reasoning.text", "text": "thinking", "signature": "signed", "format": "anthropic-claude-v1", "index": 0});
    let caller = base_caller();
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "", "reasoning": "thinking", "reasoning_details": [d1]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"content": "Hello"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"reasoning_details": [d2]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!("[DONE]"),
    ];
    let (result, _) = generate(&caller, frames).await;
    let assembled = assemble_result_events(&result);
    assert_eq!(assembled["reasoning"], "thinking");
    let events = result["events"].as_array().unwrap();
    for event_type in ["reasoning-start", "reasoning-delta", "reasoning-end"] {
        assert_eq!(
            events
                .iter()
                .filter(|event| event.get("type").and_then(Value::as_str) == Some(event_type))
                .count(),
            1,
            "reasoning event count for {event_type}"
        );
    }
    let reasoning_end = events
        .iter()
        .find(|event| event.get("type").and_then(Value::as_str) == Some("reasoning-end"))
        .unwrap();
    let reasoning_start_index = events
        .iter()
        .position(|event| event.get("type").and_then(Value::as_str) == Some("reasoning-start"))
        .unwrap();
    let text_start_index = events
        .iter()
        .position(|event| event.get("type").and_then(Value::as_str) == Some("text-start"))
        .unwrap();
    let reasoning_end_index = events
        .iter()
        .position(|event| event.get("type").and_then(Value::as_str) == Some("reasoning-end"))
        .unwrap();
    assert!(reasoning_start_index < text_start_index && text_start_index < reasoning_end_index);
    assert_eq!(
        reasoning_end["providerMetadata"],
        json!({"openai": {
            "reasoningField": "reasoning",
            "reasoningDetails": [merged.clone()]
        }})
    );
    let message = assembled["message"].clone();
    assert_eq!(
        message["content"],
        json!([
            {"type": "reasoning", "text": "thinking", "providerMetadata": {"openai": {
                "reasoningField": "reasoning", "reasoningDetails": [merged.clone()]}}},
            {"type": "text", "text": "Hello"}
        ])
    );
    replay_message(
        &caller,
        message,
        json!({"role": "assistant", "content": "Hello", "reasoning": "thinking", "reasoning_details": [merged]}),
    )
    .await;
}

#[tokio::test(flavor = "current_thread")]
async fn summary_and_encrypted_details_accumulate_independently() {
    let caller = base_caller();
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "", "reasoning_details": [
            {"index": 0, "type": "summary", "summary": "Plan"}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"reasoning_details": [
            {"index": 0, "type": "summary", "summary": " tools"}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"reasoning_details": [
            {"index": 1, "type": "encrypted", "encrypted": "opaque"}
        ]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"content": "Hello"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!("[DONE]"),
    ];
    let (result, _) = generate(&caller, frames).await;
    let assembled = assemble_result_events(&result);
    assert_eq!(assembled["reasoning"], "Plan tools");
    let message = assembled["message"].clone();
    replay_message(
        &caller,
        message,
        json!({"role": "assistant", "content": "Hello", "reasoning_content": "Plan tools",
        "reasoning_details": [
            {"type": "summary", "summary": "Plan tools"},
            {"type": "encrypted", "encrypted": "opaque"}
        ]}),
    )
    .await;
}

#[tokio::test(flavor = "current_thread")]
async fn compatibility_reasoning_field_controls_wire_serialization() {
    let mut caller = base_caller();
    caller["model"]["compatibility"] = json!({"reasoningField": "reasoning_content"});
    let events = vec![
        json!({"type": "reasoning-start", "id": "r1"}),
        json!({"type": "reasoning-delta", "id": "r1", "text": "thinking"}),
        json!({"type": "reasoning-end", "id": "r1", "providerMetadata": {"openai": {
            "reasoningField": "reasoning",
            "reasoningDetails": [{"type": "reasoning.text", "text": "thinking", "signature": "signed", "format": "anthropic-claude-v1", "index": 0}]
        }}}),
        json!({"type": "text-start", "id": "t1"}),
        json!({"type": "text-delta", "id": "t1", "text": "Hello"}),
        json!({"type": "text-end", "id": "t1"}),
        json!({"type": "finish", "reason": {"normalized": "stop"}}),
    ];
    let assembled = opencode_rust::openai_chat::from_events(&events).unwrap();
    assert_eq!(assembled["reasoning"], "thinking");
    let message = assembled["message"].clone();
    let usage = json!({"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2});
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Next"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!({"choices": [], "usage": usage}),
        json!("[DONE]"),
    ];
    let mut next = caller;
    next["messages"] = json!([message]);
    let (result, request) = generate(&next, frames).await;
    assert_eq!(result["text"], "Next");
    assert_eq!(
        request.body["messages"],
        json!([
            {"role": "assistant", "content": "Hello", "reasoning_content": "thinking"}
        ])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn unknown_reasoning_details_are_dropped_but_reasoning_continues() {
    let details = vec![json!({
        "type": "reasoning.future",
        "format": "provider-v2",
        "state": {"opaque": true},
    })];
    let caller = base_caller();
    let (result, _) = generate(&caller, frames_with_reasoning(details, "Hello")).await;
    let assembled = assemble_result_events(&result);
    assert_eq!(assembled["reasoning"], "thinking");
    let message = assembled["message"].clone();
    assert_eq!(
        message["content"],
        json!([
            {"type": "reasoning", "text": "thinking", "providerMetadata": {
                "openai": {"reasoningField": "reasoning", "reasoningDetails": []}
            }},
            {"type": "text", "text": "Hello"}
        ])
    );
    replay_message(
        &caller,
        message,
        json!({"role": "assistant", "content": "Hello", "reasoning": "thinking", "reasoning_details": []}),
    )
    .await;
}

#[test]
fn from_events_keeps_reasoning_order_and_multiple_parts() {
    let common = vec![
        json!({"type": "reasoning-start", "id": "r1"}),
        json!({"type": "reasoning-delta", "id": "r1", "text": "I should "}),
        json!({"type": "text-start", "id": "t1"}),
        json!({"type": "reasoning-delta", "id": "r1", "text": "compare..."}),
        json!({"type": "reasoning-end", "id": "r1", "providerMetadata": {"anthropic": {"signature": "sig"}}}),
        json!({"type": "text-delta", "id": "t1", "text": "Answer"}),
        json!({"type": "text-end", "id": "t1"}),
        json!({"type": "finish", "reason": {"normalized": "stop"}, "usage": {"outputTokens": 5}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&common).unwrap();
    assert_eq!(result["events"], json!(common));
    assert_eq!(result["reasoning"], "I should compare...");
    assert_eq!(result["text"], "Answer");
    assert_eq!(result["finishReason"], json!({"normalized": "stop"}));
    assert_eq!(result["usage"], json!({"outputTokens": 5}));
    assert_eq!(
        result["message"]["content"],
        json!([
            {"type": "reasoning", "text": "I should compare...", "providerMetadata": {"anthropic": {"signature": "sig"}}},
            {"type": "text", "text": "Answer"}
        ])
    );
}

#[test]
fn from_events_preserves_finish_usage_precedence_and_multiple_reasoning_parts() {
    let with_finish_usage = vec![
        json!({"type": "step-finish", "index": 0, "reason": {"normalized": "stop"}, "usage": {"inputTokens": 3}}),
        json!({"type": "finish", "reason": {"normalized": "stop"}, "usage": {"outputTokens": 2}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&with_finish_usage).unwrap();
    assert_eq!(result["usage"], json!({"outputTokens": 2}));

    let without_finish_usage = vec![
        json!({"type": "step-finish", "index": 0, "reason": {"normalized": "stop"}, "usage": {"inputTokens": 3}}),
        json!({"type": "finish", "reason": {"normalized": "stop"}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&without_finish_usage).unwrap();
    assert_eq!(result["usage"], json!({"inputTokens": 3}));

    let multiple = vec![
        json!({"type": "reasoning-start", "id": "r1:0"}),
        json!({"type": "reasoning-delta", "id": "r1:0", "text": "First summ"}),
        json!({"type": "reasoning-end", "id": "r1:0", "text": "First summary."}),
        json!({"type": "reasoning-start", "id": "r1:1"}),
        json!({"type": "reasoning-delta", "id": "r1:1", "text": "Second summary."}),
        json!({"type": "reasoning-end", "id": "r1:1"}),
        json!({"type": "finish", "reason": {"normalized": "stop"}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&multiple).unwrap();
    assert_eq!(result["events"], json!(multiple));
    assert_eq!(result["reasoning"], "First summary.Second summary.");
    assert_eq!(
        result["message"]["content"],
        json!([
            {"type": "reasoning", "text": "First summary."},
            {"type": "reasoning", "text": "Second summary."},
        ])
    );

    let text_only = vec![
        json!({"type": "text-start", "id": "t1"}),
        json!({"type": "text-delta", "id": "t1", "text": "Only text"}),
        json!({"type": "text-end", "id": "t1"}),
        json!({"type": "finish", "reason": {"normalized": "stop"}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&text_only).unwrap();
    assert!(result.get("reasoning").is_none());
}

fn assert_limit_error(result: Result<Value, opencode_rust::openai_chat::Error>, canary: &str) {
    let error = match result {
        Err(error) => error,
        Ok(_) => panic!("over-limit reasoning response unexpectedly succeeded"),
    };
    assert_eq!(error.code, "LIMIT_EXCEEDED");
    assert!(
        !error.message.contains(canary),
        "error exposed raw provider payload"
    );
}

async fn assert_limit_and_recover(caller: &Value, body: Vec<u8>, canary: &str) {
    let (base_url, server) = mock_body(body).await;
    let result =
        opencode_rust::openai_chat::generate(&base_url, None, caller, Duration::from_secs(5)).await;
    let (request, extra_request) = server.await.unwrap();
    assert_request(&request);
    assert!(
        !extra_request,
        "failed request emitted another HTTP request"
    );
    assert_limit_error(result, canary);
    let (result, _) = generate(caller, vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Recovered"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!("[DONE]"),
    ]).await;
    assert_eq!(result["text"], "Recovered");
}

#[tokio::test(flavor = "current_thread")]
async fn reasoning_details_limits_are_safe_and_recover() {
    let mut caller = base_caller();
    caller["model"]["reasoning"] = json!(true);
    let event_canary = "REASON_EVENT_LIMIT_CANARY";
    let event_frame = json!({
        "choices": [{"index": 0, "delta": {"reasoning": "thinking", "reasoning_details": [
            {"type": "reasoning.text", "text": "thinking", "format": "native"}
        ]}, "finish_reason": null}],
        "padding": format!("{event_canary}{}", "x".repeat(65_600)),
    });
    let event = [
        b"data: ".as_slice(),
        &serde_json::to_vec(&event_frame).unwrap(),
        b"\n\n",
    ]
    .concat();
    assert!(event.len() > 65_536 && event.len() < 1_048_576);
    assert_limit_and_recover(&caller, event, event_canary).await;

    let no_lf_canary = "REASON_NO_LF_CANARY";
    let no_lf_frame =
        json!({"choices": [], "padding": format!("{no_lf_canary}{}", "x".repeat(65_600))});
    let no_lf = [
        b"data: ".as_slice(),
        &serde_json::to_vec(&no_lf_frame).unwrap(),
    ]
    .concat();
    assert!(no_lf.len() > 65_536 && no_lf.len() < 1_048_576);
    assert_limit_and_recover(&caller, no_lf, no_lf_canary).await;

    let body_canary = "REASON_BODY_LIMIT_CANARY";
    let body_frame = json!({"choices": [{"index": 0, "delta": {"reasoning_details": []}, "finish_reason": null}],
        "padding": format!("{body_canary}{}", "x".repeat(56_000))});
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
    assert_limit_and_recover(&caller, body, body_canary).await;
}
