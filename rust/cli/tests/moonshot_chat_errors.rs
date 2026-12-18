use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

#[path = "support/chat_error_checks.rs"]
mod chat_error_checks;

struct Request {
    method: String,
    target: String,
    body: Value,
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
    let mut request_line = head.lines().next().unwrap_or_default().split_whitespace();
    let method = request_line.next().unwrap_or_default().to_owned();
    let target = request_line.next().unwrap_or_default().to_owned();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(Request {
        method,
        target,
        body,
    })
}

fn caller() -> Value {
    json!({
        "model": {"id":"kimi-k3","provider":"moonshotai","route":{"id":"moonshot-chat"}},
        "prompt":"Say hello.",
        "generation":{"maxTokens":20}
    })
}

fn expected_body() -> Value {
    json!({
        "model":"kimi-k3",
        "messages":[{"role":"user","content":"Say hello."}],
        "stream":true,
        "stream_options":{"include_usage":true},
        "max_tokens":20
    })
}

async fn send_response(stream: &mut TcpStream, status: u16, content_type: &str, body: &[u8]) {
    let reason = if status == 200 { "OK" } else { "Bad Request" };
    let headers = format!(
        "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        body.len()
    );
    stream.write_all(headers.as_bytes()).await.unwrap();
    stream.write_all(body).await.unwrap();
    stream.shutdown().await.unwrap();
}

#[tokio::test(flavor = "current_thread")]
async fn moonshot_invalid_thinking_keep_is_rejected_without_connecting() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let input = json!({
        "model":{"id":"kimi-k2.6","provider":"moonshotai","route":{"id":"moonshot-chat"}},
        "prompt":"Hello",
        "providerOptions":{"thinking":{"type":"enabled","keep":42}}
    });
    let error = opencode_rust::openai_chat::generate(
        &format!("http://{address}/v1"),
        None,
        &input,
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    assert_eq!(error.code, "INVALID_REQUEST");
    assert_eq!(error.reason, "InvalidRequest");
    assert!(error.message.contains("keep"));
    assert!(!error.message.contains("42"));
    assert!(
        tokio::time::timeout(Duration::from_millis(200), listener.accept())
            .await
            .is_err(),
        "invalid input opened a TCP connection"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn moonshot_http_error_recovers_and_stream_cancellation_recovers() {
    let cancellation = chat_error_checks::CancelCase {
        test_name: "moonshot_http_error_recovers_and_stream_cancellation_recovers",
        api_path: "/v1",
        cancel_caller: caller(),
        cancel_body: expected_body(),
        recovery_caller: caller(),
        recovery_body: expected_body(),
        recovery_text: "Moonshot cancellation recovery completed.",
    };
    if std::env::var_os("CHAT_ERROR_CANCEL_CHILD").is_some() {
        chat_error_checks::run_cancel_case(cancellation).await;
        return;
    }

    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut first_stream, _) = listener.accept().await.unwrap();
        let first_request = read_request(&mut first_stream).await.unwrap();
        send_response(
            &mut first_stream,
            400,
            "application/json",
            br#"{"error":{"message":"Bad request"}}"#,
        )
        .await;

        let (mut second_stream, _) = listener.accept().await.unwrap();
        let second_request = read_request(&mut second_stream).await.unwrap();
        let response_body = concat!(
            "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"HTTP recovery completed.\"},\"finish_reason\":null}]}\n\n",
            "data: {\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
            "data: [DONE]\n\n"
        );
        send_response(
            &mut second_stream,
            200,
            "text/event-stream",
            response_body.as_bytes(),
        )
        .await;
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (first_request, second_request, extra)
    });

    let url = format!("http://{address}/v1");
    let error = opencode_rust::openai_chat::generate(&url, None, &caller(), Duration::from_secs(3))
        .await
        .unwrap_err();
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.status, Some(400));
    assert_eq!(error.message, "Bad request");

    let recovery_caller = json!({
        "model":{"id":"kimi-k3","provider":"moonshotai","route":{"id":"moonshot-chat"}},
        "prompt":"Say hello.",
        "generation":{"maxTokens":20}
    });
    let recovery =
        opencode_rust::openai_chat::generate(&url, None, &recovery_caller, Duration::from_secs(3))
            .await
            .unwrap();
    assert_eq!(recovery["text"], "HTTP recovery completed.");

    let (first_request, second_request, extra) = task.await.unwrap();
    for request in [first_request, second_request] {
        assert_eq!(request.method, "POST");
        assert_eq!(request.target, "/v1/chat/completions");
        assert_eq!(request.body, expected_body());
    }
    assert!(
        !extra,
        "HTTP error path retried or sent an unexpected request"
    );

    chat_error_checks::run_cancel_case(cancellation).await;
}
