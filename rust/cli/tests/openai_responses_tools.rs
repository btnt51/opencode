use futures_util::{SinkExt, StreamExt};
use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::io::Write;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use tokio_tungstenite::accept_hdr_async;
use tokio_tungstenite::tungstenite::handshake::server::{Request, Response};
use tokio_tungstenite::tungstenite::Message;

const FIXTURE: &str =
    include_str!("fixtures/openai-responses/openai-responses-gpt-5-5-tool-loop.json");
const API_KEY: &str = "test";
const FIXTURE_SHA256: &str = "2c1a47af3903d6b1f093adf701878063c99577d3f7a372f761e0afa227cc5a9e";

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        if frame.as_str() == Some("[DONE]") {
            body.extend_from_slice(b"data: [DONE]\n\n");
            continue;
        }
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
}

async fn serve_http(
    responses: Vec<Vec<u8>>,
) -> (
    String,
    tokio::task::JoinHandle<(Vec<CapturedRequest>, bool)>,
) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let mut requests = Vec::new();
        for response in responses {
            let (mut stream, _) = listener.accept().await.unwrap();
            let request = read_request_blocking(&mut stream).await;
            let header = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                response.len()
            );
            tokio::io::AsyncWriteExt::write_all(&mut stream, header.as_bytes())
                .await
                .unwrap();
            tokio::io::AsyncWriteExt::write_all(&mut stream, &response)
                .await
                .unwrap();
            let _ = tokio::io::AsyncWriteExt::shutdown(&mut stream).await;
            requests.push(request);
        }
        let extra = tokio::time::timeout(Duration::from_millis(150), listener.accept())
            .await
            .is_ok();
        (requests, extra)
    });
    (format!("http://{address}/v1"), server)
}

async fn read_request_blocking(stream: &mut tokio::net::TcpStream) -> CapturedRequest {
    use tokio::io::AsyncReadExt;

    let mut bytes = Vec::new();
    let mut chunk = [0u8; 8192];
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
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0, "request ended before headers");
        bytes.extend_from_slice(&chunk[..count]);
    };
    while bytes.len() < header_end + body_len {
        let count = stream.read(&mut chunk).await.unwrap();
        assert_ne!(count, 0, "request ended before body");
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

fn check_http_request(request: &CapturedRequest, path: &str) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, path);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "authorization" && value == &format!("Bearer {API_KEY}") }));
}

fn base_caller() -> Value {
    json!({
        "model": {"id":"gpt-4.1-mini", "provider":"openai", "route":{"id":"openai-responses"}},
        "prompt":"Say hello.",
        "generation":{"maxTokens":20, "temperature":0}
    })
}

#[test]
fn response_reducer_omits_partial_tool_input_and_keeps_completed_call() {
    let prefix = vec![
        json!({"type":"step-start", "index":0}),
        json!({"type":"tool-input-start", "id":"call_1", "name":"lookup"}),
        json!({"type":"tool-input-delta", "id":"call_1", "name":"lookup", "text":"{\"query\"", "input":{}}),
        json!({"type":"tool-input-delta", "id":"call_1", "name":"lookup", "text":":\"weather\"}", "input":{"query":"weather"}}),
        json!({"type":"tool-input-end", "id":"call_1", "name":"lookup"}),
        json!({"type":"step-finish", "index":0, "reason":{"normalized":"tool-calls"}}),
        json!({"type":"finish", "reason":{"normalized":"tool-calls"}}),
    ];
    let partial = openai_chat::from_events(&prefix).unwrap();
    assert_eq!(partial["message"]["content"], json!([]));

    let mut completed = prefix;
    completed.insert(
        5,
        json!({"type":"tool-call", "id":"call_1", "name":"lookup", "input":{"query":"weather"}}),
    );
    let assembled = openai_chat::from_events(&completed).unwrap();
    assert_eq!(
        assembled["message"]["content"],
        json!([{"type":"tool-call", "id":"call_1", "name":"lookup", "input":{"query":"weather"}}])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn responses_native_tools_emit_complete_normalized_call_and_result_events() {
    let usage = json!({
        "inputTokens":5,
        "outputTokens":1,
        "nonCachedInputTokens":5,
        "totalTokens":6,
        "providerMetadata":{"openai":{"input_tokens":5,"output_tokens":1}}
    });
    let objects = [
        (
            json!({"type":"web_search_call", "id":"ws_1", "status":"completed", "action":{"type":"search", "query":"effect 4"}}),
            "web_search",
            json!({"type":"search", "query":"effect 4"}),
            true,
        ),
        (
            json!({"type":"computer_call", "id":"computer_1", "call_id":"call_1", "status":"completed", "action":{"type":"click", "x":100, "y":200}}),
            "computer_use",
            json!({"type":"click", "x":100, "y":200}),
            false,
        ),
        (
            json!({"type":"code_interpreter_call", "id":"ci_1", "status":"completed", "code":"print(1+1)", "container_id":"cnt_xyz", "outputs":[{"type":"logs", "logs":"2\n"}]}),
            "code_interpreter",
            json!({"code":"print(1+1)", "container_id":"cnt_xyz"}),
            false,
        ),
    ];
    for (item, name, input, added) in objects {
        let mut frames = Vec::new();
        if added {
            frames.push(json!({"type":"response.output_item.added", "item":item}));
        }
        frames.push(json!({"type":"response.output_item.done", "item":item}));
        frames.push(json!({"type":"response.completed", "response":{"usage":{"input_tokens":5,"output_tokens":1}}}));
        let (base, server) = serve_http(vec![sse(&frames)]).await;
        let caller = base_caller();
        let result =
            openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
                .await
                .unwrap();
        let (requests, extra) = server.await.unwrap();
        assert_eq!(requests.len(), 1);
        assert!(!extra);
        check_http_request(&requests[0], "/v1/responses");
        let metadata = json!({"openai":{"itemId":item["id"]}});
        let call = json!({
            "type":"tool-call", "id":item["id"], "name":name, "input":input,
            "providerExecuted":true, "providerMetadata":metadata
        });
        let tool_result = json!({
            "type":"tool-result", "id":item["id"], "name":name,
            "result":{"type":"json", "value":item},
            "providerExecuted":true, "providerMetadata":metadata
        });
        assert_eq!(
            result["events"],
            json!([
                {"type":"step-start", "index":0},
                call,
                tool_result,
                {"type":"step-finish", "index":0, "reason":{"normalized":"stop"}, "usage":usage},
                {"type":"finish", "reason":{"normalized":"stop"}, "usage":usage}
            ])
        );
        assert_eq!(result["usage"], usage);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn response_tool_results_serialize_as_openai_function_outputs() {
    let mut caller = base_caller();
    caller["messages"] = json!([
        {"role":"assistant", "content":[{"type":"tool-call", "id":"call_1", "name":"bash", "input":{}}]},
        {"role":"tool", "content":[{"type":"tool-result", "id":"call_1", "name":"bash", "result":{"type":"error", "value":503}}]}
    ]);
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    assert_eq!(
        prepared["http"]["body"]["input"]
            .as_array()
            .unwrap()
            .last()
            .unwrap(),
        &json!({"type":"function_call_output", "call_id":"call_1", "output":"503"})
    );

    caller["messages"][1]["content"][0]["result"]["value"] = json!("Error: boom");
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    assert_eq!(
        prepared["http"]["body"]["input"]
            .as_array()
            .unwrap()
            .last()
            .unwrap(),
        &json!({"type":"function_call_output", "call_id":"call_1", "output":"Error: boom"})
    );

    let chat_caller = json!({
        "model":{"id":"gpt-4.1-mini", "provider":"openai", "route":{"id":"openai-chat"}},
        "messages":[{"role":"user", "content":"Find the weather."}],
        "tools":[{"type":"function", "function":{"name":"lookup", "description":"Lookup data", "parameters":{"type":"object"}}}]
    });
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"lookup","arguments":"{\"query\""}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"","function":{"name":"","arguments":":\"weather\"}"}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"","function":{"name":"","arguments":""}}]},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}),
        json!("[DONE]"),
    ];
    let (base, server) = serve_http(vec![sse(&frames)]).await;
    let result = openai_chat::generate(&base, Some(API_KEY), &chat_caller, Duration::from_secs(10))
        .await
        .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_http_request(&requests[0], "/v1/chat/completions");
    assert_eq!(
        result["tool_calls"],
        json!([
            {"id":"call_1", "name":"lookup", "input":{"query":"weather"}}
        ])
    );
}

fn previous_create() -> Value {
    json!({
        "type":"response.create", "model":"gpt-5.2", "store":false,
        "input":[{"type":"message", "role":"user", "content":[{"type":"input_text", "text":"Weather?"}]}]
    })
}

fn completed_weather_call() -> Value {
    json!({"type":"function_call", "id":"fc_1", "status":"completed", "call_id":"call_1", "name":"weather", "arguments":"{ \"city\": \"Paris\" }"})
}

fn next_create() -> Value {
    json!({
        "type":"response.create", "model":"gpt-5.2", "store":false,
        "input":[
            {"type":"message", "role":"user", "content":[{"type":"input_text", "text":"Weather?"}]},
            {"type":"function_call", "call_id":"call_1", "name":"weather", "arguments":"{\"city\":\"Paris\"}"},
            {"type":"function_call_output", "call_id":"call_1", "output":"{\"temperature\":22}"}
        ]
    })
}

fn terminal(response: Value) -> Value {
    json!({"type":"response.completed", "response":response})
}

fn assert_incremental(previous_frames: Vec<Value>) {
    let prepared = openai_responses::prepare_continuation(
        &previous_create(),
        &previous_frames,
        &next_create(),
    )
    .unwrap();
    assert_eq!(prepared["mode"], "incremental");
    let message: Value = serde_json::from_str(prepared["message"].as_str().unwrap()).unwrap();
    assert_eq!(
        message,
        json!({
            "type":"response.create", "model":"gpt-5.2", "store":false,
            "previous_response_id":"resp_1",
            "input":[{"type":"function_call_output", "call_id":"call_1", "output":"{\"temperature\":22}"}]
        })
    );
}

#[test]
fn response_continuation_selects_incremental_or_full_prefix() {
    let done = json!({"type":"response.output_item.done", "item":completed_weather_call()});
    assert_incremental(vec![done.clone(), terminal(json!({"id":"resp_1"}))]);
    assert_incremental(vec![done, terminal(json!({"id":"resp_1", "output":[]}))]);
    assert_incremental(vec![terminal(
        json!({"id":"resp_1", "output":[completed_weather_call()]}),
    )]);

    let mut changed = next_create();
    changed["input"][0]["content"][0]["text"] = json!("Forecast?");
    let prepared = openai_responses::prepare_continuation(
        &previous_create(),
        &[
            json!({"type":"response.output_item.done", "item":completed_weather_call()}),
            terminal(json!({"id":"resp_1"})),
        ],
        &changed,
    )
    .unwrap();
    assert_eq!(prepared["mode"], "full");
    let message: Value = serde_json::from_str(prepared["message"].as_str().unwrap()).unwrap();
    assert_eq!(message["input"], changed["input"]);
    assert!(message.get("previous_response_id").is_none());
}

struct WsCapture {
    headers: Vec<(String, String)>,
    target: String,
    message: Value,
}

async fn serve_ws(frames: Vec<Value>) -> (String, tokio::task::JoinHandle<WsCapture>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let join = tokio::spawn(async move {
        let (stream, _) = listener.accept().await.unwrap();
        let headers = Arc::new(Mutex::new(Vec::new()));
        let target = Arc::new(Mutex::new(String::new()));
        let headers_capture = headers.clone();
        let target_capture = target.clone();
        let mut socket = accept_hdr_async(stream, move |request: &Request, response: Response| {
            *headers_capture.lock().unwrap() = request
                .headers()
                .iter()
                .map(|(name, value)| {
                    (
                        name.as_str().to_ascii_lowercase(),
                        value.to_str().unwrap().to_owned(),
                    )
                })
                .collect();
            *target_capture.lock().unwrap() = request.uri().path_and_query().unwrap().to_string();
            Ok(response)
        })
        .await
        .unwrap();
        let message = match socket.next().await.unwrap().unwrap() {
            Message::Text(message) => serde_json::from_str(message.as_str()).unwrap(),
            _ => panic!("expected a text response.create frame"),
        };
        for frame in frames {
            socket
                .send(Message::Text(serde_json::to_string(&frame).unwrap().into()))
                .await
                .unwrap();
        }
        let _ = tokio::time::timeout(Duration::from_secs(2), socket.next()).await;
        let headers = headers.lock().unwrap().clone();
        let target = target.lock().unwrap().clone();
        WsCapture {
            headers,
            target,
            message,
        }
    });
    (format!("http://{address}/v1"), join)
}

#[tokio::test(flavor = "current_thread")]
async fn response_generate_sends_incremental_continuation_over_websocket() {
    let prior = json!({
        "model":{"id":"gpt-5.2", "provider":"openai", "route":{"id":"openai-responses"}},
        "prompt":"Weather?"
    });
    let mut next = prior.clone();
    next.as_object_mut().unwrap().remove("prompt");
    next["messages"] = json!([
        {"role":"user", "content":"Weather?"},
        {"role":"assistant", "content":[{"type":"tool-call", "id":"call_1", "name":"weather", "input":{"city":"Paris"}}]},
        {"role":"tool", "content":[{"type":"tool-result", "id":"call_1", "name":"weather", "result":{"type":"json", "value":{"temperature":22}}}]}
    ]);
    let previous_base =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &prior).unwrap();
    let previous_create: Value =
        serde_json::from_str(previous_base["webSocket"]["message"].as_str().unwrap()).unwrap();
    let next_base =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &next).unwrap();
    let next_create: Value =
        serde_json::from_str(next_base["webSocket"]["message"].as_str().unwrap()).unwrap();
    let previous_frames = vec![
        json!({"type":"response.output_item.done", "item":completed_weather_call()}),
        terminal(json!({"id":"resp_1"})),
    ];
    let mut previous_fields = previous_create.clone();
    previous_fields.as_object_mut().unwrap().remove("input");
    let mut next_fields = next_create.clone();
    next_fields.as_object_mut().unwrap().remove("input");
    assert_eq!(
        previous_fields, next_fields,
        "prepared create fields other than input match"
    );
    let mut expected_ws_message = next_create.clone();
    expected_ws_message["previous_response_id"] = json!("resp_1");
    expected_ws_message["input"] = json!([
        {"type":"function_call_output", "call_id":"call_1", "output":"{\"temperature\":22}"}
    ]);

    let response = vec![
        json!({"type":"response.output_item.added", "item":{"type":"message", "id":"msg_ws"}}),
        json!({"type":"response.output_text.delta", "item_id":"msg_ws", "delta":"Continued"}),
        json!({"type":"response.output_item.done", "item":{"type":"message", "id":"msg_ws"}}),
        terminal(json!({"id":"resp_ws"})),
    ];
    let (base, server) = serve_ws(response).await;
    let continuation =
        json!({"previous_create":previous_create, "previous_frames":previous_frames});
    let caller = next_with_continuation(next, &continuation);
    let result = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(result["text"], "Continued");
    let capture = server.await.unwrap();
    assert_eq!(capture.target, "/v1/responses");
    assert_eq!(capture.message["type"], "response.create");
    assert!(capture
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(capture.message, expected_ws_message);
}

fn next_with_continuation(mut next: Value, continuation: &Value) -> Value {
    next["transport"] = json!("websocket");
    next["continuation"] = continuation.clone();
    next
}

fn fixture_frames(body: &str) -> Vec<Value> {
    body.split("\n\n")
        .filter_map(|block| block.lines().find_map(|line| line.strip_prefix("data: ")))
        .filter(|data| *data != "[DONE]")
        .map(|data| serde_json::from_str(data).unwrap())
        .collect()
}

fn interaction_body(fixture: &Value, index: usize) -> Value {
    serde_json::from_str(
        fixture["interactions"][index]["request"]["body"]
            .as_str()
            .unwrap(),
    )
    .unwrap()
}

#[test]
fn gpt_55_tool_loop_fixture_hash_and_request_bodies_are_pinned() {
    let mut child = std::process::Command::new("sha256sum")
        .stdin(std::process::Stdio::piped())
        .stdout(std::process::Stdio::piped())
        .spawn()
        .expect("sha256sum is available in the test environment");
    child
        .stdin
        .as_mut()
        .unwrap()
        .write_all(FIXTURE.as_bytes())
        .unwrap();
    drop(child.stdin.take());
    let output = child.wait_with_output().unwrap();
    let digest = String::from_utf8(output.stdout).unwrap();
    assert_eq!(digest.split_whitespace().next(), Some(FIXTURE_SHA256));
    let fixture: Value = serde_json::from_str(FIXTURE).unwrap();
    assert_eq!(fixture["interactions"].as_array().unwrap().len(), 2);
    assert_eq!(interaction_body(&fixture, 0)["model"], "gpt-5.5");
    assert_eq!(interaction_body(&fixture, 1)["model"], "gpt-5.5");
}

#[tokio::test(flavor = "current_thread")]
async fn gpt_55_tool_loop_preserves_history_reasoning_and_usage() {
    let fixture: Value = serde_json::from_str(FIXTURE).unwrap();
    let interactions = fixture["interactions"].as_array().unwrap();
    let first_frames = fixture_frames(interactions[0]["response"]["body"].as_str().unwrap());
    let second_frames = fixture_frames(interactions[1]["response"]["body"].as_str().unwrap());
    let first_usage = first_frames
        .iter()
        .find(|frame| frame["type"] == "response.completed")
        .unwrap()["response"]["usage"]
        .clone();
    let second_usage = second_frames
        .iter()
        .find(|frame| frame["type"] == "response.completed")
        .unwrap()["response"]["usage"]
        .clone();
    let first_response = sse(&first_frames);
    let second_response = sse(&second_frames);
    let (base, server) = serve_http(vec![first_response, second_response]).await;

    let mut caller = json!({
        "model":{"id":"gpt-5.5", "provider":"openai", "route":{"id":"openai-responses"}},
        "system":"Use the get_weather tool exactly once. After the tool result, reply exactly: Paris is sunny.",
        "prompt":"What is the weather in Paris?",
        "generation":{"maxTokens":80},
        "providerOptions":{"reasoning":{"effort":"medium", "summary":"auto"}},
        "tools":[{"type":"function", "function":{
            "name":"get_weather", "description":"Get current weather for a city.",
            "parameters":{"type":"object", "properties":{"city":{"type":"string"}}, "required":["city"], "additionalProperties":false},
            "strict":false
        }}]
    });
    let first = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(first["usage"]["inputTokens"], 74);
    assert_eq!(first["usage"]["outputTokens"], 41);
    assert_eq!(first["usage"]["totalTokens"], 115);
    assert_eq!(first["usage"]["reasoningTokens"], 21);
    assert_eq!(first["usage"]["providerMetadata"]["openai"], first_usage);
    let assembled = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    let message = assembled["message"].clone();
    let content = message["content"].as_array().unwrap();
    let call = content
        .iter()
        .find(|part| part["type"] == "tool-call")
        .unwrap();
    assert_eq!(call["name"], "get_weather");
    assert_eq!(call["input"], json!({"city":"Paris"}));
    let call_id = call["id"].clone();
    caller.as_object_mut().unwrap().remove("prompt");
    caller["messages"] = json!([
        {"role":"user", "content":"What is the weather in Paris?"},
        message,
        {"role":"tool", "content":[{"type":"tool-result", "id":call_id, "name":"get_weather", "result":{"type":"json", "value":{"temperature":22,"condition":"sunny"}}}]}
    ]);
    let second = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(second["text"], "Paris is sunny.");
    assert_eq!(second["usage"]["inputTokens"], 136);
    assert_eq!(second["usage"]["outputTokens"], 8);
    assert_eq!(second["usage"]["totalTokens"], 144);
    assert_eq!(second["usage"]["reasoningTokens"], 0);
    assert!(second["usage"].get("reasoningTokens").is_some());
    assert_eq!(second["usage"]["providerMetadata"]["openai"], second_usage);

    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for (index, request) in requests.iter().enumerate() {
        check_http_request(request, "/v1/responses");
        assert_eq!(
            request.body,
            interaction_body(&fixture, index),
            "complete request body {index}"
        );
    }
}
