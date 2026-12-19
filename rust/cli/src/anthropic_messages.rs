//! Native Anthropic Messages over the shared bounded HTTP/SSE transport.
use crate::openai_chat::{error, from_events, partial_input, Error, TEXT_LIMIT};
use serde_json::{json, Value};
use std::{collections::BTreeMap, ops::ControlFlow, time::Duration};

pub async fn generate(
    base_url: &str,
    api_key: Option<&str>,
    caller: &Value,
    timeout: Duration,
) -> Result<Value, Error> {
    let mut events = Vec::new();
    stream(base_url, api_key, caller, timeout, |event| {
        if event["type"] != "raw" {
            events.push(event.clone());
        }
        ControlFlow::Continue(())
    })
    .await?;
    let mut result = from_events(&events)?;
    result.as_object_mut().unwrap().remove("message");
    result.as_object_mut().unwrap().remove("reasoning");
    let calls: Vec<_> = events
        .iter()
        .filter(|event| event["type"] == "tool-call")
        .map(|event| json!({"id":event["id"],"name":event["name"],"input":event["input"]}))
        .collect();
    if !calls.is_empty() {
        result["tool_calls"] = json!(calls);
    }
    Ok(result)
}

pub async fn stream<F>(
    base_url: &str,
    api_key: Option<&str>,
    caller: &Value,
    timeout: Duration,
    on_event: F,
) -> Result<(), Error>
where
    F: FnMut(&Value) -> ControlFlow<()> + Send,
{
    let mut caller = caller.clone();
    if !caller["model"].is_object() {
        return Err(error("INVALID_REQUEST", "Missing model"));
    }
    if !matches!(
        caller["model"]["route"]["id"].as_str(),
        Some("alibaba-messages" | "zai-coding-messages" | "meta-messages")
    ) {
        caller["model"]["route"] = json!({"id":"anthropic-messages"});
    }
    crate::openai_chat::stream_mode(base_url, api_key, &caller, timeout, on_event, false).await
}

fn cache(part: &Value, budget: &mut usize) -> Option<Value> {
    let hint = part.get("cache")?;
    if *budget == 0 {
        return None;
    }
    *budget -= 1;
    let mut result = json!({"type":"ephemeral"});
    if let Some(ttl) = hint.get("ttl") {
        result["ttl"] = ttl.clone();
    }
    Some(result)
}
fn marked(mut block: Value, part: &Value, budget: &mut usize) -> Value {
    if let Some(cache) = cache(part, budget) {
        block["cache_control"] = cache;
    }
    block
}
fn parts(message: &Value) -> Result<Vec<Value>, Error> {
    if let Some(text) = message["content"].as_str() {
        return Ok(vec![json!({"type":"text","text":text})]);
    }
    message["content"]
        .as_array()
        .cloned()
        .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages content"))
}
fn media(part: &Value) -> Result<Value, Error> {
    let source = &part["media"]["source"];
    let mime = source["mediaType"]
        .as_str()
        .or_else(|| part["media"]["mediaType"].as_str())
        .unwrap_or("");
    let kind = if mime.starts_with("image/") {
        "image"
    } else if mime.starts_with("video/") {
        "video"
    } else if mime == "application/pdf" {
        "document"
    } else {
        return Err(error("INVALID_REQUEST", "Unsupported Messages media type"));
    };
    let source = match source["type"].as_str() {
        Some("base64") => json!({"type":"base64","media_type":mime,"data":source["data"]}),
        Some("url") => json!({"type":"url","url":source["url"]}),
        _ => {
            return Err(error(
                "INVALID_REQUEST",
                "Unsupported Messages media source",
            ))
        }
    };
    Ok(json!({"type":kind,"source":source}))
}
fn tool_result_content(result: &Value) -> Result<Value, Error> {
    if result["type"] != "content" {
        return Ok(json!(result["value"]
            .as_str()
            .map(str::to_owned)
            .unwrap_or_else(|| result["value"].to_string())));
    }
    let content = result["value"]
        .as_array()
        .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages tool content"))?;
    content
        .iter()
        .map(|item| {
            if item["type"] == "text" {
                let text = item["text"]
                    .as_str()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages tool text"))?;
                return Ok(json!({"type":"text","text":text}));
            }
            if item["type"] != "file" {
                return Err(error(
                    "INVALID_REQUEST",
                    "Unsupported Messages tool content",
                ));
            }
            let uri = item["uri"]
                .as_str()
                .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages tool file"))?;
            let mime = item["mime"].as_str().unwrap_or("application/octet-stream");
            let source = if let Some(data) = uri.strip_prefix("data:") {
                let (header, data) = data
                    .split_once(',')
                    .filter(|(header, _)| header.ends_with(";base64"))
                    .ok_or_else(|| {
                        error("INVALID_REQUEST", "Unsupported Messages tool data URL")
                    })?;
                let mime = item["mime"]
                    .as_str()
                    .unwrap_or_else(|| header.trim_end_matches(";base64"));
                json!({"type":"base64","mediaType":mime,"data":data})
            } else if uri.starts_with("http://") || uri.starts_with("https://") {
                json!({"type":"url","mediaType":mime,"url":uri})
            } else {
                json!({"type":"base64","mediaType":mime,"data":uri})
            };
            media(&json!({"media":{"source":source}}))
        })
        .collect::<Result<Vec<_>, _>>()
        .map(Value::Array)
}

fn scrub(id: &Value) -> String {
    id.as_str()
        .unwrap_or("")
        .chars()
        .map(|c| {
            if c.is_ascii_alphanumeric() || matches!(c, '_' | '-') {
                c
            } else {
                '_'
            }
        })
        .collect()
}
fn append_user(messages: &mut Vec<Value>, content: Vec<Value>) {
    if let Some(last) = messages
        .last_mut()
        .filter(|message| message["role"] == "user")
    {
        last["content"].as_array_mut().unwrap().extend(content);
    } else {
        messages.push(json!({"role":"user","content":content}));
    }
}

pub(crate) fn request(caller: &Value) -> Result<Value, Error> {
    let mut caller = caller.clone();
    let alibaba = caller["model"]["route"]["id"] == "alibaba-messages";
    let zai = caller["model"]["route"]["id"] == "zai-coding-messages";
    let meta = caller["model"]["route"]["id"] == "meta-messages";
    let namespace = if alibaba {
        "alibaba"
    } else if zai {
        "zai"
    } else if meta {
        "meta"
    } else {
        "anthropic"
    };
    crate::openai_chat::merge_model_options(&mut caller)?;
    // The marker placement policy is shared; Messages lowers the root system
    // separately rather than treating it as a conversation update.
    let original_model = caller["model"].clone();
    let root_system = caller.get("system").is_some_and(|system| {
        system.is_array() || system.as_str().is_some_and(|text| !text.is_empty())
    });
    if !caller["model"]["compatibility"].is_object() {
        caller["model"]["compatibility"] = json!({});
    }
    caller["model"]["compatibility"]["cacheFormat"] = json!("anthropic");
    crate::openai_chat::router_policy(&mut caller);
    caller["model"] = original_model;
    if root_system {
        if let Some(messages) = caller.get_mut("messages").and_then(Value::as_array_mut) {
            if messages
                .first()
                .is_some_and(|message| message["role"] == "system")
            {
                let system = messages.remove(0)["content"].clone();
                caller["system"] = system;
            }
        }
    }
    let model = caller["model"]["id"]
        .as_str()
        .ok_or_else(|| error("INVALID_REQUEST", "Missing model"))?;
    let mut budget = 4;
    let mut tools = Vec::new();
    if let Some(input) = caller.get("tools") {
        for tool in input
            .as_array()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages tools"))?
        {
            let function = tool.get("function").unwrap_or(tool);
            let mut value = json!({"name":function["name"],"input_schema":function.get("parameters").or_else(|| function.get("inputSchema")).cloned().unwrap_or(json!({"type":"object"}))});
            if let Some(description) = function.get("description") {
                value["description"] = description.clone();
            }
            let value = marked(value, tool, &mut budget);
            tools.push(if meta && tool.get("native").is_some() {
                meta_search_tool(&tool["native"])?
            } else {
                value
            });
        }
    }
    let mut system = Vec::new();
    if let Some(input) = caller.get("system") {
        let values = if let Some(text) = input.as_str() {
            vec![json!({"type":"text","text":text})]
        } else {
            input
                .as_array()
                .cloned()
                .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages system"))?
        };
        for part in values {
            if part["text"]
                .as_str()
                .is_some_and(|text| !text.trim().is_empty())
            {
                system.push(marked(
                    json!({"type":"text","text":part["text"]}),
                    &part,
                    &mut budget,
                ));
            }
        }
    }
    let input = match caller.get("messages") {
        Some(value) => value
            .as_array()
            .cloned()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages messages"))?,
        None => vec![
            json!({"role":"user","content":caller["prompt"].as_str().ok_or_else(|| error("INVALID_REQUEST", "Missing prompt"))?}),
        ],
    };
    let mut messages: Vec<Value> = Vec::new();
    for message in input {
        let role = message["role"]
            .as_str()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages role"))?;
        let mut content = Vec::new();
        for part in parts(&message)? {
            let block = match (role, part["type"].as_str()) {
                ("system", Some("text")) => {
                    let text = part["text"]
                        .as_str()
                        .ok_or_else(|| error("INVALID_REQUEST", "Invalid Messages text"))?;
                    json!({"type":"text","text":format!("<system-update>\n{}\n</system-update>", text.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;"))})
                }
                ("user" | "assistant", Some("text")) => {
                    if part["text"]
                        .as_str()
                        .is_none_or(|text| text.trim().is_empty())
                    {
                        continue;
                    }
                    json!({"type":"text","text":part["text"]})
                }
                ("user", Some("media")) => media(&part)?,
                ("assistant", Some("tool-call")) => {
                    json!({"type":if part["providerExecuted"] == true { "server_tool_use" } else { "tool_use" },"id":scrub(&part["id"]),"name":part["name"],"input":part["input"]})
                }
                ("assistant", Some("reasoning")) => {
                    if let Some(signature) = part["encrypted"]
                        .as_str()
                        .or_else(|| part["providerMetadata"][namespace]["signature"].as_str())
                        .filter(|s| !s.trim().is_empty())
                    {
                        json!({"type":"thinking","thinking":part["text"],"signature":signature})
                    } else if let Some(data) =
                        part["providerMetadata"][namespace]["redactedData"].as_str()
                    {
                        json!({"type":"redacted_thinking","data":data})
                    } else if ((alibaba || zai)
                        && caller["model"]["compatibility"]["requireSignature"] != true)
                        || caller["model"]["compatibility"]["requireSignature"] == false
                    {
                        if part["text"]
                            .as_str()
                            .is_none_or(|text| text.trim().is_empty())
                        {
                            continue;
                        }
                        json!({"type":"thinking","thinking":part["text"],"signature":""})
                    } else {
                        continue;
                    }
                }
                ("tool", Some("tool-result")) => {
                    let result = &part["result"];
                    let value = tool_result_content(result)?;
                    let mut block = json!({"type":"tool_result","tool_use_id":scrub(&part["id"]),"content":value});
                    if result["type"] == "error" {
                        block["is_error"] = json!(true);
                    }
                    block
                }
                _ => return Err(error("INVALID_REQUEST", "Unsupported Messages content")),
            };
            if matches!(
                block["type"].as_str(),
                Some("thinking" | "redacted_thinking" | "tool_use" | "server_tool_use")
            ) {
                content.push(block);
            } else {
                content.push(marked(block, &part, &mut budget));
            }
        }
        if content.is_empty() {
            continue;
        }
        if role == "system" {
            append_user(&mut messages, content);
        } else if role == "tool" {
            if messages.last().is_some_and(|m| {
                m["role"] == "user"
                    && m["content"]
                        .as_array()
                        .unwrap()
                        .iter()
                        .all(|p| p["type"] == "tool_result")
            }) {
                append_user(&mut messages, content);
            } else {
                messages.push(json!({"role":"user","content":content}));
            }
        } else {
            messages.push(json!({"role":role,"content":content}));
        }
    }
    if meta {
        for message in messages
            .iter_mut()
            .filter(|message| message["role"] == "user")
        {
            let mut videos = Vec::new();
            let content = message["content"].as_array_mut().unwrap();
            for block in content
                .iter_mut()
                .filter(|block| block["type"] == "tool_result")
            {
                if let Some(items) = block.get_mut("content").and_then(Value::as_array_mut) {
                    items.retain(|item| {
                        if item["type"] == "video" {
                            videos.push(item.clone());
                            return false;
                        }
                        true
                    });
                }
            }
            content.extend(videos);
        }
    }
    let mut body = json!({"model":model,"messages":messages,"stream":true,"max_tokens":caller["generation"].get("maxTokens").cloned().unwrap_or(json!(32000))});
    if !system.is_empty() {
        body["system"] = json!(system);
    }
    if !tools.is_empty() {
        body["tools"] = json!(tools);
    }
    for (source, target) in [
        ("temperature", "temperature"),
        ("topP", "top_p"),
        ("topK", "top_k"),
        ("stop", "stop_sequences"),
    ] {
        if let Some(value) = caller["generation"].get(source) {
            body[target] = value.clone();
        }
    }
    if let Some(choice) = caller.get("toolChoice") {
        body["tool_choice"] = match choice.as_str() {
            Some("required") => json!({"type":"any"}),
            Some("auto" | "none") => json!({"type":choice}),
            Some(name) => json!({"type":"tool","name":name}),
            None => choice.clone(),
        };
    }
    if let Some(options) = caller.get("providerOptions").and_then(Value::as_object) {
        for key in [
            "metadata",
            "service_tier",
            "output_config",
            "context_management",
            "container",
            "stop_sequences",
        ] {
            if let Some(value) = options.get(key) {
                body[key] = value.clone();
            }
        }
    }
    if let Some(input) = caller["providerOptions"].get("thinking") {
        body["thinking"] = if alibaba {
            alibaba_thinking(input, &body["max_tokens"])?
        } else if zai {
            let kind = input["type"].as_str().ok_or_else(|| {
                error("INVALID_REQUEST", "Invalid Z.AI Messages thinking options")
            })?;
            json!({"type":kind})
        } else {
            thinking_options(input, &body["max_tokens"])?
        };
    }
    if meta && caller["providerOptions"].get("thinking").is_none() {
        body["thinking"] = json!({"type":"adaptive","display":"omitted"});
    }
    if alibaba || zai || meta {
        if let Some(effort) = caller["providerOptions"].get("effort") {
            if !effort.is_string() {
                return Err(error(
                    "INVALID_REQUEST",
                    if alibaba {
                        "Invalid Alibaba Messages effort"
                    } else if zai {
                        "Invalid Z.AI Messages effort"
                    } else {
                        "Invalid Meta Messages effort"
                    },
                ));
            }
            if !body["output_config"].is_object() {
                body["output_config"] = json!({});
            }
            body["output_config"]["effort"] = effort.clone();
        }
        if body.get("output_config").is_none() {
            if let Some(config) = caller["providerOptions"].get("outputConfig") {
                body["output_config"] = config.clone();
            }
        }
    }
    if let Some(extra) = caller["http"]["body"].as_object() {
        body.as_object_mut().unwrap().extend(extra.clone());
    }
    let mut encoded = json!({"model":{"id":model,"compatibility":{"supportsUsageInStreaming":false}},"prompt":"","http":{"body":body}});
    for key in ["headers", "includeRaw"] {
        if let Some(value) = caller.get(key) {
            encoded[key] = value.clone();
        }
    }
    if let Some(query) = caller["http"].get("query") {
        encoded["http"]["query"] = query.clone();
    }
    Ok(encoded)
}

fn meta_search_tool(native: &Value) -> Result<Value, Error> {
    let invalid = || error("INVALID_REQUEST", "Invalid Meta Messages native tool");
    let search = &native["meta"];
    if search["type"] != "web_search" {
        return Err(invalid());
    }
    if let Some(size) = search.get("search_context_size") {
        if !size.is_string() {
            return Err(invalid());
        }
        return Err(error(
            "INVALID_REQUEST",
            "Meta Messages does not support searchContextSize",
        ));
    }
    let mut tool = json!({"type":"web_search","name":"web_search"});
    if let Some(location) = search.get("user_location") {
        if location["type"] != "approximate" {
            return Err(invalid());
        }
        let mut mapped = json!({"type":"approximate"});
        for key in ["city", "region", "country", "timezone"] {
            if let Some(value) = location.get(key) {
                if !value.is_string() {
                    return Err(invalid());
                }
                mapped[key] = value.clone();
            }
        }
        tool["user_location"] = mapped;
    }
    Ok(tool)
}

fn alibaba_thinking(input: &Value, max_tokens: &Value) -> Result<Value, Error> {
    let invalid = || {
        error(
            "INVALID_REQUEST",
            "Invalid Alibaba Messages thinking options",
        )
    };
    let kind = input["type"].as_str().ok_or_else(invalid)?;
    let mut thinking = json!({"type":kind});
    for key in ["budgetTokens", "budget_tokens"] {
        if input
            .get(key)
            .is_some_and(|budget| budget.as_i64().is_none())
        {
            return Err(invalid());
        }
    }
    if let Some(budget) = input
        .get("budgetTokens")
        .or_else(|| input.get("budget_tokens"))
    {
        let amount = budget.as_i64().ok_or_else(invalid)?;
        let max = max_tokens.as_f64().ok_or_else(invalid)?;
        thinking["budget_tokens"] = if amount as f64 > max / 2.0 {
            json!((max / 2.0).floor().max(1.0) as u64)
        } else {
            budget.clone()
        };
    }
    Ok(thinking)
}

fn thinking_options(input: &Value, max_tokens: &Value) -> Result<Value, Error> {
    let invalid = || {
        error(
            "INVALID_REQUEST",
            "Invalid Anthropic Messages thinking options",
        )
    };
    let kind = input["type"].as_str().ok_or_else(invalid)?;
    if !matches!(kind, "enabled" | "adaptive" | "disabled" | "between_tools") {
        return Err(invalid());
    }
    let mut thinking = json!({"type":kind});
    if matches!(kind, "disabled" | "between_tools") {
        return Ok(thinking);
    }
    if kind == "enabled" {
        let budget = input
            .get("budgetTokens")
            .or_else(|| input.get("budget_tokens"))
            .ok_or_else(invalid)?;
        let amount = budget
            .as_f64()
            .filter(|budget| budget.is_finite())
            .ok_or_else(invalid)?;
        let max = max_tokens.as_f64().ok_or_else(invalid)?;
        thinking["budget_tokens"] = if amount > max / 2.0 {
            json!((max / 2.0).floor().max(1024.0) as u64)
        } else {
            budget.clone()
        };
    }
    if let Some(display) = input.get("display") {
        if !display.is_string() {
            return Err(invalid());
        }
        thinking["display"] = display.clone();
    }
    if let Some(binding) = input.get("block_binding") {
        let binding = binding.as_object().ok_or_else(invalid)?;
        let mut mapped = json!({});
        if let Some(behavior) = binding.get("prefix_mismatch_behavior") {
            if !behavior.is_string() {
                return Err(invalid());
            }
            mapped["prefix_mismatch_behavior"] = behavior.clone();
        }
        thinking["block_binding"] = mapped;
    }
    Ok(thinking)
}

#[derive(Default)]
struct Block {
    kind: String,
    id: String,
    name: String,
    text: String,
    arguments: String,
    metadata: Option<Value>,
    provider: bool,
}
#[derive(Default)]
pub(crate) struct Parser {
    pub(crate) events: Vec<Value>,
    blocks: BTreeMap<u64, Block>,
    raw_usage: serde_json::Map<String, Value>,
    usage_values: serde_json::Map<String, Value>,
    usage_seen: bool,
    namespace: &'static str,
    reason: Option<Value>,
    finish_metadata: Option<Value>,
    raw: bool,
    started: bool,
    stopped: bool,
    text_bytes: usize,
}
impl Parser {
    pub(crate) fn new(raw: bool, namespace: &'static str) -> Self {
        Self {
            raw,
            namespace,
            ..Self::default()
        }
    }
    fn start(&mut self) {
        if !self.started {
            self.events.push(json!({"type":"step-start","index":0}));
            self.started = true;
        }
    }
    fn text(&mut self, index: u64, text: &str) -> Result<(), Error> {
        let Some(block) = self.blocks.get_mut(&index) else {
            return Ok(());
        };
        if !matches!(block.kind.as_str(), "text" | "thinking") || text.is_empty() {
            return Ok(());
        }
        if text.len() > TEXT_LIMIT.saturating_sub(self.text_bytes) {
            return Err(error("LIMIT_EXCEEDED", "Provider text exceeds the limit"));
        }
        self.text_bytes += text.len();
        block.text.push_str(text);
        self.events.push(json!({"type":if block.kind == "text" { "text-delta" } else { "reasoning-delta" },"id":block.id,"text":text}));
        Ok(())
    }
    fn close(&mut self, index: u64) -> Result<(), Error> {
        let Some(block) = self.blocks.remove(&index) else {
            return Ok(());
        };
        if matches!(block.kind.as_str(), "tool_use" | "server_tool_use") {
            let input: Value = if block.arguments.is_empty() {
                json!({})
            } else {
                serde_json::from_str(&block.arguments)
                    .map_err(|_| error("PROVIDER_PROTOCOL", "Invalid Messages tool arguments"))?
            };
            let mut end = json!({"type":"tool-input-end","id":block.id,"name":block.name});
            let mut call =
                json!({"type":"tool-call","id":block.id,"name":block.name,"input":input});
            if block.provider {
                end["providerExecuted"] = json!(true);
                call["providerExecuted"] = json!(true);
            }
            self.events.extend([end, call]);
        } else if matches!(
            block.kind.as_str(),
            "text" | "thinking" | "redacted_thinking"
        ) {
            let mut event = json!({"type":if block.kind == "text" { "text-end" } else { "reasoning-end" },"id":block.id});
            if let Some(metadata) = block.metadata {
                event["providerMetadata"] = json!({self.namespace:metadata});
            }
            self.events.push(event);
        }
        Ok(())
    }
    fn merge_usage(&mut self, raw: &Value, frame: Option<&Value>) {
        let Some(object) = raw.as_object() else {
            return;
        };
        self.usage_seen = true;
        merge_usage_metadata(&mut self.raw_usage, object);
        let iterations = raw["iterations"]
            .as_array()
            .filter(|iterations| !iterations.is_empty());
        let rows: Vec<_> = iterations
            .map(|iterations| iterations.iter().collect())
            .unwrap_or_else(|| vec![raw]);
        let sum = |field: &str, nested: Option<&str>| {
            rows.iter()
                .filter_map(|row| {
                    let value = nested.map_or(&row[field], |nested| &row[field][nested]);
                    value.as_u64()
                })
                .fold(None, |sum: Option<u64>, value| {
                    Some(sum.unwrap_or(0).saturating_add(value))
                })
        };
        for (key, value) in [
            ("nonCachedInputTokens", sum("input_tokens", None)),
            ("cacheReadInputTokens", sum("cache_read_input_tokens", None)),
            (
                "cacheWriteInputTokens",
                sum("cache_creation_input_tokens", None),
            ),
            ("outputTokens", sum("output_tokens", None)),
            (
                "reasoningTokens",
                sum("output_tokens_details", Some("thinking_tokens")),
            ),
        ] {
            if let Some(value) = value {
                self.usage_values.insert(key.into(), json!(value));
            }
        }
        if let Some(last) = iterations
            .and_then(|iterations| iterations.last())
            .filter(|last| last["type"] == "message")
        {
            let context = [
                "input_tokens",
                "cache_read_input_tokens",
                "cache_creation_input_tokens",
            ]
            .into_iter()
            .filter_map(|key| last[key].as_u64())
            .fold(None, |sum: Option<u64>, value| {
                Some(sum.unwrap_or(0).saturating_add(value))
            });
            if let Some(context) = context {
                self.usage_values
                    .insert("contextTokens".into(), json!(context));
            }
        }
        let input = [
            "nonCachedInputTokens",
            "cacheReadInputTokens",
            "cacheWriteInputTokens",
        ]
        .into_iter()
        .filter_map(|key| self.usage_values.get(key).and_then(Value::as_u64))
        .fold(None, |sum: Option<u64>, value| {
            Some(sum.unwrap_or(0).saturating_add(value))
        });
        if let Some(input) = input {
            self.usage_values.insert("inputTokens".into(), json!(input));
        }
        let output = self
            .usage_values
            .get("outputTokens")
            .and_then(Value::as_u64);
        if input.is_some() || output.is_some() {
            self.usage_values.insert(
                "totalTokens".into(),
                json!(input.unwrap_or(0).saturating_add(output.unwrap_or(0))),
            );
        }
        let cost = raw
            .get("cost")
            .filter(|value| {
                value
                    .as_f64()
                    .is_some_and(|value| value.is_finite() && value >= 0.0)
            })
            .cloned()
            .or_else(|| {
                frame
                    .and_then(|frame| frame["copilot_usage"]["total_nano_aiu"].as_f64())
                    .filter(|value| value.is_finite() && *value >= 0.0)
                    .map(|value| json!(value / 100_000_000_000.0))
            });
        if let Some(cost) = cost {
            self.usage_values.insert("cost".into(), cost);
        }
    }
    fn usage(&self) -> Option<Value> {
        if !self.usage_seen {
            return None;
        }
        let mut usage = self.usage_values.clone();
        usage.insert(
            "providerMetadata".into(),
            json!({self.namespace:self.raw_usage}),
        );
        Some(Value::Object(usage))
    }
    pub(crate) fn frame(&mut self, data: &[u8]) -> Result<bool, Error> {
        if data.is_empty() {
            return Ok(false);
        }
        let frame: Value = serde_json::from_slice(data).map_err(|_| {
            error(
                "PROVIDER_PROTOCOL",
                "Invalid Anthropic Messages stream event",
            )
        })?;
        if self.raw {
            self.events.push(json!({"type":"raw","data":frame}));
        }
        if frame["type"] == "error" || frame.get("error").is_some_and(|error| !error.is_null()) {
            let kind = frame["error"]["type"].as_str().unwrap_or("");
            let message = frame["error"]["message"].as_str().unwrap_or("");
            let text = if !kind.is_empty() && !message.is_empty() {
                format!("{kind}: {message}")
            } else {
                format!("{kind}{message}")
            };
            let mut diagnostic = if frame["error"].is_object() {
                frame.clone()
            } else {
                json!({"error":{}})
            };
            diagnostic["error"]["message"] = json!(if text.is_empty() {
                "Anthropic Messages stream error"
            } else {
                &text
            });
            let status = match kind {
                "overloaded_error" | "api_error" => Some(503),
                "rate_limit_error" => Some(429),
                "authentication_error" => Some(401),
                "permission_error" => Some(403),
                "invalid_request_error" => Some(400),
                _ => None,
            };
            let mut failure =
                crate::openai_chat::classify_failure(status, &diagnostic.to_string(), None, None);
            failure.status = Some(200);
            return Err(failure);
        }
        if self.stopped {
            return Ok(false);
        }
        match frame["type"].as_str() {
            Some("message_start") => {
                self.merge_usage(&frame["message"]["usage"], None);
            }
            Some("message_delta") => {
                self.merge_usage(&frame["usage"], Some(&frame));
                if let Some(raw) = frame["delta"]["stop_reason"].as_str() {
                    let normalized = match raw {
                        "end_turn" | "stop_sequence" | "pause_turn" => "stop",
                        "max_tokens" | "model_context_window_exceeded" => "length",
                        "tool_use" => "tool-calls",
                        "refusal" => "content-filter",
                        _ => "unknown",
                    };
                    let mut reason = json!({"normalized":normalized,"raw":raw});
                    for key in ["category", "explanation"] {
                        if let Some(value) = frame["delta"]["stop_details"][key]
                            .as_str()
                            .filter(|value| !value.is_empty())
                        {
                            reason[key] = json!(value);
                        }
                    }
                    self.reason = Some(reason);
                }
                if let Some(sequence) = frame["delta"]["stop_sequence"].as_str() {
                    self.finish_metadata = Some(json!({self.namespace:{"stopSequence":sequence}}));
                }
            }
            Some("content_block_start") => {
                let index = frame["index"].as_u64().unwrap_or(0);
                let source = &frame["content_block"];
                let kind = source["type"].as_str().unwrap_or("");
                if let Some(name) = match kind {
                    "web_search_tool_result" => Some("web_search"),
                    "code_execution_tool_result" => Some("code_execution"),
                    "web_fetch_tool_result" => Some("web_fetch"),
                    _ => None,
                } {
                    self.start();
                    self.events.push(json!({"type":"tool-result","id":source["tool_use_id"],"name":name,"result":{"type":if source["content"]["type"].as_str().is_some_and(|kind| kind.ends_with("_tool_result_error")) { "error" } else { "json" },"value":source["content"]},"providerExecuted":true,"providerMetadata":{self.namespace:{"blockType":kind,"result":source["content"]}}}));
                } else if matches!(kind, "tool_use" | "server_tool_use") {
                    let Some(id) = source["id"].as_str().filter(|id| !id.is_empty()) else {
                        return Ok(false);
                    };
                    let name = source["name"].as_str().unwrap_or("");
                    let provider = kind == "server_tool_use";
                    let input = source
                        .get("input")
                        .filter(|input| input.as_object().is_none_or(|input| !input.is_empty()))
                        .map(Value::to_string)
                        .unwrap_or_default();
                    self.start();
                    let mut event = json!({"type":"tool-input-start","id":id,"name":name});
                    if provider {
                        event["providerExecuted"] = json!(true);
                    }
                    self.events.push(event);
                    self.blocks.insert(
                        index,
                        Block {
                            kind: kind.into(),
                            id: id.into(),
                            name: name.into(),
                            arguments: input,
                            provider,
                            ..Block::default()
                        },
                    );
                } else if matches!(kind, "text" | "thinking" | "redacted_thinking") {
                    self.start();
                    let id = format!(
                        "{}-{index}",
                        if kind == "text" { "text" } else { "reasoning" }
                    );
                    let mut block = Block {
                        kind: kind.into(),
                        id: id.clone(),
                        ..Block::default()
                    };
                    let mut event = json!({"type":if kind == "text" { "text-start" } else { "reasoning-start" },"id":id});
                    if let Some(signature) = source.get("signature") {
                        block.metadata = Some(json!({"signature":signature}));
                    }
                    if kind == "redacted_thinking" {
                        block.metadata = Some(json!({"redactedData":source["data"]}));
                    }
                    if let Some(metadata) = &block.metadata {
                        event["providerMetadata"] = json!({self.namespace:metadata});
                    }
                    self.events.push(event);
                    self.blocks.insert(index, block);
                    if let Some(text) =
                        source[if kind == "text" { "text" } else { "thinking" }].as_str()
                    {
                        self.text(index, text)?;
                    }
                }
            }
            Some("content_block_delta") => {
                let index = frame["index"].as_u64().unwrap_or(0);
                let delta = &frame["delta"];
                match delta["type"].as_str() {
                    Some("text_delta" | "thinking_delta") => {
                        let key = if delta["type"] == "text_delta" {
                            "text"
                        } else {
                            "thinking"
                        };
                        if let Some(text) = delta[key].as_str() {
                            self.text(index, text)?;
                        }
                    }
                    Some("signature_delta") => {
                        if let Some(block) = self
                            .blocks
                            .get_mut(&index)
                            .filter(|block| block.kind == "thinking")
                        {
                            if let Some(signature) = delta["signature"].as_str() {
                                block.metadata = Some(json!({"signature":signature}));
                            }
                        }
                    }
                    Some("input_json_delta") => {
                        if let Some(block) = self.blocks.get_mut(&index).filter(|block| {
                            matches!(block.kind.as_str(), "tool_use" | "server_tool_use")
                        }) {
                            if let Some(text) = delta["partial_json"]
                                .as_str()
                                .filter(|text| !text.is_empty())
                            {
                                block.arguments.push_str(text);
                                let mut event = json!({"type":"tool-input-delta","id":block.id,"name":block.name,"text":text,"input":partial_input(&block.arguments)});
                                if block.provider {
                                    event["providerExecuted"] = json!(true);
                                }
                                self.events.push(event);
                            }
                        }
                    }
                    _ => {}
                }
            }
            Some("content_block_stop") => {
                self.close(frame["index"].as_u64().unwrap_or(0))?;
            }
            Some("message_stop") => {
                let indices: Vec<_> = self.blocks.keys().copied().collect();
                for index in indices {
                    self.close(index)?;
                }
                self.start();
                let reason = self
                    .reason
                    .clone()
                    .unwrap_or(json!({"normalized":"unknown"}));
                let mut step = json!({"type":"step-finish","index":0,"reason":reason});
                let mut finish = json!({"type":"finish","reason":reason});
                if let Some(usage) = self.usage() {
                    step["usage"] = usage.clone();
                    finish["usage"] = usage;
                }
                if let Some(metadata) = &self.finish_metadata {
                    step["providerMetadata"] = metadata.clone();
                    finish["providerMetadata"] = metadata.clone();
                }
                self.events.extend([step, finish]);
                self.stopped = true;
            }
            _ => {}
        }
        Ok(false)
    }
    pub(crate) fn finish(self) -> Result<Vec<Value>, Error> {
        if !self.stopped {
            let mut failure = error(
                "PROVIDER_PROTOCOL",
                "The provider response ended unexpectedly.",
            );
            failure.classification = Some("incomplete-stream".into());
            return Err(failure);
        }
        Ok(self.events)
    }
}

// Raw provider state is right-biased, including null; normalized values above
// merge only known counts. Object metadata is recursive, while arrays remain
// indivisible provider facts.
fn merge_usage_metadata(
    target: &mut serde_json::Map<String, Value>,
    source: &serde_json::Map<String, Value>,
) {
    for (key, value) in source {
        if let (Some(target), Some(source)) = (
            target.get_mut(key).and_then(Value::as_object_mut),
            value.as_object(),
        ) {
            merge_usage_metadata(target, source);
        } else {
            target.insert(key.clone(), value.clone());
        }
    }
}
