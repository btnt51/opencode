use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

const META_API_KEY: &str = "meta-messages-tools-synthetic-key";
const ANTHROPIC_API_KEY: &str = "meta-tools-generic-anthropic-key";
const TOOL_ID: &str = "call_01a0eba40810714cbd0a8a84496badc7";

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

fn success_frames(text: &str) -> Vec<Value> {
    vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":1,"output_tokens":0}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":text}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}),
        json!({"type":"message_stop"}),
    ]
}

fn serve_one(base_path: &str, body: Vec<u8>) -> (String, thread::JoinHandle<CapturedRequest>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let join = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let request = read_request(&mut stream);
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(headers.as_bytes()).unwrap();
        stream.write_all(&body).unwrap();
        stream.shutdown(std::net::Shutdown::Both).unwrap();
        request
    });
    (format!("http://{address}{base_path}"), join)
}

fn serve_two(
    base_path: &str,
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
    (format!("http://{address}{base_path}"), join)
}

fn check_meta_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/messages");
    let auth: Vec<&str> = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect();
    assert_eq!(auth.len(), 1, "Meta Bearer header count");
    assert!(
        auth[0] == format!("Bearer {META_API_KEY}"),
        "Meta Bearer header value"
    );
    assert!(request.headers.iter().all(|(name, _)| name != "x-api-key"));
    assert!(request
        .headers
        .iter()
        .all(|(name, _)| name != "anthropic-version"));
}

fn fixture() -> Value {
    serde_json::from_str(include_str!(
        "fixtures/meta-messages/replays-encrypted-thinking-through-a-tool-loop.json"
    ))
    .unwrap()
}

fn recorded_body(interaction: &Value) -> Value {
    serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap()
}

fn recorded_response(interaction: &Value) -> Vec<u8> {
    interaction["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec()
}

fn frames(interaction: &Value) -> Vec<Value> {
    interaction["response"]["body"]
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

fn check_call(message: &Value, id: &str, name: &str, input: Value) {
    let content = message["content"].as_array().unwrap();
    let calls: Vec<&Value> = content
        .iter()
        .filter(|part| part["type"] == "tool-call")
        .collect();
    assert_eq!(calls.len(), 1, "completed tool call count");
    assert_eq!(calls[0]["id"], id);
    assert_eq!(calls[0]["name"], name);
    assert_eq!(calls[0]["input"], input);
}

fn expected_meta_usage(input: u64, output: u64, total: u64, reasoning: u64) -> Value {
    json!({
        "inputTokens":input,
        "nonCachedInputTokens":input,
        "cacheReadInputTokens":0,
        "cacheWriteInputTokens":0,
        "outputTokens":output,
        "totalTokens":total,
        "reasoningTokens":reasoning,
        "providerMetadata":{
            "meta":{
                "cache_creation_input_tokens":0,
                "cache_read_input_tokens":0,
                "input_tokens":input,
                "output_tokens":output,
                "output_tokens_details":{"thinking_tokens":reasoning}
            }
        }
    })
}

fn check_usage(actual: &Value, expected: &Value, source: &str) {
    for field in [
        "inputTokens",
        "nonCachedInputTokens",
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "outputTokens",
        "totalTokens",
        "reasoningTokens",
    ] {
        assert_eq!(actual[field], expected[field], "{source} {field}");
    }
    assert!(actual.get("cost").is_none(), "{source} cost must be absent");
    assert_eq!(
        actual["providerMetadata"], expected["providerMetadata"],
        "{source} complete providerMetadata"
    );
    assert!(
        actual["providerMetadata"].get("anthropic").is_none(),
        "{source} unexpected Anthropic metadata"
    );
}

fn check_usage_sources(result: &Value, expected: &Value, label: &str) {
    check_usage(&result["usage"], expected, &format!("{label} generate"));
    let events = result["events"].as_array().unwrap();
    let assembled = openai_chat::from_events(events).unwrap();
    check_usage(
        &assembled["usage"],
        expected,
        &format!("{label} from_events"),
    );
    for event_type in ["step-finish", "finish"] {
        let matching: Vec<&Value> = events
            .iter()
            .filter(|event| event["type"] == event_type)
            .collect();
        assert_eq!(matching.len(), 1, "{label} {event_type} count");
        check_usage(
            &matching[0]["usage"],
            expected,
            &format!("{label} {event_type}"),
        );
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_messages_replays_encrypted_reasoning_tool_loop() {
    let fixture = fixture();
    let interactions = fixture["interactions"].as_array().unwrap();
    assert_eq!(interactions.len(), 2, "fixture interaction count");
    let expected_bodies: Vec<Value> = interactions.iter().map(recorded_body).collect();
    let responses: Vec<Vec<u8>> = interactions.iter().map(recorded_response).collect();
    let first_body = &expected_bodies[0];
    let prompt = first_body["messages"][0]["content"][0]["text"]
        .as_str()
        .unwrap();
    let tool_schema = first_body["tools"][0]["input_schema"].clone();
    let caller = json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-messages"}},
        "prompt":prompt,
        "generation":{"maxTokens":1024},
        "providerOptions":{"effort":"low"},
        "toolChoice":"auto",
        "tools":[{
            "type":"function",
            "function":{"name":"lookup_weather","description":"Look up current weather","parameters":tool_schema}
        }]
    });
    let (base, server) = serve_two("/v1", responses[0].clone(), responses[1].clone());

    let first =
        anthropic_messages::generate(&base, Some(META_API_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(first["text"], "I'll look up the current weather in Paris.");
    assert_eq!(first["finishReason"]["normalized"], "tool-calls");
    assert_eq!(first["finishReason"]["raw"], "tool_use");
    let first_usage = expected_meta_usage(564, 97, 661, 29);
    check_usage_sources(&first, &first_usage, "first tool-loop response");
    let first_assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    check_call(
        &first_assembled["message"],
        TOOL_ID,
        "lookup_weather",
        json!({"city":"Paris"}),
    );
    let first_frames = frames(&interactions[0]);
    let expected_redacted = first_frames
        .iter()
        .find(|frame| {
            frame["type"] == "content_block_start"
                && frame["content_block"]["type"] == "redacted_thinking"
        })
        .unwrap()["content_block"]["data"]
        .clone();
    let reasoning_part = first_assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .find(|part| part["type"] == "reasoning")
        .unwrap();
    assert!(
        reasoning_part["providerMetadata"]["meta"]["redactedData"] == expected_redacted,
        "opaque redactedData did not round-trip"
    );
    assert!(!expected_redacted.as_str().unwrap().is_empty());

    let original_user = json!({"role":"user","content":prompt});
    let assistant = first_assembled["message"].clone();
    let tool_result = json!({
        "role":"tool",
        "content":[{
            "type":"tool-result",
            "id":TOOL_ID,
            "name":"lookup_weather",
            "result":{"type":"json","value":{"condition":"sunny"}}
        }]
    });
    let mut second_caller = caller.clone();
    second_caller["messages"] = json!([original_user, assistant, tool_result]);
    second_caller["toolChoice"] = json!("none");
    second_caller.as_object_mut().unwrap().remove("prompt");
    let second = anthropic_messages::generate(
        &base,
        Some(META_API_KEY),
        &second_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(second["text"], "It's sunny in Paris right now.");
    assert_eq!(second["finishReason"]["normalized"], "stop");
    assert_eq!(second["finishReason"]["raw"], "end_turn");
    let second_usage = expected_meta_usage(152, 55, 207, 38);
    check_usage_sources(&second, &second_usage, "second tool-loop response");
    let second_assembled = openai_chat::from_events(second["events"].as_array().unwrap()).unwrap();
    assert!(second_assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .all(|part| part["type"] != "tool-call"));

    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 2, "exactly two POSTs expected");
    assert!(!extra, "unexpected extra POST");
    for request in &requests {
        check_meta_request(request);
    }
    assert!(
        requests[0].body == expected_bodies[0],
        "first full request body mismatch"
    );
    assert!(
        requests[1].body == expected_bodies[1],
        "second full request body mismatch"
    );
}

fn video_part() -> Value {
    json!({
        "type":"file",
        "uri":"data:video/mp4;base64,AAECAw==",
        "mime":"video/mp4"
    })
}

#[tokio::test(flavor = "current_thread")]
async fn meta_messages_extracts_video_from_tool_results_but_anthropic_keeps_it_inside() {
    let meta_caller = json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-messages"}},
        "cache":"none",
        "messages":[
            {"role":"assistant","content":[
                {"type":"tool-call","id":"first","name":"read","input":{}},
                {"type":"tool-call","id":"second","name":"read","input":{}}
            ]},
            {"role":"tool","content":[
                {"type":"tool-result","id":"first","name":"read","result":{"type":"content","value":[video_part()]}}
            ]},
            {"role":"tool","content":[
                {"type":"tool-result","id":"second","name":"read","result":{"type":"content","value":[video_part()]}}
            ]},
            {"role":"assistant","content":[{"type":"text","text":"Observed."}]}
        ]
    });
    let (base, server) = serve_one("/v1", sse(&success_frames("OK")));
    let result = anthropic_messages::generate(
        &base,
        Some(META_API_KEY),
        &meta_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(result["text"], "OK");
    let request = server.join().unwrap();
    check_meta_request(&request);
    assert_eq!(request.body["messages"].as_array().unwrap().len(), 3);
    assert_eq!(
        request.body["messages"],
        json!([
            {"role":"assistant","content":[
                {"type":"tool_use","id":"first","name":"read","input":{}},
                {"type":"tool_use","id":"second","name":"read","input":{}}
            ]},
            {"role":"user","content":[
                {"type":"tool_result","tool_use_id":"first","content":[]},
                {"type":"tool_result","tool_use_id":"second","content":[]},
                {"type":"video","source":{"type":"base64","media_type":"video/mp4","data":"AAECAw=="}},
                {"type":"video","source":{"type":"base64","media_type":"video/mp4","data":"AAECAw=="}}
            ]},
            {"role":"assistant","content":[{"type":"text","text":"Observed."}]}
        ])
    );

    let mut anthropic_caller = meta_caller.clone();
    anthropic_caller["model"] = json!({
        "id":"claude-sonnet-4-5",
        "provider":"anthropic",
        "route":{"id":"anthropic-messages"}
    });
    let (base, server) = serve_one("/v1", sse(&success_frames("OK")));
    let generic = anthropic_messages::generate(
        &base,
        Some(ANTHROPIC_API_KEY),
        &anthropic_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(generic["text"], "OK");
    let request = server.join().unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/messages?beta=true");
    assert!(request
        .headers
        .iter()
        .all(|(name, _)| name != "authorization"));
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "x-api-key" && value == ANTHROPIC_API_KEY)
            .count(),
        1
    );
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "anthropic-version" && value == "2023-06-01")
            .count(),
        1
    );
    assert_eq!(request.body["messages"].as_array().unwrap().len(), 3);
    assert_eq!(
        request.body["messages"],
        json!([
            {"role":"assistant","content":[
                {"type":"tool_use","id":"first","name":"read","input":{}},
                {"type":"tool_use","id":"second","name":"read","input":{}}
            ]},
            {"role":"user","content":[
                {"type":"tool_result","tool_use_id":"first","content":[{"type":"video","source":{"type":"base64","media_type":"video/mp4","data":"AAECAw=="}}]},
                {"type":"tool_result","tool_use_id":"second","content":[{"type":"video","source":{"type":"base64","media_type":"video/mp4","data":"AAECAw=="}}]}
            ]},
            {"role":"assistant","content":[{"type":"text","text":"Observed."}]}
        ])
    );
}

fn meta_search_caller(native: Value) -> Value {
    json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-messages"}},
        "prompt":"Search",
        "generation":{"maxTokens":1024},
        "providerOptions":{"effort":"low"},
        "tools":[
            {"type":"function","function":{"name":"web_search","description":"Search","parameters":{"type":"object"}},"native":native},
            {"type":"function","function":{"name":"lookup","description":"Lookup","parameters":{"type":"object"}}}
        ]
    })
}

#[tokio::test(flavor = "current_thread")]
async fn meta_messages_maps_native_web_search_and_rejects_unsupported_options_before_connect() {
    let valid = meta_search_caller(json!({
        "meta":{"type":"web_search","user_location":{"type":"approximate","country":"US"}}
    }));
    let (base, server) = serve_one("/v1", sse(&success_frames("OK")));
    let result =
        anthropic_messages::generate(&base, Some(META_API_KEY), &valid, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "OK");
    let request = server.join().unwrap();
    check_meta_request(&request);
    assert_eq!(
        request.body["tools"],
        json!([
            {"type":"web_search","name":"web_search","user_location":{"type":"approximate","country":"US"}},
            {"name":"lookup","description":"Lookup","input_schema":{"type":"object"},"cache_control":{"type":"ephemeral"}}
        ])
    );

    let unsupported = [
        (
            "other-native",
            json!({"other":{"type":"web_search"}}),
            false,
        ),
        (
            "image-generation",
            json!({"meta":{"type":"image_generation"}}),
            false,
        ),
        (
            "search-context-size",
            json!({"meta":{"type":"web_search","search_context_size":"low"}}),
            true,
        ),
    ];
    for (name, native, has_context_error) in unsupported {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        listener.set_nonblocking(true).unwrap();
        let error = anthropic_messages::generate(
            &format!("http://{address}/v1"),
            Some(META_API_KEY),
            &meta_search_caller(native),
            Duration::from_secs(5),
        )
        .await
        .unwrap_err();
        assert_eq!(error.code, "INVALID_REQUEST", "{name} code");
        assert_eq!(error.reason, "InvalidRequest", "{name} reason");
        if has_context_error {
            assert!(
                error
                    .message
                    .contains("Meta Messages does not support searchContextSize"),
                "{name} message"
            );
        }
        let deadline = Instant::now() + Duration::from_millis(150);
        let mut accepted = false;
        while Instant::now() < deadline {
            match listener.accept() {
                Ok((_stream, _)) => {
                    accepted = true;
                    break;
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("preflight listener accept failed: {error}"),
            }
        }
        assert!(
            !accepted,
            "{name} validation unexpectedly opened a connection"
        );
    }
}
