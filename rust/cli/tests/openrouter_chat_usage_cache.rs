use opencode_rust::openai_chat::{from_events, generate};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::thread;
use std::time::Duration;

const RECORD: &str = include_str!("fixtures/openrouter-chat/openrouter-reasoning.json");

fn serve_once(response_body: Vec<u8>) -> (String, thread::JoinHandle<Vec<u8>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let handle = thread::spawn(move || {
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
    (format!("http://{address}/api/v1"), handle)
}

fn request_body(raw: &[u8]) -> Value {
    let boundary = raw
        .windows(4)
        .position(|window| window == b"\r\n\r\n")
        .unwrap()
        + 4;
    let request_line =
        std::str::from_utf8(raw.split(|byte| *byte == b'\n').next().unwrap()).unwrap();
    assert_eq!(
        request_line.split_whitespace().nth(1).unwrap(),
        "/api/v1/chat/completions"
    );
    serde_json::from_slice(&raw[boundary..]).unwrap()
}

fn raw_usage(response: &str) -> Value {
    response
        .lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .filter_map(|line| serde_json::from_str::<Value>(line).ok())
        .find_map(|frame| frame.get("usage").cloned())
        .expect("public record usage frame")
}

fn assert_usage(actual: &Value, raw_usage: &Value) {
    for (field, expected) in [
        ("inputTokens", json!(61)),
        ("outputTokens", json!(80)),
        ("totalTokens", json!(141)),
        ("reasoningTokens", json!(73)),
        ("nonCachedInputTokens", json!(61)),
        ("cacheReadInputTokens", json!(0)),
        ("cacheWriteInputTokens", json!(0)),
        ("cost", json!(0.001383)),
    ] {
        assert_eq!(actual[field], expected, "normalized usage {field}");
    }
    assert_eq!(
        actual["providerMetadata"],
        json!({"openrouter":raw_usage}),
        "complete OpenRouter raw usage metadata"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn recorded_openrouter_usage_and_provider_metadata_roundtrip_through_events() {
    let record: Value = serde_json::from_str(RECORD).unwrap();
    let interaction = &record["interactions"][0];
    let expected_request: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let recorded_response = interaction["response"]["body"].as_str().unwrap();
    let expected_raw_usage = raw_usage(recorded_response);
    let caller = json!({
        "model":{"id":"anthropic/claude-sonnet-4.6","provider":"openrouter","route":{"id":"openrouter"}},
        "system":"Think through the arithmetic, then reply with only the final integer.",
        "prompt":"What is 173 multiplied by 219?",
        "generation":{"maxTokens":1536,"temperature":0},
        "providerOptions":{"reasoning":{"max_tokens":1024}}
    });
    let (base, handle) = serve_once(recorded_response.as_bytes().to_vec());
    let result = generate(&base, None, &caller, Duration::from_secs(5))
        .await
        .unwrap();
    assert_eq!(request_body(&handle.join().unwrap()), expected_request);
    assert_usage(&result["usage"], &expected_raw_usage);
    let events = result["events"].as_array().unwrap();
    let assembled = from_events(events).unwrap();
    assert_usage(&assembled["usage"], &expected_raw_usage);
}
