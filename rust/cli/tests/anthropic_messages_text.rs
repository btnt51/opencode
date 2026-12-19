use opencode_rust::{anthropic_messages, openai_chat::from_events};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::ops::ControlFlow;
use std::thread;
use std::time::Duration;

const FIXTURE: &str = include_str!("fixtures/anthropic-messages/cases.json");
const API_KEY: &str = "anthropic-synthetic-key";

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

fn serve_once(status: u16, response_body: Vec<u8>) -> (String, thread::JoinHandle<Request>) {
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
        let head = std::str::from_utf8(&bytes[..header_end - 4]).unwrap();
        let mut lines = head.lines();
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
        let length = content_length.unwrap();
        let body: Value = serde_json::from_slice(&bytes[header_end..header_end + length]).unwrap();
        let reason = if status == 200 { "OK" } else { "Error" };
        let response = format!(
            "HTTP/1.1 {status} {reason}\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            response_body.len()
        );
        socket.write_all(response.as_bytes()).unwrap();
        socket.write_all(&response_body).unwrap();
        Request {
            target,
            headers,
            body,
        }
    });
    (format!("http://{address}/v1"), join)
}

fn assert_subset(actual: &Value, expected: &Value, path: &str) {
    match expected {
        Value::Object(object) => {
            for (key, value) in object {
                let actual = actual
                    .get(key)
                    .unwrap_or_else(|| panic!("missing {path}.{key}"));
                assert_subset(actual, value, &format!("{path}.{key}"));
            }
        }
        Value::Array(values) => {
            let actual = actual
                .as_array()
                .unwrap_or_else(|| panic!("{path} is not an array"));
            assert_eq!(actual.len(), values.len(), "{path} array length");
            for (index, (actual, expected)) in actual.iter().zip(values).enumerate() {
                assert_subset(actual, expected, &format!("{path}[{index}]"));
            }
        }
        _ => assert_eq!(actual, expected, "{path}"),
    }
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

fn raw_event_order(event: &Value) -> String {
    if event["type"] == "raw" {
        format!("raw:{}", event["data"]["type"].as_str().unwrap_or(""))
    } else {
        event["type"].as_str().unwrap_or("").to_owned()
    }
}

#[tokio::test(flavor = "current_thread")]
async fn anthropic_messages_text_cases() {
    let fixture: Value = serde_json::from_str(FIXTURE).unwrap();
    for case in fixture["cases"].as_array().unwrap() {
        let id = case["id"].as_str().unwrap();
        if id == "raw" {
            let frames = case["frames"].as_array().unwrap().clone();
            let (base, server) = serve_once(200, anthropic_sse(&frames));
            let plain = anthropic_messages::generate(
                &base,
                Some(API_KEY),
                &case["caller"],
                Duration::from_secs(5),
            )
            .await
            .unwrap();
            validate_request(&server.join().unwrap());
            assert_eq!(plain["text"], case["expected"]["text"]);
            assert!(plain["events"]
                .as_array()
                .unwrap()
                .iter()
                .all(|event| event["type"] != "raw"));

            let mut raw_caller = case["caller"].clone();
            raw_caller["includeRaw"] = json!(true);
            let (base, server) = serve_once(200, anthropic_sse(&frames));
            let with_raw = anthropic_messages::generate(
                &base,
                Some(API_KEY),
                &raw_caller,
                Duration::from_secs(5),
            )
            .await
            .unwrap();
            validate_request(&server.join().unwrap());
            assert_eq!(with_raw["text"], plain["text"]);
            assert_eq!(with_raw["finishReason"], plain["finishReason"]);
            assert_eq!(with_raw["usage"], plain["usage"]);
            assert_eq!(with_raw, plain, "generate result changed with includeRaw");
            assert_eq!(
                from_events(with_raw["events"].as_array().unwrap()).unwrap()["message"],
                from_events(plain["events"].as_array().unwrap()).unwrap()["message"]
            );

            let (base, server) = serve_once(200, anthropic_sse(&frames));
            let mut callback = Vec::new();
            anthropic_messages::stream(
                &base,
                Some(API_KEY),
                &raw_caller,
                Duration::from_secs(5),
                |event| {
                    callback.push(event.clone());
                    ControlFlow::Continue(())
                },
            )
            .await
            .unwrap();
            validate_request(&server.join().unwrap());
            let order: Vec<String> = callback.iter().map(raw_event_order).collect();
            assert_eq!(json!(order), case["expected"]["order"]);
            let raw_frames: Vec<Value> = callback
                .iter()
                .filter(|event| event["type"] == "raw")
                .map(|event| event["data"].clone())
                .collect();
            assert_eq!(raw_frames, frames, "raw Anthropic frames");

            let (base, server) = serve_once(200, anthropic_sse(&frames));
            let mut plain_stream = Vec::new();
            anthropic_messages::stream(
                &base,
                Some(API_KEY),
                &case["caller"],
                Duration::from_secs(5),
                |event| {
                    plain_stream.push(event.clone());
                    ControlFlow::Continue(())
                },
            )
            .await
            .unwrap();
            validate_request(&server.join().unwrap());
            assert!(plain_stream.iter().all(|event| event["type"] != "raw"));
            let filtered_raw: Vec<Value> = callback
                .iter()
                .filter(|event| event["type"] != "raw")
                .cloned()
                .collect();
            assert_eq!(plain_stream, filtered_raw, "stream without raw events");
            continue;
        }

        let frames = case["frames"].as_array().unwrap().clone();
        let (base, server) = serve_once(200, anthropic_sse(&frames));
        let result = anthropic_messages::generate(
            &base,
            Some(API_KEY),
            &case["caller"],
            Duration::from_secs(5),
        )
        .await;
        let request = server.join().unwrap();
        validate_request(&request);
        let expected = &case["expected"];
        if let Some(expected_error) = expected.get("error") {
            let error = result.unwrap_err();
            if let Some(reason) = expected_error.get("reason") {
                assert_eq!(error.reason, reason.as_str().unwrap(), "{id} error reason");
            }
            if let Some(classification) = expected_error.get("classification") {
                assert_eq!(
                    error.classification.as_deref(),
                    Some(classification.as_str().unwrap()),
                    "{id} error classification"
                );
            }
            if let Some(message) = expected_error.get("message") {
                assert_eq!(
                    error.message,
                    message.as_str().unwrap(),
                    "{id} error message"
                );
            }
            if id == "incomplete" {
                assert_eq!(error.code, "PROVIDER_PROTOCOL");
            }
            continue;
        }
        let result = result.unwrap();
        if let Some(text) = expected.get("text") {
            assert_eq!(result["text"], *text, "{id} result text");
        }
        if let Some(finish) = expected.get("finishReason") {
            assert_eq!(result["finishReason"], *finish, "{id} finish reason");
        }
        if let Some(usage) = expected.get("usage") {
            assert_subset(&result["usage"], usage, &format!("{id} usage"));
        }
        if let Some(body) = expected.get("body") {
            assert_eq!(request.body, *body, "{id} request body");
        }
        let assembled = from_events(result["events"].as_array().unwrap()).unwrap();
        if let Some(calls) = expected.get("calls") {
            let actual: Vec<Value> = result["events"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|event| event["type"] == "tool-call")
                .cloned()
                .collect();
            assert_eq!(json!(actual), *calls, "{id} completed tool calls");
        }
        if let Some(events) = expected.get("events") {
            assert_eq!(result["events"], *events, "{id} events");
        }
        if let Some(content) = expected.get("messageContent") {
            assert_eq!(
                assembled["message"]["content"], *content,
                "{id} message content"
            );
        }
        if let Some(provider_events) = expected.get("providerEvents") {
            let actual: Vec<Value> = result["events"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|event| {
                    event["providerExecuted"].as_bool() == Some(true)
                        && ["tool-call", "tool-result"]
                            .contains(&event["type"].as_str().unwrap_or(""))
                })
                .cloned()
                .collect();
            assert_eq!(json!(actual), *provider_events, "{id} provider events");
        }
        if let Some(messages) = expected.get("messagesSubset") {
            let actual_messages = request.body["messages"].clone();
            assert_subset(&actual_messages, messages, &format!("{id} messages"));
        }
        if let Some(count) = expected.get("messageCount") {
            assert_eq!(
                request.body["messages"].as_array().unwrap().len(),
                count.as_u64().unwrap() as usize,
                "{id} message count"
            );
        }
        if let Some(role) = expected.get("absentRole").and_then(Value::as_str) {
            assert!(
                request.body["messages"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .all(|message| message["role"] != role),
                "{id} unexpected role"
            );
        }
        if id == "cap" {
            let system = request.body["system"].as_array().unwrap();
            assert_eq!(
                system.len(),
                expected["systemLength"].as_u64().unwrap() as usize
            );
            for (index, block) in system.iter().enumerate() {
                assert_eq!(
                    block.get("cache_control").is_some(),
                    index < 4,
                    "cap cache marker at {index}"
                );
            }
            let marked: Vec<usize> = system
                .iter()
                .enumerate()
                .filter_map(|(index, block)| block.get("cache_control").is_some().then_some(index))
                .collect();
            assert_eq!(json!(marked), expected["markedSystemIndices"]);
        }
        if id == "orphan" {
            assert!(
                result["events"].as_array().unwrap().iter().all(|event| ![
                    "tool-call",
                    "tool-input-start",
                    "tool-input-end"
                ]
                .contains(&event["type"].as_str().unwrap_or(""))),
                "orphan block created a tool event"
            );
        }
    }
}
