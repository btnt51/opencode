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

async fn serve(response: Vec<u8>) -> (String, tokio::task::JoinHandle<(CapturedRequest, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await;
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            response.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        stream.write_all(&response).await.unwrap();
        let _ = stream.shutdown().await;
        let extra = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}/v1"), task)
}

fn base_caller() -> Value {
    json!({
        "model":{
            "id":"fixture-model",
            "provider":"neutral-fixture",
            "route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}
        },
        "prompt":"Hello",
        "promptCacheKey":"neutral-cache"
    })
}

fn expected_body(prompt_cache_key: bool) -> Value {
    let mut body = json!({
        "model":"fixture-model",
        "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Hello"}]}],
        "stream":true,
        "store":false,
        "include":["reasoning.encrypted_content"]
    });
    if prompt_cache_key {
        body["prompt_cache_key"] = json!("neutral-cache");
    }
    body
}

fn simple_frames(raw_usage: Value) -> Vec<Value> {
    vec![
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_1"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_1","delta":"Hello"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_1"}}),
        json!({"type":"response.completed","response":{"id":"resp_1","usage":raw_usage}}),
    ]
}

async fn generate(caller: &Value, raw_usage: Value, expect_cache_key: bool) -> Value {
    let expected_body = expected_body(expect_cache_key);
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), caller).unwrap();
    assert_eq!(prepared["http"]["body"], expected_body);

    let (base, server) = serve(sse(&simple_frames(raw_usage))).await;
    let result = openai_responses::generate(&base, Some(API_KEY), caller, Duration::from_secs(10))
        .await
        .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(request.body, prepared["http"]["body"]);
    assert_eq!(request.body, expected_body);
    result
}

#[tokio::test(flavor = "current_thread")]
async fn open_responses_cache_key_and_usage_projections_preserve_raw_usage() {
    let baseline = base_caller();
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &baseline)
            .unwrap();
    assert_eq!(prepared["http"]["body"], expected_body(true));
    assert_eq!(
        prepared["http"]["body"]["prompt_cache_key"],
        "neutral-cache"
    );

    let raw = json!({
        "input_tokens":5,
        "output_tokens":2,
        "total_tokens":7,
        "input_tokens_details":{"cached_tokens":1,"cache_write_tokens":2},
        "output_tokens_details":{"reasoning_tokens":0},
        "cost":0,
        "opencode":{"allowance":0.0042}
    });
    let result = generate(&baseline, raw.clone(), true).await;
    assert_eq!(result["text"], "Hello");
    let usage = &result["usage"];
    assert_eq!(usage["inputTokens"], 5);
    assert_eq!(usage["nonCachedInputTokens"], 2);
    assert_eq!(usage["cacheReadInputTokens"], 1);
    assert_eq!(usage["cacheWriteInputTokens"], 2);
    assert_eq!(usage["outputTokens"], 2);
    assert_eq!(usage["reasoningTokens"], 0);
    assert_eq!(usage["totalTokens"], 7);
    assert_eq!(usage["cost"].as_f64(), Some(0.0));
    assert_eq!(usage["providerMetadata"]["openresponses"], raw);

    let events = result["events"].as_array().unwrap();
    for event_type in ["step-finish", "finish"] {
        let event = events
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["usage"], *usage);
        assert_eq!(
            event["providerMetadata"],
            json!({"openresponses":{"responseId":"resp_1"}})
        );
    }
    let assembled = openai_chat::from_events(events).unwrap();
    assert_eq!(assembled["text"], "Hello");
    assert_eq!(assembled["usage"], *usage);

    let zero_raw = json!({
        "input_tokens":0,
        "output_tokens":0,
        "total_tokens":0,
        "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":0},
        "output_tokens_details":{"reasoning_tokens":0}
    });
    let mut cache_disabled = baseline.clone();
    cache_disabled["cache"] = json!("none");
    let disabled_prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &cache_disabled)
            .unwrap();
    assert_eq!(disabled_prepared["http"]["body"], expected_body(false));
    assert!(disabled_prepared["http"]["body"]
        .get("prompt_cache_key")
        .is_none());
    let zero_result = generate(&cache_disabled, zero_raw.clone(), false).await;
    assert_eq!(zero_result["text"], "Hello");
    let zero_usage = &zero_result["usage"];
    for field in [
        "inputTokens",
        "nonCachedInputTokens",
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "outputTokens",
        "reasoningTokens",
        "totalTokens",
    ] {
        assert_eq!(zero_usage[field], 0, "zero counter {field}");
    }
    assert!(zero_usage.get("cost").is_none());
    assert_eq!(zero_usage["providerMetadata"]["openresponses"], zero_raw);

    let mut capability_disabled = baseline;
    capability_disabled["model"]["capabilities"] = json!({"promptCacheKey":false});
    let capability_prepared = openai_responses::prepare_request(
        "http://127.0.0.1:1/v1",
        Some(API_KEY),
        &capability_disabled,
    )
    .unwrap();
    assert_eq!(capability_prepared["http"]["body"], expected_body(false));
    assert!(capability_prepared["http"]["body"]
        .get("prompt_cache_key")
        .is_none());
    let sparse_raw = json!({"input_tokens":5,"output_tokens":2,"total_tokens":7});
    let sparse_result = generate(&capability_disabled, sparse_raw.clone(), false).await;
    assert_eq!(sparse_result["text"], "Hello");
    let sparse_usage = &sparse_result["usage"];
    assert_eq!(sparse_usage["inputTokens"], 5);
    assert_eq!(sparse_usage["nonCachedInputTokens"], 5);
    assert_eq!(sparse_usage["outputTokens"], 2);
    assert_eq!(sparse_usage["totalTokens"], 7);
    for field in [
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "reasoningTokens",
        "cost",
    ] {
        assert!(sparse_usage.get(field).is_none(), "sparse field {field}");
    }
    assert_eq!(
        sparse_usage["providerMetadata"]["openresponses"],
        sparse_raw
    );
}
