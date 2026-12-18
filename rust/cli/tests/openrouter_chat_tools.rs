use opencode_rust::openai_chat::{from_events, generate};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::thread;
use std::time::Duration;

const CASES: &str = include_str!("fixtures/openrouter-chat/tools-cases.json");
const RECORD: &str = include_str!("fixtures/openrouter-chat/openrouter-reasoning-tool-loop.json");

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body.extend_from_slice(b"data: [DONE]\n\n");
    body
}

fn serve_sequence(responses: Vec<Vec<u8>>) -> (String, thread::JoinHandle<Vec<Vec<u8>>>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = listener.local_addr().unwrap();
    let join = thread::spawn(move || {
        let mut requests = Vec::new();
        for response_body in responses {
            let (mut socket, _) = listener.accept().unwrap();
            let mut request = Vec::new();
            let mut chunk = [0u8; 8192];
            let mut header_end = None;
            let mut content_length = None;
            loop {
                let count = socket.read(&mut chunk).unwrap();
                if count == 0 {
                    break;
                }
                request.extend_from_slice(&chunk[..count]);
                if header_end.is_none() {
                    header_end = request
                        .windows(4)
                        .position(|window| window == b"\r\n\r\n")
                        .map(|index| index + 4);
                    if let Some(end) = header_end {
                        let headers = String::from_utf8_lossy(&request[..end]).to_ascii_lowercase();
                        content_length = headers.lines().find_map(|line| {
                            line.strip_prefix("content-length:")?
                                .trim()
                                .parse::<usize>()
                                .ok()
                        });
                    }
                }
                if let (Some(end), Some(length)) = (header_end, content_length) {
                    if request.len() >= end + length {
                        break;
                    }
                }
            }
            requests.push(request);
            let mut response = format!(
                "HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\nconnection: close\r\ncontent-length: {}\r\n\r\n",
                response_body.len()
            )
            .into_bytes();
            response.extend_from_slice(&response_body);
            socket.write_all(&response).unwrap();
        }
        requests
    });
    (format!("http://{addr}/api/v1"), join)
}

fn request_body(raw: &[u8]) -> Value {
    let boundary = raw
        .windows(4)
        .position(|window| window == b"\r\n\r\n")
        .unwrap()
        + 4;
    let start = std::str::from_utf8(raw.split(|byte| *byte == b'\n').next().unwrap()).unwrap();
    let target = start.split_whitespace().nth(1).unwrap();
    assert_eq!(
        target.split('?').next().unwrap(),
        "/api/v1/chat/completions"
    );
    serde_json::from_slice(&raw[boundary..]).unwrap()
}

fn event<'a>(events: &'a [Value], kind: &str) -> Vec<&'a Value> {
    events.iter().filter(|item| item["type"] == kind).collect()
}

fn text_from_message(message: &Value) -> String {
    message["content"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|part| part["type"] == "text")
        .filter_map(|part| part["text"].as_str())
        .collect()
}

#[tokio::test(flavor = "current_thread")]
async fn delayed_tool_name_preserves_identity_and_completes_exactly_once() {
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    let delayed = &fixture["delayed"];
    let frames = delayed["frames"].as_array().unwrap().clone();
    let (base, join) = serve_sequence(vec![sse(&frames)]);
    let result = generate(&base, None, &delayed["caller"], Duration::from_secs(5))
        .await
        .unwrap();
    let request = join.join().unwrap().remove(0);
    let _body = request_body(&request);
    let events = result["events"].as_array().unwrap();
    let calls = event(events, "tool-call");
    assert_eq!(calls.len(), 1, "delayed tool-call count");
    assert_eq!(calls[0]["id"], delayed["expectedCall"]["id"]);
    assert_eq!(calls[0]["name"], delayed["expectedCall"]["name"]);
    assert_eq!(calls[0]["input"], delayed["expectedCall"]["input"]);
    assert_eq!(event(events, "tool-input-start").len(), 1);
    assert_eq!(event(events, "tool-input-end").len(), 1);
    let finish = event(events, "finish");
    assert_eq!(finish.len(), 1);
    assert_eq!(finish[0]["reason"]["normalized"], "tool-calls");
    assert_eq!(finish[0]["reason"]["raw"], "tool_calls");
}

#[tokio::test(flavor = "current_thread")]
async fn vision_tool_result_is_replayed_as_image_url_message() {
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    let case = &fixture["vision"];
    let (base, join) = serve_sequence(vec![sse(&[
        json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"OK"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ])]);
    let _result = generate(&base, None, &case["caller"], Duration::from_secs(5))
        .await
        .unwrap();
    let request = join.join().unwrap().remove(0);
    let body = request_body(&request);
    assert_eq!(
        body["messages"], case["expectedMessages"],
        "vision wire messages"
    );
    let messages = body["messages"].as_array().unwrap();
    let image = &messages[2]["content"][0]["image_url"]["url"];
    assert_eq!(image, "data:image/png;base64,AAECAw==");
    for message in messages {
        if let Some(content) = message["content"].as_str() {
            assert!(
                !content.contains("AAECAw=="),
                "image bytes appeared in text content"
            );
        }
        if let Some(parts) = message["content"].as_array() {
            for part in parts.iter().filter(|part| part["type"] == "text") {
                assert!(
                    !part["text"]
                        .as_str()
                        .unwrap_or_default()
                        .contains("AAECAw=="),
                    "image bytes appeared in a text part"
                );
            }
        }
    }
}

#[tokio::test(flavor = "current_thread")]
async fn tool_call_id_length_is_profile_specific() {
    let fixture: Value = serde_json::from_str(CASES).unwrap();
    let profiles = fixture["profiles"].as_array().unwrap();
    for (index, profile) in profiles.iter().enumerate() {
        let (base, join) = serve_sequence(vec![sse(&[
            json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"OK"},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ])]);
        let result = generate(&base, None, &profile["caller"], Duration::from_secs(5))
            .await
            .unwrap();
        assert_eq!(
            event(result["events"].as_array().unwrap(), "finish")[0]["reason"]["normalized"],
            "stop"
        );
        let body = request_body(&join.join().unwrap().remove(0));
        assert_eq!(
            body["messages"][0]["tool_calls"][0]["id"], profile["expectedCallID"],
            "profile {index} tool call ID"
        );
        assert_eq!(
            body["messages"][1]["tool_call_id"], profile["expectedResultID"],
            "profile {index} tool result ID"
        );
    }

    let original = &profiles[0]["caller"];
    let original_id = original["messages"][0]["content"][0]["id"]
        .as_str()
        .unwrap();
    assert_eq!(original_id.len(), 53);
    let input_messages = original["messages"].clone();
    let openrouter_profiles = [
        ("openai/gpt-4o-mini", &original_id[..40]),
        ("vendor/plain-model", original_id),
    ];
    for (model_id, expected_id) in openrouter_profiles {
        let caller = json!({
            "model":{"id":model_id,"provider":"openrouter","route":{"id":"openrouter"}},
            "messages":input_messages.clone()
        });
        let (base, join) = serve_sequence(vec![sse(&[
            json!({"choices":[{"index":0,"delta":{"role":"assistant","content":"OK"},"finish_reason":null}]}),
            json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
        ])]);
        let result = generate(&base, None, &caller, Duration::from_secs(5))
            .await
            .unwrap();
        assert_eq!(
            event(result["events"].as_array().unwrap(), "finish")[0]["reason"]["normalized"],
            "stop"
        );
        let body = request_body(&join.join().unwrap().remove(0));
        assert_eq!(body["model"], model_id, "OpenRouter model ID");
        assert_eq!(
            body["messages"][0]["tool_calls"][0]["id"], expected_id,
            "OpenRouter {model_id} tool call ID"
        );
        assert_eq!(
            body["messages"][1]["tool_call_id"], expected_id,
            "OpenRouter {model_id} tool result ID"
        );
    }
}

#[tokio::test(flavor = "current_thread")]
async fn recorded_openrouter_tool_loop_uses_the_actual_assembled_assistant_message() {
    let record: Value = serde_json::from_str(RECORD).unwrap();
    let interactions = record["interactions"].as_array().unwrap();
    assert_eq!(interactions.len(), 2);
    let first_expected: Value =
        serde_json::from_str(interactions[0]["request"]["body"].as_str().unwrap()).unwrap();
    let second_expected: Value =
        serde_json::from_str(interactions[1]["request"]["body"].as_str().unwrap()).unwrap();
    let first_response = interactions[0]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let second_response = interactions[1]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let system = first_expected["messages"][0]["content"].clone();
    let original_user = first_expected["messages"][1].clone();
    let tools = first_expected["tools"].clone();
    let caller = json!({
        "model":{"id":"anthropic/claude-sonnet-4.6","provider":"openrouter","route":{"id":"openrouter"}},
        "cache":"none",
        "system":system,
        "prompt":original_user["content"],
        "tools":tools,
        "generation":{"maxTokens":1536},
        "providerOptions":{"reasoning":{"max_tokens":1024}}
    });
    assert!(caller.get("temperature").is_none());
    assert!(caller.get("toolChoice").is_none());
    let (base, join) = serve_sequence(vec![first_response, second_response]);
    let first = generate(&base, None, &caller, Duration::from_secs(5))
        .await
        .unwrap();
    let assembled = from_events(first["events"].as_array().unwrap()).unwrap();
    let first_events = first["events"].as_array().unwrap();
    let tool_calls = event(first_events, "tool-call");
    assert_eq!(tool_calls.len(), 1, "first record tool-call count");
    assert_eq!(tool_calls[0]["id"], "toolu_01PaChhcyw3yu2P2bDS2bgAA");
    assert_eq!(tool_calls[0]["name"], "get_weather");
    assert_eq!(tool_calls[0]["input"], json!({"city":"Paris"}));
    let first_finish = event(first_events, "finish");
    assert_eq!(first_finish.len(), 1);
    assert_eq!(first_finish[0]["reason"]["normalized"], "tool-calls");
    assert_eq!(first_finish[0]["reason"]["raw"], "tool_use");
    let expected_assistant = &second_expected["messages"][2];
    assert_eq!(
        assembled["reasoning"], expected_assistant["reasoning"],
        "first scalar reasoning"
    );
    let reasoning_parts: Vec<&Value> = assembled["message"]["content"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|part| part["type"] == "reasoning")
        .collect();
    assert_eq!(reasoning_parts.len(), 1, "assembled reasoning part count");
    assert_eq!(
        reasoning_parts[0]["text"], expected_assistant["reasoning"],
        "assembled reasoning part text"
    );
    let signed_details = &reasoning_parts[0]["providerMetadata"]["openrouter"]["reasoningDetails"];
    assert_eq!(
        signed_details, &expected_assistant["reasoning_details"],
        "complete signed reasoning details"
    );
    assert!(
        signed_details
            .as_array()
            .unwrap()
            .iter()
            .any(|detail| detail["signature"]
                .as_str()
                .is_some_and(|signature| !signature.is_empty())),
        "signed reasoning signature missing"
    );
    let actual_id = tool_calls[0]["id"].as_str().unwrap();
    assert_eq!(
        actual_id, "toolu_01PaChhcyw3yu2P2bDS2bgAA",
        "native OpenRouter call ID"
    );
    let second_caller = json!({
        "model":caller["model"],
        "cache":caller["cache"],
        "system":caller["system"],
        "messages":[
            original_user,
            assembled["message"].clone(),
            {"role":"tool","content":[{"type":"tool-result","id":actual_id,"name":"get_weather",
                "result":{"type":"json","value":{"temperature":22,"condition":"sunny"}}}]}
        ],
        "tools":caller["tools"],
        "generation":caller["generation"],
        "providerOptions":caller["providerOptions"]
    });
    assert!(second_caller.get("temperature").is_none());
    assert!(second_caller.get("toolChoice").is_none());
    let second = generate(&base, None, &second_caller, Duration::from_secs(5))
        .await
        .unwrap();
    let received = join.join().unwrap();
    assert_eq!(
        request_body(&received[0]),
        first_expected,
        "recorded first request"
    );
    assert_eq!(
        request_body(&received[1]),
        second_expected,
        "recorded second request"
    );
    let second_message =
        from_events(second["events"].as_array().unwrap()).unwrap()["message"].clone();
    assert_eq!(text_from_message(&second_message), "Paris is sunny.");
    let second_finish = event(second["events"].as_array().unwrap(), "finish");
    assert_eq!(second_finish.len(), 1);
    assert_eq!(second_finish[0]["reason"]["normalized"], "stop");
    assert_eq!(second_finish[0]["reason"]["raw"], "end_turn");
}
