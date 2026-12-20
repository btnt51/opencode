use opencode_rust::openai_responses;
use serde_json::{json, Value};
use std::io;
use std::ops::ControlFlow;
use std::process::Stdio;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::process::Command;

const API_KEY: &str = "test";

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
        assert!(!self.0.exists(), "test-owned directory was not removed");
    }
}

impl Drop for OwnedTempRoot {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn caller() -> Value {
    json!({
        "model":{
            "id":"muse-spark-1.3",
            "provider":"meta",
            "route":{"id":"meta-responses"}
        },
        "prompt":"Hello"
    })
}

async fn read_request(stream: &mut TcpStream) -> io::Result<Request> {
    let mut bytes = Vec::new();
    let mut chunk = [0u8; 2048];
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

async fn http_response(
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
        let phrase = match status {
            200 => "OK",
            400 => "Bad Request",
            _ => "Error",
        };
        let header = format!(
            "HTTP/1.1 {status} {phrase}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
        let _ = stream.shutdown().await;
        let extra = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        (request, extra)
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

fn assert_post(request: &Request, api_key: &str) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "authorization" && value == &format!("Bearer {api_key}"))
            .count(),
        1
    );
    assert_eq!(request.body["model"], "muse-spark-1.3");
    assert_eq!(request.body["store"], false);
    assert_eq!(
        request.body["include"],
        json!(["reasoning.encrypted_content"])
    );
    assert_eq!(request.body["stream"], true);
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_http_400_preserves_public_provider_error_fields_without_retry() {
    let body = serde_json::to_vec(&json!({"error":{
        "code":"fixture_invalid",
        "message":"Fixture invalid"
    }}))
    .unwrap();
    let (base, server) = http_response(400, "application/json", body).await;
    let error = openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(3))
        .await
        .unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, API_KEY);
    assert!(!extra);
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.status, Some(400));
    assert_eq!(error.provider_code.as_deref(), Some("fixture_invalid"));
    assert!(!error.is_retryable);
    assert!(error.message.contains("Fixture invalid"));
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_http_error_redacts_echoed_synthetic_api_key_from_all_public_fields() {
    let secret = "META_RESPONSES_ECHO_KEY_c91f4b";
    let body = serde_json::to_vec(&json!({"error":{"message":secret}})).unwrap();
    let (base, server) = http_response(400, "application/json", body).await;
    let error = openai_responses::generate(&base, Some(secret), &caller(), Duration::from_secs(3))
        .await
        .unwrap_err();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, secret);
    assert!(!extra);
    let exposed = format!(
        "{} {} {} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
        error.code,
        error.message,
        error,
        error,
        error.reason,
        error.provider_code,
        error.status,
        error.is_retryable,
        error.retry_after_ms,
        error.classification,
        error.safe_body
    );
    assert!(!exposed.contains(secret));
}

fn write_chunk(frame: &Value) -> Vec<u8> {
    let body = [
        b"data: ".as_slice(),
        &serde_json::to_vec(frame).unwrap(),
        b"\n\n",
    ]
    .concat();
    [
        format!("{:X}\r\n", body.len()).into_bytes(),
        body,
        b"\r\n".to_vec(),
    ]
    .concat()
}

fn is_peer_closed(result: io::Result<usize>) -> bool {
    match result {
        Ok(0) => true,
        Err(error) => matches!(
            error.kind(),
            io::ErrorKind::ConnectionReset
                | io::ErrorKind::ConnectionAborted
                | io::ErrorKind::BrokenPipe
        ),
        Ok(_) => false,
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_responses_stream_child_is_reaped_after_cancel_close_and_explicit_recovery() {
    if std::env::var_os("OPEN_RESPONSES_ERRORS_CHILD").is_some() {
        stream_child().await;
        return;
    }
    tokio::time::timeout(Duration::from_secs(40), run_cancellation_parent())
        .await
        .expect("Responses cancellation test exceeded its 40-second watchdog");
}

async fn run_cancellation_parent() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let root_path = std::env::temp_dir().join(format!(
        "open-responses-errors-{}-{nonce}",
        std::process::id()
    ));
    std::fs::create_dir(&root_path).unwrap();
    let root = OwnedTempRoot(root_path);
    std::fs::write(root.0.join("owned"), b"test-owned data").unwrap();
    let server_root = root.0.clone();
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let first = read_request(&mut stream).await.unwrap();
        let headers = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n";
        stream.write_all(headers.as_bytes()).await.unwrap();
        let added = json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_cancel"}});
        let delta =
            json!({"type":"response.output_text.delta","item_id":"msg_cancel","delta":"Hello"});
        stream.write_all(&write_chunk(&added)).await.unwrap();
        stream.write_all(&write_chunk(&delta)).await.unwrap();
        let mut byte = [0u8; 1];
        let closed = is_peer_closed(
            tokio::time::timeout(Duration::from_secs(3), stream.read(&mut byte))
                .await
                .unwrap_or_else(|_| {
                    Err(io::Error::new(
                        io::ErrorKind::TimedOut,
                        "stream remained open",
                    ))
                }),
        );
        if closed {
            std::fs::write(server_root.join("stream-closed"), b"observed").unwrap();
        }

        let (mut recovered_stream, _) =
            tokio::time::timeout(Duration::from_secs(10), listener.accept())
                .await
                .expect("explicit recovery request did not arrive")
                .unwrap();
        let recovered = read_request(&mut recovered_stream).await.unwrap();
        let frames = vec![
            json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_recovered"}}),
            json!({"type":"response.output_text.delta","item_id":"msg_recovered","delta":"Recovered"}),
            json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_recovered"}}),
            json!({"type":"response.completed","response":{"id":"resp_recovered"}}),
        ];
        let response = sse(&frames);
        let response_headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            response.len()
        );
        recovered_stream
            .write_all(response_headers.as_bytes())
            .await
            .unwrap();
        recovered_stream.write_all(&response).await.unwrap();
        let _ = recovered_stream.shutdown().await;
        let extra = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        (first, closed, recovered, extra, address)
    });

    let executable = std::env::current_exe().unwrap();
    let mut process = Command::new(executable)
        .arg("--exact")
        .arg("meta_responses_stream_child_is_reaped_after_cancel_close_and_explicit_recovery")
        .arg("--nocapture")
        .env("OPEN_RESPONSES_ERRORS_CHILD", "1")
        .env("OPEN_RESPONSES_ERRORS_URL", format!("http://{address}/v1"))
        .env("OPEN_RESPONSES_ERRORS_ROOT", &root.0)
        .kill_on_drop(true)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .unwrap();
    let status = match tokio::time::timeout(Duration::from_secs(10), process.wait()).await {
        Ok(status) => status.unwrap(),
        Err(_) => {
            let _ = process.kill().await;
            let _ = process.wait().await;
            server.abort();
            root.remove();
            panic!("Responses cancellation child exceeded 10 seconds");
        }
    };
    let (first, closed, recovered, extra, address) =
        tokio::time::timeout(Duration::from_secs(10), server)
            .await
            .expect("Responses server task exceeded its deadline")
            .unwrap();
    root.remove();
    assert!(status.success());
    assert!(
        closed,
        "stream peer did not observe EOF/reset before recovery"
    );
    assert!(!extra, "cancellation or recovery caused another request");
    assert_post(&first, API_KEY);
    assert_post(&recovered, API_KEY);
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
    assert!(
        refusal,
        "closed Responses listener did not refuse a new connection"
    );
}

async fn stream_child() {
    let url = std::env::var("OPEN_RESPONSES_ERRORS_URL").expect("parent must provide loopback URL");
    let root = std::path::PathBuf::from(
        std::env::var("OPEN_RESPONSES_ERRORS_ROOT").expect("parent must provide owned test root"),
    );
    let input = caller();
    let mut events = Vec::new();
    openai_responses::stream(
        &url,
        Some(API_KEY),
        &input,
        Duration::from_secs(3),
        |event| {
            events.push(event.clone());
            ControlFlow::Break(())
        },
    )
    .await
    .unwrap();
    assert_eq!(events, vec![json!({"type":"step-start","index":0})]);
    tokio::time::timeout(Duration::from_secs(3), async {
        while !root.join("stream-closed").exists() {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("parent did not observe stream closure before child recovery");

    let recovered = openai_responses::generate(&url, Some(API_KEY), &input, Duration::from_secs(3))
        .await
        .unwrap();
    assert_eq!(recovered["text"], "Recovered");
    assert_eq!(
        recovered["events"]
            .as_array()
            .unwrap()
            .iter()
            .find(|event| event["type"] == "finish")
            .unwrap()["providerMetadata"],
        json!({"meta":{"responseId":"resp_recovered"}})
    );
}
