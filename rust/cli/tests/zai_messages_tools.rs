use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

const API_KEY: &str = "zai-messages-tools-synthetic-key";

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
            body.extend_from_slice(format!("event: {kind}\n").as_bytes());
        }
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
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

fn usage(input: u64, output: u64) -> Value {
    json!({
        "inputTokens":input,
        "nonCachedInputTokens":input,
        "outputTokens":output,
        "totalTokens":input + output,
        "providerMetadata":{"zai":{"input_tokens":input,"output_tokens":output}}
    })
}

fn check_tool_events(result: &Value) -> Value {
    let expected_call =
        json!({"type":"tool-call","id":"call_1","name":"lookup","input":{"query":"weather"}});
    let expected_events = json!([
        {"type":"step-start","index":0},
        {"type":"tool-input-start","id":"call_1","name":"lookup"},
        {"type":"tool-input-delta","id":"call_1","name":"lookup","text":"{\"query\"","input":{}},
        {"type":"tool-input-delta","id":"call_1","name":"lookup","text":":\"weather\"}","input":{"query":"weather"}},
        {"type":"tool-input-end","id":"call_1","name":"lookup"},
        expected_call.clone(),
        {"type":"step-finish","index":0,"reason":{"normalized":"tool-calls","raw":"tool_use"},"usage":usage(5,1)},
        {"type":"finish","reason":{"normalized":"tool-calls","raw":"tool_use"},"usage":usage(5,1)}
    ]);
    assert_eq!(result["events"], expected_events, "first response events");
    assert_eq!(result["finishReason"]["normalized"], "tool-calls");
    assert_eq!(result["finishReason"]["raw"], "tool_use");
    assert_eq!(result["usage"], usage(5, 1));

    let assembled = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    let content = assembled["message"]["content"].as_array().unwrap();
    let calls: Vec<&Value> = content
        .iter()
        .filter(|part| part["type"] == "tool-call")
        .collect();
    assert_eq!(calls.len(), 1, "completed assistant call count");
    assert_eq!(calls[0]["type"], "tool-call");
    assert_eq!(calls[0]["id"], "call_1");
    assert_eq!(calls[0]["name"], "lookup");
    assert_eq!(calls[0]["input"], json!({"query":"weather"}));
    assert_eq!(assembled["usage"], usage(5, 1));
    assembled["message"].clone()
}

#[tokio::test(flavor = "current_thread")]
async fn zai_messages_replays_fragmented_tool_call_and_tool_result() {
    let fixture: Value =
        serde_json::from_str(include_str!("fixtures/anthropic-messages/cases.json")).unwrap();
    let case = fixture["cases"]
        .as_array()
        .unwrap()
        .iter()
        .find(|case| case["id"] == "fragmented")
        .unwrap();
    let mut first_caller = case["caller"].clone();
    first_caller["model"] = json!({
        "id":"glm-5.3",
        "provider":"zai-coding-plan",
        "route":{"id":"zai-coding-messages"}
    });
    let first_frames = case["frames"].as_array().unwrap().clone();
    let first_body = sse(&first_frames);
    let second_frames = [
        json!({"type":"message_start","message":{"usage":{"input_tokens":7,"output_tokens":0}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"ZAI_TOOL_DONE"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":2}}),
        json!({"type":"message_stop"}),
    ];
    let (base, server) = serve_two(first_body, sse(&second_frames));

    let first =
        anthropic_messages::generate(&base, Some(API_KEY), &first_caller, Duration::from_secs(10))
            .await
            .unwrap();
    let assistant = check_tool_events(&first);
    let mut second_caller = first_caller.clone();
    let object = second_caller.as_object_mut().unwrap();
    object.remove("prompt");
    object.insert(
        "messages".to_owned(),
        json!([
            {"role":"user","content":"Say hello."},
            assistant,
            {"role":"tool","content":[{
                "type":"tool-result",
                "id":"call_1",
                "name":"lookup",
                "result":{"type":"json","value":{"forecast":"sunny"}}
            }]}
        ]),
    );
    let second = anthropic_messages::generate(
        &base,
        Some(API_KEY),
        &second_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(second["text"], "ZAI_TOOL_DONE");
    assert_eq!(second["finishReason"]["normalized"], "stop");
    assert_eq!(second["finishReason"]["raw"], "end_turn");
    assert_eq!(second["usage"], usage(7, 2));
    let second_assembled = openai_chat::from_events(second["events"].as_array().unwrap()).unwrap();
    assert_eq!(second_assembled["usage"], usage(7, 2));
    assert!(second_assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .all(|part| part["type"] != "tool-call"));

    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 2, "exactly two POSTs expected");
    assert!(!extra, "unexpected extra POST");
    for request in &requests {
        check_request(request);
    }

    let expected_tools = json!([{
        "name":"lookup",
        "description":"Lookup data",
        "input_schema":{"type":"object"}
    }]);
    let expected_system = json!([{
        "type":"text",
        "text":"You are concise.",
        "cache_control":{"type":"ephemeral"}
    }]);
    let expected_first = json!({
        "model":"glm-5.3",
        "system":expected_system.clone(),
        "messages":[{"role":"user","content":[{"type":"text","text":"Say hello."}]}],
        "tools":expected_tools.clone(),
        "stream":true,
        "max_tokens":20,
        "temperature":0
    });
    assert_eq!(requests[0].body, expected_first, "first full wire body");
    let expected_second = json!({
        "model":"glm-5.3",
        "system":[{
            "type":"text",
            "text":"You are concise.",
            "cache_control":{"type":"ephemeral"}
        }],
        "messages":[
            {"role":"user","content":[{"type":"text","text":"Say hello."}]},
            {"role":"assistant","content":[{"type":"tool_use","id":"call_1","name":"lookup","input":{"query":"weather"}}]},
            {"role":"user","content":[{"type":"tool_result","tool_use_id":"call_1","content":"{\"forecast\":\"sunny\"}"}]}
        ],
        "tools":expected_tools,
        "stream":true,
        "max_tokens":20,
        "temperature":0
    });
    assert_eq!(requests[1].body, expected_second, "second full wire body");
}
