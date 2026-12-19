use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const API_KEY: &str = "test";
const GROUP72: &str = include_str!("fixtures/openai-responses/cases.json");

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn xai_caller() -> Value {
    json!({
        "model":{"id":"grok-4.6", "provider":"xai", "route":{"id":"xai-responses"}},
        "prompt":"Search X"
    })
}

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
}

async fn read_request(stream: &mut TcpStream) -> CapturedRequest {
    let mut bytes = Vec::new();
    let mut chunk = [0u8; 8192];
    let (header_end, body_len) = loop {
        if let Some(position) = bytes.windows(4).position(|part| part == b"\r\n\r\n") {
            let header_end = position + 4;
            let text = std::str::from_utf8(&bytes[..position]).unwrap();
            let content_length = text
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>().unwrap())
                .unwrap_or(0);
            break (header_end, content_length);
        }
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0, "HTTP request ended before headers");
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + body_len {
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0, "HTTP request ended before body");
        bytes.extend_from_slice(&chunk[..count]);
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

async fn serve(
    responses: Vec<Vec<u8>>,
) -> (
    String,
    tokio::task::JoinHandle<(Vec<CapturedRequest>, bool)>,
) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let mut requests = Vec::new();
        for response in responses {
            let (mut stream, _) = listener.accept().await.unwrap();
            let request = read_request(&mut stream).await;
            let header = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                response.len()
            );
            stream.write_all(header.as_bytes()).await.unwrap();
            stream.write_all(&response).await.unwrap();
            let _ = stream.shutdown().await;
            requests.push(request);
        }
        let extra = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        (requests, extra)
    });
    (format!("http://{address}/v1"), task)
}

fn check_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "authorization" && value == &format!("Bearer {API_KEY}") }));
}

#[tokio::test(flavor = "current_thread")]
async fn xai_native_search_call_emits_the_complete_public_tool_event_sequence() {
    let item = json!({
        "type":"x_search_call",
        "id":"x_search_1",
        "status":"completed",
        "action":{"query":"news"}
    });
    let frames = vec![
        json!({"type":"response.output_item.done", "item":item}),
        json!({"type":"response.completed", "response":{"id":"response_1"}}),
    ];
    let (base, server) = serve(vec![sse(&frames)]).await;
    let result =
        openai_responses::generate(&base, Some(API_KEY), &xai_caller(), Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0]);
    assert_eq!(
        result["events"],
        json!([
            {"type":"step-start", "index":0},
            {"type":"tool-call", "id":"x_search_1", "name":"x_search", "input":{"query":"news"}, "providerExecuted":true, "providerMetadata":{"xai":{"itemId":"x_search_1"}}},
            {"type":"tool-result", "id":"x_search_1", "name":"x_search", "result":{"type":"json", "value":item}, "providerExecuted":true, "providerMetadata":{"xai":{"itemId":"x_search_1"}}},
            {"type":"step-finish", "index":0, "reason":{"normalized":"stop"}, "providerMetadata":{"xai":{"responseId":"response_1"}}},
            {"type":"finish", "reason":{"normalized":"stop"}, "providerMetadata":{"xai":{"responseId":"response_1"}}}
        ])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn xai_native_tool_message_replays_once_and_prepare_maps_supported_items() {
    let item = json!({
        "type":"x_search_call",
        "id":"x_search_1",
        "status":"completed",
        "action":{"query":"news"}
    });
    let first_frames = vec![
        json!({"type":"response.output_item.done", "item":item}),
        json!({"type":"response.completed", "response":{"id":"response_1"}}),
    ];
    let done_frames = vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_done"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_done", "delta":"Done"}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_done"}}),
        json!({"type":"response.completed", "response":{"id":"response_done"}}),
    ];
    let (base, server) = serve(vec![sse(&first_frames), sse(&done_frames)]).await;
    let caller = xai_caller();
    let first = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    let assistant = assembled["message"].clone();
    let mut second_caller = caller.clone();
    second_caller.as_object_mut().unwrap().remove("prompt");
    second_caller["messages"] = json!([assistant]);
    let second = openai_responses::generate(
        &base,
        Some(API_KEY),
        &second_caller,
        Duration::from_secs(10),
    )
    .await
    .unwrap();
    assert_eq!(second["text"], "Done");
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_request(request);
    }
    assert_eq!(requests[1].body["input"], json!([item]));
    assert_eq!(requests[1].body["input"].as_array().unwrap().len(), 1);
}

fn tool_result_message(id: &str, name: &str, item: Value) -> Value {
    json!({
        "role":"assistant",
        "content":[{
            "type":"tool-result",
            "id":id,
            "name":name,
            "providerExecuted":true,
            "result":{"type":"json", "value":item},
            "providerMetadata":{"xai":{"itemId":id}}
        }]
    })
}

#[test]
fn xai_assistant_native_tool_results_preserve_supported_objects_and_serialize_computer_call() {
    let items = [
        (
            "ws_1",
            "web_search_call",
            json!({"type":"web_search_call", "id":"ws_1", "status":"completed"}),
        ),
        (
            "ig_1",
            "image_generation_call",
            json!({"type":"image_generation_call", "id":"ig_1", "status":"completed", "result":"AQID"}),
        ),
        (
            "computer_1",
            "computer_call",
            json!({"type":"computer_call", "id":"computer_1", "status":"completed"}),
        ),
    ];
    let mut caller = xai_caller();
    caller.as_object_mut().unwrap().remove("prompt");
    caller["messages"] = json!([
        tool_result_message(items[0].0, items[0].1, items[0].2.clone()),
        tool_result_message(items[1].0, items[1].1, items[1].2.clone()),
        tool_result_message(items[2].0, items[2].1, items[2].2.clone())
    ]);
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    let input = prepared["http"]["body"]["input"].as_array().unwrap();
    assert_eq!(input.len(), 3);
    assert_eq!(input[0], items[0].2);
    assert_eq!(input[1], items[1].2);
    assert_eq!(
        input[2],
        json!({
            "type":"message",
            "role":"user",
            "content":[{"type":"input_text", "text":"{\"type\":\"computer_call\",\"id\":\"computer_1\",\"status\":\"completed\"}"}]
        })
    );
}

fn group72_case() -> (Value, Value) {
    let fixture: Value = serde_json::from_str(GROUP72).unwrap();
    let case = fixture["cases"]
        .as_array()
        .unwrap()
        .iter()
        .find(|case| case["id"] == "fragmented-function-input")
        .unwrap()
        .clone();
    let profile = fixture["profiles"]["openai"].clone();
    (profile, case)
}

fn caller_for_group72(profile: &Value, case: &Value) -> Value {
    let mut caller = profile["caller"].clone();
    for (key, value) in case["callerPatch"].as_object().unwrap() {
        caller[key] = value.clone();
    }
    caller["model"]["id"] = json!("grok-4.6");
    caller["model"]["provider"] = json!("xai");
    caller["model"]["route"] = json!({"id":"xai-responses"});
    caller
}

#[tokio::test(flavor = "current_thread")]
async fn xai_fragmented_function_call_replays_with_native_tool_result() {
    let (profile, case) = group72_case();
    let mut caller = caller_for_group72(&profile, &case);
    let response = sse(case["response"]["frames"].as_array().unwrap());
    let done_frames = vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_done"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_done", "delta":"Done."}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_done"}}),
        json!({"type":"response.completed", "response":{"id":"resp_done"}}),
    ];
    let (base, server) = serve(vec![response, sse(&done_frames)]).await;
    let first = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    let assistant = assembled["message"].clone();
    let content = assistant["content"].as_array().unwrap();
    assert_eq!(content.len(), 1);
    assert_eq!(content[0]["type"], "tool-call");
    assert_eq!(content[0]["id"], "call_1");
    assert_eq!(content[0]["name"], "lookup");
    assert_eq!(content[0]["input"], json!({"query":"weather"}));
    caller.as_object_mut().unwrap().remove("prompt");
    caller.as_object_mut().unwrap().remove("system");
    caller["messages"] = json!([
        assistant,
        {"role":"tool", "content":[{"type":"tool-result", "id":"call_1", "name":"lookup", "result":{"type":"json", "value":{"answer":"sunny"}}}]}
    ]);
    let second = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(second["text"], "Done.");
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_request(request);
    }
    assert_eq!(
        requests[1].body["input"],
        json!([
            {"type":"function_call", "id":"fc_item_1", "call_id":"call_1", "name":"lookup", "arguments":"{\"query\":\"weather\"}"},
            {"type":"function_call_output", "call_id":"call_1", "output":"{\"answer\":\"sunny\"}"}
        ])
    );
}
