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

impl Drop for OwnedTempRoot {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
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

fn caller(prompt: &str) -> Value {
    json!({
        "model":{"id":"mistral-large-latest"},
        "prompt":prompt,
        "generation":{"maxTokens":20}
    })
}

fn expected_body(prompt: &str) -> Value {
    json!({
        "model":"mistral-large-latest",
        "messages":[{"role":"user","content":prompt}],
        "stream":true,
        "max_tokens":20
    })
}

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
        body.extend_from_slice(b"\n\n");
    }
    body.extend_from_slice(b"data: [DONE]\n\n");
    body
}

async fn send_response(stream: &mut TcpStream, status: u16, content_type: &str, body: &[u8]) {
    let reason = if status == 400 { "Bad Request" } else { "OK" };
    let headers = format!(
        "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        body.len()
    );
    stream.write_all(headers.as_bytes()).await.unwrap();
    stream.write_all(body).await.unwrap();
    stream.shutdown().await.unwrap();
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_http_400_maps_safely_without_retry_and_recovers() {
    let expected_request = expected_body("Hello");
    let error_body = br#"{"error":{"code":"fixture_invalid","message":"Fixture invalid"}}"#;
    let recovered_body = sse(&[
        json!({"choices":[{"index":0,"delta":{"content":"Recovered"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ]);
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut first_stream, _) = listener.accept().await.unwrap();
        let first_request = read_request(&mut first_stream).await.unwrap();
        send_response(&mut first_stream, 400, "application/json", error_body).await;
        let (mut second_stream, _) = listener.accept().await.unwrap();
        let second_request = read_request(&mut second_stream).await.unwrap();
        send_response(
            &mut second_stream,
            200,
            "text/event-stream",
            &recovered_body,
        )
        .await;
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (first_request, second_request, extra)
    });
    let base_url = format!("http://{address}/v1");
    let error = opencode_rust::mistral_chat::generate(
        &base_url,
        None,
        &caller("Hello"),
        Duration::from_secs(5),
    )
    .await
    .unwrap_err();
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.status, Some(400));
    assert_eq!(error.provider_code.as_deref(), Some("fixture_invalid"));
    assert!(!error.is_retryable);
    assert!(!error.message.is_empty());
    assert_eq!(error.message, "Fixture invalid");

    let recovered = opencode_rust::mistral_chat::generate(
        &base_url,
        None,
        &caller("Recover"),
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    assert_eq!(recovered["text"], "Recovered");
    assert_eq!(recovered["finishReason"]["normalized"], "stop");

    let (first_request, second_request, extra) = server.await.unwrap();
    for (request, expected) in [
        (first_request, expected_request),
        (second_request, expected_body("Recover")),
    ] {
        assert_eq!(request.method, "POST");
        assert_eq!(request.target, "/v1/chat/completions");
        assert_eq!(request.body, expected);
        assert!(request.headers.iter().any(|(name, value)| {
            name == "content-type" && value.starts_with("application/json")
        }));
    }
    assert!(
        !extra,
        "HTTP 400 call was retried or another request was sent"
    );
}

async fn cancellation_child() {
    let url = std::env::var("MISTRAL_CANCEL_URL").expect("parent must supply loopback URL");
    let root = std::path::PathBuf::from(
        std::env::var("MISTRAL_CANCEL_ROOT").expect("parent must supply owned root"),
    );
    let input = caller("Hello");
    let mut events = Vec::new();
    opencode_rust::mistral_chat::stream(&url, None, &input, Duration::from_secs(5), |event| {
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
        while !root.join("stream-eof").exists() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("parent did not confirm EOF before recovery");

    let recovered = opencode_rust::mistral_chat::generate(
        &url,
        None,
        &caller("Recover"),
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    assert_eq!(recovered["text"], "Recovered");
    assert_eq!(recovered["finishReason"]["normalized"], "stop");
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_stream_cancellation_is_reaped_and_recovers_after_eof() {
    if std::env::var_os("MISTRAL_CANCEL_CHILD").is_some() {
        cancellation_child().await;
        return;
    }

    let watchdog_deadline = tokio::time::Instant::now() + Duration::from_secs(40);
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let root_path =
        std::env::temp_dir().join(format!("mistral-cancel-{}-{nonce}", std::process::id()));
    std::fs::create_dir(&root_path).unwrap();
    let root = OwnedTempRoot(root_path);
    let server_root = root.0.clone();
    let mut server = tokio::spawn(async move {
        let (mut first_stream, _) = listener.accept().await.unwrap();
        let first_request = read_request(&mut first_stream).await.unwrap();
        let first_frame = json!({
            "choices":[{"index":0,"delta":{"content":"Hello"},"finish_reason":null}]
        });
        let first_chunk = [
            b"data: ".as_slice(),
            &serde_json::to_vec(&first_frame).unwrap(),
            b"\n\n",
        ]
        .concat();
        first_stream
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n")
            .await
            .unwrap();
        first_stream
            .write_all(format!("{:X}\r\n", first_chunk.len()).as_bytes())
            .await
            .unwrap();
        first_stream.write_all(&first_chunk).await.unwrap();
        first_stream.write_all(b"\r\n").await.unwrap();
        first_stream.flush().await.unwrap();

        let mut byte = [0_u8; 1];
        let closed = match tokio::time::timeout(
            Duration::from_secs(3),
            first_stream.read(&mut byte),
        )
        .await
        {
            Ok(Ok(0)) => true,
            Ok(Err(error)) if error.kind() == io::ErrorKind::ConnectionReset => true,
            _ => false,
        };
        if closed {
            std::fs::write(server_root.join("stream-eof"), b"observed").unwrap();
        }
        if !closed {
            return (first_request, None, false, false, address);
        }

        let second = tokio::time::timeout(Duration::from_secs(7), listener.accept()).await;
        let Ok(Ok((mut second_stream, _))) = second else {
            return (first_request, None, true, false, address);
        };
        let second_request = read_request(&mut second_stream).await.unwrap();
        let recovery_body = sse(&[
            json!({"choices":[{"index":0,"delta":{"content":"Recovered"},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ]);
        send_response(&mut second_stream, 200, "text/event-stream", &recovery_body).await;
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (first_request, Some(second_request), true, extra, address)
    });

    let executable = std::env::current_exe().unwrap();
    let mut child = Command::new(executable)
        .arg("--exact")
        .arg("mistral_stream_cancellation_is_reaped_and_recovers_after_eof")
        .arg("--nocapture")
        .env("MISTRAL_CANCEL_CHILD", "1")
        .env("MISTRAL_CANCEL_URL", format!("http://{address}/v1"))
        .env("MISTRAL_CANCEL_ROOT", &root.0)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();

    let outcome = tokio::time::timeout_at(watchdog_deadline, async {
        let status = match tokio::time::timeout(Duration::from_secs(10), child.wait()).await {
            Ok(status) => status.map_err(|_| "cancellation child wait failed")?,
            Err(_) => return Err("cancellation child exceeded ten-second scope"),
        };
        let server_result = match tokio::time::timeout(Duration::from_secs(10), &mut server).await {
            Ok(result) => result.map_err(|_| "loopback server task failed")?,
            Err(_) => return Err("loopback server exceeded close window"),
        };
        let (first_request, second_request, closed, extra, address) = server_result;
        if !status.success() {
            return Err("cancellation child did not exit successfully");
        }
        if !closed {
            return Err("stream was released without client EOF/reset");
        }
        if first_request.method != "POST"
            || first_request.target != "/v1/chat/completions"
            || first_request.body != expected_body("Hello")
        {
            return Err("cancellation request did not match the public request");
        }
        let Some(second_request) = second_request else {
            return Err("child did not issue recovery request");
        };
        if second_request.method != "POST"
            || second_request.target != "/v1/chat/completions"
            || second_request.body != expected_body("Recover")
        {
            return Err("recovery request did not match the public request");
        }
        if extra {
            return Err("child issued an unexpected request");
        }

        let refused = tokio::time::timeout(Duration::from_secs(3), async {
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
        if !refused {
            return Err("listener did not refuse a new connection");
        }
        Ok::<(), &'static str>(())
    })
    .await;
    match outcome {
        Ok(Ok(())) => {}
        Ok(Err(message)) => {
            let _ = child.kill().await;
            let _ = child.wait().await;
            server.abort();
            panic!("{message}");
        }
        Err(_) => {
            let _ = child.kill().await;
            let _ = child.wait().await;
            server.abort();
            panic!("parent cancellation exceeded forty-second watchdog");
        }
    }
    drop(root);
}
