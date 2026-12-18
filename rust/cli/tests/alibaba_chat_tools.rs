use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const NAMED: &str = include_str!("fixtures/alibaba-chat/qwen-named.json");
const LOOP: &str = include_str!("fixtures/alibaba-chat/qwen-loop.json");

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn fixture(source: &str) -> Value {
    serde_json::from_str(source).unwrap()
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

async fn mock(body: Vec<u8>) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream;charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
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
}

fn assert_generic_chat_post(request: &Request) {
    assert_eq!(request.method, "POST");
    assert!(request.target.ends_with("/chat/completions"));
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
}

fn caller_for_qwen(body: &Value, initial_user: Value, options: Value) -> Value {
    json!({
        "model":{"id":"qwen3.8-max","provider":"alibaba","route":{"id":"alibaba-chat"}},
        "messages":[initial_user],
        "tools":body["tools"],
        "generation":{"maxTokens":4096},
        "providerOptions":options
    })
}

fn text_from_wire_user(body: &Value) -> String {
    body["messages"][0]["content"][0]["text"]
        .as_str()
        .unwrap()
        .to_owned()
}

async fn run_generate(caller: &Value, response_body: Vec<u8>) -> (Value, Request, bool) {
    let (base_url, server) = mock(response_body).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/compatible-mode/v1"),
        None,
        caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    (result, request, extra)
}

#[tokio::test(flavor = "current_thread")]
async fn qwen_named_choice_matches_recorded_wire_and_response() {
    let fixture = fixture(NAMED);
    let interaction = &fixture["interactions"][0];
    let expected_body: Value =
        serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
    let response_body = interaction["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let user_text = text_from_wire_user(&expected_body);
    let mut caller = caller_for_qwen(
        &expected_body,
        json!({"role":"user","content":[{"type":"text","text":user_text,"cache":{}}]}),
        json!({"reasoningEffort":"none"}),
    );
    caller["toolChoice"] = json!({"type":"tool","name":"get_weather"});
    let (result, request, extra) = run_generate(&caller, response_body).await;
    assert_post(&request, &expected_body);
    assert!(!extra);
    assert_eq!(result["text"], "");
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"tool-calls","raw":"stop"})
    );
    assert_eq!(
        result["tool_calls"],
        json!([
            {"id":"call_3b220e76d7d946f498d026c0","name":"get_weather","input":{"city":"Paris"}}
        ])
    );
    assert_eq!(result["usage"]["inputTokens"], 288);
    assert_eq!(result["usage"]["outputTokens"], 19);
    assert_eq!(result["usage"]["totalTokens"], 307);
    assert!(result["usage"].get("reasoningTokens").is_none());
    let raw = &fixture["interactions"][0]["response"]["body"];
    let usage_frame: Value = raw
        .as_str()
        .unwrap()
        .lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .filter(|data| *data != "[DONE]")
        .map(|data| serde_json::from_str(data).unwrap())
        .find(|frame: &Value| frame["usage"].is_object())
        .unwrap();
    assert_eq!(
        result["usage"]["providerMetadata"]["alibaba"],
        usage_frame["usage"]
    );
}

#[tokio::test(flavor = "current_thread")]
async fn qwen_tool_dialogue_replays_actual_assistant_messages() {
    let fixture = fixture(LOOP);
    let interactions = fixture["interactions"].as_array().unwrap();
    let expected_bodies = interactions
        .iter()
        .map(|interaction| {
            serde_json::from_str::<Value>(interaction["request"]["body"].as_str().unwrap()).unwrap()
        })
        .collect::<Vec<_>>();
    let initial_text = text_from_wire_user(&expected_bodies[0]);
    let initial_user =
        json!({"role":"user","content":[{"type":"text","text":initial_text.clone(),"cache":{}}]});
    let options = json!({"reasoningEffort":"medium","preserveThinking":true,"toolStream":true});
    let caller1 = caller_for_qwen(&expected_bodies[0], initial_user, options.clone());
    let response1 = interactions[0]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let (result1, request1, extra1) = run_generate(&caller1, response1).await;
    assert_post(&request1, &expected_bodies[0]);
    assert!(!extra1);
    assert_eq!(
        result1["tool_calls"][0]["id"],
        "call_1a3fc0a71cd14b3793237d77"
    );
    assert_eq!(result1["tool_calls"][0]["name"], "get_weather");
    assert_eq!(result1["tool_calls"][0]["input"], json!({"city":"Paris"}));
    assert_eq!(
        result1["finishReason"],
        json!({"normalized":"tool-calls","raw":"tool_calls"})
    );
    let assembled1 =
        opencode_rust::openai_chat::from_events(result1["events"].as_array().unwrap()).unwrap();
    assert_eq!(
        result1["text"],
        expected_bodies[1]["messages"][1]["content"]
    );
    assert_eq!(
        assembled1["reasoning"],
        expected_bodies[1]["messages"][1]["reasoning_content"]
    );
    let assistant1 = assembled1["message"].clone();
    let actual_id = result1["tool_calls"][0]["id"].as_str().unwrap();
    let old_user = json!({"role":"user","content":initial_text});
    let tool_result_with_cache = json!({
        "role":"tool",
        "content":[{"type":"tool-result","id":actual_id,"name":"get_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}},"cache":{}}]
    });
    let mut caller2 = caller1.clone();
    caller2["messages"] = json!([old_user.clone(), assistant1.clone(), tool_result_with_cache]);
    let response2 = interactions[1]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let (result2, request2, extra2) = run_generate(&caller2, response2).await;
    assert_post(&request2, &expected_bodies[1]);
    assert!(!extra2);
    let assembled2 =
        opencode_rust::openai_chat::from_events(result2["events"].as_array().unwrap()).unwrap();
    assert_eq!(
        result2["text"],
        expected_bodies[2]["messages"][3]["content"]
    );
    assert_eq!(
        assembled2["reasoning"],
        expected_bodies[2]["messages"][3]["reasoning_content"]
    );
    assert_eq!(
        result2["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert!(
        result2.get("tool_calls").is_none()
            || result2["tool_calls"]
                .as_array()
                .is_some_and(|calls| calls.is_empty())
    );
    let assistant2 = assembled2["message"].clone();
    let followup_text = expected_bodies[2]["messages"][4]["content"][0]["text"]
        .as_str()
        .unwrap();
    let followup_user =
        json!({"role":"user","content":[{"type":"text","text":followup_text,"cache":{}}]});
    let tool_result_without_cache = json!({
        "role":"tool",
        "content":[{"type":"tool-result","id":actual_id,"name":"get_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]
    });
    let mut caller3 = caller1.clone();
    caller3["messages"] = json!([
        old_user,
        assistant1,
        tool_result_without_cache,
        assistant2,
        followup_user
    ]);
    let response3 = interactions[2]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let (result3, request3, extra3) = run_generate(&caller3, response3).await;
    assert_post(&request3, &expected_bodies[2]);
    assert!(!extra3);
    assert_eq!(
        result3["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert!(
        result3.get("tool_calls").is_none()
            || result3["tool_calls"]
                .as_array()
                .is_some_and(|calls| calls.is_empty())
    );
    let assembled3 =
        opencode_rust::openai_chat::from_events(result3["events"].as_array().unwrap()).unwrap();
    assert_eq!(result3["text"], "18°C");
    assert_eq!(assembled3["reasoning"], "The tool reported 18°C.");
    for (result, input_tokens, output_tokens, total_tokens, reasoning_tokens) in [
        (&result1, 350, 104, 454, 42),
        (&result2, 482, 80, 562, 61),
        (&result3, 587, 14, 601, 8),
    ] {
        assert_eq!(result["usage"]["inputTokens"], input_tokens);
        assert_eq!(result["usage"]["outputTokens"], output_tokens);
        assert_eq!(result["usage"]["totalTokens"], total_tokens);
        assert_eq!(result["usage"]["reasoningTokens"], reasoning_tokens);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn fragmented_tool_arguments_keep_delta_text_and_partial_input() {
    let caller = json!({"model":{"id":"fixture"},"prompt":"lookup","tools":[{"type":"function","function":{"name":"lookup","parameters":{"type":"object"}}}]});
    let fragments = ["{", "\"query\":", "\"weather\"}"];
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"arguments":fragments[0]}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"name":"lookup","arguments":fragments[1]}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"arguments":fragments[2]}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}),
    ];
    let (base_url, server) = mock(sse(&frames, true)).await;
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
    assert_generic_chat_post(&request);
    assert_eq!(request.body["tools"][0]["function"]["name"], "lookup");
    assert_eq!(
        result["tool_calls"],
        json!([
            {"id":"call_1","name":"lookup","input":{"query":"weather"}}
        ])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn image_tool_result_is_serialized_as_tool_text_and_user_image() {
    let caller = json!({
        "model":{"id":"fixture","provider":"alibaba","route":{"id":"alibaba-chat"}},
        "messages":[
            {"role":"assistant","content":[{"type":"tool-call","id":"call_image","name":"read","input":{"path":"pixel.png"}}]},
            {"role":"tool","content":[{"type":"tool-result","id":"call_image","name":"read","result":{"type":"content","value":[{"type":"text","text":"Image read successfully"},{"type":"file","uri":"data:image/png;base64,AAECAw==","mime":"image/png","name":"pixel.png"}]}}]}
        ]
    });
    let expected_messages = json!([
        {"role":"assistant","content":null,"tool_calls":[{"id":"call_image","type":"function","function":{"name":"read","arguments":"{\"path\":\"pixel.png\"}"}}]},
        {"role":"tool","tool_call_id":"call_image","content":"Image read successfully"},
        {"role":"user","content":[{"type":"image_url","image_url":{"url":"data:image/png;base64,AAECAw=="}}]}
    ]);
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"Done"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (base_url, server) = mock(sse(&frames, true)).await;
    let _ = opencode_rust::openai_chat::generate(
        &format!("{base_url}/compatible-mode/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_generic_chat_post(&request);
    assert_eq!(request.body["messages"], expected_messages);
    assert_eq!(
        request.body["messages"][1]["content"],
        "Image read successfully"
    );
    assert!(!request.body["messages"][1]["content"]
        .as_str()
        .unwrap()
        .contains("AAECAw=="));
}

#[tokio::test(flavor = "current_thread")]
async fn provider_specific_tool_call_ids_are_normalized() {
    let long_id = format!("call_{}", "a".repeat(48));
    let short_id = long_id.chars().take(40).collect::<String>();
    for (provider, expected_id) in [
        ("openai", short_id.as_str()),
        ("azure", short_id.as_str()),
        ("alibaba", long_id.as_str()),
    ] {
        let model = if provider == "alibaba" {
            json!({"id":"fixture","provider":provider,"route":{"id":"alibaba-chat"}})
        } else {
            json!({"id":"fixture","provider":provider})
        };
        let caller = json!({
            "model":model,
            "messages":[
                {"role":"assistant","content":[{"type":"tool-call","id":long_id,"name":"lookup","input":{"path":"pixel.png"}}]},
                {"role":"tool","content":[{"type":"tool-result","id":long_id,"name":"lookup","result":{"type":"text","value":"Sunny"}}]}
            ]
        });
        let frames = vec![
            json!({"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ];
        let (base_url, server) = mock(sse(&frames, true)).await;
        let _ = opencode_rust::openai_chat::generate(
            &format!("{base_url}/v1"),
            None,
            &caller,
            Duration::from_secs(3),
        )
        .await
        .unwrap();
        let (request, extra) = server.await.unwrap();
        assert!(!extra);
        assert_generic_chat_post(&request);
        let calls = &request.body["messages"][0]["tool_calls"];
        assert_eq!(calls[0]["id"], expected_id);
        assert_eq!(request.body["messages"][1]["tool_call_id"], expected_id);
        assert_eq!(request.body["messages"][1]["content"], "Sunny");
        assert!(!request.body["messages"][1]["content"]
            .as_str()
            .unwrap()
            .contains(&long_id));
    }
}

#[tokio::test(flavor = "current_thread")]
async fn empty_followup_id_and_name_keep_original_call_identity() {
    let caller = json!({"model":{"id":"fixture"},"prompt":"lookup","tools":[{"type":"function","function":{"name":"lookup","parameters":{"type":"object"}}}]});
    for empty_identity in [false, true] {
        let next_delta = if empty_identity {
            json!({"index":0,"id":"","type":"function","function":{"name":"","arguments":":\"weather\"}"}})
        } else {
            json!({"index":0,"function":{"arguments":":\"weather\"}"}})
        };
        let frames = vec![
            json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"lookup","arguments":"{\"query\""}}]},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{"tool_calls":[next_delta]},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}),
        ];
        let (base_url, server) = mock(sse(&frames, true)).await;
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
        assert_generic_chat_post(&request);
        assert_eq!(request.body["tools"][0]["function"]["name"], "lookup");
        let events = result["events"].as_array().unwrap();
        let deltas = events
            .iter()
            .filter(|event| event["type"] == "tool-input-delta")
            .collect::<Vec<_>>();
        assert_eq!(deltas.len(), 2);
        assert_eq!(deltas[0]["text"], "{\"query\"");
        assert_eq!(deltas[0]["input"], json!({}));
        assert_eq!(deltas[1]["text"], ":\"weather\"}");
        assert_eq!(deltas[1]["input"], json!({"query":"weather"}));
        assert_eq!(deltas[0]["id"], "call_1");
        assert_eq!(deltas[0]["name"], "lookup");
        assert_eq!(deltas[1]["id"], "call_1");
        assert_eq!(deltas[1]["name"], "lookup");
        let end = events
            .iter()
            .find(|event| event["type"] == "tool-input-end")
            .unwrap();
        let call = events
            .iter()
            .find(|event| event["type"] == "tool-call")
            .unwrap();
        for event in [end, call] {
            assert_eq!(event["id"], "call_1");
            assert_eq!(event["name"], "lookup");
        }
        assert_eq!(call["input"], json!({"query":"weather"}));
    }
}

#[test]
fn from_events_requires_tool_call_completion_before_message_part() {
    let partial = vec![
        json!({"type":"tool-input-start","id":"call_1","name":"lookup"}),
        json!({"type":"tool-input-delta","id":"call_1","name":"lookup","text":"{\"query\":\"weather\"}","input":{"query":"weather"}}),
        json!({"type":"finish","reason":{"normalized":"stop"}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&partial).unwrap();
    assert!(!result["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .any(|part| part["type"] == "tool-call"));

    let complete = vec![
        json!({"type":"tool-input-start","id":"call_1","name":"lookup"}),
        json!({"type":"tool-input-delta","id":"call_1","name":"lookup","text":"{\"query\":\"weather\"}","input":{"query":"weather"}}),
        json!({"type":"tool-input-end","id":"call_1","name":"lookup"}),
        json!({"type":"tool-call","id":"call_1","name":"lookup","input":{"query":"weather"}}),
        json!({"type":"finish","reason":{"normalized":"stop"}}),
    ];
    let result = opencode_rust::openai_chat::from_events(&complete).unwrap();
    assert_eq!(
        result["message"]["content"],
        json!([
            {"type":"tool-call","id":"call_1","name":"lookup","input":{"query":"weather"}}
        ])
    );
}
