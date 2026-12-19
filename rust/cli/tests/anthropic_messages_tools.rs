use opencode_rust::anthropic_messages;
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::thread;
use std::time::Duration;

const CASES: &str = include_str!("fixtures/anthropic-messages/tools-cases.json");
const RECORD: &str =
    include_str!("fixtures/anthropic-messages/anthropic-opus-4-7-image-tool-result.json");
const API_KEY: &str = "anthropic-tools-synthetic-key";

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

fn serve_once(response_body: Vec<u8>) -> (String, thread::JoinHandle<(Request, bool)>) {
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
        let headers_text = std::str::from_utf8(&bytes[..header_end - 4]).unwrap();
        let mut lines = headers_text.lines();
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

        listener.set_nonblocking(true).unwrap();
        let deadline = std::time::Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while std::time::Instant::now() < deadline {
            match listener.accept() {
                Ok((mut extra_socket, _)) => {
                    let _ = extra_socket.set_read_timeout(Some(Duration::from_millis(200)));
                    let mut extra_bytes = [0u8; 1];
                    let _ = extra_socket.read(&mut extra_bytes);
                    extra = true;
                    break;
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => {
                    panic!("loopback accept failed during no-extra-request check: {error}")
                }
            }
        }
        (
            Request {
                target,
                headers,
                body,
            },
            extra,
        )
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
        "Anthropic API key header"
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
async fn server_tool_error_is_one_provider_executed_error_result() {
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    let case = fixture["cases"]
        .as_array()
        .unwrap()
        .iter()
        .find(|case| case["id"] == "server-error")
        .unwrap();
    let frames = case["frames"].as_array().unwrap().clone();
    let (base, server) = serve_once(anthropic_sse(&frames));
    let result = anthropic_messages::generate(
        &base,
        Some(API_KEY),
        &case["caller"],
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.join().unwrap();
    validate_request(&request);
    assert!(!extra, "server tool error caused another request");
    let events = result["events"].as_array().unwrap();
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "tool-result")
            .count(),
        1,
        "provider executed tool-result count"
    );
    let tool_results: Vec<&Value> = events
        .iter()
        .filter(|event| event["type"] == "tool-result" && event["id"] == "srvtoolu_x")
        .collect();
    assert_eq!(tool_results.len(), 1, "server tool-result count");
    assert_subset(
        tool_results[0],
        &case["expected"]["toolResultSubset"],
        "server tool result",
    );
    assert_eq!(tool_results[0]["result"]["type"], "error");
    assert_eq!(tool_results[0]["providerExecuted"].as_bool(), Some(true));
    let finish = events
        .iter()
        .find(|event| event["type"] == "finish")
        .unwrap();
    assert_eq!(
        finish["reason"],
        json!({"normalized":"stop","raw":"end_turn"})
    );
}

#[tokio::test(flavor = "current_thread")]
async fn manual_tool_cache_markers_survive_cache_none_without_marking_the_user() {
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    let case = fixture["cases"]
        .as_array()
        .unwrap()
        .iter()
        .find(|case| case["id"] == "tool-cache")
        .unwrap();
    for disable_automatic_cache in [false, true] {
        let mut caller = case["caller"].clone();
        if disable_automatic_cache {
            caller["cache"] = json!("none");
        }
        let frames = case["frames"].as_array().unwrap().clone();
        let (base, server) = serve_once(anthropic_sse(&frames));
        let _result =
            anthropic_messages::generate(&base, Some(API_KEY), &caller, Duration::from_secs(5))
                .await
                .unwrap();
        let (request, extra) = server.join().unwrap();
        validate_request(&request);
        assert!(!extra, "tool cache request caused another request");
        assert_subset(
            &request.body,
            &case["expected"]["bodySubset"],
            "tool cache body",
        );
        let tools = request.body["tools"].as_array().unwrap();
        assert_eq!(tools.len(), 1);
        assert_eq!(tools[0]["cache_control"], json!({"type":"ephemeral"}));
        let messages = request.body["messages"].as_array().unwrap();
        assert_eq!(messages.len(), 3);
        assert_eq!(messages[2]["content"].as_array().unwrap().len(), 1);
        assert_eq!(messages[2]["content"][0]["content"], "{\"temp\":72}");
        assert_eq!(
            messages[2]["content"][0]["cache_control"],
            json!({"type":"ephemeral"})
        );
        assert!(
            messages[2].get("cache_control").is_none(),
            "cache marker applied to the whole user message"
        );
        if disable_automatic_cache {
            assert!(messages[0]["content"][0].get("cache_control").is_none());
            assert!(messages[1]["content"][0].get("cache_control").is_none());
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn recorded_opus_image_tool_result_is_sent_once_without_image_reencoding() {
    let record: Value = serde_json::from_str(RECORD).unwrap();
    let interaction = &record["interactions"][0];
    let expected_request: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let expected_response = interaction["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let wire_messages = expected_request["messages"].as_array().unwrap();
    let system = expected_request["system"][0]["text"].clone();
    let wire_tool = &expected_request["tools"][0];
    let image_bytes = wire_messages[2]["content"][0]["content"][1]["source"]["data"]
        .as_str()
        .unwrap();
    let caller = json!({
        "model":{"id":"claude-opus-4-7","provider":"anthropic"},
        "cache":"none",
        "system":system,
        "generation":{"maxTokens":40},
        "tools":[{"type":"function","function":{
            "name":wire_tool["name"],
            "description":wire_tool["description"],
            "parameters":wire_tool["input_schema"]
        }}],
        "messages":[
            wire_messages[0].clone(),
            {"role":"assistant","content":[{"type":"tool-call","id":"call_screenshot_1",
                "name":"read_screenshot","input":{}}]},
            {"role":"tool","content":[{"type":"tool-result","id":"call_screenshot_1","name":"read_screenshot",
                "result":{"type":"content","value":[
                    {"type":"text","text":"Image read successfully"},
                    {"type":"file","uri":format!("data:image/png;base64,{image_bytes}"),"mime":"image/png"}
                ]}}]}
        ]
    });
    assert!(caller["generation"].get("temperature").is_none());
    let (base, server) = serve_once(expected_response);
    let result =
        anthropic_messages::generate(&base, Some(API_KEY), &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra) = server.join().unwrap();
    validate_request(&request);
    assert!(
        !extra,
        "recorded image tool response caused another request"
    );
    assert!(
        request.body == expected_request,
        "recorded image-tool request body mismatch"
    );
    assert_eq!(result["text"], "jiggling restroom prison");
    assert_eq!(result["finishReason"]["normalized"], "stop");
    assert_eq!(result["finishReason"]["raw"], "end_turn");
}
