use opencode_rust::{openai_chat, openai_responses};
use serde_json::{json, Value};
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
        "model":{
            "id":"fixture-model",
            "provider":"neutral-fixture",
            "route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}
        },
        "prompt":"Hello",
        "tools":[{
            "name":"lookup",
            "description":"Lookup data",
            "inputSchema":{"type":"object"},
            "strict":false
        }]
    })
}

fn check_request(request: &CapturedRequest, body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(&request.body, body);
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
async fn open_responses_tool_call_emits_deltas_replays_result_and_formats_errors() {
    let caller = caller();
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    let expected_tools = json!([{
        "type":"function",
        "name":"lookup",
        "description":"Lookup data",
        "parameters":{"type":"object"},
        "strict":false
    }]);
    assert_eq!(prepared["http"]["body"]["tools"], expected_tools);

    let usage = json!({
        "inputTokens":5,
        "nonCachedInputTokens":5,
        "outputTokens":1,
        "totalTokens":6,
        "providerMetadata":{"openresponses":{"input_tokens":5,"output_tokens":1}}
    });
    let frames = function_call_frames();
    let done_frames = vec![
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_done","delta":"Done"}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.completed","response":{"id":"response_done"}}),
    ];
    let (base, server) = serve(vec![sse(&frames), sse(&done_frames)]).await;
    let first = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let call_metadata = json!({"openresponses":{"itemId":"fc_item_1"}});
    let expected_events = json!([
        {"type":"step-start","index":0},
        {"type":"tool-input-start","id":"call_1","name":"lookup","providerMetadata":call_metadata},
        {"type":"tool-input-delta","id":"call_1","name":"lookup","text":"{\"query\"","input":{}},
        {"type":"tool-input-delta","id":"call_1","name":"lookup","text":":\"weather\"}","input":{"query":"weather"}},
        {"type":"tool-input-end","id":"call_1","name":"lookup","providerMetadata":call_metadata},
        {"type":"tool-call","id":"call_1","name":"lookup","input":{"query":"weather"},"providerMetadata":call_metadata},
        {"type":"step-finish","index":0,"reason":{"normalized":"tool-calls"},"usage":usage},
        {"type":"finish","reason":{"normalized":"tool-calls"},"usage":usage}
    ]);
    assert_eq!(first["events"], expected_events);
    assert_eq!(first["usage"], usage);
    let reduced = openai_chat::from_events(first["events"].as_array().unwrap()).unwrap();
    let content = reduced["message"]["content"].as_array().unwrap();
    assert_eq!(content.len(), 1);
    assert_eq!(content[0]["type"], "tool-call");
    assert_eq!(content[0]["id"], "call_1");
    assert_eq!(content[0]["name"], "lookup");
    assert_eq!(content[0]["input"], json!({"query":"weather"}));

    let second_caller = json!({
        "model":caller["model"],
        "messages":[
            {"role":"user","content":[{"type":"text","text":"Hello"}]},
            reduced["message"].clone(),
            {"role":"tool","content":[{"type":"tool-result","id":"call_1","name":"lookup","result":{"type":"json","value":{"answer":"sunny"}}}]}
        ]
    });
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
    check_request(&requests[0], &prepared["http"]["body"]);
    assert_eq!(
        requests[1].body["input"],
        json!([
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Hello"}]},
            {"type":"function_call","id":"fc_item_1","call_id":"call_1","name":"lookup","arguments":"{\"query\":\"weather\"}"},
            {"type":"function_call_output","call_id":"call_1","output":"{\"answer\":\"sunny\"}"}
        ])
    );
    assert_eq!(requests[1].method, "POST");
    assert_eq!(requests[1].target, "/v1/responses");
    assert!(requests[1]
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));

    let mut error_caller = json!({
        "model":caller["model"],
        "messages":[
            {"role":"user","content":[{"type":"text","text":"Hello"}]},
            {"role":"assistant","content":[{"type":"tool-call","id":"call_1","name":"lookup","input":{}}]},
            {"role":"tool","content":[{"type":"tool-result","id":"call_1","name":"lookup","result":{"type":"error","value":503}}]}
        ]
    });
    let error_prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &error_caller)
            .unwrap();
    assert_eq!(
        error_prepared["http"]["body"]["input"][2],
        json!({"type":"function_call_output","call_id":"call_1","output":"503"})
    );
    error_caller["messages"][2]["content"][0]["result"]["value"] = json!("Error: boom");
    let string_prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &error_caller)
            .unwrap();
    assert_eq!(
        string_prepared["http"]["body"]["input"][2],
        json!({"type":"function_call_output","call_id":"call_1","output":"Error: boom"})
    );
}

#[tokio::test(flavor = "current_thread")]
async fn open_responses_native_computer_and_search_done_items_are_not_executable_tools() {
    let items = [
        json!({"type":"computer_call","id":"computer_1","call_id":"call_1","status":"completed","action":{"type":"click","x":100,"y":200}}),
        json!({"type":"x_search_call","id":"x_search_1","status":"completed","action":{"query":"news"}}),
    ];
    for item in items {
        let frames = vec![
            json!({"type":"response.output_item.done","item":item}),
            json!({"type":"response.completed","response":{}}),
        ];
        let (base, server) = serve(vec![sse(&frames)]).await;
        let baseline = json!({
            "model":{
                "id":"fixture-model",
                "provider":"neutral-fixture",
                "route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}
            },
            "prompt":"Hello"
        });
        let result =
            openai_responses::generate(&base, Some(API_KEY), &baseline, Duration::from_secs(10))
                .await
                .unwrap();
        let (requests, extra) = server.await.unwrap();
        assert_eq!(requests.len(), 1);
        assert!(!extra);
        assert_eq!(requests[0].method, "POST");
        assert_eq!(requests[0].target, "/v1/responses");
        assert!(requests[0]
            .headers
            .iter()
            .any(|(name, value)| name == "authorization" && value == "Bearer test"));
        assert_eq!(
            result["events"],
            json!([
                {"type":"step-start","index":0},
                {"type":"step-finish","index":0,"reason":{"normalized":"stop"}},
                {"type":"finish","reason":{"normalized":"stop"}}
            ])
        );
        assert!(result.get("usage").is_none());
        let reduced = openai_chat::from_events(result["events"].as_array().unwrap()).unwrap();
        assert_eq!(reduced["message"]["content"], json!([]));
        assert!(result["events"]
            .as_array()
            .unwrap()
            .iter()
            .all(|event| { !matches!(event["type"].as_str(), Some("tool-call" | "tool-result")) }));
    }
}
