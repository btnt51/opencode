use serde_json::{json, Map, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct FixtureCase {
    name: &'static str,
    source: &'static str,
    input_tokens: u64,
    output_tokens: u64,
    total_tokens: u64,
    reasoning_tokens: u64,
    non_cached_tokens: u64,
    cache_read_tokens: Option<u64>,
}

const FIXTURES: [FixtureCase; 9] = [
    FixtureCase { name: "k3-streams-text-with-default-effort.json", source: include_str!("fixtures/moonshot-chat/k3-streams-text-with-default-effort.json"), input_tokens: 101, output_tokens: 162, total_tokens: 263, reasoning_tokens: 147, non_cached_tokens: 101, cache_read_tokens: None },
    FixtureCase { name: "k3-streams-text-with-high-effort.json", source: include_str!("fixtures/moonshot-chat/k3-streams-text-with-high-effort.json"), input_tokens: 102, output_tokens: 74, total_tokens: 176, reasoning_tokens: 59, non_cached_tokens: 102, cache_read_tokens: None },
    FixtureCase { name: "k3-streams-text-with-low-effort.json", source: include_str!("fixtures/moonshot-chat/k3-streams-text-with-low-effort.json"), input_tokens: 102, output_tokens: 71, total_tokens: 173, reasoning_tokens: 56, non_cached_tokens: 102, cache_read_tokens: None },
    FixtureCase { name: "k3-streams-text-with-max-effort.json", source: include_str!("fixtures/moonshot-chat/k3-streams-text-with-max-effort.json"), input_tokens: 101, output_tokens: 183, total_tokens: 284, reasoning_tokens: 168, non_cached_tokens: 0, cache_read_tokens: Some(101) },
    FixtureCase { name: "kimi-k2-6-streams-text-with-default-thinking.json", source: include_str!("fixtures/moonshot-chat/kimi-k2-6-streams-text-with-default-thinking.json"), input_tokens: 23, output_tokens: 255, total_tokens: 278, reasoning_tokens: 251, non_cached_tokens: 23, cache_read_tokens: None },
    FixtureCase { name: "kimi-k2-6-streams-text-with-disabled-thinking.json", source: include_str!("fixtures/moonshot-chat/kimi-k2-6-streams-text-with-disabled-thinking.json"), input_tokens: 23, output_tokens: 5, total_tokens: 28, reasoning_tokens: 1, non_cached_tokens: 23, cache_read_tokens: None },
    FixtureCase { name: "kimi-k2-6-streams-text-with-enabled-thinking.json", source: include_str!("fixtures/moonshot-chat/kimi-k2-6-streams-text-with-enabled-thinking.json"), input_tokens: 23, output_tokens: 277, total_tokens: 300, reasoning_tokens: 273, non_cached_tokens: 0, cache_read_tokens: Some(23) },
    FixtureCase { name: "kimi-k2-7-code-highspeed-streams-text-with-default-thinking.json", source: include_str!("fixtures/moonshot-chat/kimi-k2-7-code-highspeed-streams-text-with-default-thinking.json"), input_tokens: 23, output_tokens: 88, total_tokens: 111, reasoning_tokens: 84, non_cached_tokens: 23, cache_read_tokens: None },
    FixtureCase { name: "kimi-k2-7-code-streams-text-with-default-thinking.json", source: include_str!("fixtures/moonshot-chat/kimi-k2-7-code-streams-text-with-default-thinking.json"), input_tokens: 23, output_tokens: 184, total_tokens: 207, reasoning_tokens: 180, non_cached_tokens: 23, cache_read_tokens: None },
];

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn mock(
    body: Vec<u8>,
    content_type: &str,
) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let content_type = content_type.to_owned();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(headers.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
        stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}"), task)
}

async fn read_request(stream: &mut TcpStream) -> io::Result<Request> {
    let mut bytes = Vec::new();
    let mut chunk = [0_u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let head = std::str::from_utf8(&bytes[..position])
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
            let content_length = head
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>())
                .transpose()
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?
                .unwrap_or(0);
            break (header_end, content_length);
        }
        let count = stream.read(&mut chunk).await?;
        if count == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "request headers ended early",
            ));
        }
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + content_length {
        let count = stream.read(&mut chunk).await?;
        if count == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "request body ended early",
            ));
        }
        bytes.extend_from_slice(&chunk[..count]);
    }
    let head = std::str::from_utf8(&bytes[..header_end - 4])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    let mut lines = head.lines();
    let mut request_line = lines.next().unwrap_or_default().split_whitespace();
    let method = request_line.next().unwrap_or_default().to_owned();
    let target = request_line.next().unwrap_or_default().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(Request {
        method,
        target,
        headers,
        body,
    })
}

fn caller_for(request_body: &Value) -> Value {
    let mut caller = json!({
        "model":{"id":request_body["model"],"provider":"moonshotai","route":{"id":"moonshot-chat"}},
        "prompt":request_body["messages"][0]["content"],
        "generation":{"maxTokens":4096}
    });
    let mut options = Map::new();
    if let Some(effort) = request_body.get("reasoning_effort") {
        options.insert("reasoningEffort".into(), effort.clone());
    }
    if let Some(thinking) = request_body.get("thinking") {
        options.insert("thinking".into(), thinking.clone());
    }
    if !options.is_empty() {
        caller["providerOptions"] = Value::Object(options);
    }
    caller
}

fn response_frames(body: &str) -> (Vec<Value>, String, bool) {
    let mut frames = Vec::new();
    let mut reasoning = String::new();
    let mut done = false;
    for line in body.lines() {
        if let Some(data) = line.strip_prefix("data: ") {
            if data == "[DONE]" {
                done = true;
                continue;
            }
            let frame: Value = serde_json::from_str(data).unwrap();
            for choice in frame["choices"].as_array().into_iter().flatten() {
                if let Some(text) = choice["delta"]["reasoning_content"].as_str() {
                    reasoning.push_str(text);
                }
            }
            frames.push(frame);
        }
    }
    (frames, reasoning, done)
}

fn sse(frames: &[Value], done: bool) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
        body.extend_from_slice(b"\n\n");
    }
    if done {
        body.extend_from_slice(b"data: [DONE]\n\n");
    }
    body
}

async fn replay(caller: &Value, response_body: &str, content_type: &str) -> (Value, Request, bool) {
    let (base_url, server) = mock(response_body.as_bytes().to_vec(), content_type).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    (result, request, extra)
}

#[tokio::test(flavor = "current_thread")]
async fn nine_moonshot_streams_replay_usage_and_reasoning_without_reserialization() {
    for case in FIXTURES {
        let name = case.name;
        let fixture: Value = serde_json::from_str(case.source).unwrap();
        let interaction = &fixture["interactions"][0];
        let expected_body: Value =
            serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
        let response_body = interaction["response"]["body"].as_str().unwrap();
        let content_type = interaction["response"]["headers"]["content-type"]
            .as_str()
            .unwrap();
        let (frames, expected_reasoning, has_done) = response_frames(response_body);
        assert!(has_done, "recorded response is missing [DONE]: {name}");
        let caller = caller_for(&expected_body);
        let (result, request, extra) = replay(&caller, response_body, content_type).await;
        assert_eq!(request.method, "POST", "{name}");
        assert_eq!(request.target, "/v1/chat/completions", "{name}");
        assert_eq!(request.body, expected_body, "{name}");
        assert!(
            request.headers.iter().any(|(header, value)| {
                header == "content-type" && value.starts_with("application/json")
            }),
            "{name}"
        );
        assert!(
            !request
                .headers
                .iter()
                .any(|(header, _)| header == "authorization"),
            "{name}"
        );
        assert!(!extra, "multiple requests for {name}");
        assert_eq!(result["text"], "37887", "{name}");
        assert_eq!(
            result["finishReason"],
            json!({"normalized":"stop","raw":"stop"}),
            "{name}"
        );
        assert_eq!(result["usage"]["inputTokens"], case.input_tokens, "{name}");
        assert_eq!(
            result["usage"]["outputTokens"], case.output_tokens,
            "{name}"
        );
        assert_eq!(result["usage"]["totalTokens"], case.total_tokens, "{name}");
        assert_eq!(
            result["usage"]["reasoningTokens"], case.reasoning_tokens,
            "{name}"
        );
        assert_eq!(
            result["usage"]["nonCachedInputTokens"], case.non_cached_tokens,
            "{name}"
        );
        if let Some(cache_read) = case.cache_read_tokens {
            assert_eq!(
                result["usage"]["cacheReadInputTokens"], cache_read,
                "{name}"
            );
        } else {
            assert!(
                result["usage"].get("cacheReadInputTokens").is_none(),
                "{name}"
            );
        }
        assert!(
            result["usage"].get("cacheWriteInputTokens").is_none(),
            "{name}"
        );
        let raw_usage = frames
            .iter()
            .rev()
            .find_map(|frame| {
                frame
                    .get("usage")
                    .filter(|usage| usage.is_object())
                    .cloned()
            })
            .unwrap();
        assert_eq!(
            result["usage"]["providerMetadata"]["moonshot"], raw_usage,
            "{name}"
        );
        let assembled =
            opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        if name == "kimi-k2-6-streams-text-with-disabled-thinking.json" {
            assert!(assembled.get("reasoning").is_none(), "{name}");
            assert!(
                assembled["message"]["content"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .all(|part| part["type"] != "reasoning"),
                "{name}"
            );
        } else {
            assert_eq!(assembled["reasoning"], expected_reasoning, "{name}");
        }
        if name == "k3-streams-text-with-default-effort.json" {
            let response_without_done = response_body
                .strip_suffix("data: [DONE]\n\n")
                .expect("K3 recorded response must end with the exact [DONE] suffix");
            let (repeated, repeated_request, repeated_extra) =
                replay(&caller, response_without_done, content_type).await;
            assert_eq!(repeated_request.body, expected_body, "K3 EOF repeat");
            assert!(!repeated_extra);
            assert_eq!(repeated, result);
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn moonshot_model_defaults_options_auth_and_validation_are_public() {
    let response = sse(
        &[
            json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ],
        true,
    );

    for model_id in [
        "kimi-k2.6",
        "kimi-k2.7-code",
        "kimi-k2.7-code-highspeed",
        "kimi-k3",
        "future-model",
    ] {
        let caller = json!({
            "model":{"id":model_id,"provider":"moonshotai","route":{"id":"moonshot-chat"}},
            "prompt":"hello",
            "generation":{"maxTokens":100}
        });
        let (base_url, server) = mock(response.clone(), "text/event-stream").await;
        let _ = opencode_rust::openai_chat::generate(
            &format!("{base_url}/v1"),
            None,
            &caller,
            Duration::from_secs(3),
        )
        .await
        .unwrap();
        let (request, extra) = server.await.unwrap();
        assert_eq!(request.method, "POST");
        assert_eq!(request.target, "/v1/chat/completions");
        assert_eq!(request.body["model"], model_id);
        assert_eq!(request.body["max_tokens"], 100);
        for absent in [
            "thinking",
            "reasoning_effort",
            "store",
            "max_completion_tokens",
        ] {
            assert!(
                request.body.get(absent).is_none(),
                "{model_id} unexpectedly included {absent}"
            );
        }
        assert!(!extra);
    }

    let option_cases = [
        (
            json!({"thinking":{"type":"disabled"}}),
            "thinking",
            json!({"type":"disabled"}),
        ),
        (
            json!({"thinking":{"type":"enabled","keep":"all"}}),
            "thinking",
            json!({"type":"enabled","keep":"all"}),
        ),
        (
            json!({"thinking":{"type":"enabled","keep":null}}),
            "thinking",
            json!({"type":"enabled","keep":null}),
        ),
        (
            json!({"thinking":{"type":"future-mode"}}),
            "thinking",
            json!({"type":"future-mode"}),
        ),
        (
            json!({"reasoningEffort":"low"}),
            "reasoning_effort",
            json!("low"),
        ),
        (
            json!({"reasoningEffort":"high"}),
            "reasoning_effort",
            json!("high"),
        ),
        (
            json!({"reasoningEffort":"max"}),
            "reasoning_effort",
            json!("max"),
        ),
        (
            json!({"reasoningEffort":"future-effort"}),
            "reasoning_effort",
            json!("future-effort"),
        ),
    ];
    for (provider_options, wire_key, wire_value) in option_cases {
        let caller = json!({
            "model":{"id":"kimi-k3","provider":"moonshotai","route":{"id":"moonshot-chat"}},
            "prompt":"hello",
            "generation":{"maxTokens":100},
            "providerOptions":provider_options
        });
        let (base_url, server) = mock(response.clone(), "text/event-stream").await;
        let _ = opencode_rust::openai_chat::generate(
            &format!("{base_url}/v1"),
            None,
            &caller,
            Duration::from_secs(3),
        )
        .await
        .unwrap();
        let (request, extra) = server.await.unwrap();
        assert_eq!(request.body[wire_key], wire_value);
        assert!(!extra);
    }

    let mut invalid = json!({
        "model":{"id":"kimi-k3","provider":"moonshotai","route":{"id":"moonshot-chat"}},
        "prompt":"hello",
        "providerOptions":{"thinking":{"type":"enabled","keep":42}}
    });
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let error = opencode_rust::openai_chat::generate(
        &format!("http://{address}/v1"),
        None,
        &invalid,
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    assert_eq!(error.reason, "InvalidRequest");
    assert!(
        tokio::time::timeout(Duration::from_millis(200), listener.accept())
            .await
            .is_err()
    );

    invalid["providerOptions"] = json!({});
    invalid["headers"] = json!({"x-api-key":"SYNTHETIC_MINIMAX_HEADER_KEY"});
    let (base_url, server) = mock(response, "text/event-stream").await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &invalid,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    let api_keys = request
        .headers
        .iter()
        .filter(|(name, _)| name == "x-api-key")
        .map(|(_, value)| value.as_str())
        .collect::<Vec<_>>();
    assert_eq!(api_keys, ["SYNTHETIC_MINIMAX_HEADER_KEY"]);
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
}
