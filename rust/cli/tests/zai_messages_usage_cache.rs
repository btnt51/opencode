use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

const API_KEY: &str = "zai-messages-usage-synthetic-key";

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

fn response_body(start: Value, terminal: Value) -> Vec<u8> {
    let frames = [
        json!({"type":"ping"}),
        json!({"type":"message_start","message":{"usage":start}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"OK"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":terminal}),
        json!({"type":"message_stop"}),
    ];
    let mut body = Vec::new();
    for frame in frames {
        if let Some(kind) = frame.get("type").and_then(Value::as_str) {
            body.extend_from_slice(format!("event:{kind}\n").as_bytes());
        }
        body.extend_from_slice(b"data:");
        body.extend_from_slice(serde_json::to_string(&frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
}

fn serve_two(
    first_body: Vec<u8>,
    second_body: Vec<u8>,
) -> (String, thread::JoinHandle<(Vec<CapturedRequest>, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let mut requests = Vec::new();
        for body in [first_body, second_body] {
            let deadline = Instant::now() + Duration::from_secs(12);
            let (mut stream, _) = loop {
                match listener.accept() {
                    Ok(accepted) => break accepted,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        assert!(Instant::now() < deadline, "expected request did not arrive");
                        thread::sleep(Duration::from_millis(5));
                    }
                    Err(error) => panic!("loopback accept failed: {error}"),
                }
            };
            requests.push(read_request(&mut stream));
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
                Err(error) => panic!("loopback accept failed during request-count check: {error}"),
            }
        }
        (requests, extra)
    });
    (format!("http://{address}/api/anthropic/v1"), join)
}

fn check_request(request: &CapturedRequest) {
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

fn expected_usage(
    input: u64,
    non_cached: u64,
    cached: u64,
    cache_write: u64,
    output: u64,
    total: u64,
    provider_metadata: Value,
) -> Value {
    json!({
        "inputTokens":input,
        "nonCachedInputTokens":non_cached,
        "cacheReadInputTokens":cached,
        "cacheWriteInputTokens":cache_write,
        "outputTokens":output,
        "totalTokens":total,
        "providerMetadata":provider_metadata
    })
}

fn check_usage(actual: &Value, expected: &Value, source: &str) {
    for key in [
        "inputTokens",
        "nonCachedInputTokens",
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "outputTokens",
        "totalTokens",
    ] {
        assert_eq!(actual[key], expected[key], "{source} {key}");
    }
    assert_eq!(
        actual["providerMetadata"], expected["providerMetadata"],
        "{source} full providerMetadata"
    );
    assert!(
        actual.get("reasoningTokens").is_none(),
        "{source} reasoningTokens"
    );
    assert!(actual.get("cost").is_none(), "{source} cost");
}

fn check_all_usage_sources(result: &Value, expected: &Value, case_name: &str) {
    check_usage(
        &result["usage"],
        expected,
        &format!("{case_name} generate usage"),
    );
    let events = result["events"].as_array().unwrap();
    let assembled = openai_chat::from_events(events).unwrap();
    check_usage(
        &assembled["usage"],
        expected,
        &format!("{case_name} from_events usage"),
    );
    for event_type in ["step-finish", "finish"] {
        let matching: Vec<&Value> = events
            .iter()
            .filter(|event| event["type"] == event_type)
            .collect();
        assert_eq!(matching.len(), 1, "{case_name} {event_type} count");
        check_usage(
            &matching[0]["usage"],
            expected,
            &format!("{case_name} {event_type} usage"),
        );
    }
}

fn expected_body(has_cache_markers: bool) -> Value {
    let marker = json!({"type":"ephemeral"});
    let first_system = if has_cache_markers {
        json!({"type":"text","text":"First","cache_control":{"type":"ephemeral"}})
    } else {
        json!({"type":"text","text":"First"})
    };
    let last_system = if has_cache_markers {
        json!({"type":"text","text":"Last","cache_control":marker.clone()})
    } else {
        json!({"type":"text","text":"Last"})
    };
    let user_text = if has_cache_markers {
        json!({"type":"text","text":"Hello","cache_control":marker.clone()})
    } else {
        json!({"type":"text","text":"Hello"})
    };
    let first_tool = json!({
        "name":"first",
        "description":"First tool",
        "input_schema":{"type":"object"}
    });
    let last_tool = if has_cache_markers {
        json!({
            "name":"last",
            "description":"Last tool",
            "input_schema":{"type":"object"},
            "cache_control":{"type":"ephemeral"}
        })
    } else {
        json!({
            "name":"last",
            "description":"Last tool",
            "input_schema":{"type":"object"}
        })
    };
    json!({
        "model":"glm-5.3",
        "system":[first_system,last_system],
        "messages":[{"role":"user","content":[user_text]}],
        "tools":[first_tool,last_tool],
        "stream":true,
        "max_tokens":20
    })
}

#[tokio::test(flavor = "current_thread")]
async fn zai_messages_cache_markers_and_usage_merge_follow_terminal_values() {
    let caller = json!({
        "model":{"id":"glm-5.3","provider":"zai-coding-plan","route":{"id":"zai-coding-messages"}},
        "system":[{"type":"text","text":"First"},{"type":"text","text":"Last"}],
        "prompt":"Hello",
        "generation":{"maxTokens":20},
        "tools":[
            {"type":"function","function":{"name":"first","description":"First tool","parameters":{"type":"object"}}},
            {"type":"function","function":{"name":"last","description":"Last tool","parameters":{"type":"object"}}}
        ]
    });
    let first_start = json!({
        "input_tokens":5,
        "cache_read_input_tokens":2,
        "cache_creation_input_tokens":3,
        "output_tokens":0
    });
    let first_terminal = json!({"output_tokens":4});
    let second_start = json!({"input_tokens":20,"output_tokens":0});
    let second_terminal = json!({
        "input_tokens":7,
        "cache_read_input_tokens":0,
        "cache_creation_input_tokens":0,
        "output_tokens":2
    });
    let (base, server) = serve_two(
        response_body(first_start, first_terminal),
        response_body(second_start, second_terminal),
    );

    let first =
        anthropic_messages::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(first["text"], "OK");
    assert_eq!(first["finishReason"]["normalized"], "stop");
    assert_eq!(first["finishReason"]["raw"], "end_turn");
    let first_provider_metadata = json!({
        "zai":{
            "input_tokens":5,
            "cache_read_input_tokens":2,
            "cache_creation_input_tokens":3,
            "output_tokens":4
        }
    });
    let first_usage = expected_usage(10, 5, 2, 3, 4, 14, first_provider_metadata);
    check_all_usage_sources(&first, &first_usage, "cache enabled");

    let mut second_caller = caller.clone();
    second_caller["cache"] = json!("none");
    let second = anthropic_messages::generate(
        &base,
        Some(API_KEY),
        &second_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(second["text"], "OK");
    assert_eq!(second["finishReason"]["normalized"], "stop");
    assert_eq!(second["finishReason"]["raw"], "end_turn");
    let second_provider_metadata = json!({
        "zai":{
            "input_tokens":7,
            "output_tokens":2,
            "cache_read_input_tokens":0,
            "cache_creation_input_tokens":0
        }
    });
    let second_usage = expected_usage(7, 7, 0, 0, 2, 9, second_provider_metadata);
    check_all_usage_sources(&second, &second_usage, "cache none");

    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 2, "exactly two POSTs expected");
    assert!(!extra, "unexpected extra POST");
    for request in &requests {
        check_request(request);
    }
    assert_eq!(
        requests[0].body,
        expected_body(true),
        "cache enabled full wire body"
    );
    assert_eq!(
        requests[1].body,
        expected_body(false),
        "cache none full wire body"
    );
}
