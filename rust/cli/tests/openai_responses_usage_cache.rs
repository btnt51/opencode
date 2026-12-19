use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::io::Write;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const API_KEY: &str = "test";
const GPT_62_FIXTURE: &str =
    include_str!("fixtures/openai-responses/caches-the-system-prompt-on-gpt-6-2-sol.json");
const GPT_41_FIXTURE: &str =
    include_str!("fixtures/openai-responses/reports-cached-tokens-on-identical-second-call.json");
const GPT_62_SHA256: &str = "eb063eb0e0c406673dd73f87bee692c6a4e0498a2dbf5472f3036026f425a7a6";
const GPT_41_SHA256: &str = "19ccc540e3c9cf82cba304ce987bb3576e5c1cc8dfce5ead8361839a5bc3a57e";

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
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

fn recorded_frames(body: &str) -> Vec<Value> {
    body.split("\n\n")
        .filter_map(|block| block.lines().find_map(|line| line.strip_prefix("data: ")))
        .filter(|data| *data != "[DONE]")
        .map(|data| serde_json::from_str(data).unwrap())
        .collect()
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

async fn serve(
    responses: Vec<Vec<u8>>,
) -> (
    String,
    tokio::task::JoinHandle<(Vec<CapturedRequest>, bool)>,
) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let mut requests = Vec::new();
        for body in responses {
            let (mut stream, _) = listener.accept().await.unwrap();
            let request = read_request(&mut stream).await;
            let header = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            );
            stream.write_all(header.as_bytes()).await.unwrap();
            stream.write_all(&body).await.unwrap();
            let _ = stream.shutdown().await;
            requests.push(request);
        }
        let extra = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        (requests, extra)
    });
    (format!("http://{address}/v1"), server)
}

fn check_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "authorization" && value == &format!("Bearer {API_KEY}") }));
}

fn prompt_cache_caller() -> Value {
    json!({
        "model":{"id":"gpt-4.1-mini", "provider":"openai", "route":{"id":"openai-responses"}},
        "prompt":"no cache",
        "promptCacheKey":"request_cache"
    })
}

fn simple_text_frames(text: &str) -> Vec<Value> {
    vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_simple"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_simple", "delta":text}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_simple"}}),
        json!({"type":"response.completed", "response":{"id":"resp_simple"}}),
    ]
}

async fn generate_and_capture(caller: &Value, response: Vec<u8>) -> (Value, Value) {
    let (base, server) = serve(vec![response]).await;
    let result = openai_responses::generate(&base, Some(API_KEY), caller, Duration::from_secs(10))
        .await
        .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0]);
    (result, requests[0].body.clone())
}

#[tokio::test(flavor = "current_thread")]
async fn prompt_cache_key_is_sent_unless_cache_or_model_capability_disables_it() {
    let original = prompt_cache_caller();
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &original)
            .unwrap();
    assert_eq!(
        prepared["http"]["body"]["prompt_cache_key"],
        "request_cache"
    );
    let (result, sent_body) =
        generate_and_capture(&original, sse(&simple_text_frames("Hello"))).await;
    assert_eq!(sent_body, prepared["http"]["body"]);
    assert_eq!(sent_body["prompt_cache_key"], "request_cache");
    assert_eq!(result["text"], "Hello");

    let mut cache_disabled = original.clone();
    cache_disabled["cache"] = json!("none");
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &cache_disabled)
            .unwrap();
    assert!(prepared["http"]["body"].get("prompt_cache_key").is_none());
    let (_, sent_body) =
        generate_and_capture(&cache_disabled, sse(&simple_text_frames("Hello"))).await;
    assert!(sent_body.get("prompt_cache_key").is_none());

    let mut capability_disabled = original.clone();
    capability_disabled["model"]["capabilities"] = json!({"promptCacheKey":false});
    let prepared = openai_responses::prepare_request(
        "http://127.0.0.1:1/v1",
        Some(API_KEY),
        &capability_disabled,
    )
    .unwrap();
    assert!(prepared["http"]["body"].get("prompt_cache_key").is_none());
    let (_, sent_body) =
        generate_and_capture(&capability_disabled, sse(&simple_text_frames("Hello"))).await;
    assert!(sent_body.get("prompt_cache_key").is_none());

    assert_eq!(original["promptCacheKey"], "request_cache");
    let (result, sent_body) =
        generate_and_capture(&original, sse(&simple_text_frames("Hello"))).await;
    assert_eq!(sent_body["prompt_cache_key"], "request_cache");
    assert_eq!(result["text"], "Hello");
}

fn usage_options_caller() -> Value {
    json!({
        "model":{"id":"gpt-5.2", "provider":"openai", "route":{"id":"openai-responses"}},
        "prompt":"think",
        "promptCacheKey":"session_123",
        "generation":{"presencePenalty":0.25, "frequencyPenalty":-0.25},
        "toolChoice":"none",
        "tools":[
            {"name":"read", "description":"Read a file", "inputSchema":{"type":"object"}},
            {"name":"grep", "description":"Search files", "inputSchema":{"type":"object"}}
        ],
        "providerOptions":{
            "reasoningEffort":"high",
            "reasoningSummary":"auto",
            "include":["reasoning.encrypted_content"],
            "metadata":{"environment":"test", "tenant":"acme"},
            "safetyIdentifier":"user_123",
            "streamOptions":{"includeObfuscation":false},
            "topLogprobs":5,
            "truncation":"disabled",
            "allowedTools":{"toolNames":["read", "grep"], "mode":"required"},
            "maxToolCalls":4,
            "parallelToolCalls":false
        }
    })
}

fn usage_options_expected() -> Value {
    json!({
        "store":false,
        "prompt_cache_key":"session_123",
        "include":["reasoning.encrypted_content"],
        "reasoning":{"effort":"high", "summary":"auto"},
        "metadata":{"environment":"test", "tenant":"acme"},
        "safety_identifier":"user_123",
        "stream_options":{"include_obfuscation":false},
        "top_logprobs":5,
        "presence_penalty":0.25,
        "frequency_penalty":-0.25,
        "truncation":"disabled",
        "tool_choice":{"type":"allowed_tools", "mode":"required", "tools":[
            {"type":"function", "name":"read"},
            {"type":"function", "name":"grep"}
        ]},
        "max_tool_calls":4,
        "parallel_tool_calls":false
    })
}

#[tokio::test(flavor = "current_thread")]
async fn responses_provider_options_map_into_prepared_and_sent_body_without_text() {
    let caller = usage_options_caller();
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    assert!(prepared["http"]["body"].get("text").is_none());
    for (field, expected) in usage_options_expected().as_object().unwrap() {
        assert_eq!(
            prepared["http"]["body"].get(field),
            Some(expected),
            "prepared field {field}"
        );
    }

    let (result, sent_body) =
        generate_and_capture(&caller, sse(&simple_text_frames("Hello"))).await;
    assert_eq!(sent_body, prepared["http"]["body"]);
    assert!(sent_body.get("text").is_none());
    for (field, expected) in usage_options_expected().as_object().unwrap() {
        assert_eq!(sent_body.get(field), Some(expected), "wire field {field}");
    }
    assert_eq!(result["text"], "Hello");
}

fn openai_terminal_usage() -> Value {
    json!({
        "input_tokens":5,
        "input_tokens_details":{"cached_tokens":1, "cache_write_tokens":2},
        "output_tokens":2,
        "output_tokens_details":{"reasoning_tokens":0},
        "total_tokens":7
    })
}

fn normalized_usage() -> Value {
    json!({
        "inputTokens":5,
        "outputTokens":2,
        "nonCachedInputTokens":2,
        "cacheReadInputTokens":1,
        "cacheWriteInputTokens":2,
        "reasoningTokens":0,
        "totalTokens":7,
        "providerMetadata":{"openai":openai_terminal_usage()}
    })
}

fn usage_stream_frames(usage: Value) -> Vec<Value> {
    vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_1"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_1", "delta":"Hello"}),
        json!({"type":"response.output_text.delta", "item_id":"msg_1", "delta":"!"}),
        json!({"type":"response.completed", "response":{"id":"resp_1", "service_tier":"default", "usage":usage}}),
    ]
}

fn check_event_usages(result: &Value, usage: &Value) {
    assert_eq!(result["usage"], *usage);
    let events = result["events"].as_array().unwrap();
    for event_type in ["step-finish", "finish"] {
        let event = events
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["usage"], *usage, "{event_type} usage");
    }
    let assembled = openai_chat::from_events(events).unwrap();
    assert_eq!(assembled["text"], result["text"]);
    assert_eq!(assembled["usage"], *usage);
    assert_eq!(assembled["events"], result["events"]);
}

#[tokio::test(flavor = "current_thread")]
async fn responses_cache_usage_flows_through_result_finish_reducer_and_terminal_metadata() {
    let raw = openai_terminal_usage();
    let (result, _) = generate_and_capture(
        &prompt_cache_caller(),
        sse(&usage_stream_frames(raw.clone())),
    )
    .await;
    assert_eq!(result["text"], "Hello!");
    let normalized = normalized_usage();
    check_event_usages(&result, &normalized);
    assert_eq!(
        result["events"]
            .as_array()
            .unwrap()
            .iter()
            .map(|event| event["type"].as_str().unwrap_or_default())
            .collect::<Vec<_>>(),
        vec![
            "step-start",
            "text-start",
            "text-delta",
            "text-delta",
            "text-end",
            "step-finish",
            "finish"
        ]
    );
    assert_eq!(
        result["events"][5]["usage"]["providerMetadata"]["openai"],
        raw
    );
    assert_eq!(
        result["events"][6]["usage"]["providerMetadata"]["openai"],
        raw
    );
    let terminal_metadata = json!({"openai":{"responseId":"resp_1", "serviceTier":"default"}});
    assert_eq!(result["events"][5]["providerMetadata"], terminal_metadata);
    assert_eq!(result["events"][6]["providerMetadata"], terminal_metadata);
}

#[tokio::test(flavor = "current_thread")]
async fn zero_cost_usage_retains_full_raw_openai_metadata_without_synthetic_counters() {
    let raw = json!({"input_tokens":5,"output_tokens":2,"cost":0,"opencode":{"allowance":0.0042}});
    let frames = vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_cost"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_cost", "delta":"Cost"}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_cost"}}),
        json!({"type":"response.completed", "response":{"id":"resp_cost", "usage":raw}}),
    ];
    let (result, _) = generate_and_capture(&prompt_cache_caller(), sse(&frames)).await;
    assert_eq!(result["text"], "Cost");
    assert_eq!(result["usage"]["inputTokens"], 5);
    assert_eq!(result["usage"]["nonCachedInputTokens"], 5);
    assert_eq!(result["usage"]["outputTokens"], 2);
    assert_eq!(result["usage"]["totalTokens"], 7);
    assert_eq!(result["usage"]["cost"].as_f64(), Some(0.0));
    assert_eq!(result["usage"]["providerMetadata"]["openai"], raw);
    for field in [
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "reasoningTokens",
    ] {
        assert!(
            result["usage"].get(field).is_none(),
            "synthetic counter {field}"
        );
    }
}

fn caller_from_recorded_body(body: &Value) -> Value {
    let input = body["input"].as_array().unwrap();
    let system = input
        .iter()
        .find(|item| item["role"] == "developer")
        .unwrap()["content"]
        .clone();
    let prompt =
        input.iter().find(|item| item["role"] == "user").unwrap()["content"][0]["text"].clone();
    let mut caller = json!({
        "model":{"id":body["model"], "provider":"openai", "route":{"id":"openai-responses"}},
        "system":system,
        "prompt":prompt,
        "promptCacheKey":body["prompt_cache_key"],
        "generation":{"maxTokens":body["max_output_tokens"]},
        "providerOptions":{"include":body["include"]}
    });
    if body["model"] == "gpt-6.2-sol" {
        caller["providerOptions"]["reasoningEffort"] = json!("low");
    } else {
        caller["generation"]["temperature"] = body["temperature"].clone();
    }
    caller
}

fn check_record_usage(result: &Value, raw: &Value, expected: [u64; 7]) {
    let fields = [
        "inputTokens",
        "nonCachedInputTokens",
        "cacheReadInputTokens",
        "cacheWriteInputTokens",
        "outputTokens",
        "totalTokens",
        "reasoningTokens",
    ];
    for (field, value) in fields.into_iter().zip(expected) {
        assert_eq!(
            result["usage"].get(field),
            Some(&json!(value)),
            "usage {field}"
        );
    }
    assert_eq!(result["usage"]["providerMetadata"]["openai"], *raw);
    let events = result["events"].as_array().unwrap();
    for event_type in ["step-finish", "finish"] {
        let event = events
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["usage"], result["usage"]);
    }
    let assembled = openai_chat::from_events(events).unwrap();
    assert_eq!(assembled["usage"], result["usage"]);
    assert_eq!(assembled["text"], result["text"]);
}

async fn run_recorded_cache_fixture(fixture: &str, expected_text: &str, usages: [[u64; 7]; 2]) {
    let fixture: Value = serde_json::from_str(fixture).unwrap();
    let interactions = fixture["interactions"].as_array().unwrap();
    let expected_body: Value =
        serde_json::from_str(interactions[0]["request"]["body"].as_str().unwrap()).unwrap();
    let caller = caller_from_recorded_body(&expected_body);
    let responses = interactions
        .iter()
        .map(|interaction| {
            let frames = recorded_frames(interaction["response"]["body"].as_str().unwrap());
            sse(&frames)
        })
        .collect();
    let raw_usages = interactions
        .iter()
        .map(|interaction| {
            recorded_frames(interaction["response"]["body"].as_str().unwrap())
                .into_iter()
                .find(|frame| frame["type"] == "response.completed")
                .unwrap()["response"]["usage"]
                .clone()
        })
        .collect::<Vec<_>>();
    let (base, server) = serve(responses).await;
    for index in 0..2 {
        let result =
            openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
                .await
                .unwrap();
        assert_eq!(result["text"], expected_text);
        check_record_usage(&result, &raw_usages[index], usages[index]);
    }
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for (index, request) in requests.iter().enumerate() {
        check_request(request);
        let body: Value =
            serde_json::from_str(interactions[index]["request"]["body"].as_str().unwrap()).unwrap();
        assert_eq!(request.body, body);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn recorded_responses_cache_calls_reuse_the_same_system_and_user_input() {
    run_recorded_cache_fixture(
        GPT_62_FIXTURE,
        "Hi!",
        [
            [4764, 3, 0, 4761, 6, 4770, 0],
            [4764, 3, 4761, 0, 6, 4770, 0],
        ],
    )
    .await;
    run_recorded_cache_fixture(
        GPT_41_FIXTURE,
        "Hi.",
        [
            [4765, 4765, 0, 0, 3, 4768, 0],
            [4765, 157, 4608, 0, 3, 4768, 0],
        ],
    )
    .await;
}

#[test]
fn recorded_usage_fixture_sha256_is_pinned() {
    for (fixture, expected) in [
        (GPT_62_FIXTURE, GPT_62_SHA256),
        (GPT_41_FIXTURE, GPT_41_SHA256),
    ] {
        let mut child = std::process::Command::new("sha256sum")
            .stdin(std::process::Stdio::piped())
            .stdout(std::process::Stdio::piped())
            .spawn()
            .expect("sha256sum is available in the test environment");
        child
            .stdin
            .as_mut()
            .unwrap()
            .write_all(fixture.as_bytes())
            .unwrap();
        drop(child.stdin.take());
        let output = child.wait_with_output().unwrap();
        let digest = String::from_utf8(output.stdout).unwrap();
        assert_eq!(digest.split_whitespace().next(), Some(expected));
    }
}
