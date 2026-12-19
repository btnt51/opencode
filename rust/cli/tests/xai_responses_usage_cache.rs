use futures_util::{SinkExt, StreamExt};
use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener as TokioTcpListener, TcpStream as TokioTcpStream};
use tokio_tungstenite::accept_hdr_async;
use tokio_tungstenite::tungstenite::handshake::server::{Request, Response};
use tokio_tungstenite::tungstenite::Message;

const API_KEY: &str = "test";

#[derive(Debug)]
struct WsCapture {
    target: String,
    headers: Vec<(String, String)>,
    create: Value,
    extra_message: bool,
    closed: bool,
    extra_connection: bool,
}

async fn serve_ws(frames: Vec<Value>) -> (String, tokio::task::JoinHandle<WsCapture>) {
    let listener = TokioTcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (stream, _) = listener.accept().await.unwrap();
        let mut target = String::new();
        let mut headers = Vec::new();
        let mut socket = accept_hdr_async(stream, |request: &Request, response: Response| {
            target = request.uri().path_and_query().unwrap().to_string();
            headers = request
                .headers()
                .iter()
                .map(|(name, value)| {
                    (
                        name.as_str().to_ascii_lowercase(),
                        value.to_str().unwrap().to_owned(),
                    )
                })
                .collect();
            Ok(response)
        })
        .await
        .unwrap();
        let create = match socket.next().await.unwrap().unwrap() {
            Message::Text(message) => serde_json::from_str(message.as_str()).unwrap(),
            _ => panic!("expected a WebSocket JSON create message"),
        };
        for frame in frames {
            socket
                .send(Message::Text(serde_json::to_string(&frame).unwrap().into()))
                .await
                .unwrap();
        }
        let closed = match tokio::time::timeout(Duration::from_secs(2), socket.next()).await {
            Ok(None) => true,
            Ok(Some(Ok(Message::Close(_)))) => true,
            Ok(Some(Ok(Message::Text(_)))) => false,
            Ok(Some(Err(_))) => true,
            Ok(Some(Ok(_))) => false,
            Err(_) => false,
        };
        let extra_message = !closed;
        let extra_connection = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        WsCapture {
            target,
            headers,
            create,
            extra_message,
            closed,
            extra_connection,
        }
    });
    (format!("http://{address}/v1"), task)
}

fn assert_ws_capture(capture: &WsCapture) {
    assert_eq!(capture.target, "/v1/responses");
    assert!(capture
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(capture.create["type"], "response.create");
    assert!(!capture.extra_message, "unexpected extra WebSocket message");
    assert!(
        !capture.extra_connection,
        "unexpected extra WebSocket connection"
    );
    assert!(capture.closed, "WebSocket connection did not close");
}

fn base_caller(store: bool) -> Value {
    json!({
        "model":{"id":"grok-4.6","provider":"xai","route":{"id":"xai-responses"}},
        "transport":"websocket",
        "system":"You are terse.",
        "messages":[{"role":"user","content":[{"type":"text","text":"First"}]}],
        "providerOptions":{"store":store}
    })
}

fn start_frames() -> Vec<Value> {
    vec![
        json!({"type":"response.created","response":{"id":"resp_1"}}),
        json!({"type":"response.completed","response":{"id":"resp_1"}}),
    ]
}

async fn generate_ws(caller: &Value, frames: Vec<Value>) -> (Value, WsCapture) {
    let (base, server) = serve_ws(frames).await;
    let result = openai_responses::generate(&base, Some(API_KEY), caller, Duration::from_secs(10))
        .await
        .unwrap();
    let capture = server.await.unwrap();
    assert_ws_capture(&capture);
    (result, capture)
}

async fn check_store_continuation(store: bool) {
    let first_caller = base_caller(store);
    let frames = start_frames();
    let (first_result, first_capture) = generate_ws(&first_caller, frames.clone()).await;
    assert!(first_result["events"].is_array());
    assert_eq!(
        first_capture.create,
        json!({
            "type":"response.create",
            "model":"grok-4.6",
            "store":store,
            "include":["reasoning.encrypted_content"],
            "input":[
                {"type":"message","role":"developer","content":"You are terse."},
                {"type":"message","role":"user","content":[{"type":"input_text","text":"First"}]}
            ]
        })
    );

    let mut second_caller = first_caller.clone();
    second_caller["messages"] = json!([
        {"role":"user","content":[{"type":"text","text":"First"}]},
        {"role":"user","content":[{"type":"text","text":"Second"}]}
    ]);
    second_caller["continuation"] = json!({
        "previous_create":first_capture.create,
        "previous_frames":frames
    });
    let complete = vec![
        json!({"type":"response.created","response":{"id":"resp_2"}}),
        json!({"type":"response.completed","response":{"id":"resp_2"}}),
    ];
    let (second_result, second_capture) = generate_ws(&second_caller, complete).await;
    assert!(second_result["events"].is_array());

    if store {
        assert_eq!(
            second_capture.create,
            json!({
                "type":"response.create",
                "model":"grok-4.6",
                "store":true,
                "include":["reasoning.encrypted_content"],
                "previous_response_id":"resp_1",
                "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Second"}]}]
            })
        );
    } else {
        assert_eq!(
            second_capture.create,
            json!({
                "type":"response.create",
                "model":"grok-4.6",
                "store":false,
                "include":["reasoning.encrypted_content"],
                "input":[
                    {"type":"message","role":"developer","content":"You are terse."},
                    {"type":"message","role":"user","content":[{"type":"input_text","text":"First"}]},
                    {"type":"message","role":"user","content":[{"type":"input_text","text":"Second"}]}
                ]
            })
        );
    }
}

#[tokio::test(flavor = "current_thread")]
async fn xai_websocket_store_true_drops_explicit_instructions_after_continuation() {
    let instructions = "Caller supplied instructions";
    let mut first_caller = base_caller(true);
    first_caller["http"]["body"]["instructions"] = json!(instructions);
    let frames = start_frames();
    let (_, first_capture) = generate_ws(&first_caller, frames.clone()).await;
    assert_eq!(first_capture.create["instructions"], instructions);

    let mut second_caller = first_caller.clone();
    second_caller["messages"] = json!([
        {"role":"user","content":[{"type":"text","text":"First"}]},
        {"role":"user","content":[{"type":"text","text":"Second"}]}
    ]);
    second_caller["continuation"] = json!({
        "previous_create":first_capture.create,
        "previous_frames":frames
    });
    let complete = vec![
        json!({"type":"response.created","response":{"id":"resp_2"}}),
        json!({"type":"response.completed","response":{"id":"resp_2"}}),
    ];
    let (_, second_capture) = generate_ws(&second_caller, complete).await;
    assert_eq!(
        second_capture.create,
        json!({
            "type":"response.create",
            "model":"grok-4.6",
            "store":true,
            "include":["reasoning.encrypted_content"],
            "previous_response_id":"resp_1",
            "input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Second"}]}]
        })
    );
}

#[tokio::test(flavor = "current_thread")]
async fn xai_websocket_store_true_continues_from_previous_response_id() {
    check_store_continuation(true).await;
}

#[tokio::test(flavor = "current_thread")]
async fn xai_websocket_store_false_replays_system_and_full_user_history() {
    check_store_continuation(false).await;
}

#[derive(Debug)]
struct HttpCapture {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn read_http_request(stream: &mut TokioTcpStream) -> HttpCapture {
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
    HttpCapture {
        method,
        target,
        headers,
        body,
    }
}

async fn serve_http(response: Vec<u8>) -> (String, tokio::task::JoinHandle<HttpCapture>) {
    let listener = TokioTcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_http_request(&mut stream).await;
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            response.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        stream.write_all(&response).await.unwrap();
        let _ = stream.shutdown().await;
        request
    });
    (format!("http://{address}/v1"), task)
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

#[tokio::test(flavor = "current_thread")]
async fn xai_http_usage_preserves_cache_reasoning_and_raw_provider_usage() {
    let raw = json!({
        "input_tokens":5,
        "output_tokens":2,
        "total_tokens":7,
        "input_tokens_details":{"cached_tokens":1,"cache_write_tokens":2},
        "output_tokens_details":{"reasoning_tokens":0}
    });
    let frames = vec![
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_1"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_1","delta":"Hello"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_1"}}),
        json!({"type":"response.completed","response":{"id":"resp_1","usage":raw}}),
    ];
    let caller = json!({
        "model":{"id":"grok-4.6","provider":"xai","route":{"id":"xai-responses"}},
        "prompt":"Hello"
    });
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    let (base, server) = serve_http(sse(&frames)).await;
    let result = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let request = server.await.unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert_eq!(request.body, prepared["http"]["body"]);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(result["text"], "Hello");

    let usage = &result["usage"];
    assert_eq!(usage["inputTokens"], 5);
    assert_eq!(usage["nonCachedInputTokens"], 2);
    assert_eq!(usage["cacheReadInputTokens"], 1);
    assert_eq!(usage["cacheWriteInputTokens"], 2);
    assert_eq!(usage["outputTokens"], 2);
    assert_eq!(usage["reasoningTokens"], 0);
    assert_eq!(usage["totalTokens"], 7);
    assert_eq!(usage["providerMetadata"]["xai"], raw);

    let events = result["events"].as_array().unwrap();
    for kind in ["step-finish", "finish"] {
        let event = events.iter().find(|event| event["type"] == kind).unwrap();
        assert_eq!(event["usage"], *usage);
    }
    let assembled = openai_chat::from_events(events).unwrap();
    assert_eq!(assembled["text"], "Hello");
    assert_eq!(assembled["usage"], *usage);
}
