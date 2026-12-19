use futures_util::{SinkExt, StreamExt};
use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::ops::ControlFlow;
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};
use tokio::io::AsyncWriteExt;
use tokio_tungstenite::accept_hdr_async;
use tokio_tungstenite::tungstenite::handshake::server::{Request, Response};
use tokio_tungstenite::tungstenite::Message;

const API_KEY: &str = "test";

#[derive(Clone)]
struct CapturedHttpRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn read_http_request(stream: &mut TcpStream) -> CapturedHttpRequest {
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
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
        let count = stream.read(&mut chunk).unwrap();
        assert_ne!(count, 0, "HTTP request ended before headers");
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + body_len {
        let count = stream.read(&mut chunk).unwrap();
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

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        if frame.as_str() == Some("[DONE]") {
            body.extend_from_slice(b"data: [DONE]\n\n");
        } else {
            body.extend_from_slice(b"data: ");
            body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
            body.extend_from_slice(b"\n\n");
        }
    }
    body
}

fn xai_caller() -> Value {
    json!({
        "model":{"id":"grok-4.6", "provider":"xai", "route":{"id":"xai-responses"}},
        "prompt":"Hello"
    })
}

fn response_frames(text: &str, usage: Option<Value>) -> Vec<Value> {
    let mut frames = vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_1"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_1", "delta":text}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_1"}}),
    ];
    let mut terminal = json!({"type":"response.completed", "response":{"id":"resp_1"}});
    if let Some(usage) = usage {
        terminal["response"]["usage"] = usage;
    }
    frames.push(terminal);
    frames
}

fn serve_http(
    base_path: &str,
    responses: Vec<Vec<u8>>,
) -> (String, thread::JoinHandle<(Vec<CapturedHttpRequest>, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let mut requests = Vec::new();
        for body in responses {
            let deadline = Instant::now() + Duration::from_secs(15);
            let (mut stream, _) = loop {
                match listener.accept() {
                    Ok(accepted) => break accepted,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        assert!(
                            Instant::now() < deadline,
                            "expected loopback request did not arrive"
                        );
                        thread::sleep(Duration::from_millis(5));
                    }
                    Err(error) => panic!("loopback accept failed: {error}"),
                }
            };
            requests.push(read_http_request(&mut stream));
            let header = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            );
            stream.write_all(header.as_bytes()).unwrap();
            stream.write_all(&body).unwrap();
            stream.shutdown(std::net::Shutdown::Both).unwrap();
        }
        let deadline = Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while Instant::now() < deadline {
            match listener.accept() {
                Ok((mut stream, _)) => {
                    let _ = stream.set_read_timeout(Some(Duration::from_millis(200)));
                    let mut byte = [0u8; 1];
                    let _ = stream.read(&mut byte);
                    extra = true;
                    break;
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("loopback accept failed during request-count check: {error}"),
            }
        }
        (requests, extra)
    });
    (format!("http://{address}{base_path}"), join)
}

fn assert_bearer(headers: &[(String, String)], key: &str) {
    let values = headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect::<Vec<_>>();
    assert_eq!(values.len(), 1);
    assert_eq!(values[0], format!("Bearer {key}"));
}

async fn generate_http(caller: &Value, response: Vec<u8>) -> (Value, CapturedHttpRequest) {
    let (base, server) = serve_http("/v1", vec![response]);
    let result = openai_responses::generate(&base, Some(API_KEY), caller, Duration::from_secs(10))
        .await
        .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert_eq!(requests[0].method, "POST");
    assert_eq!(requests[0].target, "/v1/responses");
    assert_bearer(&requests[0].headers, API_KEY);
    (result, requests[0].clone())
}

#[tokio::test(flavor = "current_thread")]
async fn xai_responses_request_defaults_and_provider_specific_options_are_prepared_and_sent() {
    let caller = xai_caller();
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    let (result, request) = generate_http(&caller, sse(&response_frames("Hello", None))).await;
    assert_eq!(request.body, prepared["http"]["body"]);
    assert_eq!(request.body["model"], "grok-4.6");
    assert_eq!(
        request.body["input"],
        json!([
            {"type":"message", "role":"user", "content":[{"type":"input_text", "text":"Hello"}]}
        ])
    );
    assert_eq!(request.body["stream"], true);
    assert_eq!(request.body["store"], false);
    assert_eq!(
        request.body["include"],
        json!(["reasoning.encrypted_content"])
    );
    assert!(request.body.get("messages").is_none());
    assert_eq!(result["text"], "Hello");

    let mut no_include = xai_caller();
    no_include["providerOptions"] = json!({"include":[]});
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &no_include)
            .unwrap();
    assert!(prepared["http"]["body"].get("include").is_none());
    let (_, request) = generate_http(&no_include, sse(&response_frames("Hello", None))).await;
    assert_eq!(request.body, prepared["http"]["body"]);
    assert!(request.body.get("include").is_none());

    let mut mapping = xai_caller();
    mapping["generation"] = json!({
        "topK":20,
        "presencePenalty":0.5,
        "frequencyPenalty":0.5
    });
    mapping["providerOptions"] = json!({"minP":0.1});
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &mapping)
            .unwrap();
    assert_eq!(prepared["http"]["body"]["top_k"], 20);
    assert_eq!(prepared["http"]["body"]["min_p"], 0.1);
    assert!(prepared["http"]["body"].get("presence_penalty").is_none());
    assert!(prepared["http"]["body"].get("frequency_penalty").is_none());
    let (_, request) = generate_http(&mapping, sse(&response_frames("Hello", None))).await;
    assert_eq!(request.body, prepared["http"]["body"]);
    assert_eq!(request.body["top_k"], 20);
    assert_eq!(request.body["min_p"], 0.1);
    assert!(request.body.get("presence_penalty").is_none());
    assert!(request.body.get("frequency_penalty").is_none());
}

fn xai_raw_usage() -> Value {
    json!({"input_tokens":5,"output_tokens":2,"total_tokens":7})
}

fn raw_order(event: &Value) -> String {
    if event["type"] == "raw" {
        format!("raw:{}", event["data"]["type"].as_str().unwrap_or_default())
    } else {
        event["type"].as_str().unwrap_or_default().to_owned()
    }
}

fn check_xai_usage(result: &Value, raw: &Value, service_tier: Option<&str>) {
    let usage = &result["usage"];
    assert_eq!(usage["inputTokens"], 5);
    assert_eq!(usage["nonCachedInputTokens"], 5);
    assert_eq!(usage["outputTokens"], 2);
    assert_eq!(usage["totalTokens"], 7);
    assert_eq!(usage["providerMetadata"]["xai"], *raw);
    let events = result["events"].as_array().unwrap();
    let mut terminal_metadata = json!({"xai":{"responseId":"resp_1"}});
    if let Some(service_tier) = service_tier {
        terminal_metadata["xai"]["serviceTier"] = json!(service_tier);
    }
    for event_type in ["step-finish", "finish"] {
        let event = events
            .iter()
            .find(|event| event["type"] == event_type)
            .unwrap();
        assert_eq!(event["usage"], *usage);
        assert_eq!(event["providerMetadata"], terminal_metadata);
    }
    let finish = events
        .iter()
        .find(|event| event["type"] == "finish")
        .unwrap();
    assert_eq!(finish["reason"], json!({"normalized":"stop"}));
    let assembled = openai_chat::from_events(events).unwrap();
    assert_eq!(assembled["text"], "Hello");
    assert_eq!(assembled["usage"], *usage);
}

#[tokio::test(flavor = "current_thread")]
async fn xai_responses_usage_text_and_raw_frames_are_preserved() {
    let raw = xai_raw_usage();
    let frames = vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_1"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_1", "delta":"Hello"}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_1"}}),
        json!({"type":"response.completed", "response":{"id":"resp_1", "usage":raw}}),
    ];
    let caller = xai_caller();
    let (plain, _) = generate_http(&caller, sse(&frames)).await;
    assert_eq!(plain["text"], "Hello");
    assert_eq!(plain["finishReason"]["normalized"], "stop");
    check_xai_usage(&plain, &raw, None);
    assert_eq!(
        plain["events"]
            .as_array()
            .unwrap()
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
    assert_eq!(plain["events"][1]["id"], "msg_1");
    assert_eq!(
        plain["events"][1]["providerMetadata"],
        json!({"xai":{"itemId":"msg_1"}})
    );
    assert_eq!(plain["events"][2]["id"], "msg_1");
    assert_eq!(plain["events"][2]["text"], "Hello");
    assert_eq!(
        plain["events"][3]["providerMetadata"],
        json!({"xai":{"itemId":"msg_1"}})
    );

    let mut raw_caller = caller.clone();
    raw_caller["includeRaw"] = json!(true);
    let (with_raw, _) = generate_http(&raw_caller, sse(&frames)).await;
    assert_eq!(
        with_raw, plain,
        "generate output is independent of includeRaw"
    );

    let (base, server) = serve_http("/v1", vec![sse(&frames)]);
    let mut raw_stream = Vec::new();
    openai_responses::stream(
        &base,
        Some(API_KEY),
        &raw_caller,
        Duration::from_secs(10),
        |event| {
            raw_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert_bearer(&requests[0].headers, API_KEY);
    assert_eq!(
        raw_stream.iter().map(raw_order).collect::<Vec<_>>(),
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
            "finish",
        ]
    );
    assert_eq!(
        raw_stream
            .iter()
            .filter(|event| event["type"] == "raw")
            .map(|event| event["data"].clone())
            .collect::<Vec<_>>(),
        frames
    );

    let mut explicit_service_tier_frames = frames.clone();
    explicit_service_tier_frames[3]["response"]["service_tier"] = json!("default");
    let (result, _) = generate_http(&caller, sse(&explicit_service_tier_frames)).await;
    check_xai_usage(&result, &raw, Some("default"));

    let (base, server) = serve_http("/v1", vec![sse(&frames)]);
    let mut plain_stream = Vec::new();
    openai_responses::stream(
        &base,
        Some(API_KEY),
        &caller,
        Duration::from_secs(10),
        |event| {
            plain_stream.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    assert!(plain_stream.iter().all(|event| event["type"] != "raw"));
    assert_eq!(
        raw_stream
            .iter()
            .filter(|event| event["type"] != "raw")
            .cloned()
            .collect::<Vec<_>>(),
        plain_stream
    );
}

#[tokio::test(flavor = "current_thread")]
async fn xai_responses_accepts_terminal_without_lf_and_rejects_missing_terminal() {
    let mut terminal_without_lf = sse(&[
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_eof"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_eof", "delta":"Hello"}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_eof"}}),
    ]);
    terminal_without_lf.extend_from_slice(b"data: ");
    terminal_without_lf.extend_from_slice(
        serde_json::to_string(&json!({"type":"response.completed", "response":{"id":"resp_eof"}}))
            .unwrap()
            .as_bytes(),
    );
    let (base, server) = serve_http("/v1", vec![terminal_without_lf]);
    let result =
        openai_responses::generate(&base, Some(API_KEY), &xai_caller(), Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "Hello");
    assert_eq!(result["finishReason"]["normalized"], "stop");
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);

    let no_terminal = sse(&[
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_open"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_open", "delta":"unfinished"}),
    ]);
    let (base, server) = serve_http("/v1", vec![no_terminal]);
    let error =
        openai_responses::generate(&base, Some(API_KEY), &xai_caller(), Duration::from_secs(10))
            .await
            .unwrap_err();
    assert_eq!(error.code, "PROVIDER_PROTOCOL");
    assert_eq!(error.reason, "InvalidProviderOutput");
    assert_eq!(error.classification.as_deref(), Some("incomplete-stream"));
    assert_eq!(error.message, "The provider response ended unexpectedly.");
    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
}

struct WsCapture {
    target: String,
    headers: Vec<(String, String)>,
    message: Value,
    extra_message: bool,
    extra_connection: bool,
}

async fn serve_ws(frames: Vec<Value>) -> (String, tokio::task::JoinHandle<WsCapture>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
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
        let message = match socket.next().await.unwrap().unwrap() {
            Message::Text(message) => serde_json::from_str(message.as_str()).unwrap(),
            _ => panic!("expected a WebSocket JSON request"),
        };
        for frame in frames {
            socket
                .send(Message::Text(serde_json::to_string(&frame).unwrap().into()))
                .await
                .unwrap();
        }
        let extra_message = matches!(
            tokio::time::timeout(Duration::from_millis(150), socket.next()).await,
            Ok(Some(Ok(Message::Text(_))))
        );
        let extra_connection = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        let target = target.lock().unwrap().clone();
        let headers = headers.lock().unwrap().clone();
        WsCapture {
            target,
            headers,
            message,
            extra_message,
            extra_connection,
        }
    });
    (format!("http://{address}/v1"), task)
}

fn xai_ws_caller() -> Value {
    let mut caller = xai_caller();
    caller["transport"] = json!("websocket");
    caller
}

async fn run_xai_ws_error(
    api_key: &str,
    message: String,
) -> (
    Result<Value, opencode_rust::openai_chat::Error>,
    WsCapture,
    Value,
) {
    let error_body = json!({"error":{"message":message, "type":"api_error"}});
    let (base, server) = serve_ws(vec![error_body.clone()]).await;
    let caller = xai_ws_caller();
    let result =
        openai_responses::generate(&base, Some(api_key), &caller, Duration::from_secs(10)).await;
    let capture = server.await.unwrap();
    (result, capture, error_body)
}

fn check_xai_ws_capture(capture: &WsCapture, api_key: &str) {
    assert_eq!(capture.target, "/v1/responses");
    assert_bearer(&capture.headers, api_key);
    assert!(capture
        .headers
        .iter()
        .all(|(name, _)| name != "openai-beta"));
    assert_eq!(capture.message["type"], "response.create");
    assert!(capture.message.get("instructions").is_none());
    assert!(capture.message.get("previous_response_id").is_none());
    assert!(
        !capture.extra_message,
        "unexpected automatic WebSocket retry"
    );
    assert!(
        !capture.extra_connection,
        "unexpected fallback or retry connection"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn xai_responses_websocket_error_is_safe_redacted_and_recoverable() {
    let provider_message = "Request validation error: {\"code\":\"400\",\"error\":\"Argument not supported: instructions and previous_response_id together\"}";
    let (result, capture, safe_body) = run_xai_ws_error(API_KEY, provider_message.to_owned()).await;
    check_xai_ws_capture(&capture, API_KEY);
    let error = result.unwrap_err();
    assert_eq!(error.reason, "ProviderInternal");
    assert!(error
        .message
        .contains("Argument not supported: instructions and previous_response_id together"));
    assert_eq!(error.safe_body, Some(safe_body));

    let secret = "XAI_RESPONSES_SYNTHETIC_SECRET_7d2c";
    let secret_message = format!("Request validation error: {{\"detail\":\"{secret}\",\"error\":\"Argument not supported: instructions and previous_response_id together\"}}");
    let (result, capture, _) = run_xai_ws_error(secret, secret_message).await;
    check_xai_ws_capture(&capture, secret);
    let error = result.unwrap_err();
    let exposed = format!(
        "{} {} {:?} {:?}",
        error.message, error, error.safe_body, error
    );
    assert!(!exposed.contains(secret));

    let success_frames = response_frames("Recovered", None);
    let (base, server) = serve_ws(success_frames).await;
    let caller = xai_ws_caller();
    let result = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(result["text"], "Recovered");
    let capture = server.await.unwrap();
    assert_eq!(capture.target, "/v1/responses");
    assert_bearer(&capture.headers, API_KEY);
    assert_eq!(capture.message["type"], "response.create");
    assert!(capture
        .headers
        .iter()
        .all(|(name, _)| name != "openai-beta"));
    assert!(!capture.extra_message);
    assert!(!capture.extra_connection);
}

async fn serve_http_one() -> (String, tokio::task::JoinHandle<CapturedHttpRequest>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_http_async(&mut stream).await;
        let response = "data: {\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"Hello\"},\"finish_reason\":null}]}\n\ndata: {\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\ndata: {\"choices\":[],\"usage\":{\"prompt_tokens\":5,\"completion_tokens\":2,\"total_tokens\":7}}\n\ndata: [DONE]\n\n";
        let header = format!("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", response.len());
        stream.write_all(header.as_bytes()).await.unwrap();
        stream.write_all(response.as_bytes()).await.unwrap();
        let _ = stream.shutdown().await;
        request
    });
    (format!("http://{address}/v1"), task)
}

async fn read_http_async(stream: &mut tokio::net::TcpStream) -> CapturedHttpRequest {
    use tokio::io::AsyncReadExt;
    let mut bytes = Vec::new();
    let mut chunk = [0u8; 8192];
    let (header_end, body_len) = loop {
        if let Some(position) = bytes.windows(4).position(|part| part == b"\r\n\r\n") {
            let header_end = position + 4;
            let text = std::str::from_utf8(&bytes[..position]).unwrap();
            let content_length = text
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>().unwrap())
                .unwrap_or(0);
            break (header_end, content_length);
        }
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0);
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + body_len {
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0);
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

#[tokio::test(flavor = "current_thread")]
async fn xai_chat_route_remains_distinct_from_xai_responses() {
    let caller = json!({
        "model":{"id":"grok-4.6", "provider":"xai", "route":{"id":"xai-chat"}},
        "prompt":"Hello",
        "promptCacheKey":"identity-check"
    });
    let (base, server) = serve_http_one().await;
    let result = openai_chat::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let request = server.await.unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_bearer(&request.headers, API_KEY);
    assert_eq!(request.body["model"], "grok-4.6");
    assert_eq!(
        request.body["messages"],
        json!([{"role":"user", "content":"Hello"}])
    );
    assert!(request.body.get("prompt_cache_key").is_none());
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "x-grok-conv-id" && value == "identity-check"));
    assert_eq!(result["text"], "Hello");
    assert_eq!(
        result["usage"]["providerMetadata"]["xai"],
        json!({"prompt_tokens":5,"completion_tokens":2,"total_tokens":7})
    );
}
