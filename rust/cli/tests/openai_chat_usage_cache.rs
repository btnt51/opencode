use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn base_caller() -> Value {
    json!({"model": {"id": "fixture"}, "prompt": "Hello"})
}

fn sse_body(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        if frame.as_str() == Some("[DONE]") {
            body.extend_from_slice(b"data: [DONE]\n\n");
        } else {
            body.extend_from_slice(b"data: ");
            body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
            body.extend_from_slice(b"\n\n");
        }
    }
    body
}

fn response_frames(text: &str, usage: Value) -> Vec<Value> {
    vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!({"choices": [], "usage": usage}),
        json!("[DONE]"),
    ]
}

async fn mock_openai(
    frames: Vec<Value>,
) -> (String, tokio::task::JoinHandle<(CapturedRequest, bool)>) {
    mock_body(sse_body(&frames)).await
}

async fn mock_body(body: Vec<u8>) -> (String, tokio::task::JoinHandle<(CapturedRequest, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        let _ = stream.write_all(&body).await;
        let _ = stream.shutdown().await;
        let extra_request = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra_request)
    });
    (format!("http://{address}/v1"), task)
}

async fn read_request(stream: &mut TcpStream) -> io::Result<CapturedRequest> {
    let mut bytes = Vec::new();
    let mut chunk = [0_u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let headers = std::str::from_utf8(&bytes[..position])
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
            let content_length = headers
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
    let text = std::str::from_utf8(&bytes[..header_end - 4])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    let mut lines = text.lines();
    let request_line = lines
        .next()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "request line missing"))?;
    let mut parts = request_line.split_whitespace();
    let method = parts.next().unwrap_or_default().to_owned();
    let target = parts.next().unwrap_or_default().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(CapturedRequest {
        method,
        target,
        headers,
        body,
    })
}

fn assert_http_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(
        request
            .headers
            .iter()
            .find(|(name, _)| name == "content-type")
            .map(|(_, value)| value.split(';').next().unwrap_or(value).trim()),
        Some("application/json")
    );
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
}

async fn generate_with_frames(caller: &Value, frames: Vec<Value>) -> (Value, CapturedRequest) {
    let (base_url, server) = mock_openai(frames).await;
    let result =
        opencode_rust::openai_chat::generate(&base_url, None, caller, Duration::from_secs(3))
            .await
            .unwrap();
    let (request, extra_request) = server.await.unwrap();
    assert_http_request(&request);
    assert!(!extra_request, "generate sent an additional HTTP request");
    (result, request)
}

fn assert_usage_fields(actual: &Value, expected: Value) {
    let usage = actual.get("usage").expect("usage is missing");
    for (key, value) in expected.as_object().unwrap() {
        assert_eq!(usage.get(key), Some(value), "usage field mismatch: {key}");
    }
}

#[tokio::test(flavor = "current_thread")]
async fn prompt_cache_key_requires_capability_and_cache_enabled() {
    let mut caller = base_caller();
    caller["model"]["capabilities"] = json!({"promptCacheKey": true});
    caller["promptCacheKey"] = json!("session_123");
    let usage = json!({"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2});
    let (result, request) =
        generate_with_frames(&caller, response_frames("Hello", usage.clone())).await;
    assert_eq!(
        request.body.get("prompt_cache_key"),
        Some(&json!("session_123"))
    );
    assert_eq!(result["text"], "Hello");

    let mut without_capability = base_caller();
    without_capability["promptCacheKey"] = json!("session_123");
    let (_, request) =
        generate_with_frames(&without_capability, response_frames("Hello", usage.clone())).await;
    assert!(request.body.get("prompt_cache_key").is_none());

    let mut cache_disabled = base_caller();
    cache_disabled["model"]["capabilities"] = json!({"promptCacheKey": true});
    cache_disabled["promptCacheKey"] = json!("session_123");
    cache_disabled["cache"] = json!("none");
    let (_, request) = generate_with_frames(&cache_disabled, response_frames("Hello", usage)).await;
    assert!(request.body.get("prompt_cache_key").is_none());
}

#[tokio::test(flavor = "current_thread")]
async fn xai_uses_grok_conversation_header_instead_of_prompt_cache_body() {
    let mut caller = base_caller();
    caller["model"]["provider"] = json!("xai");
    caller["model"]["route"] = json!({"id": "xai-chat"});
    caller["promptCacheKey"] = json!("session_123");
    let usage = json!({"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2});
    let (_, request) = generate_with_frames(&caller, response_frames("Hello", usage)).await;
    assert!(request.body.get("prompt_cache_key").is_none());
    let header_values = request
        .headers
        .iter()
        .filter(|(name, _)| name == "x-grok-conv-id")
        .map(|(_, value)| value.as_str())
        .collect::<Vec<_>>();
    assert_eq!(header_values, vec!["session_123"]);
}

#[tokio::test(flavor = "current_thread")]
async fn reasoning_usage_counts_preserve_total_tokens() {
    let first = json!({
        "prompt_tokens": 7,
        "completion_tokens": 2,
        "total_tokens": 62,
        "completion_tokens_details": {"reasoning_tokens": 53},
    });
    let (result, _) = generate_with_frames(&base_caller(), response_frames("Hello", first)).await;
    assert_usage_fields(
        &result,
        json!({"inputTokens": 7, "outputTokens": 55, "reasoningTokens": 53, "totalTokens": 62, "nonCachedInputTokens": 7}),
    );

    let second = json!({
        "prompt_tokens": 96,
        "completion_tokens": 50,
        "total_tokens": 146,
        "completion_tokens_details": {"reasoning_tokens": 35},
    });
    let (result, _) = generate_with_frames(&base_caller(), response_frames("Hello", second)).await;
    assert_usage_fields(
        &result,
        json!({"inputTokens": 96, "outputTokens": 50, "reasoningTokens": 35, "totalTokens": 146, "nonCachedInputTokens": 96}),
    );

    let first_top_level = json!({
        "prompt_tokens": 7,
        "completion_tokens": 2,
        "total_tokens": 62,
        "reasoning_tokens": 53,
    });
    let (result, _) =
        generate_with_frames(&base_caller(), response_frames("Hello", first_top_level)).await;
    assert_usage_fields(
        &result,
        json!({"inputTokens": 7, "outputTokens": 55, "reasoningTokens": 53, "totalTokens": 62, "nonCachedInputTokens": 7}),
    );

    let second_top_level = json!({
        "prompt_tokens": 96,
        "completion_tokens": 50,
        "total_tokens": 146,
        "reasoning_tokens": 35,
    });
    let (result, _) =
        generate_with_frames(&base_caller(), response_frames("Hello", second_top_level)).await;
    assert_usage_fields(
        &result,
        json!({"inputTokens": 96, "outputTokens": 50, "reasoningTokens": 35, "totalTokens": 146, "nonCachedInputTokens": 96}),
    );
}

#[tokio::test(flavor = "current_thread")]
async fn copilot_cost_and_negative_provider_cost_are_normalized_safely() {
    let raw = json!({"prompt_tokens": 5, "completion_tokens": 2});
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Hello"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!({"choices": [], "usage": raw.clone(), "copilot_usage": {
            "total_nano_aiu": 4_473_525_000_u64,
            "token_details": []
        }}),
        json!("[DONE]"),
    ];
    let (result, _) = generate_with_frames(&base_caller(), frames).await;
    assert_eq!(result["usage"]["cost"], json!(0.04473525));
    assert_eq!(result["usage"]["providerMetadata"]["openai"], raw);
    assert!(result["usage"]["providerMetadata"]
        .get("copilot_usage")
        .is_none());

    let negative = json!({
        "prompt_tokens": 5,
        "completion_tokens": 2,
        "cost": -1,
        "opencode": {"allowance": "lots"},
    });
    let (result, _) =
        generate_with_frames(&base_caller(), response_frames("Hello", negative.clone())).await;
    assert_eq!(result["text"], "Hello");
    assert_usage_fields(&result, json!({"inputTokens": 5, "outputTokens": 2}));
    assert!(result["usage"].get("cost").is_none());
    assert_eq!(result["usage"]["providerMetadata"]["openai"], negative);
}

#[tokio::test(flavor = "current_thread")]
async fn deepseek_reasoning_metadata_roundtrips_into_assistant_wire_message() {
    let raw_usage = json!({"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7});
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "", "reasoning_content": "thinking"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"content": "Hello"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!({"choices": [], "usage": raw_usage.clone()}),
        json!("[DONE]"),
    ];
    let mut caller = base_caller();
    caller["model"]["provider"] = json!("deepseek");
    let (result, _) = generate_with_frames(&caller, frames).await;
    assert_eq!(result["text"], "Hello");
    assert_eq!(
        result["usage"]["providerMetadata"],
        json!({"deepseek": raw_usage})
    );

    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    let reasoning_part = assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .find(|part| part.get("type").and_then(Value::as_str) == Some("reasoning"))
        .unwrap();
    assert_eq!(reasoning_part["text"], "thinking");
    assert_eq!(
        reasoning_part["providerMetadata"],
        json!({"deepseek": {"reasoningField": "reasoning_content"}})
    );

    let assistant = assembled["message"].clone();
    let mut next_caller = caller.clone();
    next_caller["messages"] = json!([assistant]);
    let next_usage = json!({"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2});
    let (next_result, request) =
        generate_with_frames(&next_caller, response_frames("Next", next_usage)).await;
    assert_eq!(next_result["text"], "Next");
    assert_eq!(
        request.body["messages"],
        json!([
            {"role": "assistant", "content": "Hello", "reasoning_content": "thinking"}
        ])
    );
}

#[test]
fn from_events_preserves_reasoning_order_and_finish_usage_precedence() {
    let events = vec![
        json!({"type": "reasoning-start", "id": "r1"}),
        json!({"type": "reasoning-delta", "id": "r1", "text": "I should "}),
        json!({"type": "text-start", "id": "t1"}),
        json!({"type": "reasoning-delta", "id": "r1", "text": "compare..."}),
        json!({"type": "reasoning-end", "id": "r1", "providerMetadata": {"anthropic": {"signature": "sig"}}}),
        json!({"type": "text-delta", "id": "t1", "text": "Answer"}),
        json!({"type": "text-end", "id": "t1"}),
        json!({"type": "finish", "reason": {"normalized": "stop"}, "usage": {"outputTokens": 5}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&events).unwrap();
    assert_eq!(result["events"], json!(events));
    assert_eq!(result["text"], "Answer");
    assert_eq!(result["finishReason"], json!({"normalized": "stop"}));
    assert_eq!(result["usage"], json!({"outputTokens": 5}));
    assert_eq!(result["message"]["role"], "assistant");
    assert_eq!(
        result["message"]["content"],
        json!([
            {"type": "reasoning", "text": "I should compare...", "providerMetadata": {"anthropic": {"signature": "sig"}}},
            {"type": "text", "text": "Answer"}
        ])
    );

    let with_finish_usage = vec![
        json!({"type": "step-finish", "index": 0, "reason": {"normalized": "stop"}, "usage": {"inputTokens": 3}}),
        json!({"type": "finish", "reason": {"normalized": "stop"}, "usage": {"outputTokens": 2}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&with_finish_usage).unwrap();
    assert_eq!(result["usage"], json!({"outputTokens": 2}));

    let without_finish_usage = vec![
        json!({"type": "step-finish", "index": 0, "reason": {"normalized": "stop"}, "usage": {"inputTokens": 3}}),
        json!({"type": "finish", "reason": {"normalized": "stop"}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&without_finish_usage).unwrap();
    assert_eq!(result["usage"], json!({"inputTokens": 3}));
}

#[tokio::test(flavor = "current_thread")]
async fn nested_and_top_level_cache_counters_are_mapped_without_synthetic_zeros() {
    let nested = json!({
        "prompt_tokens": 100,
        "completion_tokens": 9,
        "total_tokens": 109,
        "prompt_tokens_details": {"cached_tokens": 20, "cache_write_tokens": 10},
        "completion_tokens_details": {"reasoning_tokens": 2},
    });
    let (result, _) =
        generate_with_frames(&base_caller(), response_frames("Hello", nested.clone())).await;
    assert_usage_fields(
        &result,
        json!({
            "inputTokens": 100, "outputTokens": 9, "totalTokens": 109,
            "nonCachedInputTokens": 70, "cacheReadInputTokens": 20,
            "cacheWriteInputTokens": 10, "reasoningTokens": 2,
        }),
    );
    assert_eq!(result["usage"]["providerMetadata"]["openai"], nested);

    for (field, value, normalized, non_cached) in [
        ("prompt_cache_hit_tokens", 20, "cacheReadInputTokens", 80),
        ("cached_tokens", 21, "cacheReadInputTokens", 79),
        ("cache_read_input_tokens", 22, "cacheReadInputTokens", 78),
        (
            "cache_created_input_tokens",
            10,
            "cacheWriteInputTokens",
            90,
        ),
    ] {
        let mut raw = json!({"prompt_tokens": 100, "completion_tokens": 9, "total_tokens": 109});
        raw[field] = json!(value);
        let (result, _) =
            generate_with_frames(&base_caller(), response_frames("Hello", raw.clone())).await;
        assert_eq!(
            result["usage"][normalized],
            json!(value),
            "counter mapping: {field}"
        );
        assert_eq!(result["usage"]["nonCachedInputTokens"], json!(non_cached));
        assert_eq!(result["usage"]["providerMetadata"]["openai"], raw);
    }

    let sparse = json!({"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7});
    let (result, _) =
        generate_with_frames(&base_caller(), response_frames("Hello", sparse.clone())).await;
    assert_eq!(result["usage"]["inputTokens"], 5);
    assert_eq!(result["usage"]["nonCachedInputTokens"], 5);
    assert_eq!(result["usage"]["outputTokens"], 2);
    assert_eq!(result["usage"]["totalTokens"], 7);
    for absent in [
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "reasoningTokens",
    ] {
        assert!(
            result["usage"].get(absent).is_none(),
            "missing counter became present: {absent}"
        );
    }
    assert_eq!(result["usage"]["providerMetadata"]["openai"], sparse);
}
