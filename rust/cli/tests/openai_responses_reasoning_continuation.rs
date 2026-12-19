use futures_util::{SinkExt, StreamExt};
use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio_tungstenite::accept_hdr_async;
use tokio_tungstenite::tungstenite::handshake::server::{Request, Response};
use tokio_tungstenite::tungstenite::Message;

const API_KEY: &str = "test";
const GPT_55_FIXTURE: &str =
    include_str!("fixtures/openai-responses/openai-responses-gpt-5-5-reasoning.json");
const EC01_FIXTURE: &str = include_str!("fixtures/openai-responses/ec01.json");
const CURRENT_FIXTURE: &str = include_str!("fixtures/openai-responses/current.json");
const GPT_55_SHA256: &str = "9601eb1138a55392f222c2b655bb4dc983b352f701b9cfbd43865f8f8f6c5b32";
const EC01_SHA256: &str = "a083fc753b44fa80934e64409af8db6577583e142fce726bc974d75efa1fc806";
const CURRENT_SHA256: &str = "674c020ec028ebe993d1893e7b6777d0eff04d758a51020eb12988c09a049ae1";

struct CapturedHttpRequest {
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

async fn read_http_request(stream: &mut TcpStream) -> CapturedHttpRequest {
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
    CapturedHttpRequest {
        method,
        target,
        headers,
        body,
    }
}

async fn serve_http(
    responses: Vec<Vec<u8>>,
) -> (
    String,
    tokio::task::JoinHandle<(Vec<CapturedHttpRequest>, bool)>,
) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let mut requests = Vec::new();
        for response in responses {
            let (mut stream, _) = listener.accept().await.unwrap();
            let request = read_http_request(&mut stream).await;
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

fn check_http(request: &CapturedHttpRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "authorization" && value == &format!("Bearer {API_KEY}") }));
}

fn frames_from_sse(body: &str) -> Vec<Value> {
    body.split("\n\n")
        .filter_map(|block| block.lines().find_map(|line| line.strip_prefix("data: ")))
        .filter(|data| *data != "[DONE]")
        .map(|data| serde_json::from_str(data).unwrap())
        .collect()
}

fn base_caller() -> Value {
    json!({
        "model":{"id":"gpt-4.1-mini", "provider":"openai", "route":{"id":"openai-responses"}},
        "prompt":"Say hello."
    })
}

#[tokio::test(flavor = "current_thread")]
async fn empty_reasoning_item_id_and_encrypted_content_roundtrip_through_reducer() {
    let frames = vec![
        json!({"type":"response.output_item.added", "output_index":1, "item":{"type":"reasoning", "id":""}}),
        json!({"type":"response.reasoning_text.delta", "output_index":1, "item_id":"", "delta":"Raw"}),
        json!({"type":"response.output_item.done", "output_index":1, "item":{"type":"reasoning", "id":"", "encrypted_content":"state"}}),
        json!({"type":"response.completed", "response":{"id":"resp_1"}}),
    ];
    let (base, server) = serve_http(vec![sse(&frames)]).await;
    let result = openai_responses::generate(
        &base,
        Some(API_KEY),
        &base_caller(),
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_http(&requests[0]);
    let assembled = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["reasoning"], "Raw");
    assert_eq!(
        assembled["message"]["content"],
        json!([
            {"type":"reasoning", "text":"Raw", "providerMetadata":{"openai":{"itemId":"", "reasoningEncryptedContent":"state"}}}
        ])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn summary_parts_keep_indices_text_metadata_and_authoritative_end() {
    let frames = vec![
        json!({"type":"response.output_item.added", "output_index":0, "item":{"type":"reasoning", "id":"rs_1", "encrypted_content":null, "summary":[]}}),
        json!({"type":"response.reasoning_summary_part.added", "item_id":"rs_1", "output_index":0, "summary_index":0, "part":{"type":"summary_text", "text":""}}),
        json!({"type":"response.reasoning_summary_text.delta", "item_id":"rs_1", "output_index":0, "summary_index":0, "delta":"First"}),
        json!({"type":"response.reasoning_summary_part.added", "item_id":"rs_1", "output_index":0, "summary_index":1, "part":{"type":"summary_text", "text":""}}),
        json!({"type":"response.reasoning_summary_part.done", "item_id":"rs_1", "output_index":0, "summary_index":0, "part":{"type":"summary_text", "text":"First"}}),
        json!({"type":"response.reasoning_summary_text.delta", "item_id":"rs_1", "output_index":0, "summary_index":1, "delta":"Second"}),
        json!({"type":"response.reasoning_summary_part.done", "item_id":"rs_1", "output_index":0, "summary_index":1, "part":{"type":"summary_text", "text":"Second"}}),
        json!({"type":"response.reasoning_summary_text.delta", "item_id":"rs_1", "output_index":0, "summary_index":2, "delta":"Third"}),
        json!({"type":"response.output_item.done", "output_index":0, "item":{"type":"reasoning", "id":"rs_1", "encrypted_content":"encrypted-state", "summary":[]}}),
        json!({"type":"response.completed", "response":{"id":"resp_1"}}),
    ];
    let (base, server) = serve_http(vec![sse(&frames)]).await;
    let result = openai_responses::generate(
        &base,
        Some(API_KEY),
        &base_caller(),
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_http(&requests[0]);
    let reasoning_events = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| {
            matches!(
                event["type"].as_str(),
                Some("reasoning-start" | "reasoning-delta" | "reasoning-end")
            )
        })
        .cloned()
        .collect::<Vec<_>>();
    let expected_reasoning_events = json!([
        {"type":"reasoning-start", "id":"rs_1:0", "providerMetadata":{"openai":{"itemId":"rs_1", "reasoningEncryptedContent":null}}},
        {"type":"reasoning-delta", "id":"rs_1:0", "text":"First"},
        {"type":"reasoning-end", "id":"rs_1:0", "providerMetadata":{"openai":{"itemId":"rs_1"}}},
        {"type":"reasoning-start", "id":"rs_1:1", "providerMetadata":{"openai":{"itemId":"rs_1", "reasoningEncryptedContent":null}}},
        {"type":"reasoning-delta", "id":"rs_1:1", "text":"Second"},
        {"type":"reasoning-end", "id":"rs_1:1", "providerMetadata":{"openai":{"itemId":"rs_1"}}},
        {"type":"reasoning-start", "id":"rs_1:2", "providerMetadata":{"openai":{"itemId":"rs_1", "reasoningEncryptedContent":null}}},
        {"type":"reasoning-delta", "id":"rs_1:2", "text":"Third"},
        {"type":"reasoning-end", "id":"rs_1:2", "providerMetadata":{"openai":{"itemId":"rs_1", "reasoningEncryptedContent":"encrypted-state"}}}
    ]);
    assert_eq!(
        reasoning_events,
        expected_reasoning_events.as_array().unwrap().clone()
    );
    let assembled = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["reasoning"], "FirstSecondThird");
    assert_eq!(
        assembled["message"]["content"],
        json!([
            {"type":"reasoning", "text":"First", "providerMetadata":{"openai":{"itemId":"rs_1"}}},
            {"type":"reasoning", "text":"Second", "providerMetadata":{"openai":{"itemId":"rs_1"}}},
            {"type":"reasoning", "text":"Third", "providerMetadata":{"openai":{"itemId":"rs_1", "reasoningEncryptedContent":"encrypted-state"}}}
        ])
    );
}

fn fixture(name: &str) -> Value {
    serde_json::from_str(match name {
        "gpt55" => GPT_55_FIXTURE,
        "ec01" => EC01_FIXTURE,
        "current" => CURRENT_FIXTURE,
        _ => unreachable!(),
    })
    .unwrap()
}

fn interaction_client_messages(interaction: &Value) -> Vec<Value> {
    interaction["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| event["direction"] == "client")
        .map(|event| serde_json::from_str(event["body"].as_str().unwrap()).unwrap())
        .collect()
}

fn interaction_server_frames(interaction: &Value, start: usize) -> Vec<Value> {
    interaction["events"]
        .as_array()
        .unwrap()
        .iter()
        .skip(start)
        .filter(|event| event["direction"] == "server" && event["kind"] == "text")
        .map(|event| serde_json::from_str(event["body"].as_str().unwrap()).unwrap())
        .collect()
}

fn caller_from_create(create: &Value) -> Value {
    let input = create["input"].as_array().unwrap();
    let user = input.iter().find(|item| item["role"] == "user").unwrap();
    let prompt = user["content"][0]["text"].clone();
    let mut caller = json!({
        "model":{"id":create["model"], "provider":"openai", "route":{"id":"openai-responses"}},
        "prompt":prompt,
        "generation":{"maxTokens":create["max_output_tokens"]},
        "providerOptions":{
            "include":create["include"],
            "reasoningEffort":create["reasoning"]["effort"],
            "reasoningSummary":create["reasoning"]["summary"]
        },
        "transport":"websocket"
    });
    if let Some(developer) = input.iter().find(|item| item["role"] == "developer") {
        caller["system"] = developer["content"].clone();
    }
    if create.get("instructions").is_some() || create.get("text").is_some() {
        caller["http"]["body"] = json!({
            "instructions":create["instructions"],
            "text":create["text"]
        });
    }
    caller
}

struct WsCapture {
    target: String,
    headers: Vec<(String, String)>,
    messages: Vec<Value>,
    extra_connection: bool,
}

async fn serve_ws(frames: Vec<Value>) -> (String, tokio::task::JoinHandle<WsCapture>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (stream, _) = listener.accept().await.unwrap();
        let headers = Arc::new(Mutex::new(Vec::new()));
        let target = Arc::new(Mutex::new(String::new()));
        let saved_headers = headers.clone();
        let saved_target = target.clone();
        let mut socket = accept_hdr_async(stream, move |request: &Request, response: Response| {
            *saved_headers.lock().unwrap() = request
                .headers()
                .iter()
                .map(|(name, value)| {
                    (
                        name.as_str().to_ascii_lowercase(),
                        value.to_str().unwrap().to_owned(),
                    )
                })
                .collect();
            *saved_target.lock().unwrap() = request.uri().path_and_query().unwrap().to_string();
            Ok(response)
        })
        .await
        .unwrap();
        let mut messages = vec![match socket.next().await.unwrap().unwrap() {
            Message::Text(message) => serde_json::from_str(message.as_str()).unwrap(),
            _ => panic!("expected a JSON response.create frame"),
        }];
        for frame in frames {
            socket
                .send(Message::Text(serde_json::to_string(&frame).unwrap().into()))
                .await
                .unwrap();
        }
        loop {
            match tokio::time::timeout(Duration::from_millis(100), socket.next()).await {
                Ok(Some(Ok(Message::Text(message)))) => {
                    messages.push(serde_json::from_str(message.as_str()).unwrap())
                }
                Ok(Some(Ok(Message::Close(frame)))) => {
                    let _ = socket.send(Message::Close(frame)).await;
                    break;
                }
                Ok(Some(Ok(Message::Ping(payload)))) => {
                    let _ = socket.send(Message::Pong(payload)).await;
                }
                Ok(Some(Ok(_))) => {}
                Ok(Some(Err(_))) | Ok(None) | Err(_) => break,
            }
        }
        let extra_connection = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        let target = target.lock().unwrap().clone();
        let headers = headers.lock().unwrap().clone();
        WsCapture {
            target,
            headers,
            messages,
            extra_connection,
        }
    });
    (format!("http://{address}/v1"), task)
}

fn check_ws_capture(capture: &WsCapture, expected_message: &Value) {
    assert_eq!(capture.target, "/v1/responses");
    assert!(capture
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(capture.messages, vec![expected_message.clone()]);
    assert!(
        !capture.extra_connection,
        "unexpected additional WebSocket connection"
    );
}

fn usage_raw(result: &Value, raw: &Value, input: u64, output: u64, total: u64, reasoning: u64) {
    let usage = &result["usage"];
    assert_eq!(usage["inputTokens"], input);
    assert_eq!(usage["outputTokens"], output);
    assert_eq!(usage["totalTokens"], total);
    assert_eq!(usage["reasoningTokens"], reasoning);
    assert_eq!(usage["nonCachedInputTokens"], input);
    assert_eq!(usage["cacheReadInputTokens"], 0);
    assert_eq!(usage["cacheWriteInputTokens"], 0);
    assert_eq!(usage["providerMetadata"]["openai"], *raw);
    for event_type in ["step-finish", "finish"] {
        let event = result["events"]
            .as_array()
            .unwrap()
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["usage"]["providerMetadata"]["openai"], *raw);
    }
    let assembled = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["usage"], result["usage"]);
    assert_eq!(assembled["usage"]["providerMetadata"]["openai"], *raw);
}

fn assert_text_fragments(result: &Value, expected: &[&str]) {
    let actual = result["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| event["type"] == "text-delta")
        .map(|event| event["text"].as_str().unwrap())
        .collect::<Vec<_>>();
    assert_eq!(actual, expected);
}

#[tokio::test(flavor = "current_thread")]
async fn gpt_55_reasoning_http_fixture_replays_actual_assistant_message() {
    let fixture = fixture("gpt55");
    let interaction = &fixture["interactions"][0];
    let expected_request: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let first_frames = frames_from_sse(interaction["response"]["body"].as_str().unwrap());
    let first_usage_raw = first_frames
        .iter()
        .find(|frame| frame["type"] == "response.completed")
        .unwrap()["response"]["usage"]
        .clone();
    let first_response = sse(&first_frames);
    let second_frames = vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_done"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_done", "delta":"Done."}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_done"}}),
        json!({"type":"response.completed", "response":{"id":"resp_done"}}),
    ];
    let (base, server) = serve_http(vec![first_response, sse(&second_frames)]).await;
    let initial_create: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let mut caller = caller_from_create(&json!({
        "model":initial_create["model"], "input":initial_create["input"],
        "max_output_tokens":initial_create["max_output_tokens"], "include":initial_create["include"],
        "reasoning":initial_create["reasoning"]
    }));
    caller["transport"] = json!("http");
    let first = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(first["text"], "Hello!");
    usage_raw(&first, &first_usage_raw, 31, 20, 51, 12);
    let assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    let message = assembled["message"].clone();
    let reasoning_done = first_frames
        .iter()
        .find(|frame| {
            frame["type"] == "response.output_item.done" && frame["item"]["type"] == "reasoning"
        })
        .unwrap()["item"]
        .clone();
    let user_wire = expected_request["input"]
        .as_array()
        .unwrap()
        .iter()
        .find(|item| item["role"] == "user")
        .unwrap()
        .clone();
    let user = json!({
        "role":"user",
        "content":[{"type":"text", "text":user_wire["content"][0]["text"]}]
    });
    let new_user_text = "Now reply exactly with: Done.";
    let new_user = json!({
        "role":"user",
        "content":[{"type":"text", "text":new_user_text}]
    });

    let mut second_caller = caller.clone();
    second_caller.as_object_mut().unwrap().remove("prompt");
    second_caller.as_object_mut().unwrap().remove("system");
    second_caller["generation"]["maxTokens"] = json!(40);
    second_caller["messages"] = json!([user, message, new_user]);
    assert!(second_caller.get("system").is_none());
    let second = openai_responses::generate(
        &base,
        Some(API_KEY),
        &second_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(second["text"], "Done.");
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_http(request);
    }
    assert_eq!(requests[0].body, expected_request);
    let input = requests[1].body["input"].as_array().unwrap();
    assert_eq!(input.len(), 4);
    assert_eq!(input[0], user_wire);
    assert_eq!(input[0]["role"], "user");
    assert_eq!(input[1]["type"], "reasoning");
    assert_eq!(input[1]["id"], reasoning_done["id"]);
    assert_eq!(input[1]["summary"], json!([]));
    assert_eq!(
        input[1]["encrypted_content"],
        reasoning_done["encrypted_content"]
    );
    assert_eq!(input[2]["type"], "message");
    assert_eq!(input[2]["status"], "completed");
    assert_eq!(input[2]["role"], "assistant");
    let assistant_done = first_frames
        .iter()
        .find(|frame| {
            frame["type"] == "response.output_item.done" && frame["item"]["type"] == "message"
        })
        .unwrap()["item"]
        .clone();
    assert_eq!(input[2]["id"], assistant_done["id"]);
    assert_eq!(input[2]["phase"], assistant_done["phase"]);
    assert_eq!(input[2]["content"][0]["text"], "Hello!");
    assert_eq!(
        input[3],
        json!({"type":"message", "role":"user", "content":[{"type":"input_text", "text":new_user_text}]})
    );
    assert_eq!(requests[1].body["max_output_tokens"], 40);
    assert!(requests[1].body.get("instructions").is_none());
}

#[derive(Clone, Copy)]
struct UsageExpected {
    input: u64,
    output: u64,
    total: u64,
    reasoning: u64,
}

struct ReasoningFixtureCase {
    text_initial: &'static str,
    text_retry: &'static str,
    initial: UsageExpected,
    retry: UsageExpected,
}

async fn run_ws_recovery_case(name: &'static str, expected: ReasoningFixtureCase) {
    let fixture = fixture(name);
    let interactions = fixture["interactions"].as_array().unwrap();
    let initial_interaction = &interactions[0];
    let retry_interaction = &interactions[1];
    let expected_creates = interaction_client_messages(initial_interaction);
    let expected_incremental_and_full = interaction_client_messages(retry_interaction);
    assert_eq!(expected_creates.len(), 1);
    assert_eq!(expected_incremental_and_full.len(), 2);
    let caller = caller_from_create(&expected_creates[0]);
    let first_server_frames = interaction_server_frames(initial_interaction, 1);
    let (base, server) = serve_ws(first_server_frames.clone()).await;
    let first = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(first["text"], expected.text_initial);
    assert_text_fragments(&first, &["Ready", "."]);
    let initial_capture = server.await.unwrap();
    check_ws_capture(&initial_capture, &expected_creates[0]);
    let initial_raw_usage = first_server_frames
        .iter()
        .find(|frame| frame["type"] == "response.completed")
        .unwrap()["response"]["usage"]
        .clone();
    usage_raw(
        &first,
        &initial_raw_usage,
        expected.initial.input,
        expected.initial.output,
        expected.initial.total,
        expected.initial.reasoning,
    );
    let assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    let assistant = assembled["message"].clone();
    let old_user_wire = expected_creates[0]["input"]
        .as_array()
        .unwrap()
        .iter()
        .find(|item| item["role"] == "user")
        .unwrap()
        .clone();
    let new_user_wire = expected_incremental_and_full[1]["input"]
        .as_array()
        .unwrap()
        .last()
        .unwrap()
        .clone();
    let old_user = json!({
        "role":"user",
        "content":[{"type":"text", "text":old_user_wire["content"][0]["text"]}]
    });
    let new_user = json!({
        "role":"user",
        "content":[{"type":"text", "text":new_user_wire["content"][0]["text"]}]
    });
    let previous_id = first_server_frames
        .iter()
        .find(|frame| frame["type"] == "response.completed")
        .unwrap()["response"]["id"]
        .clone();

    let mut incremental_caller = caller.clone();
    incremental_caller.as_object_mut().unwrap().remove("prompt");
    incremental_caller["messages"] = json!([old_user.clone(), assistant.clone(), new_user.clone()]);
    incremental_caller["continuation"] = json!({
        "previous_create":initial_capture.messages[0],
        "previous_frames":first_server_frames
    });
    let error_event =
        serde_json::from_str::<Value>(retry_interaction["events"][1]["body"].as_str().unwrap())
            .unwrap();
    let (base, server) = serve_ws(vec![error_event.clone()]).await;
    let error = openai_responses::generate(
        &base,
        Some(API_KEY),
        &incremental_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap_err();
    let rejected_capture = server.await.unwrap();
    check_ws_capture(&rejected_capture, &expected_incremental_and_full[0]);
    assert_eq!(
        rejected_capture.messages[0]["previous_response_id"],
        previous_id
    );
    assert_eq!(
        rejected_capture.messages[0]["input"],
        expected_incremental_and_full[0]["input"]
    );
    assert_error_fields(&error, &error_event, previous_id.as_str().unwrap());

    let mut retry_caller = caller;
    retry_caller.as_object_mut().unwrap().remove("prompt");
    retry_caller["messages"] = json!([old_user, assistant, new_user]);
    let retry_frames = interaction_server_frames(retry_interaction, 3);
    let (base, server) = serve_ws(retry_frames.clone()).await;
    let recovered =
        openai_responses::generate(&base, Some(API_KEY), &retry_caller, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(recovered["text"], expected.text_retry);
    assert_text_fragments(&recovered, &["Recovered", "."]);
    let retry_capture = server.await.unwrap();
    check_ws_capture(&retry_capture, &expected_incremental_and_full[1]);
    assert!(retry_capture.messages[0]
        .get("previous_response_id")
        .is_none());
    let raw_retry_usage = retry_frames
        .iter()
        .find(|frame| frame["type"] == "response.completed")
        .unwrap()["response"]["usage"]
        .clone();
    usage_raw(
        &recovered,
        &raw_retry_usage,
        expected.retry.input,
        expected.retry.output,
        expected.retry.total,
        expected.retry.reasoning,
    );
}

fn assert_error_fields(
    error: &opencode_rust::openai_chat::Error,
    event: &Value,
    previous_response_id: &str,
) {
    assert_eq!(error.reason, "Transport");
    assert_eq!(
        error.provider_code.as_deref(),
        Some("previous_response_not_found")
    );
    assert_eq!(error.status, Some(400));
    assert_eq!(error.transport.as_deref(), Some("websocket"));
    assert_eq!(error.operation.as_deref(), Some("read"));
    assert_eq!(error.phase.as_deref(), Some("receive"));
    assert_eq!(error.delivery.as_deref(), Some("rejected"));
    assert_eq!(error.recovery.as_deref(), Some("retry-full"));
    let provider_message = event["error"]["message"].as_str().unwrap();
    let expected_message = format!("previous_response_not_found: {provider_message}");
    assert_eq!(error.message, expected_message);
    assert_eq!(error.message.matches(previous_response_id).count(), 1);
}

#[tokio::test(flavor = "current_thread")]
async fn ec01_websocket_continuation_rejection_requires_explicit_full_retry() {
    run_ws_recovery_case(
        "ec01",
        ReasoningFixtureCase {
            text_initial: "Ready.",
            text_retry: "Recovered.",
            initial: UsageExpected {
                input: 22,
                output: 20,
                total: 42,
                reasoning: 12,
            },
            retry: UsageExpected {
                input: 40,
                output: 17,
                total: 57,
                reasoning: 9,
            },
        },
    )
    .await;
}

#[tokio::test(flavor = "current_thread")]
async fn current_websocket_continuation_rejection_requires_explicit_full_retry() {
    run_ws_recovery_case(
        "current",
        ReasoningFixtureCase {
            text_initial: "Ready.",
            text_retry: "Recovered.",
            initial: UsageExpected {
                input: 22,
                output: 6,
                total: 28,
                reasoning: 0,
            },
            retry: UsageExpected {
                input: 40,
                output: 6,
                total: 46,
                reasoning: 0,
            },
        },
    )
    .await;
}

#[test]
fn reasoning_fixture_hashes_are_pinned() {
    for (fixture, expected) in [
        (GPT_55_FIXTURE, GPT_55_SHA256),
        (EC01_FIXTURE, EC01_SHA256),
        (CURRENT_FIXTURE, CURRENT_SHA256),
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
