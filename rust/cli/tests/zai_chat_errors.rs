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
    headers: Vec<(String, String)>,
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

fn decode_base64(value: &str) -> Vec<u8> {
    let mut output = Vec::new();
    let mut accumulator = 0_u32;
    let mut bits = 0_u8;
    for byte in value.bytes() {
        let sextet = match byte {
            b'A'..=b'Z' => byte - b'A',
            b'a'..=b'z' => byte - b'a' + 26,
            b'0'..=b'9' => byte - b'0' + 52,
            b'+' => 62,
            b'/' => 63,
            b'=' => break,
            _ => panic!("invalid base64 in public fixture"),
        };
        accumulator = (accumulator << 6) | u32::from(sextet);
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            output.push(((accumulator >> bits) & 0xff) as u8);
            accumulator &= (1_u32 << bits) - 1;
        }
    }
    output
}

fn recorded_caller(body: &Value, disabled_thinking: bool) -> Value {
    let mut caller = json!({
        "model":{"id":body["model"],"provider":"zai","route":{"id":"zai-chat"}},
        "prompt":body["messages"][0]["content"],
        "generation":{"maxTokens":body["max_tokens"]}
    });
    if disabled_thinking {
        caller["providerOptions"] = json!({"thinking":{"type":"disabled"}});
    }
    caller
}

fn cancellation_caller() -> Value {
    json!({
        "model":{"id":"glm-5.3","provider":"zai","route":{"id":"zai-chat"}},
        "prompt":"Say hello.",
        "generation":{"maxTokens":20}
    })
}

fn cancellation_body() -> Value {
    json!({
        "model":"glm-5.3",
        "messages":[{"role":"user","content":"Say hello."}],
        "stream":true,
        "stream_options":{"include_usage":true},
        "max_tokens":20
    })
}

async fn send_response(
    stream: &mut TcpStream,
    status: u16,
    content_type: Option<&str>,
    body: &[u8],
) {
    let reason = match status {
        200 => "OK",
        400 => "Bad Request",
        429 => "Too Many Requests",
        _ => "Error",
    };
    let mut headers = format!(
        "HTTP/1.1 {status} {reason}\r\nContent-Length: {}\r\nConnection: close\r\n",
        body.len()
    );
    if let Some(content_type) = content_type {
        headers.push_str(&format!("Content-Type: {content_type}\r\n"));
    }
    headers.push_str("\r\n");
    stream.write_all(headers.as_bytes()).await.unwrap();
    stream.write_all(body).await.unwrap();
    stream.shutdown().await.unwrap();
}

fn recovery_stream(text: &str) -> Vec<u8> {
    let frames = [
        json!({"choices":[{"index":0,"delta":{"content":text},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(&serde_json::to_vec(&frame).unwrap());
        body.extend_from_slice(b"\n\n");
    }
    body.extend_from_slice(b"data: [DONE]\n\n");
    body
}

#[tokio::test(flavor = "current_thread")]
async fn zai_disabled_thinking_http_error_recovers_and_stream_cancellation_recovers() {
    let cancellation = chat_error_checks::CancelCase {
        test_name: "zai_disabled_thinking_http_error_recovers_and_stream_cancellation_recovers",
        api_path: "/api/paas/v4",
        cancel_caller: cancellation_caller(),
        cancel_body: cancellation_body(),
        recovery_caller: cancellation_caller(),
        recovery_body: cancellation_body(),
        recovery_text: "ZAI cancellation recovery completed.",
    };
    if std::env::var_os("CHAT_ERROR_CANCEL_CHILD").is_some() {
        chat_error_checks::run_cancel_case(cancellation).await;
        return;
    }

    let fixture: Value = serde_json::from_str(include_str!(
        "fixtures/zai-chat/glm-5-3-rejects-disabled-thinking.json"
    ))
    .unwrap();
    let interaction = &fixture["interactions"][0];
    let expected_request: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let error_body = decode_base64(interaction["response"]["body"].as_str().unwrap());
    let error_body_text = std::str::from_utf8(&error_body).unwrap();
    let expected_error: Value = serde_json::from_str(error_body_text).unwrap();
    let server_error_body = error_body.clone();
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut first_stream, _) = listener.accept().await.unwrap();
        let first_request = read_request(&mut first_stream).await.unwrap();
        send_response(&mut first_stream, 400, None, &server_error_body).await;

        let (mut second_stream, _) = listener.accept().await.unwrap();
        let second_request = read_request(&mut second_stream).await.unwrap();
        let body = recovery_stream("ZAI HTTP recovery completed.");
        send_response(&mut second_stream, 200, Some("text/event-stream"), &body).await;
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (first_request, second_request, extra)
    });
    let url = format!("http://{address}/api/paas/v4");
    let caller = recorded_caller(&expected_request, true);
    let error = opencode_rust::openai_chat::generate(&url, None, &caller, Duration::from_secs(3))
        .await
        .unwrap_err();
    let expected_message = expected_error["error"]["message"].as_str().unwrap();
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.provider_code.as_deref(), Some("1210"));
    assert_eq!(error.status, Some(400));
    assert_eq!(error.message, expected_message);
    assert!(!error.is_retryable);
    assert!(error.classification.is_none());
    assert_eq!(error.retry_after_ms, None);
    assert_eq!(
        error.safe_body,
        Some(json!({"error":{"code":"1210","message":expected_message}}))
    );
    let classified =
        opencode_rust::openai_chat::classify_failure(Some(400), error_body_text, None, None);
    assert_eq!(classified.reason, "InvalidRequest");
    assert_eq!(classified.classification, None);
    assert_eq!(classified.provider_code.as_deref(), Some("1210"));

    let mut expected_recovery_body = expected_request.clone();
    expected_recovery_body
        .as_object_mut()
        .unwrap()
        .remove("thinking");
    let recovery_caller = recorded_caller(&expected_recovery_body, false);
    let recovery =
        opencode_rust::openai_chat::generate(&url, None, &recovery_caller, Duration::from_secs(3))
            .await
            .unwrap();
    assert_eq!(recovery["text"], "ZAI HTTP recovery completed.");

    let (first_request, second_request, extra) = server.await.unwrap();
    for (request, expected) in [
        (first_request, expected_request),
        (second_request, expected_recovery_body),
    ] {
        assert_eq!(request.method, "POST");
        assert_eq!(request.target, "/api/paas/v4/chat/completions");
        assert_eq!(request.body, expected);
        assert!(request.headers.iter().any(|(name, value)| {
            name == "content-type" && value.starts_with("application/json")
        }));
    }
    assert!(
        !extra,
        "HTTP error path retried or sent an unexpected request"
    );

    chat_error_checks::run_cancel_case(cancellation).await;
}

struct ClassificationCase {
    status: u16,
    body: Value,
    provider_code: &'static str,
    reason: &'static str,
    retryable: bool,
    classification: Option<&'static str>,
}

fn error_body(code: &str, message: &str) -> Value {
    json!({"error":{"code":code,"message":message}})
}

fn classification_cases() -> Vec<ClassificationCase> {
    vec![
        ClassificationCase { status: 429, body: error_body("1113", "Insufficient balance or no resource package. Please recharge."), provider_code: "1113", reason: "QuotaExceeded", retryable: false, classification: None },
        ClassificationCase { status: 429, body: error_body("1308", "Usage limit reached for 5 hours. Your limit will reset at 2026-10-01 00:00:00"), provider_code: "1308", reason: "QuotaExceeded", retryable: false, classification: None },
        ClassificationCase { status: 429, body: error_body("1309", "Your GLM Coding Plan package has expired and is temporarily unavailable. You can resume using it after renewing the subscription on the official website."), provider_code: "1309", reason: "QuotaExceeded", retryable: false, classification: None },
        ClassificationCase { status: 429, body: error_body("1310", "Weekly/Monthly Limit Exhausted. Your limit will reset at 2026-10-01 00:00:00"), provider_code: "1310", reason: "QuotaExceeded", retryable: false, classification: None },
        ClassificationCase { status: 429, body: error_body("1311", "Your current subscription plan does not yet include access to glm-5"), provider_code: "1311", reason: "QuotaExceeded", retryable: false, classification: None },
        ClassificationCase { status: 429, body: error_body("1314", "Your enterprise package has expired. Please contact your enterprise administrator."), provider_code: "1314", reason: "QuotaExceeded", retryable: false, classification: None },
        ClassificationCase { status: 400, body: error_body("1261", "Prompt 超长"), provider_code: "1261", reason: "InvalidRequest", retryable: false, classification: Some("context-overflow") },
        ClassificationCase { status: 400, body: error_body("1261", "Prompt too long"), provider_code: "1261", reason: "InvalidRequest", retryable: false, classification: Some("context-overflow") },
        ClassificationCase { status: 429, body: error_body("1302", "Rate limit reached for requests"), provider_code: "1302", reason: "RateLimit", retryable: true, classification: None },
        ClassificationCase { status: 429, body: error_body("1305", "The service may be temporarily overloaded, please try again later"), provider_code: "1305", reason: "RateLimit", retryable: true, classification: None },
        ClassificationCase { status: 429, body: error_body("token_quota_exceeded", "Per-minute token throttle"), provider_code: "token_quota_exceeded", reason: "RateLimit", retryable: true, classification: None },
    ]
}

#[tokio::test(flavor = "current_thread")]
async fn zai_provider_codes_classify_quota_context_and_rate_limits() {
    use opencode_rust::openai_chat::classify_failure;

    for case in classification_cases() {
        let body = serde_json::to_string(&case.body).unwrap();
        let error = classify_failure(Some(case.status), &body, None, None);
        assert_eq!(error.code, "PROVIDER_FAILED", "{}", case.provider_code);
        assert_eq!(error.status, Some(case.status), "{}", case.provider_code);
        assert_eq!(error.provider_code.as_deref(), Some(case.provider_code));
        assert_eq!(error.reason, case.reason, "{}", case.provider_code);
        assert_eq!(error.classification.as_deref(), case.classification);
        assert_eq!(error.is_retryable, case.retryable, "{}", case.provider_code);
        assert_eq!(error.retry_after_ms, None, "{}", case.provider_code);
    }

    let wrapped_1309 = json!({
        "type":"error",
        "error":{
            "type":"rate_limit_error",
            "code":"1309",
            "message":"[1309][Your GLM Coding Plan package has expired and is temporarily unavailable. You can resume using it after renewing the subscription on the official website.][20260929132151e73af01340d54b58]"
        }
    });
    let wrapped_1309_text = serde_json::to_string(&wrapped_1309).unwrap();
    let error = classify_failure(Some(429), &wrapped_1309_text, None, None);
    assert_eq!(error.provider_code.as_deref(), Some("1309"));
    assert_eq!(error.reason, "QuotaExceeded");
    assert_eq!(error.classification, None);
    assert!(!error.is_retryable);

    let wrapped_1261 = json!({
        "type":"error",
        "error":{
            "type":"invalid_request_error",
            "code":"1261",
            "message":"[1261][Prompt too long][2026092913]"
        }
    });
    let wrapped_1261_text = serde_json::to_string(&wrapped_1261).unwrap();
    let error = classify_failure(Some(400), &wrapped_1261_text, None, None);
    assert_eq!(error.code, "PROVIDER_FAILED");
    assert_eq!(error.reason, "InvalidRequest");
    assert_eq!(error.classification.as_deref(), Some("context-overflow"));
    assert_eq!(error.provider_code.as_deref(), Some("1261"));
    assert!(!error.is_retryable);

    let policy = "System detected potentially unsafe or sensitive content in input or generation. Please avoid using prompts that may generate sensitive content. Thank you for your cooperation.";
    let content_policy = serde_json::to_string(&error_body("1301", policy)).unwrap();
    let error = classify_failure(Some(400), &content_policy, None, None);
    assert_eq!(error.reason, "ContentPolicy");
    assert_eq!(error.classification, None);
    assert!(!error.is_retryable);

    let server_policy = serde_json::to_string(&error_body("1301", policy)).unwrap();
    assert_ne!(
        classify_failure(Some(500), &server_policy, None, None).reason,
        "ContentPolicy"
    );
    let unrelated_policy = json!({
        "error":{"code":"1301","message":"Bad request","detail":policy}
    });
    let unrelated_policy = serde_json::to_string(&unrelated_policy).unwrap();
    assert_ne!(
        classify_failure(Some(400), &unrelated_policy, None, None).reason,
        "ContentPolicy"
    );
}

async fn http_error_once(
    status: u16,
    body: Vec<u8>,
) -> (opencode_rust::openai_chat::Error, Request, bool) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        send_response(&mut stream, status, Some("application/json"), &body).await;
        let extra = tokio::time::timeout(Duration::from_millis(100), listener.accept())
            .await
            .is_ok();
        (request, extra)
    });
    let error = opencode_rust::openai_chat::generate(
        &format!("http://{address}/api/paas/v4"),
        None,
        &cancellation_caller(),
        Duration::from_secs(3),
    )
    .await
    .unwrap_err();
    let (request, extra) = task.await.unwrap();
    (error, request, extra)
}

#[tokio::test(flavor = "current_thread")]
async fn zai_http_1113_and_1301_are_single_attempt_errors() {
    let quota_body = serde_json::to_vec(&error_body(
        "1113",
        "Insufficient balance or no resource package. Please recharge.",
    ))
    .unwrap();
    let (quota, quota_request, quota_extra) = http_error_once(429, quota_body).await;
    assert_eq!(quota.reason, "QuotaExceeded");
    assert_eq!(quota.provider_code.as_deref(), Some("1113"));
    assert_eq!(quota.status, Some(429));
    assert!(!quota.is_retryable);
    assert!(!quota_extra, "quota error request was retried");
    assert_eq!(quota_request.method, "POST");
    assert_eq!(quota_request.target, "/api/paas/v4/chat/completions");

    let policy = "System detected potentially unsafe or sensitive content in input or generation. Please avoid using prompts that may generate sensitive content. Thank you for your cooperation.";
    let policy_body = serde_json::to_vec(&error_body("1301", policy)).unwrap();
    let (policy_error, policy_request, policy_extra) = http_error_once(400, policy_body).await;
    assert_eq!(policy_error.reason, "ContentPolicy");
    assert_eq!(policy_error.provider_code.as_deref(), Some("1301"));
    assert_eq!(policy_error.status, Some(400));
    assert!(!policy_error.is_retryable);
    assert!(!policy_extra, "content-policy error request was retried");
    assert_eq!(policy_request.method, "POST");
    assert_eq!(policy_request.target, "/api/paas/v4/chat/completions");
}
