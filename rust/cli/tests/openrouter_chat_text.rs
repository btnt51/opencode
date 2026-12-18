use opencode_rust::openai_chat::{from_events, generate, stream};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::ops::ControlFlow;
use std::thread;
use std::time::Duration;

const CASES: &str = include_str!("fixtures/openrouter-chat/cases.json");
const RECORD: &str = include_str!("fixtures/openrouter-chat/openrouter-reasoning.json");

fn sse(frames: &[Value], done: bool) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    if done {
        body.extend_from_slice(b"data: [DONE]\n\n");
    }
    body
}

fn serve_once(response_body: Vec<u8>) -> (String, thread::JoinHandle<Vec<u8>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = listener.local_addr().unwrap();
    let join = thread::spawn(move || {
        let (mut socket, _) = listener.accept().unwrap();
        let mut bytes = Vec::new();
        let mut chunk = [0u8; 8192];
        let mut header_end = None;
        let mut expected = None;
        loop {
            let n = socket.read(&mut chunk).unwrap();
            if n == 0 {
                break;
            }
            bytes.extend_from_slice(&chunk[..n]);
            if header_end.is_none() {
                header_end = bytes
                    .windows(4)
                    .position(|w| w == b"\r\n\r\n")
                    .map(|i| i + 4);
                if let Some(end) = header_end {
                    let headers = String::from_utf8_lossy(&bytes[..end]).to_ascii_lowercase();
                    expected = headers.lines().find_map(|line| {
                        line.strip_prefix("content-length:")?
                            .trim()
                            .parse::<usize>()
                            .ok()
                    });
                }
            }
            if let (Some(end), Some(length)) = (header_end, expected) {
                if bytes.len() >= end + length {
                    break;
                }
            }
        }
        let mut response = format!(
            "HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\nconnection: close\r\ncontent-length: {}\r\n\r\n",
            response_body.len()
        )
        .into_bytes();
        response.extend_from_slice(&response_body);
        socket.write_all(&response).unwrap();
        bytes
    });
    (format!("http://{addr}/api/v1"), join)
}

fn body_from_request(raw: &[u8]) -> Value {
    let boundary = raw.windows(4).position(|w| w == b"\r\n\r\n").unwrap() + 4;
    let first_line = std::str::from_utf8(raw.split(|byte| *byte == b'\n').next().unwrap()).unwrap();
    let target = first_line.split_whitespace().nth(1).unwrap();
    assert_eq!(
        target.split('?').next().unwrap(),
        "/api/v1/chat/completions",
        "request endpoint"
    );
    serde_json::from_slice(&raw[boundary..]).unwrap()
}

fn request_header<'a>(raw: &'a [u8], name: &str) -> Option<&'a str> {
    let boundary = raw.windows(4).position(|w| w == b"\r\n\r\n")?;
    std::str::from_utf8(&raw[..boundary])
        .ok()?
        .lines()
        .skip(1)
        .find_map(|line| {
            let (key, value) = line.split_once(':')?;
            key.eq_ignore_ascii_case(name).then_some(value.trim())
        })
}

fn request_target(raw: &[u8]) -> &str {
    std::str::from_utf8(raw.split(|byte| *byte == b'\n').next().unwrap())
        .unwrap()
        .split_whitespace()
        .nth(1)
        .unwrap()
}

fn assert_subset(actual: &Value, expected: &Value, path: &str) {
    match expected {
        Value::Object(expected_map) => {
            for (key, value) in expected_map {
                let actual_value = actual
                    .get(key)
                    .unwrap_or_else(|| panic!("missing {path}.{key}"));
                assert_subset(actual_value, value, &format!("{path}.{key}"));
            }
        }
        Value::Array(expected_items) => {
            let actual_items = actual
                .as_array()
                .unwrap_or_else(|| panic!("{path} was not an array"));
            assert_eq!(actual_items.len(), expected_items.len(), "{path} length");
            for (index, (actual_item, expected_item)) in
                actual_items.iter().zip(expected_items).enumerate()
            {
                assert_subset(actual_item, expected_item, &format!("{path}[{index}]"));
            }
        }
        _ => assert_eq!(actual, expected, "{path}"),
    }
}

fn generic_frame() -> Vec<Value> {
    vec![
        json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"OK"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ]
}

#[tokio::test(flavor = "current_thread")]
async fn shared_openai_chat_cases_and_native_openrouter_options() {
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    for (index, case) in fixture["cases"].as_array().unwrap().iter().enumerate() {
        let frames: Vec<Value> = case
            .get("frames")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_else(generic_frame);
        let (base, join) = serve_once(sse(&frames, true));
        let caller = &case["caller"];
        let result = generate(&base, Some("fresh-key"), caller, Duration::from_secs(5))
            .await
            .unwrap();
        let request = join.join().unwrap();
        let body = body_from_request(&request);
        let events = result["events"].as_array().unwrap();
        if let Some(expected_messages) = case.get("expectedMessages") {
            assert_eq!(
                &body["messages"], expected_messages,
                "case {index} messages"
            );
        }
        if let Some(expected) = case.get("expected") {
            let assembled = from_events(events).unwrap();
            if let Some(subset) = expected.get("bodySubset") {
                assert_subset(&body, subset, &format!("case {index} request"));
            }
            if let Some(headers) = expected.get("headers").and_then(Value::as_object) {
                for (name, value) in headers {
                    assert_eq!(
                        request_header(&request, name),
                        value.as_str(),
                        "case {index} header {name}"
                    );
                }
            }
            if let Some(query) = expected.get("query").and_then(Value::as_str) {
                assert!(
                    request_target(&request).ends_with(&format!("?{query}")),
                    "case {index} query"
                );
            }
            if let Some(text) = expected.get("text") {
                assert_eq!(
                    &assembled_message_text(&result),
                    text,
                    "case {index} result text"
                );
            }
            if let Some(usage) = expected.get("usageSubset") {
                assert_subset(&assembled["usage"], usage, &format!("case {index} usage"));
            }
            if let Some(order) = expected.get("order") {
                let got: Vec<&str> = events
                    .iter()
                    .filter_map(|event| event["type"].as_str())
                    .filter(|kind| {
                        ["reasoning-start", "text-start", "reasoning-end"].contains(kind)
                    })
                    .collect();
                let wanted: Vec<&str> = order
                    .as_array()
                    .unwrap()
                    .iter()
                    .filter_map(Value::as_str)
                    .collect();
                assert_eq!(got, wanted, "case {index} event order");
            }
            if let Some(reasoning) = expected.get("reasoning") {
                assert_eq!(assembled["reasoning"], *reasoning, "case {index} reasoning");
            }
            if let Some(messages) = expected.get("replayMessages") {
                let mut replay_caller = (*caller).clone();
                let replay = replay_caller.as_object_mut().unwrap();
                replay.remove("prompt");
                replay.insert("messages".to_string(), json!([assembled["message"]]));
                let (replay_base, replay_join) = serve_once(sse(&generic_frame(), true));
                generate(
                    &replay_base,
                    Some("fresh-key"),
                    &replay_caller,
                    Duration::from_secs(5),
                )
                .await
                .unwrap();
                let replay_body = body_from_request(&replay_join.join().unwrap());
                assert_eq!(
                    replay_body["messages"], *messages,
                    "case {index} replay request messages"
                );
            }
            if let Some(events) = expected.get("events") {
                assert_eq!(result["events"], *events, "case {index} events");
            }
            if let Some(counts) = expected.get("eventCounts").and_then(Value::as_object) {
                for (kind, count) in counts {
                    let actual = events
                        .iter()
                        .filter(|event| event["type"] == kind.as_str())
                        .count();
                    assert_eq!(
                        actual,
                        count.as_u64().unwrap() as usize,
                        "case {index} event count {kind}"
                    );
                }
            }
            if expected.get("toolCallCount").is_some() {
                let calls = events
                    .iter()
                    .filter(|event| event["type"] == "tool-call")
                    .count();
                assert_eq!(
                    calls,
                    expected["toolCallCount"].as_u64().unwrap() as usize,
                    "case {index} tool count"
                );
            }
            if let Some(absent) = expected.get("usageAbsent").and_then(Value::as_array) {
                let usage = &assembled["usage"];
                for key in absent {
                    assert!(
                        usage.get(key.as_str().unwrap()).is_none(),
                        "case {index} unexpected usage field"
                    );
                }
            }
            if case["name"] == "signature" {
                assert!(
                    events.iter().any(|event| event["type"] == "step-start"),
                    "signature step-start missing"
                );
                let (callback_base, callback_join) = serve_once(sse(&frames, true));
                let mut callback = Vec::new();
                stream(
                    &callback_base,
                    Some("fresh-key"),
                    caller,
                    Duration::from_secs(5),
                    |event| {
                        callback.push(event.clone());
                        ControlFlow::Continue(())
                    },
                )
                .await
                .unwrap();
                callback_join.join().unwrap();
                let ends: Vec<&Value> = callback
                    .iter()
                    .filter(|event| event["type"] == "reasoning-end")
                    .collect();
                assert_eq!(ends.len(), 1, "signature reasoning-end callback count");
                assert_eq!(
                    ends[0]["providerMetadata"], expected["publishedEndMetadata"],
                    "signature callback metadata"
                );
            }
            if let Some(missing) = expected.get("missingIdentity") {
                let missing_frames: Vec<Value> = missing["frames"].as_array().unwrap().clone();
                let (missing_base, missing_join) = serve_once(sse(&missing_frames, true));
                let missing_result = generate(
                    &missing_base,
                    Some("fresh-key"),
                    &missing["caller"],
                    Duration::from_secs(5),
                )
                .await
                .unwrap();
                let missing_body = body_from_request(&missing_join.join().unwrap());
                assert!(
                    missing_body.is_object(),
                    "missing-identity request body shape"
                );
                let missing_events = missing_result["events"].as_array().unwrap();
                assert_eq!(
                    missing["toolCallCount"], 0,
                    "missing-identity expected tool count"
                );
                assert_eq!(
                    missing_events
                        .iter()
                        .filter(|event| event["type"] == "tool-call")
                        .count(),
                    0,
                    "missing-identity tool execution"
                );
                let finish = missing_events
                    .iter()
                    .rev()
                    .find(|event| event["type"] == "finish")
                    .unwrap();
                assert_eq!(
                    finish["reason"], missing["finishReason"],
                    "missing-identity finish reason"
                );
            }
        }
    }

    for (index, case) in fixture["native"].as_array().unwrap().iter().enumerate() {
        let (base, join) = serve_once(sse(&generic_frame(), true));
        let caller = &case["caller"];
        let result = generate(&base, None, caller, Duration::from_secs(5))
            .await
            .unwrap();
        let body = body_from_request(&join.join().unwrap());
        let native_events = result["events"].as_array().unwrap();
        assert_eq!(
            body["model"], caller["model"]["id"],
            "native {index} model ID"
        );
        assert_subset(&body, &case["bodySubset"], &format!("native {index}"));
        assert!(
            !body.to_string().contains("reasoning_content"),
            "native replay included reasoning_content"
        );
        assert!(
            !body.to_string().contains("reasoning_text"),
            "native replay included reasoning_text"
        );
        for absent in case["absent"].as_array().unwrap() {
            let path = absent.as_str().unwrap();
            assert!(
                body.get(path).is_none(),
                "native {index} unexpected top-level field {path}"
            );
        }
        if case["name"] == "signed" {
            assert_eq!(
                body["messages"], case["bodySubset"]["messages"],
                "signed messages exactness"
            );
            assert!(
                !body.to_string().contains("reasoning_content"),
                "signed replay included reasoning_content"
            );
            assert!(
                !body.to_string().contains("reasoning_text"),
                "signed replay included reasoning_text"
            );
        }
        if case["name"] == "usage-undefined" {
            assert_eq!(
                body["messages"],
                json!([{"role":"user","content":"Say hello."}])
            );
            assert!(native_events
                .iter()
                .any(|event| event["type"] == "step-start"));
        }
        if case["name"] == "scalar" {
            assert_eq!(
                body["messages"],
                json!([{"role":"assistant","content":""}]),
                "scalar replay fields"
            );
            assert!(
                native_events
                    .iter()
                    .all(|event| event["type"] != "reasoning-start"),
                "scalar reasoning must not become an event"
            );
        }
    }
}

fn assembled_message_text(result: &Value) -> Value {
    result["text"].clone()
}

#[tokio::test(flavor = "current_thread")]
async fn recorded_openrouter_reasoning_replays_with_and_without_done() {
    let record: Value = serde_json::from_str(RECORD).unwrap();
    let interaction = &record["interactions"][0];
    let recorded_body = interaction["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    assert!(recorded_body.ends_with(b"data: [DONE]\n\n"));
    let expected_request: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    let caller = &fixture["record"]["caller"];
    let expected = &fixture["record"]["expected"];
    let (base, join) = serve_once(recorded_body.clone());
    let result = generate(&base, None, caller, Duration::from_secs(5))
        .await
        .unwrap();
    let body = body_from_request(&join.join().unwrap());
    assert_eq!(body, expected_request, "recorded request body");
    let assembled = from_events(result["events"].as_array().unwrap()).unwrap();
    let message = &assembled["message"];
    let text = message["content"]
        .as_array()
        .unwrap()
        .iter()
        .find(|part| part["type"] == "text")
        .unwrap();
    assert_eq!(text["text"], expected["text"]);
    let finish = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .rev()
        .find(|event| event["type"] == "finish")
        .unwrap();
    assert_eq!(finish["reason"], expected["finishReason"]);
    let expected_reasoning = std::str::from_utf8(&recorded_body)
        .unwrap()
        .lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .filter_map(|line| serde_json::from_str::<Value>(line).ok())
        .filter_map(|frame| {
            frame["choices"][0]["delta"]["reasoning"]
                .as_str()
                .map(str::to_string)
        })
        .collect::<String>();
    assert_eq!(
        assembled["reasoning"], expected_reasoning,
        "recorded reasoning text"
    );
    let has_nonempty_signature = message["content"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|part| part["type"] == "reasoning")
        .any(|part| {
            let metadata = &part["providerMetadata"][expected["metadataKey"].as_str().unwrap()];
            metadata["reasoningField"] == expected["reasoningField"]
                && metadata["reasoningDetails"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .any(|detail| {
                        detail["signature"]
                            .as_str()
                            .is_some_and(|signature| !signature.is_empty())
                    })
        });
    assert_eq!(
        has_nonempty_signature,
        expected["nonemptySignature"].as_bool().unwrap()
    );
    for field in [
        "inputTokens",
        "outputTokens",
        "totalTokens",
        "reasoningTokens",
    ] {
        assert_eq!(
            assembled["usage"][field], expected[field],
            "recorded usage {field}"
        );
    }
    let stripped = &recorded_body[..recorded_body.len() - b"data: [DONE]\n\n".len()];
    let (base, join) = serve_once(stripped.to_vec());
    let replay = generate(&base, None, caller, Duration::from_secs(5))
        .await
        .unwrap();
    let replay_body = body_from_request(&join.join().unwrap());
    assert_eq!(replay_body, expected_request, "request without DONE");
    assert_eq!(replay, result, "record result without DONE");
}

#[tokio::test(flavor = "current_thread")]
async fn callback_stream_and_generate_keep_the_public_result_shape() {
    let frames = generic_frame();
    let (base, join) = serve_once(sse(&frames, true));
    let caller = json!({"model":{"id":"openai/gpt-4o-mini","provider":"openrouter","route":{"id":"openrouter"}},"prompt":"Hello"});
    let mut observed = Vec::new();
    stream(&base, None, &caller, Duration::from_secs(5), |event| {
        observed.push(event.clone());
        ControlFlow::Continue(())
    })
    .await
    .unwrap();
    join.join().unwrap();
    assert!(!observed.is_empty());
    assert!(observed.iter().any(|event| event["type"] == "step-start"));
}
