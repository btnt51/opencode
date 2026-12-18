use serde_json::{json, Map, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct Fixture {
    name: &'static str,
    source: &'static str,
}

const FIXTURES: [Fixture; 15] = [
    Fixture {
        name: "glm-4-7-streams-thinking-disabled.json",
        source: include_str!("fixtures/zai-chat/glm-4-7-streams-thinking-disabled.json"),
    },
    Fixture {
        name: "glm-4-7-streams-thinking-enabled.json",
        source: include_str!("fixtures/zai-chat/glm-4-7-streams-thinking-enabled.json"),
    },
    Fixture {
        name: "glm-5-2-streams-high-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-high-effort.json"),
    },
    Fixture {
        name: "glm-5-2-streams-low-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-low-effort.json"),
    },
    Fixture {
        name: "glm-5-2-streams-max-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-max-effort.json"),
    },
    Fixture {
        name: "glm-5-2-streams-medium-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-medium-effort.json"),
    },
    Fixture {
        name: "glm-5-2-streams-minimal-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-minimal-effort.json"),
    },
    Fixture {
        name: "glm-5-2-streams-none-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-none-effort.json"),
    },
    Fixture {
        name: "glm-5-2-streams-thinking-disabled.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-thinking-disabled.json"),
    },
    Fixture {
        name: "glm-5-2-streams-thinking-enabled.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-thinking-enabled.json"),
    },
    Fixture {
        name: "glm-5-2-streams-xhigh-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-2-streams-xhigh-effort.json"),
    },
    Fixture {
        name: "glm-5-3-streams-default-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-3-streams-default-effort.json"),
    },
    Fixture {
        name: "glm-5-3-streams-high-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-3-streams-high-effort.json"),
    },
    Fixture {
        name: "glm-5-3-streams-low-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-3-streams-low-effort.json"),
    },
    Fixture {
        name: "glm-5-3-streams-max-effort.json",
        source: include_str!("fixtures/zai-chat/glm-5-3-streams-max-effort.json"),
    },
];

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

fn caller_for(request_body: &Value) -> Value {
    let mut caller = json!({
        "model": {
            "id": request_body["model"],
            "provider": "zai",
            "namespace": "zai",
            "route": {"id": "zai-chat"}
        },
        "prompt": request_body["messages"][0]["content"],
        "generation": {"maxTokens": request_body["max_tokens"]}
    });
    let mut options = Map::new();
    if let Some(effort) = request_body.get("reasoning_effort") {
        options.insert("reasoningEffort".into(), effort.clone());
    }
    if let Some(thinking) = request_body.get("thinking") {
        options.insert("thinking".into(), thinking.clone());
    }
    if !options.is_empty() {
        caller["providerOptions"] = Value::Object(options);
    }
    caller
}

async fn generate_once(
    caller: &Value,
    response_body: &str,
    content_type: &str,
    expected_body: &Value,
    case_name: &str,
) -> Value {
    let (base_url, server) = mock(response_body.as_bytes().to_vec(), content_type).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST", "{case_name}");
    assert_eq!(request.target, "/v1/chat/completions", "{case_name}");
    assert_eq!(request.body, expected_body.clone(), "{case_name}");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!extra, "unexpected additional request: {case_name}");
    result
}

fn raw_reasoning_and_text(body: &str) -> (String, String) {
    let mut text = String::new();
    let mut reasoning = String::new();
    for line in body.lines() {
        let Some(data) = line.strip_prefix("data: ") else {
            continue;
        };
        if data == "[DONE]" {
            continue;
        }
        let frame: Value = serde_json::from_str(data).unwrap();
        for choice in frame["choices"].as_array().into_iter().flatten() {
            if let Some(value) = choice["delta"]["content"].as_str() {
                text.push_str(value);
            }
            if let Some(value) = choice["delta"]["reasoning_content"].as_str() {
                reasoning.push_str(value);
            }
        }
    }
    (text, reasoning)
}

fn raw_usage(body: &str) -> Value {
    body.lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .filter(|data| *data != "[DONE]")
        .filter_map(|data| serde_json::from_str::<Value>(data).ok())
        .filter_map(|frame| frame.get("usage").cloned())
        .last()
        .unwrap()
}

fn assert_usage(result: &Value, usage: &Value, case_name: &str) {
    assert_eq!(
        result["usage"]["inputTokens"], usage["prompt_tokens"],
        "{case_name}"
    );
    assert_eq!(
        result["usage"]["outputTokens"], usage["completion_tokens"],
        "{case_name}"
    );
    assert_eq!(
        result["usage"]["totalTokens"], usage["total_tokens"],
        "{case_name}"
    );
    assert_eq!(result["usage"]["cacheReadInputTokens"], 0, "{case_name}");
    assert_eq!(
        result["usage"]["nonCachedInputTokens"], usage["prompt_tokens"],
        "{case_name}"
    );
    assert!(
        result["usage"].get("cacheWriteInputTokens").is_none(),
        "{case_name}"
    );
    assert_eq!(
        result["usage"]["providerMetadata"]["zai"],
        usage.clone(),
        "{case_name}"
    );
    if let Some(reasoning_tokens) = usage["completion_tokens_details"].get("reasoning_tokens") {
        assert_eq!(
            result["usage"]["reasoningTokens"],
            reasoning_tokens.clone(),
            "{case_name}"
        );
    } else {
        assert!(
            result["usage"].get("reasoningTokens").is_none(),
            "{case_name}"
        );
    }
}

#[tokio::test(flavor = "current_thread")]
async fn replay_all_zai_chat_text_records_and_default_glm_53_eof_repeat() {
    for fixture_case in FIXTURES {
        let fixture: Value = serde_json::from_str(fixture_case.source).unwrap();
        let interaction = &fixture["interactions"][0];
        let expected_body: Value =
            serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
        let response_body = interaction["response"]["body"].as_str().unwrap();
        let content_type = interaction["response"]["headers"]["content-type"]
            .as_str()
            .unwrap();
        assert!(
            response_body.ends_with("data: [DONE]\n\n"),
            "{}",
            fixture_case.name
        );
        let caller = caller_for(&expected_body);
        let result = generate_once(
            &caller,
            response_body,
            content_type,
            &expected_body,
            fixture_case.name,
        )
        .await;
        assert_eq!(result["text"], "37887", "{}", fixture_case.name);
        assert_eq!(
            result["finishReason"],
            json!({"normalized":"stop","raw":"stop"}),
            "{}",
            fixture_case.name
        );
        let (expected_text, expected_reasoning) = raw_reasoning_and_text(response_body);
        assert_eq!(result["text"], expected_text, "{}", fixture_case.name);
        let assembled =
            opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        if fixture_case.name.contains("thinking-disabled") {
            assert!(
                assembled.get("reasoning").is_none(),
                "{}",
                fixture_case.name
            );
            assert!(assembled["message"]["content"]
                .as_array()
                .unwrap()
                .iter()
                .all(|part| part["type"] != "reasoning"));
        } else {
            assert_eq!(
                assembled["reasoning"], expected_reasoning,
                "{}",
                fixture_case.name
            );
        }
        assert_usage(&result, &raw_usage(response_body), fixture_case.name);

        if fixture_case.name == "glm-5-3-streams-default-effort.json" {
            let body_without_done = response_body
                .strip_suffix("data: [DONE]\n\n")
                .expect("default GLM 5.3 response must have the exact DONE suffix");
            let repeated = generate_once(
                &caller,
                body_without_done,
                content_type,
                &expected_body,
                "GLM 5.3 clean EOF repeat",
            )
            .await;
            assert_eq!(repeated, result, "GLM 5.3 clean EOF repeat");
        }
    }
}

fn base_caller(model_id: &str, max_tokens: u64) -> Value {
    json!({
        "model":{"id":model_id,"provider":"zai","namespace":"zai","route":{"id":"zai-chat"}},
        "prompt":"Hello",
        "generation":{"maxTokens":max_tokens}
    })
}

fn function_tool() -> Value {
    json!([{
        "type":"function",
        "function":{
            "name":"lookup",
            "description":"Look up a value",
            "parameters":{
                "type":"object",
                "properties":{"query":{"type":"string"}},
                "required":["query"]
            }
        }
    }])
}

async fn request_body_for(caller: &Value) -> Value {
    let response_body = concat!(
        "data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"ok\"},\"finish_reason\":null}]}\n\n",
        "data: {\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
        "data: [DONE]\n\n"
    );
    let (base_url, server) = mock(response_body.as_bytes().to_vec(), "text/event-stream").await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(result["text"], "ok");
    assert!(!extra);
    request.body
}

#[tokio::test(flavor = "current_thread")]
async fn zai_provider_options_map_false_unknown_strings_and_tool_stream_defaults() {
    let mut mapped = base_caller("glm-5.3", 128);
    mapped["providerOptions"] = json!({
        "thinking":{"clear_thinking":false},
        "doSample":false,
        "requestID":"request-check",
        "userID":"user-check",
        "responseFormat":{"type":"json_object"},
        "toolStream":false
    });
    mapped["tools"] = function_tool();
    let body = request_body_for(&mapped).await;
    assert_eq!(body["thinking"], json!({"clear_thinking":false}));
    assert_eq!(body["do_sample"], false);
    assert_eq!(body["request_id"], "request-check");
    assert_eq!(body["user_id"], "user-check");
    assert_eq!(body["response_format"], json!({"type":"json_object"}));
    assert_eq!(body["tool_stream"], false);
    assert_eq!(body["max_tokens"], 128);
    assert!(body.get("doSample").is_none());
    assert!(body.get("requestID").is_none());
    assert!(body.get("userID").is_none());
    assert!(body.get("responseFormat").is_none());
    assert!(body.get("toolStream").is_none());

    let mut future = base_caller("glm-5.3", 128);
    future["providerOptions"] = json!({
        "thinking":{"type":"future-thinking","clear_thinking":true},
        "reasoningEffort":"future-effort",
        "responseFormat":{"type":"future-format"}
    });
    let future_body = request_body_for(&future).await;
    assert_eq!(
        future_body["thinking"],
        json!({"type":"future-thinking","clear_thinking":true})
    );
    assert_eq!(future_body["reasoning_effort"], "future-effort");
    assert_eq!(
        future_body["response_format"],
        json!({"type":"future-format"})
    );

    for (model, expected) in [
        ("glm-4.5", None),
        ("glm-4.6", Some(true)),
        ("glm-4.7", Some(true)),
        ("glm-5.3", Some(true)),
    ] {
        let mut caller = base_caller(model, 128);
        caller["tools"] = function_tool();
        let request_body = request_body_for(&caller).await;
        match expected {
            Some(value) => assert_eq!(request_body["tool_stream"], value, "{model}"),
            None => assert!(request_body.get("tool_stream").is_none(), "{model}"),
        }
    }

    let no_tools = request_body_for(&base_caller("glm-5.3", 128)).await;
    assert!(no_tools.get("tool_stream").is_none());
}

#[tokio::test(flavor = "current_thread")]
async fn invalid_zai_option_types_are_rejected_before_network_access() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    for provider_options in [
        json!({"thinking":{"clear_thinking":"false"}}),
        json!({"requestID":42}),
    ] {
        let mut caller = base_caller("glm-5.3", 128);
        caller["providerOptions"] = provider_options;
        let error = opencode_rust::openai_chat::generate(
            &format!("http://{address}/v1"),
            None,
            &caller,
            Duration::from_secs(3),
        )
        .await
        .unwrap_err();
        assert_eq!(error.code, "INVALID_REQUEST");
        assert_eq!(error.reason, "InvalidRequest");
    }
    assert!(
        tokio::time::timeout(Duration::from_millis(200), listener.accept())
            .await
            .is_err(),
        "invalid Z.AI options opened a TCP connection"
    );
}
