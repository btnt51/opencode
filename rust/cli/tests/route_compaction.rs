use opencode_rust::session_compaction::{compact, Request, Route};
use opencode_rust::session_step::SessionError;
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::mpsc;
use std::thread;
use std::time::{Duration, Instant};

const MESSAGE: &str = "Keep the agreed task.";
const MODEL: &str = "gpt-5.4-mini";

struct RecordedRequest {
    method: String,
    path: String,
    body: Value,
}

struct Loopback {
    base_url: String,
    shutdown: Option<mpsc::Sender<()>>,
    task: Option<thread::JoinHandle<Vec<RecordedRequest>>>,
}

impl Loopback {
    fn serve(body: String, status: u16) -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        listener.set_nonblocking(true).unwrap();
        let (shutdown, shutdown_rx) = mpsc::channel();
        let task = thread::spawn(move || {
            let deadline = Instant::now() + Duration::from_secs(8);
            let mut requests = Vec::new();
            loop {
                match listener.accept() {
                    Ok((mut stream, _)) => {
                        stream
                            .set_read_timeout(Some(Duration::from_secs(1)))
                            .unwrap();
                        stream
                            .set_write_timeout(Some(Duration::from_secs(1)))
                            .unwrap();
                        requests.push(read_request(&mut stream));
                        write_response(
                            &mut stream,
                            if requests.len() == 1 { &body } else { "{}" },
                            if requests.len() == 1 { status } else { 500 },
                        );
                    }
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        match shutdown_rx.try_recv() {
                            Ok(()) | Err(mpsc::TryRecvError::Disconnected) => return requests,
                            Err(mpsc::TryRecvError::Empty) => {}
                        }
                        assert!(
                            Instant::now() < deadline,
                            "loopback server deadline elapsed"
                        );
                        thread::sleep(Duration::from_millis(5));
                    }
                    Err(error) => panic!("loopback accept failed: {error}"),
                }
            }
        });
        Self {
            base_url: format!("http://{address}/v1"),
            shutdown: Some(shutdown),
            task: Some(task),
        }
    }

    fn finish(mut self) -> Vec<RecordedRequest> {
        self.shutdown.take().unwrap().send(()).unwrap();
        self.task.take().unwrap().join().unwrap()
    }
}

impl Drop for Loopback {
    fn drop(&mut self) {
        if let Some(shutdown) = self.shutdown.take() {
            let _ = shutdown.send(());
        }
        if let Some(task) = self.task.take() {
            let _ = task.join();
        }
    }
}

fn write_response(stream: &mut TcpStream, body: &str, status: u16) {
    let reason = if status == 200 { "OK" } else { "Error" };
    let content_type = if body.starts_with("event:") {
        "text/event-stream"
    } else {
        "application/json"
    };
    write!(
        stream,
        "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    )
    .unwrap();
}

fn read_request(stream: &mut TcpStream) -> RecordedRequest {
    let mut bytes = Vec::new();
    let mut buffer = [0; 4096];
    let header_end = loop {
        let count = stream.read(&mut buffer).unwrap();
        assert_ne!(count, 0, "client closed before sending request headers");
        bytes.extend_from_slice(&buffer[..count]);
        if let Some(position) = bytes.windows(4).position(|window| window == b"\r\n\r\n") {
            break position + 4;
        }
    };
    let headers = String::from_utf8_lossy(&bytes[..header_end]);
    let mut request_line = headers.lines().next().unwrap().split_whitespace();
    let method = request_line.next().unwrap().to_string();
    let path = request_line.next().unwrap().to_string();
    let content_length = headers
        .lines()
        .find_map(|line| {
            let (name, value) = line.split_once(':')?;
            name.eq_ignore_ascii_case("content-length")
                .then(|| value.trim().parse::<usize>().unwrap())
        })
        .unwrap_or(0);
    while bytes.len() < header_end + content_length {
        let count = stream.read(&mut buffer).unwrap();
        assert_ne!(count, 0, "client closed before sending its request body");
        bytes.extend_from_slice(&buffer[..count]);
    }
    let body = serde_json::from_slice(&bytes[header_end..header_end + content_length]).unwrap();
    RecordedRequest { method, path, body }
}

fn run<T>(future: impl std::future::Future<Output = T>) -> T {
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap()
        .block_on(async {
            tokio::time::timeout(Duration::from_secs(4), future)
                .await
                .expect("compaction operation deadline elapsed")
        })
}

fn request(route: Route, base_url: String, model: &str) -> Request {
    Request {
        route,
        model: model.to_string(),
        base_url,
        messages: vec![json!({
            "role": "user",
            "content": [{"type": "text", "text": MESSAGE}]
        })],
    }
}

fn checkpoint(id: Value, encrypted_content: &str) -> Value {
    json!({
        "type": "compaction",
        "id": id,
        "encrypted_content": encrypted_content
    })
}

fn sse_event(event: &str, data: Value) -> String {
    format!("event: {event}\ndata: {data}\n\n")
}

fn trigger_stream(
    response_id: Option<&str>,
    status: &str,
    output: Vec<Value>,
    item_done: Option<Value>,
    include_completed: bool,
    usage: Option<Value>,
) -> String {
    let mut events = String::new();
    let created_response = match response_id {
        Some(id) => json!({"id":id,"status":"in_progress"}),
        None => json!({"status":"in_progress"}),
    };
    events.push_str(&sse_event(
        "response.created",
        json!({"type":"response.created","response":created_response}),
    ));
    if let Some(item) = item_done {
        events.push_str(&sse_event(
            "response.output_item.done",
            json!({"type":"response.output_item.done","output_index":0,"item":item}),
        ));
    }
    if include_completed {
        let mut response = json!({"status":status,"output":output});
        if let Some(id) = response_id {
            response["id"] = json!(id);
        }
        if let Some(usage) = usage {
            response["usage"] = usage;
        }
        events.push_str(&sse_event(
            "response.completed",
            json!({"type":"response.completed","response":response}),
        ));
        events.push_str("data: [DONE]\n\n");
    }
    events
}

fn trigger_events_with_observation(
    created_id: &str,
    completed_id: &str,
    observed_index: usize,
    observed_item: Value,
    output: Vec<Value>,
) -> String {
    let mut events = sse_event(
        "response.created",
        json!({
            "type":"response.created",
            "response":{"id":created_id,"status":"in_progress"}
        }),
    );
    events.push_str(&sse_event(
        "response.output_item.done",
        json!({
            "type":"response.output_item.done",
            "output_index":observed_index,
            "item":observed_item
        }),
    ));
    events.push_str(&sse_event(
        "response.completed",
        json!({
            "type":"response.completed",
            "response":{"id":completed_id,"status":"completed","output":output}
        }),
    ));
    events.push_str("data: [DONE]\n\n");
    events
}

fn valid_trigger_stream() -> String {
    let item = checkpoint(json!("cmp_fixture"), "opaque_fixture");
    trigger_stream(
        Some("resp_fixture"),
        "completed",
        vec![item.clone()],
        Some(item),
        true,
        Some(json!({"input_tokens":20,"output_tokens":4,"total_tokens":24})),
    )
}

fn assert_single_request(requests: &[RecordedRequest], path: &str) {
    assert_eq!(requests.len(), 1, "unexpected fallback request");
    assert_eq!(requests[0].method, "POST");
    assert_eq!(requests[0].path, path);
}

fn assert_trigger_error(body: String, status: u16) {
    let server = Loopback::serve(body, status);
    let result = run(compact(request(
        Route::OpenAIResponses,
        server.base_url.clone(),
        MODEL,
    )));
    let requests = server.finish();

    assert!(result.is_err());
    assert_single_request(&requests, "/v1/responses");
}

#[test]
fn openai_responses_returns_checkpoint_and_usage_from_streamed_trigger() {
    let server = Loopback::serve(valid_trigger_stream(), 200);
    let result = run(compact(request(
        Route::OpenAIResponses,
        server.base_url.clone(),
        MODEL,
    )))
    .unwrap();
    let requests = server.finish();

    assert_single_request(&requests, "/v1/responses");
    assert_eq!(requests[0].body["stream"], true);
    let input = requests[0].body["input"].as_array().unwrap();
    assert_eq!(input.last().unwrap(), &json!({"type":"compaction_trigger"}));
    assert!(input[..input.len() - 1]
        .iter()
        .any(|entry| entry.to_string().contains(MESSAGE)));
    assert_eq!(result["mechanism"], "trigger");
    assert_eq!(
        result["checkpoint"],
        json!({
            "type":"compaction",
            "provider":"openai",
            "id":"cmp_fixture",
            "encrypted":"opaque_fixture"
        })
    );
    assert_eq!(result["usage"]["inputTokens"], 20);
    assert_eq!(result["usage"]["outputTokens"], 4);
    assert_eq!(result["usage"]["totalTokens"], 24);
    assert_eq!(
        result["usage"]["providerMetadata"]["openai"],
        json!({"input_tokens":20,"output_tokens":4,"total_tokens":24})
    );
}

#[test]
fn identical_checkpoint_observation_in_item_done_and_completed_is_valid() {
    let server = Loopback::serve(valid_trigger_stream(), 200);
    let result = run(compact(request(
        Route::OpenAIResponses,
        server.base_url.clone(),
        MODEL,
    )))
    .unwrap();
    let requests = server.finish();

    assert_single_request(&requests, "/v1/responses");
    assert_eq!(result["checkpoint"]["id"], "cmp_fixture");
    assert_eq!(result["checkpoint"]["encrypted"], "opaque_fixture");
}

fn endpoint_output(id: Value, encrypted_content: &str) -> Vec<Value> {
    vec![
        json!({
            "type":"message",
            "role":"assistant",
            "content":[{"type":"output_text","text":"summary"}]
        }),
        checkpoint(id, encrypted_content),
    ]
}

#[test]
fn xai_endpoint_decodes_replacement_and_preserves_usage() {
    let usage = json!({"input_tokens":12,"output_tokens":3,"total_tokens":15});
    let response = json!({
        "object":"response.compaction",
        "output":endpoint_output(json!("cmp_x"), "opaque_x"),
        "usage":usage
    });
    let server = Loopback::serve(response.to_string(), 200);
    let result = run(compact(request(
        Route::XAIResponses,
        server.base_url.clone(),
        "grok-4",
    )))
    .unwrap();
    let requests = server.finish();

    assert_single_request(&requests, "/v1/responses/compact");
    let input = requests[0].body["input"].as_array().unwrap();
    assert!(input
        .iter()
        .all(|entry| entry != &json!({"type":"compaction_trigger"})));
    assert!(input
        .iter()
        .any(|entry| entry.to_string().contains(MESSAGE)));
    assert_eq!(result["mechanism"], "endpoint");
    assert_eq!(result["replacement"][0]["role"], "assistant");
    assert_eq!(
        result["replacement"][0]["content"],
        json!([{"type":"text","text":"summary"}])
    );
    assert_eq!(
        result["replacement"][0]["providerMetadata"]["xai"]["type"],
        "message"
    );
    assert_eq!(result["replacement"][1]["role"], "assistant");
    assert_eq!(
        result["replacement"][1]["content"],
        json!([{"type":"compaction","provider":"xai","id":"cmp_x","encrypted":"opaque_x"}])
    );
    assert_eq!(result["usage"]["inputTokens"], 12);
    assert_eq!(result["usage"]["outputTokens"], 3);
    assert_eq!(result["usage"]["totalTokens"], 15);
    assert_eq!(result["usage"]["providerMetadata"]["xai"], usage);
}

#[test]
fn xai_endpoint_accepts_empty_ciphertext_and_optional_id() {
    let response = json!({
        "object":"response.compaction",
        "output":endpoint_output(Value::Null, "")
    });
    let server = Loopback::serve(response.to_string(), 200);
    let result = run(compact(request(
        Route::XAIResponses,
        server.base_url.clone(),
        "grok-4",
    )))
    .unwrap();
    let requests = server.finish();

    assert_single_request(&requests, "/v1/responses/compact");
    assert_eq!(result["replacement"][0]["content"][0]["text"], "summary");
    assert_eq!(result["replacement"][1]["content"][0]["encrypted"], "");
    assert!(result["replacement"][1]["content"][0]["id"].is_null());
}

#[test]
fn xai_endpoint_accepts_multiple_checkpoints() {
    let mut output = endpoint_output(json!("cmp_x"), "opaque_x");
    output.push(checkpoint(json!("cmp_y"), "opaque_y"));
    let server = Loopback::serve(
        json!({"object":"response.compaction","output":output}).to_string(),
        200,
    );
    let result = run(compact(request(
        Route::XAIResponses,
        server.base_url.clone(),
        "grok-4",
    )))
    .unwrap();
    let requests = server.finish();

    assert_single_request(&requests, "/v1/responses/compact");
    assert_eq!(result["replacement"][1]["content"][0]["id"], "cmp_x");
    assert_eq!(result["replacement"][2]["content"][0]["id"], "cmp_y");
}

#[test]
fn chat_route_rejects_compaction_without_request() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    listener.set_nonblocking(true).unwrap();
    let error: SessionError = run(compact(request(
        Route::OpenAIChat,
        format!("http://{address}/v1"),
        MODEL,
    )))
    .unwrap_err();

    assert_eq!(error.r#type, "provider.unsupported-operation");
    assert!(matches!(
        listener.accept(),
        Err(error) if error.kind() == std::io::ErrorKind::WouldBlock
    ));
}

#[test]
fn trigger_response_without_response_id_is_an_error_without_fallback() {
    let body = trigger_stream(
        None,
        "completed",
        vec![checkpoint(json!("cmp_fixture"), "opaque_fixture")],
        None,
        true,
        None,
    );
    assert_trigger_error(body, 200);
}

#[test]
fn trigger_response_without_checkpoint_is_an_error_without_fallback() {
    let body = trigger_stream(Some("resp_fixture"), "completed", vec![], None, true, None);
    assert_trigger_error(body, 200);
}

#[test]
fn trigger_response_with_second_checkpoint_is_an_error_without_fallback() {
    let body = trigger_stream(
        Some("resp_fixture"),
        "completed",
        vec![
            checkpoint(json!("cmp_fixture"), "opaque_fixture"),
            checkpoint(json!("cmp_second"), "opaque_second"),
        ],
        None,
        true,
        None,
    );
    assert_trigger_error(body, 200);
}

#[test]
fn trigger_response_with_incomplete_status_is_an_error_without_fallback() {
    let body = trigger_stream(
        Some("resp_fixture"),
        "in_progress",
        vec![checkpoint(json!("cmp_fixture"), "opaque_fixture")],
        None,
        true,
        None,
    );
    assert_trigger_error(body, 200);
}

#[test]
fn trigger_response_with_empty_ciphertext_is_an_error_without_fallback() {
    let body = trigger_stream(
        Some("resp_fixture"),
        "completed",
        vec![checkpoint(json!("cmp_fixture"), "")],
        None,
        true,
        None,
    );
    assert_trigger_error(body, 200);
}

#[test]
fn created_and_completed_response_ids_must_match() {
    let body = trigger_events_with_observation(
        "resp_created",
        "resp_completed",
        0,
        checkpoint(json!("cmp_fixture"), "opaque_fixture"),
        vec![checkpoint(json!("cmp_fixture"), "opaque_fixture")],
    );
    assert_trigger_error(body, 200);
}

#[test]
fn conflicting_checkpoint_ciphertext_observation_is_an_error() {
    let body = trigger_events_with_observation(
        "resp_fixture",
        "resp_fixture",
        0,
        checkpoint(json!("cmp_fixture"), "opaque_observed"),
        vec![checkpoint(json!("cmp_fixture"), "opaque_fixture")],
    );
    assert_trigger_error(body, 200);
}

#[test]
fn checkpoint_observed_at_a_different_position_is_an_error() {
    let body = trigger_events_with_observation(
        "resp_fixture",
        "resp_fixture",
        0,
        checkpoint(json!("cmp_fixture"), "opaque_fixture"),
        vec![
            json!({"type":"message","role":"assistant","content":[]}),
            checkpoint(json!("cmp_fixture"), "opaque_fixture"),
        ],
    );
    assert_trigger_error(body, 200);
}

#[test]
fn incomplete_trigger_stream_is_an_error_without_fallback() {
    let item = checkpoint(json!("cmp_fixture"), "opaque_fixture");
    let body = trigger_stream(
        Some("resp_fixture"),
        "in_progress",
        vec![item.clone()],
        Some(item),
        false,
        None,
    );
    assert_trigger_error(body, 200);
}

#[test]
fn trigger_http_error_is_one_request_without_fallback() {
    assert_trigger_error(valid_trigger_stream(), 503);
}

#[test]
fn xai_endpoint_rejects_numeric_checkpoint_id() {
    let response = json!({
        "object":"response.compaction",
        "output":endpoint_output(json!(42), "opaque_x")
    });
    let server = Loopback::serve(response.to_string(), 200);
    let result = run(compact(request(
        Route::XAIResponses,
        server.base_url.clone(),
        "grok-4",
    )));
    let requests = server.finish();

    assert!(result.is_err());
    assert_single_request(&requests, "/v1/responses/compact");
}

#[test]
fn xai_endpoint_without_checkpoint_is_an_error() {
    let response = json!({
        "object":"response.compaction",
        "output":[endpoint_output(json!("cmp_x"), "opaque_x")[0].clone()]
    });
    let server = Loopback::serve(response.to_string(), 200);
    let result = run(compact(request(
        Route::XAIResponses,
        server.base_url.clone(),
        "grok-4",
    )));
    let requests = server.finish();

    assert!(result.is_err());
    assert_single_request(&requests, "/v1/responses/compact");
}

#[test]
fn malformed_xai_endpoint_json_is_an_error() {
    let valid = json!({
        "object":"response.compaction",
        "output":endpoint_output(json!("cmp_x"), "opaque_x")
    })
    .to_string();
    let server = Loopback::serve(valid.trim_end_matches('}').to_string(), 200);
    let result = run(compact(request(
        Route::XAIResponses,
        server.base_url.clone(),
        "grok-4",
    )));
    let requests = server.finish();

    assert!(result.is_err());
    assert_single_request(&requests, "/v1/responses/compact");
}
