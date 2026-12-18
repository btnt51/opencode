use serde_json::{json, Map, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct Fixture {
    name: &'static str,
    source: &'static str,
    final_text: &'static str,
}

const SINGLE_FIXTURES: [Fixture; 2] = [
    Fixture {
        name: "k3-respects-tool-choice-required.json",
        source: include_str!("fixtures/moonshot-chat/k3-respects-tool-choice-required.json"),
        final_text: "",
    },
    Fixture {
        name: "k3-respects-tool-choice-none.json",
        source: include_str!("fixtures/moonshot-chat/k3-respects-tool-choice-none.json"),
        final_text: "I’m unable to call `get_weather` right now, so I can’t retrieve the current weather in Paris.",
    },
];

const DIALOG_FIXTURES: [Fixture; 4] = [
    Fixture {
        name: "kimi-k2-6-preserves-reasoning-through-a-tool-loop-and-follow-up.json",
        source: include_str!("fixtures/moonshot-chat/kimi-k2-6-preserves-reasoning-through-a-tool-loop-and-follow-up.json"),
        final_text: "18C",
    },
    Fixture {
        name: "kimi-k2-7-code-preserves-reasoning-through-a-tool-loop-and-follow-up.json",
        source: include_str!("fixtures/moonshot-chat/kimi-k2-7-code-preserves-reasoning-through-a-tool-loop-and-follow-up.json"),
        final_text: "18°C",
    },
    Fixture {
        name: "kimi-k2-7-code-highspeed-preserves-reasoning-through-a-tool-loop-and-follow-up.json",
        source: include_str!("fixtures/moonshot-chat/kimi-k2-7-code-highspeed-preserves-reasoning-through-a-tool-loop-and-follow-up.json"),
        final_text: "18C",
    },
    Fixture {
        name: "kimi-k3-preserves-reasoning-through-a-tool-loop-and-follow-up.json",
        source: include_str!("fixtures/moonshot-chat/kimi-k3-preserves-reasoning-through-a-tool-loop-and-follow-up.json"),
        final_text: "18C",
    },
];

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
            "provider": "moonshotai",
            "route": {"id": "moonshot-chat"}
        },
        "generation": {"maxTokens": 4096},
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

fn caller_for_single(request_body: &Value) -> Value {
    let mut caller = base_caller(request_body);
    caller["prompt"] = request_body["messages"][0]["content"].clone();
    caller["toolChoice"] = json!({"type": request_body["tool_choice"]});
    caller
}

async fn generate_once(caller: &Value, response_body: &str, expected_request: &Value) -> Value {
    assert!(response_body.ends_with("data: [DONE]\n\n"));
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
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    assert_eq!(request.body, *expected_request);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!extra, "unexpected additional HTTP request");
    result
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

fn response_usage(body: &str) -> Value {
    body.lines()
        .filter_map(|line| line.strip_prefix("data: "))
        .filter(|data| *data != "[DONE]")
        .filter_map(|data| serde_json::from_str::<Value>(data).ok())
        .filter_map(|frame| frame.get("usage").cloned())
        .last()
        .unwrap()
}

fn assert_usage(result: &Value, usage: &Value, fixture_name: &str) {
    assert_eq!(
        result["usage"]["inputTokens"], usage["prompt_tokens"],
        "{fixture_name}"
    );
    assert_eq!(
        result["usage"]["outputTokens"], usage["completion_tokens"],
        "{fixture_name}"
    );
    assert_eq!(
        result["usage"]["totalTokens"], usage["total_tokens"],
        "{fixture_name}"
    );
    assert_eq!(
        result["usage"]["reasoningTokens"], usage["completion_tokens_details"]["reasoning_tokens"],
        "{fixture_name}"
    );
    assert_eq!(
        result["usage"]["providerMetadata"]["moonshot"],
        usage.clone(),
        "{fixture_name}"
    );
}

fn assert_tool_call(result: &Value, fixture_name: &str) {
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    let calls = assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|part| part["type"] == "tool-call")
        .map(|part| json!({"id":part["id"],"name":part["name"],"input":part["input"]}))
        .collect::<Vec<_>>();
    assert_eq!(
        calls,
        [json!({"id":"get_weather_0","name":"get_weather","input":{"city":"Paris"}})],
        "{fixture_name}"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn moonshot_tool_choice_and_reasoning_tool_dialogues_match_public_records() {
    let mut request_count = 0;
    for fixture_case in SINGLE_FIXTURES {
        let fixture: Value = serde_json::from_str(fixture_case.source).unwrap();
        let interaction = &fixture["interactions"][0];
        let expected_request: Value =
            serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap();
        let response_body = interaction["response"]["body"].as_str().unwrap();
        let caller = caller_for_single(&expected_request);
        let result = generate_once(&caller, response_body, &expected_request).await;
        request_count += 1;

        let (expected_text, expected_reasoning) = stream_text_and_reasoning(response_body);
        assert_eq!(result["text"], expected_text, "{}", fixture_case.name);
        assert_eq!(
            result["text"], fixture_case.final_text,
            "{}",
            fixture_case.name
        );
        let assembled =
            opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        assert_eq!(
            assembled["reasoning"], expected_reasoning,
            "{}",
            fixture_case.name
        );
        if expected_request["tool_choice"] == "required" {
            assert_tool_call(&result, fixture_case.name);
            assert_eq!(result["finishReason"]["normalized"], "tool-calls");
            assert_eq!(result["finishReason"]["raw"], "tool_calls");
        } else {
            assert!(assembled["message"]["content"]
                .as_array()
                .unwrap()
                .iter()
                .all(|part| part["type"] != "tool-call"));
            assert_eq!(result["finishReason"]["normalized"], "stop");
            assert_eq!(result["finishReason"]["raw"], "stop");
        }
        assert_usage(&result, &response_usage(response_body), fixture_case.name);
    }

    for fixture_case in DIALOG_FIXTURES {
        let fixture: Value = serde_json::from_str(fixture_case.source).unwrap();
        let interactions = fixture["interactions"].as_array().unwrap();
        assert_eq!(interactions.len(), 3, "{}", fixture_case.name);
        let first_request: Value =
            serde_json::from_str(interactions[0]["request"]["body"].as_str().unwrap()).unwrap();
        let second_request: Value =
            serde_json::from_str(interactions[1]["request"]["body"].as_str().unwrap()).unwrap();
        let third_request: Value =
            serde_json::from_str(interactions[2]["request"]["body"].as_str().unwrap()).unwrap();
        let initial_user = first_request["messages"][0].clone();
        let mut caller = base_caller(&first_request);
        caller["prompt"] = initial_user["content"].clone();

        let first_body = interactions[0]["response"]["body"].as_str().unwrap();
        let first_result = generate_once(&caller, first_body, &first_request).await;
        request_count += 1;
        assert_tool_call(&first_result, fixture_case.name);
        assert_eq!(first_result["finishReason"]["normalized"], "tool-calls");
        assert_eq!(first_result["finishReason"]["raw"], "tool_calls");
        assert_usage(
            &first_result,
            &response_usage(first_body),
            fixture_case.name,
        );
        let first_assembled =
            opencode_rust::openai_chat::from_events(first_result["events"].as_array().unwrap())
                .unwrap();
        let first_expected_assistant = &second_request["messages"][1];
        assert_eq!(
            first_assembled["reasoning"], first_expected_assistant["reasoning_content"],
            "{} first reasoning",
            fixture_case.name
        );
        assert_eq!(first_result["text"], "", "{} first text", fixture_case.name);
        assert!(first_expected_assistant["content"].is_null());
        let actual_call = first_assembled["message"]["content"]
            .as_array()
            .unwrap()
            .iter()
            .find(|part| part["type"] == "tool-call")
            .unwrap();

        let tool_result = json!({
            "role":"tool",
            "content":[{
                "type":"tool-result",
                "id":actual_call["id"],
                "name":actual_call["name"],
                "result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}
            }]
        });
        let mut second_caller = base_caller(&first_request);
        second_caller["messages"] = json!([
            initial_user.clone(),
            first_assembled["message"].clone(),
            tool_result.clone()
        ]);
        let second_body = interactions[1]["response"]["body"].as_str().unwrap();
        let second_result = generate_once(&second_caller, second_body, &second_request).await;
        request_count += 1;
        assert_eq!(second_result["finishReason"]["normalized"], "stop");
        assert_eq!(second_result["finishReason"]["raw"], "stop");
        assert!(opencode_rust::openai_chat::from_events(
            second_result["events"].as_array().unwrap()
        )
        .unwrap()["message"]["content"]
            .as_array()
            .unwrap()
            .iter()
            .all(|part| part["type"] != "tool-call"));
        assert_usage(
            &second_result,
            &response_usage(second_body),
            fixture_case.name,
        );
        let second_assembled =
            opencode_rust::openai_chat::from_events(second_result["events"].as_array().unwrap())
                .unwrap();
        assert_eq!(
            second_result["text"], third_request["messages"][3]["content"],
            "{} second text",
            fixture_case.name
        );
        assert_eq!(
            second_assembled["reasoning"], third_request["messages"][3]["reasoning_content"],
            "{} second reasoning",
            fixture_case.name
        );

        let third_body = interactions[2]["response"]["body"].as_str().unwrap();
        let mut third_caller = base_caller(&first_request);
        third_caller["messages"] = json!([
            initial_user,
            first_assembled["message"].clone(),
            tool_result,
            second_assembled["message"].clone(),
            {"role":"user","content":"What temperature did the tool report? Reply with only the temperature."}
        ]);
        let third_result = generate_once(&third_caller, third_body, &third_request).await;
        request_count += 1;
        assert_eq!(
            third_result["text"], fixture_case.final_text,
            "{}",
            fixture_case.name
        );
        assert_eq!(third_result["finishReason"]["normalized"], "stop");
        assert_eq!(third_result["finishReason"]["raw"], "stop");
        assert!(opencode_rust::openai_chat::from_events(
            third_result["events"].as_array().unwrap()
        )
        .unwrap()["message"]["content"]
            .as_array()
            .unwrap()
            .iter()
            .all(|part| part["type"] != "tool-call"));
        let (expected_text, expected_reasoning) = stream_text_and_reasoning(third_body);
        assert_eq!(third_result["text"], expected_text, "{}", fixture_case.name);
        let third_assembled =
            opencode_rust::openai_chat::from_events(third_result["events"].as_array().unwrap())
                .unwrap();
        assert_eq!(
            third_assembled["reasoning"], expected_reasoning,
            "{}",
            fixture_case.name
        );
        assert_usage(
            &third_result,
            &response_usage(third_body),
            fixture_case.name,
        );

        if fixture_case.name == "kimi-k3-preserves-reasoning-through-a-tool-loop-and-follow-up.json"
        {
            assert_eq!(third_result["usage"]["cacheReadInputTokens"], 256);
            assert_eq!(third_result["usage"]["nonCachedInputTokens"], 169);
        }
    }
    assert_eq!(request_count, 14);
}
