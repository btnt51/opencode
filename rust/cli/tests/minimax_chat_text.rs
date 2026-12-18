use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const FIXTURE: &str =
    include_str!("fixtures/minimax-chat/m3-streams-text-with-thinking-disabled.json");

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn mock(
    body: Vec<u8>,
    content_type: &str,
) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let content_type = content_type.to_owned();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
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

fn assert_post(request: &Request, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(request.body, *expected_body);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
}

fn caller(prompt: &str, max_tokens: u64) -> Value {
    json!({
        "model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},
        "prompt":prompt,
        "generation":{"maxTokens":max_tokens}
    })
}

fn frames() -> Vec<Value> {
    vec![
        json!({"choices":[{"index":0,"delta":{"role":"assistant"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ]
}

fn sse(frames: &[Value], done: bool) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
        body.extend_from_slice(b"\n\n");
    }
    if done {
        body.extend_from_slice(b"data: [DONE]\n\n");
    }
    body
}

#[tokio::test(flavor = "current_thread")]
async fn minimax_recorded_sse_matches_with_clean_eof_and_done() {
    let fixture: Value = serde_json::from_str(FIXTURE).unwrap();
    let interaction = &fixture["interactions"][0];
    let expected_body: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let response_body = interaction["response"]["body"].as_str().unwrap();
    let recorded_frames = response_body
        .lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .map(|data| serde_json::from_str::<Value>(data).unwrap())
        .collect::<Vec<_>>();
    assert!(recorded_frames
        .iter()
        .all(|frame| frame.as_str() != Some("[DONE]")));

    let original_caller = json!({
        "model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},
        "prompt":"What is 173 multiplied by 219? Reply with only the final integer.",
        "generation":{"maxTokens":1536},
        "providerOptions":{"thinking":{"type":"disabled"}}
    });
    let (base_url, server) = mock(
        response_body.as_bytes().to_vec(),
        "text/event-stream; charset=utf-8",
    )
    .await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &original_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, &expected_body);
    assert!(!extra);
    assert!(request.body.get("tools").is_none());
    assert_eq!(result["text"], "37887");
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert_eq!(result["usage"]["inputTokens"], 179);
    assert_eq!(result["usage"]["outputTokens"], 3);
    assert_eq!(result["usage"]["totalTokens"], 182);
    assert_eq!(result["usage"]["nonCachedInputTokens"], 51);
    assert_eq!(result["usage"]["cacheReadInputTokens"], 128);
    assert!(result["usage"].get("cacheWriteInputTokens").is_none());
    assert!(result["usage"].get("reasoningTokens").is_none());
    assert_eq!(
        result["usage"]["providerMetadata"]["minimax"],
        recorded_frames.last().unwrap()["usage"]
    );
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert!(assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .all(|part| part["type"] != "reasoning"));
    assert!(assembled.get("reasoning").is_none());

    let (base_url, server) = mock(
        sse(&recorded_frames, true),
        "text/event-stream; charset=utf-8",
    )
    .await;
    let with_done = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &original_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_post(&request, &expected_body);
    assert!(!extra);
    assert_eq!(with_done, result);
}

#[tokio::test(flavor = "current_thread")]
async fn minimax_provider_options_and_authentication_are_normalized() {
    let mut option_caller = caller("Hello", 128);
    option_caller["providerOptions"] =
        json!({"thinking":{"type":"disabled"},"reasoningSplit":false});
    let (base_url, server) = mock(sse(&frames(), true), "text/event-stream").await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &option_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["thinking"], json!({"type":"disabled"}));
    assert_eq!(request.body["reasoning_split"], false);
    assert_eq!(request.body["max_completion_tokens"], 128);
    assert_eq!(request.body["stream_options"]["include_usage"], true);
    assert!(request.body.get("store").is_none());
    assert!(request
        .headers
        .iter()
        .all(|(name, _)| name != "authorization"));

    let default_caller = caller("Hello", 128);
    let (base_url, server) = mock(sse(&frames(), true), "text/event-stream").await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &default_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["reasoning_split"], true);
    assert!(request.body.get("thinking").is_none());

    let explicit_key = "MINIMAX_SYNTHETIC_KEY";
    let (base_url, server) = mock(sse(&frames(), true), "text/event-stream").await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        Some(explicit_key),
        &default_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    let authorization = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect::<Vec<_>>();
    assert_eq!(authorization, ["Bearer MINIMAX_SYNTHETIC_KEY"]);

    let mut custom_header = default_caller;
    custom_header["headers"] = json!({"x-api-key":"MINIMAX_SYNTHETIC_HEADER_KEY"});
    let (base_url, server) = mock(sse(&frames(), true), "text/event-stream").await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &custom_header,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "x-api-key" && value == "MINIMAX_SYNTHETIC_HEADER_KEY"));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
}

#[tokio::test(flavor = "current_thread")]
async fn invalid_minimax_option_types_fail_before_network() {
    let invalid = [
        json!({"model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},"prompt":"x","providerOptions":{"reasoningSplit":"false"}}),
        json!({"model":{"id":"MiniMax-M3","provider":"minimax","route":{"id":"minimax-chat"}},"prompt":"x","providerOptions":{"thinking":{"type":false}}}),
    ];
    for caller in invalid {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let error = opencode_rust::openai_chat::generate(
            &format!("http://{address}/v1"),
            None,
            &caller,
            Duration::from_secs(3),
        )
        .await
        .unwrap_err();
        assert_eq!(error.reason, "InvalidRequest");
        assert!(
            tokio::time::timeout(Duration::from_millis(200), listener.accept())
                .await
                .is_err()
        );
    }
}
