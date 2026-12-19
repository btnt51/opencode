use futures_util::{SinkExt, StreamExt};
use opencode_rust::{anthropic_messages, openai_chat, openai_responses};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::ops::ControlFlow;
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};
use tokio_tungstenite::accept_hdr_async;
use tokio_tungstenite::tungstenite::handshake::server::{Request, Response};
use tokio_tungstenite::tungstenite::Message;

const FIXTURE: &str = include_str!("fixtures/openai-responses/cases.json");
const OPENAI_KEY: &str = "test";

struct HttpRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn read_http_request(stream: &mut TcpStream) -> HttpRequest {
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    let mut bytes = Vec::new();
    let mut buffer = [0u8; 8192];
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
    let body = if body_len == 0 {
        Value::Null
    } else {
        serde_json::from_slice(&bytes[header_end..header_end + body_len]).unwrap()
    };
    HttpRequest {
        method,
        target,
        headers,
        body,
    }
}

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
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

fn fixture() -> Value {
    serde_json::from_str(FIXTURE).unwrap()
}

fn case_by_id<'a>(fixture: &'a Value, id: &str) -> &'a Value {
    fixture["cases"]
        .as_array()
        .unwrap()
        .iter()
        .find(|case| case["id"] == id)
        .unwrap()
}

fn caller_for(fixture: &Value, case: &Value) -> Value {
    let profile_id = case["profile"].as_str().unwrap();
    let mut caller = fixture["profiles"][profile_id]["caller"].clone();
    if let Some(patch) = case["callerPatch"].as_object() {
        for (key, value) in patch {
            caller[key] = value.clone();
        }
    }
    if let Some(remove) = case["removeCallerKeys"].as_array() {
        for key in remove.iter().filter_map(Value::as_str) {
            caller.as_object_mut().unwrap().remove(key);
        }
    }
    caller
}

fn replace_usage_refs(value: &mut Value, usage: &Value) {
    match value {
        Value::Object(object) => {
            if object.get("usageRef").and_then(Value::as_str) == Some("expected.usage") {
                object.remove("usageRef");
                object.insert("usage".to_owned(), usage.clone());
            }
            for item in object.values_mut() {
                replace_usage_refs(item, usage);
            }
        }
        Value::Array(values) => {
            for item in values {
                replace_usage_refs(item, usage);
            }
        }
        _ => {}
    }
}

fn body_subset_matches(expected: &Value, actual: &Value) -> bool {
    match (expected, actual) {
        (Value::Object(expected), Value::Object(actual)) => expected.iter().all(|(key, value)| {
            actual
                .get(key)
                .is_some_and(|got| body_subset_matches(value, got))
        }),
        (Value::Array(expected), Value::Array(actual)) => expected == actual,
        _ => expected == actual,
    }
}

fn serve_http(
    base_path: &str,
    responses: Vec<Vec<u8>>,
) -> (String, thread::JoinHandle<(Vec<HttpRequest>, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let mut requests = Vec::new();
        for body in responses {
            let deadline = Instant::now() + Duration::from_secs(12);
            let (mut stream, _) = loop {
                match listener.accept() {
                    Ok(accepted) => break accepted,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        assert!(
                            Instant::now() < deadline,
                            "expected HTTP request did not arrive"
                        );
                        thread::sleep(Duration::from_millis(5));
                    }
                    Err(error) => panic!("loopback accept failed: {error}"),
                }
            };
            requests.push(read_http_request(&mut stream));
            let headers = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            );
            stream.write_all(headers.as_bytes()).unwrap();
            stream.write_all(&body).unwrap();
            stream.shutdown(std::net::Shutdown::Both).unwrap();
        }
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
                Err(error) => panic!("HTTP accept failed during request-count check: {error}"),
            }
        }
        (requests, extra)
    });
    (format!("http://{address}{base_path}"), join)
}

fn check_http_auth(request: &HttpRequest, bearer: &str) {
    let values: Vec<&str> = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect();
    assert_eq!(values.len(), 1, "one Bearer header required");
    assert!(
        values[0] == format!("Bearer {bearer}"),
        "Bearer header value"
    );
}

fn check_responses_request(request: &HttpRequest, bearer: &str) {
    assert_eq!(request.method, "POST");
    assert!(
        request.target.starts_with("/v1/responses"),
        "Responses endpoint"
    );
    check_http_auth(request, bearer);
}

fn check_anthropic_request(request: &HttpRequest, api_key: &str) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/messages?beta=true");
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "x-api-key" && value == api_key)
            .count(),
        1,
        "Anthropic x-api-key"
    );
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "anthropic-version" && value == "2023-06-01")
            .count(),
        1,
        "Anthropic version"
    );
}

fn raw_event_order(event: &Value) -> String {
    if event["type"] == "raw" {
        format!("raw:{}", event["data"]["type"].as_str().unwrap_or(""))
    } else {
        event["type"].as_str().unwrap_or("").to_owned()
    }
}

fn response_frames(case: &Value, fixture: &Value) -> Vec<Value> {
    if let Some(reference) = case["responseRef"].as_str() {
        return fixture["responses"][reference]["frames"]
            .as_array()
            .unwrap()
            .clone();
    }
    case["response"]["frames"].as_array().unwrap().clone()
}

fn response_bytes(case: &Value, fixture: &Value) -> Vec<u8> {
    sse(&response_frames(case, fixture))
}

fn check_text_events(result: &Value, expected: &Value) {
    let fields = expected["textEventProjectionFields"].as_array();
    let actual: Vec<Value> = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| {
            matches!(
                event["type"].as_str(),
                Some("text-start" | "text-delta" | "text-end")
            )
        })
        .map(|event| {
            if let Some(fields) = fields {
                let mut projected = serde_json::Map::new();
                for field in fields.iter().filter_map(Value::as_str) {
                    if let Some(value) = event.get(field) {
                        projected.insert(field.to_owned(), value.clone());
                    }
                }
                Value::Object(projected)
            } else {
                event.clone()
            }
        })
        .collect();
    assert_eq!(
        actual,
        expected["textEvents"].as_array().unwrap().clone(),
        "text event sequence"
    );
}

fn check_finish_subset(result: &Value, expected: &Value) {
    assert!(
        body_subset_matches(expected, &result["finishReason"]),
        "finish reason subset mismatch"
    );
}

fn ws_message_from_http_body(body: &Value) -> Value {
    let mut message = body.clone();
    let object = message.as_object_mut().unwrap();
    object.remove("stream");
    object.remove("stream_options");
    object.remove("background");
    object.insert("type".to_owned(), json!("response.create"));
    message
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_prepare_matches_final_http_and_websocket_forms() {
    let fixture = fixture();
    let case = case_by_id(&fixture, "same-final-http-and-websocket-request");
    let caller = caller_for(&fixture, case);
    let response = response_bytes(case, &fixture);
    let (base, server) = serve_http("/v1", vec![response]);
    let prepared = openai_responses::prepare_request(&base, Some(OPENAI_KEY), &caller).unwrap();
    let origin = base.strip_suffix("/v1").unwrap();
    let expected_http_url = case["expected"]["http"]["url"]
        .as_str()
        .unwrap()
        .replace("$HTTP_BASE", origin);
    let expected_ws_url = case["expected"]["webSocket"]["url"]
        .as_str()
        .unwrap()
        .replace("$WS_BASE", &origin.replacen("http://", "ws://", 1));
    assert_eq!(prepared["http"]["url"], expected_http_url);
    assert_eq!(prepared["webSocket"]["url"], expected_ws_url);
    let secure =
        openai_responses::prepare_request("https://responses.test/v1", Some(OPENAI_KEY), &caller)
            .unwrap();
    assert_eq!(
        secure["webSocket"]["url"],
        "wss://responses.test/v1/responses?mode=test"
    );
    assert!(body_subset_matches(
        &case["expected"]["http"]["headersSubset"],
        &prepared["http"]["headers"]
    ));
    assert!(body_subset_matches(
        &case["expected"]["http"]["bodySubset"],
        &prepared["http"]["body"]
    ));
    assert!(body_subset_matches(
        &case["expected"]["webSocket"]["headersSubset"],
        &prepared["webSocket"]["headers"]
    ));
    for absent in case["expected"]["webSocket"]["absentHeaders"]
        .as_array()
        .unwrap()
    {
        let absent = absent.as_str().unwrap();
        assert!(
            prepared["webSocket"]["headers"]
                .as_object()
                .unwrap()
                .keys()
                .all(|name| !name.eq_ignore_ascii_case(absent)),
            "prepared WebSocket unexpectedly includes {absent}"
        );
    }
    assert_eq!(
        prepared["webSocket"]["rotateAfterMs"],
        case["expected"]["webSocket"]["rotateAfterMs"]
    );
    let websocket_message: Value =
        serde_json::from_str(prepared["webSocket"]["message"].as_str().unwrap()).unwrap();
    assert_eq!(
        websocket_message,
        ws_message_from_http_body(&prepared["http"]["body"])
    );
    assert!(prepared["http"]["body"].get("messages").is_none());
    assert!(websocket_message.get("messages").is_none());

    let result =
        openai_responses::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    check_finish_subset(&result, &case["expected"]["finishReason"]);
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1, "prepare-and-http request count");
    assert!(!extra, "prepare-and-http unexpectedly retried");
    check_responses_request(&requests[0], OPENAI_KEY);
    assert_eq!(requests[0].target, "/v1/responses?mode=test");
    assert_eq!(requests[0].body, prepared["http"]["body"]);
    assert!(requests[0].body.get("max_output_tokens").is_none());
    assert_eq!(requests[0].body["store"], false);
    assert!(requests[0].body["include"]
        .as_array()
        .unwrap()
        .contains(&json!("reasoning.encrypted_content")));
}

fn check_case_result(case: &Value, result: &Value) {
    let expected = &case["expected"];
    if let Some(text) = expected.get("text") {
        assert_eq!(result["text"], *text, "{} text", case["id"]);
    }
    if let Some(reason) = expected.get("finishReason") {
        check_finish_subset(result, reason);
    }
    if let Some(counts) = expected.get("eventCounts") {
        for (event_type, count) in counts.as_object().unwrap() {
            assert_eq!(
                result["events"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .filter(|event| event["type"].as_str() == Some(event_type.as_str()))
                    .count(),
                count.as_u64().unwrap() as usize,
                "{} event count for {event_type}",
                case["id"]
            );
        }
    }
    if expected.get("textEvents").is_some() {
        check_text_events(result, expected);
    }
    if let Some(subset) = expected.get("bodySubset") {
        assert!(
            body_subset_matches(subset, &result["requestBody"]),
            "body subset"
        );
    }
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_parser_cases_cover_messages_reasoning_and_incomplete_calls() {
    let fixture = fixture();
    for id in [
        "include",
        "sequential-output-messages",
        "implicit-message-boundaries",
        "stateless-reasoning-input",
        "incomplete-function-output",
        "simple-terminal-text",
    ] {
        let case = case_by_id(&fixture, id);
        let caller = caller_for(&fixture, case);
        let (base, server) = serve_http("/v1", vec![response_bytes(case, &fixture)]);
        let mut result =
            openai_responses::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10))
                .await
                .unwrap();
        let (requests, extra) = server.join().unwrap();
        assert_eq!(requests.len(), 1, "{id} request count");
        assert!(!extra, "{id} unexpected retry");
        check_responses_request(&requests[0], OPENAI_KEY);
        if let Some(subset) = case["expected"].get("bodySubset") {
            assert!(
                body_subset_matches(subset, &requests[0].body),
                "{id} request body subset"
            );
        }
        assert!(
            requests[0].body.get("messages").is_none(),
            "{id} input has no messages field"
        );
        assert!(
            requests[0].body.get("max_output_tokens").is_none(),
            "{id} request without generation.maxTokens has no output limit"
        );
        assert_eq!(requests[0].body["store"], false, "{id} stateless request");
        assert!(
            requests[0].body["include"]
                .as_array()
                .unwrap()
                .contains(&json!("reasoning.encrypted_content")),
            "{id} reasoning include"
        );
        if id == "simple-terminal-text" {
            assert_eq!(
                requests[0].body["input"],
                json!([{
                    "type":"message",
                    "role":"user",
                    "content":[{"type":"input_text", "text":"Say hello."}]
                }])
            );
        }
        result["requestBody"] = requests[0].body.clone();
        check_case_result(case, &result);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_fragmented_function_input_replays_actual_assembled_message() {
    let fixture = fixture();
    let case = case_by_id(&fixture, "fragmented-function-input");
    let caller = caller_for(&fixture, case);
    let response = response_bytes(case, &fixture);
    let terminal = sse(&fixture["responses"]["terminal"]["frames"]
        .as_array()
        .unwrap()
        .clone());
    let (base, server) = serve_http("/v1", vec![response, terminal]);
    let first =
        openai_responses::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    let mut expected_events = case["expected"]["events"].clone();
    replace_usage_refs(&mut expected_events, &case["expected"]["usage"]);
    assert_eq!(first["events"], expected_events, "fragmented parser events");
    assert_eq!(
        first["usage"], case["expected"]["usage"],
        "fragmented usage"
    );
    let assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    let model = caller["model"].clone();
    let replay_caller = json!({
        "model":model,
        "messages":[assembled["message"].clone()]
    });
    let replay = openai_responses::generate(
        &base,
        Some(OPENAI_KEY),
        &replay_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 2, "fragmented replay request count");
    assert!(!extra, "fragmented replay unexpected request");
    for request in &requests {
        check_responses_request(request, OPENAI_KEY);
        assert!(
            request.body.get("messages").is_none(),
            "wire request uses input only"
        );
    }
    assert_eq!(requests[0].body["max_output_tokens"], 20);
    assert_eq!(requests[0].body["max_output_tokens"], 20);
    assert_eq!(
        requests[1].body["input"], case["expected"]["replay"]["input"],
        "replay must send the actual assembled assistant message"
    );
    assert_eq!(replay["finishReason"]["normalized"], "stop");
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_shared_raw_event_policy_preserves_frames_and_order() {
    let fixture = fixture();
    let case = case_by_id(&fixture, "shared-raw-events");
    let caller = caller_for(&fixture, case);
    let frames = case["response"]["frames"].as_array().unwrap().clone();

    let (base, server) = serve_http("/v1", vec![anthropic_sse(&frames)]);
    let plain =
        anthropic_messages::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_anthropic_request(&requests[0], OPENAI_KEY);
    assert_eq!(plain["text"], case["expected"]["text"]);
    assert!(plain["events"]
        .as_array()
        .unwrap()
        .iter()
        .all(|event| event["type"] != "raw"));

    let mut raw_caller = caller.clone();
    raw_caller["includeRaw"] = json!(true);
    let (base, server) = serve_http("/v1", vec![anthropic_sse(&frames)]);
    let with_raw = anthropic_messages::generate(
        &base,
        Some(OPENAI_KEY),
        &raw_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_anthropic_request(&requests[0], OPENAI_KEY);
    assert_eq!(with_raw, plain, "generate ignores includeRaw");

    let (base, server) = serve_http("/v1", vec![anthropic_sse(&frames)]);
    let mut raw_stream = Vec::new();
    anthropic_messages::stream(
        &base,
        Some(OPENAI_KEY),
        &raw_caller,
        Duration::from_secs(10),
        |event| {
            raw_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_anthropic_request(&requests[0], OPENAI_KEY);
    assert_eq!(
        json!(raw_stream.iter().map(raw_event_order).collect::<Vec<_>>()),
        case["expected"]["order"]
    );
    assert_eq!(
        raw_stream
            .iter()
            .filter(|event| event["type"] == "raw")
            .map(|event| event["data"].clone())
            .collect::<Vec<_>>(),
        frames,
        "raw stream preserves every input frame"
    );

    let (base, server) = serve_http("/v1", vec![anthropic_sse(&frames)]);
    let mut plain_stream = Vec::new();
    anthropic_messages::stream(
        &base,
        Some(OPENAI_KEY),
        &caller,
        Duration::from_secs(10),
        |event| {
            plain_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_anthropic_request(&requests[0], OPENAI_KEY);
    let filtered_raw = raw_stream
        .iter()
        .filter(|event| event["type"] != "raw")
        .cloned()
        .collect::<Vec<_>>();
    assert_eq!(
        plain_stream, filtered_raw,
        "plain stream is raw stream without raw events"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_native_raw_events_preserve_frames_and_generate_result() {
    let fixture = fixture();
    let case = case_by_id(&fixture, "simple-terminal-text");
    let frames = response_frames(case, &fixture);
    let caller = caller_for(&fixture, case);
    let mut raw_caller = caller.clone();
    raw_caller["includeRaw"] = json!(true);

    let (base, server) = serve_http("/v1", vec![sse(&frames)]);
    let plain =
        openai_responses::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert!(plain["events"]
        .as_array()
        .unwrap()
        .iter()
        .all(|event| event["type"] != "raw"));

    let (base, server) = serve_http("/v1", vec![sse(&frames)]);
    let with_raw = openai_responses::generate(
        &base,
        Some(OPENAI_KEY),
        &raw_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert_eq!(with_raw, plain, "generate ignores includeRaw");

    let (base, server) = serve_http("/v1", vec![sse(&frames)]);
    let mut raw_stream = Vec::new();
    openai_responses::stream(
        &base,
        Some(OPENAI_KEY),
        &raw_caller,
        Duration::from_secs(10),
        |event| {
            raw_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert_eq!(
        raw_stream.iter().map(raw_event_order).collect::<Vec<_>>(),
        vec![
            "raw:response.output_item.added".to_owned(),
            "raw:response.output_text.delta".to_owned(),
            "step-start".to_owned(),
            "text-start".to_owned(),
            "text-delta".to_owned(),
            "raw:response.output_item.done".to_owned(),
            "text-end".to_owned(),
            "raw:response.completed".to_owned(),
            "step-finish".to_owned(),
            "finish".to_owned(),
        ]
    );
    assert_eq!(
        raw_stream
            .iter()
            .filter(|event| event["type"] == "raw")
            .map(|event| event["data"].clone())
            .collect::<Vec<_>>(),
        frames,
        "raw stream preserves every frame in arrival order"
    );

    let (base, server) = serve_http("/v1", vec![sse(&frames)]);
    let mut plain_stream = Vec::new();
    openai_responses::stream(
        &base,
        Some(OPENAI_KEY),
        &caller,
        Duration::from_secs(10),
        |event| {
            plain_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert!(plain_stream.iter().all(|event| event["type"] != "raw"));
    let filtered_raw = raw_stream
        .iter()
        .filter(|event| event["type"] != "raw")
        .cloned()
        .collect::<Vec<_>>();
    assert_eq!(
        plain_stream, filtered_raw,
        "plain stream equals raw stream without raw events"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_stream_limits_fail_safely_and_next_request_recovers() {
    let fixture = fixture();
    let caller = caller_for(&fixture, case_by_id(&fixture, "simple-terminal-text"));
    let synthetic_key = "RESPONSES_LIMIT_SYNTHETIC_KEY";
    let recovery = sse(&[
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_recovery"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_recovery", "delta":"Recovered"}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_recovery"}}),
        json!({"type":"response.completed", "response":{}}),
    ]);
    let oversized_event = sse(&[
        json!({"type":"future_event", "detail":format!("EVENT_LIMIT_CANARY{}", "x".repeat(65_600))}),
    ]);
    let oversized_body = sse(&vec![
        json!({"type":"future_event", "detail":format!("BODY_LIMIT_CANARY{}", "x".repeat(1_100))});
        1_100
    ]);
    assert!(oversized_body.len() > 1_048_576);
    let oversized_text = sse(&[
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_text"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_text", "delta":format!("TEXT_LIMIT_CANARY{}", "a".repeat(40_000))}),
        json!({"type":"response.output_text.delta", "item_id":"msg_text", "delta":format!("TEXT_LIMIT_CANARY{}", "b".repeat(40_000))}),
        json!({"type":"response.completed", "response":{}}),
    ]);
    let mut no_lf = b"data: ".to_vec();
    no_lf.extend_from_slice(
        serde_json::to_string(&json!({
            "type":"future_event",
            "detail":format!("NO_LF_LIMIT_CANARY{}", "x".repeat(65_600))
        }))
        .unwrap()
        .as_bytes(),
    );
    assert!(no_lf.len() > 65_536);

    for (name, marker, invalid) in [
        ("event", "EVENT_LIMIT_CANARY", oversized_event),
        ("body", "BODY_LIMIT_CANARY", oversized_body),
        ("text", "TEXT_LIMIT_CANARY", oversized_text),
        ("missing-lf", "NO_LF_LIMIT_CANARY", no_lf),
    ] {
        let (base, server) = serve_http("/v1", vec![invalid, recovery.clone()]);
        let error = openai_responses::generate(
            &base,
            Some(synthetic_key),
            &caller,
            Duration::from_secs(10),
        )
        .await
        .unwrap_err();
        if name == "missing-lf" {
            assert_eq!(error.code, "LIMIT_EXCEEDED");
        }
        let exposed = format!(
            "{} {} {} {:?} {:?} {:?}",
            error.code, error.message, error, error.reason, error.safe_body, error.status
        );
        assert!(
            !exposed.contains(synthetic_key),
            "{name} error exposed synthetic key"
        );
        assert!(
            !exposed.contains(marker),
            "{name} error exposed provider response marker"
        );
        let next = openai_responses::generate(
            &base,
            Some(synthetic_key),
            &caller,
            Duration::from_secs(10),
        )
        .await
        .unwrap();
        assert_eq!(next["text"], "Recovered", "{name} limit recovery");
        let (requests, extra) = server.join().unwrap();
        assert_eq!(requests.len(), 2, "{name} request count");
        assert!(!extra, "{name} unexpected retry");
        for request in &requests {
            check_responses_request(request, synthetic_key);
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_accepts_terminal_at_eof_without_lf_and_rejects_missing_terminal() {
    let fixture = fixture();
    let caller = caller_for(&fixture, case_by_id(&fixture, "simple-terminal-text"));
    let mut complete_without_lf = sse(&[
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_eof"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_eof", "delta":"EOF completed"}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_eof"}}),
    ]);
    complete_without_lf.extend_from_slice(b"data: ");
    complete_without_lf.extend_from_slice(
        serde_json::to_string(&json!({"type":"response.completed", "response":{}}))
            .unwrap()
            .as_bytes(),
    );
    let (base, server) = serve_http("/v1", vec![complete_without_lf]);
    let result =
        openai_responses::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "EOF completed");
    assert_eq!(result["finishReason"]["normalized"], "stop");
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);

    let missing_terminal = sse(&[
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_open"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_open", "delta":"unfinished"}),
    ]);
    let (base, server) = serve_http("/v1", vec![missing_terminal]);
    let result =
        openai_responses::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10)).await;
    let error = result.unwrap_err();
    assert_eq!(error.code, "PROVIDER_PROTOCOL");
    assert_eq!(error.reason, "InvalidProviderOutput");
    assert_eq!(error.classification.as_deref(), Some("incomplete-stream"));
    assert_eq!(error.message, "The provider response ended unexpectedly.");
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
}

struct AsyncWsCapture {
    target: String,
    headers: Vec<(String, String)>,
    message: Value,
    closed: bool,
}

async fn serve_async_websocket(
    frames: Vec<Value>,
    hold_open: bool,
) -> (String, tokio::task::JoinHandle<AsyncWsCapture>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let join = tokio::spawn(async move {
        let (stream, _) = listener.accept().await.unwrap();
        let handshake_headers = Arc::new(Mutex::new(Vec::new()));
        let handshake_target = Arc::new(Mutex::new(String::new()));
        let captured = handshake_headers.clone();
        let captured_target = handshake_target.clone();
        let mut socket = accept_hdr_async(stream, move |request: &Request, response: Response| {
            *captured_target.lock().unwrap() = request.uri().path_and_query().unwrap().to_string();
            *captured.lock().unwrap() = request
                .headers()
                .iter()
                .map(|(name, value)| {
                    (
                        name.as_str().to_ascii_lowercase(),
                        value.to_str().unwrap().to_owned(),
                    )
                })
                .collect();
            Ok(response)
        })
        .await
        .unwrap();
        let message = match socket.next().await.unwrap().unwrap() {
            Message::Text(message) => serde_json::from_str(message.as_str()).unwrap(),
            _ => panic!("expected a JSON WebSocket request"),
        };
        for frame in frames {
            socket
                .send(Message::Text(serde_json::to_string(&frame).unwrap().into()))
                .await
                .unwrap();
        }
        let closed = if hold_open {
            matches!(
                tokio::time::timeout(Duration::from_secs(3), socket.next()).await,
                Ok(Some(Ok(Message::Close(_)))) | Ok(None)
            )
        } else {
            false
        };
        let target = handshake_target.lock().unwrap().clone();
        let headers = handshake_headers.lock().unwrap().clone();
        AsyncWsCapture {
            target,
            headers,
            message,
            closed,
        }
    });
    (format!("http://{address}/v1"), join)
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_xai_websocket_request_uses_public_prepared_shape() {
    let fixture = fixture();
    let case = case_by_id(&fixture, "xai-websocket-request");
    let caller = caller_for(&fixture, case);
    let (base, server) = serve_async_websocket(
        case["response"]["frames"].as_array().unwrap().clone(),
        false,
    )
    .await;
    let prepared = openai_responses::prepare_request(&base, Some(OPENAI_KEY), &caller).unwrap();
    let expected = &case["expected"]["webSocket"];
    let actual_url = prepared["webSocket"]["url"].as_str().unwrap();
    assert!(actual_url.starts_with("ws://"));
    assert_eq!(
        prepared["webSocket"]["rotateAfterMs"],
        expected["rotateAfterMs"]
    );
    assert!(body_subset_matches(
        &expected["headersSubset"],
        &prepared["webSocket"]["headers"]
    ));
    for absent in expected["absentHeaders"].as_array().unwrap() {
        assert!(prepared["webSocket"]["headers"]
            .as_object()
            .unwrap()
            .keys()
            .all(|key| { !key.eq_ignore_ascii_case(absent.as_str().unwrap()) }));
    }
    let result =
        openai_responses::generate(&base, Some(OPENAI_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    check_finish_subset(&result, &case["expected"]["finishReason"]);
    let capture = server.await.unwrap();
    assert!(capture.target.starts_with("/v1/responses"));
    assert!(body_subset_matches(
        &expected["headersSubset"],
        &Value::Object(
            capture
                .headers
                .iter()
                .map(|(name, value)| (name.clone(), Value::String(value.clone())))
                .collect()
        )
    ));
    assert!(body_subset_matches(
        &expected["messageSubset"],
        &capture.message
    ));
}

#[tokio::test(flavor = "current_thread")]
async fn openai_responses_partial_websocket_stream_closes_after_consumer_break() {
    let fixture = fixture();
    let case = case_by_id(&fixture, "direct-websocket-partial-consumption");
    let mut caller = caller_for(&fixture, case);
    caller["transport"] = json!("websocket");
    let (base, server) = serve_async_websocket(
        case["response"]["framesBeforeHold"]
            .as_array()
            .unwrap()
            .clone(),
        true,
    )
    .await;
    let mut callback_events = Vec::new();
    let result = openai_responses::stream(
        &base,
        Some(OPENAI_KEY),
        &caller,
        Duration::from_secs(10),
        |event| {
            callback_events.push(event.clone());
            if callback_events.len() == 1 {
                ControlFlow::Break(())
            } else {
                ControlFlow::Continue(())
            }
        },
    )
    .await;
    assert!(
        result.is_ok(),
        "a consumer break completes the stream successfully"
    );
    assert_eq!(
        callback_events,
        case["expected"]["callbackEvents"]
            .as_array()
            .unwrap()
            .clone()
    );
    let capture = server.await.unwrap();
    assert!(
        capture.closed,
        "peer observes close before it sends a terminal response"
    );
}
