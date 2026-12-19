use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::ops::ControlFlow;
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

fn caller() -> Value {
    json!({
        "model":{
            "id":"fixture-model",
            "provider":"neutral-fixture",
            "route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}
        },
        "prompt":"Hello",
        "generation":{"maxTokens":20}
    })
}

fn check_request(request: &CapturedRequest, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(&request.body, expected_body);
    assert!(request.body.get("messages").is_none());
    assert!(request.body.get("tools").is_none());
    assert!(request.body.get("temperature").is_none());
}

fn response_frames(usage: Value) -> Vec<Value> {
    vec![
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_1"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_1","delta":"Hello"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_1"}}),
        json!({"type":"response.completed","response":{"id":"resp_1","usage":usage}}),
    ]
}

fn event_order(event: &Value) -> String {
    if event["type"] == "raw" {
        format!("raw:{}", event["data"]["type"].as_str().unwrap_or_default())
    } else {
        event["type"].as_str().unwrap_or_default().to_owned()
    }
}

#[tokio::test(flavor = "current_thread")]
async fn open_responses_text_request_usage_raw_and_eof_contract() {
    let expected_body = json!({
        "model":"fixture-model",
        "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Hello"}]}],
        "stream":true,
        "max_output_tokens":20,
        "store":false,
        "include":["reasoning.encrypted_content"]
    });
    let caller = caller();
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    assert_eq!(prepared["http"]["body"], expected_body);

    let raw_usage = json!({"input_tokens":5,"output_tokens":2,"total_tokens":7});
    let frames = response_frames(raw_usage.clone());
    let (base, server) = serve(vec![sse(&frames)]).await;
    let plain = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0], &expected_body);
    assert_eq!(plain["text"], "Hello");
    assert_eq!(plain["finishReason"]["normalized"], "stop");
    let usage = &plain["usage"];
    assert_eq!(usage["inputTokens"], 5);
    assert_eq!(usage["nonCachedInputTokens"], 5);
    assert_eq!(usage["outputTokens"], 2);
    assert_eq!(usage["totalTokens"], 7);
    assert_eq!(usage["providerMetadata"]["openresponses"], raw_usage);
    assert!(usage.get("cacheReadInputTokens").is_none());
    assert!(usage.get("cacheWriteInputTokens").is_none());
    assert!(usage.get("reasoningTokens").is_none());
    assert!(plain["events"]
        .as_array()
        .unwrap()
        .iter()
        .all(|event| event["type"] != "raw"));
    let events = plain["events"].as_array().unwrap();
    assert_eq!(
        events
            .iter()
            .map(|event| event["type"].as_str().unwrap_or_default())
            .collect::<Vec<_>>(),
        vec![
            "step-start",
            "text-start",
            "text-delta",
            "text-end",
            "step-finish",
            "finish"
        ]
    );
    assert_eq!(events[1]["id"], "msg_1");
    assert_eq!(
        events[1]["providerMetadata"],
        json!({"openresponses":{"itemId":"msg_1"}})
    );
    assert_eq!(events[2]["id"], "msg_1");
    assert_eq!(events[2]["text"], "Hello");
    assert_eq!(events[3]["id"], "msg_1");
    assert_eq!(
        events[3]["providerMetadata"],
        json!({"openresponses":{"itemId":"msg_1"}})
    );
    for event_type in ["step-finish", "finish"] {
        let event = events
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["reason"], json!({"normalized":"stop"}));
        assert_eq!(
            event["providerMetadata"],
            json!({"openresponses":{"responseId":"resp_1"}})
        );
    }
    let assembled = openai_chat::from_events(plain["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["text"], "Hello");
    assert_eq!(assembled["usage"], *usage);

    let mut raw_caller = caller.clone();
    raw_caller["includeRaw"] = json!(true);
    let (base, server) = serve(vec![sse(&frames)]).await;
    let with_raw =
        openai_responses::generate(&base, Some(API_KEY), &raw_caller, Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0], &expected_body);
    assert_eq!(with_raw, plain);

    let (base, server) = serve(vec![sse(&frames)]).await;
    let mut raw_events = Vec::new();
    openai_responses::stream(
        &base,
        Some(API_KEY),
        &raw_caller,
        Duration::from_secs(10),
        |event| {
            raw_events.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0], &expected_body);
    assert_eq!(
        raw_events.iter().map(event_order).collect::<Vec<_>>(),
        vec![
            "raw:response.output_item.added",
            "raw:response.output_text.delta",
            "step-start",
            "text-start",
            "text-delta",
            "raw:response.output_item.done",
            "text-end",
            "raw:response.completed",
            "step-finish",
            "finish"
        ]
    );
    assert_eq!(
        raw_events
            .iter()
            .filter(|event| event["type"] == "raw")
            .map(|event| event["data"].clone())
            .collect::<Vec<_>>(),
        frames
    );
    let (base, server) = serve(vec![sse(&frames)]).await;
    let mut plain_events = Vec::new();
    openai_responses::stream(
        &base,
        Some(API_KEY),
        &caller,
        Duration::from_secs(10),
        |event| {
            plain_events.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0], &expected_body);
    assert_eq!(
        plain_events,
        raw_events
            .iter()
            .filter(|event| event["type"] != "raw")
            .cloned()
            .collect::<Vec<_>>()
    );

    let mut terminal_without_lf = sse(&frames[..3]);
    terminal_without_lf.extend_from_slice(b"data: ");
    terminal_without_lf.extend_from_slice(serde_json::to_string(&frames[3]).unwrap().as_bytes());
    let (base, server) = serve(vec![terminal_without_lf]).await;
    let eof_result =
        openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0], &expected_body);
    assert_eq!(eof_result["text"], "Hello");

    let missing_terminal = sse(&frames[..3]);
    let (base, server) = serve(vec![missing_terminal]).await;
    let error = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap_err();
    assert_eq!(error.code, "PROVIDER_PROTOCOL");
    assert_eq!(error.reason, "InvalidProviderOutput");
    assert_eq!(error.classification.as_deref(), Some("incomplete-stream"));
    assert_eq!(error.message, "The provider response ended unexpectedly.");
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0], &expected_body);
}
