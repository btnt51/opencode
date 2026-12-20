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

fn caller(prompt: &str) -> Value {
    json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-responses"}},
        "prompt":prompt
    })
}

fn check_request(request: &CapturedRequest) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/v1/responses");
    assert!(request.body.get("previous_response_id").is_none());
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| name == "authorization" && value == "Bearer test"));
    assert_eq!(request.body["store"], false);
    assert_eq!(
        request.body["include"],
        json!(["reasoning.encrypted_content"])
    );
    assert_eq!(request.body["stream"], true);
}

fn reasoning_messages() -> Value {
    json!({
        "model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-responses"}},
        "messages":[
            {"role":"assistant","content":[
                {"type":"reasoning","text":"A","providerMetadata":{"meta":{"itemId":"rs_a","reasoningEncryptedContent":"old"}}},
                {"type":"reasoning","text":"B","providerMetadata":{"meta":{"itemId":"rs_a","reasoningEncryptedContent":"new"}}}
            ]}
        ]
    })
}

#[tokio::test(flavor = "current_thread")]
async fn meta_reasoning_is_replayed_through_the_reduced_assistant_message() {
    let first = sse(&[
        json!({"type":"response.output_item.added","item":{"type":"reasoning","id":"rs_1"}}),
        json!({"type":"response.reasoning_summary_text.delta","item_id":"rs_1","summary_index":0,"delta":"Considering."}),
        json!({"type":"response.output_item.done","item":{"type":"reasoning","id":"rs_1","encrypted_content":"opaque"}}),
        json!({"type":"response.completed","response":{"id":"resp_1"}}),
    ]);
    let done = sse(&[
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_done","delta":"Done."}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.completed","response":{"id":"resp_done"}}),
    ]);
    let (base, server) = serve(vec![first, done]).await;
    let mut initial = caller("Think");
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &initial)
            .unwrap();
    assert_eq!(prepared["http"]["body"]["store"], false);
    assert_eq!(
        prepared["http"]["body"]["include"],
        json!(["reasoning.encrypted_content"])
    );
    assert_eq!(prepared["http"]["body"]["stream"], true);
    let result =
        openai_responses::generate(&base, Some(API_KEY), &initial, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(result["text"], "");
    let events = result["events"].as_array().unwrap();
    assert!(events
        .iter()
        .any(|event| event["type"] == "reasoning-start" && event["id"] == "rs_1:0"));
    assert!(events.iter().any(|event| event["type"] == "reasoning-delta"
        && event["id"] == "rs_1:0"
        && event["text"] == "Considering."));
    assert!(events
        .iter()
        .any(|event| event["type"] == "reasoning-end" && event["id"] == "rs_1:0"));
    assert!(events.iter().any(|event| event["type"] == "step-finish"
        && event["reason"]["normalized"] == "stop"
        && event["providerMetadata"] == json!({"meta":{"responseId":"resp_1"}})));
    assert!(events.iter().any(|event| event["type"] == "finish"
        && event["providerMetadata"] == json!({"meta":{"responseId":"resp_1"}})));
    assert!(result.get("usage").is_none());
    let reduced = openai_chat::from_events(events).unwrap();
    assert_eq!(reduced["reasoning"], "Considering.");
    assert_eq!(reduced["text"], "");
    let message = reduced["message"].clone();
    assert_eq!(
        message["content"][0],
        json!({"type":"reasoning","text":"Considering.","providerMetadata":{"meta":{"itemId":"rs_1","reasoningEncryptedContent":"opaque"}}})
    );

    initial.as_object_mut().unwrap().remove("prompt");
    initial["messages"] = json!([
        {"role":"user","content":[{"type":"text","text":"Think"}]},
        message,
        {"role":"user","content":[{"type":"text","text":"Continue"}]}
    ]);
    let second_prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &initial)
            .unwrap();
    assert_eq!(
        second_prepared["http"]["body"]["input"],
        json!([
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Think"}]},
            {"type":"reasoning","id":"rs_1","summary":[{"type":"summary_text","text":"Considering."}],"encrypted_content":"opaque"},
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Continue"}]}
        ])
    );
    let second =
        openai_responses::generate(&base, Some(API_KEY), &initial, Duration::from_secs(10))
            .await
            .unwrap();
    assert_eq!(second["text"], "Done.");
    let (requests, extra) = server.await.unwrap();
    assert_eq!(requests.len(), 2);
    assert!(!extra);
    for request in &requests {
        check_request(request);
    }
    assert_eq!(requests[1].body, second_prepared["http"]["body"]);
}

#[tokio::test(flavor = "current_thread")]
async fn meta_reasoning_summary_fragments_replay_once_in_order() {
    let item = json!({
        "type":"reasoning",
        "id":"rs_multi",
        "summary":[
            {"type":"summary_text","text":"First summary."},
            {"type":"summary_text","text":"Second summary."}
        ],
        "encrypted_content":"opaque-final"
    });
    let first = sse(&[
        json!({"type":"response.output_item.added","output_index":0,"item":{"type":"reasoning","id":"rs_multi"}}),
        json!({"type":"response.reasoning_summary_text.delta","item_id":"rs_multi","summary_index":0,"delta":"First summary."}),
        json!({"type":"response.reasoning_summary_text.delta","item_id":"rs_multi","summary_index":1,"delta":"Second summary."}),
        json!({"type":"response.output_item.done","output_index":0,"item":item}),
        json!({"type":"response.completed","response":{"id":"resp_multi"}}),
    ]);
    let done = sse(&[
        json!({"type":"response.output_item.added","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.output_text.delta","item_id":"msg_done","delta":"Done."}),
        json!({"type":"response.output_item.done","item":{"type":"message","id":"msg_done"}}),
        json!({"type":"response.completed","response":{}}),
    ]);
    let (base, server) = serve(vec![first, done]).await;
    let mut caller = caller("Think");
    let result = openai_responses::generate(&base, Some(API_KEY), &caller, Duration::from_secs(10))
        .await
        .unwrap();
    let events = result["events"].as_array().unwrap();
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "reasoning-start")
            .count(),
        2
    );
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "reasoning-delta")
            .count(),
        2
    );
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "reasoning-end")
            .count(),
        2
    );
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "reasoning-delta")
            .map(|event| event["id"].as_str().unwrap())
            .collect::<Vec<_>>(),
        vec!["rs_multi:0", "rs_multi:1"]
    );
    assert_eq!(
        events
            .iter()
            .filter(|event| event["type"] == "reasoning-delta")
            .map(|event| event["text"].as_str().unwrap())
            .collect::<Vec<_>>(),
        vec!["First summary.", "Second summary."]
    );
    let reduced = openai_chat::from_events(events).unwrap();
    let message = reduced["message"].clone();
    assert_eq!(reduced["reasoning"], "First summary.Second summary.");
    assert_eq!(
        message["content"],
        json!([
            {"type":"reasoning","text":"First summary.","providerMetadata":{"meta":{"itemId":"rs_multi"}}},
            {"type":"reasoning","text":"Second summary.","providerMetadata":{"meta":{"itemId":"rs_multi","reasoningEncryptedContent":"opaque-final"}}}
        ])
    );
    caller.as_object_mut().unwrap().remove("prompt");
    caller["messages"] = json!([
        {"role":"user","content":[{"type":"text","text":"Think"}]},
        message,
        {"role":"user","content":[{"type":"text","text":"Continue"}]}
    ]);
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &caller).unwrap();
    assert_eq!(
        prepared["http"]["body"]["input"],
        json!([
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Think"}]},
            item,
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Continue"}]}
        ])
    );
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
    assert_eq!(requests[1].body, prepared["http"]["body"]);
}

#[test]
fn meta_reasoning_replay_coalesces_only_matching_item_ids_within_an_assistant() {
    let prepared = openai_responses::prepare_request(
        "http://127.0.0.1:1/v1",
        Some(API_KEY),
        &reasoning_messages(),
    )
    .unwrap();
    assert_eq!(
        prepared["http"]["body"]["input"],
        json!([
            {"type":"reasoning","id":"rs_a","summary":[{"type":"summary_text","text":"A"},{"type":"summary_text","text":"B"}],"encrypted_content":"new"}
        ])
    );

    let mut null_update = reasoning_messages();
    null_update["messages"][0]["content"][1]["providerMetadata"]["meta"]
        ["reasoningEncryptedContent"] = Value::Null;
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &null_update)
            .unwrap();
    assert_eq!(
        prepared["http"]["body"]["input"][0]["encrypted_content"],
        "old"
    );

    let mut distinct = reasoning_messages();
    distinct["messages"][0]["content"][1]["providerMetadata"]["meta"]["itemId"] = json!("rs_b");
    let prepared =
        openai_responses::prepare_request("http://127.0.0.1:1/v1", Some(API_KEY), &distinct)
            .unwrap();
    assert_eq!(
        prepared["http"]["body"]["input"],
        json!([
            {"type":"reasoning","id":"rs_a","summary":[{"type":"summary_text","text":"A"}],"encrypted_content":"old"},
            {"type":"reasoning","id":"rs_b","summary":[{"type":"summary_text","text":"B"}],"encrypted_content":"new"}
        ])
    );

    let mut across_assistants = reasoning_messages();
    across_assistants["messages"] = json!([
        {"role":"assistant","content":[{"type":"reasoning","text":"A","providerMetadata":{"meta":{"itemId":"rs_a","reasoningEncryptedContent":"old"}}}]},
        {"role":"user","content":[{"type":"text","text":"Continue"}]},
        {"role":"assistant","content":[{"type":"reasoning","text":"B","providerMetadata":{"meta":{"itemId":"rs_a","reasoningEncryptedContent":"new"}}}]}
    ]);
    let prepared = openai_responses::prepare_request(
        "http://127.0.0.1:1/v1",
        Some(API_KEY),
        &across_assistants,
    )
    .unwrap();
    assert_eq!(
        prepared["http"]["body"]["input"],
        json!([
            {"type":"reasoning","id":"rs_a","summary":[{"type":"summary_text","text":"A"}],"encrypted_content":"old"},
            {"type":"message","role":"user","content":[{"type":"input_text","text":"Continue"}]},
            {"type":"reasoning","id":"rs_a","summary":[{"type":"summary_text","text":"B"}],"encrypted_content":"new"}
        ])
    );
}
