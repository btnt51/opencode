use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const QWEN_DISABLED: &str = include_str!("fixtures/alibaba-chat/qwen-disabled.json");
const CASES: &str = include_str!("fixtures/alibaba-chat/cases.json");

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn json_fixture(source: &str) -> Value {
    serde_json::from_str(source).unwrap()
}

async fn mock(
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

async fn read_request(stream: &mut TcpStream) -> io::Result<Request> {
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

fn assert_request(request: &Request, expected_body: &Value, expected_key: Option<&str>) {
    assert_eq!(request.method, "POST");
    assert!(request.target.ends_with("/chat/completions"));
    assert_eq!(request.body, *expected_body);
    let content_type = request
        .headers
        .iter()
        .find(|(name, _)| name == "content-type");
    assert!(content_type.is_some_and(|(_, value)| value.starts_with("application/json")));
    let authorization = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect::<Vec<_>>();
    match expected_key {
        Some(key) => {
            let expected = format!("Bearer {key}");
            assert_eq!(authorization, [expected.as_str()]);
        }
        None => assert!(authorization.is_empty()),
    }
}

fn frames_from_recorded_body(body: &str) -> (Vec<Value>, bool) {
    let mut frames = Vec::new();
    let mut sentinel = false;
    for line in body.lines() {
        if let Some(data) = line.strip_prefix("data: ") {
            if data == "[DONE]" {
                sentinel = true;
            } else {
                frames.push(serde_json::from_str(data).unwrap());
            }
        }
    }
    (frames, sentinel)
}

fn sse(frames: &[Value], done: bool) -> Vec<u8> {
    let mut output = Vec::new();
    for frame in frames {
        output.extend_from_slice(b"data: ");
        output.extend_from_slice(&serde_json::to_vec(frame).unwrap());
        output.extend_from_slice(b"\n\n");
    }
    if done {
        output.extend_from_slice(b"data: [DONE]\n\n");
    }
    output
}

fn alibaba_caller() -> Value {
    json!({
        "model": {"id":"qwen3.7-plus", "provider":"alibaba", "route":{"id":"alibaba-chat"}},
        "messages": [{"role":"user", "content":[{"type":"text", "text":"What is 173 multiplied by 219? Reply with only the final integer.", "cache":{}}]}],
        "generation":{"maxTokens":4096},
        "providerOptions":{"enableThinking":false}
    })
}

#[tokio::test(flavor = "current_thread")]
async fn qwen_disabled_matches_reference_with_sentinel_and_eof() {
    let fixture = json_fixture(QWEN_DISABLED);
    let interaction = &fixture["interactions"][0];
    let request_record = &interaction["request"];
    let expected_request: Value =
        serde_json::from_str(request_record["body"].as_str().unwrap()).unwrap();
    let response_body = interaction["response"]["body"].as_str().unwrap();
    let (frames, sentinel) = frames_from_recorded_body(response_body);
    assert!(sentinel);
    let (base_url, server) = mock(
        interaction["response"]["status"].as_u64().unwrap() as u16,
        interaction["response"]["headers"]["content-type"]
            .as_str()
            .unwrap(),
        response_body.as_bytes().to_vec(),
    )
    .await;
    let base_url = format!("{base_url}/compatible-mode/v1");
    let result = opencode_rust::openai_chat::generate(
        &base_url,
        None,
        &alibaba_caller(),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_request(&request, &expected_request, None);
    assert!(!extra);
    assert_eq!(result["text"], "37887");
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert_eq!(result["usage"]["inputTokens"], 32);
    assert_eq!(result["usage"]["outputTokens"], 5);
    assert_eq!(result["usage"]["totalTokens"], 37);
    assert_eq!(result["usage"]["nonCachedInputTokens"], 32);
    assert_eq!(result["usage"]["cacheReadInputTokens"], 0);
    assert_eq!(result["usage"]["cacheWriteInputTokens"], 0);
    assert_eq!(
        result["usage"]["providerMetadata"]["alibaba"],
        frames.last().unwrap()["usage"]
    );
    assert!(result.get("reasoning").is_none());
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(
        assembled["message"]["content"],
        json!([{"type":"text","text":"37887"}])
    );

    let without_sentinel = response_body.strip_suffix("data: [DONE]\n\n").unwrap();
    let (base_url, server) = mock(
        interaction["response"]["status"].as_u64().unwrap() as u16,
        interaction["response"]["headers"]["content-type"]
            .as_str()
            .unwrap(),
        without_sentinel.as_bytes().to_vec(),
    )
    .await;
    let result_without_done = opencode_rust::openai_chat::generate(
        &format!("{base_url}/compatible-mode/v1"),
        None,
        &alibaba_caller(),
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_request(&request, &expected_request, None);
    assert!(!extra);
    assert_eq!(result_without_done, result);
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_provider_options_map_to_wire_fields() {
    let caller = json!({
        "model":{"id":"fixture","provider":"alibaba","route":{"id":"alibaba-chat"}},
        "prompt":"hello",
        "generation":{"maxTokens":32000,"topK":37},
        "providerOptions":{
            "reasoningEffort":"high", "enableThinking":true, "thinkingBudget":131071,
            "preserveThinking":true, "clearThinking":false, "thinking":{"type":"disabled"},
            "toolStream":true, "parallelToolCalls":true, "repetitionPenalty":1.2,
            "responseFormat":{"type":"json_object"}, "enableSearch":true,
            "searchOptions":{"forced_search":true,"search_strategy":"custom-strategy","enable_search_extension":false}
        }
    });
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/compatible-mode/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["reasoning_effort"], "high");
    assert_eq!(request.body["enable_thinking"], true);
    assert_eq!(request.body["thinking_budget"], 16000);
    assert_eq!(request.body["preserve_thinking"], true);
    assert_eq!(request.body["clear_thinking"], false);
    assert_eq!(request.body["thinking"], json!({"type":"disabled"}));
    assert_eq!(request.body["tool_stream"], true);
    assert_eq!(request.body["parallel_tool_calls"], true);
    assert_eq!(request.body["repetition_penalty"], 1.2);
    assert_eq!(
        request.body["response_format"],
        json!({"type":"json_object"})
    );
    assert_eq!(request.body["enable_search"], true);
    assert_eq!(
        request.body["search_options"],
        json!({"forced_search":true,"search_strategy":"custom-strategy","enable_search_extension":false})
    );
    assert_eq!(request.body["top_k"], 37);
    assert_eq!(result["text"], "ok");

    let mut no_max = caller.clone();
    no_max["generation"]
        .as_object_mut()
        .unwrap()
        .remove("maxTokens");
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/compatible-mode/v1"),
        None,
        &no_max,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["thinking_budget"], 131071);

    let mut preserve_false = caller.clone();
    preserve_false["providerOptions"]["preserveThinking"] = json!("false");
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let error = opencode_rust::openai_chat::generate(
        &format!("http://{address}/compatible-mode/v1"),
        None,
        &preserve_false,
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

#[tokio::test(flavor = "current_thread")]
async fn history_messages_match_public_transformation_cases() {
    let fixture = json_fixture(CASES);
    for case in fixture["messages"].as_array().unwrap() {
        let frames = vec![
            json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ];
        let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
        let _ = opencode_rust::openai_chat::generate(
            &format!("{base_url}/v1"),
            None,
            &case["caller"],
            Duration::from_secs(3),
        )
        .await
        .unwrap();
        let (request, extra) = server.await.unwrap();
        assert!(!extra);
        assert_eq!(
            request.body["messages"], case["expectedMessages"],
            "case {}",
            case["name"]
        );
        assert!(!serde_json::to_string(&request.body["messages"])
            .unwrap()
            .contains("cache_control"));
        for field in [
            "reasoning_effort",
            "enable_thinking",
            "thinking_budget",
            "preserve_thinking",
            "clear_thinking",
            "thinking",
            "tool_stream",
            "parallel_tool_calls",
            "repetition_penalty",
            "response_format",
            "enable_search",
            "search_options",
            "top_k",
        ] {
            assert!(
                request.body.get(field).is_none(),
                "unexpected synthesized option {field}"
            );
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn streamed_tool_input_deltas_are_incremental_and_complete() {
    let caller = json!({"model":{"id":"fixture"},"prompt":"lookup","tools":[{"type":"function","function":{"name":"lookup","parameters":{"type":"object"}}}]});
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"lookup","arguments":"{\"query\""}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"arguments":":\"weather\"}"}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}),
    ];
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["tools"][0]["function"]["name"], "lookup");
    let events = result["events"].as_array().unwrap();
    let deltas = events
        .iter()
        .filter(|event| event["type"] == "tool-input-delta")
        .collect::<Vec<_>>();
    assert_eq!(deltas.len(), 2);
    assert_eq!(deltas[0]["id"], "call_1");
    assert_eq!(deltas[0]["name"], "lookup");
    assert_eq!(deltas[0]["input"], json!({}));
    assert_eq!(deltas[1]["id"], "call_1");
    assert_eq!(deltas[1]["name"], "lookup");
    assert_eq!(deltas[1]["input"], json!({"query":"weather"}));
    let calls = events
        .iter()
        .filter(|event| event["type"] == "tool-call")
        .collect::<Vec<_>>();
    assert_eq!(calls.len(), 1);
    assert_eq!(calls[0]["id"], "call_1");
    assert_eq!(calls[0]["name"], "lookup");
    assert_eq!(calls[0]["input"], json!({"query":"weather"}));
    assert_eq!(
        events
            .iter()
            .map(|event| event["type"].as_str().unwrap())
            .collect::<Vec<_>>(),
        [
            "step-start",
            "tool-input-start",
            "tool-input-delta",
            "tool-input-delta",
            "tool-input-end",
            "tool-call",
            "step-finish",
            "finish"
        ]
    );
    for event in events.iter().filter(|event| {
        matches!(
            event["type"].as_str(),
            Some("tool-input-start" | "tool-input-delta" | "tool-input-end" | "tool-call")
        )
    }) {
        assert_eq!(event["id"], "call_1");
        assert_eq!(event["name"], "lookup");
    }
}

#[tokio::test(flavor = "current_thread")]
async fn content_filter_keeps_partial_tool_input_without_executable_call() {
    let caller = json!({"model":{"id":"fixture"},"prompt":"lookup","tools":[{"type":"function","function":{"name":"lookup","parameters":{"type":"object"}}}]});
    for (delta, has_name) in [
        (
            json!({"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"lookup","arguments":"{\"query\":\"weather\""}}]}),
            true,
        ),
        (
            json!({"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"arguments":"{\"query\":\"weather\""}}]}),
            false,
        ),
    ] {
        let frames = vec![
            json!({"choices":[{"index":0,"delta":delta,"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"content_filter"}]}),
        ];
        let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
        let result = opencode_rust::openai_chat::generate(
            &format!("{base_url}/v1"),
            None,
            &caller,
            Duration::from_secs(3),
        )
        .await
        .unwrap();
        let (request, extra) = server.await.unwrap();
        assert!(!extra);
        assert_eq!(request.body["tools"][0]["function"]["name"], "lookup");
        assert_eq!(result["finishReason"]["normalized"], "content-filter");
        let events = result["events"].as_array().unwrap();
        if has_name {
            assert_eq!(
                events
                    .iter()
                    .map(|event| event["type"].as_str().unwrap())
                    .collect::<Vec<_>>(),
                [
                    "step-start",
                    "tool-input-start",
                    "tool-input-delta",
                    "step-finish",
                    "finish"
                ]
            );
            assert!(events
                .iter()
                .any(|event| event["type"] == "tool-input-delta"
                    && event["input"] == json!({"query":"weather"})));
            for event in events.iter().filter(|event| {
                matches!(
                    event["type"].as_str(),
                    Some("tool-input-start" | "tool-input-delta")
                )
            }) {
                assert_eq!(event["id"], "call_1");
                assert_eq!(event["name"], "lookup");
            }
        }
        assert!(!events.iter().any(|event| event["type"] == "tool-call"));
    }
}

#[tokio::test(flavor = "current_thread")]
async fn http_overrides_preserve_query_metadata_and_authorization_priority() {
    let mut caller = json!({"model":{"id":"fixture"},"prompt":"hello"});
    caller["http"] = json!({
        "body":{"metadata":{"source":"test"}},
        "query":{"debug":"1"}
    });
    caller["headers"] = json!({"x-custom":"yes","Authorization":"Bearer stale-key"});
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]} ),
    ];
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        Some("fresh-key"),
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.target, "/v1/chat/completions?debug=1");
    assert_eq!(request.body["metadata"], json!({"source":"test"}));
    assert_eq!(request.body["stream"], true);
    assert_eq!(request.body["stream_options"]["include_usage"], true);
    let authorization = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect::<Vec<_>>();
    assert_eq!(authorization, ["Bearer fresh-key"]);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "x-custom" && value == "yes"));
    assert_eq!(result["text"], "ok");
}

#[test]
fn overflow_and_policy_classification_cover_public_fixtures() {
    let fixture = json_fixture(CASES);
    for message in fixture["overflow"].as_array().unwrap() {
        let error = opencode_rust::openai_chat::classify_failure(
            Some(400),
            message.as_str().unwrap(),
            None,
            None,
        );
        assert_eq!(error.reason, "InvalidRequest");
        assert_eq!(error.classification.as_deref(), Some("context-overflow"));
    }
    for policy in fixture["policy"].as_array().unwrap() {
        let status = policy["status"].as_u64().map(|value| value as u16);
        let error = opencode_rust::openai_chat::classify_failure(
            status,
            &policy["body"].to_string(),
            None,
            None,
        );
        assert_eq!(error.reason, "ContentPolicy");
    }
}

#[tokio::test(flavor = "current_thread")]
async fn raw_frames_are_opt_in_and_generation_results_match() {
    let caller = json!({"model":{"id":"fixture"},"prompt":"Hello"});
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}),
        json!({"object":"ignored-json-frame","metadata":{"x":1}}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let mut raw_caller = caller.clone();
    raw_caller["includeRaw"] = json!(true);

    let response_body = sse(&frames, true);
    let raw_body = [b": heartbeat\n\n".as_slice(), response_body.as_slice()].concat();
    let (base_url, server) = mock(200, "text/event-stream", raw_body).await;
    let mut raw_events = Vec::new();
    opencode_rust::openai_chat::stream(
        &format!("{base_url}/v1"),
        None,
        &raw_caller,
        Duration::from_secs(3),
        |event| {
            raw_events.push(event.clone());
            std::ops::ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (raw_request, extra) = server.await.unwrap();
    assert!(!extra);
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let mut plain_events = Vec::new();
    opencode_rust::openai_chat::stream(
        &format!("{base_url}/v1"),
        None,
        &caller,
        Duration::from_secs(3),
        |event| {
            plain_events.push(event.clone());
            std::ops::ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (plain_request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(raw_request.body, plain_request.body);
    assert!(!plain_events.iter().any(|event| event["type"] == "raw"));
    let raw = raw_events
        .iter()
        .filter(|event| event["type"] == "raw")
        .collect::<Vec<_>>();
    assert_eq!(raw.len(), frames.len());
    for (event, frame) in raw.iter().zip(&frames) {
        assert_eq!(event["data"], *frame);
    }
    let raw_positions = raw_events
        .iter()
        .enumerate()
        .filter_map(|(index, event)| (event["type"] == "raw").then_some(index))
        .collect::<Vec<_>>();
    let first_step = raw_events
        .iter()
        .position(|event| event["type"] == "step-start")
        .unwrap();
    let ignored_raw = raw_events
        .iter()
        .position(|event| event["type"] == "raw" && event["data"] == frames[1])
        .unwrap();
    let final_raw = raw_events
        .iter()
        .position(|event| event["type"] == "raw" && event["data"] == frames[2])
        .unwrap();
    let step_finish = raw_events
        .iter()
        .position(|event| event["type"] == "step-finish")
        .unwrap();
    assert_eq!(raw_positions.len(), 3);
    assert!(raw_positions[0] < first_step && ignored_raw < final_raw && final_raw < step_finish);
    let without_raw = raw_events
        .iter()
        .filter(|event| event["type"] != "raw")
        .cloned()
        .collect::<Vec<_>>();
    assert_eq!(without_raw, plain_events);
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let generated = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (_, extra) = server.await.unwrap();
    assert!(!extra);
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let generated_with_flag = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &raw_caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (_, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(generated_with_flag, generated);
}

#[tokio::test(flavor = "current_thread")]
async fn reasoning_and_usage_regressions_remain_supported() {
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"role":"assistant","reasoning_details":[{"type":"reasoning.text","signature":"sig-only","format":"kimi"}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"reasoning_details":[{"index":0,"type":"summary","summary":"Plan"}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"reasoning_details":[{"index":0,"type":"summary","summary":" tools"}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let caller = json!({"model":{"id":"fixture","provider":"moonshot"},"prompt":"hello"});
    let (base_url, server) = mock(200, "text/event-stream", sse(&frames, true)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["model"], "fixture");
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["reasoning"], "Plan tools");
    let parts = assembled["message"]["content"].as_array().unwrap();
    assert!(parts
        .iter()
        .any(|part| part["type"] == "reasoning" && part["text"] == "Plan tools"));
    assert!(parts.iter().any(
        |part| part["providerMetadata"]["moonshot"]["reasoningDetails"]
            .as_array()
            .is_some_and(|details| details
                .iter()
                .any(|detail| detail["signature"] == "sig-only"))
    ));

    let raw_usage = json!({"prompt_tokens":5,"completion_tokens":2,"total_tokens":7});
    let deepseek_frames = vec![
        json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"","reasoning_content":"thinking"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"content":"Hello"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        json!({"choices":[],"usage":raw_usage.clone()}),
    ];
    let deepseek = json!({"model":{"id":"fixture","provider":"deepseek","compatibility":{"reasoningField":"reasoning_content"}},"prompt":"hello"});
    let (base_url, server) = mock(200, "text/event-stream", sse(&deepseek_frames, true)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &deepseek,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["model"], "fixture");
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(assembled["reasoning"], "thinking");
    assert_eq!(result["usage"]["providerMetadata"]["deepseek"], raw_usage);
    let assistant = assembled["message"].clone();
    let mut next = deepseek.clone();
    next["messages"] = json!([assistant]);
    let next_frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"Next"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (base_url, server) = mock(200, "text/event-stream", sse(&next_frames, true)).await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &next,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(
        request.body["messages"],
        json!([{"role":"assistant","content":"Hello","reasoning_content":"thinking"}])
    );

    let malformed_cost =
        json!({"prompt_tokens":5,"completion_tokens":2,"cost":-1,"opencode":{"allowance":"lots"}});
    let usage_frames = vec![
        json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        json!({"choices":[],"usage":malformed_cost.clone()}),
    ];
    let caller = json!({"model":{"id":"fixture"},"prompt":"Hello"});
    let (base_url, server) = mock(200, "text/event-stream", sse(&usage_frames, true)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body["model"], "fixture");
    assert!(result["usage"].get("cost").is_none());
    assert_eq!(
        result["usage"]["providerMetadata"]["openai"],
        malformed_cost
    );
}
