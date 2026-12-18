use serde_json::{json, Value};
use std::io;
use std::ops::ControlFlow;
use std::process::Stdio;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::process::Command;

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

struct OwnedTempRoot(std::path::PathBuf);

impl OwnedTempRoot {
    fn remove(&self) {
        let _ = std::fs::remove_dir_all(&self.0);
        assert!(
            !self.0.exists(),
            "parent did not remove its owned temporary root"
        );
    }
}

impl Drop for OwnedTempRoot {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn caller() -> Value {
    json!({"model": {"id": "fixture"}, "prompt": "Hello"})
}

async fn read_request(stream: &mut TcpStream) -> io::Result<Request> {
    let mut bytes = Vec::new();
    let mut chunk = [0_u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let text = std::str::from_utf8(&bytes[..position])
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
            let content_length = text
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
                "headers ended early",
            ));
        }
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + content_length {
        let count = stream.read(&mut chunk).await?;
        if count == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "body ended early",
            ));
        }
        bytes.extend_from_slice(&chunk[..count]);
    }
    let head = std::str::from_utf8(&bytes[..header_end - 4])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    let mut lines = head.lines();
    let mut request_line = lines.next().unwrap_or_default().split_whitespace();
    let method = request_line.next().unwrap_or_default().to_owned();
    let target = request_line.next().unwrap_or_default().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(Request {
        method,
        target,
        headers,
        body,
    })
}

async fn response(
    status: u16,
    content_type: &str,
    body: Vec<u8>,
    extra_headers: &[(&str, &str)],
) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let content_type = content_type.to_owned();
    let extra_headers = extra_headers
        .iter()
        .map(|(name, value)| ((*name).to_owned(), (*value).to_owned()))
        .collect::<Vec<_>>();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let reason = if status == 200 { "OK" } else { "Error" };
        let mut headers = format!(
            "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n",
            body.len()
        );
        for (name, value) in extra_headers {
            headers.push_str(&format!("{name}: {value}\r\n"));
        }
        headers.push_str("\r\n");
        stream.write_all(headers.as_bytes()).await.unwrap();
        let _ = stream.write_all(&body).await;
        let _ = stream.shutdown().await;
        let extra_request = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra_request)
    });
    (format!("http://{address}/v1"), task)
}

async fn sse(frames: &[Value]) -> Vec<u8> {
    let mut bytes = Vec::new();
    for frame in frames {
        if frame.as_str() == Some("[DONE]") {
            bytes.extend_from_slice(b"data: [DONE]\n\n");
        } else {
            bytes.extend_from_slice(b"data: ");
            bytes.extend_from_slice(&serde_json::to_vec(frame).unwrap());
            bytes.extend_from_slice(b"\n\n");
        }
    }
    bytes
}

fn assert_post(request: &Request) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
}

async fn call(
    url: &str,
    api_key: Option<&str>,
    input: &Value,
) -> Result<(), opencode_rust::openai_chat::Error> {
    opencode_rust::openai_chat::generate(url, api_key, input, Duration::from_secs(3))
        .await
        .map(|_| ())
}

#[tokio::test(flavor = "current_thread")]
async fn provider_error_redacts_bearer_and_oauth_fields() {
    let secret = "TEST_SYNTHETIC_OAUTH_SECRET_89c1";
    let body = serde_json::to_vec(&json!({"error": {
        "message": format!("Bad request (Bearer {secret})"),
        "type": "invalid_request_error",
        "bearer": secret,
        "oauth": {"access_token": secret}
    }}))
    .unwrap();
    let (url, server) = response(400, "application/json", body, &[]).await;
    let error = call(&url, Some(secret), &caller()).await.unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request);
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, _)| name == "authorization")
            .count(),
        1
    );
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "authorization" && value == &format!("Bearer {secret}") }));
    assert!(!extra);
    let exposed = format!(
        "{} {} {} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
        error.code,
        error.message,
        error,
        error,
        error.reason,
        error.provider_code,
        error.status,
        error.is_retryable,
        error.retry_after_ms,
        error.safe_body
    );
    assert!(!exposed.contains(secret));
}

#[tokio::test(flavor = "current_thread")]
async fn echoed_api_key_is_removed_from_http_error() {
    let secret = "ER02_ECHO_SECRET_c712";
    let body = serde_json::to_vec(&json!({"error": {
        "message": secret,
        "type": "invalid_request_error"
    }}))
    .unwrap();
    let (url, server) = response(400, "application/json", body, &[]).await;
    let error = call(&url, Some(secret), &caller()).await.unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request);
    let authorization = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect::<Vec<_>>();
    let expected_authorization = format!("Bearer {secret}");
    assert_eq!(authorization, [expected_authorization.as_str()]);
    assert!(!extra);
    let exposed = format!(
        "{} {} {} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
        error.code,
        error.message,
        error,
        error,
        error.reason,
        error.provider_code,
        error.status,
        error.is_retryable,
        error.retry_after_ms,
        error.safe_body
    );
    assert!(
        !exposed.contains(secret),
        "HTTP error exposed the synthetic key"
    );
    assert!(
        !error.message.is_empty(),
        "HTTP error message must remain useful"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn stream_continues_through_terminal_events() {
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"content": "Hello"}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!("[DONE]"),
    ];
    let (url, server) = response(200, "text/event-stream", sse(&frames).await, &[]).await;
    let mut events = Vec::new();
    opencode_rust::openai_chat::stream(&url, None, &caller(), Duration::from_secs(3), |event| {
        events.push(event.clone());
        ControlFlow::Continue(())
    })
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_post(&request);
    assert!(!extra);
    assert_eq!(
        events
            .iter()
            .map(|event| event["type"].as_str().unwrap())
            .collect::<Vec<_>>(),
        [
            "step-start",
            "text-start",
            "text-delta",
            "text-end",
            "step-finish",
            "finish"
        ]
    );
    assert_eq!(events[2]["text"], "Hello");
    assert_eq!(
        events[5]["reason"],
        json!({"normalized": "stop", "raw": "stop"})
    );
    assert!(events[5].get("usage").is_none());
}

#[tokio::test(flavor = "current_thread")]
async fn http_400_maps_to_provider_error() {
    let body = br#"{"error":{"message":"Bad request","type":"invalid_request_error"}}"#.to_vec();
    let (url, server) = response(400, "application/json", body, &[]).await;
    let error = call(&url, None, &caller()).await.unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request);
    assert!(!extra);
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.status, Some(400));
    assert_eq!(error.message, "Bad request");
}

#[tokio::test(flavor = "current_thread")]
async fn invalid_sse_event_maps_to_protocol_error() {
    let frames =
        vec![json!({"choices": [{"index": 0, "delta": {"content": 123}, "finish_reason": null}]})];
    let (url, server) = response(200, "text/event-stream", sse(&frames).await, &[]).await;
    let error = call(&url, None, &caller()).await.unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request);
    assert!(!extra);
    assert_eq!(error.code, "PROVIDER_PROTOCOL");
    assert_eq!(error.reason, "InvalidProviderOutput");
    assert!(error
        .message
        .contains("Invalid openai/openai-chat stream event"));
}

#[tokio::test(flavor = "current_thread")]
async fn incomplete_tool_delta_returns_safe_protocol_error() {
    let mut input = caller();
    input["tools"] = json!([{"type": "function", "function": {"name": "lookup", "parameters": {"type": "object"}}}]);
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call_1", "function": {"arguments": "{}"}}]}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}),
        json!("[DONE]"),
    ];
    let (url, server) = response(200, "text/event-stream", sse(&frames).await, &[]).await;
    let error = call(&url, None, &input).await.unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request);
    assert!(!extra);
    assert_eq!(error.code, "PROVIDER_PROTOCOL");
    assert_eq!(error.reason, "InvalidProviderOutput");
    assert!(error
        .message
        .contains("OpenAI Chat tool call delta is missing id or name"));
    assert_eq!(
        error.safe_body,
        Some(json!({"choices": [{"finish_reason": "tool_calls"}]}))
    );
}

#[tokio::test(flavor = "current_thread")]
async fn unsupported_media_is_rejected_without_connecting() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let input = json!({
        "model": {"id": "fixture"},
        "messages": [{"role": "user", "content": [{"type": "media", "media": {
            "source": {"type": "base64", "data": "AAECAw==", "mediaType": "audio/mpeg"}
        }}]}]
    });
    let error = call(&format!("http://{address}/v1"), None, &input)
        .await
        .unwrap_err();
    assert_eq!(error.code, "INVALID_REQUEST");
    assert!(error
        .message
        .contains("OpenAI Chat does not support media type audio/mpeg"));
    assert!(
        tokio::time::timeout(Duration::from_millis(200), listener.accept())
            .await
            .is_err()
    );
}

#[test]
fn classify_failure_preserves_public_provider_and_transport_codes() {
    use opencode_rust::openai_chat::classify_failure;
    assert_eq!(
        classify_failure(Some(429), "{}", None, None).provider_code,
        None
    );
    assert_eq!(
        classify_failure(
            Some(404),
            r#"{"error":{"code":"model_not_found"}}"#,
            None,
            None
        )
        .provider_code,
        Some("model_not_found".to_owned())
    );
    assert_eq!(classify_failure(None, "", None, None).provider_code, None);
    assert_eq!(
        classify_failure(None, "", None, Some("ECONNRESET")).provider_code,
        Some("ECONNRESET".to_owned())
    );
}

#[tokio::test(flavor = "current_thread")]
async fn rate_limit_bodies_are_classified_without_retry_and_recover() {
    let bodies = [
        json!({"message":"Tokens per minute limit exceeded - too many tokens processed.","type":"too_many_tokens_error","param":"quota","code":"token_quota_exceeded"}),
        json!({"message":"Token limit reached: too many tokens per minute for this model."}),
        json!({"error":{"message":"User 10s request rate limit exhausted (3 of 3).","type":"rate_limit_exceeded","code":null}}),
    ];
    for body in bodies {
        let (url, server) = response(
            429,
            "application/json",
            serde_json::to_vec(&body).unwrap(),
            &[("Retry-After", "4")],
        )
        .await;
        let error = call(&url, None, &caller()).await.unwrap_err();
        let (request, extra) = server.await.unwrap();
        assert_post(&request);
        assert!(!extra, "rate limited request was retried");
        assert_eq!(error.reason, "RateLimit");
        assert!(error.is_retryable);
        assert_eq!(error.retry_after_ms, Some(4000));
    }
    let (url, server) = response(
        200,
        "text/event-stream",
        sse(&[
            json!({"choices": [{"index": 0, "delta": {"content": "Recovered"}, "finish_reason": null}]}),
            json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
            json!("[DONE]"),
        ])
        .await,
        &[],
    )
    .await;
    let result =
        opencode_rust::openai_chat::generate(&url, None, &caller(), Duration::from_secs(3))
            .await
            .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_post(&request);
    assert!(!extra);
    assert_eq!(result["text"], "Recovered");
}

#[tokio::test(flavor = "current_thread")]
async fn cancellation_child_is_reaped_and_owned_root_is_removed() {
    if std::env::var_os("OPENAI_CHAT_CANCEL_CHILD").is_some() {
        cancellation_child().await;
        return;
    }
    let expected: Value =
        serde_json::from_str(include_str!("fixtures/openai-chat/cancel-expectation.json")).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let root_path =
        std::env::temp_dir().join(format!("openai-chat-cancel-{}-{nonce}", std::process::id()));
    std::fs::create_dir(&root_path).unwrap();
    let root = OwnedTempRoot(root_path);
    let server_root = root.0.clone();
    std::fs::write(root.0.join("owned"), b"owned test data").unwrap();
    let child = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let frame = json!({"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Hello"}, "finish_reason": null}]});
        let body = [
            b"data: ".as_slice(),
            &serde_json::to_vec(&frame).unwrap(),
            b"\n\n",
        ]
        .concat();
        let headers = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n";
        stream.write_all(headers.as_bytes()).await.unwrap();
        stream
            .write_all(format!("{:X}\r\n", body.len()).as_bytes())
            .await
            .unwrap();
        stream.write_all(&body).await.unwrap();
        stream.write_all(b"\r\n").await.unwrap();
        let mut byte = [0_u8; 1];
        let closed = matches!(
            tokio::time::timeout(Duration::from_secs(3), stream.read(&mut byte)).await,
            Ok(Ok(0))
        );
        if closed {
            std::fs::write(server_root.join("stream-closed"), b"observed").unwrap();
        }
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, closed, extra, address)
    });
    let executable = std::env::current_exe().unwrap();
    let mut process = Command::new(executable)
        .arg("--exact")
        .arg("cancellation_child_is_reaped_and_owned_root_is_removed")
        .arg("--nocapture")
        .env("OPENAI_CHAT_CANCEL_CHILD", "1")
        .env("OPENAI_CHAT_CANCEL_URL", format!("http://{address}/v1"))
        .env("OPENAI_CHAT_CANCEL_ROOT", &root.0)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();
    let status = match tokio::time::timeout(Duration::from_secs(10), process.wait()).await {
        Ok(status) => status.unwrap(),
        Err(_) => {
            let _ = process.kill().await;
            let _ = process.wait().await;
            child.abort();
            root.remove();
            panic!("child exceeded public scope deadline");
        }
    };
    let (request, closed, extra, address) = tokio::time::timeout(Duration::from_secs(3), child)
        .await
        .expect("listener did not observe cancellation")
        .unwrap();
    root.remove();
    assert!(status.success());
    assert!(closed, "stream connection was not closed promptly");
    assert!(!extra, "cancelled stream caused another request");
    assert_eq!(
        request.method,
        expected["request"]["method"].as_str().unwrap()
    );
    assert_eq!(
        request.target,
        expected["request"]["path"].as_str().unwrap()
    );
    assert_eq!(request.body, expected["request"]["body"]);
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, _)| name == "authorization")
            .count(),
        0
    );
    let refusal = tokio::time::timeout(Duration::from_secs(3), async {
        loop {
            match TcpStream::connect(address).await {
                Err(error) if error.kind() == io::ErrorKind::ConnectionRefused => break true,
                Err(_) => tokio::time::sleep(Duration::from_millis(20)).await,
                Ok(stream) => {
                    drop(stream);
                    break false;
                }
            }
        }
    })
    .await
    .unwrap_or(false);
    assert!(refusal, "listener did not refuse a new connection");
}

async fn cancellation_child() {
    let url =
        std::env::var("OPENAI_CHAT_CANCEL_URL").expect("parent must provide the loopback URL");
    let root = std::path::PathBuf::from(
        std::env::var("OPENAI_CHAT_CANCEL_ROOT").expect("parent must provide its owned root"),
    );
    let input = json!({
        "model": {"id":"gpt-4o-mini", "compatibility":{"supportsStore":true,"maxTokensField":"max_completion_tokens"}},
        "system":"You are concise.",
        "prompt":"Say hello.",
        "generation":{"maxTokens":20,"temperature":0,"store":false}
    });
    let mut events = Vec::new();
    opencode_rust::openai_chat::stream(&url, None, &input, Duration::from_secs(3), |event| {
        events.push(event.clone());
        if event["type"] == "step-start" {
            ControlFlow::Break(())
        } else {
            ControlFlow::Continue(())
        }
    })
    .await
    .unwrap();
    assert_eq!(events, vec![json!({"type":"step-start","index":0})]);
    tokio::time::timeout(Duration::from_secs(3), async {
        while !root.join("stream-closed").exists() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("parent did not observe TCP EOF before child completion");
}
