use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::ops::ControlFlow;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const API_KEY: &str = "test";
const DEFAULT: &str =
    include_str!("fixtures/meta-responses/streams-text-with-default-reasoning.json");
const MINIMAL: &str =
    include_str!("fixtures/meta-responses/streams-text-with-minimal-reasoning.json");
const LOW: &str = include_str!("fixtures/meta-responses/streams-text-with-low-reasoning.json");
const MEDIUM: &str =
    include_str!("fixtures/meta-responses/streams-text-with-medium-reasoning.json");
const HIGH: &str = include_str!("fixtures/meta-responses/streams-text-with-high-reasoning.json");
const XHIGH: &str = include_str!("fixtures/meta-responses/streams-text-with-xhigh-reasoning.json");
const MAX: &str = include_str!("fixtures/meta-responses/streams-text-with-max-reasoning.json");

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
            if stream.write_all(header.as_bytes()).await.is_ok() {
                let _ = stream.write_all(&response).await;
            }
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

fn parse_frames(body: &str) -> Vec<Value> {
    body.split("\n\n")
        .filter_map(|block| {
            block
                .lines()
                .find_map(|line| line.strip_prefix("data: "))
                .filter(|data| *data != "[DONE]")
        })
        .map(|data| serde_json::from_str(data).unwrap())
        .collect()
}

fn record_body(record: &str) -> Vec<u8> {
    serde_json::from_str::<Value>(record).unwrap()["interactions"][0]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec()
}

fn caller(effort: Option<&str>, summary: bool) -> Value {
    let mut caller = json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-responses"}},
        "prompt":"What is 173 multiplied by 219? Reply with only the final integer.",
        "generation":{"maxTokens":1024}
    });
    if let Some(effort) = effort {
        caller["providerOptions"]["reasoningEffort"] = json!(effort);
    }
    if summary {
        caller["providerOptions"]["reasoningSummary"] = json!("auto");
    }
    caller
}

fn check_http(request: &CapturedRequest, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(&request.body, expected_body);
}

fn check_record_result(
    record: &str,
    result: &Value,
    output_tokens: u64,
    total_tokens: u64,
    reasoning_tokens: u64,
    expected_reasoning: &str,
) {
    assert_eq!(result["text"], "37887");
    assert_eq!(result["finishReason"]["normalized"], "stop");
    let fixture: Value = serde_json::from_str(record).unwrap();
    let frames = parse_frames(
        fixture["interactions"][0]["response"]["body"]
            .as_str()
            .unwrap(),
    );
    let terminal = frames
        .iter()
        .find(|frame| frame["type"] == "response.completed")
        .unwrap();
    let response_id = terminal["response"]["id"].clone();
    let raw_usage = terminal["response"]["usage"].clone();
    let usage = &result["usage"];
    assert_eq!(usage["inputTokens"], 23);
    assert_eq!(usage["nonCachedInputTokens"], 23);
    assert_eq!(usage["cacheReadInputTokens"], 0);
    assert_eq!(usage["outputTokens"], output_tokens);
    assert_eq!(usage["totalTokens"], total_tokens);
    assert_eq!(usage["reasoningTokens"], reasoning_tokens);
    assert!(usage.get("cacheWriteInputTokens").is_none());
    assert_eq!(usage["providerMetadata"]["meta"], raw_usage);

    let events = result["events"].as_array().unwrap();
    for event_type in ["step-finish", "finish"] {
        let event = events
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["usage"], *usage);
        assert_eq!(
            event["providerMetadata"],
            json!({"meta":{"responseId":response_id,"serviceTier":"auto"}})
        );
    }
    let reasoning_frame = frames
        .iter()
        .find(|frame| {
            frame["type"] == "response.output_item.done" && frame["item"]["type"] == "reasoning"
        })
        .unwrap();
    let reasoning_id = reasoning_frame["item"]["id"].clone();
    let encrypted = reasoning_frame["item"]["encrypted_content"].clone();
    let reduced = openai_chat::from_events(events).unwrap();
    assert_eq!(reduced["usage"], *usage);
    assert_eq!(reduced["text"], "37887");
    assert_eq!(reduced["reasoning"], expected_reasoning);
    let content = reduced["message"]["content"].as_array().unwrap();
    let reasoning_parts = content
        .iter()
        .filter(|part| part["type"] == "reasoning")
        .collect::<Vec<_>>();
    assert_eq!(
        reasoning_parts.len(),
        1,
        "one streamed reasoning part retained"
    );
    assert_eq!(reasoning_parts[0]["text"], expected_reasoning);
    assert_eq!(
        reasoning_parts[0]["providerMetadata"]["meta"]["itemId"],
        reasoning_id
    );
    assert_eq!(
        reasoning_parts[0]["providerMetadata"]["meta"]["reasoningEncryptedContent"],
        encrypted
    );
    let text_parts = content
        .iter()
        .filter(|part| part["type"] == "text" && part["text"] == "37887")
        .count();
    assert_eq!(text_parts, 1, "terminal snapshot did not duplicate text");
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_recorded_reasoning_efforts_replay_through_http() {
    let cases = [
        ("default", DEFAULT, None, false, 222, 245, 210, ""),
        ("minimal", MINIMAL, Some("minimal"), false, 69, 92, 57, ""),
        ("low", LOW, Some("low"), false, 225, 248, 213, ""),
        ("medium", MEDIUM, Some("medium"), false, 251, 274, 239, ""),
        (
            "high",
            HIGH,
            Some("high"),
            true,
            338,
            361,
            311,
            "Applying multiplication and returning the result under abstract output constraints.",
        ),
        ("xhigh", XHIGH, Some("xhigh"), false, 368, 391, 356, ""),
        ("max", MAX, Some("max"), false, 302, 325, 290, ""),
    ];
    let response_bodies = cases
        .iter()
        .map(|(_, record, ..)| record_body(record))
        .collect();
    let (base, server) = serve(response_bodies).await;
    let mut expected_bodies = Vec::new();
    for (name, record, effort, summary, output, total, reasoning, expected_reasoning) in cases {
        let input = caller(effort, summary);
        let recorded: Value = serde_json::from_str(record).unwrap();
        let recorded_body: Value = serde_json::from_str(
            recorded["interactions"][0]["request"]["body"]
                .as_str()
                .unwrap(),
        )
        .unwrap();
        let prepared =
            openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &input)
                .unwrap();
        assert_eq!(
            prepared["http"]["body"], recorded_body,
            "{name} prepare body"
        );
        expected_bodies.push(recorded_body);
        let result =
            openai_responses::generate(&base, Some(API_KEY), &input, Duration::from_secs(30))
                .await
                .unwrap();
        check_record_result(
            record,
            &result,
            output,
            total,
            reasoning,
            expected_reasoning,
        );
    }
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 7);
    assert!(!extra);
    for (request, expected) in requests.iter().zip(expected_bodies) {
        check_http(request, &expected);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_terminal_snapshot_preserves_annotations_once() {
    let terminal = json!({
        "type":"response.completed",
        "response":{
            "id":"resp_terminal",
            "output":[{
                "type":"message",
                "id":"msg_terminal",
                "role":"assistant",
                "status":"completed",
                "content":[{
                    "type":"output_text",
                    "text":"Terminal text",
                    "annotations":[{"type":"url_citation","url":"https://example.invalid/a","title":"A"}]
                }]
            }]
        }
    });
    let caller = caller(None, false);
    let (base, server) = serve(vec![sse(&[terminal])]).await;
    let result = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert_eq!(requests[0].method, "POST");
    assert_eq!(requests[0].target, "/v1/responses");
    assert!(requests[0]
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(result["text"], "Terminal text");
    let text_ends = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| event["type"] == "text-end")
        .collect::<Vec<_>>();
    assert_eq!(text_ends.len(), 1);
    let annotations =
        json!([{"type":"url_citation","url":"https://example.invalid/a","title":"A"}]);
    assert_eq!(text_ends[0]["id"], "msg_terminal");
    assert_eq!(
        text_ends[0]["providerMetadata"]["meta"]["itemId"],
        "msg_terminal"
    );
    assert_eq!(
        text_ends[0]["providerMetadata"]["meta"]["annotations"],
        annotations
    );
    let reduced = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(reduced["text"], "Terminal text");
    assert_eq!(reduced["message"]["content"].as_array().unwrap().len(), 1);
    assert_eq!(reduced["message"]["content"][0]["text"], "Terminal text");
    assert_eq!(
        reduced["message"]["content"][0]["providerMetadata"]["meta"]["itemId"],
        "msg_terminal"
    );
    assert_eq!(
        reduced["message"]["content"][0]["providerMetadata"]["meta"]["annotations"],
        annotations
    );
}

fn raw_order(event: &Value) -> String {
    if event["type"] == "raw" {
        format!("raw:{}", event["data"]["type"].as_str().unwrap_or_default())
    } else {
        event["type"].as_str().unwrap_or_default().to_owned()
    }
}

fn assert_raw_precedes_derived(events: &[Value]) {
    for (index, event) in events.iter().enumerate() {
        if event["type"] != "raw" {
            continue;
        }
        let frame = &event["data"];
        let derived = match frame["type"].as_str() {
            Some("response.output_text.delta") => Some((
                "text-delta",
                frame["item_id"].clone(),
                frame["delta"].clone(),
            )),
            Some("response.reasoning_summary_text.delta") => Some((
                "reasoning-delta",
                json!(format!(
                    "{}:{}",
                    frame["item_id"].as_str().unwrap(),
                    frame["summary_index"]
                )),
                frame["delta"].clone(),
            )),
            _ => None,
        };
        if let Some((kind, id, text)) = derived {
            assert!(
                events[index + 1..].iter().any(|candidate| {
                    candidate["type"] == kind && candidate["id"] == id && candidate["text"] == text
                }),
                "raw frame must precede its derived {kind}"
            );
        }
        if frame["type"] == "response.completed" {
            assert!(events[index + 1..]
                .iter()
                .any(|candidate| candidate["type"] == "step-finish"));
            assert!(events[index + 1..]
                .iter()
                .any(|candidate| candidate["type"] == "finish"));
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_done_marker_and_raw_stream_have_identical_public_results() {
    let record: Value = serde_json::from_str(DEFAULT).unwrap();
    let original = record["interactions"][0]["response"]["body"]
        .as_str()
        .unwrap()
        .to_owned();
    let done_suffix = "data: [DONE]\n\n";
    assert!(original.ends_with(done_suffix));
    let without_done = original[..original.len() - done_suffix.len()].to_owned();
    let input = caller(None, false);
    let (base, server) = serve(vec![
        original.as_bytes().to_vec(),
        without_done.into_bytes(),
    ])
    .await;
    let with_done =
        openai_responses::generate(&base, Some(API_KEY), &input, Duration::from_secs(30))
            .await
            .unwrap();
    let without_done_result =
        openai_responses::generate(&base, Some(API_KEY), &input, Duration::from_secs(30))
            .await
            .unwrap();
    assert_eq!(with_done["text"], "37887");
    assert_eq!(without_done_result["text"], "37887");
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    let expected_request: Value = serde_json::from_str(
        record["interactions"][0]["request"]["body"]
            .as_str()
            .unwrap(),
    )
    .unwrap();
    for request in &requests {
        check_http(request, &expected_request);
    }

    let frames = parse_frames(&original);
    let (base, server) = serve(vec![original.as_bytes().to_vec()]).await;
    let mut with_raw_caller = caller(None, false);
    with_raw_caller["includeRaw"] = json!(true);
    let with_raw_generate = openai_responses::generate(
        &base,
        Some(API_KEY),
        &with_raw_caller,
        Duration::from_secs(30),
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_http(&requests[0], &expected_request);
    let (base, server) = serve(vec![original.as_bytes().to_vec()]).await;
    let plain_generate =
        openai_responses::generate(&base, Some(API_KEY), &input, Duration::from_secs(30))
            .await
            .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_http(&requests[0], &expected_request);
    assert_eq!(with_raw_generate, plain_generate);

    let (base, server) = serve(vec![original.as_bytes().to_vec()]).await;
    let mut raw_stream = Vec::new();
    openai_responses::stream(
        &base,
        Some(API_KEY),
        &with_raw_caller,
        Duration::from_secs(30),
        |event| {
            raw_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_http(&requests[0], &expected_request);
    assert_eq!(
        raw_stream
            .iter()
            .filter(|event| event["type"] == "raw")
            .map(|event| event["data"].clone())
            .collect::<Vec<_>>(),
        frames
    );
    assert_eq!(
        raw_stream
            .iter()
            .filter(|event| event["type"] == "raw")
            .map(raw_order)
            .collect::<Vec<_>>(),
        frames
            .iter()
            .map(|frame| format!("raw:{}", frame["type"].as_str().unwrap()))
            .collect::<Vec<_>>()
    );
    assert_raw_precedes_derived(&raw_stream);
    assert!(raw_stream
        .iter()
        .filter(|event| event["type"] == "raw")
        .all(|event| event["data"]["type"] != "[DONE]"));

    let (base, server) = serve(vec![original.as_bytes().to_vec()]).await;
    let mut plain_stream = Vec::new();
    openai_responses::stream(
        &base,
        Some(API_KEY),
        &input,
        Duration::from_secs(30),
        |event| {
            plain_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_http(&requests[0], &expected_request);
    assert_eq!(
        plain_stream,
        raw_stream
            .iter()
            .filter(|event| event["type"] != "raw")
            .cloned()
            .collect::<Vec<_>>()
    );
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_accepts_short_full_terminal_without_lf() {
    let frames = vec![
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_eof"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_eof","delta":"Meta EOF"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_eof"}}),
        json!({"type":"response.completed","response":{"id":"resp_eof"}}),
    ];
    let mut body = sse(&frames[..3]);
    body.extend_from_slice(b"data: ");
    body.extend_from_slice(serde_json::to_string(&frames[3]).unwrap().as_bytes());
    let (base, server) = serve(vec![body]).await;
    let result = openai_responses::generate(
        &base,
        Some(API_KEY),
        &caller(None, false),
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert_eq!(requests[0].method, "POST");
    assert_eq!(requests[0].target, "/v1/responses");
    assert!(requests[0]
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(result["text"], "Meta EOF");
    assert_eq!(result["finishReason"]["normalized"], "stop");
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_incomplete_and_size_limits_recover_on_next_request() {
    let incomplete = sse(&[
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_open"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_open","delta":"unfinished"}),
    ]);
    let event_line = format!(
        "data: {}\n\n",
        json!({"type":"future_event","detail":format!("META_EVENT_LIMIT_CANARY{}", "x".repeat(65_600))})
    )
    .into_bytes();
    let no_lf_line = format!(
        "data: {}",
        json!({"type":"future_event","detail":format!("META_NO_LF_LIMIT_CANARY{}", "x".repeat(65_600))})
    )
    .into_bytes();
    let body_unit = format!(
        "data: {}\n\n",
        json!({"type":"future_event","detail":format!("{}{}", "META_BODY_LIMIT_CANARY", "x".repeat(1_100))})
    )
    .into_bytes();
    let body = body_unit.repeat(1_100);
    assert!(event_line.len() > 65_536);
    assert!(no_lf_line.len() > 65_536);
    assert!(body_unit.len() < 65_536);
    assert!(body.len() > 1_048_576);
    let first_delta = format!("META_TEXT_LIMIT_CANARY{}", "a".repeat(40_000));
    let second_delta = "b".repeat(40_000);
    let text_body = sse(&[
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_limit"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_limit","delta":first_delta}),
        json!({"type":"response.output_text.delta","item_id":"msg_limit","delta":second_delta}),
        json!({"type":"response.completed","response":{"id":"resp_limit"}}),
    ]);
    assert!(first_delta.len() + second_delta.len() > 65_536);
    assert!(text_body.len() < 1_048_576);

    let recovered = sse(&[
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_recovered"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_recovered","delta":"Recovered"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_recovered"}}),
        json!({"type":"response.completed","response":{"id":"resp_recovered"}}),
    ]);
    let (base, server) = serve(vec![
        incomplete,
        event_line,
        recovered.clone(),
        no_lf_line,
        recovered.clone(),
        body,
        recovered.clone(),
        text_body,
        recovered.clone(),
    ])
    .await;
    let input = caller(None, false);
    let incomplete_error =
        openai_responses::generate(&base, Some(API_KEY), &input, Duration::from_secs(10))
            .await
            .unwrap_err();
    assert_eq!(incomplete_error.code, "PROVIDER_PROTOCOL");
    assert_eq!(incomplete_error.reason, "InvalidProviderOutput");
    assert_eq!(
        incomplete_error.classification.as_deref(),
        Some("incomplete-stream")
    );
    assert_eq!(
        incomplete_error.message,
        "The provider response ended unexpectedly."
    );
    let limit_key = "META_SIZE_LIMIT_SYNTHETIC_8f2d";
    for marker in [
        "META_EVENT_LIMIT_CANARY",
        "META_NO_LF_LIMIT_CANARY",
        "META_BODY_LIMIT_CANARY",
        "META_TEXT_LIMIT_CANARY",
    ] {
        let error =
            openai_responses::generate(&base, Some(limit_key), &input, Duration::from_secs(10))
                .await
                .unwrap_err();
        assert_eq!(error.code, "LIMIT_EXCEEDED");
        let diagnostic = format!(
            "{} {} {} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
            error.code,
            error.message,
            error,
            error,
            error.reason,
            error.provider_code,
            error.status,
            error.is_retryable,
            error.retry_after_ms,
            error.classification,
            error.safe_body
        );
        assert!(!diagnostic.contains(limit_key));
        assert!(!diagnostic.contains(marker));
        let after_limit =
            openai_responses::generate(&base, Some(limit_key), &input, Duration::from_secs(10))
                .await
                .unwrap();
        assert_eq!(after_limit["text"], "Recovered");
    }
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 9);
    assert!(!extra);
    for (index, request) in requests.iter().enumerate() {
        assert_eq!(request.method, "POST");
        assert_eq!(request.target, "/v1/responses");
        let expected_key = if index == 0 { API_KEY } else { limit_key };
        assert!(request.headers.iter().any(|(name, value)| {
            name == "authorization" && value == &format!("Bearer {expected_key}")
        }));
    }
}
