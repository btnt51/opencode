use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
use std::ops::ControlFlow;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const API_KEY: &str = "test";

struct CapturedRequest {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

async fn read_request(stream: &mut TcpStream) -> CapturedRequest {
    let mut bytes = Vec::new();
    let mut chunk = [0u8; 8192];
    let (header_end, body_len) = loop {
        if let Some(position) = bytes.windows(4).position(|part| part == b"\r\n\r\n") {
            let header_end = position + 4;
            let text = std::str::from_utf8(&bytes[..position]).unwrap();
            let body_len = text
                .lines()
                .skip(1)
                .filter_map(|line| line.split_once(':'))
                .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
                .map(|(_, value)| value.trim().parse::<usize>().unwrap())
                .unwrap_or(0);
            break (header_end, body_len);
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

fn sse(frames: &[Value]) -> Vec<u8> {
    let mut body = Vec::new();
    for frame in frames {
        body.extend_from_slice(b"data: ");
        body.extend_from_slice(serde_json::to_string(frame).unwrap().as_bytes());
        body.extend_from_slice(b"\n\n");
    }
    body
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

fn caller() -> Value {
    json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-responses"}},
        "prompt":"Hello",
        "tools":[{"name":"lookup","description":"Lookup data","inputSchema":{"type":"object"},"strict":false}]
    })
}

fn check_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
}

fn function_call_frames() -> Vec<Value> {
    vec![
        json!({"type":"response.output_item.added","item":{"type":"function_call","id":"fc_item_1","call_id":"call_1","name":"lookup","arguments":""}}),
        json!({"type":"response.function_call_arguments.delta","item_id":"fc_item_1","delta":"{\"query\""}),
        json!({"type":"response.function_call_arguments.delta","item_id":"fc_item_1","delta":":\"weather\"}"}),
        json!({"type":"response.output_item.done","item":{"type":"function_call","id":"fc_item_1","call_id":"call_1","name":"lookup","arguments":"{\"query\":\"weather\"}"}}),
        json!({"type":"response.completed","response":{"usage":{"input_tokens":5,"output_tokens":1}}}),
    ]
}

#[tokio::test(flavor = "current_thread")]
async fn meta_function_tool_stream_replay_and_error_results() {
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller())
            .unwrap();
    let body = &prepared["http"]["body"];
    assert_eq!(
        body["tools"],
        json!([{"type":"function","name":"lookup","description":"Lookup data","parameters":{"type":"object"},"strict":false}])
    );
    assert_eq!(body["store"], false);
    assert_eq!(body["include"], json!(["reasoning.encrypted_content"]));
    assert_eq!(body["stream"], true);

    let done = sse(&[
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_done","delta":"Done"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.completed","response":{}}),
    ]);
    let (base, server) = serve(vec![sse(&function_call_frames()), done]).await;
    let first =
        openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(10))
            .await
            .unwrap();
    let metadata = json!({"meta":{"itemId":"fc_item_1"}});
    let usage = json!({"inputTokens":5,"nonCachedInputTokens":5,"outputTokens":1,"totalTokens":6,"providerMetadata":{"meta":{"input_tokens":5,"output_tokens":1}}});
    assert_eq!(first["usage"], usage);
    assert_eq!(
        first["events"],
        json!([
            {"type":"step-start","index":0},
            {"type":"tool-input-start","id":"call_1","name":"lookup","providerMetadata":metadata},
            {"type":"tool-input-delta","id":"call_1","name":"lookup","text":"{\"query\"","input":{}},
            {"type":"tool-input-delta","id":"call_1","name":"lookup","text":":\"weather\"}","input":{"query":"weather"}},
            {"type":"tool-input-end","id":"call_1","name":"lookup","providerMetadata":metadata},
            {"type":"tool-call","id":"call_1","name":"lookup","input":{"query":"weather"},"providerMetadata":metadata},
            {"type":"step-finish","index":0,"reason":{"normalized":"tool-calls"},"usage":usage},
            {"type":"finish","reason":{"normalized":"tool-calls"},"usage":usage}
        ])
    );
    let reduced = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    assert_eq!(reduced["message"]["content"][0]["id"], "call_1");
    let mut next = json!({"model":caller()["model"],"messages":[{"role":"user","content":[{"type":"text","text":"Hello"}]},reduced["message"].clone(),{"role":"tool","content":[{"type":"tool-result","id":"call_1","name":"lookup","result":{"type":"json","value":{"answer":"sunny"}}}]}]});
    let second = openai_responses::generate(&base, Some(API_KEY), &next, Duration::from_secs(10))
        .await
        .unwrap();
    assert_eq!(second["text"], "Done");
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    check_request(&requests[0]);
    check_request(&requests[1]);
    assert_eq!(
        requests[1].body["input"][1],
        json!({"type":"function_call","id":"fc_item_1","call_id":"call_1","name":"lookup","arguments":"{\"query\":\"weather\"}"})
    );
    assert_eq!(
        requests[1].body["input"][2],
        json!({"type":"function_call_output","call_id":"call_1","output":"{\"answer\":\"sunny\"}"})
    );

    next["messages"][2]["content"][0]["result"] = json!({"type":"error","value":503});
    let error =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &next).unwrap();
    assert_eq!(error["http"]["body"]["input"][2]["output"], "503");
    next["messages"][2]["content"][0]["result"]["value"] = json!("Error: boom");
    let error =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &next).unwrap();
    assert_eq!(error["http"]["body"]["input"][2]["output"], "Error: boom");
}

#[test]
fn meta_native_tools_and_tool_choices_are_mapped() {
    let mut input = caller();
    input["tools"] = json!([
        {"name":"lookup","description":"Lookup data","inputSchema":{"type":"object"},"strict":false},
        {"native":{"meta":{"type":"web_search","search_context_size":"low","user_location":{"type":"approximate","city":"Paris"}}}},
        {"native":{"meta":{"type":"image_generation","size":"1024x1024","output_format":"png","reasoning_strength":"low","enable_image_search":false,"enable_web_search":true,"enable_shell":false}}}
    ]);
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &input).unwrap();
    assert_eq!(
        prepared["http"]["body"]["tools"],
        json!([
            {"type":"function","name":"lookup","description":"Lookup data","parameters":{"type":"object"},"strict":false},
            {"type":"web_search","search_context_size":"low","user_location":{"type":"approximate","city":"Paris"}},
            {"type":"image_generation","size":"1024x1024","output_format":"png","reasoning_strength":"low","enable_image_search":false,"enable_web_search":true,"enable_shell":false}
        ])
    );
    for (choice, expected) in [
        ("auto", json!("auto")),
        ("none", json!("none")),
        ("required", json!("required")),
    ] {
        input["toolChoice"] = json!({"type":choice});
        let result =
            openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &input)
                .unwrap();
        assert_eq!(result["http"]["body"]["tool_choice"], expected);
    }
    input["toolChoice"] = json!({"type":"tool","toolName":"lookup"});
    let result =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &input).unwrap();
    assert_eq!(
        result["http"]["body"]["tool_choice"],
        json!({"type":"function","name":"lookup"})
    );
    input["tools"]
        .as_array_mut()
        .unwrap()
        .push(json!({"native":{"meta":{"type":"unsupported"}}}));
    assert!(
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &input).is_err()
    );
}

#[tokio::test(flavor = "current_thread")]
async fn meta_web_search_is_provider_executed_and_unsupported_tools_are_ignored() {
    let web = json!({"type":"web_search_call","id":"ws_1","status":"completed","action":{"query":"news"}});
    let frames = vec![
        json!({"type":"response.output_item.done","item":web}),
        json!({"type":"response.output_item.done","item":{"type":"computer_call","id":"c1","status":"completed"}}),
        json!({"type":"response.output_item.done","item":{"type":"x_search_call","id":"x1","status":"completed"}}),
        json!({"type":"response.output_item.done","item":{"type":"code_interpreter_call","id":"ci1","status":"completed"}}),
        json!({"type":"response.completed","response":{}}),
    ];
    let (base, server) = serve(vec![sse(&frames)]).await;
    let result =
        openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0]);
    assert_eq!(
        result["events"],
        json!([
            {"type":"step-start","index":0},
            {"type":"tool-call","id":"ws_1","name":"web_search","input":{"query":"news"},"providerExecuted":true,"providerMetadata":{"meta":{"itemId":"ws_1"}}},
            {"type":"tool-result","id":"ws_1","name":"web_search","result":{"type":"json","value":web},"providerExecuted":true,"providerMetadata":{"meta":{"itemId":"ws_1"}}},
            {"type":"step-finish","index":0,"reason":{"normalized":"stop"}},
            {"type":"finish","reason":{"normalized":"stop"}}
        ])
    );
    let replay = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    assert_eq!(replay["message"]["content"].as_array().unwrap().len(), 2);
    assert_eq!(replay["message"]["content"][0]["type"], "tool-call");
    assert_eq!(replay["message"]["content"][1]["type"], "tool-result");
    let mut follow_up = caller();
    follow_up.as_object_mut().unwrap().remove("prompt");
    follow_up["messages"] = json!([replay["message"].clone()]);
    let replayed =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &follow_up)
            .unwrap();
    assert_eq!(replayed["http"]["body"]["input"], json!([web]));
}

#[tokio::test(flavor = "current_thread")]
async fn meta_web_search_without_action_uses_empty_input_and_error_payload() {
    let no_action = json!({"type":"web_search_call","id":"ws_empty","status":"completed"});
    let error = json!({"code":"search_failed","message":"Search unavailable"});
    let failed = json!({"type":"web_search_call","id":"ws_error","status":"completed","action":{"query":"news"},"error":error});
    let (base, server) = serve(vec![
        sse(&[
            json!({"type":"response.output_item.done","item":no_action}),
            json!({"type":"response.completed","response":{}}),
        ]),
        sse(&[
            json!({"type":"response.output_item.done","item":failed}),
            json!({"type":"response.completed","response":{}}),
        ]),
    ])
    .await;

    let without_action =
        openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(without_action["events"][1]["input"], json!({}));
    assert_eq!(without_action["events"][2]["result"]["value"], no_action);

    let with_error =
        openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(with_error["events"][1]["input"], json!({"query":"news"}));
    assert_eq!(with_error["events"][2]["result"]["type"], "error");
    assert_eq!(with_error["events"][2]["result"]["value"], error);

    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_request(request);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_image_generation_decodes_and_replays_without_image_bytes() {
    let image = json!({"type":"image_generation_call","id":"img_1","status":"completed","result":"iVBORw0KGgo="});
    let (base, server) = serve(vec![sse(&[
        json!({"type":"response.output_item.added","item":image}),
        json!({"type":"response.output_item.done","item":image}),
        json!({"type":"response.completed","response":{}}),
    ])])
    .await;
    let result =
        openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0]);
    assert_eq!(result["events"][1]["type"], "tool-call");
    assert_eq!(result["events"][1]["name"], "image_generation");
    assert_eq!(result["events"][1]["input"], json!({}));
    assert_eq!(result["events"][2]["type"], "tool-result");
    assert_eq!(
        result["events"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|event| event["type"] == "tool-call")
            .count(),
        1
    );
    assert_eq!(
        result["events"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|event| event["type"] == "tool-result")
            .count(),
        1
    );
    assert_eq!(
        result["events"][2]["result"],
        json!({
            "type":"content",
            "value":[{"type":"file","uri":"data:image/png;base64,iVBORw0KGgo=","mime":"image/png"}]
        })
    );
    let assembled = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
    let assistant = assembled["message"].clone();
    let mut replay_caller = caller();
    replay_caller.as_object_mut().unwrap().remove("prompt");
    replay_caller["messages"] = json!([assistant]);
    let replay =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &replay_caller)
            .unwrap();
    assert_eq!(
        replay["http"]["body"]["input"],
        json!([{"type":"image_generation_call","id":"img_1","status":"completed","result":null}])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn meta_image_generation_respects_jpeg_and_error_priority() {
    let jpeg = json!({"type":"image_generation_call","id":"img_jpeg","status":"completed","output_format":"jpeg","result":"iVBORw0KGgo="});
    let failed = json!({"type":"image_generation_call","id":"img_error","status":"failed","result":"%%%","error":{"code":"generation_failed","message":"Image unavailable"}});
    let (base, server) = serve(vec![
        sse(&[
            json!({"type":"response.output_item.done","item":jpeg}),
            json!({"type":"response.completed","response":{}}),
        ]),
        sse(&[
            json!({"type":"response.output_item.done","item":failed}),
            json!({"type":"response.completed","response":{}}),
        ]),
    ])
    .await;
    let image_caller = caller();
    let jpeg_result =
        openai_responses::generate(&base, Some(API_KEY), &image_caller, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(
        jpeg_result["events"][2]["result"]["value"][0]["mime"],
        "image/jpeg"
    );

    let failed_result =
        openai_responses::generate(&base, Some(API_KEY), &image_caller, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(failed_result["events"][2]["result"]["type"], "error");
    assert_eq!(
        failed_result["events"][2]["result"]["value"],
        failed["error"]
    );
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_request(request);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_image_generation_requires_decodable_result_data() {
    let (base, server) = serve(vec![
        sse(&[
            json!({"type":"response.output_item.done","item":{"type":"image_generation_call","id":"img_missing","status":"completed"}}),
            json!({"type":"response.completed","response":{}}),
        ]),
        sse(&[
            json!({"type":"response.output_item.done","item":{"type":"image_generation_call","id":"img_invalid","status":"completed","result":"%%%"}}),
            json!({"type":"response.completed","response":{}}),
        ]),
    ])
    .await;
    for _ in 0..2 {
        let error =
            openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(10))
                .await
                .unwrap_err();
        assert_eq!(error.code, "PROVIDER_PROTOCOL");
    }
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_request(request);
    }
}

#[tokio::test(flavor = "current_thread")]
async fn meta_image_generation_terminal_output_emits_one_call_and_result() {
    let item = json!({"type":"image_generation_call","id":"img_terminal","status":"completed","result":"iVBORw0KGgo="});
    let (base, server) = serve(vec![sse(&[json!({
        "type":"response.completed",
        "response":{"output":[item]}
    })])])
    .await;
    let result =
        openai_responses::generate(&base, Some(API_KEY), &caller(), Duration::from_secs(10))
            .await
            .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0]);
    assert_eq!(
        result["events"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|event| event["type"] == "tool-call")
            .count(),
        1
    );
    assert_eq!(
        result["events"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|event| event["type"] == "tool-result")
            .count(),
        1
    );
}

#[test]
fn meta_tool_results_keep_images_and_move_video_after_batch() {
    let mut input = caller();
    input.as_object_mut().unwrap().remove("prompt");
    input["messages"] = json!([{"role":"tool","content":[
        {"type":"tool-result","id":"a","name":"lookup","result":{"type":"content","value":[{"type":"text","text":"A"},{"type":"file","uri":"https://example.invalid/v.mp4","mime":"video/mp4"},{"type":"file","uri":"https://example.invalid/i.png","mime":"image/png"}]}},
        {"type":"tool-result","id":"b","name":"lookup","result":{"type":"json","value":"between"}},
        {"type":"tool-result","id":"c","name":"lookup","result":{"type":"content","value":[{"type":"file","uri":"https://example.invalid/again.mp4","mime":"video/mp4"}]}}
    ]},{"role":"user","content":[{"type":"text","text":"ordinary"}]}]);
    let result =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &input).unwrap();
    let values = result["http"]["body"]["input"].as_array().unwrap();
    assert_eq!(values.len(), 5);
    assert_eq!(values[0]["type"], "function_call_output");
    assert_eq!(
        values[0]["output"],
        json!([
            {"type":"input_text","text":"A"},
            {"type":"input_image","image_url":"https://example.invalid/i.png"}
        ])
    );
    assert_eq!(values[1]["type"], "function_call_output");
    assert_eq!(values[1]["output"], "between");
    assert_eq!(values[2]["type"], "function_call_output");
    assert_eq!(
        values[2]["output"],
        "Video attached in the following user message."
    );
    assert_eq!(values[3]["role"], "user");
    assert_eq!(
        values[3]["content"],
        json!([
            {"type":"input_video","video_url":"https://example.invalid/v.mp4"},
            {"type":"input_video","video_url":"https://example.invalid/again.mp4"}
        ])
    );
    assert_eq!(
        values[4]["content"],
        json!([{"type":"input_text","text":"ordinary"}])
    );

    input["messages"] = json!([{"role":"tool","content":[{"type":"tool-result","id":"video","name":"lookup","result":{"type":"content","value":[{"type":"file","uri":"https://example.invalid/v.mp4","mime":"video/mp4"}]}}]}]);
    let video_only =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &input).unwrap();
    assert_eq!(
        video_only["http"]["body"]["input"][0]["output"],
        "Video attached in the following user message."
    );
    assert_eq!(video_only["http"]["body"]["input"][1]["role"], "user");
    assert_eq!(
        video_only["http"]["body"]["input"][1]["content"],
        json!([{"type":"input_video","video_url":"https://example.invalid/v.mp4"}])
    );
}

#[tokio::test(flavor = "current_thread")]
async fn meta_stream_public_api_yields_events() {
    let frames = function_call_frames();
    let (base, server) = serve(vec![sse(&frames)]).await;
    let mut events = Vec::new();
    openai_responses::stream(
        &base,
        Some(API_KEY),
        &caller(),
        Duration::from_secs(10),
        |event| {
            events.push(event.clone());
            ControlFlow::Continue(())
        },
    )
    .await
    .unwrap();
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 1);
    assert!(!extra);
    check_request(&requests[0]);
    assert!(events
        .iter()
        .any(|event| event["type"] == "tool-call" && event["id"] == "call_1"));
}
