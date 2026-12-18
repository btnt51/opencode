use serde_json::{json, Map, Value};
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

async fn mock(response_body: Vec<u8>) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let headers = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            response_body.len()
        );
        stream.write_all(headers.as_bytes()).await.unwrap();
        stream.write_all(&response_body).await.unwrap();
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

fn base_caller(request_body: &Value) -> Value {
    let mut caller = json!({
        "model": {
            "id": request_body["model"],
            "provider": "zai",
            "route": {"id": "zai-chat"}
        },
        "generation": {"maxTokens": request_body["max_tokens"]},
        "tools": request_body["tools"]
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
    expected_body: &Value,
    name: &str,
) -> Value {
    assert!(response_body.ends_with("data: [DONE]\n\n"), "{name}");
    let (base_url, server) = mock(response_body.as_bytes().to_vec()).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/v1"),
        None,
        caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert_eq!(request.method, "POST", "{name}");
    assert_eq!(request.target, "/v1/chat/completions", "{name}");
    assert_eq!(request.body, expected_body.clone(), "{name}");
    assert!(request.headers.iter().any(|(header, value)| {
        header == "content-type" && value.starts_with("application/json")
    }));
    assert!(!extra, "unexpected additional request: {name}");
    result
}

fn expected_usage(body: &str) -> Value {
    body.lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .filter(|data| *data != "[DONE]")
        .filter_map(|data| serde_json::from_str::<Value>(data).ok())
        .filter_map(|frame| frame.get("usage").cloned())
        .last()
        .unwrap()
}

fn stream_text_and_reasoning(body: &str) -> (String, String) {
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

fn assert_usage(
    result: &Value,
    expected: &Value,
    input: u64,
    output: u64,
    total: u64,
    reasoning: u64,
    case_name: &str,
) {
    assert_eq!(result["usage"]["inputTokens"], input, "{case_name}");
    assert_eq!(result["usage"]["outputTokens"], output, "{case_name}");
    assert_eq!(result["usage"]["totalTokens"], total, "{case_name}");
    assert_eq!(result["usage"]["reasoningTokens"], reasoning, "{case_name}");
    assert_eq!(expected["prompt_tokens"], input, "{case_name} raw input");
    assert_eq!(
        expected["completion_tokens"], output,
        "{case_name} raw output"
    );
    assert_eq!(expected["total_tokens"], total, "{case_name} raw total");
    assert_eq!(
        expected["completion_tokens_details"]["reasoning_tokens"], reasoning,
        "{case_name} raw reasoning"
    );
    assert_eq!(
        result["usage"]["providerMetadata"]["zai"],
        expected.clone(),
        "{case_name}"
    );
}

fn tool_call(assembled: &Value, case_name: &str) -> Value {
    let calls = assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|part| part["type"] == "tool-call")
        .map(|part| json!({"id":part["id"],"name":part["name"],"input":part["input"]}))
        .collect::<Vec<_>>();
    assert_eq!(calls.len(), 1, "{case_name} tool-call count");
    assert_eq!(calls[0]["name"], "get_weather", "{case_name}");
    assert_eq!(calls[0]["input"], json!({"city":"Paris"}), "{case_name}");
    calls[0].clone()
}

fn assert_no_tool_calls(result: &Value, case_name: &str) {
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert!(
        assembled["message"]["content"]
            .as_array()
            .unwrap()
            .iter()
            .all(|part| part["type"] != "tool-call"),
        "{case_name}"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn zai_tool_calls_and_three_step_glm_53_dialogue_match_public_records() {
    let glm45_fixture: Value = serde_json::from_str(include_str!(
        "fixtures/zai-chat/glm-4-5-calls-a-tool-without-streaming-arguments.json"
    ))
    .unwrap();
    let glm45 = &glm45_fixture["interactions"][0];
    let glm45_request: Value =
        serde_json::from_str(glm45["request"]["body"].as_str().unwrap()).unwrap();
    let glm45_response = glm45["response"]["body"].as_str().unwrap();
    let mut glm45_caller = base_caller(&glm45_request);
    glm45_caller["prompt"] = glm45_request["messages"][0]["content"].clone();
    let glm45_result =
        generate_once(&glm45_caller, glm45_response, &glm45_request, "GLM 4.5").await;
    assert_eq!(glm45_result["finishReason"]["normalized"], "tool-calls");
    assert_eq!(glm45_result["finishReason"]["raw"], "tool_calls");
    assert_eq!(glm45_result["text"], "");
    let glm45_assembled =
        opencode_rust::openai_chat::from_events(glm45_result["events"].as_array().unwrap())
            .unwrap();
    let glm45_call = tool_call(&glm45_assembled, "GLM 4.5");
    assert_eq!(glm45_call["id"], "tool-064305c5b5554370a8a47f0d7f4ae007");
    assert!(glm45_request.get("tool_stream").is_none());
    let (_, glm45_reasoning) = stream_text_and_reasoning(glm45_response);
    assert_eq!(glm45_assembled["reasoning"], glm45_reasoning);
    assert_usage(
        &glm45_result,
        &expected_usage(glm45_response),
        174,
        95,
        269,
        83,
        "GLM 4.5",
    );

    let glm53_fixture: Value = serde_json::from_str(include_str!(
        "fixtures/zai-chat/glm-5-3-preserves-reasoning-through-a-tool-loop-and-follow-up.json"
    ))
    .unwrap();
    let interactions = glm53_fixture["interactions"].as_array().unwrap();
    assert_eq!(interactions.len(), 3);
    let first_request: Value =
        serde_json::from_str(interactions[0]["request"]["body"].as_str().unwrap()).unwrap();
    let second_request: Value =
        serde_json::from_str(interactions[1]["request"]["body"].as_str().unwrap()).unwrap();
    let third_request: Value =
        serde_json::from_str(interactions[2]["request"]["body"].as_str().unwrap()).unwrap();
    let user = first_request["messages"][0].clone();
    let first_body = interactions[0]["response"]["body"].as_str().unwrap();
    let first_caller = {
        let mut caller = base_caller(&first_request);
        caller["prompt"] = user["content"].clone();
        caller["providerOptions"] = json!({
            "reasoningEffort":"high",
            "thinking":{"type":"enabled","clear_thinking":false}
        });
        caller
    };
    let first_result =
        generate_once(&first_caller, first_body, &first_request, "GLM 5.3 first").await;
    assert_eq!(first_result["finishReason"]["normalized"], "tool-calls");
    assert_eq!(first_result["finishReason"]["raw"], "tool_calls");
    assert_eq!(first_request["tool_stream"], true);
    let first_assembled =
        opencode_rust::openai_chat::from_events(first_result["events"].as_array().unwrap())
            .unwrap();
    let first_call = tool_call(&first_assembled, "GLM 5.3 first");
    assert_eq!(first_call["id"], "call_e98551e6b421426f8cc46bbd");
    assert_eq!(
        first_result["text"], second_request["messages"][1]["content"],
        "GLM 5.3 first text"
    );
    assert_eq!(
        first_assembled["reasoning"], second_request["messages"][1]["reasoning_content"],
        "GLM 5.3 first reasoning"
    );
    assert_usage(
        &first_result,
        &expected_usage(first_body),
        222,
        96,
        318,
        26,
        "GLM 5.3 first",
    );

    let tool_result = json!({
        "role":"tool",
        "content":[{
            "type":"tool-result",
            "id":first_call["id"],
            "name":first_call["name"],
            "result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}
        }]
    });
    let mut second_caller = base_caller(&first_request);
    second_caller["messages"] = json!([
        user.clone(),
        first_assembled["message"].clone(),
        tool_result.clone()
    ]);
    second_caller["providerOptions"] = first_caller["providerOptions"].clone();
    let second_body = interactions[1]["response"]["body"].as_str().unwrap();
    let second_result = generate_once(
        &second_caller,
        second_body,
        &second_request,
        "GLM 5.3 second",
    )
    .await;
    assert_eq!(second_result["finishReason"]["normalized"], "stop");
    assert_eq!(second_result["finishReason"]["raw"], "stop");
    assert_eq!(
        second_result["text"],
        "It's currently sunny and 18°C in Paris."
    );
    assert_eq!(third_request["messages"][3]["reasoning_content"], "");
    let second_assembled =
        opencode_rust::openai_chat::from_events(second_result["events"].as_array().unwrap())
            .unwrap();
    assert!(second_assembled.get("reasoning").is_none());
    assert!(second_assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .all(|part| part["type"] != "reasoning"));
    assert_no_tool_calls(&second_result, "GLM 5.3 second");
    assert_usage(
        &second_result,
        &expected_usage(second_body),
        333,
        13,
        346,
        0,
        "GLM 5.3 second",
    );

    let third_body = interactions[2]["response"]["body"].as_str().unwrap();
    let follow_up = json!({
        "role":"user",
        "content":"What temperature did the tool report? Reply with only the temperature."
    });
    let mut third_caller = base_caller(&first_request);
    third_caller["messages"] = json!([
        user.clone(),
        first_assembled["message"].clone(),
        tool_result.clone(),
        second_assembled["message"].clone(),
        follow_up.clone()
    ]);
    third_caller["providerOptions"] = first_caller["providerOptions"].clone();
    let third_result =
        generate_once(&third_caller, third_body, &third_request, "GLM 5.3 third").await;
    assert_eq!(third_result["finishReason"]["normalized"], "stop");
    assert_eq!(third_result["finishReason"]["raw"], "stop");
    assert_eq!(third_result["text"], "18°C");
    assert_no_tool_calls(&third_result, "GLM 5.3 third");
    assert_usage(
        &third_result,
        &expected_usage(third_body),
        361,
        4,
        365,
        0,
        "GLM 5.3 third",
    );

    let mut no_reasoning_required = base_caller(&first_request);
    no_reasoning_required["model"]["compatibility"]["requireReasoning"] = json!(false);
    no_reasoning_required["providerOptions"] = first_caller["providerOptions"].clone();
    no_reasoning_required["messages"] = json!([
        user,
        first_assembled["message"].clone(),
        tool_result,
        second_assembled["message"].clone(),
        follow_up
    ]);
    let mut control_expected_body = third_request.clone();
    control_expected_body["messages"][3]
        .as_object_mut()
        .unwrap()
        .remove("reasoning_content");
    let control = generate_once(
        &no_reasoning_required,
        third_body,
        &control_expected_body,
        "GLM 5.3 requireReasoning false",
    )
    .await;
    assert_eq!(control["text"], "18°C");
}
