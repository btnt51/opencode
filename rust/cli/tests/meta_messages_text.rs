use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::ops::ControlFlow;
use std::thread;
use std::time::{Duration, Instant};

const API_KEY: &str = "meta-messages-synthetic-key";
const PROMPT: &str = "What is 173 multiplied by 219? Reply with only the final integer.";

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn read_request(stream: &mut TcpStream) -> CapturedRequest {
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    let mut bytes = Vec::new();
    let mut buffer = [0u8; 4096];
    let (header_end, body_len) = loop {
        if let Some(position) = bytes.windows(4).position(|part| part == b"\r\n\r\n") {
            let header_end = position + 4;
            let header = std::str::from_utf8(&bytes[..position]).unwrap();
            let body_len = header
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>().unwrap())
                .unwrap_or(0);
            break (header_end, body_len);
        }
        let count = stream.read(&mut buffer).unwrap();
        assert_ne!(count, 0, "HTTP request ended before headers");
        bytes.extend_from_slice(&buffer[..count]);
    };
    while bytes.len() < header_end + body_len {
        let count = stream.read(&mut buffer).unwrap();
        assert_ne!(count, 0, "HTTP request ended before body");
        bytes.extend_from_slice(&buffer[..count]);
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
    let body = serde_json::from_slice(&bytes[header_end..header_end + body_len]).unwrap();
    CapturedRequest {
        method,
        target,
        headers,
        body,
    }
}

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        if let Some(kind) = frame.get("type").and_then(Value::as_str) {
            body.extend_from_slice(format!("event:{kind}\n").as_bytes());
        }
        body.extend_from_slice(b"data:");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
}

fn serve_one(body: Vec<u8>) -> (String, thread::JoinHandle<(CapturedRequest, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let accept_deadline = Instant::now() + Duration::from_secs(12);
        let (mut stream, _) = loop {
            match listener.accept() {
                Ok(accepted) => break accepted,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    assert!(
                        Instant::now() < accept_deadline,
                        "expected request did not arrive"
                    );
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("loopback accept failed: {error}"),
            }
        };
        let request = read_request(&mut stream);
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(headers.as_bytes()).unwrap();
        stream.write_all(&body).unwrap();
        stream.shutdown(std::net::Shutdown::Both).unwrap();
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
                Err(error) => panic!("loopback accept failed during request-count check: {error}"),
            }
        }
        (request, extra)
    });
    (format!("http://{address}/v1"), join)
}

fn check_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/messages");
    let authorization: Vec<&str> = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect();
    assert_eq!(authorization.len(), 1, "one Bearer Authorization header");
    assert!(
        authorization[0] == format!("Bearer {API_KEY}"),
        "Bearer Authorization value"
    );
    assert!(
        request.headers.iter().all(|(name, _)| name != "x-api-key"),
        "x-api-key must not be sent"
    );
    assert!(
        request
            .headers
            .iter()
            .all(|(name, _)| name != "anthropic-version"),
        "anthropic-version must not be sent"
    );
}

fn raw_position(events: &[Value], frame_type: &str, index: Option<u64>) -> usize {
    events
        .iter()
        .position(|event| {
            event["type"] == "raw"
                && event["data"]["type"] == frame_type
                && index.is_none_or(|index| event["data"]["index"] == index)
        })
        .expect("raw frame event missing")
}

fn event_position(events: &[Value], event_type: &str) -> usize {
    events
        .iter()
        .position(|event| event["type"] == event_type)
        .expect("derived event missing")
}

fn stream_frames(fixture: &Value) -> Vec<Value> {
    fixture["interactions"][0]["response"]["body"]
        .as_str()
        .unwrap()
        .split("\n\n")
        .filter_map(|frame| {
            frame
                .lines()
                .find_map(|line| line.strip_prefix("data:"))
                .and_then(|data| serde_json::from_str::<Value>(data.trim()).ok())
        })
        .collect()
}

fn recorded_request(fixture: &Value) -> Value {
    serde_json::from_str(
        fixture["interactions"][0]["request"]["body"]
            .as_str()
            .unwrap(),
    )
    .unwrap()
}

fn fixture_bytes(fixture: &Value) -> Vec<u8> {
    fixture["interactions"][0]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec()
}

fn caller(provider_options: Value) -> Value {
    json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-messages"}},
        "prompt":PROMPT,
        "generation":{"maxTokens":2048},
        "providerOptions":provider_options
    })
}

fn expected_usage(output: u64, total: u64, reasoning: u64, terminal: Value) -> Value {
    json!({
        "inputTokens":23,
        "nonCachedInputTokens":23,
        "cacheReadInputTokens":0,
        "cacheWriteInputTokens":0,
        "outputTokens":output,
        "totalTokens":total,
        "reasoningTokens":reasoning,
        "providerMetadata":{"meta":terminal}
    })
}

fn check_usage(result: &Value, expected: &Value, label: &str) {
    let events = result["events"].as_array().unwrap();
    let assembled = openai_chat::from_events(events).unwrap();
    for actual in [&result["usage"], &assembled["usage"]] {
        assert_eq!(
            actual["inputTokens"], expected["inputTokens"],
            "{label} inputTokens"
        );
        assert_eq!(
            actual["nonCachedInputTokens"], expected["nonCachedInputTokens"],
            "{label} nonCachedInputTokens"
        );
        assert_eq!(
            actual["cacheReadInputTokens"], expected["cacheReadInputTokens"],
            "{label} cacheReadInputTokens"
        );
        assert_eq!(
            actual["cacheWriteInputTokens"], expected["cacheWriteInputTokens"],
            "{label} cacheWriteInputTokens"
        );
        assert_eq!(
            actual["outputTokens"], expected["outputTokens"],
            "{label} outputTokens"
        );
        assert_eq!(
            actual["totalTokens"], expected["totalTokens"],
            "{label} totalTokens"
        );
        assert_eq!(
            actual["reasoningTokens"], expected["reasoningTokens"],
            "{label} reasoningTokens"
        );
        assert_eq!(
            actual["providerMetadata"], expected["providerMetadata"],
            "{label} complete providerMetadata"
        );
        assert!(
            actual["providerMetadata"].get("anthropic").is_none(),
            "{label} unexpected Anthropic metadata"
        );
    }
}

fn reasoning_redacted_data(message: &Value) -> Option<&str> {
    message["content"]
        .as_array()?
        .iter()
        .find(|part| part["type"] == "reasoning")?
        .get("providerMetadata")?
        .get("meta")?
        .get("redactedData")?
        .as_str()
}

#[tokio::test(flavor = "current_thread")]
async fn meta_messages_baseline_defaults_and_bearer_headers() {
    let input = json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-messages"}},
        "prompt":"Hello",
        "cache":"none",
        "generation":{"maxTokens":20}
    });
    let frames = [
        json!({"type":"message_start","message":{"usage":{"input_tokens":1,"output_tokens":0}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hello"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}),
        json!({"type":"message_stop"}),
    ];
    let (base, server) = serve_one(sse(&frames));
    let result =
        anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "Hello");
    assert_eq!(result["finishReason"]["normalized"], "stop");
    assert_eq!(result["finishReason"]["raw"], "end_turn");
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "baseline sent an additional request");
    check_request(&request);
    assert_eq!(
        request.body,
        json!({
            "model":"muse-spark-1.3",
            "messages":[{"role":"user","content":[{"type":"text","text":"Hello"}]}],
            "stream":true,
            "max_tokens":20,
            "thinking":{"type":"adaptive","display":"omitted"}
        })
    );
}

#[tokio::test(flavor = "current_thread")]
async fn meta_messages_replays_redacted_thinking_and_normalizes_usage() {
    let cases = [
        (
            "streams-text-with-adaptive-thinking.json",
            json!({"thinking":{"type":"adaptive","display":"omitted"},"effort":"low"}),
            161,
            184,
            149,
        ),
        (
            "streams-text-with-enabled-thinking.json",
            json!({"thinking":{"type":"enabled","budgetTokens":1024,"display":"omitted"},"effort":"low"}),
            198,
            221,
            186,
        ),
    ];
    for (name, options, output_tokens, total_tokens, reasoning_tokens) in cases {
        let fixture_text = match name {
            "streams-text-with-adaptive-thinking.json" => {
                include_str!("fixtures/meta-messages/streams-text-with-adaptive-thinking.json")
            }
            "streams-text-with-enabled-thinking.json" => {
                include_str!("fixtures/meta-messages/streams-text-with-enabled-thinking.json")
            }
            _ => panic!("unknown public Meta fixture"),
        };
        let fixture: Value = serde_json::from_str(fixture_text).unwrap();
        let frames = stream_frames(&fixture);
        let expected_body = recorded_request(&fixture);
        let bytes = fixture_bytes(&fixture);
        assert!(
            std::str::from_utf8(&bytes)
                .unwrap()
                .contains("message_stop"),
            "{name} missing message_stop"
        );
        assert!(
            !std::str::from_utf8(&bytes).unwrap().contains("[DONE]"),
            "{name} unexpectedly contains [DONE]"
        );
        let terminal = frames
            .iter()
            .find(|frame| frame["type"] == "message_delta")
            .unwrap()["usage"]
            .clone();
        let redacted = frames
            .iter()
            .find(|frame| {
                frame["type"] == "content_block_start"
                    && frame["content_block"]["type"] == "redacted_thinking"
            })
            .unwrap()["content_block"]["data"]
            .clone();
        let input = caller(options);
        let (base, server) = serve_one(bytes.clone());
        let result =
            anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
                .await
                .unwrap();
        assert_eq!(result["text"], "37887", "{name} text");
        assert_eq!(
            result["finishReason"]["normalized"], "stop",
            "{name} finish"
        );
        assert_eq!(
            result["finishReason"]["raw"], "end_turn",
            "{name} raw finish"
        );
        let expected = expected_usage(output_tokens, total_tokens, reasoning_tokens, terminal);
        check_usage(&result, &expected, name);
        let assembled = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        let message = &assembled["message"];
        let reasoning: Vec<&Value> = message["content"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|part| part["type"] == "reasoning")
            .collect();
        assert_eq!(reasoning.len(), 1, "{name} redacted reasoning part count");
        assert_eq!(reasoning[0]["text"], "", "{name} redacted reasoning text");
        let actual_redacted = reasoning_redacted_data(message).unwrap();
        assert!(
            !redacted.as_str().unwrap().is_empty(),
            "{name} empty redactedData fixture"
        );
        assert!(
            actual_redacted == redacted.as_str().unwrap(),
            "{name} redactedData mismatch"
        );
        assert!(
            reasoning[0]["providerMetadata"] == json!({"meta":{"redactedData":redacted.clone()}}),
            "{name} reasoning metadata namespace"
        );
        assert_eq!(
            message["content"][1]["type"], "text",
            "{name} text part type"
        );
        assert_eq!(
            message["content"][1]["text"], "37887",
            "{name} message text"
        );

        let (request, extra) = server.join().unwrap();
        assert!(!extra, "{name} unexpected additional request");
        check_request(&request);
        assert_eq!(request.body, expected_body, "{name} full request body");
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_messages_raw_stream_and_incomplete_response_contract() {
    let fixture: Value = serde_json::from_str(include_str!(
        "fixtures/meta-messages/streams-text-with-adaptive-thinking.json"
    ))
    .unwrap();
    let frames = stream_frames(&fixture);
    let input = caller(json!({"thinking":{"type":"adaptive","display":"omitted"},"effort":"low"}));

    let mut raw_input = input.clone();
    raw_input["includeRaw"] = json!(true);
    let (base, server) = serve_one(fixture_bytes(&fixture));
    let mut raw_events = Vec::new();
    anthropic_messages::stream(
        &base,
        Some(API_KEY),
        &raw_input,
        Duration::from_secs(10),
        |event| {
            raw_events.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "raw stream emitted an additional request");
    check_request(&request);
    let raw: Vec<&Value> = raw_events
        .iter()
        .filter(|event| event["type"] == "raw")
        .collect();
    assert_eq!(raw.len(), frames.len(), "raw frame count");
    for (index, (event, frame)) in raw.iter().zip(frames.iter()).enumerate() {
        assert!(event["data"] == *frame, "raw frame {index} mismatch");
    }
    let raw_positions: Vec<usize> = raw_events
        .iter()
        .enumerate()
        .filter_map(|(index, event)| (event["type"] == "raw").then_some(index))
        .collect();
    assert!(
        raw_positions.windows(2).all(|pair| pair[0] < pair[1]),
        "raw frames out of order"
    );
    assert!(
        raw_position(&raw_events, "message_start", None)
            < event_position(&raw_events, "step-start")
    );
    assert!(
        raw_position(&raw_events, "content_block_start", Some(0))
            < event_position(&raw_events, "step-start")
    );
    assert!(
        raw_position(&raw_events, "content_block_start", Some(0))
            < event_position(&raw_events, "reasoning-start")
    );
    assert!(
        raw_position(&raw_events, "content_block_stop", Some(0))
            < event_position(&raw_events, "reasoning-end")
    );
    assert!(
        raw_position(&raw_events, "content_block_start", Some(1))
            < event_position(&raw_events, "text-start")
    );
    assert!(
        raw_position(&raw_events, "content_block_delta", Some(1))
            < event_position(&raw_events, "text-delta")
    );
    assert!(
        raw_position(&raw_events, "content_block_stop", Some(1))
            < event_position(&raw_events, "text-end")
    );
    assert!(
        raw_position(&raw_events, "message_delta", None)
            < event_position(&raw_events, "step-finish")
    );
    assert!(
        raw_position(&raw_events, "message_stop", None)
            < event_position(&raw_events, "step-finish")
    );
    assert!(
        raw_position(&raw_events, "message_stop", None) < event_position(&raw_events, "finish")
    );

    let (base, server) = serve_one(fixture_bytes(&fixture));
    let mut plain_events = Vec::new();
    anthropic_messages::stream(
        &base,
        Some(API_KEY),
        &input,
        Duration::from_secs(10),
        |event| {
            plain_events.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "plain stream emitted an additional request");
    check_request(&request);
    assert!(plain_events.iter().all(|event| event["type"] != "raw"));
    let filtered_raw: Vec<Value> = raw_events
        .iter()
        .filter(|event| event["type"] != "raw")
        .cloned()
        .collect();
    assert_eq!(
        plain_events, filtered_raw,
        "plain stream versus filtered raw stream"
    );

    let (base, server) = serve_one(fixture_bytes(&fixture));
    let raw_generate =
        anthropic_messages::generate(&base, Some(API_KEY), &raw_input, Duration::from_secs(10))
            .await
            .unwrap();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "raw generate emitted an additional request");
    check_request(&request);
    let (base, server) = serve_one(fixture_bytes(&fixture));
    let plain_generate =
        anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
            .await
            .unwrap();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "plain generate emitted an additional request");
    check_request(&request);
    assert!(
        raw_generate == plain_generate,
        "generate must ignore includeRaw"
    );

    let incomplete = sse(&frames[..frames.len() - 1]);
    let (base, server) = serve_one(incomplete);
    let error = anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
        .await
        .unwrap_err();
    assert_eq!(error.code, "PROVIDER_PROTOCOL");
    assert_eq!(error.reason, "InvalidProviderOutput");
    assert_eq!(error.classification.as_deref(), Some("incomplete-stream"));
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "incomplete response was retried");
    check_request(&request);
}
