use futures_util::{SinkExt, StreamExt};
use opencode_rust::openai_responses;
use serde_json::{json, Value};
use std::ops::ControlFlow;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use tokio::net::TcpListener;
use tokio_tungstenite::accept_hdr_async;
use tokio_tungstenite::tungstenite::handshake::server::{Request, Response};
use tokio_tungstenite::tungstenite::Message;

const API_KEY: &str = "test";

struct WsCapture {
    target: String,
    headers: Vec<(String, String)>,
    create: Value,
    closed: bool,
    extra_message: bool,
    extra_connection: bool,
}

async fn serve_ws(
    frames: Vec<Value>,
    hold_until_client_close: bool,
) -> (String, tokio::task::JoinHandle<WsCapture>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (stream, _) = listener.accept().await.unwrap();
        let target = Arc::new(Mutex::new(String::new()));
        let headers = Arc::new(Mutex::new(Vec::new()));
        let saved_target = target.clone();
        let saved_headers = headers.clone();
        let mut socket = accept_hdr_async(stream, move |request: &Request, response: Response| {
            *saved_target.lock().unwrap() = request.uri().path_and_query().unwrap().to_string();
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

        let mut closed = false;
        let mut extra_message = false;
        if hold_until_client_close {
            match tokio::time::timeout(Duration::from_secs(3), socket.next()).await {
                Ok(None) | Ok(Some(Ok(Message::Close(_)))) => closed = true,
                Ok(Some(Ok(Message::Text(_)))) => extra_message = true,
                Ok(Some(Err(_))) | Ok(Some(Ok(_))) | Err(_) => {}
            }
        } else {
            match tokio::time::timeout(Duration::from_secs(3), socket.next()).await {
                Ok(None) | Ok(Some(Ok(Message::Close(_)))) => closed = true,
                Ok(Some(Ok(Message::Text(_)))) => extra_message = true,
                Ok(Some(Err(_))) | Ok(Some(Ok(_))) | Err(_) => {}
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
            create,
            closed,
            extra_message,
            extra_connection,
        }
    });
    (format!("http://{address}/v1"), task)
}

fn caller() -> Value {
    json!({
        "model":{"id":"grok-4.6","provider":"xai","route":{"id":"xai-responses"}},
        "prompt":"Say hello.",
        "transport":"websocket"
    })
}

fn assert_capture(capture: &WsCapture) {
    assert_eq!(capture.target, "/v1/responses");
    assert!(capture
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert!(capture
        .headers
        .iter()
        .all(|(name, _)| name != "openai-beta"));
    assert_eq!(capture.create["type"], "response.create");
    assert!(!capture.extra_message, "unexpected extra WebSocket create");
    assert!(
        !capture.extra_connection,
        "unexpected reconnect or fallback"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn xai_websocket_stream_break_closes_before_terminal_and_generate_recovers() {
    let partial = vec![
        json!({"type":"response.created","response":{"id":"resp_ws"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_1","delta":"Hi"}),
    ];
    let (base, partial_server) = serve_ws(partial, true).await;
    let mut events = Vec::new();
    let stream_result = openai_responses::stream(
        &base,
        Some(API_KEY),
        &caller(),
        Duration::from_secs(10),
        |event| {
            events.push(event.clone());
            ControlFlow::Break(())
        },
    )
    .await;
    assert!(stream_result.is_ok());
    assert_eq!(events, vec![json!({"type":"step-start","index":0})]);
    let partial_capture = partial_server.await.unwrap();
    assert_capture(&partial_capture);
    assert!(partial_capture.closed);

    let recovery_frames = vec![
        json!({"type":"response.created","response":{"id":"resp_recovered"}}),
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_recovered"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_recovered","delta":"Recovered"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_recovered"}}),
        json!({"type":"response.completed","response":{"id":"resp_recovered"}}),
    ];
    let (recovery_base, recovery_server) = serve_ws(recovery_frames, false).await;
    let result = openai_responses::generate(
        &recovery_base,
        Some(API_KEY),
        &caller(),
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(result["text"], "Recovered");
    let recovery_capture = recovery_server.await.unwrap();
    assert_capture(&recovery_capture);
    assert_eq!(recovery_capture.create["type"], "response.create");
    assert!(recovery_capture.closed);
}
