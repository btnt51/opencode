use opencode_rust::{anthropic_messages, openai_chat::from_events};
use serde_json::Value;
use std::io::{Read, Write};
use std::net::TcpListener;
use std::thread;
use std::time::Duration;

const FIXTURE: &str = include_str!("fixtures/anthropic-messages/reason-cases.json");
const API_KEY: &str = "anthropic-reasoning-synthetic-key";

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

fn serve_sequence(responses: Vec<Vec<u8>>) -> (String, thread::JoinHandle<Vec<Request>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let handle = thread::spawn(move || {
        let mut requests = Vec::new();
        for response_body in responses {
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
            let header = std::str::from_utf8(&bytes[..header_end - 4]).unwrap();
            let mut lines = header.lines();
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
            requests.push(Request {
                target,
                headers,
                body,
            });
            let mut response = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                response_body.len()
            )
            .into_bytes();
            response.extend_from_slice(&response_body);
            socket.write_all(&response).unwrap();
        }
        requests
    });
    (format!("http://{address}/v1"), handle)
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

#[tokio::test(flavor = "current_thread")]
async fn anthropic_reasoning_continuation_cases() {
    let fixture: Value = serde_json::from_str(FIXTURE).unwrap();
    for case in fixture["cases"].as_array().unwrap() {
        let id = case["id"].as_str().unwrap();
        let frames: Vec<Value> = case
            .get("frames")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_else(|| fixture["reply"].as_array().unwrap().clone());
        let (base, server) = serve_sequence(vec![anthropic_sse(&frames)]);
        let result = anthropic_messages::generate(
            &base,
            Some(API_KEY),
            &case["caller"],
            Duration::from_secs(5),
        )
        .await
        .unwrap();
        let requests = server.join().unwrap();
        assert_eq!(requests.len(), 1, "{id} request count");
        validate_request(&requests[0]);
        if id == "redacted" || id == "signature" {
            let assembled = from_events(result["events"].as_array().unwrap()).unwrap();
            if id == "signature" {
                assert_eq!(
                    assembled["message"]["content"], case["normalized"],
                    "signature normalized message content"
                );
            }
            let mut replay = case["replay"].clone();
            let messages = replay["messages"].as_array_mut().unwrap();
            let missing = messages.iter().position(Value::is_null).unwrap();
            messages[missing] = assembled["message"].clone();
            let (base, server) =
                serve_sequence(vec![anthropic_sse(fixture["reply"].as_array().unwrap())]);
            let followup =
                anthropic_messages::generate(&base, Some(API_KEY), &replay, Duration::from_secs(5))
                    .await
                    .unwrap();
            let requests = server.join().unwrap();
            assert_eq!(requests.len(), 1, "{id} replay request count");
            validate_request(&requests[0]);
            assert_eq!(
                requests[0].body["messages"], case["expected"]["messages"],
                "{id} replay messages"
            );
            assert_eq!(
                followup["finishReason"]["normalized"], "stop",
                "{id} replay finish"
            );
            continue;
        }

        if let Some(messages) = case["expected"].get("messages") {
            assert_eq!(
                requests[0].body["messages"], *messages,
                "{id} wire messages"
            );
        }
        if let Some(system) = case["expected"].get("system") {
            assert_eq!(requests[0].body["system"], *system, "{id} system");
        }
        if let Some(tools) = case["expected"].get("tools") {
            assert_subset(&requests[0].body["tools"], tools, &format!("{id} tools"));
        }
        if let Some(thinking) = case["expected"].get("thinking") {
            assert_eq!(
                requests[0].body["thinking"], *thinking,
                "{id} thinking budget/options"
            );
        }
        if let Some(service_tier) = case["expected"].get("service_tier") {
            assert_eq!(
                requests[0].body["service_tier"], *service_tier,
                "future service tier"
            );
        }
    }
}
