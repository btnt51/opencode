use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct Request {
    method: String,
    target: String,
    body: Value,
}

async fn mock(body: Vec<u8>) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(headers.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
        stream.shutdown().await.unwrap();
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    (format!("http://{address}/v1"), task)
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

fn sse(raw_usage: &Value) -> Vec<u8> {
    let frame = json!({
        "choices":[{"delta":{},"finish_reason":"stop"}],
        "usage":raw_usage
    });
    let mut body = b"data: ".to_vec();
    body.extend_from_slice(&serde_json::to_vec(&frame).unwrap());
    body.extend_from_slice(b"\n\ndata: [DONE]\n\n");
    body
}

fn assert_usage(usage: &Value, raw: &Value, cache_read: u64, non_cached: u64, where_: &str) {
    assert_eq!(usage["inputTokens"], 5, "{where_} input tokens");
    assert_eq!(usage["outputTokens"], 2, "{where_} output tokens");
    assert_eq!(usage["totalTokens"], 7, "{where_} total tokens");
    assert_eq!(
        usage["cacheReadInputTokens"], cache_read,
        "{where_} cache read"
    );
    assert_eq!(
        usage["nonCachedInputTokens"], non_cached,
        "{where_} non-cached input"
    );
    assert!(
        usage.get("reasoningTokens").is_none(),
        "{where_} reasoning counter"
    );
    assert!(
        usage.get("cacheWriteInputTokens").is_none(),
        "{where_} cache write counter"
    );
    assert_eq!(
        usage["providerMetadata"]["mistral"],
        raw.clone(),
        "{where_} raw metadata"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_cache_read_and_non_cached_counters_preserve_raw_usage() {
    let caller = json!({
        "model":{"id":"mistral-large-latest"},
        "prompt":"Hello"
    });
    let raw_cases = [
        (
            json!({
                "prompt_tokens":5,
                "completion_tokens":2,
                "total_tokens":7,
                "num_cached_tokens":9
            }),
            5,
            0,
        ),
        (
            json!({
                "prompt_tokens":5,
                "completion_tokens":2,
                "prompt_token_details":{"cached_tokens":2}
            }),
            2,
            3,
        ),
        (
            json!({
                "prompt_tokens":5,
                "completion_tokens":2,
                "prompt_tokens_details":{"cached_tokens":3}
            }),
            3,
            2,
        ),
    ];

    for (index, (raw, cache_read, non_cached)) in raw_cases.into_iter().enumerate() {
        let (base_url, server) = mock(sse(&raw)).await;
        let result =
            opencode_rust::mistral_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
                .await
                .unwrap();
        let (request, extra) = server.await.unwrap();
        assert_eq!(request.method, "POST", "case {index}");
        assert_eq!(request.target, "/v1/chat/completions", "case {index}");
        assert_eq!(
            request.body["model"], "mistral-large-latest",
            "case {index}"
        );
        assert_eq!(
            request.body["messages"],
            json!([{"role":"user","content":"Hello"}])
        );
        assert!(!extra, "case {index} extra request");
        assert_eq!(result["finishReason"]["normalized"], "stop", "case {index}");
        assert_usage(
            &result["usage"],
            &raw,
            cache_read,
            non_cached,
            &format!("case {index} generate"),
        );

        let assembled =
            opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        assert_usage(
            &assembled["usage"],
            &raw,
            cache_read,
            non_cached,
            &format!("case {index} from_events"),
        );
    }
}
