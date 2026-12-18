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

async fn mock_response(
    status: u16,
    content_type: &str,
    body: Vec<u8>,
) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let content_type = content_type.to_owned();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let reason = if status == 200 { "OK" } else { "Error" };
        let header = format!(
            "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
        stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}"), task)
}

fn assert_post(request: &Request, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/compatible-mode/v1/chat/completions");
    assert_eq!(request.body, *expected_body);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
    assert!(request.body.get("tools").is_none());
    assert!(request.body.get("store").is_none());
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_http_error_does_not_retry_and_next_call_recovers() {
    let caller = json!({
        "model":{"id":"qwen3.7-plus","provider":"alibaba","route":{"id":"alibaba-chat"}},
        "system":"You are concise.",
        "prompt":"Say hello.",
        "generation":{"maxTokens":20,"temperature":0},
        "providerOptions":{"enableThinking":false}
    });
    let expected_body = json!({
        "model":"qwen3.7-plus",
        "messages":[
            {"role":"system","content":"You are concise."},
            {"role":"user","content":"Say hello."}
        ],
        "stream":true,
        "stream_options":{"include_usage":true},
        "max_completion_tokens":20,
        "temperature":0,
        "enable_thinking":false
    });
    let bad_body =
        br#"{"error":{"message":"Bad request","type":"invalid_request_error"}}"#.to_vec();
    let (url, server) = mock_response(400, "application/json", bad_body).await;
    let error = opencode_rust::openai_chat::generate(
        &format!("{url}/compatible-mode/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, &expected_body);
    assert!(!extra, "failed request was retried");
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.status, Some(400));
    assert_eq!(error.message, "Bad request");

    let frames = [
        json!({"choices":[{"index":0,"delta":{"content":"Recovered"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let body = frames
        .iter()
        .flat_map(|frame| {
            [
                b"data: ".to_vec(),
                serde_json::to_vec(frame).unwrap(),
                b"\n\n".to_vec(),
            ]
            .concat()
        })
        .chain(b"data: [DONE]\n\n".iter().copied())
        .collect::<Vec<_>>();
    let (url, server) = mock_response(200, "text/event-stream", body).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{url}/compatible-mode/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, &expected_body);
    assert!(!extra);
    assert_eq!(result["text"], "Recovered");
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_stream_cancel_is_observed_by_parent_before_child_exit() {
    if std::env::var_os("ALIBABA_CANCEL_CHILD").is_some() {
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
        std::env::temp_dir().join(format!("ali-chat-cancel-{}-{nonce}", std::process::id()));
    std::fs::create_dir(&root_path).unwrap();
    let root = OwnedTempRoot(root_path);
    let server_root = root.0.clone();

    let mut server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let frame = json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]});
        let frame_bytes = serde_json::to_vec(&frame).unwrap();
        let chunk = [b"data: ".as_slice(), &frame_bytes, b"\n\n"].concat();
        let headers = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n";
        stream.write_all(headers.as_bytes()).await.unwrap();
        stream
            .write_all(format!("{:X}\r\n", chunk.len()).as_bytes())
            .await
            .unwrap();
        stream.write_all(&chunk).await.unwrap();
        stream.write_all(b"\r\n").await.unwrap();
        let mut byte = [0_u8; 1];
        let closed =
            match tokio::time::timeout(Duration::from_secs(3), stream.read(&mut byte)).await {
                Ok(Ok(0)) => true,
                Ok(Err(error)) if error.kind() == io::ErrorKind::ConnectionReset => true,
                _ => false,
            };
        if closed {
            std::fs::write(server_root.join("tcp-closed"), b"observed").unwrap();
        }
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, closed, extra, address)
    });

    let executable = std::env::current_exe().unwrap();
    let mut child = Command::new(executable)
        .arg("--exact")
        .arg("alibaba_stream_cancel_is_observed_by_parent_before_child_exit")
        .arg("--nocapture")
        .env("ALIBABA_CANCEL_CHILD", "1")
        .env(
            "ALIBABA_CANCEL_URL",
            format!("http://{address}/compatible-mode/v1"),
        )
        .env("ALIBABA_CANCEL_ROOT", &root.0)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();
    let outcome = tokio::time::timeout_at(watchdog_deadline, async {
        let status = match tokio::time::timeout(Duration::from_secs(10), child.wait()).await {
            Ok(status) => status.unwrap(),
            Err(_) => return Err("cancellation child exceeded ten-second scope"),
        };
        let (request, closed, extra, address) =
            match tokio::time::timeout(Duration::from_secs(3), &mut server).await {
                Ok(result) => result.unwrap(),
                Err(_) => return Err("parent did not observe server connection closure"),
            };
        root.remove();
        assert!(
            status.success(),
            "cancellation child did not exit successfully"
        );
        let expected_body = json!({
            "model":"qwen3.7-plus",
            "messages":[
                {"role":"system","content":"You are concise."},
                {"role":"user","content":"Say hello."}
            ],
            "stream":true,
            "stream_options":{"include_usage":true},
            "max_completion_tokens":20,
            "temperature":0,
            "enable_thinking":false
        });
        assert_post(&request, &expected_body);
        assert!(
            closed,
            "server did not observe EOF or reset before child exit"
        );
        assert!(!extra, "cancelled stream made an additional request");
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
        assert!(refused, "listener did not refuse a new connection");
        Ok::<(), &'static str>(())
    })
    .await;
    let failure = match outcome {
        Ok(Ok(())) => return,
        Ok(Err(message)) => message,
        Err(_) => "parent cancellation exceeded forty-second watchdog",
    };
    let _ = child.kill().await;
    let _ = child.wait().await;
    server.abort();
    root.remove();
    panic!("{failure}");
}

async fn cancellation_child() {
    let base_url = std::env::var("ALIBABA_CANCEL_URL").expect("parent URL is required");
    let root = std::path::PathBuf::from(
        std::env::var("ALIBABA_CANCEL_ROOT").expect("parent temporary root is required"),
    );
    let caller = json!({
        "model":{"id":"qwen3.7-plus","provider":"alibaba","route":{"id":"alibaba-chat"}},
        "system":"You are concise.",
        "prompt":"Say hello.",
        "generation":{"maxTokens":20,"temperature":0},
        "providerOptions":{"enableThinking":false}
    });
    let mut events = Vec::new();
    opencode_rust::openai_chat::stream(&base_url, None, &caller, Duration::from_secs(3), |event| {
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
        while !root.join("tcp-closed").exists() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("parent has not observed TCP closure");
}
