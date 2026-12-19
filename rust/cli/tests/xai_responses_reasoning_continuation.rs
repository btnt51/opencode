use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const API_KEY: &str = "test";

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn read_request(stream: &mut TcpStream) -> CapturedRequest {
    let mut bytes = Vec::new();
    let mut chunk = [0u8; 8192];
    let (header_end, body_len) = loop {
        if let Some(position) = bytes.windows(4).position(|part| part == b"\r\n\r\n") {
            let header_end = position + 4;
            let text = std::str::from_utf8(&bytes[..position]).unwrap();
            let body_len = text
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>().unwrap())
                .unwrap_or(0);
            break (header_end, body_len);
        }
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0, "HTTP request ended before headers");
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + body_len {
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0, "HTTP request ended before body");
        bytes.extend_from_slice(&chunk[..count]);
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
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
}

async fn serve(
    responses: Vec<Vec<u8>>,
) -> (
    String,
    tokio::task::JoinHandle<(Vec<CapturedRequest>, bool)>,
) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let mut requests = Vec::new();
        for response in responses {
            let (mut stream, _) = listener.accept().await.unwrap();
            let request = read_request(&mut stream).await;
            let header = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                response.len()
            );
            stream.write_all(header.as_bytes()).await.unwrap();
            stream.write_all(&response).await.unwrap();
            let _ = stream.shutdown().await;
            requests.push(request);
        }
        let extra = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        (requests, extra)
    });
    (format!("http://{address}/v1"), task)
}

fn check_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
}

fn user(text: &str) -> Value {
    json!({"role":"user","content":[{"type":"text","text":text}]})
}

#[tokio::test(flavor = "current_thread")]
async fn xai_reasoning_summary_reduces_and_replays_with_encrypted_content() {
    let first_frames = vec![
        json!({"type":"response.output_item.added","item":{"type":"reasoning","id":"reasoning_1"}}),
        json!({"type":"response.reasoning_summary_text.delta","item_id":"reasoning_1","summary_index":0,"delta":"Considering."}),
        json!({"type":"response.output_item.done","item":{"type":"reasoning","id":"reasoning_1","encrypted_content":"opaque"}}),
        json!({"type":"response.completed","response":{"id":"response_1"}}),
    ];
    let second_frames = vec![
        json!({"type":"response.output_item.added","item":{"type":"message","id":"message_2"}}),
        json!({"type":"response.output_text.delta","item_id":"message_2","delta":"Done."}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"message_2"}}),
        json!({"type":"response.completed","response":{"id":"response_2"}}),
    ];
    let (base, server) = serve(vec![sse(&first_frames), sse(&second_frames)]).await;
    let model = json!({
        "id":"grok-4.6",
        "provider":"xai",
        "route":{"id":"xai-responses"}
    });
    let first_caller = json!({"model":model,"prompt":"Think"});
    let first =
        openai_responses::generate(&base, Some(API_KEY), &first_caller, Duration::from_secs(10))
            .await
            .unwrap();

    let first_events = first["events"].as_array().unwrap();
    let assembled = openai_chat::from_events(first_events).unwrap();
    assert_eq!(assembled["reasoning"], "Considering.");
    assert_eq!(assembled["text"], "");
    assert_eq!(
        assembled["message"]["content"],
        json!([{
            "type":"reasoning",
            "text":"Considering.",
            "providerMetadata":{"xai":{"itemId":"reasoning_1","reasoningEncryptedContent":"opaque"}}
        }])
    );
    assert!(first.get("usage").is_none());
    assert!(assembled.get("usage").is_none());

    let reasoning_events = first_events
        .iter()
        .filter(|event| {
            matches!(
                event["type"].as_str(),
                Some("reasoning-start" | "reasoning-delta" | "reasoning-end")
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(reasoning_events.len(), 3);
    assert_eq!(reasoning_events[0]["type"], "reasoning-start");
    assert_eq!(reasoning_events[0]["id"], "reasoning_1:0");
    assert_eq!(reasoning_events[1]["type"], "reasoning-delta");
    assert_eq!(reasoning_events[1]["id"], "reasoning_1:0");
    assert_eq!(reasoning_events[1]["text"], "Considering.");
    assert_eq!(reasoning_events[2]["type"], "reasoning-end");
    assert_eq!(reasoning_events[2]["id"], "reasoning_1:0");
    assert_eq!(
        reasoning_events[2]["providerMetadata"],
        json!({"xai":{"itemId":"reasoning_1","reasoningEncryptedContent":"opaque"}})
    );
    for event_type in ["step-finish", "finish"] {
        let event = first_events
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["reason"], json!({"normalized":"stop"}));
        assert_eq!(
            event["providerMetadata"],
            json!({"xai":{"responseId":"response_1"}})
        );
    }

    let second_caller = json!({
        "model":model,
        "messages":[user("Think"), assembled["message"].clone(), user("Continue")]
    });
    let second = openai_responses::generate(
        &base,
        Some(API_KEY),
        &second_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(second["text"], "Done.");

    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_request(request);
    }
    assert_eq!(
        requests[1].body["input"],
        json!([
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Think"}]},
            {"type":"reasoning","id":"reasoning_1","summary":[{"type":"summary_text","text":"Considering."}],"encrypted_content":"opaque"},
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Continue"}]}
        ])
    );
}
