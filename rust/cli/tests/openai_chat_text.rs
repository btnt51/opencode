use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const TX01: &str = include_str!("fixtures/openai-chat/candidate.json");
const SC01: &str = include_str!("fixtures/openai-chat/eof-contract.json");

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn mock_openai(
    status: u16,
    frames: Vec<Value>,
    content_type: String,
) -> (String, tokio::task::JoinHandle<CapturedRequest>) {
    let body = sse_body(frames);
    mock_response(status, content_type, body).await
}

fn sse_body(frames: Vec<Value>) -> String {
    let mut sse = String::new();
    for frame in frames {
        if frame.as_str() == Some("[DONE]") {
            sse.push_str("data: [DONE]\n\n");
        } else {
            sse.push_str("data: ");
            sse.push_str(&serde_json::to_string(&frame).unwrap());
            sse.push_str("\n\n");
        }
    }
    sse
}

async fn mock_response(
    status: u16,
    content_type: String,
    body: String,
) -> (String, tokio::task::JoinHandle<CapturedRequest>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let body_len = body.len();
        let response = format!(
            "HTTP/1.1 {status} OK\r\nContent-Type: {content_type}\r\nContent-Length: {body_len}\r\nConnection: close\r\n\r\n{body}"
        );
        stream.write_all(response.as_bytes()).await.unwrap();
        stream.shutdown().await.unwrap();
        request
    });
    (format!("http://{address}/v1"), task)
}

async fn mock_redirect(target: String) -> (String, tokio::task::JoinHandle<CapturedRequest>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let response = format!(
            "HTTP/1.1 302 Found\r\nLocation: {target}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
        );
        stream.write_all(response.as_bytes()).await.unwrap();
        stream.shutdown().await.unwrap();
        request
    });
    (format!("http://{address}/v1"), task)
}

async fn monitor_second_origin(
    frames: Vec<Value>,
) -> (String, tokio::task::JoinHandle<Option<CapturedRequest>>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let accepted = tokio::time::timeout(Duration::from_secs(4), listener.accept()).await;
        let Ok(Ok((mut stream, _))) = accepted else {
            return None;
        };
        let request = read_request(&mut stream).await.unwrap();
        let body = sse_body(frames);
        let response = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
            body.len()
        );
        stream.write_all(response.as_bytes()).await.unwrap();
        stream.shutdown().await.unwrap();
        Some(request)
    });
    (format!("http://{address}/v1"), task)
}

async fn read_request(stream: &mut TcpStream) -> io::Result<CapturedRequest> {
    let mut bytes = Vec::new();
    let mut chunk = [0_u8; 2048];
    let (header_end, content_length) = loop {
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            let header_end = position + 4;
            let headers = std::str::from_utf8(&bytes[..position])
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
            let content_length = headers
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

    let header_text = std::str::from_utf8(&bytes[..header_end - 4])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    let mut lines = header_text.lines();
    let request_line = lines
        .next()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "request line missing"))?;
    let mut parts = request_line.split_whitespace();
    let method = parts.next().unwrap_or_default().to_owned();
    let target = parts.next().unwrap_or_default().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(CapturedRequest {
        method,
        target,
        headers,
        body,
    })
}

fn fixture(value: &str) -> Value {
    serde_json::from_str(value).unwrap()
}

fn caller(tx01: &Value) -> Value {
    tx01["caller"].clone()
}

fn assert_request(request: CapturedRequest, expected_body: &Value) {
    assert_request_headers(request, expected_body, None, None);
}

fn assert_request_headers(
    request: CapturedRequest,
    expected_body: &Value,
    expected_api_key: Option<&str>,
    expected_custom_header: Option<(&str, &str)>,
) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    let content_type = request
        .headers
        .iter()
        .find(|(name, _)| name == "content-type")
        .map(|(_, value)| value.split(';').next().unwrap_or(value).trim());
    assert_eq!(content_type, Some("application/json"));
    let authorization = request
        .headers
        .iter()
        .find(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str());
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, _)| name == "authorization")
            .count(),
        if expected_api_key.is_some() { 1 } else { 0 }
    );
    let expected_authorization = expected_api_key.map(|key| format!("Bearer {key}"));
    assert_eq!(authorization, expected_authorization.as_deref());
    if let Some((name, value)) = expected_custom_header {
        assert!(request.headers.iter().any(|(actual_name, actual_value)| {
            actual_name.eq_ignore_ascii_case(name) && actual_value == value
        }));
    }
    assert_eq!(&request.body, expected_body);
}

#[tokio::test(flavor = "current_thread")]
async fn tx01_sse_matches_public_reference() {
    let tx01 = fixture(TX01);
    let frames = tx01["response"]["frames"].as_array().unwrap().clone();
    let status = tx01["response"]["status"].as_u64().unwrap() as u16;
    let content_type = tx01["response"]["content_type"].as_str().unwrap();
    let (base_url, server) = mock_openai(status, frames, content_type.to_owned()).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &caller(&tx01),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let request = server.await.unwrap();
    assert_request(request, &tx01["request"]["body"]);

    let mut expected = tx01["result"].clone();
    expected.as_object_mut().unwrap().remove("classification");
    assert_eq!(result, expected);
}

#[tokio::test(flavor = "current_thread")]
async fn normal_eof_finishes_text_without_usage_or_sentinel() {
    let tx01 = fixture(TX01);
    let sc01 = fixture(SC01);
    let frames = sc01["input"]["frames"].as_array().unwrap().clone();
    assert_eq!(sc01["input"]["sentinel_present"], json!(false));
    let (base_url, server) =
        mock_openai(200, frames, "text/event-stream; charset=utf-8".to_owned()).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &caller(&tx01),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let request = server.await.unwrap();
    assert_request(request, &tx01["request"]["body"]);
    assert_eq!(result, sc01["expected"]);
}

fn assert_limit_error(result: Result<Value, opencode_rust::openai_chat::Error>, canary: &str) {
    let error = match result {
        Err(error) => error,
        Ok(_) => panic!("over-limit response unexpectedly succeeded"),
    };
    assert_eq!(error.code, "LIMIT_EXCEEDED");
    assert!(
        !error.message.contains(canary),
        "error exposed raw provider payload"
    );
}

async fn recover_after_limit(tx01: &Value) {
    let frames = tx01["response"]["frames"].as_array().unwrap().clone();
    let status = tx01["response"]["status"].as_u64().unwrap() as u16;
    let content_type = tx01["response"]["content_type"]
        .as_str()
        .unwrap()
        .to_owned();
    let (base_url, server) = mock_openai(status, frames, content_type).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &caller(tx01),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let request = server.await.unwrap();
    assert_request(request, &tx01["request"]["body"]);
    let mut expected = tx01["result"].clone();
    expected.as_object_mut().unwrap().remove("classification");
    assert_eq!(result, expected);
}

#[tokio::test(flavor = "current_thread")]
async fn oversized_sse_event_with_delimiter_is_rejected_and_recovers() {
    let tx01 = fixture(TX01);
    let canary = "EVENT_LIMIT_CANARY";
    let padding = format!("{canary}{}", "x".repeat(65_600));
    let frame = json!({
        "choices": [{"index": 0, "delta": {"content": "ok"}, "finish_reason": null}],
        "padding": padding,
    });
    let event = format!("data: {}\n\n", serde_json::to_string(&frame).unwrap());
    assert!(event.len() > 65_536);
    assert!(event.len() < 1_048_576);
    let (base_url, server) =
        mock_response(200, "text/event-stream; charset=utf-8".to_owned(), event).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &caller(&tx01),
        Duration::from_secs(3),
    )
    .await;
    let request = server.await.unwrap();
    assert_request(request, &tx01["request"]["body"]);
    assert_limit_error(result, canary);
    recover_after_limit(&tx01).await;
}

#[tokio::test(flavor = "current_thread")]
async fn oversized_sse_line_without_lf_is_rejected_and_recovers() {
    let tx01 = fixture(TX01);
    let canary = "NO_LF_LIMIT_CANARY";
    let padding = format!("{canary}{}", "x".repeat(65_600));
    let frame = json!({"choices": [], "padding": padding});
    let line = format!("data: {}", serde_json::to_string(&frame).unwrap());
    assert!(line.len() > 65_536);
    assert!(line.len() < 1_048_576);
    let (base_url, server) =
        mock_response(200, "text/event-stream; charset=utf-8".to_owned(), line).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &caller(&tx01),
        Duration::from_secs(3),
    )
    .await;
    let request = server.await.unwrap();
    assert_request(request, &tx01["request"]["body"]);
    assert_limit_error(result, canary);
    recover_after_limit(&tx01).await;
}

#[tokio::test(flavor = "current_thread")]
async fn oversized_sse_body_with_small_events_is_rejected_and_recovers() {
    let tx01 = fixture(TX01);
    let canary = "BODY_LIMIT_CANARY";
    let padding = format!("{canary}{}", "x".repeat(56_000));
    let frame = json!({"choices": [], "padding": padding});
    let event = format!("data: {}\n\n", serde_json::to_string(&frame).unwrap());
    assert!(event.len() < 65_536);
    let body = event.repeat(19) + "data: [DONE]\n\n";
    assert!(body.len() > 1_048_576);
    let (base_url, server) =
        mock_response(200, "text/event-stream; charset=utf-8".to_owned(), body).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &caller(&tx01),
        Duration::from_secs(3),
    )
    .await;
    let request = server.await.unwrap();
    assert_request(request, &tx01["request"]["body"]);
    assert_limit_error(result, canary);
    recover_after_limit(&tx01).await;
}

#[tokio::test(flavor = "current_thread")]
async fn oversized_assembled_text_with_small_events_is_rejected_and_recovers() {
    let tx01 = fixture(TX01);
    let canary = "TEXT_LIMIT_CANARY";
    let first = format!("{canary}{}", "é".repeat(16_390));
    let second = format!("{canary}{}", "界".repeat(10_950));
    assert!(first.len() + second.len() > 65_536);
    let frames = vec![
        json!({"choices": [{"index": 0, "delta": {"content": first}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {"content": second}, "finish_reason": null}]}),
        json!({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        json!("[DONE]"),
    ];
    let body = sse_body(frames);
    assert!(body.len() < 1_048_576);
    assert!(body.lines().all(|line| line.len() < 65_536));
    let (base_url, server) =
        mock_response(200, "text/event-stream; charset=utf-8".to_owned(), body).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &caller(&tx01),
        Duration::from_secs(3),
    )
    .await;
    let request = server.await.unwrap();
    assert_request(request, &tx01["request"]["body"]);
    assert_limit_error(result, canary);
    recover_after_limit(&tx01).await;
}

#[tokio::test(flavor = "current_thread")]
async fn caller_headers_are_sent_and_redirect_does_not_forward_them() {
    let tx01 = fixture(TX01);
    let mut custom_caller = caller(&tx01);
    custom_caller["headers"] = json!({
        "x-native-check": "OWN_CANARY",
        "Authorization": "Caller-Authorization-Must-Be-Replaced",
    });
    let frames = tx01["response"]["frames"].as_array().unwrap().clone();
    let status = tx01["response"]["status"].as_u64().unwrap() as u16;
    let content_type = tx01["response"]["content_type"]
        .as_str()
        .unwrap()
        .to_owned();
    let (base_url, server) = mock_openai(status, frames.clone(), content_type).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        Some("library-key"),
        &custom_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let request = server.await.unwrap();
    assert_request_headers(
        request,
        &tx01["request"]["body"],
        Some("library-key"),
        Some(("x-native-check", "OWN_CANARY")),
    );
    let mut expected = tx01["result"].clone();
    expected.as_object_mut().unwrap().remove("classification");
    assert_eq!(result, expected);

    let (second_url, second_server) = monitor_second_origin(frames).await;
    let redirect_target = format!("{second_url}/chat/completions");
    let (base_url, first_server) = mock_redirect(redirect_target).await;
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        Some("library-key"),
        &custom_caller,
        Duration::from_secs(3),
    )
    .await;
    let first_request = first_server.await.unwrap();
    assert_request_headers(
        first_request,
        &tx01["request"]["body"],
        Some("library-key"),
        Some(("x-native-check", "OWN_CANARY")),
    );
    let error = match result {
        Err(error) => error,
        Ok(_) => panic!("redirected provider response unexpectedly succeeded"),
    };
    assert!(!error.message.contains("OWN_CANARY"));
    assert!(!error.message.contains("library-key"));
    assert!(
        second_server.await.unwrap().is_none(),
        "redirect reached a second origin"
    );

    recover_after_limit(&tx01).await;
}
