use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn listener() -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let body = concat!(
            "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"ok\"},\"finish_reason\":null}]}\n\n",
            "data: {\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
            "data: [DONE]\n\n"
        );
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(headers.as_bytes()).await.unwrap();
        stream.write_all(body.as_bytes()).await.unwrap();
        stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}"), task)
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

async fn run_case(caller: Value, expected_cache_key: Option<&str>, case_name: &str) {
    let (base_url, server) = listener().await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST", "{case_name}");
    assert_eq!(request.target, "/v1/chat/completions", "{case_name}");
    match expected_cache_key {
        Some(key) => assert_eq!(request.body["prompt_cache_key"], key, "{case_name}"),
        None => assert!(
            request.body.get("prompt_cache_key").is_none(),
            "{case_name}"
        ),
    }
    assert!(
        !request
            .headers
            .iter()
            .any(|(name, _)| name == "x-grok-conv-id"),
        "{case_name}"
    );
    assert!(!extra, "unexpected additional request: {case_name}");
    assert_eq!(result["text"], "ok", "{case_name}");
    assert_eq!(result["finishReason"]["normalized"], "stop", "{case_name}");
    assert_eq!(result["finishReason"]["raw"], "stop", "{case_name}");
}

#[tokio::test(flavor = "current_thread")]
async fn moonshot_prompt_cache_key_capability_and_cache_modes_are_independent() {
    let base = json!({
        "model":{"id":"kimi-k3","provider":"moonshotai","route":{"id":"moonshot-chat"}},
        "prompt":"Hello",
        "promptCacheKey":"session_moonshot_check"
    });
    run_case(
        base.clone(),
        Some("session_moonshot_check"),
        "default capability",
    )
    .await;

    let mut cache_disabled = base.clone();
    cache_disabled["cache"] = json!("none");
    run_case(cache_disabled, None, "cache none").await;

    let mut unsupported = base.clone();
    unsupported["model"]["capabilities"]["promptCacheKey"] = json!(false);
    run_case(unsupported, None, "capability false").await;

    let mut key_omitted = base;
    key_omitted
        .as_object_mut()
        .unwrap()
        .remove("promptCacheKey");
    run_case(key_omitted, None, "key omitted").await;
}
