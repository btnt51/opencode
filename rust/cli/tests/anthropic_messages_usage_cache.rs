use opencode_rust::{anthropic_messages, openai_chat::from_events};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::thread;
use std::time::Duration;

const CASES: &str = include_str!("fixtures/anthropic-messages/cases.json");
const API_KEY: &str = "anthropic-usage-synthetic-key";

struct Request {
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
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

fn serve_once(response_body: Vec<u8>) -> (String, thread::JoinHandle<Request>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let join = thread::spawn(move || {
        let (mut socket, _) = listener.accept().unwrap();
        let mut bytes = Vec::new();
        let mut chunk = [0u8; 8192];
        let mut boundary = None;
        let mut content_length = None;
        loop {
            let count = socket.read(&mut chunk).unwrap();
            if count == 0 {
                break;
            }
            bytes.extend_from_slice(&chunk[..count]);
            if boundary.is_none() {
                boundary = bytes
                    .windows(4)
                    .position(|window| window == b"\r\n\r\n")
                    .map(|index| index + 4);
                if let Some(end) = boundary {
                    let headers = String::from_utf8_lossy(&bytes[..end]).to_ascii_lowercase();
                    content_length = headers.lines().find_map(|line| {
                        line.strip_prefix("content-length:")?
                            .trim()
                            .parse::<usize>()
                            .ok()
                    });
                }
            }
            if let (Some(end), Some(length)) = (boundary, content_length) {
                if bytes.len() >= end + length {
                    break;
                }
            }
        }
        let header_end = boundary.unwrap();
        let text = std::str::from_utf8(&bytes[..header_end - 4]).unwrap();
        let mut lines = text.lines();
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
        let body: Value =
            serde_json::from_slice(&bytes[header_end..header_end + content_length.unwrap()])
                .unwrap();
        let mut response = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            response_body.len()
        )
        .into_bytes();
        response.extend_from_slice(&response_body);
        socket.write_all(&response).unwrap();
        Request {
            target,
            headers,
            body,
        }
    });
    (format!("http://{address}/v1"), join)
}

fn validate_request(request: &Request) {
    assert_eq!(request.target, "/v1/messages?beta=true");
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "anthropic-version" && value == "2023-06-01")
            .count(),
        1,
        "Anthropic version header"
    );
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "x-api-key" && value == API_KEY)
            .count(),
        1,
        "Anthropic x-api-key header"
    );
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
}

fn caller() -> Value {
    json!({
        "model":{"id":"claude-opus-4-6","provider":"anthropic"},
        "cache":"none",
        "prompt":"hello",
        "generation":{"maxTokens":40}
    })
}

fn text_frames(start_usage: Value, terminal_usage: Option<Value>) -> Vec<Value> {
    let mut frames = vec![
        json!({"type":"message_start","message":{"usage":start_usage}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hi"}}),
        json!({"type":"content_block_stop","index":0}),
    ];
    let delta = json!({"stop_reason":"end_turn"});
    if let Some(usage) = terminal_usage {
        frames.push(json!({"type":"message_delta","delta":delta,"usage":usage}));
    } else {
        frames.push(json!({"type":"message_delta","delta":delta}));
    }
    frames.push(json!({"type":"message_stop"}));
    frames
}

fn assert_usage_shape(actual: &Value, expected: &Value, absent: &[&str], raw: &Value) {
    for (field, value) in expected.as_object().unwrap() {
        assert_eq!(actual.get(field), Some(value), "usage field {field}");
    }
    for field in absent {
        assert!(
            actual.get(*field).is_none(),
            "unexpected numeric usage field {field}"
        );
    }
    assert_eq!(
        actual["providerMetadata"]["anthropic"], *raw,
        "complete raw Anthropic usage metadata"
    );
}

fn assert_usage_views(result: &Value, expected: &Value, absent: &[&str], raw: &Value) {
    assert_usage_shape(&result["usage"], expected, absent, raw);
    let assembled = from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["usage"], result["usage"], "from_events usage");
    let events = result["events"].as_array().unwrap();
    for kind in ["step-finish", "finish"] {
        let matching: Vec<&Value> = events
            .iter()
            .filter(|event| event["type"] == kind)
            .collect();
        assert_eq!(matching.len(), 1, "{kind} usage event count");
        assert_usage_shape(&matching[0]["usage"], expected, absent, raw);
    }
}

async fn generate_frames(frames: Vec<Value>) -> (Value, Request) {
    let (base, server) = serve_once(anthropic_sse(&frames));
    let result =
        anthropic_messages::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(5))
            .await
            .unwrap();
    let request = server.join().unwrap();
    validate_request(&request);
    (result, request)
}

#[tokio::test(flavor = "current_thread")]
async fn fixture_tool_refusal_and_media_counters_match_all_usage_views() {
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    let cases = fixture["cases"].as_array().unwrap();
    let expectations = [
        (
            "parallel",
            json!({"inputTokens":5,"nonCachedInputTokens":5,"outputTokens":2,"totalTokens":7}),
            vec![
                "cacheReadInputTokens",
                "cacheWriteInputTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
            json!({"input_tokens":5,"output_tokens":2}),
        ),
        (
            "fragmented",
            json!({"inputTokens":5,"nonCachedInputTokens":5,"outputTokens":1,"totalTokens":6}),
            vec![
                "cacheReadInputTokens",
                "cacheWriteInputTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
            json!({"input_tokens":5,"output_tokens":1}),
        ),
        (
            "refusal",
            json!({"inputTokens":5,"nonCachedInputTokens":5,"outputTokens":0,"totalTokens":5}),
            vec![
                "cacheReadInputTokens",
                "cacheWriteInputTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
            json!({"input_tokens":5,"output_tokens":0}),
        ),
        (
            "media",
            json!({"outputTokens":3,"totalTokens":3}),
            vec![
                "inputTokens",
                "nonCachedInputTokens",
                "cacheReadInputTokens",
                "cacheWriteInputTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
            json!({"output_tokens":3}),
        ),
    ];
    for (id, expected, absent, raw) in expectations {
        let case = cases.iter().find(|case| case["id"] == id).unwrap();
        let (base, server) = serve_once(anthropic_sse(case["frames"].as_array().unwrap()));
        let result = anthropic_messages::generate(
            &base,
            Some(API_KEY),
            &case["caller"],
            Duration::from_secs(5),
        )
        .await
        .unwrap();
        let request = server.join().unwrap();
        validate_request(&request);
        if id == "parallel" {
            let messages = request.body["messages"].as_array().unwrap();
            assert_eq!(
                messages.len(),
                1,
                "parallel tool results must remain one user message"
            );
            assert_eq!(messages[0]["role"], "user");
        }
        assert_usage_views(&result, &expected, &absent, &raw);
        if let Some(finish) = case["expected"].get("finishReason") {
            assert_eq!(result["finishReason"], *finish, "{id} finish reason");
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn iterations_aggregate_counters_without_filling_absent_fields() {
    let scenarios = [
        (
            json!({"input_tokens":2,"output_tokens":3,"cache_read_input_tokens":null,"iterations":[]}),
            json!({"nonCachedInputTokens":2,"inputTokens":2,"outputTokens":3,"totalTokens":5}),
            vec![
                "cacheReadInputTokens",
                "cacheWriteInputTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
        ),
        (
            json!({"input_tokens":0,"output_tokens":0,"iterations":[{"type":"compaction","input_tokens":7,"cache_read_input_tokens":3,"output_tokens":2}]}),
            json!({"nonCachedInputTokens":7,"cacheReadInputTokens":3,"inputTokens":10,"outputTokens":2,"totalTokens":12}),
            vec![
                "cacheWriteInputTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
        ),
        (
            json!({"iterations":[{"type":"compaction","input_tokens":7,"cache_creation_input_tokens":2},{"type":"message","output_tokens":3}]}),
            json!({"nonCachedInputTokens":7,"cacheWriteInputTokens":2,"inputTokens":9,"outputTokens":3,"totalTokens":12}),
            vec![
                "cacheReadInputTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
        ),
        (
            json!({"iterations":[{"type":"message"}]}),
            json!({}),
            vec![
                "inputTokens",
                "nonCachedInputTokens",
                "cacheReadInputTokens",
                "cacheWriteInputTokens",
                "outputTokens",
                "totalTokens",
                "reasoningTokens",
                "contextTokens",
                "cost",
            ],
        ),
        (
            json!({"input_tokens":1000,"output_tokens":5,"iterations":[{"type":"compaction","input_tokens":50000,"output_tokens":1000,"cache_read_input_tokens":10},{"type":"message","input_tokens":1000,"output_tokens":5}]}),
            json!({"nonCachedInputTokens":51000,"cacheReadInputTokens":10,"inputTokens":51010,"outputTokens":1005,"totalTokens":52015,"contextTokens":1000}),
            vec!["cacheWriteInputTokens", "reasoningTokens", "cost"],
        ),
    ];
    for (raw, expected, absent) in scenarios {
        let raw_for_metadata = raw.clone();
        let frames = text_frames(raw, None);
        let (result, _request) = generate_frames(frames).await;
        assert_usage_views(&result, &expected, &absent, &raw_for_metadata);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn terminal_usage_merges_raw_metadata_and_overrides_start_counters() {
    let start = json!({
        "input_tokens":5,
        "cache_read_input_tokens":2,
        "service_tier":"standard",
        "cache_creation":{"ephemeral_5m_input_tokens":1},
        "server_tool_use":{"web_search_requests":1,"start_counter":2},
        "output_tokens_details":{"thinking_tokens":3,"start_detail":"preserved"}
    });
    let terminal = json!({
        "input_tokens":null,
        "output_tokens":8,
        "server_tool_use":{"web_search_requests":2,"terminal_counter":3},
        "output_tokens_details":{"terminal_detail":"preserved"},
        "future_terminal":{"requests":4}
    });
    let expected_raw = json!({
        "input_tokens":null,
        "cache_read_input_tokens":2,
        "service_tier":"standard",
        "cache_creation":{"ephemeral_5m_input_tokens":1},
        "server_tool_use":{"web_search_requests":2,"start_counter":2,"terminal_counter":3},
        "output_tokens":8,
        "output_tokens_details":{"thinking_tokens":3,"start_detail":"preserved","terminal_detail":"preserved"},
        "future_terminal":{"requests":4}
    });
    let expected = json!({
        "inputTokens":7,
        "nonCachedInputTokens":5,
        "cacheReadInputTokens":2,
        "outputTokens":8,
        "reasoningTokens":3,
        "totalTokens":15
    });
    let absent = ["cacheWriteInputTokens", "contextTokens", "cost"];
    let (result, _) = generate_frames(text_frames(start, Some(terminal))).await;
    assert_usage_views(&result, &expected, &absent, &expected_raw);
}

#[tokio::test(flavor = "current_thread")]
async fn stop_sequence_and_provider_billing_survive_terminal_usage_updates() {
    let frames = vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":5}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hello"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn","stop_sequence":"X"},"usage":{"output_tokens":8}}),
        json!({"type":"message_delta","delta":{},"usage":{"output_tokens":10}}),
        json!({"type":"message_stop"}),
    ];
    let expected_raw = json!({"input_tokens":5,"output_tokens":10});
    let expected =
        json!({"inputTokens":5,"nonCachedInputTokens":5,"outputTokens":10,"totalTokens":15});
    let absent = [
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "reasoningTokens",
        "contextTokens",
        "cost",
    ];
    let (result, _) = generate_frames(frames).await;
    assert_usage_views(&result, &expected, &absent, &expected_raw);
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"stop","raw":"end_turn"})
    );
    for kind in ["step-finish", "finish"] {
        let event = result["events"]
            .as_array()
            .unwrap()
            .iter()
            .find(|event| event["type"] == kind)
            .unwrap();
        assert_eq!(event["providerMetadata"]["anthropic"]["stopSequence"], "X");
    }

    let cost_zero_raw =
        json!({"input_tokens":5,"output_tokens":1,"cost":0,"opencode":{"allowance":0.0042}});
    let cost_zero_terminal = json!({"output_tokens":1,"cost":0,"opencode":{"allowance":0.0042}});
    let cost_zero_expected =
        json!({"inputTokens":5,"nonCachedInputTokens":5,"outputTokens":1,"totalTokens":6,"cost":0});
    let cost_absent = [
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "reasoningTokens",
        "contextTokens",
    ];
    let (zero, _) = generate_frames(text_frames(
        json!({"input_tokens":5}),
        Some(cost_zero_terminal),
    ))
    .await;
    assert_usage_views(&zero, &cost_zero_expected, &cost_absent, &cost_zero_raw);

    let copilot_raw = json!({"input_tokens":5,"output_tokens":1});
    let copilot_terminal = json!({"output_tokens":1});
    let copilot_expected = json!({"inputTokens":5,"nonCachedInputTokens":5,"outputTokens":1,"totalTokens":6,"cost":0.04473525});
    let mut copilot_frames = text_frames(json!({"input_tokens":5}), Some(copilot_terminal));
    copilot_frames
        .iter_mut()
        .find(|frame| frame["type"] == "message_delta")
        .unwrap()["copilot_usage"] = json!({"total_nano_aiu":4473525000u64});
    let (copilot, _) = generate_frames(copilot_frames).await;
    assert_usage_views(&copilot, &copilot_expected, &cost_absent, &copilot_raw);
}

#[tokio::test(flavor = "current_thread")]
async fn system_cache_ttl_is_preserved() {
    let caller = json!({
        "model":{"id":"claude-opus-4-6","provider":"anthropic"},
        "system":[{"type":"text","text":"system","cache":{"type":"ephemeral","ttl":"1h"}}],
        "prompt":"hi",
        "generation":{"maxTokens":40}
    });
    let frames = vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":1}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"ok"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}),
        json!({"type":"message_stop"}),
    ];
    let (base, server) = serve_once(anthropic_sse(&frames));
    let _result =
        anthropic_messages::generate(&base, Some(API_KEY), &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let request = server.join().unwrap();
    validate_request(&request);
    assert_eq!(
        request.body["system"][0]["cache_control"],
        json!({"type":"ephemeral","ttl":"1h"})
    );
    assert_eq!(request.body["messages"][0]["content"][0]["text"], "hi");
}

#[tokio::test(flavor = "current_thread")]
async fn cache_marker_limit_applies_to_four_tools_only() {
    let ephemeral = json!({"type":"ephemeral"});
    let caller = json!({
        "model":{"id":"claude-opus-4-6","provider":"anthropic"},
        "cache":"none",
        "system":[
            {"type":"text","text":"system"},
            {"type":"text","text":"system-tail","cache":{"type":"ephemeral"}}
        ],
        "messages":[{"role":"user","content":[
            {"type":"text","text":"hi"},
            {"type":"text","text":"user-message-tail","cache":{"type":"ephemeral"}}
        ]}],
        "generation":{"maxTokens":40},
        "tools":[
            {"type":"function","function":{"name":"t1","description":"t1","parameters":{"type":"object","properties":{}}},"cache":{"type":"ephemeral"}},
            {"type":"function","function":{"name":"t2","description":"t2","parameters":{"type":"object","properties":{}}},"cache":{"type":"ephemeral"}},
            {"type":"function","function":{"name":"t3","description":"t3","parameters":{"type":"object","properties":{}}},"cache":{"type":"ephemeral"}},
            {"type":"function","function":{"name":"t4","description":"t4","parameters":{"type":"object","properties":{}}},"cache":{"type":"ephemeral"}}
        ]
    });
    let frames = vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":1}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"ok"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}),
        json!({"type":"message_stop"}),
    ];
    let (base, server) = serve_once(anthropic_sse(&frames));
    let _result =
        anthropic_messages::generate(&base, Some(API_KEY), &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let request = server.join().unwrap();
    validate_request(&request);
    let system = request.body["system"].as_array().unwrap();
    assert_eq!(system.len(), 2);
    assert_eq!(system[0]["text"], "system");
    assert_eq!(system[1]["text"], "system-tail");
    assert!(system
        .iter()
        .all(|block| block.get("cache_control").is_none()));
    assert!(request.body["messages"][0].get("cache_control").is_none());
    assert_eq!(request.body["messages"][0]["content"][0]["text"], "hi");
    assert!(request.body["messages"][0]["content"][0]
        .get("cache_control")
        .is_none());
    assert_eq!(
        request.body["messages"][0]["content"][1]["text"],
        "user-message-tail"
    );
    assert!(request.body["messages"][0]["content"][1]
        .get("cache_control")
        .is_none());
    let tools = request.body["tools"].as_array().unwrap();
    assert_eq!(tools.len(), 4);
    for (index, tool) in tools.iter().enumerate() {
        assert_eq!(tool["name"], format!("t{}", index + 1));
        assert_eq!(tool["description"], format!("t{}", index + 1));
        assert_eq!(
            tool["input_schema"],
            json!({"type":"object","properties":{}})
        );
        assert_eq!(tool["cache_control"], ephemeral);
    }
    fn count_cache_control(value: &Value) -> usize {
        match value {
            Value::Object(object) => object
                .iter()
                .map(|(key, value)| {
                    usize::from(key == "cache_control") + count_cache_control(value)
                })
                .sum(),
            Value::Array(values) => values.iter().map(count_cache_control).sum(),
            _ => 0,
        }
    }
    assert_eq!(
        count_cache_control(&request.body),
        4,
        "request cache_control count"
    );
}
