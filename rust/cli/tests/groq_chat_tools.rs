use serde_json::{json, Value};
use std::io;
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

const QWEN_LOOP: &str = include_str!("fixtures/groq-chat/continues-qwen-parallel-tool-calls.json");
const GPT_OSS_LOOP: &str =
    include_str!("fixtures/groq-chat/replays-gpt-oss-reasoning-through-a-tool-loop.json");

struct Request {
    method: String,
    target: String,
    headers: Vec<(String, String)>,
    body: Value,
}

fn fixture(source: &str) -> Value {
    serde_json::from_str(source).unwrap()
}

async fn mock(body: Vec<u8>) -> (String, tokio::task::JoinHandle<(Request, bool)>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = listener.local_addr().unwrap();
    let task = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let request = read_request(&mut stream).await.unwrap();
        let header = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            body.len()
        );
        stream.write_all(header.as_bytes()).await.unwrap();
        stream.write_all(&body).await.unwrap();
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

fn assert_post(request: &Request, expected_body: &Value) {
    assert_eq!(request.method, "POST");
    assert_eq!(request.target, "/openai/v1/chat/completions");
    assert_eq!(request.body, *expected_body);
    assert!(request
        .headers
        .iter()
        .any(|(name, value)| { name == "content-type" && value.starts_with("application/json") }));
    assert!(!request
        .headers
        .iter()
        .any(|(name, _)| name == "authorization"));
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

fn parse_expected_bodies(fixture: &Value) -> Vec<Value> {
    fixture["interactions"]
        .as_array()
        .unwrap()
        .iter()
        .map(|interaction| {
            serde_json::from_str(interaction["request"]["body"].as_str().unwrap()).unwrap()
        })
        .collect()
}

fn model(provider: &str, model_id: &str) -> Value {
    json!({"id":model_id,"provider":provider,"route":{"id":"groq-chat"}})
}

async fn send(caller: &Value, response: Vec<u8>) -> (Value, Request, bool) {
    let (base_url, server) = mock(response).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        caller,
        Duration::from_secs(5),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    (result, request, extra)
}

#[tokio::test(flavor = "current_thread")]
async fn llama_defaults_to_parsed_reasoning_and_omits_unspecified_fields() {
    let caller = json!({
        "model":model("groq", "llama-3.3-70b-versatile"),
        "prompt":"Hello",
        "generation":{"maxTokens":64},
        "tools":[{"type":"function","function":{"name":"lookup","parameters":{"type":"object"}}}]
    });
    let frames = vec![
        json!({"choices":[{"index":0,"delta":{"content":"Hello"},"finish_reason":null}]}),
        json!({"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}),
    ];
    let (base_url, server) = mock(sse(&frames)).await;
    let result = opencode_rust::openai_chat::generate(
        &format!("{base_url}/openai/v1"),
        None,
        &caller,
        Duration::from_secs(3),
    )
    .await
    .unwrap();
    let (request, extra) = server.await.unwrap();
    assert!(!extra);
    assert_eq!(request.target, "/openai/v1/chat/completions");
    assert_eq!(request.body["model"], "llama-3.3-70b-versatile");
    assert_eq!(request.body["max_completion_tokens"], 64);
    assert_eq!(request.body["reasoning_format"], "parsed");
    assert_eq!(request.body["stream_options"]["include_usage"], true);
    for key in [
        "store",
        "max_tokens",
        "include_reasoning",
        "parallel_tool_calls",
        "service_tier",
        "user",
    ] {
        assert!(request.body.get(key).is_none(), "unexpected field {key}");
    }
    assert!(request.body["tools"][0]["function"].get("strict").is_none());
    assert_eq!(result["text"], "Hello");
}

#[tokio::test(flavor = "current_thread")]
async fn qwen_tool_choice_replays_two_parallel_calls_with_actual_results() {
    let fixture = fixture(QWEN_LOOP);
    let expected_bodies = parse_expected_bodies(&fixture);
    let interactions = fixture["interactions"].as_array().unwrap();
    let user_text = expected_bodies[0]["messages"][0]["content"]
        .as_str()
        .unwrap();
    let tools = expected_bodies[0]["tools"].clone();
    let first_caller = json!({
        "model":model("groq", "qwen/qwen3.6-27b"),
        "messages":[{"role":"user","content":user_text}],
        "tools":tools,
        "generation":{"maxTokens":1536},
        "providerOptions":{"reasoningEffort":"none","parallelToolCalls":true},
        "toolChoice":{"type":"required"}
    });
    let response1 = interactions[0]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let (result1, request1, extra1) = send(&first_caller, response1).await;
    assert_post(&request1, &expected_bodies[0]);
    assert!(!extra1);
    assert_eq!(
        result1["finishReason"],
        json!({"normalized":"tool-calls","raw":"tool_calls"})
    );
    assert_eq!(
        result1["tool_calls"],
        json!([
            {"id":"ymftvsqar","name":"lookup_weather","input":{"city":"Paris"}},
            {"id":"968mxnfem","name":"lookup_weather","input":{"city":"London"}}
        ])
    );
    let calls = result1["tool_calls"].as_array().unwrap();
    let paris_id = calls[0]["id"].as_str().unwrap();
    let london_id = calls[1]["id"].as_str().unwrap();
    assert_eq!(result1["usage"]["inputTokens"], 326);
    assert_eq!(result1["usage"]["outputTokens"], 54);
    assert_eq!(result1["usage"]["totalTokens"], 380);

    let assistant = opencode_rust::openai_chat::from_events(result1["events"].as_array().unwrap())
        .unwrap()["message"]
        .clone();
    let mut second_caller = first_caller.clone();
    second_caller["messages"] = json!([
        {"role":"user","content":user_text},
        assistant,
        {"role":"tool","content":[{"type":"tool-result","id":paris_id,"name":"lookup_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]},
        {"role":"tool","content":[{"type":"tool-result","id":london_id,"name":"lookup_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]}
    ]);
    second_caller["toolChoice"] = json!({"type":"none"});
    let response2 = interactions[1]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let (result2, request2, extra2) = send(&second_caller, response2).await;
    assert_post(&request2, &expected_bodies[1]);
    assert!(!extra2);
    assert_eq!(
        result2["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert!(
        result2.get("tool_calls").is_none()
            || result2["tool_calls"]
                .as_array()
                .is_some_and(|calls| calls.is_empty())
    );
    assert_eq!(result2["text"], "The current weather in Paris is sunny with a temperature of 18°C, and in London, it is also sunny with a temperature of 18°C.");
    assert_eq!(result2["usage"]["inputTokens"], 426);
    assert_eq!(result2["usage"]["outputTokens"], 34);
    assert_eq!(result2["usage"]["totalTokens"], 460);
}

#[tokio::test(flavor = "current_thread")]
async fn gpt_oss_reasoning_and_tool_loop_uses_actual_assistant_message() {
    let fixture = fixture(GPT_OSS_LOOP);
    let expected_bodies = parse_expected_bodies(&fixture);
    let interactions = fixture["interactions"].as_array().unwrap();
    let user_text = expected_bodies[0]["messages"][0]["content"]
        .as_str()
        .unwrap();
    let tools = expected_bodies[0]["tools"].clone();
    let first_caller = json!({
        "model":model("groq", "openai/gpt-oss-20b"),
        "messages":[{"role":"user","content":user_text}],
        "tools":tools,
        "generation":{"maxTokens":1536},
        "providerOptions":{"reasoningEffort":"low","includeReasoning":true},
        "toolChoice":{"type":"required"}
    });
    let response1 = interactions[0]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let (result1, request1, extra1) = send(&first_caller, response1).await;
    assert_post(&request1, &expected_bodies[0]);
    assert!(!extra1);
    assert_eq!(
        result1["finishReason"],
        json!({"normalized":"tool-calls","raw":"tool_calls"})
    );
    assert_eq!(
        result1["tool_calls"],
        json!([
            {"id":"fc_db90d537-d954-4c54-86ed-0fe04424fbb3","name":"lookup_weather","input":{"city":"Paris"}}
        ])
    );
    let actual_id = result1["tool_calls"][0]["id"].as_str().unwrap();
    assert_eq!(result1["usage"]["inputTokens"], 169);
    assert_eq!(result1["usage"]["outputTokens"], 37);
    assert_eq!(result1["usage"]["totalTokens"], 206);
    assert_eq!(result1["usage"]["reasoningTokens"], 14);
    let assembled1 =
        opencode_rust::openai_chat::from_events(result1["events"].as_array().unwrap()).unwrap();
    assert_eq!(
        assembled1["reasoning"],
        expected_bodies[1]["messages"][1]["reasoning"]
    );
    let assistant = assembled1["message"].clone();
    let mut second_caller = first_caller.clone();
    second_caller["messages"] = json!([
        {"role":"user","content":user_text},
        assistant,
        {"role":"tool","content":[{"type":"tool-result","id":actual_id,"name":"lookup_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]}
    ]);
    second_caller["toolChoice"] = json!({"type":"none"});
    let response2 = interactions[1]["response"]["body"]
        .as_str()
        .unwrap()
        .as_bytes()
        .to_vec();
    let (result2, request2, extra2) = send(&second_caller, response2).await;
    assert_post(&request2, &expected_bodies[1]);
    assert!(!extra2);
    assert_eq!(
        result2["finishReason"],
        json!({"normalized":"stop","raw":"stop"})
    );
    assert!(
        result2.get("tool_calls").is_none()
            || result2["tool_calls"]
                .as_array()
                .is_some_and(|calls| calls.is_empty())
    );
    assert_eq!(
        result2["text"],
        "Paris is sunny with a temperature of 18°C."
    );
    assert_eq!(result2["usage"]["inputTokens"], 224);
    assert_eq!(result2["usage"]["outputTokens"], 15);
    assert_eq!(result2["usage"]["totalTokens"], 239);
    assert!(result2["usage"].get("reasoningTokens").is_none());
}
