use serde_json::{json, Value};
use std::io;
use std::ops::ControlFlow;
use std::process::Stdio;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::process::Command;

pub struct CancelCase {
    pub test_name: &'static str,
    pub api_path: &'static str,
    pub cancel_caller: Value,
    pub cancel_body: Value,
    pub recovery_caller: Value,
    pub recovery_body: Value,
    pub recovery_text: &'static str,
}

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

pub async fn run_cancel_case(case: CancelCase) {
    if std::env::var_os("CHAT_ERROR_CANCEL_CHILD").is_some() {
        cancel_child(&case).await;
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
        std::env::temp_dir().join(format!("chat-error-cancel-{}-{nonce}", std::process::id()));
    std::fs::create_dir(&root_path).unwrap();
    let root = OwnedTempRoot(root_path);
    let server_root = root.0.clone();
    let api_path = case.api_path.to_owned();

    let mut server = tokio::spawn(async move {
        let (mut first_stream, _) = listener.accept().await.unwrap();
        let first_request = read_request(&mut first_stream).await.unwrap();
        let hello = json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]});
        let hello_bytes = serde_json::to_vec(&hello).unwrap();
        let chunk = [b"data: ".as_slice(), &hello_bytes, b"\n\n"].concat();
        let headers = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n";
        first_stream.write_all(headers.as_bytes()).await.unwrap();
        first_stream
            .write_all(format!("{:X}\r\n", chunk.len()).as_bytes())
            .await
            .unwrap();
        first_stream.write_all(&chunk).await.unwrap();
        first_stream.write_all(b"\r\n").await.unwrap();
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
            std::fs::write(server_root.join("first-closed"), b"observed").unwrap();
        }
        if !closed {
            return (first_request, None, false, false, address);
        }

        let second = tokio::time::timeout(Duration::from_secs(7), listener.accept()).await;
        let Ok(Ok((mut second_stream, _))) = second else {
            return (first_request, None, true, false, address);
        };
        let second_request = read_request(&mut second_stream).await.unwrap();
        let result_frame = json!({"choices":[{"index":0,"delta":{"content":case.recovery_text},"finish_reason":null}]});
        let finish_frame = json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]});
        let mut recovery_body = Vec::new();
        for frame in [result_frame, finish_frame] {
            recovery_body.extend_from_slice(b"data: ");
            recovery_body.extend_from_slice(&serde_json::to_vec(&frame).unwrap());
            recovery_body.extend_from_slice(b"\n\n");
        }
        recovery_body.extend_from_slice(b"data: [DONE]\n\n");
        let response_headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            recovery_body.len()
        );
        second_stream
            .write_all(response_headers.as_bytes())
            .await
            .unwrap();
        second_stream.write_all(&recovery_body).await.unwrap();
        second_stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (first_request, Some(second_request), true, extra, address)
    });

    let mut child = Command::new(std::env::current_exe().unwrap())
        .arg("--exact")
        .arg(case.test_name)
        .arg("--nocapture")
        .env("CHAT_ERROR_CANCEL_CHILD", "1")
        .env(
            "CHAT_ERROR_CANCEL_URL",
            format!("http://{address}{}", case.api_path),
        )
        .env("CHAT_ERROR_CANCEL_ROOT", &root.0)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();

    let outcome = tokio::time::timeout_at(watchdog_deadline, async {
        let status = match tokio::time::timeout(Duration::from_secs(10), child.wait()).await {
            Ok(status) => status.unwrap(),
            Err(_) => return Err("cancellation child exceeded ten-second scope"),
        };
        let (first_request, second_request, closed, extra, address) =
            match tokio::time::timeout(Duration::from_secs(8), &mut server).await {
                Ok(result) => result.unwrap(),
                Err(_) => return Err("parent did not observe the server exchanges"),
            };
        root.remove();
        assert!(
            status.success(),
            "cancellation child did not exit successfully"
        );
        assert_request(&first_request, &case.cancel_body, &api_path);
        assert!(closed, "listener did not observe EOF before child recovery");
        let second_request =
            second_request.expect("same child process did not make explicit recovery call");
        assert_request(&second_request, &case.recovery_body, &api_path);
        assert!(!extra, "child made an unexpected extra request");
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

async fn cancel_child(case: &CancelCase) {
    let url = std::env::var("CHAT_ERROR_CANCEL_URL").expect("parent URL is required");
    let root = std::path::PathBuf::from(
        std::env::var("CHAT_ERROR_CANCEL_ROOT").expect("parent temporary root is required"),
    );
    let mut events = Vec::new();
    opencode_rust::openai_chat::stream(
        &url,
        None,
        &case.cancel_caller,
        Duration::from_secs(3),
        |event| {
            events.push(event.clone());
            if event["type"] == "step-start" {
                ControlFlow::Break(())
            } else {
                ControlFlow::Continue(())
            }
        },
    )
    .await
    .unwrap();
    assert_eq!(events, vec![json!({"type":"step-start","index":0})]);
    tokio::time::timeout(Duration::from_secs(3), async {
        while !root.join("first-closed").exists() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("parent has not observed the first stream connection close");
    let result = opencode_rust::openai_chat::generate(
        &url,
        None,
        &case.recovery_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    assert_eq!(result["text"], case.recovery_text);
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

fn assert_request(request: &Request, expected_body: &Value, path: &str) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, format!("{path}/chat/completions"));
    assert_eq!(request.body, *expected_body);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
}
