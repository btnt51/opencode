use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::ops::ControlFlow;
use std::thread;
use std::time::{Duration, Instant};

const API_KEY: &str = "zai-messages-synthetic-key";
const BASE_CALLER: &str = r#"{"model":{"id":"glm-5.3","provider":"zai-coding-plan","route":{"id":"zai-coding-messages"}},"prompt":"Hello","cache":"none","generation":{"maxTokens":20}}"#;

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
    let mut buffer = [0u8; 2048];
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

fn standard_frames() -> Vec<Value> {
    vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":5,"output_tokens":0}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hello"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}),
        json!({"type":"message_stop"}),
    ]
}

fn sse_body(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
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

        let extra_deadline = Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while Instant::now() < extra_deadline {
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
    (format!("http://{address}/api/anthropic/v1"), join)
}

fn check_common_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/api/anthropic/v1/messages");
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
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "anthropic-version" && value == "2023-06-01")
            .count(),
        1,
        "Anthropic version header must be present exactly once"
    );
    assert!(
        request.headers.iter().all(|(name, _)| name != "x-api-key"),
        "x-api-key must not be sent"
    );
}

fn check_success(result: &Value) {
    assert_eq!(result["text"], "Hello");
    assert_eq!(result["finishReason"]["normalized"], "stop");
    assert_eq!(result["finishReason"]["raw"], "end_turn");
    assert!(result["events"]
        .as_array()
        .unwrap()
        .iter()
        .all(|event| event["type"] != "raw"));
}

fn raw_event_order(event: &Value) -> String {
    if event["type"] == "raw" {
        format!("raw:{}", event["data"]["type"].as_str().unwrap_or(""))
    } else {
        event["type"].as_str().unwrap_or("").to_owned()
    }
}

fn check_usage(result: &Value) {
    let events = result["events"].as_array().unwrap();
    let assembled = openai_chat::from_events(events).unwrap();
    for usage in [&result["usage"], &assembled["usage"]] {
        assert_eq!(usage["inputTokens"], 5);
        assert_eq!(usage["nonCachedInputTokens"], 5);
        assert_eq!(usage["outputTokens"], 1);
        assert_eq!(usage["totalTokens"], 6);
        assert_eq!(
            usage["providerMetadata"],
            json!({"zai":{"input_tokens":5,"output_tokens":1}})
        );
        assert!(usage.get("cacheReadInputTokens").is_none());
        assert!(usage.get("cacheWriteInputTokens").is_none());
        assert!(usage.get("reasoningTokens").is_none());
    }
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "step-finish")
            .count(),
        1
    );
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "finish")
            .count(),
        1
    );
    for event in events
        .iter()
        .filter(|event| event["type"] == "step-finish" || event["type"] == "finish")
    {
        assert_eq!(event["usage"]["inputTokens"], 5);
        assert_eq!(event["usage"]["nonCachedInputTokens"], 5);
        assert_eq!(event["usage"]["outputTokens"], 1);
        assert_eq!(event["usage"]["totalTokens"], 6);
        assert_eq!(
            event["usage"]["providerMetadata"],
            json!({"zai":{"input_tokens":5,"output_tokens":1}})
        );
        assert!(event["usage"].get("cacheReadInputTokens").is_none());
        assert!(event["usage"].get("cacheWriteInputTokens").is_none());
        assert!(event["usage"].get("reasoningTokens").is_none());
    }
}

async fn generate_with_frames(caller: &Value, frames: &[Value]) -> (Value, CapturedRequest, bool) {
    let (base, server) = serve_one(sse_body(frames));
    let result =
        anthropic_messages::generate(&base, Some(API_KEY), caller, Duration::from_secs(10))
            .await
            .unwrap();
    let (request, extra) = server.join().unwrap();
    (result, request, extra)
}

#[tokio::test(flavor = "current_thread")]
async fn zai_messages_baseline_body_auth_and_usage() {
    let caller: Value = serde_json::from_str(BASE_CALLER).unwrap();
    let frames = standard_frames();
    let (result, request, extra) = generate_with_frames(&caller, &frames).await;
    check_success(&result);
    check_usage(&result);
    assert!(!extra, "baseline sent an additional request");
    check_common_request(&request);
    assert_eq!(
        request.body,
        json!({
            "model":"glm-5.3",
            "messages":[{"role":"user","content":[{"type":"text","text":"Hello"}]}],
            "stream":true,
            "max_tokens":20
        })
    );
}

#[tokio::test(flavor = "current_thread")]
async fn zai_messages_effort_thinking_and_signed_reasoning_mapping() {
    for effort in [
        "none",
        "minimal",
        "low",
        "medium",
        "high",
        "xhigh",
        "max",
        "future-effort",
    ] {
        let mut caller: Value = serde_json::from_str(BASE_CALLER).unwrap();
        caller["providerOptions"] = json!({"effort":effort});
        let (result, request, extra) = generate_with_frames(&caller, &standard_frames()).await;
        check_success(&result);
        assert!(!extra, "effort {effort} sent an additional request");
        check_common_request(&request);
        assert_eq!(request.body["output_config"], json!({"effort":effort}));
        assert!(
            request.body.get("thinking").is_none(),
            "effort {effort} emitted thinking"
        );
        assert!(request.body.get("temperature").is_none());
    }

    for thinking in ["enabled", "adaptive", "disabled"] {
        let mut caller: Value = serde_json::from_str(BASE_CALLER).unwrap();
        caller["providerOptions"] = json!({"thinking":{"type":thinking}});
        let (result, request, extra) = generate_with_frames(&caller, &standard_frames()).await;
        check_success(&result);
        assert!(!extra, "thinking {thinking} sent an additional request");
        check_common_request(&request);
        assert_eq!(request.body["thinking"], json!({"type":thinking}));
        assert!(request.body["thinking"].get("budget_tokens").is_none());
    }

    let caller = json!({
        "model":{"id":"glm-5.3","provider":"zai-coding-plan","route":{"id":"zai-coding-messages"}},
        "cache":"none",
        "messages":[
            {"role":"user","content":"Hello"},
            {"role":"assistant","content":[
                {"type":"reasoning","text":"unsigned"},
                {"type":"reasoning","text":"signed","providerMetadata":{"zai":{"signature":"opaque"}}}
            ]}
        ]
    });
    let (result, request, extra) = generate_with_frames(&caller, &standard_frames()).await;
    check_success(&result);
    assert!(!extra, "signed reasoning sent an additional request");
    check_common_request(&request);
    assert_eq!(
        request.body["messages"][1]["content"],
        json!([
            {"type":"thinking","thinking":"unsigned","signature":""},
            {"type":"thinking","thinking":"signed","signature":"opaque"}
        ])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn zai_messages_incomplete_stream_and_raw_opt_in() {
    let complete = standard_frames();
    let incomplete = &complete[..complete.len() - 1];
    let caller: Value = serde_json::from_str(BASE_CALLER).unwrap();
    let (base, server) = serve_one(sse_body(incomplete));
    let error =
        anthropic_messages::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap_err();
    assert_eq!(error.code, "PROVIDER_PROTOCOL");
    assert_eq!(error.reason, "InvalidProviderOutput");
    assert_eq!(error.classification.as_deref(), Some("incomplete-stream"));
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "incomplete stream was retried");
    check_common_request(&request);

    let mut raw_caller = caller.clone();
    raw_caller["includeRaw"] = json!(true);
    let (base, server) = serve_one(sse_body(&complete));
    let mut raw_events = Vec::new();
    anthropic_messages::stream(
        &base,
        Some(API_KEY),
        &raw_caller,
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
    check_common_request(&request);
    let raw: Vec<&Value> = raw_events
        .iter()
        .filter(|event| event["type"] == "raw")
        .collect();
    assert_eq!(raw.len(), complete.len(), "raw frame count");
    for (index, (event, frame)) in raw.iter().zip(complete.iter()).enumerate() {
        assert_eq!(event["data"], *frame, "raw frame {index}");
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
    let order: Vec<String> = raw_events.iter().map(raw_event_order).collect();
    let expected_order: Vec<String> = [
        "raw:message_start",
        "raw:content_block_start",
        "step-start",
        "text-start",
        "raw:content_block_delta",
        "text-delta",
        "raw:content_block_stop",
        "text-end",
        "raw:message_delta",
        "raw:message_stop",
        "step-finish",
        "finish",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect();
    assert_eq!(order, expected_order);

    let (base, server) = serve_one(sse_body(&complete));
    let mut normal_events = Vec::new();
    anthropic_messages::stream(
        &base,
        Some(API_KEY),
        &caller,
        Duration::from_secs(10),
        |event| {
            normal_events.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "normal stream emitted an additional request");
    check_common_request(&request);
    assert!(normal_events.iter().all(|event| event["type"] != "raw"));
    let filtered_raw: Vec<Value> = raw_events
        .iter()
        .filter(|event| event["type"] != "raw")
        .cloned()
        .collect();
    assert_eq!(normal_events, filtered_raw, "stream without raw events");

    let (base, server) = serve_one(sse_body(&complete));
    let mut generate_raw_caller = caller.clone();
    generate_raw_caller["includeRaw"] = json!(true);
    let raw_generate = anthropic_messages::generate(
        &base,
        Some(API_KEY),
        &generate_raw_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "raw generate emitted an additional request");
    check_common_request(&request);

    let (base, server) = serve_one(sse_body(&complete));
    let normal_generate =
        anthropic_messages::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    let (request, extra) = server.join().unwrap();
    assert!(!extra, "normal generate emitted an additional request");
    check_common_request(&request);
    assert_eq!(raw_generate["text"], normal_generate["text"]);
    assert_eq!(
        raw_generate["finishReason"],
        normal_generate["finishReason"]
    );
    assert_eq!(raw_generate["usage"], normal_generate["usage"]);
    assert_eq!(
        raw_generate, normal_generate,
        "generate must ignore includeRaw"
    );
}
