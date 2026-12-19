use opencode_rust::{anthropic_messages, openai_chat};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::thread;
use std::time::{Duration, Instant};

const API_KEY: &str = "alibaba-messages-tools-synthetic-key";
const LOOP_PROMPT: &str = "We have a budget of 38000 dollars for 219 trips costing 173 dollars each. Calculate whether that is affordable. If it is, use get_weather to look up the current weather in Paris. After receiving the result, report the weather in one short sentence.";
const FOLLOW_UP: &str = "What temperature did the tool report? Reply with only the temperature.";
const TOOL_ID: &str = "toolu_4b23422a5a214d5897e91ff2";

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn read_request(stream: &mut TcpStream) -> CapturedRequest {
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    let mut bytes = Vec::new();
    let mut buffer = [0u8; 4096];
    let (header_end, body_len) = loop {
        if let Some(position) = bytes.windows(4).position(|part| part == b"\r\n\r\n") {
            let header_end = position + 4;
            let header = std::str::from_utf8(&bytes[..position]).unwrap();
            let body_len = header
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>().unwrap())
                .unwrap_or(0);
            break (header_end, body_len);
        }
        let count = stream.read(&mut buffer).unwrap();
        assert_ne!(count, 0, "HTTP request ended before headers");
        bytes.extend_from_slice(&buffer[..count]);
    };
    while bytes.len() < header_end + body_len {
        let count = stream.read(&mut buffer).unwrap();
        assert_ne!(count, 0, "HTTP request ended before body");
        bytes.extend_from_slice(&buffer[..count]);
    }
    let header = std::str::from_utf8(&bytes[..header_end - 4]).unwrap();
    let mut lines = header.lines();
    let mut request_line = lines.next().unwrap().split_whitespace();
    let method = request_line.next().unwrap().to_owned();
    let target = request_line.next().unwrap().to_owned();
    let headers = lines
        .filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_owned()))
        .collect();
    let body = serde_json::from_slice(&bytes[header_end..header_end + body_len]).unwrap();
    CapturedRequest {
        method,
        target,
        headers,
        body,
    }
}

fn serve_responses(
    responses: Vec<Vec<u8>>,
) -> (String, thread::JoinHandle<(Vec<CapturedRequest>, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let join = thread::spawn(move || {
        let mut requests = Vec::new();
        for body in responses {
            let deadline = Instant::now() + Duration::from_secs(12);
            let (mut stream, _) = loop {
                match listener.accept() {
                    Ok(accepted) => break accepted,
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        assert!(
                            Instant::now() < deadline,
                            "expected public request did not arrive"
                        );
                        thread::sleep(Duration::from_millis(5));
                    }
                    Err(error) => panic!("loopback accept failed: {error}"),
                }
            };
            requests.push(read_request(&mut stream));
            let headers = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            );
            stream.write_all(headers.as_bytes()).unwrap();
            stream.write_all(&body).unwrap();
            stream.shutdown(std::net::Shutdown::Both).unwrap();
        }
        let deadline = Instant::now() + Duration::from_millis(150);
        let mut extra = false;
        while Instant::now() < deadline {
            match listener.accept() {
                Ok((mut stream, _)) => {
                    let _ = stream.set_read_timeout(Some(Duration::from_millis(200)));
                    let mut byte = [0u8; 1];
                    let _ = stream.read(&mut byte);
                    extra = true;
                    break;
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_millis(5));
                }
                Err(error) => panic!("loopback accept failed during request-count check: {error}"),
            }
        }
        (requests, extra)
    });
    (format!("http://{address}/apps/anthropic/v1"), join)
}

fn check_public_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/apps/anthropic/v1/messages");
    let authorization: Vec<&str> = request
        .headers
        .iter()
        .filter(|(name, _)| name == "authorization")
        .map(|(_, value)| value.as_str())
        .collect();
    assert_eq!(authorization.len(), 1, "one Bearer Authorization header");
    assert!(
        authorization[0] == format!("Bearer {API_KEY}"),
        "Bearer Authorization value"
    );
    assert_eq!(
        request
            .headers
            .iter()
            .filter(|(name, value)| name == "anthropic-version" && value == "2023-06-01")
            .count(),
        1,
        "Anthropic version header must be present exactly once"
    );
    assert!(
        request.headers.iter().all(|(name, _)| name != "x-api-key"),
        "x-api-key must not be sent"
    );
}

fn fixture_text(name: &str) -> &'static str {
    match name {
        "qwen-3-8-max-obeys-named-tool-choice.json" => {
            include_str!("fixtures/alibaba-messages/qwen-3-8-max-obeys-named-tool-choice.json")
        }
        "qwen-3-8-max-replays-reasoning-through-a-tool-loop-and-follow-up.json" => include_str!(
            "fixtures/alibaba-messages/qwen-3-8-max-replays-reasoning-through-a-tool-loop-and-follow-up.json"
        ),
        _ => panic!("unknown public fixture"),
    }
}

fn recorded_body(interaction: &Value) -> Value {
    serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap()
}

fn recorded_response(interaction: &Value) -> Vec<u8> {
    interaction["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec()
}

fn fixture_frames(interaction: &Value) -> Vec<Value> {
    let body = interaction["response"]["body"].as_str().unwrap();
    body.split("\n\n")
        .filter_map(|frame| {
            frame
                .lines()
                .find_map(|line| line.strip_prefix("data:"))
                .and_then(|data| serde_json::from_str::<Value>(data.trim()).ok())
        })
        .collect()
}

fn recorded_text(interaction: &Value) -> String {
    fixture_frames(interaction)
        .iter()
        .filter(|frame| frame["type"] == "content_block_delta")
        .filter(|frame| frame["delta"]["type"] == "text_delta")
        .filter_map(|frame| frame["delta"]["text"].as_str())
        .collect()
}

fn recorded_reasoning(interaction: &Value) -> String {
    fixture_frames(interaction)
        .iter()
        .filter(|frame| frame["type"] == "content_block_delta")
        .filter(|frame| frame["delta"]["type"] == "thinking_delta")
        .filter_map(|frame| frame["delta"]["thinking"].as_str())
        .collect()
}

fn base_model() -> Value {
    json!({
        "id":"qwen3.8-max",
        "provider":"alibaba",
        "route":{"id":"alibaba-messages"}
    })
}

fn weather_tool(description: &str, input_schema: Value) -> Value {
    json!({
        "type":"function",
        "function":{
            "name":"get_weather",
            "description":description,
            "parameters":input_schema
        }
    })
}

fn message_has_metadata_namespace(value: &Value) -> bool {
    match value {
        Value::Object(object) => {
            if let Some(metadata) = object.get("providerMetadata") {
                if metadata.get("alibaba").is_none() || metadata.get("anthropic").is_some() {
                    return false;
                }
            }
            object.values().all(message_has_metadata_namespace)
        }
        Value::Array(values) => values.iter().all(message_has_metadata_namespace),
        _ => true,
    }
}

fn check_result_metadata(assembled: &Value, case_name: &str) {
    assert!(
        assembled["usage"]["providerMetadata"]
            .get("alibaba")
            .is_some(),
        "{case_name} usage provider metadata namespace"
    );
    assert!(
        assembled["usage"]["providerMetadata"]
            .get("anthropic")
            .is_none(),
        "{case_name} usage provider metadata namespace"
    );
    assert!(
        message_has_metadata_namespace(&assembled["message"]),
        "{case_name} content metadata namespace"
    );
}

fn check_reasoning(result: &Value, interaction: &Value, case_name: &str) -> Value {
    let events = result["events"].as_array().unwrap();
    let assembled = openai_chat::from_events(events).unwrap();
    let expected = recorded_reasoning(interaction);
    if expected.is_empty() {
        assert!(
            assembled["reasoning"].is_null() || assembled["reasoning"].as_str() == Some(""),
            "{case_name} unexpected reasoning"
        );
    } else {
        assert_eq!(
            assembled["reasoning"].as_str(),
            Some(expected.as_str()),
            "{case_name} complete reasoning"
        );
    }
    check_result_metadata(&assembled, case_name);
    assembled
}

fn check_tool_call(assembled: &Value, expected_id: &str, case_name: &str) {
    let content = assembled["message"]["content"].as_array().unwrap();
    assert_eq!(
        content
            .iter()
            .filter(|part| part["type"] == "tool-call")
            .count(),
        1,
        "{case_name} completed tool-call count"
    );
    let call = content
        .iter()
        .find(|part| part["type"] == "tool-call")
        .expect("completed tool call missing from normalized assistant message");
    assert_eq!(call["id"], expected_id, "{case_name} tool call ID");
    assert_eq!(call["name"], "get_weather", "{case_name} tool name");
    assert_eq!(
        call["input"],
        json!({"city":"Paris"}),
        "{case_name} tool input"
    );
}

fn check_finish(result: &Value, normalized: &str, raw: &str, case_name: &str) {
    assert_eq!(
        result["finishReason"]["normalized"], normalized,
        "{case_name} finish reason"
    );
    assert_eq!(
        result["finishReason"]["raw"], raw,
        "{case_name} raw finish reason"
    );
}

async fn generate(base: &str, caller: &Value) -> Value {
    anthropic_messages::generate(base, Some(API_KEY), caller, Duration::from_secs(10))
        .await
        .unwrap()
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_messages_named_tool_choice_replays_exact_request_without_execution() {
    let fixture: Value =
        serde_json::from_str(fixture_text("qwen-3-8-max-obeys-named-tool-choice.json")).unwrap();
    let interaction = &fixture["interactions"][0];
    let expected_body = recorded_body(interaction);
    let response = recorded_response(interaction);
    assert!(std::str::from_utf8(&response)
        .unwrap()
        .contains("message_stop"));
    assert!(!std::str::from_utf8(&response).unwrap().contains("[DONE]"));
    let input_schema = expected_body["tools"][0]["input_schema"].clone();
    let caller = json!({
        "model":base_model(),
        "prompt":"Find the current weather in Paris.",
        "generation":{"maxTokens":4096},
        "providerOptions":{"thinking":{"type":"disabled"}},
        "toolChoice":{"type":"tool","name":"get_weather"},
        "tools":[weather_tool("Get weather in a city", input_schema)]
    });
    let (base, server) = serve_responses(vec![response]);
    let result = generate(&base, &caller).await;
    check_finish(&result, "stop", "end_turn", "named tool choice");
    let assembled = check_reasoning(&result, interaction, "named tool choice");
    let frames = fixture_frames(interaction);
    let expected_id = frames
        .iter()
        .find(|frame| {
            frame["type"] == "content_block_start" && frame["content_block"]["type"] == "tool_use"
        })
        .unwrap()["content_block"]["id"]
        .as_str()
        .unwrap();
    check_tool_call(&assembled, expected_id, "named tool choice");

    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 1, "named tool choice POST count");
    assert!(!extra, "named tool choice sent an extra request");
    check_public_request(&requests[0]);
    assert_eq!(
        requests[0].body, expected_body,
        "named tool choice full request body"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn alibaba_messages_replays_reasoning_tool_loop_and_follow_up() {
    let fixture: Value = serde_json::from_str(fixture_text(
        "qwen-3-8-max-replays-reasoning-through-a-tool-loop-and-follow-up.json",
    ))
    .unwrap();
    let interactions = fixture["interactions"].as_array().unwrap();
    assert_eq!(interactions.len(), 3, "tool-loop fixture interaction count");
    let expected_bodies: Vec<Value> = interactions.iter().map(recorded_body).collect();
    let responses: Vec<Vec<u8>> = interactions.iter().map(recorded_response).collect();
    for (index, response) in responses.iter().enumerate() {
        let response_text = std::str::from_utf8(response).unwrap();
        assert!(
            response_text.contains("message_stop"),
            "interaction {index} missing message_stop"
        );
        assert!(
            !response_text.contains("[DONE]"),
            "interaction {index} contains [DONE]"
        );
    }
    let tool_schema = expected_bodies[0]["tools"][0]["input_schema"].clone();
    let tool = weather_tool("Get the current weather in a city", tool_schema);
    let caller_base = json!({
        "model":base_model(),
        "generation":{"maxTokens":4096},
        "providerOptions":{"effort":"medium"},
        "tools":[tool]
    });
    let (base, server) = serve_responses(responses);

    let first_caller = json!({
        "model":caller_base["model"].clone(),
        "prompt":LOOP_PROMPT,
        "generation":caller_base["generation"].clone(),
        "providerOptions":caller_base["providerOptions"].clone(),
        "tools":caller_base["tools"].clone()
    });
    let first = generate(&base, &first_caller).await;
    check_finish(&first, "tool-calls", "tool_use", "tool-loop first response");
    let first_assembled = check_reasoning(&first, &interactions[0], "tool-loop first response");
    let first_frames = fixture_frames(&interactions[0]);
    let first_tool_id = first_frames
        .iter()
        .find(|frame| {
            frame["type"] == "content_block_start" && frame["content_block"]["type"] == "tool_use"
        })
        .unwrap()["content_block"]["id"]
        .as_str()
        .unwrap();
    check_tool_call(&first_assembled, first_tool_id, "tool-loop first response");
    let first_message = first_assembled["message"].clone();

    let tool_result = json!({
        "role":"tool",
        "content":[{
            "type":"tool-result",
            "id":TOOL_ID,
            "name":"get_weather",
            "result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}
        }]
    });
    let second_caller = json!({
        "model":caller_base["model"].clone(),
        "messages":[
            {"role":"user","content":LOOP_PROMPT},
            first_message.clone(),
            tool_result.clone()
        ],
        "generation":caller_base["generation"].clone(),
        "providerOptions":caller_base["providerOptions"].clone(),
        "tools":caller_base["tools"].clone()
    });
    let second = generate(&base, &second_caller).await;
    check_finish(&second, "stop", "end_turn", "tool-loop second response");
    let expected_second_text = recorded_text(&interactions[1]);
    assert!(!expected_second_text.is_empty(), "recorded second text");
    assert_eq!(
        second["text"].as_str(),
        Some(expected_second_text.as_str()),
        "second response text"
    );
    let second_assembled = check_reasoning(&second, &interactions[1], "tool-loop second response");
    assert!(
        second_assembled["message"]["content"]
            .as_array()
            .unwrap()
            .iter()
            .all(|part| part["type"] != "tool-call"),
        "second response unexpectedly contains a new tool call"
    );
    let second_message = second_assembled["message"].clone();

    let third_caller = json!({
        "model":caller_base["model"].clone(),
        "messages":[
            {"role":"user","content":LOOP_PROMPT},
            first_message.clone(),
            tool_result,
            second_message,
            {"role":"user","content":FOLLOW_UP}
        ],
        "generation":caller_base["generation"].clone(),
        "providerOptions":caller_base["providerOptions"].clone(),
        "tools":caller_base["tools"].clone()
    });
    let third = generate(&base, &third_caller).await;
    check_finish(&third, "stop", "end_turn", "tool-loop third response");
    assert_eq!(third["text"], "18C", "third response text");
    let third_assembled = check_reasoning(&third, &interactions[2], "tool-loop third response");
    assert!(
        third_assembled["message"]["content"]
            .as_array()
            .unwrap()
            .iter()
            .all(|part| part["type"] != "tool-call"),
        "third response unexpectedly contains a new tool call"
    );

    let (requests, extra) = server.join().unwrap();
    assert_eq!(requests.len(), 3, "tool-loop POST count");
    assert!(!extra, "tool-loop emitted an extra POST");
    for (index, (request, expected)) in requests.iter().zip(expected_bodies.iter()).enumerate() {
        check_public_request(request);
        assert_eq!(
            &request.body, expected,
            "tool-loop interaction {index} full request body"
        );
    }
}
