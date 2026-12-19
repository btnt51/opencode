use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::Duration;

const API_KEY: &str = "alibaba-messages-usage-synthetic-key";
const PROMPT: &str = "What is 173 multiplied by 219? Reply with only the final integer.";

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

fn serve_one(body: Vec<u8>) -> (String, thread::JoinHandle<(CapturedRequest, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let accept_deadline = std::time::Instant::now() + Duration::from_secs(12);
        let (mut stream, _) = loop {
            match listener.accept() {
                Ok(accepted) => break accepted,
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    assert!(
                        std::time::Instant::now() < accept_deadline,
                        "expected public request did not arrive"
                    );
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("loopback accept failed: {error}"),
            }
        };
        let request = read_request(&mut stream);
        let response = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(response.as_bytes()).unwrap();
        stream.write_all(&body).unwrap();
        stream.shutdown(std::net::Shutdown::Both).unwrap();
        let extra_deadline = std::time::Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while std::time::Instant::now() < extra_deadline {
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

fn fixture(name: &str) -> &'static str {
    match name {
        "qwen-3-7-plus-streams-thinking-disabled.json" => {
            include_str!("fixtures/alibaba-messages/qwen-3-7-plus-streams-thinking-disabled.json")
        }
        "qwen-3-8-max-streams-low-effort.json" => {
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-streams-low-effort.json")
        }
        _ => panic!("unknown public usage fixture"),
    }
}

fn frames(fixture: &Value) -> Vec<Value> {
    fixture["interactions"][0]["response"]["body"]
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

fn terminal_usage(fixture_frames: &[Value], input_tokens: u64, output_tokens: u64) -> Value {
    let message_delta = fixture_frames
        .iter()
        .find(|frame| frame["type"] == "message_delta")
        .unwrap();
    let expected = json!({
        "input_tokens":input_tokens,
        "output_tokens":output_tokens,
        "cache_creation":{"ephemeral_5m_input_tokens":0},
        "cache_creation_input_tokens":0,
        "cache_read_input_tokens":0,
        "prompt_tokens_details":{"cached_tokens":0}
    });
    assert_eq!(
        message_delta["usage"], expected,
        "recorded terminal provider usage"
    );
    expected
}

fn check_usage(
    usage: &Value,
    input_tokens: u64,
    output_tokens: u64,
    total_tokens: u64,
    provider_usage: &Value,
    source: &str,
) {
    assert_eq!(usage["inputTokens"], input_tokens, "{source} inputTokens");
    assert_eq!(
        usage["nonCachedInputTokens"], input_tokens,
        "{source} nonCachedInputTokens"
    );
    assert_eq!(
        usage["outputTokens"], output_tokens,
        "{source} outputTokens"
    );
    assert_eq!(usage["totalTokens"], total_tokens, "{source} totalTokens");
    assert_eq!(
        usage["cacheReadInputTokens"], 0,
        "{source} cacheReadInputTokens"
    );
    assert_eq!(
        usage["cacheWriteInputTokens"], 0,
        "{source} cacheWriteInputTokens"
    );
    assert!(
        usage.get("reasoningTokens").is_none(),
        "{source} reasoningTokens presence"
    );
    assert!(usage.get("cost").is_none(), "{source} cost presence");
    assert_eq!(
        usage["providerMetadata"],
        json!({"alibaba":provider_usage}),
        "{source} full providerMetadata"
    );
    assert!(
        usage["providerMetadata"].get("anthropic").is_none(),
        "{source} unexpected Anthropic metadata"
    );
}

async fn run_case(
    name: &str,
    model_id: &str,
    provider_options: Value,
    input_tokens: u64,
    output_tokens: u64,
    total_tokens: u64,
) {
    let fixture: Value = serde_json::from_str(fixture(name)).unwrap();
    let interaction = &fixture["interactions"][0];
    let expected_body: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let response_body = interaction["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let fixture_frames = frames(&fixture);
    assert!(
        std::str::from_utf8(&response_body)
            .unwrap()
            .contains("event:ping"),
        "{name} raw response omitted ping"
    );
    assert!(
        std::str::from_utf8(&response_body)
            .unwrap()
            .contains("message_start"),
        "{name} raw response omitted message_start"
    );
    assert!(
        std::str::from_utf8(&response_body)
            .unwrap()
            .contains("message_stop"),
        "{name} raw response omitted message_stop"
    );
    assert!(
        !std::str::from_utf8(&response_body)
            .unwrap()
            .contains("[DONE]"),
        "{name} raw response unexpectedly contains [DONE]"
    );
    let message_start = fixture_frames
        .iter()
        .find(|frame| frame["type"] == "message_start")
        .unwrap();
    assert_eq!(message_start["message"]["usage"]["input_tokens"], 20);
    assert_eq!(message_start["message"]["usage"]["output_tokens"], 0);
    let provider_usage = terminal_usage(&fixture_frames, input_tokens, output_tokens);

    let input = json!({
        "model":{"id":model_id,"provider":"alibaba","route":{"id":"alibaba-messages"}},
        "prompt":PROMPT,
        "generation":{"maxTokens":4096},
        "providerOptions":provider_options
    });
    let (base, server) = serve_one(response_body);
    let result =
        anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "37887", "{name} result text");
    assert_eq!(
        result["finishReason"]["normalized"], "stop",
        "{name} finish"
    );
    assert_eq!(
        result["finishReason"]["raw"], "end_turn",
        "{name} raw finish"
    );
    check_usage(
        &result["usage"],
        input_tokens,
        output_tokens,
        total_tokens,
        &provider_usage,
        "generate_result.usage",
    );

    let events = result["events"].as_array().unwrap();
    let assembled = openai_chat::from_events(events).unwrap();
    check_usage(
        &assembled["usage"],
        input_tokens,
        output_tokens,
        total_tokens,
        &provider_usage,
        "from_events usage",
    );
    for event_type in ["step-finish", "finish"] {
        let matching: Vec<&Value> = events
            .iter()
            .filter(|event| event["type"] == event_type)
            .collect();
        assert_eq!(matching.len(), 1, "{name} {event_type} event count");
        check_usage(
            &matching[0]["usage"],
            input_tokens,
            output_tokens,
            total_tokens,
            &provider_usage,
            event_type,
        );
    }

    let (request, extra) = server.join().unwrap();
    assert!(!extra, "{name} unexpected extra request");
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/apps/anthropic/v1/messages");
    assert_eq!(request.body, expected_body, "{name} full request body");
    let authorization: Vec<&str> = request
        .headers
        .iter()
        .filter(|(header, _)| header == "authorization")
        .map(|(_, value)| value.as_str())
        .collect();
    assert_eq!(authorization.len(), 1, "{name} Bearer header count");
    assert!(
        authorization[0] == format!("Bearer {API_KEY}"),
        "{name} Bearer header"
    );
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(header, value)| header == "anthropic-version" && value == "2023-06-01")
            .count(),
        1,
        "{name} Anthropic version header"
    );
    assert!(
        request
            .headers
            .iter()
            .all(|(header, _)| header != "x-api-key"),
        "{name} unexpected x-api-key"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_messages_usage_cache_normalization_matches_provider_metadata() {
    run_case(
        "qwen-3-7-plus-streams-thinking-disabled.json",
        "qwen3.7-plus",
        json!({"thinking":{"type":"disabled"}}),
        32,
        5,
        37,
    )
    .await;
    run_case(
        "qwen-3-8-max-streams-low-effort.json",
        "qwen3.8-max",
        json!({"effort":"low"}),
        69,
        90,
        159,
    )
    .await;
}
