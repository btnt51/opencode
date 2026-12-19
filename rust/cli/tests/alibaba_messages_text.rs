use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::Duration;

const API_KEY: &str = "alibaba-messages-synthetic-key";
const PROMPT: &str = "What is 173 multiplied by 219? Reply with only the final integer.";

const STREAMS: [(&str, &str, &str, &str); 8] = [
    (
        "qwen-3-7-plus-streams-thinking-disabled.json",
        "qwen3.7-plus",
        r#"{"thinking":{"type":"disabled"}}"#,
        "disabled",
    ),
    (
        "qwen-3-7-plus-streams-thinking-enabled.json",
        "qwen3.7-plus",
        r#"{"thinking":{"type":"enabled","budgetTokens":1024}}"#,
        "enabled",
    ),
    (
        "qwen-3-8-max-streams-default-effort.json",
        "qwen3.8-max",
        "{}",
        "default",
    ),
    (
        "qwen-3-8-max-streams-low-effort.json",
        "qwen3.8-max",
        r#"{"effort":"low"}"#,
        "low",
    ),
    (
        "qwen-3-8-max-streams-medium-effort.json",
        "qwen3.8-max",
        r#"{"effort":"medium"}"#,
        "medium",
    ),
    (
        "qwen-3-8-max-streams-high-effort.json",
        "qwen3.8-max",
        r#"{"effort":"high"}"#,
        "high",
    ),
    (
        "qwen-3-8-max-streams-xhigh-effort.json",
        "qwen3.8-max",
        r#"{"effort":"xhigh"}"#,
        "xhigh",
    ),
    (
        "qwen-3-8-max-streams-max-effort.json",
        "qwen3.8-max",
        r#"{"effort":"max"}"#,
        "max",
    ),
];

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn read_request(stream: &mut TcpStream) -> CapturedRequest {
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

fn serve_one(body: Vec<u8>) -> (String, thread::JoinHandle<CapturedRequest>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    let join = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let request = read_request(&mut stream);
        let response = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(response.as_bytes()).unwrap();
        stream.write_all(&body).unwrap();
        stream.shutdown(std::net::Shutdown::Both).unwrap();
        request
    });
    (format!("http://{address}/apps/anthropic/v1"), join)
}

fn check_public_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/apps/anthropic/v1/messages");
    let authorization: Vec<&str> = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect();
    let expected_authorization = format!("Bearer {API_KEY}");
    assert!(
        authorization.len() == 1 && authorization[0] == expected_authorization,
        "one Bearer Authorization header is required"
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

fn provider_metadata_is_alibaba(value: &Value) -> bool {
    match value {
        Value::Object(object) => {
            if let Some(metadata) = object.get("providerMetadata") {
                if metadata.get("alibaba").is_none() || metadata.get("anthropic").is_some() {
                    return false;
                }
            }
            object.values().all(provider_metadata_is_alibaba)
        }
        Value::Array(values) => values.iter().all(provider_metadata_is_alibaba),
        _ => true,
    }
}

fn recorded_thinking(fixture: &Value) -> String {
    let body = fixture["interactions"][0]["response"]["body"]
        .as_str()
        .unwrap();
    body.split("\n\n")
        .filter_map(|frame| {
            frame
                .lines()
                .find_map(|line| line.strip_prefix("data:"))
                .and_then(|data| serde_json::from_str::<Value>(data.trim()).ok())
        })
        .filter(|frame| frame["type"] == "content_block_delta")
        .filter(|frame| frame["delta"]["type"] == "thinking_delta")
        .filter_map(|frame| frame["delta"]["thinking"].as_str().map(str::to_owned))
        .collect()
}

fn fixture_bytes(fixture: &Value) -> Vec<u8> {
    fixture["interactions"][0]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec()
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_messages_replays_all_eight_public_streams() {
    let fixtures: [(&str, &str); 8] = [
        (
            "qwen-3-7-plus-streams-thinking-disabled.json",
            include_str!("fixtures/alibaba-messages/qwen-3-7-plus-streams-thinking-disabled.json"),
        ),
        (
            "qwen-3-7-plus-streams-thinking-enabled.json",
            include_str!("fixtures/alibaba-messages/qwen-3-7-plus-streams-thinking-enabled.json"),
        ),
        (
            "qwen-3-8-max-streams-default-effort.json",
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-streams-default-effort.json"),
        ),
        (
            "qwen-3-8-max-streams-low-effort.json",
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-streams-low-effort.json"),
        ),
        (
            "qwen-3-8-max-streams-medium-effort.json",
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-streams-medium-effort.json"),
        ),
        (
            "qwen-3-8-max-streams-high-effort.json",
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-streams-high-effort.json"),
        ),
        (
            "qwen-3-8-max-streams-xhigh-effort.json",
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-streams-xhigh-effort.json"),
        ),
        (
            "qwen-3-8-max-streams-max-effort.json",
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-streams-max-effort.json"),
        ),
    ];

    for (fixture_index, (name, model, options, mode)) in STREAMS.iter().enumerate() {
        let fixture_text = fixtures[fixture_index].1;
        assert_eq!(fixtures[fixture_index].0, *name);
        let fixture: Value = serde_json::from_str(fixture_text).unwrap();
        let recorded_request: Value = serde_json::from_str(
            fixture["interactions"][0]["request"]["body"]
                .as_str()
                .unwrap(),
        )
        .unwrap();
        let expected_response = fixture_bytes(&fixture);
        let response_text = std::str::from_utf8(&expected_response).unwrap();
        assert!(
            response_text.contains("message_stop"),
            "{name} missing message_stop"
        );
        assert!(
            !response_text.contains("[DONE]"),
            "{name} unexpectedly contains [DONE]"
        );
        let expected_reasoning = recorded_thinking(&fixture);
        let (base, server) = serve_one(expected_response);
        let input = json!({
            "model":{"id":model,"provider":"alibaba","route":{"id":"alibaba-messages"}},
            "prompt":PROMPT,
            "generation":{"maxTokens":4096},
            "providerOptions":serde_json::from_str::<Value>(options).unwrap()
        });
        let result =
            anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
                .await
                .unwrap();
        assert_eq!(result["text"], "37887", "{name} text");
        assert_eq!(
            result["finishReason"]["normalized"], "stop",
            "{name} finish"
        );
        assert_eq!(
            result["finishReason"]["raw"], "end_turn",
            "{name} raw finish"
        );

        let events = result["events"].as_array().unwrap();
        let emitted_reasoning: String = events
            .iter()
            .filter(|event| event["type"] == "reasoning-delta")
            .filter_map(|event| event["text"].as_str())
            .collect();
        let assembled = openai_chat::from_events(events).unwrap();
        if *mode == "disabled" {
            assert!(
                expected_reasoning.is_empty(),
                "{name} fixture thinking deltas"
            );
            assert!(
                emitted_reasoning.is_empty(),
                "{name} emitted reasoning deltas"
            );
            assert!(
                assembled["reasoning"].is_null() || assembled["reasoning"].as_str() == Some(""),
                "{name} disabled reasoning"
            );
        } else {
            assert!(!expected_reasoning.is_empty(), "{name} fixture reasoning");
            assert_eq!(
                emitted_reasoning, expected_reasoning,
                "{name} reasoning deltas"
            );
            assert_eq!(
                assembled["reasoning"].as_str(),
                Some(expected_reasoning.as_str()),
                "{name} reasoning"
            );
        }
        let usage_metadata = &assembled["usage"]["providerMetadata"];
        assert!(
            usage_metadata.get("alibaba").is_some(),
            "{name} usage metadata namespace"
        );
        assert!(
            usage_metadata.get("anthropic").is_none(),
            "{name} usage metadata namespace"
        );
        assert!(
            provider_metadata_is_alibaba(&assembled["message"]),
            "{name} content-part metadata namespace"
        );

        let request = server.join().unwrap();
        check_public_request(&request);
        if *model == "qwen3.8-max" {
            assert!(
                request.body.get("thinking").is_none(),
                "{name} unexpected thinking field"
            );
        }
        assert_eq!(request.body, recorded_request, "{name} full request body");
    }
}

fn basic_success_stream(text: &str) -> Vec<u8> {
    let frames = [
        json!({"type":"message_start","message":{"usage":{"input_tokens":1}}}),
        json!({"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}),
        json!({"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":text}}),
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

async fn assert_wire_case(input: Value, check_body: impl FnOnce(&Value)) -> Value {
    let (base, server) = serve_one(basic_success_stream("37887"));
    let result =
        anthropic_messages::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "37887");
    let request = server.join().unwrap();
    check_public_request(&request);
    check_body(&request.body);
    result
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_messages_thinking_budget_cache_and_effort_mapping() {
    let model37 =
        json!({"id":"qwen3.7-plus","provider":"alibaba","route":{"id":"alibaba-messages"}});
    let model38 =
        json!({"id":"qwen3.8-max","provider":"alibaba","route":{"id":"alibaba-messages"}});

    assert_wire_case(
        json!({"model":model37.clone(),"prompt":"Hello","generation":{"maxTokens":4096},"providerOptions":{"thinking":{"type":"enabled"}}}),
        |body| {
            assert_eq!(body["thinking"], json!({"type":"enabled"}));
            assert!(body["thinking"].get("budget_tokens").is_none());
        },
    )
    .await;

    for options in [
        json!({"thinking":{"type":"enabled","budgetTokens":131071}}),
        json!({"thinking":{"type":"enabled","budget_tokens":131071}}),
    ] {
        assert_wire_case(
            json!({"model":model37.clone(),"prompt":"Hello","generation":{"maxTokens":32000},"providerOptions":options}),
            |body| assert_eq!(body["thinking"]["budget_tokens"], 16000),
        )
        .await;
    }

    assert_wire_case(
        json!({
            "model":model37.clone(),
            "cache":"none",
            "messages":[
                {"role":"user","content":"Hello"},
                {"role":"assistant","content":[{"type":"reasoning","text":"unsigned"}]}
            ]
        }),
        |body| {
            assert_eq!(body["messages"][0]["role"], "user");
            assert_eq!(
                body["messages"][0]["content"],
                json!([{"type":"text","text":"Hello"}])
            );
            assert_eq!(
                body["messages"][1],
                json!({
                    "role":"assistant",
                    "content":[{"type":"thinking","thinking":"unsigned","signature":""}]
                })
            );
            assert!(!body.to_string().contains("cache_control"));
        },
    )
    .await;

    assert_wire_case(
        json!({"model":model38.clone(),"prompt":"Hello","providerOptions":{"effort":"low"},"http":{"body":{"output_config":{"effort":"medium"}}}}),
        |body| {
            assert_eq!(body["output_config"]["effort"], "medium");
            assert!(body.get("thinking").is_none());
        },
    )
    .await;
}
