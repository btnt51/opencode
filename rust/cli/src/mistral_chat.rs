//! Mistral Chat protocol with the shared bounded HTTP/SSE transport.
use crate::openai_chat::{error, from_events, Error};
use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    ops::ControlFlow,
    time::Duration,
};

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
    crate::openai_chat::stream_mode(base_url, api_key, caller, timeout, on_event, true).await
}
#[derive(Default)]
struct IDs {
    used: BTreeSet<String>,
    saved: BTreeMap<String, String>,
}
impl IDs {
    fn valid(id: &str) -> bool {
        id.len() == 9 && id.bytes().all(|byte| byte.is_ascii_alphanumeric())
    }
    fn hash(id: &str) -> String {
        fn base36(mut value: u32) -> String {
            let mut out = Vec::new();
            loop {
                out.push(b"0123456789abcdefghijklmnopqrstuvwxyz"[(value % 36) as usize] as char);
                value /= 36;
                if value == 0 {
                    break;
                }
            }
            out.iter().rev().collect()
        }
        let hash = |seed| {
            let mut value: u32 = seed;
            for character in id.chars() {
                let code = character as u32;
                let code = if code > 0xffff {
                    0xd800 + ((code - 0x10000) >> 10)
                } else {
                    code
                };
                value = (value ^ code).wrapping_mul(16777619);
            }
            format!("{:0>7}", base36(value))
        };
        let value = format!("{}{}", hash(2166136261), hash(2246822519));
        value[value.len() - 9..].to_owned()
    }
    fn get(&mut self, id: &str) -> String {
        if Self::valid(id) {
            self.used.insert(id.into());
            return id.into();
        }
        if let Some(id) = self.saved.get(id) {
            return id.clone();
        }
        let mut candidate = Self::hash(id);
        let mut attempt = 0;
        while self.used.contains(&candidate) {
            attempt += 1;
            candidate = Self::hash(&format!("{id}:{attempt}"));
        }
        self.used.insert(candidate.clone());
        self.saved.insert(id.into(), candidate.clone());
        candidate
    }
}
fn media(source: &Value) -> Result<Value, Error> {
    let mime = source["mediaType"].as_str().unwrap_or("");
    let kind = if mime.starts_with("image/") {
        "image_url"
    } else if mime == "application/pdf" {
        "document_url"
    } else {
        return Err(error(
            "INVALID_REQUEST",
            "Mistral Chat does not support this media type",
        ));
    };
    let url = if source["type"] == "base64" {
        format!(
            "data:{mime};base64,{}",
            source["data"]
                .as_str()
                .ok_or_else(|| error("INVALID_REQUEST", "Invalid media data"))?
        )
    } else {
        source["url"]
            .as_str()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid media URL"))?
            .to_owned()
    };
    Ok(json!({"type":kind,kind:url}))
}
fn file_media(item: &Value) -> Result<Value, Error> {
    let uri = item["uri"]
        .as_str()
        .ok_or_else(|| error("INVALID_REQUEST", "Invalid tool file URI"))?;
    let inline = uri
        .strip_prefix("data:")
        .and_then(|value| value.split_once(','))
        .filter(|(metadata, _)| metadata.ends_with(";base64"));
    let source = if let Some((_, data)) = inline {
        json!({"type":"base64","data":data,"mediaType":item["mime"]})
    } else if uri.contains("://") || uri.starts_with("data:") {
        json!({"type":"url","url":uri,"mediaType":item["mime"]})
    } else {
        json!({"type":"base64","data":uri,"mediaType":item["mime"]})
    };
    media(&source)
}
fn native_thinking(value: &Value) -> bool {
    value["type"] == "thinking"
        && value["thinking"].as_array().is_some_and(|units| {
            units.iter().all(|unit| {
                unit.is_object()
                    && unit.get("text").is_none_or(Value::is_string)
                    && unit.get("type").is_none_or(Value::is_string)
            })
        })
}
fn text_parts(parts: &[Value]) -> String {
    parts
        .iter()
        .filter(|part| part["type"] == "text")
        .filter_map(|part| part["text"].as_str())
        .collect()
}
pub(crate) fn request(caller: &Value) -> Result<Value, Error> {
    let mut caller = caller.clone();
    crate::openai_chat::merge_model_options(&mut caller)?;
    let input = caller["messages"]
        .as_array()
        .cloned()
        .unwrap_or_else(|| vec![json!({"role":"user","content":caller["prompt"]})]);
    let mut ids = IDs::default();
    for message in &input {
        for part in message["content"].as_array().into_iter().flatten() {
            if matches!(part["type"].as_str(), Some("tool-call" | "tool-result")) {
                if let Some(id) = part["id"].as_str().filter(|id| IDs::valid(id)) {
                    ids.used.insert(id.into());
                }
            }
        }
    }
    let mut messages = Vec::new();
    if let Some(system) = caller["system"]
        .as_str()
        .filter(|system| !system.is_empty())
    {
        messages.push(json!({"role":"system","content":system}));
    }
    if let Some(system) = caller["system"]
        .as_array()
        .filter(|parts| !parts.is_empty())
    {
        let content = if system.len() == 1 {
            system[0]["text"].clone()
        } else {
            json!(system
                .iter()
                .map(|part| json!({"type":"text","text":part["text"]}))
                .collect::<Vec<_>>())
        };
        messages.push(json!({"role":"system","content":content}));
    }
    for message in input {
        let role = message["role"]
            .as_str()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Mistral message"))?;
        if role == "system" {
            let text = message["content"]
                .as_str()
                .map(str::to_owned)
                .unwrap_or_else(|| {
                    message["content"]
                        .as_array()
                        .map(|parts| {
                            parts
                                .iter()
                                .filter_map(|part| part["text"].as_str())
                                .collect::<Vec<_>>()
                                .join("\n")
                        })
                        .unwrap_or_default()
                });
            messages.push(json!({"role":"user","content":format!("<system-update>\n{}\n</system-update>",text.replace('&',"&amp;").replace('<',"&lt;").replace('>',"&gt;"))}));
            continue;
        }
        let Some(parts) = message["content"].as_array() else {
            if role == "assistant"
                && message.get("tool_calls").is_none()
                && message["content"]
                    .as_str()
                    .is_some_and(|text| text.trim().is_empty())
            {
                continue;
            }
            messages.push(message.clone());
            continue;
        };
        if role == "user" {
            let mut content = Vec::new();
            for part in parts {
                if part["type"] == "text" {
                    content.push(json!({"type":"text","text":part["text"]}));
                }
                if part["type"] == "media" {
                    content.push(media(&part["media"]["source"])?);
                }
            }
            let content = if content.iter().all(|part| part["type"] == "text") {
                json!(text_parts(&content))
            } else {
                json!(content)
            };
            messages.push(json!({"role":"user","content":content}));
            continue;
        }
        if role == "assistant" {
            let structured = parts.iter().any(|part| {
                part["type"] == "reasoning"
                    && native_thinking(&part["providerMetadata"]["mistral"]["thinking"])
            });
            let mut content = Vec::new();
            let mut calls = Vec::new();
            for part in parts {
                match part["type"].as_str() {
                    Some("text")=>content.push(json!({"type":"text","text":part["text"]})),
                    Some("reasoning")=>{let thinking=&part["providerMetadata"]["mistral"]["thinking"];if structured&&native_thinking(thinking){content.push(thinking.clone());}},
                    Some("tool-call")=>calls.push(json!({"id":ids.get(part["id"].as_str().ok_or_else(||error("INVALID_REQUEST","Invalid tool ID"))?),"type":"function","function":{"name":part["name"],"arguments":part["input"].to_string()}})),
                    _=>return Err(error("INVALID_REQUEST","Unsupported Mistral assistant content")),
                }
            }
            if calls.is_empty() && !structured && text_parts(&content).trim().is_empty() {
                continue;
            }
            let mut out = json!({"role":"assistant","content":if structured{json!(content)}else{json!(text_parts(&content))}});
            if !calls.is_empty() {
                out["tool_calls"] = json!(calls);
            }
            messages.push(out);
            continue;
        }
        if role == "tool" {
            for part in parts {
                let result = &part["result"];
                let mut content = Vec::new();
                if result["type"] == "content" {
                    for item in result["value"].as_array().into_iter().flatten() {
                        if item["type"] == "text" {
                            content.push(json!({"type":"text","text":item["text"]}));
                        } else if item["type"] == "file" {
                            content.push(file_media(item)?);
                        }
                    }
                } else {
                    content.push(json!({"type":"text","text":result["value"].as_str().map(str::to_owned).unwrap_or_else(||result["value"].to_string())}));
                }
                let content = if content.iter().all(|part| part["type"] == "text") {
                    json!(text_parts(&content))
                } else {
                    json!(content)
                };
                messages.push(json!({"role":"tool","tool_call_id":ids.get(part["id"].as_str().ok_or_else(||error("INVALID_REQUEST","Invalid tool ID"))?),"name":part["name"],"content":content}));
            }
        }
    }
    if let Some(last) = messages
        .last_mut()
        .filter(|last| last["role"] == "assistant" && last.get("tool_calls").is_none())
    {
        last["prefix"] = json!(true);
    }
    let mut body = json!({"model":caller["model"]["id"],"messages":messages,"stream":true});
    for (source, target) in [
        ("maxTokens", "max_tokens"),
        ("seed", "random_seed"),
        ("temperature", "temperature"),
        ("topP", "top_p"),
        ("frequencyPenalty", "frequency_penalty"),
        ("presencePenalty", "presence_penalty"),
        ("stop", "stop"),
    ] {
        if let Some(value) = caller["generation"].get(source) {
            body[target] = value.clone();
        }
    }
    if let Some(tools) = caller["tools"].as_array().filter(|tools| !tools.is_empty()) {
        let mut tools = tools.clone();
        for tool in &mut tools {
            tool["function"]["strict"] = json!(false);
            if tool["function"]["parameters"]
                .as_object()
                .is_some_and(|parameters| parameters.is_empty())
            {
                tool["function"]["parameters"] = json!({"type":"object"});
            }
        }
        body["tools"] = json!(tools);
    }
    if let Some(kind) = caller["toolChoice"]["type"].as_str() {
        body["tool_choice"] = match kind {
            "tool" => json!({"type":"function","function":{"name":caller["toolChoice"]["name"]}}),
            "required" => json!("any"),
            _ => json!(kind),
        };
    }
    let options = caller["providerOptions"].as_object();
    if options.is_some_and(|options| {
        options.contains_key("reasoningEffort") && options.contains_key("promptMode")
    }) {
        return Err(error(
            "INVALID_REQUEST",
            "Mistral Chat reasoningEffort and promptMode provider options are mutually exclusive",
        ));
    }
    for (source, target, kind) in [
        ("safePrompt", "safe_prompt", "bool"),
        ("documentImageLimit", "document_image_limit", "number"),
        ("documentPageLimit", "document_page_limit", "number"),
        ("parallelToolCalls", "parallel_tool_calls", "bool"),
        ("reasoningEffort", "reasoning_effort", "string"),
        ("promptMode", "prompt_mode", "string"),
    ] {
        if let Some(value) = options.and_then(|options| options.get(source)) {
            if !match kind {
                "bool" => value.is_boolean(),
                "number" => value.is_number(),
                _ => value.is_string(),
            } {
                return Err(error("INVALID_REQUEST", "Invalid Mistral provider options"));
            }
            body[target] = value.clone();
        }
    }
    if body
        .get("prompt_mode")
        .is_some_and(|mode| mode != "reasoning")
    {
        return Err(error("INVALID_REQUEST", "Invalid Mistral promptMode"));
    }
    if body
        .get("tool_choice")
        .and_then(Value::as_str)
        .is_some_and(|choice| !matches!(choice, "auto" | "none" | "any"))
    {
        return Err(error("INVALID_REQUEST", "Invalid Mistral tool choice"));
    }
    if body["tool_choice"]["type"] == "function"
        && !body["tool_choice"]["function"]["name"].is_string()
    {
        return Err(error("INVALID_REQUEST", "Invalid Mistral tool name"));
    }
    if body.get("parallel_tool_calls").is_none()
        && caller["toolChoice"]["disableParallelToolUse"] == true
    {
        body["parallel_tool_calls"] = json!(false);
    }
    if caller["cache"] != "none" && caller["model"]["capabilities"]["promptCacheKey"] != false {
        if let Some(key) = options
            .and_then(|options| options.get("promptCacheKey"))
            .or_else(|| caller.get("promptCacheKey"))
        {
            if !key.is_string() {
                return Err(error("INVALID_REQUEST", "Invalid Mistral prompt cache key"));
            }
            body["prompt_cache_key"] = key.clone();
        }
    }
    if let Some(extra) = caller["http"]["body"].as_object() {
        body.as_object_mut().unwrap().extend(extra.clone());
    }
    let mut prepared = json!({"model":{"id":caller["model"]["id"],"compatibility":{"supportsUsageInStreaming":false}},"prompt":"","headers":caller.get("headers").cloned().unwrap_or_else(||json!({})),"http":{"body":body},"includeRaw":caller["includeRaw"]==true});
    if let Some(query) = caller["http"].get("query") {
        prepared["http"]["query"] = query.clone();
    }
    Ok(prepared)
}

#[derive(Default)]
struct Tool {
    id: String,
    name: Option<String>,
    input: String,
    started: bool,
}
struct Active {
    kind: &'static str,
    id: String,
    thinking: Value,
    units: Vec<Value>,
}
pub(crate) struct Parser {
    pub(crate) events: Vec<Value>,
    raw: bool,
    started: bool,
    next: u64,
    active: Option<Active>,
    ids: IDs,
    tools: BTreeMap<String, Tool>,
    order: Vec<String>,
    latest: Option<String>,
    generated: u64,
    completed: Vec<Value>,
    reason: Option<Value>,
    usage: Option<Value>,
    text_bytes: usize,
}
impl Parser {
    pub(crate) fn new(raw: bool) -> Self {
        Self {
            events: Vec::new(),
            raw,
            started: false,
            next: 0,
            active: None,
            ids: IDs::default(),
            tools: BTreeMap::new(),
            order: Vec::new(),
            latest: None,
            generated: 0,
            completed: Vec::new(),
            reason: None,
            usage: None,
            text_bytes: 0,
        }
    }
    fn start(&mut self) {
        if !self.started {
            self.events.push(json!({"type":"step-start","index":0}));
            self.started = true;
        }
    }
    fn close(&mut self) {
        if let Some(active) = self.active.take() {
            let mut end = json!({"type":format!("{}-end",active.kind),"id":active.id});
            if active.kind == "reasoning" {
                let mut thinking = active.thinking;
                thinking["type"] = json!("thinking");
                thinking["thinking"] = json!(active.units);
                end["text"] = json!(active
                    .units
                    .iter()
                    .filter_map(|unit| unit["text"].as_str())
                    .collect::<String>());
                end["providerMetadata"] = json!({"mistral":{"thinking":thinking}});
            }
            self.events.push(end);
        }
    }
    fn content(
        &mut self,
        kind: &'static str,
        text: &str,
        part: Option<&Value>,
    ) -> Result<(), Error> {
        if kind == "text" && text.is_empty() {
            return Ok(());
        }
        if kind == "text" {
            if text.len() > crate::openai_chat::TEXT_LIMIT - self.text_bytes {
                return Err(error("LIMIT_EXCEEDED", "Provider text exceeds the limit"));
            }
            self.text_bytes += text.len();
        }
        if self
            .active
            .as_ref()
            .is_some_and(|active| active.kind != kind)
        {
            self.close();
        }
        self.start();
        if self.active.is_none() {
            let id = format!("{kind}-{}", self.next);
            self.next += 1;
            self.events
                .push(json!({"type":format!("{kind}-start"),"id":id}));
            self.active = Some(Active {
                kind,
                id,
                thinking: json!({}),
                units: Vec::new(),
            });
        }
        let active = self.active.as_mut().unwrap();
        if let Some(part) = part {
            active
                .thinking
                .as_object_mut()
                .unwrap()
                .extend(part.as_object().unwrap().clone());
            let units = &part["thinking"];
            if let Some(text) = units.as_str() {
                active.units.push(json!({"type":"text","text":text}));
            }
            if let Some(units) = units.as_array() {
                active.units.extend(
                    units
                        .iter()
                        .filter(|unit| {
                            unit.is_object()
                                && unit.get("text").is_none_or(Value::is_string)
                                && unit.get("type").is_none_or(Value::is_string)
                        })
                        .cloned(),
                );
            }
        }
        if !text.is_empty() {
            self.events
                .push(json!({"type":format!("{kind}-delta"),"id":active.id,"text":text}));
        }
        Ok(())
    }
    pub(crate) fn frame(&mut self, data: &[u8]) -> Result<bool, Error> {
        if data.is_empty() {
            return Ok(false);
        }
        if data == b"[DONE]" {
            return Ok(true);
        }
        let event: Value = serde_json::from_slice(data)
            .map_err(|_| error("PROVIDER_PROTOCOL", "Invalid Mistral Chat stream event"))?;
        if self.raw {
            self.events.push(json!({"type":"raw","data":event}));
        }
        if event["error"].is_object() {
            return Err(crate::openai_chat::classify_failure(
                event["error"]["code"]
                    .as_u64()
                    .and_then(|code| u16::try_from(code).ok()),
                &event.to_string(),
                None,
                None,
            ));
        }
        if let Some(raw) = event["usage"].as_object() {
            let raw = json!(raw);
            let input = raw["prompt_tokens"].as_u64();
            let output = raw["completion_tokens"].as_u64();
            let cached = raw["num_cached_tokens"]
                .as_u64()
                .or_else(|| raw["prompt_tokens_details"]["cached_tokens"].as_u64())
                .or_else(|| raw["prompt_token_details"]["cached_tokens"].as_u64())
                .zip(input)
                .map(|(cached, input)| cached.min(input));
            let mut usage = json!({"providerMetadata":{"mistral":raw}});
            for (key, value) in [
                ("inputTokens", input),
                ("outputTokens", output),
                ("cacheReadInputTokens", cached),
                (
                    "nonCachedInputTokens",
                    input.map(|input| input.saturating_sub(cached.unwrap_or(0))),
                ),
                (
                    "totalTokens",
                    raw["total_tokens"].as_u64().or_else(|| {
                        (input.is_some() || output.is_some())
                            .then(|| input.unwrap_or(0).saturating_add(output.unwrap_or(0)))
                    }),
                ),
            ] {
                if let Some(value) = value {
                    usage[key] = json!(value);
                }
            }
            self.usage = Some(usage);
        }
        let choice = &event["choices"][0];
        let delta = &choice["delta"];
        if self.reason.is_some() {
            let late = delta["content"]
                .as_str()
                .is_some_and(|text| !text.is_empty())
                || delta["content"]
                    .as_array()
                    .is_some_and(|parts| !parts.is_empty())
                || delta["tool_calls"].as_array().is_some_and(|tools| {
                    tools.iter().any(|tool| {
                        tool["id"].as_str().is_some_and(|id| !id.is_empty())
                            || tool["function"].get("arguments").is_some()
                            || tool["function"]["name"]
                                .as_str()
                                .is_some_and(|name| !name.is_empty())
                    })
                });
            if late {
                return Err(error(
                    "PROVIDER_PROTOCOL",
                    "Mistral Chat received content after the finish reason",
                ));
            }
            return Ok(false);
        }
        if let Some(text) = delta["content"].as_str() {
            self.content("text", text, None)?;
        } else if let Some(parts) = delta["content"].as_array() {
            for part in parts {
                match part["type"].as_str() {
                    Some("text") => {
                        self.content("text", part["text"].as_str().unwrap_or(""), None)?
                    }
                    Some("thinking") => {
                        let text = if let Some(text) = part["thinking"].as_str() {
                            text.to_owned()
                        } else {
                            part["thinking"]
                                .as_array()
                                .into_iter()
                                .flatten()
                                .filter_map(|unit| unit["text"].as_str())
                                .collect()
                        };
                        self.content("reasoning", &text, Some(part))?;
                    }
                    _ => self.close(),
                }
            }
        } else if !delta["content"].is_null() {
            return Err(error(
                "PROVIDER_PROTOCOL",
                "Invalid Mistral Chat stream event",
            ));
        }
        if let Some(deltas) = delta["tool_calls"]
            .as_array()
            .filter(|tools| !tools.is_empty())
        {
            self.close();
            for (position, delta) in deltas.iter().enumerate() {
                let source = delta["id"]
                    .as_str()
                    .map(str::trim)
                    .filter(|id| !id.is_empty() && *id != "null");
                let key = if let Some(index) = delta["index"].as_u64() {
                    index.to_string()
                } else if let Some(id) = source {
                    format!("id:{id}")
                } else if deltas.len() > 1 {
                    format!("position:{position}")
                } else {
                    self.latest
                        .clone()
                        .unwrap_or_else(|| format!("missing:{}", self.generated))
                };
                if !self.tools.contains_key(&key) {
                    let generated = source.is_none();
                    let source = source
                        .map(str::to_owned)
                        .unwrap_or_else(|| format!("generated:{key}"));
                    let id = self.ids.get(&source);
                    self.tools.insert(
                        key.clone(),
                        Tool {
                            id,
                            ..Tool::default()
                        },
                    );
                    self.order.push(key.clone());
                    self.generated += u64::from(generated);
                }
                self.latest = Some(key.clone());
                let tool = self.tools.get_mut(&key).unwrap();
                if tool.name.is_none() {
                    tool.name = delta["function"]["name"]
                        .as_str()
                        .map(str::trim)
                        .filter(|name| !name.is_empty())
                        .map(str::to_owned);
                }
                let arguments = &delta["function"]["arguments"];
                let fragment = arguments.as_str().map(str::to_owned).unwrap_or_else(|| {
                    if arguments.is_object() {
                        arguments.to_string()
                    } else {
                        String::new()
                    }
                });
                tool.input.push_str(&fragment);
                if let Some(name) = &tool.name {
                    let mut events = Vec::new();
                    if !tool.started {
                        events.push(json!({"type":"tool-input-start","id":tool.id,"name":name}));
                    }
                    let text = if tool.started {
                        fragment.as_str()
                    } else {
                        tool.input.as_str()
                    };
                    if !text.is_empty() {
                        events.push(json!({"type":"tool-input-delta","id":tool.id,"name":name,"text":text,"input":crate::openai_chat::partial_input(&tool.input)}));
                    }
                    tool.started = true;
                    if !events.is_empty() {
                        self.start();
                        self.events.extend(events);
                    }
                }
            }
        }
        if let Some(raw) = choice["finish_reason"]
            .as_str()
            .filter(|reason| !reason.is_empty())
        {
            let normalized = match raw {
                "stop" => "stop",
                "length" | "model_length" => "length",
                "tool_calls" => "tool-calls",
                "content_filter" => "content-filter",
                "error" | "network_error" => {
                    let mut failure = error(
                        "PROVIDER_FAILED",
                        if raw == "error" {
                            "Mistral Chat stopped with error"
                        } else {
                            "Mistral Chat stopped with network_error"
                        },
                    );
                    failure.reason = if raw == "error" {
                        "UnknownProvider"
                    } else {
                        "ProviderInternal"
                    }
                    .into();
                    failure.status = Some(200);
                    return Err(failure);
                }
                _ => "unknown",
            };
            if !matches!(normalized, "length" | "content-filter") {
                let mut keys = self.order.clone();
                keys.sort_by_key(|key| key.parse::<u64>().ok().map_or((1, 0), |index| (0, index)));
                for key in &keys {
                    let tool = &self.tools[key];
                    let name = tool.name.as_ref().ok_or_else(|| {
                        error(
                            "PROVIDER_PROTOCOL",
                            "Mistral Chat tool call delta is missing a name",
                        )
                    })?;
                    let input: Value = if tool.input.is_empty() {
                        json!({})
                    } else {
                        serde_json::from_str(&tool.input).map_err(|_| {
                            error("PROVIDER_PROTOCOL", "Invalid Mistral Chat tool input")
                        })?
                    };
                    self.completed
                        .push(json!({"type":"tool-input-end","id":tool.id,"name":name}));
                    self.completed
                        .push(json!({"type":"tool-call","id":tool.id,"name":name,"input":input}));
                }
            }
            self.reason = Some(json!({"normalized":normalized,"raw":raw}));
        }
        Ok(false)
    }
    pub(crate) fn finish(mut self) -> Result<Vec<Value>, Error> {
        let mut reason = self.reason.take().ok_or_else(|| {
            let mut failure = error(
                "PROVIDER_PROTOCOL",
                "Mistral Chat stream ended without finish_reason",
            );
            failure.classification = Some("incomplete-stream".into());
            failure
        })?;
        self.close();
        if !self.completed.is_empty() {
            self.start();
            if reason["normalized"] == "stop" {
                reason["normalized"] = json!("tool-calls");
            }
        }
        self.events.append(&mut self.completed);
        self.start();
        let mut step = json!({"type":"step-finish","index":0,"reason":reason});
        let mut finish = json!({"type":"finish","reason":reason});
        if let Some(usage) = self.usage {
            step["usage"] = usage.clone();
            finish["usage"] = usage;
        }
        self.events.extend([step, finish]);
        Ok(self.events)
    }
}
