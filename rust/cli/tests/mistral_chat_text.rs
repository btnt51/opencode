use serde_json::{json, Value};
use std::io;
use std::ops::ControlFlow;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn mock(
    status: u16,
    headers: Vec<(String, String)>,
    body: Vec<u8>,
) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let mut response_headers = format!(
            "HTTP/1.1 {status} OK\r\nContent-Length: {}\r\nConnection: close\r\n",
            body.len()
        );
        for (name, value) in headers {
            response_headers.push_str(&format!("{name}: {value}\r\n"));
        }
        response_headers.push_str("\r\n");
        stream.write_all(response_headers.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
        stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}/v1"), task)
}

async fn read_request(stream: &mut TcpStream) -> io::Result<Request> {
    let mut bytes = Vec::new();
    let mut chunk = [0_u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let head = std::str::from_utf8(&bytes[..position])
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
            let content_length = head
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
    let head = std::str::from_utf8(&bytes[..header_end - 4])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    let mut lines = head.lines();
    let mut request_line = lines.next().unwrap_or_default().split_whitespace();
    let method = request_line.next().unwrap_or_default().to_owned();
    let target = request_line.next().unwrap_or_default().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(Request {
        method,
        target,
        headers,
        body,
    })
}

fn sse(frames: &[Value], done: bool) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
        body.extend_from_slice(b"\n\n");
    }
    if done {
        body.extend_from_slice(b"data: [DONE]\n\n");
    }
    body
}

fn assert_subset(actual: &Value, expected: &Value, path: &str) {
    match expected {
        Value::Object(expected_object) => {
            let actual_object = actual
                .as_object()
                .unwrap_or_else(|| panic!("{path} is not an object"));
            for (key, value) in expected_object {
                assert_subset(&actual_object[key], value, &format!("{path}.{key}"));
            }
        }
        Value::Array(expected_array) => {
            let actual_array = actual
                .as_array()
                .unwrap_or_else(|| panic!("{path} is not an array"));
            assert_eq!(actual_array.len(), expected_array.len(), "{path} length");
            for (index, (actual, expected)) in actual_array.iter().zip(expected_array).enumerate() {
                assert_subset(actual, expected, &format!("{path}[{index}]"));
            }
        }
        _ => assert_eq!(actual, expected, "{path}"),
    }
}

fn case_response_body(case: &Value) -> Vec<u8> {
    let frames = case["response"]["frames"].as_array().unwrap();
    sse(frames, true)
}

async fn call_case(case: &Value) -> (Result<Value, opencode_rust::openai_chat::Error>, Request) {
    let response_body = case_response_body(case);
    let headers = case["response"]["headers"]
        .as_object()
        .unwrap()
        .iter()
        .map(|(name, value)| (name.clone(), value.as_str().unwrap().to_owned()))
        .collect();
    let (base_url, server) = mock(
        case["response"]["status"].as_u64().unwrap() as u16,
        headers,
        response_body,
    )
    .await;
    let key = (case["id"] == "9-settings").then_some("secret");
    let result = opencode_rust::mistral_chat::generate(
        &base_url,
        key,
        &case["caller"],
        Duration::from_secs(5),
    )
    .await;
    let (request, extra) = server.await.unwrap();
    assert!(!extra, "unexpected extra request in {}", case["id"]);
    (result, request)
}

fn assert_expected_error(error: &opencode_rust::openai_chat::Error, expected: &Value) {
    if let Some(tag) = expected.get("tag").and_then(Value::as_str) {
        assert_eq!(error.reason, tag);
    }
    if let Some(message) = expected.get("message").and_then(Value::as_str) {
        assert_eq!(error.message, message);
    }
    if let Some(contains) = expected.get("contains").and_then(Value::as_str) {
        assert!(
            error.message.contains(contains),
            "error message category mismatch"
        );
    }
    if let Some(status) = expected.get("status").and_then(Value::as_u64) {
        assert_eq!(error.status, Some(status as u16));
    }
    assert!(!error.message.contains("failure"));
    assert!(!error.message.contains("diagnostics"));
    assert!(!error.message.contains("trace"));
    if let Some(safe_body) = error.safe_body.as_ref() {
        let exposed = serde_json::to_string(safe_body).unwrap();
        assert!(!exposed.contains("failure"));
        assert!(!exposed.contains("diagnostics"));
        assert!(!exposed.contains("trace"));
    }
}

fn assert_result_subset(result: &Value, expected: &Value, case_name: &str) {
    let mut remaining = expected.clone();
    if let Some(reasoning) = expected.get("reasoning") {
        let assembled =
            opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        assert_eq!(
            assembled["reasoning"],
            reasoning.clone(),
            "{case_name} reasoning"
        );
        remaining.as_object_mut().unwrap().remove("reasoning");
    }
    if let Some(expected_calls) = expected.get("toolCalls").and_then(Value::as_array) {
        let assembled =
            opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        let calls = assembled["message"]["content"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|part| part["type"] == "tool-call")
            .map(|part| json!({"name":part["name"],"input":part["input"]}))
            .collect::<Vec<_>>();
        assert_eq!(
            calls.len(),
            expected_calls.len(),
            "{case_name} normalized tool-call count"
        );
        for (index, (actual, expected)) in calls.iter().zip(expected_calls).enumerate() {
            assert_subset(actual, expected, &format!("{case_name}.toolCalls[{index}]"));
        }
        let event_calls = result["events"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|event| event["type"] == "tool-call")
            .collect::<Vec<_>>();
        assert_eq!(
            event_calls.len(),
            expected_calls.len(),
            "{case_name} tool-call events"
        );
        remaining.as_object_mut().unwrap().remove("toolCalls");
    }
    assert_subset(result, &remaining, &format!("{case_name}.result"));
}

fn assert_request(case: &Value, request: &Request) {
    let expected = &case["expected"];
    assert_eq!(request.method, "POST", "{}", case["id"]);
    let path = expected["path"].as_str().unwrap_or("/v1/chat/completions");
    assert_eq!(request.target, path, "{}", case["id"]);
    if let Some(subset) = expected.get("request_subset") {
        assert_subset(&request.body, subset, &format!("{}.request", case["id"]));
    }
    if let Some(absent) = expected.get("request_absent").and_then(Value::as_array) {
        for field in absent {
            assert!(
                request.body.get(field.as_str().unwrap()).is_none(),
                "{} missing {}",
                case["id"],
                field
            );
        }
    }
    if let Some(expected_headers) = expected.get("headers").and_then(Value::as_object) {
        for (name, value) in expected_headers {
            let actual = request
                .headers
                .iter()
                .filter(|(header, _)| header.eq_ignore_ascii_case(name))
                .map(|(_, value)| value.as_str())
                .collect::<Vec<_>>();
            assert_eq!(
                actual,
                [value.as_str().unwrap()],
                "{} header {name}",
                case["id"]
            );
            if name == "authorization" {
                assert_eq!(actual.len(), 1, "{} authorization count", case["id"]);
            }
        }
    }
}

fn assert_correlated_random_ids(request: &Request) {
    let messages = request.body["messages"].as_array().unwrap();
    let assistant = messages
        .iter()
        .find(|message| message["role"] == "assistant")
        .unwrap();
    let calls = assistant["tool_calls"].as_array().unwrap();
    assert_eq!(calls.len(), 2);
    let ids = calls
        .iter()
        .map(|call| call["id"].as_str().unwrap())
        .collect::<Vec<_>>();
    assert!(ids
        .iter()
        .all(|id| { id.len() == 9 && id.bytes().all(|byte| byte.is_ascii_alphanumeric()) }));
    assert_ne!(ids[0], ids[1]);
    let tool = messages
        .iter()
        .find(|message| message["role"] == "tool")
        .unwrap();
    assert_eq!(tool["tool_call_id"], ids[0]);
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_cases_cover_request_mapping_streams_tools_and_public_errors() {
    let cases: Value =
        serde_json::from_str(include_str!("fixtures/mistral-chat/cases.json")).unwrap();
    let cases = cases["cases"].as_array().unwrap();
    assert_eq!(cases.len(), 22);
    for case in cases {
        if case["expected"]["requests"] == 0 {
            let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
            let address = listener.local_addr().unwrap();
            let error = opencode_rust::mistral_chat::generate(
                &format!("http://{address}/v1"),
                None,
                &case["caller"],
                Duration::from_secs(3),
            )
            .await
            .unwrap_err();
            assert_expected_error(&error, &case["expected"]["error"]);
            assert!(
                tokio::time::timeout(Duration::from_millis(200), listener.accept())
                    .await
                    .is_err()
            );
            continue;
        }

        let (result, request) = call_case(case).await;
        assert_request(case, &request);
        match result {
            Ok(result) => {
                assert!(
                    case["expected"].get("error").is_none(),
                    "{} succeeded despite expected error",
                    case["id"]
                );
                if let Some(expected_result) = case["expected"].get("result_subset") {
                    assert_result_subset(&result, expected_result, case["id"].as_str().unwrap());
                }
                if let Some(absent) = case["expected"]
                    .get("event_absent")
                    .and_then(Value::as_array)
                {
                    let events = result["events"].as_array().unwrap();
                    for absent_type in absent {
                        assert!(
                            events
                                .iter()
                                .all(|event| event["type"] != absent_type.as_str().unwrap()),
                            "{} unexpected event {}",
                            case["id"],
                            absent_type
                        );
                    }
                }
                if let Some(expected_count) = case["expected"]["tool_call_count"].as_u64() {
                    let assembled = opencode_rust::openai_chat::from_events(
                        result["events"].as_array().unwrap(),
                    )
                    .unwrap();
                    assert_eq!(
                        assembled["message"]["content"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .filter(|part| part["type"] == "tool-call")
                            .count(),
                        expected_count as usize
                    );
                    assert_eq!(
                        result["events"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .filter(|event| event["type"] == "tool-call")
                            .count(),
                        expected_count as usize
                    );
                }
                if case["id"] == "1-lowering" {
                    assert_correlated_random_ids(&request);
                }
                if case["id"] == "2-dropped" || case["id"] == "7-empty" {
                    assert!(
                        request.body["messages"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .all(|message| message.get("reasoning_content").is_none()),
                        "{} retained unsigned or empty reasoning",
                        case["id"]
                    );
                }
                if case["id"] == "2-prefix" || case["id"] == "2-dropped" {
                    let messages = request.body["messages"].as_array().unwrap();
                    let assistant_prefixes = messages
                        .iter()
                        .enumerate()
                        .filter(|(_, message)| {
                            message["role"] == "assistant" && message["prefix"] == true
                        })
                        .map(|(index, _)| index)
                        .collect::<Vec<_>>();
                    let last_assistant = messages
                        .iter()
                        .rposition(|message| message["role"] == "assistant")
                        .unwrap();
                    assert_eq!(
                        assistant_prefixes,
                        [last_assistant],
                        "{} prefix location",
                        case["id"]
                    );
                }
                if case["id"] == "5-thinking" {
                    assert_thinking_replay(case, &result).await;
                }
            }
            Err(error) => {
                assert!(
                    case["expected"].get("error").is_some(),
                    "{} failed unexpectedly",
                    case["id"]
                );
                assert_expected_error(&error, &case["expected"]["error"]);
            }
        }
    }
}

async fn assert_thinking_replay(case: &Value, result: &Value) {
    let expected = &case["expected"];
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_subset(
        &assembled["message"]["content"],
        &expected["message_content"],
        "thinking message content",
    );
    assert_eq!(
        assembled["reasoning"],
        expected["result_subset"]["reasoning"]
    );
    let events = result["events"].as_array().unwrap();
    for event_type in ["reasoning-start", "reasoning-delta"] {
        for event in events.iter().filter(|event| event["type"] == event_type) {
            assert!(event.get("providerMetadata").is_none());
            assert!(event.get("metadata").is_none());
        }
    }
    let deltas = events
        .iter()
        .filter(|event| event["type"] == "reasoning-delta")
        .map(|event| event["text"].as_str().unwrap())
        .collect::<Vec<_>>();
    assert_eq!(deltas, ["Con", "sider"]);

    let replay_message = assembled["message"].clone();
    let mut caller = case["caller"].clone();
    caller.as_object_mut().unwrap().remove("prompt");
    caller["messages"] = json!([replay_message]);
    let frames = case["response"]["frames"].as_array().unwrap().clone();
    let body = sse(&frames, true);
    let response_headers = case["response"]["headers"].as_object().unwrap();
    let headers = response_headers
        .iter()
        .map(|(name, value)| (name.clone(), value.as_str().unwrap().to_owned()))
        .collect();
    let (base_url, server) = mock(200, headers, body).await;
    let replayed =
        opencode_rust::mistral_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_subset(
        &request.body["messages"],
        &expected["replay_messages"],
        "thinking replay request",
    );
    assert_eq!(replayed["text"], "Answer");
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_small_text_replays_usage_and_clean_eof_without_reserialization() {
    let fixture: Value = serde_json::from_str(include_str!(
        "fixtures/mistral-chat/streams-text-with-usage.json"
    ))
    .unwrap();
    let interaction = &fixture["interactions"][0];
    let expected_body: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let response_body = interaction["response"]["body"].as_str().unwrap();
    let content_type = interaction["response"]["headers"]["content-type"]
        .as_str()
        .unwrap();
    let caller = json!({
        "model":{"id":"mistral-small-latest","provider":"mistral"},
        "prompt":"Reply with exactly one word: hello",
        "generation":{"maxTokens":40,"temperature":0},
        "providerOptions":{"reasoningEffort":"none"}
    });
    let (base_url, server) = mock(
        200,
        vec![("content-type".into(), content_type.into())],
        response_body.as_bytes().to_vec(),
    )
    .await;
    let result =
        opencode_rust::mistral_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(request.body, expected_body);
    assert!(!extra);
    assert_eq!(result["text"], "Hi");
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert_eq!(result["usage"]["inputTokens"], 22);
    assert_eq!(result["usage"]["outputTokens"], 2);
    assert_eq!(result["usage"]["totalTokens"], 24);
    assert_eq!(result["usage"]["nonCachedInputTokens"], 22);
    assert_eq!(result["usage"]["cacheReadInputTokens"], 0);
    assert!(result["usage"].get("reasoningTokens").is_none());
    assert!(result["usage"].get("cacheWriteInputTokens").is_none());
    let raw_usage = response_body
        .lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .filter(|data| *data != "[DONE]")
        .filter_map(|data| serde_json::from_str::<Value>(data).ok())
        .filter_map(|frame| frame.get("usage").cloned())
        .last()
        .unwrap();
    assert_eq!(result["usage"]["providerMetadata"]["mistral"], raw_usage);

    let response_without_done = response_body
        .strip_suffix("data: [DONE]\n\n")
        .expect("recorded stream must have the exact DONE suffix");
    let (base_url, server) = mock(
        200,
        vec![("content-type".into(), content_type.into())],
        response_without_done.as_bytes().to_vec(),
    )
    .await;
    let repeated =
        opencode_rust::mistral_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (repeated_request, extra) = server.await.unwrap();
    assert_eq!(repeated_request.body, expected_body);
    assert!(!extra);
    assert_eq!(repeated, result);
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_raw_stream_is_opt_in_and_generate_ignores_raw_events() {
    let frame = json!({
        "choices":[{"index":0,"delta":{"content":"Raw answer"},"finish_reason":null}]
    });
    let finish = json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]});
    let frames = [frame.clone(), finish];
    let caller = json!({
        "model":{"id":"mistral-large-latest"},
        "prompt":"Hello",
        "includeRaw":true
    });
    let (base_url, server) = mock(
        200,
        vec![("content-type".into(), "text/event-stream".into())],
        sse(&frames, true),
    )
    .await;
    let mut events = Vec::new();
    opencode_rust::mistral_chat::stream(
        &base_url,
        None,
        &caller,
        Duration::from_secs(5),
        |event| {
            events.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert!(request.body.get("includeRaw").is_none());
    assert!(!extra);
    let raw_index = events
        .iter()
        .position(|event| event["type"] == "raw" && event["data"] == frame)
        .unwrap();
    let text_delta_index = events
        .iter()
        .position(|event| event["type"] == "text-delta")
        .unwrap();
    assert!(raw_index < text_delta_index);

    let (base_url, server) = mock(
        200,
        vec![("content-type".into(), "text/event-stream".into())],
        sse(&frames, true),
    )
    .await;
    let result =
        opencode_rust::mistral_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert!(request.body.get("includeRaw").is_none());
    assert!(!extra);
    assert_eq!(result["text"], "Raw answer");
    assert!(result["events"]
        .as_array()
        .unwrap()
        .iter()
        .all(|event| event["type"] != "raw"));
}

async fn overflow_then_recover(response_body: Vec<u8>, canary: &str, case_name: &str) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut first_stream, _) = listener.accept().await.unwrap();
        let first_request = read_request(&mut first_stream).await.unwrap();
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            response_body.len()
        );
        first_stream.write_all(headers.as_bytes()).await.unwrap();
        first_stream.write_all(&response_body).await.unwrap();
        first_stream.shutdown().await.unwrap();

        let (mut second_stream, _) = listener.accept().await.unwrap();
        let second_request = read_request(&mut second_stream).await.unwrap();
        let body = sse(
            &[
                json!({"choices":[{"index":0,"delta":{"content":"Recovered"},"finish_reason":null}]}),
                json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
            ],
            true,
        );
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        second_stream.write_all(headers.as_bytes()).await.unwrap();
        second_stream.write_all(&body).await.unwrap();
        second_stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (first_request, second_request, extra)
    });
    let caller = json!({
        "model":{"id":"mistral-large-latest"},
        "prompt":"Hello"
    });
    let url = format!("http://{address}/v1");
    let error = opencode_rust::mistral_chat::generate(&url, None, &caller, Duration::from_secs(10))
        .await
        .unwrap_err();
    assert_eq!(error.code, "LIMIT_EXCEEDED", "{case_name}");
    assert!(
        !error.message.contains(canary),
        "{case_name} raw body leaked"
    );
    if let Some(safe_body) = error.safe_body.as_ref() {
        assert!(
            !serde_json::to_string(safe_body).unwrap().contains(canary),
            "{case_name} safe body leaked"
        );
    }
    let recovered =
        opencode_rust::mistral_chat::generate(&url, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
    assert_eq!(recovered["text"], "Recovered", "{case_name}");
    let (first_request, second_request, extra) = server.await.unwrap();
    assert_eq!(first_request.method, "POST");
    assert_eq!(first_request.target, "/v1/chat/completions");
    assert_eq!(second_request.body, first_request.body);
    assert!(!extra, "{case_name} unexpected request");
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_event_body_and_text_limits_reject_safely_then_recover() {
    let event_canary = "MISTRAL_EVENT_LIMIT_CANARY";
    let event_body = sse(
        &[json!({
            "choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}],
            "padding":format!("{event_canary}{}", "x".repeat(65_600))
        })],
        true,
    );
    assert!(event_body.len() > 65_536);
    assert!(event_body.len() < 1_048_576);
    overflow_then_recover(event_body, event_canary, "event limit").await;

    let body_canary = "MISTRAL_BODY_LIMIT_CANARY";
    let mut frames = (0..19)
        .map(|index| json!({"choices":[],"padding":format!("{body_canary}{index}{}", "x".repeat(56_000))}))
        .collect::<Vec<_>>();
    frames.push(json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}));
    let oversized_body = sse(&frames, true);
    assert!(oversized_body.len() > 1_048_576);
    assert!(frames
        .iter()
        .all(|frame| serde_json::to_vec(frame).unwrap().len() < 65_536));
    overflow_then_recover(oversized_body, body_canary, "body limit").await;

    let text_canary = "MISTRAL_TEXT_LIMIT_CANARY";
    let first = format!("{text_canary}{}", "é".repeat(16_390));
    let second = format!("{text_canary}{}", "界".repeat(10_950));
    assert!(first.len() < 65_536);
    assert!(second.len() < 65_536);
    assert!(first.len() + second.len() > 65_536);
    let text_body = sse(
        &[
            json!({"choices":[{"index":0,"delta":{"content":first},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{"content":second},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ],
        true,
    );
    assert!(text_body.len() < 1_048_576);
    overflow_then_recover(text_body, text_canary, "text limit").await;
}
