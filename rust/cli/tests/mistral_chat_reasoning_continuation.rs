use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

struct Request {
    method: String,
    target: String,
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
    let mut request_line = head.lines().next().unwrap_or_default().split_whitespace();
    let method = request_line.next().unwrap_or_default().to_owned();
    let target = request_line.next().unwrap_or_default().to_owned();
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length])
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))?;
    Ok(Request {
        method,
        target,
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

async fn generate_with_frames(caller: &Value, frames: &[Value]) -> (Value, Request) {
    let (base_url, server) = mock(sse(frames), "text/event-stream; charset=utf-8").await;
    let result =
        opencode_rust::mistral_chat::generate(&base_url, None, caller, Duration::from_secs(5))
            .await
            .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/chat/completions");
    (result, request)
}

fn reasoning_text(body: &str) -> String {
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
            if let Some(parts) = choice["delta"]["content"].as_array() {
                for part in parts.iter().filter(|part| part["type"] == "thinking") {
                    for text in part["thinking"].as_array().into_iter().flatten() {
                        if let Some(value) = text["text"].as_str() {
                            reasoning.push_str(value);
                        }
                    }
                }
            }
        }
    }
    reasoning
}

fn thinking_units(body: &str) -> Vec<Value> {
    let mut units = Vec::new();
    for line in body.lines() {
        let Some(data) = line.strip_prefix("data: ") else {
            continue;
        };
        if data == "[DONE]" {
            continue;
        }
        let frame: Value = serde_json::from_str(data).unwrap();
        for choice in frame["choices"].as_array().into_iter().flatten() {
            if let Some(parts) = choice["delta"]["content"].as_array() {
                for part in parts.iter().filter(|part| part["type"] == "thinking") {
                    units.extend(part["thinking"].as_array().into_iter().flatten().cloned());
                }
            }
        }
    }
    units
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_tool_call_continuation_preserves_id_and_emits_five_events() {
    let frames = [
        json!({
            "choices":[{"index":0,"delta":{"tool_calls":[{
                "index":0,
                "id":"Ab12Cd34E",
                "function":{"name":"lookup","arguments":"{\"city\":"}
            }]},"finish_reason":null}]
        }),
        json!({
            "choices":[{"index":0,"delta":{"tool_calls":[{
                "index":0,
                "function":{"name":"","arguments":"\"Paris\"}"}
            }]},"finish_reason":null}]
        }),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}),
    ];
    let caller = json!({
        "model":{"id":"mistral-large-latest"},
        "prompt":"Hello"
    });
    let (result, _) = generate_with_frames(&caller, &frames).await;
    assert_eq!(
        result["finishReason"],
        json!({"normalized":"tool-calls","raw":"tool_calls"})
    );
    let events = result["events"].as_array().unwrap();
    let tool_events = events
        .iter()
        .filter(|event| {
            matches!(
                event["type"].as_str(),
                Some("tool-input-start" | "tool-input-delta" | "tool-input-end" | "tool-call")
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(
        tool_events
            .iter()
            .map(|event| event["type"].as_str().unwrap())
            .collect::<Vec<_>>(),
        [
            "tool-input-start",
            "tool-input-delta",
            "tool-input-delta",
            "tool-input-end",
            "tool-call"
        ]
    );
    for event in &tool_events {
        assert_eq!(event["id"], "Ab12Cd34E");
        assert_eq!(event["name"], "lookup");
    }
    assert_eq!(tool_events[1]["text"], "{\"city\":");
    assert_eq!(tool_events[1]["input"], json!({}));
    assert_eq!(tool_events[2]["text"], "\"Paris\"}");
    assert_eq!(tool_events[2]["input"], json!({"city":"Paris"}));
    assert_eq!(tool_events[4]["input"], json!({"city":"Paris"}));

    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(
        assembled["message"]["content"],
        json!([{"type":"tool-call","id":"Ab12Cd34E","name":"lookup","input":{"city":"Paris"}}])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_empty_thinking_metadata_replays_actual_message_with_prefix() {
    let thinking_frame = json!({
        "choices":[{"index":0,"delta":{"content":[{
            "type":"thinking","thinking":[],"marker":"opaque"
        }]},"finish_reason":null}]
    });
    let stop_frame = json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]});
    let caller = json!({
        "model":{"id":"mistral-large-latest"},
        "prompt":"Hello"
    });
    let (result, _) = generate_with_frames(&caller, &[thinking_frame, stop_frame.clone()]).await;
    let assembled =
        opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(
        assembled["message"]["content"],
        json!([{
            "type":"reasoning",
            "text":"",
            "providerMetadata":{"mistral":{"thinking":{"type":"thinking","thinking":[],"marker":"opaque"}}}
        }])
    );
    let events = result["events"].as_array().unwrap();
    let reasoning_starts = events
        .iter()
        .filter(|event| event["type"] == "reasoning-start")
        .collect::<Vec<_>>();
    assert_eq!(reasoning_starts.len(), 1);
    assert!(reasoning_starts[0].get("providerMetadata").is_none());
    assert!(events
        .iter()
        .all(|event| event["type"] != "reasoning-delta"));

    let message = assembled["message"].clone();
    let replay_caller = json!({
        "model":{"id":"mistral-large-latest"},
        "messages":[message]
    });
    let (replayed, request) = generate_with_frames(
        &replay_caller,
        &[
            json!({"choices":[{"index":0,"delta":{"content":"Answer"},"finish_reason":null}]}),
            stop_frame,
        ],
    )
    .await;
    assert_eq!(
        request.body["messages"],
        json!([{
            "role":"assistant",
            "content":[{"type":"thinking","thinking":[],"marker":"opaque"}],
            "prefix":true
        }])
    );
    assert_eq!(replayed["text"], "Answer");
}

#[tokio::test(flavor = "current_thread")]
async fn mistral_recorded_native_reasoning_replays_full_transcript() {
    let fixture: Value = serde_json::from_str(include_str!(
        "fixtures/mistral-chat/replays-native-reasoning.json"
    ))
    .unwrap();
    let interactions = fixture["interactions"].as_array().unwrap();
    assert_eq!(interactions.len(), 2);
    let first_interaction = &interactions[0];
    let first_request: Value =
        serde_json::from_str(first_interaction["request"]["body"].as_str().unwrap()).unwrap();
    let first_body = first_interaction["response"]["body"].as_str().unwrap();
    let second_interaction = &interactions[1];
    let second_request: Value =
        serde_json::from_str(second_interaction["request"]["body"].as_str().unwrap()).unwrap();
    let second_body = second_interaction["response"]["body"].as_str().unwrap();
    let first_caller = json!({
        "model":{"id":"mistral-small-latest"},
        "prompt":first_request["messages"][0]["content"],
        "generation":{"maxTokens":512,"temperature":0},
        "providerOptions":{"reasoningEffort":"high"}
    });
    let (base_url, server) = mock(
        first_body.as_bytes().to_vec(),
        first_interaction["response"]["headers"]["content-type"]
            .as_str()
            .unwrap(),
    )
    .await;
    let first_result = opencode_rust::mistral_chat::generate(
        &base_url,
        None,
        &first_caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.body, first_request);
    assert_eq!(first_result["text"], "391");
    assert_eq!(
        first_result["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );

    let first_assembled =
        opencode_rust::openai_chat::from_events(first_result["events"].as_array().unwrap())
            .unwrap();
    let first_reasoning = reasoning_text(first_body);
    assert_eq!(first_assembled["reasoning"], first_reasoning);
    let first_content = first_assembled["message"]["content"].as_array().unwrap();
    assert_eq!(first_content.len(), 2);
    assert_eq!(first_content[0]["type"], "reasoning");
    assert_eq!(first_content[0]["text"], first_reasoning);
    assert_eq!(
        first_content[0]["providerMetadata"]["mistral"]["thinking"],
        second_request["messages"][1]["content"][0]
    );
    assert_eq!(first_content[1], json!({"type":"text","text":"391"}));

    let follow_up = second_request["messages"][2].clone();
    let continuation = json!({
        "model":{"id":"mistral-small-latest"},
        "messages":[
            first_request["messages"][0],
            first_assembled["message"],
            follow_up
        ],
        "generation":{"maxTokens":256,"temperature":0},
        "providerOptions":{"reasoningEffort":"high"}
    });
    let (base_url, server) = mock(
        second_body.as_bytes().to_vec(),
        second_interaction["response"]["headers"]["content-type"]
            .as_str()
            .unwrap(),
    )
    .await;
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
    assert_eq!(second_result["text"], "391\nDone.");
    assert_eq!(
        second_result["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );

    let second_assembled =
        opencode_rust::openai_chat::from_events(second_result["events"].as_array().unwrap())
            .unwrap();
    let second_reasoning = reasoning_text(second_body);
    assert_eq!(second_assembled["reasoning"], second_reasoning);
    let second_content = second_assembled["message"]["content"].as_array().unwrap();
    assert_eq!(second_content.len(), 2);
    assert_eq!(second_content[0]["type"], "reasoning");
    assert_eq!(second_content[0]["text"], second_reasoning);
    assert_eq!(
        second_content[1],
        json!({"type":"text","text":"391\nDone."})
    );
    assert_eq!(
        second_content[0]["providerMetadata"]["mistral"]["thinking"]["thinking"],
        json!(thinking_units(second_body))
    );
    assert_eq!(
        second_content[0]["providerMetadata"]["mistral"]["thinking"]["type"],
        "thinking"
    );
    assert_eq!(
        second_content[0]["providerMetadata"]["mistral"]["thinking"]["closed"],
        true
    );
}
