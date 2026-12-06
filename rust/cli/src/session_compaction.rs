//! Explicit compaction through the capabilities of a concrete provider route.
use crate::session_step::SessionError;
use serde_json::{json, Value};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Route {
    OpenAIResponses,
    XAIResponses,
    OpenAIChat,
}

pub struct Request {
    pub route: Route,
    pub model: String,
    pub base_url: String,
    pub messages: Vec<Value>,
}

fn invalid(message: impl Into<String>) -> SessionError {
    SessionError {
        r#type: "provider.invalid-output".into(),
        message: message.into(),
        status: None,
    }
}

pub struct Prepared {
    pub url: String,
    pub body: Value,
}

/// Lower a prepared canonical draft without performing provider I/O.
pub fn prepare(
    request: &Request,
    system: &[Value],
    tools: &Value,
    options: &Value,
) -> Result<Prepared, SessionError> {
    let (trigger, provider) = capabilities(request.route)?;
    let mut messages = Vec::new();
    if !system.is_empty() {
        messages.push(json!({"role":"system","content":system}));
    }
    messages.extend(request.messages.clone());
    let mut input = lower_messages(&messages, provider)?;
    if trigger {
        input.push(json!({"type":"compaction_trigger"}));
    }
    let mut body = json!({"model":request.model,"input":input});
    if trigger {
        body["stream"] = json!(true);
    }
    if let Some(tools) = tools.as_object().filter(|tools| !tools.is_empty()) {
        body["tools"] = Value::Array(tools.iter().map(|(name,definition)| json!({"type":"function","name":name,"description":definition["description"],"parameters":definition["input"]})).collect());
    }
    for (canonical, wire) in [
        ("serviceTier", "service_tier"),
        ("parallelToolCalls", "parallel_tool_calls"),
        ("reasoning", "reasoning"),
        ("text", "text"),
        ("include", "include"),
    ] {
        if let Some(value) = options.get(canonical) {
            body[wire] = value.clone();
        }
    }
    if trigger {
        for (canonical, wire) in [
            ("maxTokens", "max_output_tokens"),
            ("temperature", "temperature"),
            ("topP", "top_p"),
        ] {
            if let Some(value) = options.get(canonical) {
                body[wire] = value.clone();
            }
        }
    }
    Ok(Prepared {
        url: format!(
            "{}/responses{}",
            request.base_url.trim_end_matches('/'),
            if trigger { "" } else { "/compact" }
        ),
        body,
    })
}

fn capabilities(route: Route) -> Result<(bool, &'static str), SessionError> {
    match route {
        Route::OpenAIResponses => Ok((true, "openai")),
        Route::XAIResponses => Ok((false, "xai")),
        Route::OpenAIChat => Err(SessionError {
            r#type: "provider.unsupported-operation".into(),
            message: "Route does not support compaction".into(),
            status: None,
        }),
    }
}

/// Validate the actual HTTP result using the same codec as `compact`.
pub fn decode(route: Route, status: u16, wire: &str) -> Result<Value, SessionError> {
    let (trigger, provider) = capabilities(route)?;
    if !(200..300).contains(&status) {
        return Err(SessionError {
            r#type: "provider.error".into(),
            message: "Compaction request failed".into(),
            status: Some(status),
        });
    }
    if trigger {
        return parse_stream(wire, provider);
    }
    let value = serde_json::from_str::<Value>(wire)
        .map_err(|error| invalid(format!("Invalid compaction response JSON: {error}")))?;
    parse_endpoint(&value, provider)
}

pub async fn compact(request: Request) -> Result<Value, SessionError> {
    let prepared = prepare(&request, &[], &json!({}), &json!({}))?;
    let client = reqwest::Client::builder()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .build()
        .map_err(|error| invalid(error.to_string()))?;
    let response = client
        .post(prepared.url)
        .json(&prepared.body)
        .send()
        .await
        .map_err(|error| invalid(error.to_string()))?;
    let status = response.status().as_u16();
    let wire = response
        .text()
        .await
        .map_err(|error| invalid(error.to_string()))?;
    decode(request.route, status, &wire)
}

fn usage_value(usage: &Value, provider: &str) -> Value {
    let mut result = json!({"providerMetadata":{(provider):usage}});
    if let Some(cost) = usage.get("cost") {
        result["cost"] = cost.clone();
    }
    for (wire, canonical) in [
        ("input_tokens", "inputTokens"),
        ("output_tokens", "outputTokens"),
        ("total_tokens", "totalTokens"),
    ] {
        if let Some(value) = usage.get(wire) {
            result[canonical] = value.clone();
        }
    }
    for (wire, canonical) in [
        ("cached_tokens", "cacheReadInputTokens"),
        ("cache_write_tokens", "cacheWriteInputTokens"),
    ] {
        if let Some(value) = usage["input_tokens_details"].get(wire) {
            result[canonical] = value.clone();
        }
    }
    if let Some(value) = usage["output_tokens_details"].get("reasoning_tokens") {
        result["reasoningTokens"] = value.clone();
    }
    result
}

fn checkpoint(item: &Value, provider: &str) -> Result<Value, SessionError> {
    let encrypted = item["encrypted_content"]
        .as_str()
        .ok_or_else(|| invalid("Checkpoint encrypted content must be a string"))?;
    let mut result = json!({"type":"compaction","provider":provider,"encrypted":encrypted});
    if let Some(id) = item.get("id").filter(|id| !id.is_null()) {
        if !id.is_string() {
            return Err(invalid("Checkpoint ID must be a string or null"));
        }
        result["id"] = id.clone();
    }
    Ok(result)
}

fn parse_endpoint(value: &Value, provider: &str) -> Result<Value, SessionError> {
    if value["object"] != "response.compaction" {
        return Err(invalid("Invalid compaction response object"));
    }
    let output = value["output"]
        .as_array()
        .ok_or_else(|| invalid("Compaction output is missing"))?;
    let mut replacement = Vec::new();
    let mut found = false;
    for item in output {
        match item["type"].as_str() {
            Some("compaction") => {
                found = true;
                replacement
                    .push(json!({"role":"assistant","content":[checkpoint(item,provider)?]}));
            }
            Some("reasoning") => {
                let summary = item["summary"]
                    .as_array()
                    .ok_or_else(|| invalid("Reasoning summary missing"))?;
                let mut content = summary.iter().map(|part| {
                    Ok(json!({"type":"reasoning","text":part["text"].as_str().ok_or_else(|| invalid("Invalid reasoning summary"))?,"providerMetadata":{(provider):{"itemId":item["id"],"reasoningEncryptedContent":item["encrypted_content"]}}}))
                }).collect::<Result<Vec<_>,SessionError>>()?;
                if content.is_empty() {
                    content.push(json!({"type":"reasoning","text":"","providerMetadata":{(provider):{"itemId":item["id"],"reasoningEncryptedContent":item["encrypted_content"]}}}));
                }
                replacement.push(json!({"role":"assistant","content":content}));
            }
            Some("message") if item["role"] == "developer" => {}
            Some("message") => {
                let role = item["role"]
                    .as_str()
                    .filter(|role| matches!(*role, "user" | "assistant"))
                    .ok_or_else(|| invalid("Invalid replacement role"))?;
                let parts = item["content"]
                    .as_array()
                    .filter(|parts| !parts.is_empty())
                    .ok_or_else(|| invalid("Replacement content missing"))?;
                let content = parts.iter().map(|part| {
                    if matches!(part["type"].as_str(),Some("input_text"|"output_text")) {
                        return Ok(json!({"type":"text","text":part["text"].as_str().ok_or_else(|| invalid("Invalid replacement text"))?}));
                    }
                    let (location,mime) = match part["type"].as_str() {
                        Some("input_image") if role == "user" => (part["image_url"].as_str(),"image/*"),
                        Some("input_file") if role == "user" => (part["file_url"].as_str().or_else(|| part["file_data"].as_str()),"application/octet-stream"),
                        _ => return Err(invalid("Invalid replacement content")),
                    };
                    let location = location.ok_or_else(|| invalid("Replacement media missing"))?;
                    let source = if let Some(data) = location.strip_prefix("data:") {
                        let (header,data) = data.split_once(",").ok_or_else(|| invalid("Invalid media data URL"))?;
                        json!({"type":"base64","data":data,"mediaType":header.strip_suffix(";base64").ok_or_else(|| invalid("Invalid base64 media URL"))?})
                    } else if location.starts_with("http://") || location.starts_with("https://") { json!({"type":"url","url":location,"mediaType":mime}) }
                    else { json!({"type":"base64","data":location,"mediaType":mime}) };
                    let mut media = json!({"type":"media","media":source});
                    if let Some(filename) = part.get("filename") { media["filename"] = filename.clone(); }
                    if let Some(detail) = part.get("detail") { media["providerMetadata"] = json!({(provider):{"detail":detail}}); }
                    Ok(media)
                }).collect::<Result<Vec<_>,SessionError>>()?;
                let mut message = json!({"role":role,"content":content});
                let mut metadata = json!({});
                for (wire, canonical) in [
                    ("id", "itemId"),
                    ("type", "type"),
                    ("status", "status"),
                    ("phase", "phase"),
                ] {
                    if let Some(value) = item.get(wire) {
                        metadata[canonical] = value.clone();
                    }
                }
                message["providerMetadata"] = json!({(provider):metadata});
                replacement.push(message);
            }
            _ => return Err(invalid("Unsupported replacement item")),
        }
    }
    if !found {
        return Err(invalid("Compaction response has no checkpoint"));
    }
    let mut result = json!({"mechanism":"endpoint","replacement":replacement});
    if let Some(usage) = value.get("usage").filter(|usage| !usage.is_null()) {
        if !usage.is_object() {
            return Err(invalid("Compaction usage must be an object"));
        }
        result["usage"] = usage_value(usage, provider);
    }
    Ok(result)
}

fn parse_stream(wire: &str, provider: &str) -> Result<Value, SessionError> {
    let mut checkpoints: Vec<(Value, Option<u64>)> = Vec::new();
    let mut response_id: Option<String> = None;
    let mut positions: Vec<(String, u64)> = Vec::new();
    let mut result = None;
    for frame in wire.replace("\r\n", "\n").split("\n\n") {
        let data = frame
            .lines()
            .filter_map(|line| line.strip_prefix("data:").map(str::trim_start))
            .collect::<Vec<_>>()
            .join("\n");
        if data.is_empty() || data == "[DONE]" {
            continue;
        }
        let event: Value =
            serde_json::from_str(&data).map_err(|_| invalid("Invalid compaction stream event"))?;
        if result.is_some() {
            return Err(invalid("Compaction stream continued after completion"));
        }
        if let Some(response) = event.get("response").filter(|response| !response.is_null()) {
            if !response.is_object() {
                return Err(invalid("Stream response must be an object"));
            }
            if response.get("id").is_some_and(|id| !id.is_string()) {
                return Err(invalid("Stream response ID must be a string"));
            }
        }
        if let Some(id) = event["response"]["id"].as_str() {
            if response_id
                .as_deref()
                .is_some_and(|previous| previous != id)
            {
                return Err(invalid("Compaction response ID changed"));
            }
            response_id = Some(id.to_owned());
        }
        match event["type"].as_str() {
            Some("error" | "response.failed" | "response.incomplete") => {
                return Err(invalid("Compaction response failed or was incomplete"));
            }
            Some("response.output_item.added" | "response.output_item.done") => {
                let Some(item) = event.get("item").filter(|item| !item.is_null()) else {
                    continue;
                };
                if !item.is_object() {
                    return Err(invalid("Invalid output item"));
                }
                let index = event
                    .get("output_index")
                    .filter(|index| !index.is_null())
                    .map(|index| {
                        index
                            .as_u64()
                            .ok_or_else(|| invalid("Invalid output position"))
                    })
                    .transpose()?;
                let item = normalize_item(item, index, &positions)?;
                if let Some(index) = index {
                    observe_position(&mut positions, &item, index)?;
                }
                if event["type"] == "response.output_item.done" {
                    add_checkpoint(&mut checkpoints, &item, index, provider)?;
                }
            }
            Some("response.completed") => {
                if event["response"]["id"]
                    .as_str()
                    .is_none_or(|id| id.trim().is_empty())
                {
                    return Err(invalid("Completed response ID is missing"));
                }
                if event["response"]
                    .get("status")
                    .is_some_and(|status| status != "completed")
                {
                    return Err(invalid("Compaction response did not complete"));
                }
                if let Some(output) = event["response"]
                    .get("output")
                    .filter(|output| !output.is_null())
                {
                    let output = output
                        .as_array()
                        .ok_or_else(|| invalid("Completed response output must be an array"))?;
                    for (index, item) in output.iter().enumerate() {
                        let item = normalize_item(item, Some(index as u64), &positions)?;
                        observe_position(&mut positions, &item, index as u64)?;
                        add_checkpoint(&mut checkpoints, &item, Some(index as u64), provider)?;
                    }
                }
                if checkpoints.len() != 1 {
                    return Err(invalid("Expected exactly one checkpoint"));
                }
                let mut value = json!({"mechanism":"trigger","checkpoint":checkpoints[0].0,"responseID":response_id});
                if let Some(usage) = event["response"]
                    .get("usage")
                    .filter(|usage| !usage.is_null())
                {
                    if !usage.is_object() {
                        return Err(invalid("Compaction usage must be an object"));
                    }
                    value["usage"] = usage_value(usage, provider);
                }
                result = Some(value);
            }
            Some(_) => {}
            None => return Err(invalid("Stream event type missing")),
        }
    }
    result.ok_or_else(|| invalid("Compaction stream ended before completion"))
}

fn normalize_item(
    item: &Value,
    index: Option<u64>,
    positions: &[(String, u64)],
) -> Result<Value, SessionError> {
    if !item.is_object() || !item["type"].is_string() {
        return Err(invalid("Invalid output item"));
    }
    if item
        .get("id")
        .is_some_and(|id| !id.is_null() && !id.is_string())
    {
        return Err(invalid("Output item ID must be a string or null"));
    }
    let id = index
        .and_then(|index| {
            positions
                .iter()
                .find(|(_, slot)| *slot == index)
                .map(|(id, _)| id.clone())
        })
        .or_else(|| item["id"].as_str().map(str::to_owned));
    let id = match id {
        Some(id) => id,
        None => {
            use ring::rand::SecureRandom;
            let mut bytes = [0; 16];
            ring::rand::SystemRandom::new()
                .fill(&mut bytes)
                .map_err(|_| invalid("Could not assign checkpoint identity"))?;
            format!("cmp_{:032x}", u128::from_be_bytes(bytes))
        }
    };
    let mut result = item.clone();
    result["id"] = json!(id);
    Ok(result)
}

fn observe_position(
    positions: &mut Vec<(String, u64)>,
    item: &Value,
    index: u64,
) -> Result<(), SessionError> {
    let id = item["id"]
        .as_str()
        .ok_or_else(|| invalid("Output item ID must be a string"))?;
    if positions
        .iter()
        .any(|(previous, slot)| previous == id && *slot != index)
    {
        return Err(invalid("Output item appeared in distinct positions"));
    }
    if !positions
        .iter()
        .any(|(previous, slot)| previous == id && *slot == index)
    {
        positions.push((id.to_owned(), index));
    }
    Ok(())
}

fn add_checkpoint(
    items: &mut Vec<(Value, Option<u64>)>,
    item: &Value,
    index: Option<u64>,
    provider: &str,
) -> Result<(), SessionError> {
    if item["type"] != "compaction" {
        return Ok(());
    }
    let value = checkpoint(item, provider)?;
    if value["encrypted"].as_str().is_none_or(str::is_empty) {
        return Err(invalid("Checkpoint has no encrypted content"));
    }
    if let Some((previous, slot)) = items
        .iter_mut()
        .find(|(previous, _)| previous["id"] == value["id"])
    {
        if previous != &value || slot.is_some() && index.is_some() && *slot != index {
            return Err(invalid("Ambiguous checkpoint"));
        }
        if slot.is_none() {
            *slot = index;
        }
        return Ok(());
    }
    items.push((value, index));
    Ok(())
}

/// Check replay windows at the canonical boundary before selecting a saved checkpoint.
pub fn valid_window(messages: &[Value], _provider: &str) -> bool {
    messages.iter().all(|message| {
        let Some(role) = message["role"].as_str() else {
            return false;
        };
        matches!(role, "system" | "user" | "assistant" | "tool")
            && message.get("id").is_none_or(Value::is_string)
            && message.get("metadata").is_none_or(Value::is_object)
            && message.get("providerMetadata").is_none_or(Value::is_object)
            && message["content"].as_array().is_some_and(|parts| {
                parts.iter().all(|part| {
                    let Some(kind) = part["type"].as_str() else {
                        return false;
                    };
                    let allowed = match role {
                        "system" => matches!(kind, "text" | "effort"),
                        "user" => matches!(kind, "text" | "media"),
                        "assistant" => matches!(
                            kind,
                            "text"
                                | "reasoning"
                                | "tool-call"
                                | "tool-result"
                                | "media"
                                | "compaction"
                        ),
                        "tool" => kind == "tool-result",
                        _ => false,
                    };
                    allowed
                        && part.get("metadata").is_none_or(Value::is_object)
                        && part.get("providerMetadata").is_none_or(Value::is_object)
                        && match kind {
                            "text" => part["text"].is_string(),
                            "reasoning" => {
                                part["text"].is_string()
                                    && part.get("encrypted").is_none_or(Value::is_string)
                            }
                            "tool-call" | "tool-result" => {
                                part["id"].is_string()
                                    && part["name"].is_string()
                                    && part.get("namespace").is_none_or(Value::is_string)
                                    && part.get("providerExecuted").is_none_or(Value::is_boolean)
                                    && if kind == "tool-call" {
                                        part.get("input").is_some()
                                    } else {
                                        part["result"].get("value").is_some()
                                            && match part["result"]["type"].as_str() {
                                                Some("json" | "text" | "error") => true,
                                                Some("content") => part["result"]["value"]
                                                    .as_array()
                                                    .is_some_and(|content| {
                                                        content.iter().all(|item| {
                                                            match item["type"].as_str() {
                                                                Some("text") => {
                                                                    item["text"].is_string()
                                                                }
                                                                Some("file") => {
                                                                    item["uri"].is_string()
                                                                        && item["mime"].is_string()
                                                                }
                                                                _ => false,
                                                            }
                                                        })
                                                    }),
                                                _ => false,
                                            }
                                    }
                            }
                            "effort" => ["effort", "previous"]
                                .iter()
                                .all(|key| part.get(key).is_none_or(Value::is_string)),
                            "media" => {
                                valid_media(&part["media"])
                                    && part.get("filename").is_none_or(Value::is_string)
                            }
                            "compaction" => {
                                part["provider"].is_string()
                                    && part.get("id").is_none_or(Value::is_string)
                                    && ((part["encrypted"].is_string()
                                        && part.get("text").is_none())
                                        || (part.get("encrypted").is_none()
                                            && part.get("text").is_some_and(|text| {
                                                text.is_string() || text.is_null()
                                            })))
                            }
                            _ => false,
                        }
                })
            })
    })
}

fn valid_media(media: &Value) -> bool {
    let source = media.get("source").unwrap_or(media);
    match source["type"].as_str() {
        Some("base64") => source["data"].is_string() && source["mediaType"].is_string(),
        Some("bytes") => {
            source["mediaType"].is_string()
                && (source["data"].is_string()
                    || source["data"].as_array().is_some_and(|bytes| {
                        bytes
                            .iter()
                            .all(|byte| byte.as_u64().is_some_and(|byte| byte <= 255))
                    }))
        }
        Some("url") => {
            source["url"].is_string() && source.get("mediaType").is_none_or(Value::is_string)
        }
        Some("ref") => {
            source["provider"].is_string()
                && source["id"].is_string()
                && source.get("mediaType").is_none_or(Value::is_string)
        }
        _ => false,
    }
}

fn lower_messages(messages: &[Value], provider: &str) -> Result<Vec<Value>, SessionError> {
    let mut input = Vec::new();
    for message in messages {
        let role = message["role"]
            .as_str()
            .ok_or_else(|| invalid("Message role missing"))?;
        let parts = message["content"]
            .as_array()
            .ok_or_else(|| invalid("Message content missing"))?;
        if role == "system" {
            let text = parts
                .iter()
                .map(|part| {
                    part["text"]
                        .as_str()
                        .ok_or_else(|| invalid("Invalid system text"))
                })
                .collect::<Result<Vec<_>, _>>()?
                .join("\n");
            input.push(json!({"type":"message","role":"developer","content":text}));
            continue;
        }
        let mut content = Vec::new();
        for part in parts {
            if part["type"] == "text" || part["type"] == "media" && role == "user" {
                content.push(lower_content(part, provider, role == "assistant")?);
                continue;
            }
            flush_content(&mut input, &mut content, role, message, provider);
            let metadata = &part["providerMetadata"][provider];
            match part["type"].as_str() {
                Some("compaction") => {
                    if part["provider"] != provider { return Err(invalid("Checkpoint belongs to another provider")); }
                    let mut item = json!({"type":"compaction","encrypted_content":part["encrypted"].as_str().ok_or_else(|| invalid("Invalid encrypted checkpoint"))?});
                    if let Some(id) = part.get("id") { item["id"] = id.clone(); }
                    input.push(item);
                }
                Some("reasoning") => {
                    if metadata.is_null() { continue; }
                    let text = part["text"].as_str().ok_or_else(|| invalid("Invalid reasoning text"))?;
                    if text.is_empty() && metadata["reasoningEncryptedContent"].is_null() { continue; }
                    let summary = if text.is_empty() {vec![]} else {vec![json!({"type":"summary_text","text":text})]};
                    if let Some(existing) = input.iter_mut().find(|item| item["type"] == "reasoning" && !metadata["itemId"].is_null() && item["id"] == metadata["itemId"]) {
                        existing["summary"].as_array_mut().ok_or_else(|| invalid("Invalid reasoning summary"))?.extend(summary);
                        if metadata["reasoningEncryptedContent"].is_string() { existing["encrypted_content"] = metadata["reasoningEncryptedContent"].clone(); }
                        continue;
                    }
                    let mut item = json!({"type":"reasoning","summary":summary});
                    if let Some(id) = metadata.get("itemId") { item["id"] = id.clone(); }
                    if let Some(encrypted) = metadata.get("reasoningEncryptedContent") { item["encrypted_content"] = encrypted.clone(); }
                    input.push(item);
                }
                Some("tool-call") => {
                    if part["providerExecuted"] == true { continue; }
                    let mut item = json!({"type":"function_call","call_id":part["id"],"name":part["name"],"arguments":serde_json::to_string(part.get("input").unwrap_or(&json!({}))).map_err(|error| invalid(error.to_string()))?});
                    if let Some(namespace) = part.get("namespace") { item["namespace"] = namespace.clone(); }
                    if let Some(id) = metadata.get("itemId") { item["id"] = id.clone(); }
                    input.push(item);
                }
                Some("tool-result") => {
                    let result = &part["result"];
                    let output = if result["type"] == "content" {
                        Value::Array(result["value"].as_array().ok_or_else(|| invalid("Invalid tool content"))?.iter().map(|part| lower_content(part,provider,false)).collect::<Result<Vec<_>,_>>()?)
                    } else { json!(result["value"].as_str().map(str::to_owned).unwrap_or_else(|| result["value"].to_string())) };
                    if part["providerExecuted"] == true {
                        let hosted = &result["value"];
                        if result["type"] == "json" && hosted["id"] == metadata["itemId"] && hosted["type"].is_string() && hosted["id"].is_string() {
                            if !input.iter().any(|item| item["id"] == hosted["id"]) { input.push(hosted.clone()); }
                        } else {
                            input.push(json!({"type":"message","role":"user","content":if output.is_array() {output} else {json!([{"type":"input_text","text":output}])}}));
                        }
                    } else { input.push(json!({"type":"function_call_output","call_id":part["id"],"output":output})); }
                }
                Some("media") => input.push(json!({"type":"message","role":"user","content":[lower_content(part,provider,false)?]})),
                _ => return Err(invalid("Invalid canonical message part")),
            }
        }
        flush_content(&mut input, &mut content, role, message, provider);
    }
    Ok(input)
}

fn flush_content(
    input: &mut Vec<Value>,
    content: &mut Vec<Value>,
    role: &str,
    message: &Value,
    provider: &str,
) {
    if content.is_empty() {
        return;
    }
    let mut item = json!({"type":"message","role":role,"content":std::mem::take(content)});
    for key in ["itemId", "status", "phase"] {
        if let Some(value) = message["providerMetadata"][provider].get(key) {
            item[if key == "itemId" { "id" } else { key }] = value.clone();
        }
    }
    if role == "assistant" {
        item["status"] = json!("completed");
    }
    input.push(item);
}

fn lower_content(part: &Value, provider: &str, assistant: bool) -> Result<Value, SessionError> {
    if part["type"] == "text" {
        return Ok(
            json!({"type":if assistant {"output_text"} else {"input_text"},"text":part["text"].as_str().ok_or_else(|| invalid("Invalid text"))?}),
        );
    }
    let file_source = if part["type"] == "file" {
        let uri = part["uri"]
            .as_str()
            .ok_or_else(|| invalid("Tool file URI missing"))?;
        let mime = part["mime"].as_str().unwrap_or("application/octet-stream");
        Some(if let Some(data) = uri.strip_prefix("data:") {
            let (header, data) = data
                .split_once(',')
                .ok_or_else(|| invalid("Invalid tool file data URL"))?;
            json!({"type":"base64","data":data,"mediaType":header.strip_suffix(";base64").ok_or_else(|| invalid("Invalid tool file encoding"))?})
        } else if uri.contains("://") {
            json!({"type":"url","url":uri,"mediaType":mime})
        } else {
            json!({"type":"base64","data":uri,"mediaType":mime})
        })
    } else {
        None
    };
    let media = if let Some(source) = file_source.as_ref() {
        source
    } else {
        part.get("media").ok_or_else(|| invalid("Media missing"))?
    };
    let source = media.get("source").unwrap_or(media);
    let mime = source["mediaType"]
        .as_str()
        .or_else(|| media["mediaType"].as_str())
        .unwrap_or("application/octet-stream");
    let location = match source["type"].as_str() {
        Some("url") => source["url"]
            .as_str()
            .ok_or_else(|| invalid("Media URL missing"))?
            .to_owned(),
        Some("base64") => format!(
            "data:{mime};base64,{}",
            source["data"]
                .as_str()
                .ok_or_else(|| invalid("Media data missing"))?
        ),
        Some("bytes") => {
            use base64::Engine;
            let bytes = source["data"]
                .as_array()
                .ok_or_else(|| invalid("Media bytes missing"))?
                .iter()
                .map(|byte| {
                    byte.as_u64()
                        .and_then(|byte| u8::try_from(byte).ok())
                        .ok_or_else(|| invalid("Invalid media byte"))
                })
                .collect::<Result<Vec<_>, _>>()?;
            format!(
                "data:{mime};base64,{}",
                base64::engine::general_purpose::STANDARD.encode(bytes)
            )
        }
        _ => return Err(invalid("Media source cannot be replayed")),
    };
    let mut item = if mime.starts_with("image/") {
        json!({"type":"input_image","image_url":location})
    } else if mime.starts_with("video/") {
        json!({"type":"input_video","video_url":location})
    } else if source["type"] == "url" {
        json!({"type":"input_file","file_url":location})
    } else {
        json!({"type":"input_file","file_data":location,"filename":part["filename"].as_str().unwrap_or(if mime == "application/pdf" {"document.pdf"} else {"file"})})
    };
    if let Some(detail) = part["providerMetadata"][provider].get("detail") {
        item["detail"] = detail.clone();
    }
    Ok(item)
}
