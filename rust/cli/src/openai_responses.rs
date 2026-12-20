//! Stateless Responses requests using the shared bounded transport and reducer.
use crate::openai_chat::{error, from_events, Error, TEXT_LIMIT};
use base64::{engine::general_purpose::STANDARD, Engine};
use serde_json::{json, Value};
use std::{
    collections::{BTreeMap, BTreeSet},
    ops::ControlFlow,
    time::Duration,
};

pub fn prepare_request(
    base_url: &str,
    api_key: Option<&str>,
    caller: &Value,
) -> Result<Value, Error> {
    let mut caller = caller.clone();
    crate::openai_chat::merge_model_options(&mut caller)?;
    let model = caller["model"]["id"]
        .as_str()
        .ok_or_else(|| error("INVALID_REQUEST", "Missing model"))?;
    let namespace = namespace(&caller);
    let xai = caller["model"]["route"]["id"] == "xai-responses";
    let meta = caller["model"]["route"]["id"] == "meta-responses";
    let mut input = Vec::new();
    if let Some(system) = caller.get("system") {
        let text = if let Some(text) = system.as_str() {
            text.to_owned()
        } else {
            system
                .as_array()
                .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses system"))?
                .iter()
                .filter_map(|part| part["text"].as_str())
                .collect::<Vec<_>>()
                .join("\n")
        };
        if !text.is_empty() {
            input.push(json!({"type":"message","role":"developer","content":text}));
        }
    }
    let messages = match caller.get("messages") {
        Some(value) => value
            .as_array()
            .cloned()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses messages"))?,
        None => vec![
            json!({"role":"user","content":caller["prompt"].as_str().ok_or_else(|| error("INVALID_REQUEST", "Missing prompt"))?}),
        ],
    };
    for message in messages {
        let role = message["role"]
            .as_str()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses role"))?;
        let parts = if let Some(text) = message["content"].as_str() {
            vec![json!({"type":"text","text":text})]
        } else {
            message["content"]
                .as_array()
                .cloned()
                .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses content"))?
        };
        if matches!(role, "user" | "system") {
            let mut content = Vec::new();
            for part in parts {
                if part["type"] != "text" {
                    return Err(error("INVALID_REQUEST", "Unsupported Responses content"));
                }
                let text = part["text"]
                    .as_str()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses text"))?;
                content.push(json!({"type":"input_text","text":text}));
            }
            if role == "system" {
                input.push(json!({"type":"message","role":"developer","content":content.iter().filter_map(|part| part["text"].as_str()).collect::<Vec<_>>().join("\n")}));
            } else if !content.is_empty() {
                input.push(json!({"type":"message","role":"user","content":content}));
            }
        } else if role == "assistant" {
            let mut hosted_items = BTreeSet::new();
            let mut reasoning_items: BTreeMap<String, usize> = BTreeMap::new();
            for part in parts {
                let metadata = &part["providerMetadata"][namespace];
                match part["type"].as_str() {
                    Some("reasoning") => {
                        if !metadata.is_object() {
                            continue;
                        }
                        let text = part["text"].as_str().unwrap_or("");
                        let encrypted = metadata
                            .get("reasoningEncryptedContent")
                            .filter(|value| !meta || value.is_string() || value.is_null());
                        if text.is_empty()
                            && encrypted
                                .is_none_or(|value| value.as_str().is_none_or(str::is_empty))
                        {
                            continue;
                        }
                        let mut item = json!({"type":"reasoning","summary":if text.is_empty() { vec![] } else { vec![json!({"type":"summary_text","text":text})] }});
                        if let Some(id) = metadata.get("itemId").filter(|id| {
                            !meta
                                || id.as_str().is_some_and(|id| {
                                    id.split_once('_').is_some_and(|(prefix, suffix)| {
                                        !prefix.is_empty() && !suffix.is_empty()
                                    })
                                })
                        }) {
                            item["id"] = id.clone();
                        }
                        if let Some(encrypted) = encrypted {
                            item["encrypted_content"] = encrypted.clone();
                        }
                        if meta {
                            if let Some(id) = item["id"].as_str() {
                                if let Some(index) = reasoning_items.get(id).copied() {
                                    input[index]["summary"].as_array_mut().unwrap().extend(
                                        item["summary"].as_array().unwrap().iter().cloned(),
                                    );
                                    if let Some(encrypted) =
                                        encrypted.filter(|value| value.is_string())
                                    {
                                        input[index]["encrypted_content"] = encrypted.clone();
                                    }
                                    continue;
                                }
                                reasoning_items.insert(id.to_owned(), input.len());
                            }
                        }
                        input.push(item);
                    }
                    Some("tool-call") => {
                        if (xai || meta) && part["providerExecuted"] == true {
                            continue;
                        }
                        let mut item = json!({"type":"function_call","call_id":part["id"],"name":part["name"],"arguments":part.get("input").cloned().unwrap_or(json!({})).to_string()});
                        if let Some(id) = metadata.get("itemId") {
                            item["id"] = id.clone();
                        }
                        input.push(item);
                    }
                    Some("tool-result") if meta && part["providerExecuted"] == true => {
                        if part["id"] == metadata["itemId"]
                            && part["id"].as_str().is_some_and(|id| {
                                id.split_once('_').is_some_and(|(prefix, suffix)| {
                                    !prefix.is_empty() && !suffix.is_empty()
                                })
                            })
                        {
                            let id = part["id"].as_str().unwrap();
                            if part["name"] == "image_generation"
                                && part["result"]["type"] == "content"
                            {
                                if hosted_items.insert(id.to_owned()) {
                                    input.push(json!({"type":"image_generation_call","id":id,"status":"completed","result":null}));
                                }
                                continue;
                            }
                            let item = &part["result"]["value"];
                            if part["result"]["type"] == "json"
                                && item["id"] == part["id"]
                                && (matches!(item["type"].as_str(), Some("web_search_call"))
                                    || meta_image_item(item))
                            {
                                if hosted_items.insert(id.to_owned()) {
                                    input.push(item.clone());
                                }
                                continue;
                            }
                        }
                        if part["result"]["type"] == "content" {
                            let content = part["result"]["value"].as_array().ok_or_else(|| {
                                error("INVALID_REQUEST", "Invalid Responses result content")
                            })?;
                            input.push(json!({"type":"message","role":"user","content":content.iter().map(meta_result_content).collect::<Result<Vec<_>, _>>()?}));
                            continue;
                        }
                        input.push(json!({"type":"message","role":"user","content":[{"type":"input_text","text":part["result"]["value"].as_str().map(str::to_owned).unwrap_or_else(|| part["result"]["value"].to_string())}]}));
                    }
                    Some("tool-result") if xai && part["providerExecuted"] == true => {
                        let item = &part["result"]["value"];
                        let id = metadata["itemId"].as_str().filter(|id| {
                            id.split_once('_').is_some_and(|(prefix, suffix)| {
                                !prefix.is_empty() && !suffix.is_empty()
                            })
                        });
                        if let Some(id) = id.filter(|id| {
                            part["result"]["type"] == "json"
                                && item["id"].as_str() == Some(*id)
                                && xai_replay_item(item)
                        }) {
                            if hosted_items.insert(id.to_owned()) {
                                input.push(item.clone());
                            }
                        } else {
                            let text = item
                                .as_str()
                                .map(str::to_owned)
                                .unwrap_or_else(|| item.to_string());
                            input.push(json!({"type":"message","role":"user","content":[{"type":"input_text","text":text}]}));
                        }
                    }
                    Some("text") => {
                        let mut item = json!({"type":"message","status":"completed","role":"assistant","content":[{"type":"output_text","text":part["text"]}]});
                        for (source, target) in [("itemId", "id"), ("phase", "phase")] {
                            if let Some(value) = metadata.get(source) {
                                item[target] = value.clone();
                            }
                        }
                        input.push(item);
                    }
                    _ => {
                        return Err(error(
                            "INVALID_REQUEST",
                            "Unsupported Responses assistant content",
                        ))
                    }
                }
            }
        } else if role == "tool" {
            for part in parts {
                if part["type"] != "tool-result" {
                    return Err(error("INVALID_REQUEST", "Invalid Responses tool result"));
                }
                let result = &part["result"]["value"];
                let output = if meta && part["result"]["type"] == "content" {
                    let content = result.as_array().ok_or_else(|| {
                        error("INVALID_REQUEST", "Invalid Responses result content")
                    })?;
                    json!(content
                        .iter()
                        .map(meta_result_content)
                        .collect::<Result<Vec<_>, _>>()?)
                } else {
                    json!(result
                        .as_str()
                        .map(str::to_owned)
                        .unwrap_or_else(|| result.to_string()))
                };
                input.push(
                    json!({"type":"function_call_output","call_id":part["id"],"output":output}),
                );
            }
        } else {
            return Err(error("INVALID_REQUEST", "Invalid Responses role"));
        }
    }
    if meta {
        let mut reordered = Vec::new();
        let mut videos = Vec::new();
        for mut item in input {
            if item["type"] != "function_call_output" && !videos.is_empty() {
                reordered.push(
                    json!({"type":"message","role":"user","content":std::mem::take(&mut videos)}),
                );
            }
            if item["type"] == "function_call_output" {
                if let Some(output) = item["output"].as_array() {
                    let content: Vec<_> = output
                        .iter()
                        .filter(|part| part["type"] != "input_video")
                        .cloned()
                        .collect();
                    videos.extend(
                        output
                            .iter()
                            .filter(|part| part["type"] == "input_video")
                            .cloned(),
                    );
                    item["output"] = if content.is_empty() && !output.is_empty() {
                        json!("Video attached in the following user message.")
                    } else {
                        json!(content)
                    };
                }
            }
            reordered.push(item);
        }
        if !videos.is_empty() {
            reordered.push(json!({"type":"message","role":"user","content":videos}));
        }
        input = reordered;
    }
    let mut body = json!({"model":model,"input":input,"stream":true,"store":false,"include":["reasoning.encrypted_content"]});
    if caller["cache"] != "none" && caller["model"]["capabilities"]["promptCacheKey"] != false {
        if let Some(key) = caller["promptCacheKey"]
            .as_str()
            .filter(|key| !key.is_empty())
        {
            body["prompt_cache_key"] = json!(key.chars().take(64).collect::<String>());
        }
    }
    for (source, target) in [
        ("maxTokens", "max_output_tokens"),
        ("temperature", "temperature"),
        ("topP", "top_p"),
        ("presencePenalty", "presence_penalty"),
        ("frequencyPenalty", "frequency_penalty"),
    ] {
        if let Some(value) = caller["generation"].get(source) {
            body[target] = value.clone();
        }
    }
    if let Some(options) = caller.get("providerOptions") {
        let options = options
            .as_object()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses provider options"))?;
        for (source, target) in [
            ("store", "store"),
            ("include", "include"),
            ("metadata", "metadata"),
            ("serviceTier", "service_tier"),
            ("parallelToolCalls", "parallel_tool_calls"),
            ("safetyIdentifier", "safety_identifier"),
            ("maxToolCalls", "max_tool_calls"),
            ("topLogprobs", "top_logprobs"),
            ("truncation", "truncation"),
        ] {
            if let Some(value) = options.get(source) {
                body[target] = value.clone();
            }
        }
        if let Some(obfuscation) = options
            .get("streamOptions")
            .and_then(|options| options.get("includeObfuscation"))
            .and_then(Value::as_bool)
        {
            body["stream_options"] = json!({"include_obfuscation":obfuscation});
        }
        if let Some(include) = options.get("include") {
            if !include
                .as_array()
                .is_some_and(|values| values.iter().all(Value::is_string))
            {
                return Err(error("INVALID_REQUEST", "Invalid Responses include"));
            }
        }
        let mut reasoning = options
            .get("reasoning")
            .filter(|value| value.is_object())
            .cloned()
            .unwrap_or(json!({}));
        for (source, target) in [
            ("reasoningEffort", "effort"),
            ("reasoningSummary", "summary"),
            ("reasoningMode", "mode"),
            ("reasoningContext", "context"),
        ] {
            if let Some(value) = options.get(source) {
                reasoning[target] = value.clone();
            }
        }
        if !reasoning.as_object().unwrap().is_empty() {
            body["reasoning"] = reasoning;
        }
    }
    if let Some(tools) = caller.get("tools") {
        let tools = tools
            .as_array()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses tools"))?;
        let mut output = Vec::new();
        for tool in tools {
            if meta && tool.get("native").is_some() {
                output.push(meta_native_tool(&tool["native"]["meta"])?);
                continue;
            }
            let function = tool.get("function").unwrap_or(tool);
            let mut value = json!({"type":"function","name":function["name"],"parameters":function.get("parameters").or_else(|| function.get("inputSchema")).cloned().unwrap_or(json!({"type":"object"}))});
            for key in ["description", "strict"] {
                if let Some(value_in) = function.get(key) {
                    value[key] = value_in.clone();
                }
            }
            output.push(value);
        }
        if !output.is_empty() {
            body["tools"] = json!(output);
            if let Some(choice) = caller.get("toolChoice") {
                body["tool_choice"] = match choice.as_str() {
                    Some("auto" | "none" | "required") => choice.clone(),
                    Some(name) => json!({"type":"function","name":name}),
                    None if meta => match choice["type"].as_str() {
                        Some("auto" | "none" | "required") => choice["type"].clone(),
                        Some("tool") => json!({"type":"function","name":choice["toolName"]}),
                        _ => return Err(error("INVALID_REQUEST", "Invalid Responses tool choice")),
                    },
                    None => choice.clone(),
                };
            }
        }
    }
    if xai {
        body.as_object_mut().unwrap().remove("presence_penalty");
        body.as_object_mut().unwrap().remove("frequency_penalty");
        if body["include"]
            .as_array()
            .is_some_and(|include| include.is_empty())
        {
            body.as_object_mut().unwrap().remove("include");
        }
        if let Some(top_k) = caller["generation"].get("topK") {
            body["top_k"] = top_k.clone();
        }
        if let Some(min_p) = caller["providerOptions"].get("minP") {
            if !min_p.is_number() {
                return Err(error("INVALID_REQUEST", "Invalid xAI Responses minP"));
            }
            body["min_p"] = min_p.clone();
        }
    }
    if body["tools"]
        .as_array()
        .is_some_and(|tools| !tools.is_empty())
    {
        if let Some(allowed) = caller["providerOptions"].get("allowedTools") {
            let invalid = || error("INVALID_REQUEST", "Invalid Responses allowed tools");
            let names = allowed["toolNames"].as_array().ok_or_else(invalid)?;
            let tools = names
                .iter()
                .map(|name| {
                    name.as_str()
                        .map(|name| json!({"type":"function","name":name}))
                        .ok_or_else(invalid)
                })
                .collect::<Result<Vec<_>, _>>()?;
            let mode = allowed
                .get("mode")
                .map(|mode| mode.as_str().ok_or_else(invalid))
                .transpose()?
                .unwrap_or("auto");
            body["tool_choice"] = json!({"type":"allowed_tools","mode":mode,"tools":tools});
        }
    }
    if let Some(extra) = caller["http"].get("body") {
        body.as_object_mut().unwrap().extend(
            extra
                .as_object()
                .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses HTTP body"))?
                .clone(),
        );
    }
    body["stream"] = json!(true);
    let mut url =
        reqwest::Url::parse(base_url).map_err(|_| error("INVALID_REQUEST", "Invalid base URL"))?;
    if !matches!(url.scheme(), "http" | "https")
        || !url.username().is_empty()
        || url.password().is_some()
    {
        return Err(error("INVALID_REQUEST", "Invalid base URL"));
    }
    url.set_path(&format!("{}/responses", url.path().trim_end_matches('/')));
    url.set_query(None);
    url.set_fragment(None);
    if let Some(query) = caller["http"].get("query") {
        for (key, value) in query
            .as_object()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses query"))?
        {
            url.query_pairs_mut().append_pair(
                key,
                value
                    .as_str()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses query value"))?,
            );
        }
    }
    let mut headers = serde_json::Map::new();
    headers.insert("content-type".into(), json!("application/json"));
    if let Some(values) = caller.get("headers") {
        for (key, value) in values
            .as_object()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid headers"))?
        {
            reqwest::header::HeaderName::from_bytes(key.as_bytes())
                .map_err(|_| error("INVALID_REQUEST", "Invalid headers"))?;
            reqwest::header::HeaderValue::from_str(
                value
                    .as_str()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid headers"))?,
            )
            .map_err(|_| error("INVALID_REQUEST", "Invalid headers"))?;
            headers.insert(key.to_ascii_lowercase(), value.clone());
        }
    }
    if let Some(key) = api_key {
        let value = format!("Bearer {key}");
        reqwest::header::HeaderValue::from_str(&value)
            .map_err(|_| error("INVALID_REQUEST", "Invalid API key"))?;
        headers.insert("authorization".into(), json!(value));
    }
    let mut ws_headers = headers.clone();
    ws_headers.remove("content-length");
    if !xai && caller["model"]["route"]["id"] != "openai-compatible-responses" {
        ws_headers.insert(
            "openai-beta".into(),
            json!("responses_websockets=2026-02-06"),
        );
    }
    let http_url = url.to_string();
    url.set_scheme(if url.scheme() == "https" { "wss" } else { "ws" })
        .map_err(|_| error("INVALID_REQUEST", "Invalid WebSocket URL"))?;
    let mut message = body.clone();
    for key in ["stream", "stream_options", "background"] {
        message.as_object_mut().unwrap().remove(key);
    }
    message["type"] = json!("response.create");
    Ok(
        json!({"http":{"url":http_url,"headers":headers,"body":body},"webSocket":{"url":url.as_str(),"headers":ws_headers,"message":message.to_string(),"rotateAfterMs":if xai {1440000} else {3300000}}}),
    )
}
fn meta_native_tool(value: &Value) -> Result<Value, Error> {
    let invalid = || error("INVALID_REQUEST", "Invalid Meta native tool");
    let object = value.as_object().ok_or_else(invalid)?;
    let (strings, booleans): (&[&str], &[&str]) = match value["type"].as_str() {
        Some("web_search") => (&["search_context_size"], &[]),
        Some("image_generation") => (
            &["size", "output_format", "reasoning_strength"],
            &["enable_image_search", "enable_web_search", "enable_shell"],
        ),
        _ => return Err(invalid()),
    };
    let mut output = json!({"type":value["type"]});
    for key in strings {
        if let Some(value) = object.get(*key) {
            if !value.is_string() {
                return Err(invalid());
            }
            output[*key] = value.clone();
        }
    }
    for key in booleans {
        if let Some(value) = object.get(*key) {
            if !value.is_boolean() {
                return Err(invalid());
            }
            output[*key] = value.clone();
        }
    }
    if value["type"] == "web_search" {
        if let Some(location) = object.get("user_location") {
            if !location.is_object() || location["type"] != "approximate" {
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
            output["user_location"] = mapped;
        }
    }
    Ok(output)
}

fn meta_result_content(part: &Value) -> Result<Value, Error> {
    match part["type"].as_str() {
        Some("text") => Ok(json!({"type":"input_text","text":part["text"]})),
        Some("file")
            if part["mime"]
                .as_str()
                .is_some_and(|mime| mime.starts_with("image/")) =>
        {
            Ok(json!({"type":"input_image","image_url":part["uri"]}))
        }
        Some("file")
            if part["mime"]
                .as_str()
                .is_some_and(|mime| mime.starts_with("video/")) =>
        {
            Ok(json!({"type":"input_video","video_url":part["uri"]}))
        }
        _ => Err(error(
            "INVALID_REQUEST",
            "Unsupported Responses result content",
        )),
    }
}
fn meta_image_item(item: &Value) -> bool {
    item["type"] == "image_generation_call"
        && item["id"].is_string()
        && item.get("status").is_none_or(Value::is_string)
        && item
            .get("result")
            .is_none_or(|value| value.is_null() || value.is_string())
        && item.get("output_format").is_none_or(Value::is_string)
}

fn meta_hosted_result(item: &Value) -> Result<Value, Error> {
    if item["type"] == "image_generation_call" && !meta_image_item(item) {
        return Err(error(
            "PROVIDER_PROTOCOL",
            "Meta returned an invalid image item",
        ));
    }
    if let Some(failure) = item.get("error").filter(|value| !value.is_null()) {
        return Ok(json!({"type":"error","value":failure}));
    }
    if item["type"] != "image_generation_call" {
        return Ok(json!({"type":"json","value":item}));
    }
    let data = item["result"]
        .as_str()
        .filter(|data| !data.is_empty())
        .ok_or_else(|| error("PROVIDER_PROTOCOL", "Meta returned an image without data"))?;
    let bytes = STANDARD
        .decode(data)
        .map_err(|_| error("PROVIDER_PROTOCOL", "Meta returned invalid image base64"))?;
    let mime = match item.get("output_format") {
        Some(format) => format!(
            "image/{}",
            format
                .as_str()
                .ok_or_else(|| error("PROVIDER_PROTOCOL", "Invalid Meta image format"))?
        ),
        None => detect_media_type(&bytes)
            .unwrap_or("application/octet-stream")
            .to_owned(),
    };
    Ok(
        json!({"type":"content","value":[{"type":"file","uri":format!("data:{mime};base64,{data}"),"mime":mime}]}),
    )
}

fn detect_media_type(bytes: &[u8]) -> Option<&'static str> {
    if bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        return Some("image/png");
    }
    if bytes.starts_with(&[0xff, 0xd8, 0xff]) {
        return Some("image/jpeg");
    }
    if bytes.starts_with(b"GIF8") {
        return Some("image/gif");
    }
    if bytes.len() >= 12 && bytes.starts_with(b"RIFF") {
        if &bytes[8..12] == b"WEBP" {
            return Some("image/webp");
        }
        if &bytes[8..12] == b"WAVE" {
            return Some("audio/wav");
        }
    }
    if bytes.starts_with(b"%PDF") {
        return Some("application/pdf");
    }
    if bytes.len() >= 12 && &bytes[4..8] == b"ftyp" {
        let brand = &bytes[8..12];
        let box_end = (u32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) as usize)
            .min(bytes.len());
        let compatible = bytes.get(16..box_end).unwrap_or_default();
        let generic = brand == b"mif1" || brand == b"msf1";
        if brand == b"avif"
            || brand == b"avis"
            || (generic
                && compatible
                    .chunks_exact(4)
                    .any(|brand| brand == b"avif" || brand == b"avis"))
        {
            return Some("image/avif");
        }
        if generic
            || [b"heic", b"heix", b"hevc", b"hevx"]
                .iter()
                .any(|value| brand == *value)
        {
            return Some("image/heic");
        }
        if brand == b"qt  " {
            return Some("video/quicktime");
        }
        if brand == b"M4A " {
            return Some("audio/mp4");
        }
        return Some("video/mp4");
    }
    if bytes.starts_with(&[0x1a, 0x45, 0xdf, 0xa3]) {
        return Some("video/webm");
    }
    if bytes.starts_with(b"ID3") {
        return Some("audio/mpeg");
    }
    if bytes.len() >= 2 && bytes[0] == 0xff && bytes[1] & 0xe0 == 0xe0 {
        return Some(if bytes[1] & 0x06 == 0 {
            "audio/aac"
        } else {
            "audio/mpeg"
        });
    }
    if bytes.starts_with(b"OggS") {
        return Some("audio/ogg");
    }
    if bytes.starts_with(b"fLaC") {
        return Some("audio/flac");
    }
    None
}

fn xai_replay_item(item: &Value) -> bool {
    if !matches!(
        item["type"].as_str(),
        Some(
            "x_search_call" | "web_search_call" | "image_generation_call" | "code_interpreter_call"
        )
    ) || !item["id"].is_string()
    {
        return false;
    }
    if !item.get("status").is_none_or(Value::is_string) {
        return false;
    }
    if matches!(
        item["type"].as_str(),
        Some("x_search_call" | "web_search_call")
    ) {
        return item
            .get("action")
            .is_none_or(|action| action.is_null() || action.is_object());
    }
    if item["type"] == "code_interpreter_call" {
        return ["code", "container_id"]
            .iter()
            .all(|key| item.get(*key).is_none_or(Value::is_string));
    }
    true
}

fn namespace(caller: &Value) -> &str {
    caller["model"]["route"]["providerMetadataKey"]
        .as_str()
        .or_else(|| {
            if caller["model"]["route"]["id"] == "openai-compatible-responses" {
                Some("openresponses")
            } else {
                caller["model"]["provider"].as_str()
            }
        })
        .unwrap_or("openai")
}
pub(crate) fn transport_caller(prepared: &Value, caller: &Value) -> Value {
    json!({"model":{"id":caller["model"]["id"],"provider":namespace(caller),"compatibility":{"supportsUsageInStreaming":false}},"prompt":"","headers":prepared["http"]["headers"],"includeRaw":caller["includeRaw"] == true})
}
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
    if caller["model"]["route"]["id"] == "meta-responses"
        && caller
            .get("transport")
            .is_some_and(|transport| transport != "http")
    {
        return Err(error("INVALID_REQUEST", "Unsupported Responses transport"));
    }
    if caller["transport"] == "websocket" {
        return websocket(base_url, api_key, caller, timeout, on_event).await;
    }
    if caller
        .get("transport")
        .is_some_and(|transport| transport != "http")
    {
        return Err(error("INVALID_REQUEST", "Unsupported Responses transport"));
    }
    let mut caller = caller.clone();
    if !caller["model"].is_object() {
        return Err(error("INVALID_REQUEST", "Missing model"));
    }
    if !matches!(
        caller["model"]["route"]["id"].as_str(),
        Some(
            "openai-responses" | "xai-responses" | "openai-compatible-responses" | "meta-responses"
        )
    ) {
        caller["model"]["route"] = json!({"id":"openai-responses"});
    }
    crate::openai_chat::stream_mode(base_url, api_key, &caller, timeout, on_event, false).await
}

#[derive(Default)]
struct Tool {
    id: String,
    name: String,
    arguments: String,
}
pub(crate) struct Parser {
    pub(crate) events: Vec<Value>,
    namespace: String,
    xai: bool,
    hosted: bool,
    meta: bool,
    output_items: BTreeMap<u64, String>,
    completed_items: BTreeSet<String>,
    raw: bool,
    started: bool,
    terminal: bool,
    active: Option<String>,
    message_phases: BTreeMap<String, Value>,
    open_text: BTreeSet<String>,
    closed_text: BTreeSet<String>,
    tools: BTreeMap<String, Tool>,
    completed_tools: BTreeSet<String>,
    hosted_done: BTreeSet<String>,
    reasoning_items: BTreeMap<String, Value>,
    reasoning_open: BTreeSet<String>,
    reasoning_closed: BTreeSet<String>,
    reasoning_delta: BTreeSet<String>,
    reasoning_done: BTreeSet<String>,
    text_bytes: usize,
    has_calls: bool,
}
impl Parser {
    pub(crate) fn new(raw: bool, namespace: &str, xai: bool, hosted: bool, meta: bool) -> Self {
        Self {
            events: Vec::new(),
            namespace: namespace.into(),
            xai,
            hosted,
            meta,
            output_items: BTreeMap::new(),
            completed_items: BTreeSet::new(),
            raw,
            started: false,
            terminal: false,
            active: None,
            message_phases: BTreeMap::new(),
            open_text: BTreeSet::new(),
            closed_text: BTreeSet::new(),
            tools: BTreeMap::new(),
            completed_tools: BTreeSet::new(),
            hosted_done: BTreeSet::new(),
            reasoning_items: BTreeMap::new(),
            reasoning_open: BTreeSet::new(),
            reasoning_closed: BTreeSet::new(),
            reasoning_delta: BTreeSet::new(),
            reasoning_done: BTreeSet::new(),
            text_bytes: 0,
            has_calls: false,
        }
    }
    fn metadata(&self, id: &str) -> Value {
        let mut metadata = json!({"itemId":id});
        if let Some(phase) = self.message_phases.get(id) {
            metadata["phase"] = phase.clone();
        }
        json!({self.namespace.clone():metadata})
    }
    fn reasoning_metadata(&self, item: &Value) -> Value {
        json!({self.namespace.clone():{"itemId":item["id"],"reasoningEncryptedContent":item.get("encrypted_content").cloned().unwrap_or(Value::Null)}})
    }
    fn reasoning_start(&mut self, item_id: &str, index: u64) -> bool {
        let fragment = format!("{item_id}:{index}");
        if self.reasoning_closed.contains(&fragment) || !self.reasoning_items.contains_key(item_id)
        {
            return false;
        }
        if self.reasoning_open.contains(&fragment) {
            return true;
        }
        let prefix = format!("{item_id}:");
        let prior: Vec<_> = self
            .reasoning_open
            .iter()
            .filter(|id| id.starts_with(&prefix))
            .cloned()
            .collect();
        for id in prior {
            self.reasoning_open.remove(&id);
            self.reasoning_closed.insert(id.clone());
            self.events.push(
                json!({"type":"reasoning-end","id":id,"providerMetadata":self.metadata(item_id)}),
            );
        }
        self.start();
        self.events.push(json!({"type":"reasoning-start","id":fragment,"providerMetadata":self.reasoning_metadata(&self.reasoning_items[item_id])}));
        self.reasoning_open.insert(fragment);
        true
    }
    fn reasoning_finish(&mut self, item: &Value) -> Result<(), Error> {
        let Some(id) = item["id"].as_str() else {
            return Ok(());
        };
        if self.reasoning_done.contains(id) {
            return Ok(());
        }
        let summary: Vec<_> = item["summary"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|part| part["text"].as_str())
            .collect();
        let joined = summary.iter().filter_map(|text| *text).collect::<String>();
        if joined.len() > TEXT_LIMIT {
            return Err(error("LIMIT_EXCEEDED", "Provider text exceeds the limit"));
        }
        let metadata = self.reasoning_metadata(item);
        if self.reasoning_items.remove(id).is_some() {
            let prefix = format!("{id}:");
            let fragments: Vec<_> = self
                .reasoning_open
                .iter()
                .filter(|fragment| fragment.starts_with(&prefix))
                .cloned()
                .collect();
            let count = self
                .reasoning_open
                .iter()
                .chain(self.reasoning_closed.iter())
                .filter(|fragment| fragment.starts_with(&prefix))
                .count();
            for fragment in fragments {
                let index = fragment
                    .strip_prefix(&prefix)
                    .and_then(|index| index.parse::<usize>().ok())
                    .unwrap_or(0);
                let text = if count == 1 {
                    Some(joined.as_str())
                } else {
                    summary.get(index).copied().flatten()
                };
                let mut end =
                    json!({"type":"reasoning-end","id":fragment,"providerMetadata":metadata});
                if let Some(text) = text.filter(|text| !text.is_empty()) {
                    end["text"] = json!(text);
                }
                self.events.push(end);
                self.reasoning_open.remove(&fragment);
                self.reasoning_closed.insert(fragment);
            }
        } else {
            self.start();
            self.events
                .push(json!({"type":"reasoning-start","id":id,"providerMetadata":metadata}));
            let mut end = json!({"type":"reasoning-end","id":id,"providerMetadata":metadata});
            if !joined.is_empty() {
                end["text"] = json!(joined);
            }
            self.events.push(end);
        }
        self.reasoning_done.insert(id.into());
        Ok(())
    }
    fn hosted_tool(&mut self, item: &Value) -> Result<(), Error> {
        if !self.hosted {
            return Ok(());
        }
        if self.meta
            && !matches!(
                item["type"].as_str(),
                Some("web_search_call" | "image_generation_call")
            )
        {
            return Ok(());
        }
        let Some(id) = item["id"].as_str() else {
            return Ok(());
        };
        if !self.hosted_done.insert(id.into()) {
            return Ok(());
        }
        let (name, input) = match item["type"].as_str() {
            Some("web_search_call") => (
                "web_search",
                if self.meta {
                    item.get("action")
                        .filter(|value| !value.is_null())
                        .cloned()
                        .unwrap_or(json!({}))
                } else {
                    item["action"].clone()
                },
            ),
            Some("x_search_call") if self.xai => (
                "x_search",
                item.get("action")
                    .filter(|value| !value.is_null())
                    .cloned()
                    .unwrap_or(json!({})),
            ),
            Some("image_generation_call") if self.xai || self.meta => {
                ("image_generation", json!({}))
            }
            Some("computer_call") => ("computer_use", item["action"].clone()),
            Some("code_interpreter_call") => {
                let mut input = json!({});
                for key in ["code", "container_id"] {
                    if let Some(value) = item.get(key) {
                        input[key] = value.clone();
                    }
                }
                ("code_interpreter", input)
            }
            _ => return Ok(()),
        };
        let result = if self.meta {
            meta_hosted_result(item)?
        } else {
            json!({"type":"json","value":item})
        };
        self.start();
        self.events.push(json!({"type":"tool-call","id":id,"name":name,"input":input,"providerExecuted":true,"providerMetadata":self.metadata(id)}));
        self.events.push(json!({"type":"tool-result","id":id,"name":name,"result":result,"providerExecuted":true,"providerMetadata":self.metadata(id)}));
        Ok(())
    }
    fn start(&mut self) {
        if !self.started {
            self.events.push(json!({"type":"step-start","index":0}));
            self.started = true;
        }
    }
    fn close_text(&mut self, id: &str, text: Option<String>) {
        if self.open_text.remove(id) {
            let mut end = json!({"type":"text-end","id":id,"providerMetadata":self.metadata(id)});
            if let Some(text) = text {
                end["text"] = json!(text);
            }
            self.events.push(end);
        }
        self.closed_text.insert(id.into());
        if self.active.as_deref() == Some(id) {
            self.active = None;
        }
    }
    fn complete_tool(&mut self, item_id: &str, final_item: Option<&Value>) -> Result<(), Error> {
        if self.completed_tools.contains(item_id) {
            return Ok(());
        }
        let Some(mut tool) = self.tools.remove(item_id) else {
            return Ok(());
        };
        if let Some(arguments) = final_item.and_then(|item| item["arguments"].as_str()) {
            tool.arguments = arguments.into();
        }
        if tool.name.is_empty() || tool.id.is_empty() {
            return Err(error(
                "PROVIDER_PROTOCOL",
                "Incomplete Responses tool identity",
            ));
        }
        let input: Value = if tool.arguments.is_empty() {
            json!({})
        } else {
            serde_json::from_str(&tool.arguments)
                .map_err(|_| error("PROVIDER_PROTOCOL", "Invalid Responses tool arguments"))?
        };
        self.events.push(json!({"type":"tool-input-end","id":tool.id,"name":tool.name,"providerMetadata":self.metadata(item_id)}));
        self.events.push(json!({"type":"tool-call","id":tool.id,"name":tool.name,"providerMetadata":self.metadata(item_id),"input":input}));
        self.has_calls = true;
        self.completed_tools.insert(item_id.into());
        Ok(())
    }
    pub(crate) fn frame(&mut self, data: &[u8]) -> Result<bool, Error> {
        if data.is_empty() {
            return Ok(false);
        }
        if data == b"[DONE]" {
            return Ok(false);
        }
        let event: Value = serde_json::from_slice(data)
            .map_err(|_| error("PROVIDER_PROTOCOL", "Invalid Responses stream event"))?;
        if self.raw {
            self.events.push(json!({"type":"raw","data":event}));
        }
        self.event(event)
    }
    fn event(&mut self, event: Value) -> Result<bool, Error> {
        if self.terminal {
            return Ok(false);
        }
        let kind = event["type"].as_str().unwrap_or("");
        let untyped_xai_error = self.xai && kind.is_empty() && event["error"].is_object();
        if matches!(kind, "error" | "response.failed") || untyped_xai_error {
            let failure = if event["response"]["error"].is_object() {
                json!({"error":event["response"]["error"]})
            } else {
                event.clone()
            };
            let status = event["status"]
                .as_u64()
                .filter(|status| (100..600).contains(status))
                .map(|status| status as u16);
            let mut failure =
                crate::openai_chat::classify_failure(status, &failure.to_string(), None, None);
            if untyped_xai_error && event["error"]["type"] == "api_error" {
                failure.reason = "ProviderInternal".into();
                failure.is_retryable = true;
            }
            if let Some(code) = &failure.provider_code {
                failure.message = format!("{code}: {}", failure.message);
            }
            return Err(failure);
        }
        if self.meta
            && matches!(
                kind,
                "response.output_item.added" | "response.output_item.done"
            )
        {
            if let Some(id) = event["item"]["id"].as_str() {
                if let Some(index) = event["output_index"].as_u64() {
                    self.output_items.insert(index, id.into());
                }
                if kind == "response.output_item.done" && !self.completed_items.insert(id.into()) {
                    return Ok(false);
                }
            }
        }
        match kind {
            "response.output_item.added" => {
                let item = &event["item"];
                let Some(id) = item["id"].as_str() else {
                    return Ok(false);
                };
                match item["type"].as_str() {
                    Some("message") => {
                        if let Some(phase) = item.get("phase").filter(|phase| phase.is_string()) {
                            self.message_phases.insert(id.into(), phase.clone());
                        }
                        if let Some(previous) =
                            self.active.clone().filter(|previous| previous != id)
                        {
                            self.close_text(&previous, None);
                        }
                        if !self.closed_text.contains(id) {
                            self.active = Some(id.into());
                        }
                    }
                    Some("reasoning") => {
                        if !self.reasoning_items.contains_key(id)
                            && !self.reasoning_done.contains(id)
                        {
                            self.reasoning_items.insert(id.into(), item.clone());
                            self.reasoning_start(id, 0);
                        }
                    }
                    Some("function_call") => {
                        if self.tools.contains_key(id) || self.completed_tools.contains(id) {
                            return Ok(false);
                        }
                        let Some(call_id) = item["call_id"].as_str().filter(|id| !id.is_empty())
                        else {
                            return Ok(false);
                        };
                        let name = item["name"].as_str().unwrap_or("");
                        self.start();
                        self.events.push(json!({"type":"tool-input-start","id":call_id,"name":name,"providerMetadata":self.metadata(id)}));
                        self.tools.insert(
                            id.into(),
                            Tool {
                                id: call_id.into(),
                                name: name.into(),
                                arguments: item["arguments"].as_str().unwrap_or("").into(),
                            },
                        );
                    }
                    _ => {}
                }
            }
            "response.output_text.delta" => {
                let id = event["item_id"]
                    .as_str()
                    .or(self.active.as_deref())
                    .unwrap_or("text-0")
                    .to_owned();
                if self.closed_text.contains(&id)
                    || self.active.as_ref().is_some_and(|active| active != &id)
                {
                    return Ok(false);
                }
                let text = event["delta"]
                    .as_str()
                    .ok_or_else(|| error("PROVIDER_PROTOCOL", "Invalid Responses text delta"))?;
                if text.is_empty() {
                    return Ok(false);
                }
                if text.len() > TEXT_LIMIT.saturating_sub(self.text_bytes) {
                    return Err(error("LIMIT_EXCEEDED", "Provider text exceeds the limit"));
                }
                self.text_bytes += text.len();
                self.start();
                self.active = Some(id.clone());
                if self.open_text.insert(id.clone()) {
                    self.events.push(
                        json!({"type":"text-start","id":id,"providerMetadata":self.metadata(&id)}),
                    );
                }
                self.events
                    .push(json!({"type":"text-delta","id":id,"text":text}));
            }
            "response.reasoning_summary_part.added"
            | "response.reasoning_text.delta"
            | "response.reasoning_summary_text.delta"
            | "response.reasoning_summary_text.done"
            | "response.reasoning_summary_part.done" => {
                if kind == "response.reasoning_summary_part.done" {
                    return Ok(false);
                }
                let Some(id) = event["item_id"].as_str() else {
                    return Ok(false);
                };
                let index = event["summary_index"].as_u64().unwrap_or(0);
                let fragment = format!("{id}:{index}");
                if !self.reasoning_start(id, index) {
                    return Ok(false);
                }
                let text = match kind {
                    "response.reasoning_summary_text.delta" | "response.reasoning_text.delta" => {
                        event["delta"].as_str()
                    }
                    "response.reasoning_summary_text.done"
                        if !self.reasoning_delta.contains(&fragment) =>
                    {
                        event["text"].as_str()
                    }
                    _ => None,
                };
                if let Some(text) = text.filter(|text| !text.is_empty()) {
                    if text.len() > TEXT_LIMIT.saturating_sub(self.text_bytes) {
                        return Err(error("LIMIT_EXCEEDED", "Provider text exceeds the limit"));
                    }
                    self.text_bytes += text.len();
                    self.reasoning_delta.insert(fragment.clone());
                    self.events
                        .push(json!({"type":"reasoning-delta","id":fragment,"text":text}));
                }
                if kind == "response.reasoning_summary_part.done" {
                    self.reasoning_open.remove(&fragment);
                    self.reasoning_closed.insert(fragment.clone());
                    let mut end = json!({"type":"reasoning-end","id":fragment,"providerMetadata":self.metadata(id)});
                    if let Some(text) = event["part"]["text"].as_str() {
                        end["text"] = json!(text);
                    }
                    self.events.push(end);
                }
            }
            "response.function_call_arguments.delta" | "response.function_call_arguments.done" => {
                let Some(item_id) = event["item_id"].as_str() else {
                    return Ok(false);
                };
                let Some(tool) = self.tools.get_mut(item_id) else {
                    return Ok(false);
                };
                let delta = if kind.ends_with(".done") {
                    let Some(final_input) = event["arguments"].as_str() else {
                        return Ok(false);
                    };
                    if !final_input.starts_with(&tool.arguments) {
                        tool.arguments = final_input.into();
                        return Ok(false);
                    }
                    final_input[tool.arguments.len()..].to_owned()
                } else {
                    event["delta"].as_str().unwrap_or("").to_owned()
                };
                if !delta.is_empty() {
                    tool.arguments.push_str(&delta);
                    self.events.push(json!({"type":"tool-input-delta","id":tool.id,"name":tool.name,"text":delta,"input":crate::openai_chat::partial_input(&tool.arguments)}));
                }
            }
            "response.output_item.done" => {
                let item = &event["item"];
                let Some(id) = item["id"].as_str() else {
                    return Ok(false);
                };
                match item["type"].as_str() {
                    Some("web_search_call" | "computer_call" | "code_interpreter_call") => {
                        self.hosted_tool(item)?
                    }
                    Some("x_search_call" | "image_generation_call") if self.xai || self.meta => {
                        self.hosted_tool(item)?
                    }
                    Some("reasoning") => self.reasoning_finish(item)?,
                    Some("function_call") => self.complete_tool(id, Some(item))?,
                    Some("message") => {
                        if let Some(phase) = item.get("phase").filter(|phase| phase.is_string()) {
                            self.message_phases.insert(id.into(), phase.clone());
                        }
                        let text = item["content"]
                            .as_array()
                            .map(|parts| {
                                parts
                                    .iter()
                                    .filter_map(|part| part["text"].as_str())
                                    .collect::<String>()
                            })
                            .filter(|text| !text.is_empty());
                        if text.as_ref().is_some_and(|text| text.len() > TEXT_LIMIT) {
                            return Err(error("LIMIT_EXCEEDED", "Provider text exceeds the limit"));
                        }
                        if text.is_some()
                            && !self.open_text.contains(id)
                            && !self.closed_text.contains(id)
                        {
                            self.start();
                            self.open_text.insert(id.into());
                            self.events.push(json!({"type":"text-start","id":id,"providerMetadata":self.metadata(id)}));
                        }
                        self.close_text(id, text);
                        if self.meta {
                            let annotations: Vec<_> = item["content"]
                                .as_array()
                                .into_iter()
                                .flatten()
                                .flat_map(|part| {
                                    part["annotations"]
                                        .as_array()
                                        .into_iter()
                                        .flatten()
                                        .cloned()
                                })
                                .collect();
                            if !annotations.is_empty() {
                                if let Some(end) = self
                                    .events
                                    .last_mut()
                                    .filter(|end| end["type"] == "text-end" && end["id"] == id)
                                {
                                    end["providerMetadata"][&self.namespace]["annotations"] =
                                        json!(annotations);
                                }
                            }
                        }
                    }
                    _ => {}
                }
            }
            "response.completed" | "response.incomplete" => {
                if kind == "response.completed" {
                    if self.meta {
                        for (index, item) in event["response"]["output"]
                            .as_array()
                            .into_iter()
                            .flatten()
                            .enumerate()
                        {
                            let Some(id) = item["id"].as_str() else {
                                continue;
                            };
                            if self.completed_items.contains(id)
                                || self
                                    .output_items
                                    .get(&(index as u64))
                                    .is_some_and(|id| self.completed_items.contains(id))
                            {
                                continue;
                            }
                            self.event(json!({"type":"response.output_item.done","item":item,"output_index":index}))?;
                        }
                    }
                    for item in event["response"]["output"]
                        .as_array()
                        .into_iter()
                        .flatten()
                        .filter(|item| item["type"] == "function_call")
                    {
                        if let Some(id) = item["id"].as_str() {
                            self.complete_tool(id, Some(item))?;
                        }
                    }
                    let pending: Vec<_> = self.tools.keys().cloned().collect();
                    for id in pending {
                        self.complete_tool(&id, None)?;
                    }
                }
                let pending_reasoning: Vec<_> = self.reasoning_items.values().cloned().collect();
                for item in pending_reasoning {
                    self.reasoning_finish(&item)?;
                }
                let open: Vec<_> = self.open_text.iter().cloned().collect();
                for id in open {
                    self.close_text(&id, None);
                }
                self.start();
                let raw_reason = event["response"]["incomplete_details"]["reason"].as_str();
                let normalized = match raw_reason {
                    Some("max_output_tokens") => "length",
                    Some("content_filter") => "content-filter",
                    _ if self.has_calls => "tool-calls",
                    None if kind == "response.completed" => "stop",
                    _ => "unknown",
                };
                let mut reason = json!({"normalized":normalized});
                if let Some(raw) = raw_reason {
                    reason["raw"] = json!(raw);
                }
                let mut finish = json!({"type":"finish","reason":reason});
                let mut step = json!({"type":"step-finish","index":0,"reason":reason});
                if let Some(raw) = event["response"]
                    .get("usage")
                    .filter(|usage| usage.is_object())
                {
                    let mut mapped = json!({});
                    for (source, target) in [
                        ("input_tokens", "prompt_tokens"),
                        ("output_tokens", "completion_tokens"),
                        ("cost", "cost"),
                    ] {
                        if let Some(value) = raw.get(source) {
                            mapped[target] = value.clone();
                        }
                    }
                    if let Some(details) = raw.get("input_tokens_details") {
                        mapped["prompt_tokens_details"] = details.clone();
                    }
                    if let Some(details) = raw.get("output_tokens_details") {
                        mapped["completion_tokens_details"] = details.clone();
                    }
                    let mut usage =
                        crate::openai_chat::usage_value(&mapped, &self.namespace, &event);
                    if let Some(total) = raw["total_tokens"].as_u64() {
                        usage["totalTokens"] = json!(total);
                    }
                    if let Some(cost) = raw.get("cost").filter(|cost| {
                        cost.as_f64()
                            .is_some_and(|value| value.is_finite() && value >= 0.0)
                    }) {
                        usage["cost"] = cost.clone();
                    }
                    usage["providerMetadata"] = json!({self.namespace.clone():raw});
                    step["usage"] = usage.clone();
                    finish["usage"] = usage;
                }
                let mut metadata = json!({});
                for (source, target) in [("id", "responseId"), ("service_tier", "serviceTier")] {
                    if let Some(value) = event["response"][source].as_str() {
                        metadata[target] = json!(value);
                    }
                }
                if !metadata.as_object().unwrap().is_empty() {
                    let metadata = json!({self.namespace.clone():metadata});
                    step["providerMetadata"] = metadata.clone();
                    finish["providerMetadata"] = metadata;
                }
                self.events.extend([step, finish]);
                self.terminal = true;
            }
            _ => {}
        }
        Ok(false)
    }
    pub(crate) fn finish(self) -> Result<Vec<Value>, Error> {
        if !self.terminal {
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

/// Prepare a stateless channel continuation from the previous exchange facts.
pub fn prepare_continuation(
    previous_create: &Value,
    previous_frames: &[Value],
    next_create: &Value,
) -> Result<Value, Error> {
    let mut next = next_create
        .as_object()
        .cloned()
        .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses continuation request"))?;
    next.remove("previous_response_id");
    let full = || json!({"mode":"full","message":Value::Object(next.clone()).to_string()});
    let Some(previous) = previous_create.as_object() else {
        return Ok(full());
    };
    let mut done = Vec::new();
    let mut response = None;
    for frame in previous_frames {
        if frame["type"] == "response.output_item.done" && frame["item"].is_object() {
            done.push(frame["item"].clone());
        }
        if frame["type"] == "response.completed" {
            response = Some(&frame["response"]);
        }
    }
    let Some(response) = response else {
        return Ok(full());
    };
    let Some(response_id) = response["id"].as_str().filter(|id| !id.trim().is_empty()) else {
        return Ok(full());
    };
    let Some(old_input) = previous.get("input").and_then(Value::as_array) else {
        return Ok(full());
    };
    let Some(new_input) = next.get("input").and_then(Value::as_array) else {
        return Ok(full());
    };
    let invariant = |object: &serde_json::Map<String, Value>| {
        object
            .iter()
            .filter(|(key, _)| !matches!(key.as_str(), "type" | "input" | "previous_response_id"))
            .map(|(key, value)| (key.clone(), value.clone()))
            .collect::<serde_json::Map<_, _>>()
    };
    if invariant(previous) != invariant(&next) {
        return Ok(full());
    }
    let output = response["output"]
        .as_array()
        .filter(|output| !output.is_empty())
        .map(|output| {
            output
                .iter()
                .map(|item| {
                    if item["type"] == "reasoning" && item["id"].is_string() {
                        return done
                            .iter()
                            .find(|done| done["type"] == "reasoning" && done["id"] == item["id"])
                            .unwrap_or(item)
                            .clone();
                    }
                    item.clone()
                })
                .collect::<Vec<_>>()
        })
        .unwrap_or(done);
    let baseline: Vec<_> = old_input.iter().chain(output.iter()).collect();
    if new_input.len() <= baseline.len()
        || !baseline
            .iter()
            .zip(new_input)
            .all(|(old, new)| comparable(old) == comparable(new))
    {
        return Ok(full());
    }
    let delta = new_input[baseline.len()..].to_vec();
    next.insert("input".into(), json!(delta));
    next.insert("previous_response_id".into(), json!(response_id));
    Ok(json!({"mode":"incremental","message":Value::Object(next).to_string()}))
}
fn comparable(value: &Value) -> Value {
    match value["type"].as_str() {
        Some("function_call") => {
            let arguments = value["arguments"]
                .as_str()
                .and_then(|arguments| serde_json::from_str::<Value>(arguments).ok())
                .unwrap_or_else(|| value["arguments"].clone());
            json!({"type":"function_call","call_id":value["call_id"],"name":value["name"],"arguments":arguments})
        }
        Some("reasoning") => {
            let mut item = json!({"type":"reasoning"});
            for key in ["summary", "encrypted_content"] {
                if let Some(value) = value.get(key) {
                    item[key] = value.clone();
                }
            }
            item
        }
        Some("message") if value["role"] == "assistant" => {
            let content = value["content"].as_array().map(|parts| {
                parts
                    .iter()
                    .map(|part| {
                        if part["type"] == "output_text" {
                            json!({"type":"output_text","text":part["text"]})
                        } else {
                            part.clone()
                        }
                    })
                    .collect::<Vec<_>>()
            });
            let mut item = json!({"role":"assistant","content":content.map(Value::Array).unwrap_or_else(|| value["content"].clone())});
            if let Some(phase) = value.get("phase") {
                item["phase"] = phase.clone();
            }
            item
        }
        _ => value.clone(),
    }
}

async fn websocket<F>(
    base_url: &str,
    api_key: Option<&str>,
    caller: &Value,
    timeout: Duration,
    mut on_event: F,
) -> Result<(), Error>
where
    F: FnMut(&Value) -> ControlFlow<()> + Send,
{
    use futures_util::{SinkExt, StreamExt};
    use tokio_tungstenite::tungstenite::{
        client::IntoClientRequest,
        protocol::{Message, WebSocketConfig},
    };
    let prepared = prepare_request(base_url, api_key, caller)?;
    let ws = &prepared["webSocket"];
    let xai = caller["model"]["route"]["id"] == "xai-responses";
    let create = if let Some(continuation) = caller
        .get("continuation")
        .filter(|_| !xai || prepared["http"]["body"]["store"] != false)
    {
        let frames = continuation["previous_frames"]
            .as_array()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid Responses continuation frames"))?;
        let next: Value = serde_json::from_str(ws["message"].as_str().unwrap())
            .map_err(|_| error("INVALID_REQUEST", "Invalid Responses create"))?;
        prepare_continuation(&continuation["previous_create"], frames, &next)?
    } else {
        json!({"mode":"full","message":ws["message"]})
    };
    let incremental = create["mode"] == "incremental";
    let message = if xai && incremental {
        let mut message: Value = serde_json::from_str(create["message"].as_str().unwrap())
            .map_err(|_| error("INVALID_REQUEST", "Invalid Responses create"))?;
        message.as_object_mut().unwrap().remove("instructions");
        message.to_string()
    } else {
        create["message"].as_str().unwrap().to_owned()
    };
    let url = reqwest::Url::parse(ws["url"].as_str().unwrap())
        .map_err(|_| error("INVALID_REQUEST", "Invalid WebSocket URL"))?;
    // The existing dependency exposes a plain handshake only. Reject wss before
    // opening a socket rather than ever sending credentials over plaintext.
    if url.scheme() != "ws" {
        return Err(error(
            "INVALID_REQUEST",
            "TLS WebSocket transport is unavailable",
        ));
    }
    let mut request = url
        .as_str()
        .into_client_request()
        .map_err(|_| error("INVALID_REQUEST", "Invalid WebSocket URL"))?;
    for (name, value) in ws["headers"].as_object().unwrap() {
        request.headers_mut().insert(
            http::header::HeaderName::from_bytes(name.as_bytes())
                .map_err(|_| error("INVALID_REQUEST", "Invalid headers"))?,
            http::header::HeaderValue::from_str(value.as_str().unwrap())
                .map_err(|_| error("INVALID_REQUEST", "Invalid headers"))?,
        );
    }
    let credential = api_key.map(str::to_owned).or_else(|| {
        ws["headers"]["authorization"]
            .as_str()
            .and_then(|value| value.strip_prefix("Bearer "))
            .map(str::to_owned)
    });
    let execute = async {
        let tcp = tokio::net::TcpStream::connect((
            url.host_str()
                .ok_or_else(|| error("INVALID_REQUEST", "Missing WebSocket host"))?,
            url.port_or_known_default().unwrap_or(80),
        ))
        .await
        .map_err(|_| error("PROVIDER_FAILED", "WebSocket connection failed"))?;
        let config = WebSocketConfig::default()
            .max_message_size(Some(crate::openai_chat::EVENT_LIMIT))
            .max_frame_size(Some(crate::openai_chat::EVENT_LIMIT));
        let (mut socket, _) =
            tokio_tungstenite::client_async_with_config(request, tcp, Some(config))
                .await
                .map_err(|_| error("PROVIDER_FAILED", "WebSocket handshake failed"))?;
        socket
            .send(Message::Text(message.into()))
            .await
            .map_err(|_| error("PROVIDER_FAILED", "WebSocket send failed"))?;
        let mut parser = Parser::new(
            caller["includeRaw"] == true,
            namespace(caller),
            caller["model"]["route"]["id"] == "xai-responses",
            caller["model"]["route"]["id"] != "openai-compatible-responses",
            caller["model"]["route"]["id"] == "meta-responses",
        );
        let mut emitted = 0;
        let mut body_bytes = 0usize;
        while let Some(frame) = socket.next().await {
            let frame = frame.map_err(|_| error("PROVIDER_PROTOCOL", "Invalid WebSocket frame"))?;
            let bytes = match &frame {
                Message::Text(text) => text.as_bytes(),
                Message::Binary(bytes) => bytes.as_ref(),
                Message::Ping(_) | Message::Pong(_) => continue,
                Message::Close(_) => break,
                _ => continue,
            };
            if bytes.len() > crate::openai_chat::BODY_LIMIT.saturating_sub(body_bytes) {
                return Err(error(
                    "LIMIT_EXCEEDED",
                    "Provider response body exceeds the limit",
                ));
            }
            body_bytes += bytes.len();
            if let Err(mut failure) = parser.frame(bytes) {
                if incremental
                    && failure.provider_code.as_deref() == Some("previous_response_not_found")
                {
                    failure.reason = "Transport".into();
                    failure.transport = Some("websocket".into());
                    failure.operation = Some("read".into());
                    failure.phase = Some("receive".into());
                    failure.delivery = Some("rejected".into());
                    failure.recovery = Some("retry-full".into());
                }
                let _ = socket.send(Message::Close(None)).await;
                return Err(crate::openai_chat::guard_credential(
                    failure,
                    credential.as_deref(),
                ));
            }
            if crate::openai_chat::publish(&parser.events, &mut emitted, &mut on_event) {
                let _ = socket.send(Message::Close(None)).await;
                return Ok(());
            }
            if parser.terminal {
                let _ = socket.send(Message::Close(None)).await;
                break;
            }
        }
        let events = parser.finish().map_err(|failure| {
            crate::openai_chat::guard_credential(failure, credential.as_deref())
        })?;
        crate::openai_chat::publish(&events, &mut emitted, &mut on_event);
        Ok(())
    };
    tokio::time::timeout(timeout, execute)
        .await
        .map_err(|_| error("PROVIDER_FAILED", "WebSocket request timed out"))?
}
