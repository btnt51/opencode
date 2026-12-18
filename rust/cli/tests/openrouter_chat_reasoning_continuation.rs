use opencode_rust::openai_chat::generate;
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::thread;
use std::time::Duration;

fn sse() -> Vec<u8> {
    let frames = [
        json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"OK"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(&frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body.extend_from_slice(b"data: [DONE]\n\n");
    body
}

fn serve_once(response_body: Vec<u8>) -> (String, thread::JoinHandle<Vec<u8>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let join = thread::spawn(move || {
        let (mut socket, _) = listener.accept().unwrap();
        let mut request = Vec::new();
        let mut chunk = [0u8; 8192];
        let mut boundary = None;
        let mut content_length = None;
        loop {
            let count = socket.read(&mut chunk).unwrap();
            if count == 0 {
                break;
            }
            request.extend_from_slice(&chunk[..count]);
            if boundary.is_none() {
                boundary = request
                    .windows(4)
                    .position(|window| window == b"\r\n\r\n")
                    .map(|index| index + 4);
                if let Some(end) = boundary {
                    let headers = String::from_utf8_lossy(&request[..end]).to_ascii_lowercase();
                    content_length = headers.lines().find_map(|line| {
                        line.strip_prefix("content-length:")?
                            .trim()
                            .parse::<usize>()
                            .ok()
                    });
                }
            }
            if let (Some(end), Some(length)) = (boundary, content_length) {
                if request.len() >= end + length {
                    break;
                }
            }
        }
        let mut response = format!(
            "HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\nconnection: close\r\ncontent-length: {}\r\n\r\n",
            response_body.len()
        )
        .into_bytes();
        response.extend_from_slice(&response_body);
        socket.write_all(&response).unwrap();
        request
    });
    (format!("http://{address}/api/v1"), join)
}

#[tokio::test(flavor = "current_thread")]
async fn openrouter_drops_unknown_reasoning_and_preserves_duplicate_encrypted_details() {
    let caller = json!({
        "model":{"id":"anthropic/claude-sonnet-4.6","provider":"openrouter","route":{"id":"openrouter"}},
        "cache":"none",
        "messages":[{"role":"assistant","content":[{"type":"reasoning","text":"Thinking",
            "providerMetadata":{"openrouter":{"reasoningField":"reasoning","reasoningDetails":[
                {"type":"reasoning.future","format":"provider-v2","state":{"opaque":true}},
                {"type":"reasoning.encrypted","id":"state","data":"opaque"},
                {"type":"reasoning.encrypted","id":"state","data":"opaque"}
            ]}}}]}]
    });
    let (base, join) = serve_once(sse());
    let result = generate(&base, None, &caller, Duration::from_secs(5))
        .await
        .unwrap();
    let request = join.join().unwrap();
    let boundary = request
        .windows(4)
        .position(|window| window == b"\r\n\r\n")
        .unwrap()
        + 4;
    let request_line =
        std::str::from_utf8(request.split(|byte| *byte == b'\n').next().unwrap()).unwrap();
    assert_eq!(
        request_line.split_whitespace().nth(1).unwrap(),
        "/api/v1/chat/completions"
    );
    let body: Value = serde_json::from_slice(&request[boundary..]).unwrap();
    assert_eq!(
        body["messages"],
        json!([{"role":"assistant","content":"","reasoning":"Thinking","reasoning_details":[
            {"type":"reasoning.encrypted","id":"state","data":"opaque"},
            {"type":"reasoning.encrypted","id":"state","data":"opaque"}
        ]}])
    );
    assert!(!body.to_string().contains("reasoning_content"));
    assert!(!body.to_string().contains("reasoning_text"));
    assert_eq!(result["text"], "OK");
    let finish = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .rev()
        .find(|event| event["type"] == "finish")
        .unwrap();
    assert_eq!(finish["reason"]["normalized"], "stop");
    assert_eq!(finish["reason"]["raw"], "stop");
}
