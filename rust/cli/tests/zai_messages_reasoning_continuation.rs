use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

const API_KEY: &str = "zai-messages-reasoning-synthetic-key";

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
    let mut buffer = [0u8; 2048];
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

fn first_response() -> Vec<Value> {
    vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":5,"output_tokens":0}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":"","signature":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"Thinking"}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"signature_delta","signature":"opaque"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"content_block_start","index":1,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"First"}}),
        json!({"type":"content_block_stop","index":1}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":4}}),
        json!({"type":"message_stop"}),
    ]
}

fn second_response() -> Vec<Value> {
    vec![
        json!({"type":"message_start","message":{"usage":{"input_tokens":3,"output_tokens":0}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Done"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":2}}),
        json!({"type":"message_stop"}),
    ]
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

#[tokio::test(flavor = "current_thread")]
async fn zai_messages_continues_from_actual_signed_reasoning_message() {
    let first_caller = json!({
        "model":{"id":"glm-5.3","provider":"zai-coding-plan","route":{"id":"zai-coding-messages"}},
        "prompt":"Hello",
        "cache":"none",
        "generation":{"maxTokens":20}
    });
    let first_frames = first_response();
    let second_frames = second_response();
    let (base, server) = serve_two(sse(&first_frames), sse(&second_frames));

    let first =
        anthropic_messages::generate(&base, Some(API_KEY), &first_caller, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(first["text"], "First");
    assert_eq!(first["finishReason"]["normalized"], "stop");
    assert_eq!(first["finishReason"]["raw"], "end_turn");
    let reasoning_end: Vec<&Value> = first["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| event["type"] == "reasoning-end")
        .collect();
    assert_eq!(reasoning_end.len(), 1, "reasoning-end event count");
    assert_eq!(
        reasoning_end[0]["providerMetadata"]["zai"]["signature"],
        "opaque"
    );
    let first_assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    assert_eq!(first_assembled["reasoning"], "Thinking");
    assert_eq!(
        first_assembled["message"],
        json!({
            "role":"assistant",
            "content":[
                {"type":"reasoning","text":"Thinking","providerMetadata":{"zai":{"signature":"opaque"}}},
                {"type":"text","text":"First"}
            ]
        })
    );

    let assistant = first_assembled["message"].clone();
    let mut second_caller = first_caller.clone();
    let object = second_caller.as_object_mut().unwrap();
    object.remove("prompt");
    object.insert(
        "messages".to_owned(),
        json!([
            {"role":"user","content":"Hello"},
            assistant,
            {"role":"user","content":"Continue"}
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
    assert_eq!(second["text"], "Done");
    assert_eq!(second["finishReason"]["normalized"], "stop");
    assert_eq!(second["finishReason"]["raw"], "end_turn");
    let second_assembled = openai_chat::from_events(second["events"].as_array().unwrap()).unwrap();
    assert!(second_assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .all(|part| part["type"] != "tool-call"));

    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 2, "exactly two POSTs expected");
    assert!(!extra, "unexpected additional POST");
    for request in &requests {
        check_request(request);
    }
    assert_eq!(
        requests[0].body,
        json!({
            "model":"glm-5.3",
            "messages":[{"role":"user","content":[{"type":"text","text":"Hello"}]}],
            "stream":true,
            "max_tokens":20
        }),
        "first full wire body"
    );
    assert_eq!(
        requests[1].body,
        json!({
            "model":"glm-5.3",
            "messages":[
                {"role":"user","content":[{"type":"text","text":"Hello"}]},
                {"role":"assistant","content":[
                    {"type":"thinking","thinking":"Thinking","signature":"opaque"},
                    {"type":"text","text":"First"}
                ]},
                {"role":"user","content":[{"type":"text","text":"Continue"}]}
            ],
            "stream":true,
            "max_tokens":20
        }),
        "continuation full wire body"
    );
}
