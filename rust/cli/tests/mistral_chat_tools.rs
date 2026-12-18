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

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(&serde_json::to_vec(frame).unwrap());
        body.extend_from_slice(b"\n\n");
    }
    body.extend_from_slice(b"data: [DONE]\n\n");
    body
}

fn assert_subset(actual: &Value, expected: &Value, path: &str) {
    match expected {
        Value::Object(object) => {
            let actual_object = actual
                .as_object()
                .unwrap_or_else(|| panic!("{path} is not an object"));
            for (key, value) in object {
                assert_subset(&actual_object[key], value, &format!("{path}.{key}"));
            }
        }
        Value::Array(values) => {
            let actual_values = actual
                .as_array()
                .unwrap_or_else(|| panic!("{path} is not an array"));
            assert_eq!(actual_values.len(), values.len(), "{path} length");
            for (index, (actual, expected)) in actual_values.iter().zip(values).enumerate() {
                assert_subset(actual, expected, &format!("{path}[{index}]"));
            }
        }
        _ => assert_eq!(actual, expected, "{path}"),
    }
}

async fn run_generate(caller: &Value, frames: &[Value]) -> (Value, Request) {
    let body = sse(frames);
    let (base_url, server) = mock(body, "text/event-stream; charset=utf-8").await;
    let result =
        opencode_rust::mistral_chat::generate(&base_url, None, caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra, "unexpected second provider request");
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    (result, request)
}

fn normalized_tool_calls(result: &Value) -> Vec<Value> {
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|part| part["type"] == "tool-call")
        .map(|part| {
            json!({
                "id":part["id"],
                "name":part["name"],
                "input":part["input"]
            })
        })
        .collect()
}

fn assert_call_events_match(result: &Value, calls: &[Value]) {
    let events = result["events"].as_array().unwrap();
    let call_events = events
        .iter()
        .filter(|event| event["type"] == "tool-call")
        .collect::<Vec<_>>();
    assert_eq!(call_events.len(), calls.len());
    let ids = calls
        .iter()
        .map(|call| call["id"].as_str().unwrap())
        .collect::<Vec<_>>();
    let names = calls
        .iter()
        .map(|call| call["name"].as_str().unwrap())
        .collect::<Vec<_>>();
    for event in events.iter().filter(|event| {
        matches!(
            event["type"].as_str(),
            Some("tool-input-start" | "tool-input-delta" | "tool-input-end" | "tool-call")
        )
    }) {
        let id = event["id"].as_str().unwrap();
        assert!(ids.contains(&id), "unexpected event ID");
        if let Some(name) = event["name"].as_str() {
            let index = ids.iter().position(|candidate| candidate == &id).unwrap();
            assert_eq!(name, names[index]);
        }
    }
    for (event, call) in call_events.iter().zip(calls) {
        assert_eq!(event["id"], call["id"]);
        assert_eq!(event["name"], call["name"]);
        assert_eq!(event["input"], call["input"]);
    }
}

fn assert_generated_id(id: &str) {
    assert_eq!(id.len(), 9);
    assert!(id.bytes().all(|byte| byte.is_ascii_alphanumeric()));
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_null_indexed_and_positional_tool_call_fragments_are_correlated() {
    let cases: Value =
        serde_json::from_str(include_str!("fixtures/mistral-chat/tools-cases.json")).unwrap();
    for case in cases["cases"].as_array().unwrap() {
        let caller = json!({"model":cases["model"],"prompt":cases["prompt"]});
        let result = run_generate(&caller, case["frames"].as_array().unwrap()).await;
        let actual_calls = normalized_tool_calls(&result.0);
        let expected_calls = case["calls"].as_array().unwrap();
        assert_eq!(
            actual_calls.len(),
            expected_calls.len(),
            "{} call count",
            case["id"]
        );
        for (index, (actual, expected)) in actual_calls.iter().zip(expected_calls).enumerate() {
            assert_eq!(
                actual["name"], expected["name"],
                "{} name {index}",
                case["id"]
            );
            assert_eq!(
                actual["input"], expected["input"],
                "{} input {index}",
                case["id"]
            );
            if let Some(id) = expected.get("id") {
                assert_eq!(actual["id"], id.clone(), "{} ID {index}", case["id"]);
            }
        }
        assert_eq!(
            result.0["finishReason"],
            json!({"normalized":"tool-calls","raw":"tool_calls"}),
            "{} finish reason",
            case["id"]
        );
        assert_call_events_match(&result.0, &actual_calls);

        match case["id"].as_str().unwrap() {
            "null" => assert_generated_id(actual_calls[0]["id"].as_str().unwrap()),
            "pair" => {
                let generated = actual_calls[0]["id"].as_str().unwrap();
                let also_generated = actual_calls[1]["id"].as_str().unwrap();
                assert_generated_id(generated);
                assert_generated_id(also_generated);
                assert_ne!(generated, also_generated);
            }
            "indexed" => {
                assert_eq!(actual_calls[0]["id"], "Ab12Cd34E");
                assert_eq!(actual_calls[1]["id"], "Fg56Hi78J");
                assert_ne!(actual_calls[0]["id"], actual_calls[1]["id"]);
            }
            "position" => {
                let first = actual_calls[0]["id"].as_str().unwrap();
                let second = actual_calls[1]["id"].as_str().unwrap();
                assert_generated_id(first);
                assert_generated_id(second);
                assert_ne!(first, second);
            }
            "empty" => assert_eq!(actual_calls[0]["id"], "Ab12Cd34E"),
            other => panic!("unexpected public tool-case ID {other}"),
        }

        if case["id"] == "null" {
            assert_eq!(result.1.body["model"], "mistral-large-latest");
        }
    }
}

#[test]
fn mistral_reducer_emits_tool_call_only_after_completion() {
    let cases: Value =
        serde_json::from_str(include_str!("fixtures/mistral-chat/tools-cases.json")).unwrap();
    let reducer = &cases["reducer"];
    let pending = reducer["pending"].as_array().unwrap();
    let append = reducer["append"].as_array().unwrap();
    let finish = reducer["finish"].clone();

    let mut incomplete = pending.clone();
    incomplete.push(finish.clone());
    let assembled = opencode_rust::openai_chat::from_events(&incomplete).unwrap();
    assert_eq!(assembled["message"]["content"], json!([]));

    let mut complete = pending.clone();
    complete.extend(append.iter().cloned());
    complete.push(finish);
    let assembled = opencode_rust::openai_chat::from_events(&complete).unwrap();
    let content = assembled["message"]["content"].as_array().unwrap();
    assert_eq!(content.len(), 1);
    let calls = content
        .iter()
        .filter(|part| part["type"] == "tool-call")
        .collect::<Vec<_>>();
    assert_eq!(calls.len(), 1);
    assert_eq!(calls[0]["id"], "call_1");
    assert_eq!(calls[0]["name"], "lookup");
    assert_eq!(calls[0]["input"], json!({"query":"weather"}));
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_valid_media_and_migration_requests_preserve_mapping() {
    let migration_cases: Value =
        serde_json::from_str(include_str!("fixtures/mistral-chat/cases.json")).unwrap();
    for case_id in ["1-lowering", "4-concat"] {
        let case = migration_cases["cases"]
            .as_array()
            .unwrap()
            .iter()
            .find(|case| case["id"] == case_id)
            .unwrap();
        let result = run_generate(
            &case["caller"],
            &[json!({"choices":[{"delta":{},"finish_reason":"stop"}]})],
        )
        .await;
        if case_id == "1-lowering" {
            assert_subset(&result.1.body, &case["expected"]["request_subset"], case_id);
        }
        if case_id == "4-concat" {
            assert_eq!(result.1.body["messages"], case["expected"]["messages"]);
        }
        if case_id == "1-lowering" {
            let messages = result.1.body["messages"].as_array().unwrap();
            let assistant = messages
                .iter()
                .find(|message| message["role"] == "assistant")
                .unwrap();
            let calls = assistant["tool_calls"].as_array().unwrap();
            let first_id = calls[0]["id"].as_str().unwrap();
            let second_id = calls[1]["id"].as_str().unwrap();
            assert_generated_id(first_id);
            assert_generated_id(second_id);
            assert_ne!(first_id, second_id);
            let tool = messages
                .iter()
                .find(|message| message["role"] == "tool")
                .unwrap();
            assert_eq!(tool["tool_call_id"], first_id);
            assert_eq!(tool["name"], "lookup");
            assert_eq!(tool["content"], "{\"ok\":true}");
            for tool in result.1.body["tools"].as_array().unwrap() {
                assert_eq!(tool["function"]["strict"], false);
            }
        }
        if case_id == "4-concat" {
            assert_eq!(result.1.body["messages"][0]["content"], "firstsecond");
            assert_eq!(result.1.body["messages"][1]["content"], "thirdfourth");
        }
    }

    let tool_cases: Value =
        serde_json::from_str(include_str!("fixtures/mistral-chat/tools-cases.json")).unwrap();
    let requests = tool_cases["requests"].as_array().unwrap();
    for request_case in requests {
        let caller = json!({
            "model":tool_cases["model"],
            "messages":request_case["messages"]
        });
        let result = run_generate(
            &caller,
            &[json!({"choices":[{"delta":{},"finish_reason":"stop"}]})],
        )
        .await;
        assert_eq!(
            result.1.body["messages"], request_case["expected"],
            "{}",
            request_case["id"]
        );
        if request_case["id"] == "media" {
            assert_eq!(
                result.1.body["messages"][0]["content"][0]["image_url"],
                "https://assets.example.test/input.png"
            );
            assert_eq!(
                result.1.body["messages"][1]["content"][2]["document_url"],
                "data:application/pdf;base64,cGRm"
            );
        }
    }

    let tool = json!([{
        "type":"function",
        "function":{"name":"lookup","description":"Look up a value","parameters":{"type":"object"}}
    }]);
    let mut required = json!({
        "model":{"id":"mistral-large-latest"},
        "prompt":"Hello",
        "tools":tool,
        "toolChoice":{"type":"required"}
    });
    let result = run_generate(
        &required,
        &[json!({"choices":[{"delta":{},"finish_reason":"stop"}]})],
    )
    .await;
    assert_eq!(result.1.body["tool_choice"], "any");
    required["toolChoice"] = json!({"type":"tool","name":"lookup"});
    let named = run_generate(
        &required,
        &[json!({"choices":[{"delta":{},"finish_reason":"stop"}]})],
    )
    .await;
    assert_eq!(
        named.1.body["tool_choice"],
        json!({"type":"function","function":{"name":"lookup"}})
    );
}

#[tokio::test(flavor = "current_thread")]
async fn recorded_mistral_tool_loop_replays_full_bodies_and_actual_assistant_message() {
    let fixture: Value = serde_json::from_str(include_str!(
        "fixtures/mistral-chat/drives-a-tool-loop.json"
    ))
    .unwrap();
    let interactions = fixture["interactions"].as_array().unwrap();
    assert_eq!(interactions.len(), 2);
    let first_interaction = &interactions[0];
    let first_request: Value =
        serde_json::from_str(first_interaction["request"]["body"].as_str().unwrap()).unwrap();
    let first_response = first_interaction["response"]["body"].as_str().unwrap();
    let source_messages = first_request["messages"].as_array().unwrap();
    let mut caller_tools = first_request["tools"].clone();
    for tool in caller_tools.as_array_mut().unwrap() {
        tool["function"].as_object_mut().unwrap().remove("strict");
    }
    let caller = json!({
        "model":{"id":"mistral-small-latest","provider":"mistral"},
        "system":source_messages[0]["content"],
        "prompt":source_messages[1]["content"],
        "generation":{"maxTokens":160,"temperature":0},
        "providerOptions":{"reasoningEffort":"none"},
        "tools":caller_tools.clone(),
        "toolChoice":{"type":"tool","name":"lookup_weather"}
    });
    let first_content_type = first_interaction["response"]["headers"]["content-type"]
        .as_str()
        .unwrap();
    let (base_url, server) = mock(first_response.as_bytes().to_vec(), first_content_type).await;
    let first_result =
        opencode_rust::mistral_chat::generate(&base_url, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body, first_request);
    assert_eq!(first_result["finishReason"]["normalized"], "tool-calls");
    assert_eq!(first_result["text"], "");
    let first_assembled =
        opencode_rust::openai_chat::from_events(first_result["events"].as_array().unwrap())
            .unwrap();
    let first_call = first_assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .find(|part| part["type"] == "tool-call")
        .unwrap();
    assert_eq!(first_call["id"], "EwgHkPRLW");
    assert_eq!(first_call["name"], "lookup_weather");
    assert_eq!(first_call["input"], json!({"city":"Paris"}));
    assert_eq!(first_result["finishReason"]["raw"], "tool_calls");

    let second_interaction = &interactions[1];
    let second_request: Value =
        serde_json::from_str(second_interaction["request"]["body"].as_str().unwrap()).unwrap();
    let second_response = second_interaction["response"]["body"].as_str().unwrap();
    let tool_result = json!({
        "role":"tool",
        "content":[{
            "type":"tool-result",
            "id":first_call["id"],
            "name":first_call["name"],
            "result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}
        }]
    });
    let continuation = json!({
        "model":{"id":"mistral-small-latest","provider":"mistral"},
        "system":source_messages[0]["content"],
        "messages":[
            source_messages[1],
            first_assembled["message"],
            tool_result
        ],
        "generation":{"maxTokens":160,"temperature":0},
        "providerOptions":{"reasoningEffort":"none"},
        "tools":caller_tools,
        "toolChoice":{"type":"none"}
    });
    let second_content_type = second_interaction["response"]["headers"]["content-type"]
        .as_str()
        .unwrap();
    let (base_url, server) = mock(second_response.as_bytes().to_vec(), second_content_type).await;
    let second_result = opencode_rust::mistral_chat::generate(
        &base_url,
        None,
        &continuation,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body, second_request);
    assert_eq!(second_result["finishReason"]["normalized"], "stop");
    assert_eq!(second_result["finishReason"]["raw"], "stop");
    assert_eq!(
        second_result["text"],
        "The weather in Paris is currently sunny with a temperature of 18°C."
    );
}
