use opencode_rust::anthropic_messages;
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

const API_KEY: &str = "alibaba-messages-reasoning-synthetic-key";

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

fn response_body() -> Vec<u8> {
    let frames = [
        json!({"type":"message_start","message":{"usage":{"input_tokens":1}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"OK"}}),
        json!({"type":"content_block_stop","index":0}),
        json!({"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}),
        json!({"type":"message_stop"}),
    ];
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data:");
        body.extend_from_slice(serde_json::to_string(&frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
}

fn serve_one() -> (String, thread::JoinHandle<(CapturedRequest, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let accept_deadline = Instant::now() + Duration::from_secs(12);
        let (mut stream, _) = loop {
            match listener.accept() {
                Ok(accepted) => break accepted,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    assert!(
                        Instant::now() < accept_deadline,
                        "expected request did not arrive"
                    );
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("loopback accept failed: {error}"),
            }
        };
        let request = read_request(&mut stream);
        let body = response_body();
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(headers.as_bytes()).unwrap();
        stream.write_all(&body).unwrap();
        stream.shutdown(std::net::Shutdown::Both).unwrap();

        let extra_deadline = Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while Instant::now() < extra_deadline {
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
        (request, extra)
    });
    (format!("http://{address}/apps/anthropic/v1"), join)
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_messages_preserves_unsigned_and_signed_reasoning_parts() {
    let input = json!({
        "model":{"id":"qwen3.8-max","provider":"alibaba","route":{"id":"alibaba-messages"}},
        "providerOptions":{"thinking":{"type":"enabled"},"effort":"low"},
        "messages":[
            {"role":"user","content":"Hello"},
            {"role":"assistant","content":[
                {"type":"reasoning","text":"unsigned"},
                {"type":"reasoning","text":"signed","providerMetadata":{"alibaba":{"signature":"opaque"}}}
            ]}
        ]
    });
    let (base, server) = serve_one();
    let result =
        anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "OK");
    assert_eq!(result["finishReason"]["normalized"], "stop");
    assert_eq!(result["finishReason"]["raw"], "end_turn");

    let (request, extra) = server.join().unwrap();
    assert!(!extra, "unexpected additional request");
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/apps/anthropic/v1/messages");
    assert_eq!(request.body["thinking"], json!({"type":"enabled"}));
    assert!(request.body["thinking"].get("budget_tokens").is_none());
    assert_eq!(request.body["output_config"]["effort"], "low");
    assert!(request.body.get("temperature").is_none());

    let user_content = request.body["messages"][0]["content"].as_array().unwrap();
    assert_eq!(user_content.len(), 1);
    assert_eq!(user_content[0]["type"], "text");
    assert_eq!(user_content[0]["text"], "Hello");
    assert_eq!(
        request.body["messages"][1]["content"],
        json!([
            {"type":"thinking","thinking":"unsigned","signature":""},
            {"type":"thinking","thinking":"signed","signature":"opaque"}
        ])
    );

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
