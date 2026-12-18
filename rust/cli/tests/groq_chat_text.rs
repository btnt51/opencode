use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const FIXTURE: &str = include_str!("fixtures/groq-chat/streams-text-with-usage.json");

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn fixture() -> Value {
    serde_json::from_str(FIXTURE).unwrap()
}

async fn mock(body: Vec<u8>) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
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

fn assert_post(request: &Request, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/openai/v1/chat/completions");
    assert_eq!(request.body, *expected_body);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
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

fn base_groq(model_id: &str) -> Value {
    json!({
        "model":{"id":model_id,"provider":"groq","route":{"id":"groq-chat"}},
        "prompt":"Reply with exactly one word: hello",
        "generation":{"maxTokens":512},
        "providerOptions":{"reasoningEffort":"low","includeReasoning":false,"serviceTier":"on_demand","user":"recorded-test"}
    })
}

async fn send(caller: &Value, response: Vec<u8>) -> (Value, Request, bool) {
    let (base_url, server) = mock(response).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    (result, request, extra)
}

fn frames_from_body(body: &str) -> (Vec<Value>, bool) {
    let mut frames = Vec::new();
    let mut has_done = false;
    for line in body.lines() {
        if let Some(data) = line.strip_prefix("data: ") {
            if data == "[DONE]" {
                has_done = true;
            } else {
                frames.push(serde_json::from_str(data).unwrap());
            }
        }
    }
    (frames, has_done)
}

#[tokio::test(flavor = "current_thread")]
async fn groq_recorded_stream_replays_with_sentinel_and_eof() {
    let fixture = fixture();
    let interaction = &fixture["interactions"][0];
    let expected_body: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let recorded_response = interaction["response"]["body"].as_str().unwrap();
    let (frames, has_done) = frames_from_body(recorded_response);
    assert!(has_done);

    let (result, request, extra) = send(
        &base_groq("openai/gpt-oss-20b"),
        recorded_response.as_bytes().to_vec(),
    )
    .await;
    assert_post(&request, &expected_body);
    assert!(!extra);
    assert_eq!(result["text"], "hello");
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert_eq!(result["usage"]["inputTokens"], 78);
    assert_eq!(result["usage"]["outputTokens"], 20);
    assert_eq!(result["usage"]["totalTokens"], 98);
    assert_eq!(result["usage"]["nonCachedInputTokens"], 78);
    assert_eq!(result["usage"]["reasoningTokens"], 10);
    assert_eq!(
        result["usage"]["providerMetadata"]["groq"],
        frames.last().unwrap()["usage"]
    );
    assert!(result["usage"].get("cacheReadInputTokens").is_none());
    assert!(result["usage"].get("cacheWriteInputTokens").is_none());
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert!(assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .all(|part| part["type"] != "reasoning"));

    let without_done = recorded_response.strip_suffix("data: [DONE]\n\n").unwrap();
    let (without_sentinel, request, extra) = send(
        &base_groq("openai/gpt-oss-20b"),
        without_done.as_bytes().to_vec(),
    )
    .await;
    assert_post(&request, &expected_body);
    assert!(!extra);
    assert_eq!(without_sentinel, result);
}

#[tokio::test(flavor = "current_thread")]
async fn groq_options_use_route_wrapper_and_caller_precedence() {
    let caller = json!({
        "model":{
            "id":"qwen/qwen3.6-27b",
            "provider":"custom-groq",
            "route":{"id":"groq-chat"},
            "options":{
                "providerOptions":{"reasoningEffort":"default","parallelToolCalls":true,"serviceTier":"flex","user":"test-user"},
                "headers":{"x-client":"test"},
                "http":{"body":{"custom":"value"}}
            }
        },
        "prompt":"hello",
        "providerOptions":{"parallelToolCalls":false,"includeReasoning":false},
        "tools":[{"type":"function","function":{"name":"lookup","parameters":{"type":"object"}}}]
    });
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (base_url, server) = mock(sse(&frames, true)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.target, "/openai/v1/chat/completions");
    assert_eq!(request.body["model"], "qwen/qwen3.6-27b");
    assert_eq!(request.body["reasoning_effort"], "default");
    assert_eq!(request.body["reasoning_format"], "parsed");
    assert_eq!(request.body["parallel_tool_calls"], false);
    assert_eq!(request.body["service_tier"], "flex");
    assert_eq!(request.body["user"], "test-user");
    assert_eq!(request.body["custom"], "value");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "x-client" && value == "test"));
    for key in [
        "include_reasoning",
        "reasoningEffort",
        "parallelToolCalls",
        "serviceTier",
        "includeReasoning",
    ] {
        assert!(
            request.body.get(key).is_none(),
            "unexpected option key {key}"
        );
    }
    assert_eq!(result["text"], "ok");
}

#[tokio::test(flavor = "current_thread")]
async fn groq_tool_choice_and_absent_tools_control_parallel_calls() {
    let base_model =
        json!({"id":"openai/gpt-oss-20b","provider":"groq","route":{"id":"groq-chat"}});
    let with_tools = json!({
        "model":base_model,
        "prompt":"lookup",
        "tools":[{"type":"function","function":{"name":"lookup","parameters":{"type":"object"}}}],
        "toolChoice":{"type":"auto","disableParallelToolUse":true}
    });
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (base_url, server) = mock(sse(&frames, true)).await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        &with_tools,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["parallel_tool_calls"], false);
    assert!(request.body["tools"].is_array());

    let without_tools = json!({
        "model":{"id":"openai/gpt-oss-20b","provider":"groq","route":{"id":"groq-chat"}},
        "prompt":"hello",
        "providerOptions":{"parallelToolCalls":true}
    });
    let (base_url, server) = mock(sse(&frames, true)).await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        &without_tools,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert!(request.body.get("tools").is_none());
    assert!(request.body.get("parallel_tool_calls").is_none());
}

#[tokio::test(flavor = "current_thread")]
async fn groq_gpt_oss_history_uses_reasoning_without_reasoning_content() {
    let caller = json!({
        "model":{"id":"openai/gpt-oss-20b","provider":"groq","route":{"id":"groq-chat"}},
        "messages":[
            {"role":"user","content":"Think"},
            {"role":"assistant","content":[{"type":"reasoning","text":"Thinking"},{"type":"text","text":"Answer"}]},
            {"role":"user","content":"Again"},
            {"role":"assistant","content":"Answer only"},
            {"role":"user","content":"Continue"}
        ],
        "providerOptions":{"reasoningEffort":"low","includeReasoning":false}
    });
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (base_url, server) = mock(sse(&frames, true)).await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["reasoning_effort"], "low");
    assert_eq!(request.body["include_reasoning"], false);
    assert!(request.body.get("reasoning_format").is_none());
    assert_eq!(
        request.body["messages"],
        json!([
            {"role":"user","content":"Think"},
            {"role":"assistant","content":"Answer","reasoning":"Thinking"},
            {"role":"user","content":"Again"},
            {"role":"assistant","content":"Answer only"},
            {"role":"user","content":"Continue"}
        ])
    );
    assert!(request.body["messages"][1]
        .get("reasoning_content")
        .is_none());
    assert!(request.body["messages"][3].get("reasoning").is_none());
}

#[tokio::test(flavor = "current_thread")]
async fn groq_gpt_oss_models_do_not_synthesize_reasoning_defaults() {
    for model_id in [
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-safeguard-20b",
    ] {
        let caller = json!({
            "model":{"id":model_id,"provider":"groq","route":{"id":"groq-chat"}},
            "prompt":"hello"
        });
        let frames = vec![
            json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ];
        let (base_url, server) = mock(sse(&frames, true)).await;
        let _ = opencode_rust::openai_chat::generate(
            &format!("{base_url}/openai/v1"),
            None,
            &caller,
            Duration::from_secs(3),
        )
        .await
        .unwrap();
        let (request, extra) = server.await.unwrap();
        assert!(!extra);
        assert_eq!(request.body["model"], model_id);
        assert!(request.body.get("reasoning_format").is_none());
        assert!(request.body.get("include_reasoning").is_none());
    }
}

#[tokio::test(flavor = "current_thread")]
async fn invalid_groq_options_fail_before_network() {
    let invalid = [
        json!({"model":{"id":"openai/gpt-oss-20b","provider":"groq","route":{"id":"groq-chat"}},"prompt":"x","providerOptions":{"includeReasoning":"false"}}),
        json!({"model":{"id":"openai/gpt-oss-20b","provider":"groq","route":{"id":"groq-chat"}},"prompt":"x","providerOptions":{"user":7}}),
    ];
    for caller in invalid {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let error = opencode_rust::openai_chat::generate(
            &format!("http://{address}/openai/v1"),
            None,
            &caller,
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
    }
}
