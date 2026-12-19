//! Native OpenAI Chat text generation over HTTP and SSE.
use futures_util::StreamExt;
use serde_json::{json, Value};
use std::{collections::BTreeMap, fmt, ops::ControlFlow, time::Duration};

pub(crate) const EVENT_LIMIT: usize = 64 * 1024;
pub(crate) const BODY_LIMIT: usize = 1024 * 1024;
pub(crate) const TEXT_LIMIT: usize = 64 * 1024;

#[derive(Debug)]
pub struct Error {
    pub code: String,
    pub message: String,
    details: Box<ErrorDetails>,
}
#[derive(Debug)]
pub struct ErrorDetails {
    pub reason: String,
    pub classification: Option<String>,
    pub provider_code: Option<String>,
    pub status: Option<u16>,
    pub is_retryable: bool,
    pub retry_after_ms: Option<u64>,
    pub safe_body: Option<Value>,
    pub transport: Option<String>,
    pub operation: Option<String>,
    pub phase: Option<String>,
    pub delivery: Option<String>,
    pub recovery: Option<String>,
}
impl std::ops::Deref for Error {
    type Target = ErrorDetails;
    fn deref(&self) -> &Self::Target {
        &self.details
    }
}
impl std::ops::DerefMut for Error {
    fn deref_mut(&mut self) -> &mut Self::Target {
        &mut self.details
    }
}
impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.message)
    }
}
impl std::error::Error for Error {}
pub(crate) fn error(code: &str, message: &str) -> Error {
    Error {
        code: code.into(),
        message: message.into(),
        details: Box::new(ErrorDetails {
            reason: match code {
                "INVALID_REQUEST" => "InvalidRequest",
                "PROVIDER_PROTOCOL" => "InvalidProviderOutput",
                _ => "UnknownProvider",
            }
            .into(),
            classification: None,
            provider_code: None,
            status: None,
            is_retryable: code == "PROVIDER_FAILED",
            retry_after_ms: None,
            safe_body: None,
            transport: None,
            operation: None,
            phase: None,
            delivery: None,
            recovery: None,
        }),
    }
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
    stream_mode(base_url, api_key, caller, timeout, on_event, false).await
}
pub(crate) async fn stream_mode<F>(
    base_url: &str,
    api_key: Option<&str>,
    caller: &Value,
    timeout: Duration,
    mut on_event: F,
    mistral: bool,
) -> Result<(), Error>
where
    F: FnMut(&Value) -> ControlFlow<()> + Send,
{
    let responses = matches!(
        caller["model"]["route"]["id"].as_str(),
        Some(
            "openai-responses" | "xai-responses" | "openai-compatible-responses" | "meta-responses"
        )
    );
    let meta_responses = caller["model"]["route"]["id"] == "meta-responses";
    let xai_responses = caller["model"]["route"]["id"] == "xai-responses";
    let hosted_responses = caller["model"]["route"]["id"] != "openai-compatible-responses";
    let response_request = responses
        .then(|| crate::openai_responses::prepare_request(base_url, api_key, caller))
        .transpose()?;
    let alibaba_messages = caller["model"]["route"]["id"] == "alibaba-messages";
    let zai_messages = caller["model"]["route"]["id"] == "zai-coding-messages";
    let meta_messages = caller["model"]["route"]["id"] == "meta-messages";
    let bearer_messages = alibaba_messages || zai_messages || meta_messages;
    let anthropic = bearer_messages || caller["model"]["route"]["id"] == "anthropic-messages";
    let prepared = if let Some(request) = &response_request {
        Some(crate::openai_responses::transport_caller(request, caller))
    } else if anthropic {
        Some(crate::anthropic_messages::request(caller)?)
    } else {
        mistral
            .then(|| crate::mistral_chat::request(caller))
            .transpose()?
    };
    let caller = prepared.as_ref().unwrap_or(caller);
    let openrouter = caller["model"]["route"]["id"] == "openrouter";
    let alibaba = caller["model"]["route"]["id"] == "alibaba-chat";
    let groq = caller["model"]["route"]["id"] == "groq-chat";
    let minimax = caller["model"]["route"]["id"] == "minimax-chat";
    let moonshot = caller["model"]["route"]["id"] == "moonshot-chat";
    let zai = matches!(
        caller["model"]["route"]["id"].as_str(),
        Some("zai-chat" | "zai-coding-chat")
    );
    let namespace = if openrouter {
        "openrouter"
    } else if zai {
        "zai"
    } else if moonshot {
        "moonshot"
    } else if minimax {
        "minimax"
    } else if groq {
        "groq"
    } else {
        "alibaba"
    };
    let normalized = (alibaba || groq || minimax || moonshot || zai || openrouter)
        .then(|| {
            let mut caller = caller.clone();
            if !caller["model"]["compatibility"].is_object() {
                caller["model"]["compatibility"] = json!({});
            }
            if caller["model"]["compatibility"]
                .get("maxTokensField")
                .is_none()
            {
                caller["model"]["compatibility"]["maxTokensField"] = json!(if moonshot || zai {
                    "max_tokens"
                } else {
                    "max_completion_tokens"
                });
            }
            if !minimax
                && !openrouter
                && caller["model"]["compatibility"]
                    .get("reasoningField")
                    .is_none()
            {
                caller["model"]["compatibility"]["reasoningField"] = json!(if groq {
                    "reasoning"
                } else {
                    "reasoning_content"
                });
            }
            if caller["model"]["route"]
                .get("providerMetadataKey")
                .is_none()
            {
                caller["model"]["route"]["providerMetadataKey"] = json!(namespace);
            }
            if caller["model"].get("provider").is_none() {
                caller["model"]["provider"] =
                    json!(if caller["model"]["route"]["id"] == "zai-coding-chat" {
                        "zai-coding-plan"
                    } else if moonshot {
                        "moonshotai"
                    } else {
                        namespace
                    });
            }
            if groq
                && caller["model"]["compatibility"]
                    .get("requireReasoning")
                    .is_none()
            {
                caller["model"]["compatibility"]["requireReasoning"] = json!(false);
            }
            if moonshot || openrouter {
                if !caller["model"]["capabilities"].is_object() {
                    caller["model"]["capabilities"] = json!({});
                }
                if caller["model"]["capabilities"]
                    .get("promptCacheKey")
                    .is_none()
                {
                    caller["model"]["capabilities"]["promptCacheKey"] = json!(true);
                }
            }
            if zai
                && caller["model"]["compatibility"]
                    .get("zaiToolStream")
                    .is_none()
            {
                caller["model"]["compatibility"]["zaiToolStream"] = json!(false);
            }
            if groq || minimax || moonshot || zai || openrouter {
                merge_model_options(&mut caller)?;
            }
            if openrouter {
                router_policy(&mut caller);
            }
            Ok::<_, Error>(caller)
        })
        .transpose()?;
    let caller = normalized.as_ref().unwrap_or(caller);
    let final_url = response_request
        .as_ref()
        .and_then(|request| request["http"]["url"].as_str())
        .unwrap_or(base_url);
    let mut url =
        reqwest::Url::parse(final_url).map_err(|_| error("INVALID_REQUEST", "Invalid base URL"))?;
    if !matches!(url.scheme(), "http" | "https")
        || !url.username().is_empty()
        || url.password().is_some()
    {
        return Err(error("INVALID_REQUEST", "Invalid base URL"));
    }
    if !responses {
        url.set_path(&format!(
            "{}/{}",
            url.path().trim_end_matches('/'),
            if anthropic {
                "messages"
            } else {
                "chat/completions"
            }
        ));
        url.set_query(None);
        if let Some(query) = caller["http"]["query"].as_object() {
            for (key, value) in query {
                url.query_pairs_mut().append_pair(
                    key,
                    value
                        .as_str()
                        .map(str::to_owned)
                        .unwrap_or_else(|| value.to_string())
                        .as_str(),
                );
            }
        }
        if anthropic && !bearer_messages {
            url.query_pairs_mut().append_pair("beta", "true");
        }
    }
    url.set_fragment(None);
    let model = caller["model"]["id"]
        .as_str()
        .ok_or_else(|| error("INVALID_REQUEST", "Missing model"))?;
    let metadata_key = caller["model"]["route"]["providerMetadataKey"]
        .as_str()
        .or_else(|| caller["model"]["provider"].as_str())
        .unwrap_or("openai");
    let body = if let Some(request) = &response_request {
        request["http"]["body"].clone()
    } else {
        let mut cache_remaining = 4;
        let mut tools = caller.get("tools").cloned();
        if openrouter {
            if let Some(tools) = tools.as_mut().and_then(Value::as_array_mut) {
                for tool in tools {
                    if let Some(cache) = router_cache(tool, &mut cache_remaining) {
                        tool["cache_control"] = cache;
                    }
                    if let Some(tool) = tool.as_object_mut() {
                        tool.remove("cache");
                    }
                }
            }
        }
        let messages = if let Some(messages) = caller.get("messages") {
            lower_messages(
                messages
                    .as_array()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid messages"))?,
                metadata_key,
                &caller["model"],
                alibaba,
                &mut cache_remaining,
            )?
        } else {
            let prompt = caller["prompt"]
                .as_str()
                .ok_or_else(|| error("INVALID_REQUEST", "Missing prompt"))?;
            let mut messages = Vec::new();
            if let Some(system) = caller["system"]
                .as_str()
                .filter(|system| !system.is_empty())
            {
                messages.push(json!({"role":"system","content":system}));
            }
            messages.push(json!({"role":"user","content":prompt}));
            messages
        };
        for message in &messages {
            for part in message["content"].as_array().into_iter().flatten() {
                if let Some(media_type) = part["media"]["source"]["mediaType"]
                    .as_str()
                    .filter(|media_type| media_type.starts_with("audio/"))
                {
                    // The caller supplies the MIME type; never include its data in diagnostics.
                    let message = if media_type == "audio/mpeg" {
                        "OpenAI Chat does not support media type audio/mpeg"
                    } else {
                        "OpenAI Chat does not support audio media"
                    };
                    return Err(error("INVALID_REQUEST", message));
                }
            }
        }
        let mut body = json!({"model":model,"messages":messages,"stream":true,"stream_options":{"include_usage":true}});
        if caller["model"]["capabilities"]["promptCacheKey"] == true && caller["cache"] != "none" {
            if let Some(key) = caller["promptCacheKey"]
                .as_str()
                .filter(|key| !key.is_empty())
            {
                body["prompt_cache_key"] = json!(key.chars().take(64).collect::<String>());
            }
        }
        if caller["model"]["compatibility"]["supportsStore"] == true {
            body["store"] = json!(caller["generation"]["store"].as_bool().unwrap_or(false));
        }
        if let Some(tools) = tools {
            if !tools.is_array() {
                return Err(error("INVALID_REQUEST", "Invalid tools"));
            }
            body["tools"] = tools.clone();
        }
        if body["tools"]
            .as_array()
            .is_some_and(|tools| !tools.is_empty())
        {
            if let Some(choice) = caller.get("toolChoice") {
                match choice["type"].as_str() {
                    Some("tool") => {
                        let name = choice["name"]
                            .as_str()
                            .ok_or_else(|| error("INVALID_REQUEST", "Invalid tool choice"))?;
                        body["tool_choice"] = json!({"type":"function","function":{"name":name}});
                    }
                    Some(kind @ ("auto" | "none" | "required")) => {
                        body["tool_choice"] = json!(kind);
                    }
                    _ => {}
                }
            }
        }
        if caller["model"]["compatibility"]["supportsUsageInStreaming"] == false {
            body.as_object_mut().unwrap().remove("stream_options");
        }
        let tokens =
            if caller["model"]["compatibility"]["maxTokensField"] == "max_completion_tokens" {
                "max_completion_tokens"
            } else {
                "max_tokens"
            };
        for (source, target) in [
            ("maxTokens", tokens),
            ("temperature", "temperature"),
            ("topP", "top_p"),
            ("frequencyPenalty", "frequency_penalty"),
            ("presencePenalty", "presence_penalty"),
            ("seed", "seed"),
            ("stop", "stop"),
        ] {
            if let Some(value) = caller["generation"]
                .get(source)
                .filter(|value| !value.is_null())
            {
                body[target] = value.clone();
            }
        }
        if alibaba {
            alibaba_options(caller, &mut body)?;
        }
        if groq {
            groq_options(caller, &mut body)?;
        }
        if minimax {
            minimax_options(caller, &mut body)?;
        }
        if moonshot {
            moonshot_options(caller, &mut body)?;
        }
        if zai {
            zai_options(caller, &mut body)?;
        }
        if openrouter {
            openrouter_options(caller, &mut body);
        }
        if let Some(extra) = caller["http"]["body"].as_object() {
            body.as_object_mut().unwrap().extend(extra.clone());
        }
        body["stream"] = json!(true);
        body
    };
    let mut headers = reqwest::header::HeaderMap::new();
    if let Some(values) = caller.get("headers") {
        let values = values
            .as_object()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid headers"))?;
        for (name, value) in values {
            let name = reqwest::header::HeaderName::from_bytes(name.as_bytes())
                .map_err(|_| error("INVALID_REQUEST", "Invalid headers"))?;
            let value = reqwest::header::HeaderValue::from_str(
                value
                    .as_str()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid headers"))?,
            )
            .map_err(|_| error("INVALID_REQUEST", "Invalid headers"))?;
            headers.insert(name, value);
        }
    }
    if caller["model"]["provider"] == "xai" && caller["model"]["route"]["id"] == "xai-chat" {
        if let Some(key) = caller["promptCacheKey"]
            .as_str()
            .filter(|key| !key.is_empty())
        {
            headers.insert(
                "x-grok-conv-id",
                reqwest::header::HeaderValue::from_str(key)
                    .map_err(|_| error("INVALID_REQUEST", "Invalid cache key"))?,
            );
        }
    }
    if api_key.is_some() {
        headers.remove(reqwest::header::AUTHORIZATION);
        if anthropic {
            headers.remove("x-api-key");
        }
    }
    if anthropic && !meta_messages {
        headers
            .entry("anthropic-version")
            .or_insert(reqwest::header::HeaderValue::from_static("2023-06-01"));
    }
    let credential = match api_key {
        Some(key) => (!key.is_empty()).then(|| key.to_owned()),
        None if anthropic && !bearer_messages => headers
            .get("x-api-key")
            .and_then(|value| value.to_str().ok())
            .filter(|key| !key.is_empty())
            .map(str::to_owned),
        None => headers
            .get(reqwest::header::AUTHORIZATION)
            .and_then(|value| value.to_str().ok())
            .and_then(|value| {
                let (scheme, key) = value.split_once(char::is_whitespace)?;
                (scheme.eq_ignore_ascii_case("bearer") && !key.trim().is_empty())
                    .then(|| key.trim().to_owned())
            }),
    };
    let client = reqwest::Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .timeout(timeout)
        .build()
        .map_err(|_| error("PROVIDER_FAILED", "Unable to create HTTP client"))?;
    let request = client.post(url).headers(headers).json(&body);
    let request = match api_key {
        Some(key) if anthropic && !bearer_messages => request.header("x-api-key", key),
        Some(key) => request.bearer_auth(key),
        None => request,
    };
    let mut response = request
        .send()
        .await
        .map_err(|_| classify_failure(None, "", None, None))?;
    if !response.status().is_success() {
        let status = response.status().as_u16();
        let retry = response
            .headers()
            .get(reqwest::header::RETRY_AFTER)
            .and_then(|value| value.to_str().ok())
            .and_then(|value| value.parse::<u64>().ok())
            .map(|seconds| seconds.saturating_mul(1000));
        let mut body = Vec::new();
        while let Some(chunk) = response
            .chunk()
            .await
            .map_err(|_| classify_failure(Some(status), "", retry, None))?
        {
            if chunk.len() > BODY_LIMIT - body.len() {
                return Err(error(
                    "LIMIT_EXCEEDED",
                    "Provider response body exceeds the limit",
                ));
            }
            body.extend_from_slice(&chunk);
        }
        return Err(guard_credential(
            classify_failure(
                Some(status),
                std::str::from_utf8(&body).unwrap_or(""),
                retry,
                None,
            ),
            credential.as_deref(),
        ));
    }
    if !response
        .headers()
        .get(reqwest::header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        .is_some_and(|value| {
            value
                .split(';')
                .next()
                .is_some_and(|value| value.trim().eq_ignore_ascii_case("text/event-stream"))
        })
    {
        return Err(error("PROVIDER_PROTOCOL", "Expected an event stream"));
    }
    let mut stream = response.bytes_stream();
    let mut line = Vec::new();
    let mut data = Vec::new();
    let mut body_bytes = 0;
    let mut event_bytes = 0;
    let mut done = false;
    let mut emitted = 0;
    let mut state = SharedParser::OpenAI(Box::new(TextStream {
        include_raw: caller["includeRaw"] == true,
        openrouter,
        metadata_key: metadata_key.to_owned(),
        reasoning_field: caller["model"]["compatibility"]["reasoningField"]
            .as_str()
            .map(str::to_owned),
        ..TextStream::default()
    }));
    if responses {
        state = SharedParser::Responses(Box::new(crate::openai_responses::Parser::new(
            caller["includeRaw"] == true,
            metadata_key,
            xai_responses,
            hosted_responses,
            meta_responses,
        )));
    }
    if anthropic {
        state = SharedParser::Anthropic(Box::new(crate::anthropic_messages::Parser::new(
            caller["includeRaw"] == true,
            if alibaba_messages {
                "alibaba"
            } else if zai_messages {
                "zai"
            } else if meta_messages {
                "meta"
            } else {
                "anthropic"
            },
        )));
    }
    if mistral {
        state = SharedParser::Mistral(Box::new(crate::mistral_chat::Parser::new(
            caller["includeRaw"] == true,
        )));
    }
    while let Some(chunk) = stream.next().await {
        let chunk = chunk.map_err(|_| error("PROVIDER_FAILED", "Provider stream failed"))?;
        if chunk.len() > BODY_LIMIT - body_bytes {
            return Err(error(
                "LIMIT_EXCEEDED",
                "Provider response body exceeds the limit",
            ));
        }
        body_bytes += chunk.len();
        for byte in chunk {
            if event_bytes == EVENT_LIMIT {
                return Err(error(
                    "LIMIT_EXCEEDED",
                    "Provider SSE event exceeds the limit",
                ));
            }
            event_bytes += 1;
            if byte != b'\n' {
                line.push(byte);
                continue;
            }
            if line.last() == Some(&b'\r') {
                line.pop();
            }
            if line.is_empty() {
                if !done {
                    done = state
                        .frame(&data)
                        .map_err(|failure| guard_credential(failure, credential.as_deref()))?;
                    if publish(state.events(), &mut emitted, &mut on_event) {
                        return Ok(());
                    }
                }
                data.clear();
                event_bytes = 0;
            } else if let Some(value) = line.strip_prefix(b"data:").filter(|_| !done) {
                if !data.is_empty() {
                    data.push(b'\n');
                }
                data.extend_from_slice(value.strip_prefix(b" ").unwrap_or(value));
            }
            line.clear();
        }
    }
    if !done {
        if let Some(value) = line.strip_prefix(b"data:") {
            if !data.is_empty() {
                data.push(b'\n');
            }
            data.extend_from_slice(value.strip_prefix(b" ").unwrap_or(value));
        }
        state
            .frame(&data)
            .map_err(|failure| guard_credential(failure, credential.as_deref()))?;
    }
    let events = state
        .finish()
        .map_err(|failure| guard_credential(failure, credential.as_deref()))?;
    publish(&events, &mut emitted, &mut on_event);
    Ok(())
}
pub(crate) fn publish<F: FnMut(&Value) -> ControlFlow<()>>(
    events: &[Value],
    emitted: &mut usize,
    on_event: &mut F,
) -> bool {
    for event in &events[*emitted..] {
        *emitted += 1;
        if on_event(event).is_break() {
            return true;
        }
    }
    false
}

enum SharedParser {
    OpenAI(Box<TextStream>),
    Responses(Box<crate::openai_responses::Parser>),
    Mistral(Box<crate::mistral_chat::Parser>),
    Anthropic(Box<crate::anthropic_messages::Parser>),
}
impl SharedParser {
    fn frame(&mut self, data: &[u8]) -> Result<bool, Error> {
        match self {
            Self::OpenAI(parser) => parser.frame(data),
            Self::Responses(parser) => parser.frame(data),
            Self::Mistral(parser) => parser.frame(data),
            Self::Anthropic(parser) => parser.frame(data),
        }
    }
    fn events(&self) -> &[Value] {
        match self {
            Self::OpenAI(parser) => &parser.events,
            Self::Responses(parser) => &parser.events,
            Self::Mistral(parser) => &parser.events,
            Self::Anthropic(parser) => &parser.events,
        }
    }
    fn finish(self) -> Result<Vec<Value>, Error> {
        match self {
            Self::OpenAI(parser) => parser.finish(),
            Self::Responses(parser) => parser.finish(),
            Self::Mistral(parser) => parser.finish(),
            Self::Anthropic(parser) => parser.finish(),
        }
    }
}

#[derive(Default)]
struct TextStream {
    text: String,
    events: Vec<Value>,
    started: bool,
    step_started: bool,
    tools: BTreeMap<u64, ToolInput>,
    latest_tool: Option<u64>,
    reason: Option<Value>,
    usage: Option<Value>,
    metadata_key: String,
    reasoning_field: Option<String>,
    reasoning_started: bool,
    reasoning_text_observed: bool,
    details_observed: bool,
    details: Vec<Value>,
    include_raw: bool,
    openrouter: bool,
}
#[derive(Default)]
struct ToolInput {
    id: Option<String>,
    name: Option<String>,
    arguments: String,
    started: bool,
}
impl TextStream {
    fn start_step(&mut self) {
        if !self.step_started {
            self.events.push(json!({"type":"step-start","index":0}));
            self.step_started = true;
        }
    }
    fn reasoning_metadata(&self, complete: bool) -> Value {
        let mut metadata = json!({});
        if let Some(field) = &self.reasoning_field {
            metadata["reasoningField"] = json!(field);
        }
        if complete && self.details_observed {
            metadata["reasoningDetails"] = json!(self.details);
        }
        json!({self.metadata_key.clone():metadata})
    }
    fn frame(&mut self, data: &[u8]) -> Result<bool, Error> {
        if data.is_empty() {
            return Ok(false);
        }
        if data == b"[DONE]" {
            return Ok(true);
        }
        let event: Value = serde_json::from_slice(data)
            .map_err(|_| error("PROVIDER_PROTOCOL", "Invalid provider event"))?;
        if self.include_raw {
            self.events.push(json!({"type":"raw","data":event}));
        }
        if event.get("error").is_some_and(|value| !value.is_null()) {
            if self.openrouter {
                // The embedded code classifies the failure; the transport itself
                // succeeded, so retain its real status in the public diagnostic.
                let status = event["error"]["code"]
                    .as_u64()
                    .filter(|status| (400..600).contains(status))
                    .map(|status| status as u16);
                let mut failure = classify_failure(status, &event.to_string(), None, None);
                failure.status = Some(200);
                return Err(failure);
            }
            return Err(error("PROVIDER_FAILED", "Provider reported an error"));
        }
        if let Some(usage) = event.get("usage").filter(|value| value.is_object()) {
            self.usage = Some(usage_value(usage, &self.metadata_key, &event));
        }
        let choice = &event["choices"][0];
        if choice["delta"]
            .get("content")
            .is_some_and(|content| !content.is_null() && !content.is_string())
        {
            return Err(error(
                "PROVIDER_PROTOCOL",
                "Invalid openai/openai-chat stream event",
            ));
        }
        let reasoning = self
            .reasoning_field
            .as_deref()
            .into_iter()
            .chain(["reasoning_content", "reasoning", "reasoning_text"])
            .find_map(|field| {
                choice["delta"][field]
                    .as_str()
                    .filter(|text| !text.is_empty())
                    .map(|text| (field.to_owned(), text))
            });
        if let Some((field, _)) = &reasoning {
            if self.reasoning_field.is_none() {
                self.reasoning_field = Some(field.clone());
            }
            self.reasoning_text_observed = true;
        }
        let details = choice["delta"]["reasoning_details"]
            .as_array()
            .map(|details| details.iter().filter_map(known_detail).collect::<Vec<_>>());
        if let Some(details) = &details {
            self.details_observed = true;
            for detail in details {
                append_detail(&mut self.details, detail.clone());
            }
        }
        let detail_text = details
            .as_ref()
            .map(|details| {
                details
                    .iter()
                    .filter_map(|detail| match detail["type"].as_str() {
                        Some("reasoning.text") => detail["text"].as_str(),
                        Some("reasoning.summary") => detail["summary"].as_str(),
                        Some("summary") if !self.reasoning_text_observed => {
                            detail["summary"].as_str()
                        }
                        _ => None,
                    })
                    .collect::<String>()
            })
            .filter(|text| !text.is_empty());
        let text = detail_text.or_else(|| reasoning.map(|(_, text)| text.to_owned()));
        let has_content = choice["delta"]["content"]
            .as_str()
            .is_some_and(|text| !text.is_empty())
            || choice["delta"]["tool_calls"]
                .as_array()
                .is_some_and(|tools| !tools.is_empty());
        if text.is_some() || (self.details_observed && has_content && !self.reasoning_started) {
            let metadata = self.reasoning_metadata(false);
            self.start_step();
            if !self.reasoning_started {
                self.events.push(json!({"type":"reasoning-start","id":"reasoning-0","providerMetadata":metadata}));
                self.reasoning_started = true;
            }
            if let Some(text) = text {
                self.events.push(json!({"type":"reasoning-delta","id":"reasoning-0","text":text,"providerMetadata":metadata}));
            }
        }
        if let Some(text) = choice["delta"]["content"]
            .as_str()
            .filter(|text| !text.is_empty())
        {
            if text.len() > TEXT_LIMIT - self.text.len() {
                return Err(error("LIMIT_EXCEEDED", "Provider text exceeds the limit"));
            }
            if self.reason.is_some() {
                return Err(error("PROVIDER_PROTOCOL", "Content after finish reason"));
            }
            if !self.started {
                self.start_step();
                self.events.push(json!({"type":"text-start","id":"text-0"}));
                self.started = true;
            }
            self.text.push_str(text);
            self.events
                .push(json!({"type":"text-delta","id":"text-0","text":text}));
        }
        if let Some(deltas) = choice["delta"]["tool_calls"].as_array() {
            if self.reason.is_some() && !deltas.is_empty() {
                return Err(error(
                    "PROVIDER_PROTOCOL",
                    "Tool content after finish reason",
                ));
            }
            for (position, delta) in deltas.iter().enumerate() {
                let id = delta["id"].as_str().filter(|id| !id.is_empty());
                let matched = id.and_then(|id| {
                    self.tools
                        .iter()
                        .find(|(_, tool)| tool.id.as_deref() == Some(id))
                        .map(|(index, _)| *index)
                });
                let fallback = if deltas.len() > 1 {
                    position as u64
                } else {
                    self.latest_tool.unwrap_or(position as u64)
                };
                let next = self
                    .tools
                    .last_key_value()
                    .map_or(0, |(index, _)| index.saturating_add(1));
                let index = delta["index"].as_u64().or(matched).unwrap_or_else(|| {
                    if id.is_some()
                        && self.tools.get(&fallback).is_some_and(|tool| {
                            tool.id.as_deref().is_some_and(|old| Some(old) != id)
                        })
                    {
                        next
                    } else {
                        fallback
                    }
                });
                self.latest_tool = Some(index);
                let tool = self.tools.entry(index).or_default();
                if tool.id.is_none() {
                    tool.id = id.map(str::to_owned);
                }
                if tool.name.is_none() {
                    tool.name = delta["function"]["name"]
                        .as_str()
                        .filter(|name| !name.is_empty())
                        .map(str::to_owned);
                }
                let fragment = delta["function"]["arguments"].as_str().unwrap_or("");
                tool.arguments.push_str(fragment);
                let (Some(id), Some(name)) = (&tool.id, &tool.name) else {
                    continue;
                };
                let first = !tool.started;
                let text = if first {
                    tool.arguments.as_str()
                } else {
                    fragment
                };
                let mut events = Vec::new();
                if first {
                    events.push(json!({"type":"tool-input-start","id":id,"name":name}));
                }
                if !text.is_empty() {
                    events.push(json!({"type":"tool-input-delta","id":id,"name":name,"text":text,"input":partial_input(&tool.arguments)}));
                }
                tool.started = true;
                if !events.is_empty() {
                    self.start_step();
                    self.events.extend(events);
                }
            }
        }
        if choice["finish_reason"]
            .as_str()
            .is_some_and(|reason| matches!(reason, "stop" | "end" | "function_call" | "tool_calls"))
            && self
                .tools
                .values()
                .any(|tool| tool.id.is_none() || tool.name.is_none())
        {
            let mut failure = error(
                "PROVIDER_PROTOCOL",
                "OpenAI Chat tool call delta is missing id or name",
            );
            failure.safe_body =
                Some(json!({"choices":[{"finish_reason":choice["finish_reason"]}]}));
            return Err(failure);
        }
        if let Some(reason) = choice["finish_reason"].as_str() {
            let normalized = match reason {
                "stop" | "end" => "stop",
                "length" => "length",
                "content_filter" => "content-filter",
                "function_call" | "tool_calls" => "tool-calls",
                _ => {
                    return Err(error(
                        "PROVIDER_PROTOCOL",
                        "Unsupported provider finish reason",
                    ))
                }
            };
            self.reason = Some(
                json!({"normalized":normalized,"raw":choice["native_finish_reason"].as_str().unwrap_or(reason)}),
            );
        }
        Ok(false)
    }
    fn finish(mut self) -> Result<Vec<Value>, Error> {
        let mut reason = self.reason.take().ok_or_else(|| {
            error(
                "PROVIDER_PROTOCOL",
                "Provider stream ended without finish reason",
            )
        })?;
        if self.details_observed && !self.reasoning_started {
            self.start_step();
            self.events.push(json!({"type":"reasoning-start","id":"reasoning-0","providerMetadata":self.reasoning_metadata(false)}));
            self.reasoning_started = true;
        }
        if self.reasoning_started {
            self.events.push(json!({"type":"reasoning-end","id":"reasoning-0","providerMetadata":self.reasoning_metadata(true)}));
        }
        if self.started {
            self.events.push(json!({"type":"text-end","id":"text-0"}));
        }
        self.start_step();
        let mut has_calls = false;
        if reason["normalized"] != "length" && reason["normalized"] != "content-filter" {
            for tool in self.tools.values() {
                let (Some(id), Some(name)) = (&tool.id, &tool.name) else {
                    return Err(error("PROVIDER_PROTOCOL", "Tool call is missing identity"));
                };
                let input: Value = if tool.arguments.is_empty() {
                    json!({})
                } else {
                    serde_json::from_str(&tool.arguments)
                        .map_err(|_| error("PROVIDER_PROTOCOL", "Invalid tool arguments"))?
                };
                self.events
                    .push(json!({"type":"tool-input-end","id":id,"name":name}));
                self.events
                    .push(json!({"type":"tool-call","id":id,"name":name,"input":input}));
                has_calls = true;
            }
        }
        if has_calls && reason["normalized"] == "stop" {
            reason["normalized"] = json!("tool-calls");
        }
        let mut step = json!({"type":"step-finish","index":0,"reason":reason});
        let mut finish = json!({"type":"finish","reason":reason});
        if let Some(usage) = &self.usage {
            step["usage"] = usage.clone();
            finish["usage"] = usage.clone();
        }
        self.events.extend([step, finish]);
        Ok(self.events)
    }
}
pub(crate) fn usage_value(raw: &Value, metadata_key: &str, frame: &Value) -> Value {
    let input = raw["prompt_tokens"].as_u64();
    let completion = raw["completion_tokens"].as_u64();
    let cached = raw["prompt_tokens_details"]["cached_tokens"]
        .as_u64()
        .or_else(|| raw["prompt_cache_hit_tokens"].as_u64())
        .or_else(|| raw["cached_tokens"].as_u64())
        .or_else(|| raw["cache_read_input_tokens"].as_u64());
    let write = raw["prompt_tokens_details"]["cache_write_tokens"]
        .as_u64()
        .or_else(|| raw["cache_created_input_tokens"].as_u64());
    let reasoning = raw["completion_tokens_details"]["reasoning_tokens"]
        .as_u64()
        .or_else(|| raw["reasoning_tokens"].as_u64());
    let output = completion.map(|completion| match reasoning {
        Some(reasoning)
            if raw["total_tokens"].as_u64()
                == Some(
                    input
                        .unwrap_or(0)
                        .saturating_add(completion)
                        .saturating_add(reasoning),
                ) =>
        {
            completion.saturating_add(reasoning)
        }
        _ => completion,
    });
    let mut usage = json!({"providerMetadata":{metadata_key:raw}});
    for (key, value) in [
        ("inputTokens", input),
        ("outputTokens", output),
        ("cacheReadInputTokens", cached),
        ("cacheWriteInputTokens", write),
        ("reasoningTokens", reasoning),
        (
            "nonCachedInputTokens",
            input.map(|input| {
                input.saturating_sub(cached.unwrap_or(0).saturating_add(write.unwrap_or(0)))
            }),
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
    let cost = raw["cost"]
        .as_f64()
        .filter(|cost| cost.is_finite() && *cost >= 0.0)
        .or_else(|| {
            frame["copilot_usage"]["total_nano_aiu"]
                .as_f64()
                .filter(|value| value.is_finite() && *value >= 0.0)
                .map(|value| value / 100_000_000_000.0)
        });
    if let Some(cost) = cost {
        usage["cost"] = json!(cost);
    }
    usage
}

/// Fold provider-neutral events into one response, preserving their order.
pub fn from_events(events: &[Value]) -> Result<Value, Error> {
    let mut content: Vec<Value> = Vec::new();
    let mut parts = BTreeMap::new();
    let mut usage = None;
    let mut reason = None;
    for event in events {
        if event["type"] == "raw" {
            continue;
        }
        if let Some(value) = event.get("usage").filter(|value| !value.is_null()) {
            usage = Some(value.clone());
        }
        let kind = event["type"]
            .as_str()
            .ok_or_else(|| error("PROVIDER_PROTOCOL", "Invalid response event"))?;
        if kind == "finish" {
            reason = event.get("reason").cloned();
        }
        let channel = match kind {
            "text-start" | "text-delta" | "text-end" => Some("text"),
            "reasoning-start" | "reasoning-delta" | "reasoning-end" => Some("reasoning"),
            _ => None,
        };
        if let Some(channel) = channel {
            let id = event["id"]
                .as_str()
                .ok_or_else(|| error("PROVIDER_PROTOCOL", "Missing response fragment ID"))?;
            let key = (channel, id);
            if !kind.ends_with("-end") {
                parts.entry(key).or_insert_with(|| {
                    let index = content.len();
                    let mut part = json!({"type":channel,"text":""});
                    if let Some(metadata) = event.get("providerMetadata") {
                        part["providerMetadata"] = metadata.clone();
                    }
                    content.push(part);
                    index
                });
            }
            if let Some(index) = parts.get(&key).copied() {
                if let Some(text) = event["text"].as_str() {
                    content[index]["text"] = if kind.ends_with("-delta") {
                        json!(format!(
                            "{}{text}",
                            content[index]["text"].as_str().unwrap_or("")
                        ))
                    } else {
                        json!(text)
                    };
                }
                if let Some(metadata) = event.get("providerMetadata") {
                    content[index]["providerMetadata"] = metadata.clone();
                }
            }
        }
        if matches!(kind, "tool-call" | "tool-result") {
            let mut part = event.clone();
            part["type"] = json!(kind);
            content.push(part);
        }
    }
    let reason =
        reason.ok_or_else(|| error("PROVIDER_PROTOCOL", "Response has no finish event"))?;
    let text = content
        .iter()
        .filter(|part| part["type"] == "text")
        .filter_map(|part| part["text"].as_str())
        .collect::<String>();
    let mut response = json!({"message":{"role":"assistant","content":content},"text":text,"events":events.iter().filter(|event| event["type"] != "raw").collect::<Vec<_>>(),"finishReason":reason});
    if let Some(usage) = usage {
        response["usage"] = usage;
    }
    if content.iter().any(|part| part["type"] == "reasoning") {
        response["reasoning"] = json!(content
            .iter()
            .filter(|part| part["type"] == "reasoning")
            .filter_map(|part| part["text"].as_str())
            .collect::<String>());
    }
    Ok(response)
}

fn replay_message(message: &Value, metadata_key: &str, model: &Value) -> Result<Value, Error> {
    if message["role"] != "assistant" || !message["content"].is_array() {
        return Ok(message.clone());
    }
    let parts = message["content"].as_array().unwrap();
    let text = parts
        .iter()
        .filter(|part| part["type"] == "text")
        .filter_map(|part| part["text"].as_str())
        .collect::<String>();
    let reasoning: Vec<_> = parts
        .iter()
        .filter(|part| part["type"] == "reasoning")
        .collect();
    let mut calls = Vec::new();
    for part in parts.iter().filter(|part| part["type"] == "tool-call") {
        calls.push(json!({"id":wire_tool_id(&part["id"], model),"type":"function","function":{"name":part["name"],"arguments":serde_json::to_string(&part["input"]).map_err(|_| error("INVALID_REQUEST", "Invalid tool input"))?}}));
    }
    let mut wire = json!({"role":"assistant","content":text});
    if !calls.is_empty() {
        if text.is_empty() {
            wire["content"] = Value::Null;
        }
        wire["tool_calls"] = json!(calls);
    }
    if !reasoning.is_empty() {
        let configured = model["compatibility"]["reasoningField"].as_str();
        let observed = reasoning
            .iter()
            .find_map(|part| part["providerMetadata"][metadata_key]["reasoningField"].as_str());
        let observed_details = reasoning
            .iter()
            .any(|part| part["providerMetadata"][metadata_key]["reasoningDetails"].is_array());
        let details: Vec<_> = reasoning
            .iter()
            .flat_map(|part| {
                part["providerMetadata"][metadata_key]["reasoningDetails"]
                    .as_array()
                    .into_iter()
                    .flatten()
            })
            .filter_map(known_detail)
            .map(|detail| match detail["type"].as_str() {
                Some("summary") => json!({"type":"summary","summary":detail["summary"]}),
                Some("encrypted") => json!({"type":"encrypted","encrypted":detail["encrypted"]}),
                _ => detail,
            })
            .collect();
        let fully_structured = reasoning
            .iter()
            .all(|part| part["providerMetadata"][metadata_key]["reasoningDetails"].is_array());
        let kimi = details
            .iter()
            .any(|detail| matches!(detail["type"].as_str(), Some("summary" | "encrypted")));
        let field = configured
            .or(observed)
            .or_else(|| (!fully_structured || kimi).then_some("reasoning_content"));
        if let Some(field) = field {
            if matches!(field, "role" | "content" | "refusal" | "tool_calls") {
                return Err(error("INVALID_REQUEST", "Invalid reasoning field"));
            }
            if field != "reasoning_details" {
                wire[field] = json!(reasoning
                    .iter()
                    .filter_map(|part| part["text"].as_str())
                    .collect::<String>());
            }
        }
        if observed_details && configured.is_none_or(|field| field == "reasoning_details") {
            wire["reasoning_details"] = json!(details);
        }
    }
    if reasoning.is_empty()
        && matches!(
            model["route"]["id"].as_str(),
            Some("zai-chat" | "zai-coding-chat")
        )
        && model["compatibility"]["requireReasoning"]
            .as_bool()
            .unwrap_or(model["compatibility"]["reasoningField"].is_string())
    {
        let field = model["compatibility"]["reasoningField"]
            .as_str()
            .unwrap_or("reasoning_content");
        if matches!(field, "role" | "content" | "refusal" | "tool_calls") {
            return Err(error("INVALID_REQUEST", "Invalid reasoning field"));
        }
        if field != "reasoning_details" {
            wire[field] = json!("");
        }
    }
    if model["route"]["id"] == "openrouter" {
        let details = wire.get("reasoning_details").cloned();
        wire.as_object_mut().unwrap().remove("reasoning_content");
        wire.as_object_mut().unwrap().remove("reasoning_text");
        wire.as_object_mut().unwrap().remove("reasoning");
        let text = reasoning
            .iter()
            .filter_map(|part| part["text"].as_str())
            .collect::<String>();
        if !text.is_empty()
            && details
                .as_ref()
                .and_then(Value::as_array)
                .is_some_and(|details| !details.is_empty())
        {
            wire["reasoning"] = json!(text);
        }
    }
    Ok(wire)
}

// Decode the two supported detail dialects at their provider boundary. Unknown
// kinds are observed as an empty list rather than replayed as opaque objects.
fn known_detail(detail: &Value) -> Option<Value> {
    let object = detail.as_object()?;
    let kind = detail["type"].as_str()?;
    if !object.get("index").is_none_or(Value::is_number) {
        return None;
    }
    match kind {
        "summary" | "encrypted" => {
            let key = if kind == "summary" {
                "summary"
            } else {
                "encrypted"
            };
            let text = detail[key].as_str()?;
            let mut result = json!({"type":kind,key:text});
            if let Some(index) = object.get("index") {
                result["index"] = index.clone();
            }
            Some(result)
        }
        "reasoning.text" | "reasoning.summary" | "reasoning.encrypted" => {
            for key in ["id", "signature"] {
                if !object
                    .get(key)
                    .is_none_or(|value| value.is_null() || value.is_string())
                {
                    return None;
                }
            }
            if !object.get("format").is_none_or(Value::is_string) {
                return None;
            }
            let key = match kind {
                "reasoning.text" => "text",
                "reasoning.summary" => "summary",
                _ => "data",
            };
            if kind == "reasoning.encrypted" {
                detail[key].as_str()?;
            }
            if !object.get(key).is_none_or(Value::is_string) {
                return None;
            }
            Some(detail.clone())
        }
        _ => None,
    }
}
fn append_detail(details: &mut Vec<Value>, detail: Value) {
    let Some(previous) = details.last_mut() else {
        details.push(detail);
        return;
    };
    let conflicting = ["id", "index", "format"].iter().any(|key| {
        previous
            .get(*key)
            .filter(|value| !value.is_null())
            .zip(detail.get(*key).filter(|value| !value.is_null()))
            .is_some_and(|(previous, current)| previous != current)
    }) || previous["signature"]
        .as_str()
        .is_some_and(|value| !value.is_empty())
        && detail["signature"]
            .as_str()
            .is_some_and(|value| !value.is_empty())
        && previous["signature"] != detail["signature"];
    let kind = detail["type"].as_str().unwrap_or("");
    if conflicting
        || previous["type"] != kind
        || !matches!(kind, "reasoning.text" | "reasoning.summary" | "summary")
    {
        details.push(detail);
        return;
    }
    let key = if kind == "reasoning.text" {
        "text"
    } else {
        "summary"
    };
    let text = format!(
        "{}{}",
        previous[key].as_str().unwrap_or(""),
        detail[key].as_str().unwrap_or("")
    );
    let signature = previous
        .get("signature")
        .filter(|value| value.as_str().is_some_and(|value| !value.is_empty()))
        .cloned();
    let format = previous
        .get("format")
        .filter(|value| value.as_str().is_some_and(|value| !value.is_empty()))
        .cloned();
    previous
        .as_object_mut()
        .unwrap()
        .extend(detail.as_object().unwrap().clone());
    previous[key] = json!(text);
    if let Some(signature) = signature {
        previous["signature"] = signature;
    }
    if let Some(format) = format {
        previous["format"] = format;
    }
}

/// Classify one failed exchange without retaining the raw response or secrets.
pub fn classify_failure(
    status: Option<u16>,
    body: &str,
    retry_after_ms: Option<u64>,
    transport_code: Option<&str>,
) -> Error {
    let parsed = (body.len() <= BODY_LIMIT)
        .then(|| serde_json::from_str::<Value>(body).ok())
        .flatten();
    let details = parsed.as_ref().map(|value| {
        value
            .get("error")
            .filter(|error| error.is_object())
            .unwrap_or(value)
    });
    let code = details.and_then(|value| value["code"].as_str());
    let kind = details.and_then(|value| value["type"].as_str());
    let codes: Vec<_> = [code, kind]
        .into_iter()
        .flatten()
        .map(str::to_ascii_lowercase)
        .collect();
    let mut codes = codes;
    fn collect_codes(value: &Value, codes: &mut Vec<String>) {
        if let Some(object) = value.as_object() {
            for (key, value) in object {
                if matches!(key.as_str(), "code" | "type" | "error_type") {
                    if let Some(code) = value.as_str() {
                        codes.push(code.to_ascii_lowercase());
                    }
                }
                collect_codes(value, codes);
            }
        }
        if let Some(values) = value.as_array() {
            for value in values {
                collect_codes(value, codes);
            }
        }
    }
    if let Some(body) = &parsed {
        collect_codes(body, &mut codes);
    }
    let explanation = details
        .and_then(|value| value["message"].as_str())
        .unwrap_or("");
    let client_scoped = status.is_none_or(|status| (400..500).contains(&status));
    let overflow = client_scoped
        && (codes.iter().any(|code| {
            matches!(
                code.as_str(),
                "context_length_exceeded" | "model_context_window_exceeded" | "request_too_large"
            )
        }) || (status != Some(429)
            && !codes.iter().any(|code| code == "throttlingexception")
            && context_overflow(body)));
    static POLICY_TEXT: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(r"(?i)violating our usage policy|blocked by content filtering policy|content[-_\s]?policy|rejected (?:as a result of our|by the) safety system|detected potentially unsafe or sensitive content").unwrap()
    });
    static RATE_TEXT: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(
            r"(?i)rate increased too quickly|rate[-_\s]?limit|too[_\s]?many[_\s]?requests",
        )
        .unwrap()
    });
    let policy = codes.iter().any(|code| {
        matches!(
            code.as_str(),
            "content_filter"
                | "content_moderation"
                | "responsibleaipolicyviolation"
                | "content_policy_violation"
                | "image_content_policy_violation"
                | "refusal"
                | "datainspectionfailed"
                | "moderation_blocked"
                | "safety"
                | "prohibited_content"
                | "blocklist"
                | "image_safety"
                | "content_blocked"
        )
    });
    let reason = if overflow {
        "InvalidRequest"
    } else if policy || (client_scoped && POLICY_TEXT.is_match(explanation)) {
        "ContentPolicy"
    } else if status == Some(402)
        || (status == Some(429) && quota_text(body))
        || codes.iter().any(|code| {
            matches!(
                code.as_str(),
                "insufficient_quota"
                    | "usage_not_included"
                    | "billing_error"
                    | "budgetlimiterror"
                    | "creditlimitexceeded"
            )
        })
    {
        "QuotaExceeded"
    } else if matches!(status, Some(401 | 403))
        || codes.iter().any(|code| {
            matches!(
                code.as_str(),
                "authentication_error"
                    | "permission_error"
                    | "permission_denied"
                    | "api_key_invalid"
            )
        })
    {
        "Authentication"
    } else if status == Some(429)
        || RATE_TEXT.is_match(body)
        || codes.iter().any(|code| {
            code.contains("rate_limit")
                || matches!(code.as_str(), "too_many_requests" | "throttlingexception")
        })
    {
        "RateLimit"
    } else if status.is_some_and(|status| status >= 500 || matches!(status, 408 | 409)) {
        "ProviderInternal"
    } else if status.is_some_and(|status| (400..500).contains(&status))
        || codes.iter().any(|code| {
            matches!(
                code.as_str(),
                "model_not_found"
                    | "invalid_prompt"
                    | "invalid_request"
                    | "invalid_request_error"
                    | "validationexception"
            )
        })
    {
        "InvalidRequest"
    } else {
        "UnknownProvider"
    };
    let safe = parsed.as_ref().is_some_and(|value| !sensitive_value(value));
    let message = details
        .and_then(|value| value["message"].as_str())
        .filter(|message| safe && message.len() <= 2048)
        .unwrap_or("Provider request failed");
    let identifier = |value: &str| {
        !value.is_empty()
            && value.len() <= 128
            && value
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-' | b'.'))
    };
    let provider_code = code
        .filter(|code| safe && identifier(code))
        .or_else(|| transport_code.filter(|code| identifier(code)))
        .map(str::to_owned);
    let mut safe_body = serde_json::Map::new();
    if safe {
        if let Some(value) = details {
            for field in ["message", "type", "code"] {
                if let Some(text) = value[field].as_str().filter(|text| text.len() <= 2048) {
                    safe_body.insert(field.into(), json!(text));
                }
            }
        }
    }
    Error {
        code: "PROVIDER_FAILED".into(),
        message: message.into(),
        details: Box::new(ErrorDetails {
            reason: reason.into(),
            classification: overflow.then(|| "context-overflow".into()),
            provider_code,
            status,
            is_retryable: matches!(reason, "RateLimit" | "ProviderInternal" | "UnknownProvider"),
            retry_after_ms,
            safe_body: (!safe_body.is_empty()).then(|| json!({"error":safe_body})),
            transport: None,
            operation: None,
            phase: None,
            delivery: None,
            recovery: None,
        }),
    }
}
fn sensitive_value(value: &Value) -> bool {
    static SECRET: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(r#"(?i)\bbearer\s+\S+|(?:access[_ -]?token|refresh[_ -]?token|api[_ -]?key|client[_ -]?secret|password|authorization)["']?\s*[:=]\s*\S"#).unwrap()
    });
    match value {
        Value::String(value) => SECRET.is_match(value),
        Value::Array(values) => values.iter().any(sensitive_value),
        Value::Object(values) => values.iter().any(|(key, value)| {
            let key = key.to_ascii_lowercase().replace(['_', '-'], "");
            matches!(
                key.as_str(),
                "authorization"
                    | "apikey"
                    | "accesstoken"
                    | "refreshtoken"
                    | "clientsecret"
                    | "password"
                    | "oauth"
            ) || key.starts_with("oauth")
                || sensitive_value(value)
        }),
        _ => false,
    }
}

// HTTP diagnostics are already decoded JSON here, so ordinary JSON escapes
// cannot hide an echoed credential. Also cover an escaped value embedded in a
// diagnostic string without retaining any part of that string in the error.
pub(crate) fn guard_credential(mut failure: Error, credential: Option<&str>) -> Error {
    let Some(credential) = credential.filter(|credential| !credential.is_empty()) else {
        return failure;
    };
    let encoded = serde_json::to_string(credential).unwrap();
    let escaped = &encoded[1..encoded.len() - 1];
    let contains = |text: &str| text.contains(credential) || text.contains(escaped);
    fn contains_value(value: &Value, contains: &impl Fn(&str) -> bool) -> bool {
        match value {
            Value::String(value) => contains(value),
            Value::Array(values) => values.iter().any(|value| contains_value(value, contains)),
            Value::Object(values) => values
                .iter()
                .any(|(key, value)| contains(key) || contains_value(value, contains)),
            _ => false,
        }
    }
    if contains(&failure.message)
        || failure.provider_code.as_deref().is_some_and(contains)
        || failure
            .safe_body
            .as_ref()
            .is_some_and(|body| contains_value(body, &contains))
    {
        failure.message = "Provider request failed".into();
        failure.provider_code = None;
        failure.safe_body = None;
    }
    failure
}

fn alibaba_options(caller: &Value, body: &mut Value) -> Result<(), Error> {
    let invalid = || error("INVALID_REQUEST", "Invalid Alibaba provider options");
    if let Some(options) = caller.get("providerOptions") {
        let options = options.as_object().ok_or_else(invalid)?;
        for (source, target) in [
            ("enableThinking", "enable_thinking"),
            ("preserveThinking", "preserve_thinking"),
            ("clearThinking", "clear_thinking"),
            ("toolStream", "tool_stream"),
            ("parallelToolCalls", "parallel_tool_calls"),
            ("enableSearch", "enable_search"),
        ] {
            if let Some(value) = options.get(source) {
                if !value.is_boolean() {
                    return Err(invalid());
                }
                body[target] = value.clone();
            }
        }
        for (source, target) in [
            ("reasoningEffort", "reasoning_effort"),
            ("repetitionPenalty", "repetition_penalty"),
            ("thinkingBudget", "thinking_budget"),
        ] {
            if let Some(value) = options.get(source) {
                let valid = match source {
                    "reasoningEffort" => value.is_string(),
                    "thinkingBudget" => value.as_i64().is_some(),
                    _ => value.is_number(),
                };
                if !valid {
                    return Err(invalid());
                }
                body[target] = value.clone();
            }
        }
        if let Some(budget) = body["thinking_budget"].as_i64() {
            if let Some(maximum) = caller["generation"]["maxTokens"].as_u64() {
                let cap = (maximum / 2).max(1).min(i64::MAX as u64) as i64;
                body["thinking_budget"] = json!(budget.min(cap));
            }
        }
        for (source, target) in [
            ("thinking", "thinking"),
            ("responseFormat", "response_format"),
        ] {
            if let Some(value) = options.get(source) {
                if !value.is_object() || !value["type"].is_string() {
                    return Err(invalid());
                }
                let mut mapped = json!({"type":value["type"]});
                if source == "responseFormat" {
                    if let Some(schema) = value.get("json_schema") {
                        if !schema.is_object() {
                            return Err(invalid());
                        }
                        mapped["json_schema"] = schema.clone();
                    }
                }
                body[target] = mapped;
            }
        }
        if let Some(search) = options.get("searchOptions") {
            let search = search.as_object().ok_or_else(invalid)?;
            let mut mapped = json!({});
            for field in [
                "forced_search",
                "search_strategy",
                "enable_search_extension",
            ] {
                if let Some(value) = search.get(field) {
                    if (field == "search_strategy" && !value.is_string())
                        || (field != "search_strategy" && !value.is_boolean())
                    {
                        return Err(invalid());
                    }
                    mapped[field] = value.clone();
                }
            }
            body["search_options"] = mapped;
        }
    }
    if body.get("parallel_tool_calls").is_none() {
        if let Some(disabled) = caller["toolChoice"]["disableParallelToolUse"].as_bool() {
            body["parallel_tool_calls"] = json!(!disabled);
        }
    }
    if let Some(top_k) = caller["generation"].get("topK") {
        if top_k.as_i64().is_none() {
            return Err(invalid());
        }
        body["top_k"] = top_k.clone();
    }
    if let Some(tools) = body.get_mut("tools").and_then(Value::as_array_mut) {
        for tool in tools {
            if let Some(function) = tool.get_mut("function").and_then(Value::as_object_mut) {
                function.remove("strict");
            }
        }
    }
    Ok(())
}
fn lower_media(media: &Value) -> Result<Value, Error> {
    let source = &media["source"];
    let mime = source["mediaType"].as_str().unwrap_or("");
    if !mime.starts_with("image/") && !mime.starts_with("video/") {
        return Err(error(
            "INVALID_REQUEST",
            if mime == "audio/mpeg" {
                "OpenAI Chat does not support media type audio/mpeg"
            } else {
                "OpenAI Chat does not support this media type"
            },
        ));
    }
    let url = match source["type"].as_str() {
        Some("base64") => format!(
            "data:{mime};base64,{}",
            source["data"]
                .as_str()
                .ok_or_else(|| error("INVALID_REQUEST", "Invalid media data"))?
        ),
        Some("url") => source["url"]
            .as_str()
            .ok_or_else(|| error("INVALID_REQUEST", "Invalid media URL"))?
            .to_owned(),
        _ => return Err(error("INVALID_REQUEST", "Invalid media source")),
    };
    Ok(if mime.starts_with("image/") {
        json!({"type":"image_url","image_url":{"url":url}})
    } else {
        json!({"type":"video_url","video_url":{"url":url}})
    })
}
fn flush_attachments(messages: &mut Vec<Value>, attachments: &mut Vec<Value>, bridge: bool) {
    if attachments.is_empty() {
        return;
    }
    if bridge
        && messages
            .last()
            .is_some_and(|message| message["role"] == "tool")
    {
        messages.push(json!({"role":"assistant","content":"Done."}));
    }
    messages.push(json!({"role":"user","content":std::mem::take(attachments)}));
}
fn lower_messages(
    input: &[Value],
    metadata_key: &str,
    model: &Value,
    alibaba: bool,
    cache_remaining: &mut usize,
) -> Result<Vec<Value>, Error> {
    let mut messages: Vec<Value> = Vec::new();
    let mut attachments = Vec::new();
    let bridge = model["compatibility"]["requireAssistantAfterTool"] == true;
    let openrouter = model["route"]["id"] == "openrouter";
    for message in input {
        if message["role"] == "system" && messages.iter().any(|message| message["role"] != "system")
        {
            let text = message["content"]
                .as_str()
                .map(str::to_owned)
                .unwrap_or_else(|| {
                    message["content"]
                        .as_array()
                        .into_iter()
                        .flatten()
                        .filter_map(|part| part["text"].as_str())
                        .collect::<Vec<_>>()
                        .join("\n")
                });
            let text = format!(
                "<system-update>\n{}\n</system-update>",
                text.replace('&', "&amp;")
                    .replace('<', "&lt;")
                    .replace('>', "&gt;")
            );
            if !attachments.is_empty() {
                attachments.push(json!({"type":"text","text":text}));
                flush_attachments(&mut messages, &mut attachments, false);
                continue;
            }
            if let Some(previous) = messages
                .last_mut()
                .filter(|message| message["role"] == "user")
            {
                if let Some(parts) = previous["content"].as_array_mut() {
                    parts.push(json!({"type":"text","text":text}));
                } else {
                    previous["content"] = json!(format!(
                        "{}\n{text}",
                        previous["content"].as_str().unwrap_or("")
                    ));
                }
            } else {
                messages.push(json!({"role":"user","content":text}));
            }
            continue;
        }
        if message["role"] == "tool" && message["tool_call_id"].is_string() {
            messages.push(message.clone());
            continue;
        }
        if message["role"] == "tool" && message["content"].is_array() {
            for part in message["content"].as_array().unwrap() {
                if part["type"] != "tool-result" {
                    return Err(error("INVALID_REQUEST", "Invalid tool result"));
                }
                let result = &part["result"];
                let text = if result["type"] == "content" {
                    let mut text = Vec::new();
                    for value in result["value"].as_array().into_iter().flatten() {
                        if value["type"] == "text" {
                            if let Some(value) = value["text"].as_str() {
                                text.push(value.to_owned());
                            }
                        }
                        if value["type"] == "file" {
                            let mime = value["mime"].as_str().unwrap_or("");
                            let uri = value["uri"].as_str().unwrap_or("");
                            if mime.starts_with("image/") {
                                attachments
                                    .push(json!({"type":"image_url","image_url":{"url":uri}}));
                            }
                        }
                    }
                    text.join("\n")
                } else {
                    result["value"]
                        .as_str()
                        .map(str::to_owned)
                        .unwrap_or_else(|| result["value"].to_string())
                };
                let router_cache = openrouter
                    .then(|| router_cache(part, cache_remaining))
                    .flatten();
                let content = if let Some(cache) = router_cache {
                    json!([{"type":"text","text":text,"cache_control":cache}])
                } else if alibaba && part.get("cache").is_some() {
                    json!([{"type":"text","text":text,"cache_control":{"type":"ephemeral"}}])
                } else {
                    json!(text)
                };
                messages.push(json!({"role":"tool","tool_call_id":wire_tool_id(&part["id"], model),"content":content}));
            }
            continue;
        }
        flush_attachments(&mut messages, &mut attachments, bridge);
        if message["role"] == "user"
            && bridge
            && messages
                .last()
                .is_some_and(|message| message["role"] == "tool")
        {
            messages.push(json!({"role":"assistant","content":"Done."}));
        }
        if message["role"] == "user" && message["content"].is_array() {
            if message["content"]
                .as_array()
                .unwrap()
                .iter()
                .all(|part| part["type"] != "media" && part.get("cache").is_none())
            {
                messages.push(message.clone());
                continue;
            }
            let mut parts = Vec::new();
            for part in message["content"].as_array().unwrap() {
                if part["type"] == "media" {
                    parts.push(lower_media(&part["media"])?);
                } else if part["type"] == "text" {
                    let mut text = json!({"type":"text","text":part["text"]});
                    if let Some(cache_control) = part.get("cache_control") {
                        text["cache_control"] = cache_control.clone();
                    }
                    if let Some(cache) = openrouter
                        .then(|| router_cache(part, cache_remaining))
                        .flatten()
                    {
                        text["cache_control"] = cache;
                    }
                    if alibaba && part.get("cache").is_some() {
                        text["cache_control"] = json!({"type":"ephemeral"});
                    }
                    parts.push(text);
                } else {
                    parts.push(part.clone());
                }
            }
            let content = if parts
                .iter()
                .all(|part| part["type"] == "text" && part.get("cache_control").is_none())
            {
                json!(parts
                    .iter()
                    .filter_map(|part| part["text"].as_str())
                    .collect::<String>())
            } else {
                json!(parts)
            };
            messages.push(json!({"role":"user","content":content}));
        } else {
            let mut wire = replay_message(message, metadata_key, model)?;
            if openrouter && matches!(message["role"].as_str(), Some("system" | "assistant")) {
                if let Some(parts) = message["content"].as_array() {
                    let content: Vec<_> = parts
                        .iter()
                        .filter(|part| part["type"] == "text")
                        .map(|part| {
                            let mut text = json!({"type":"text","text":part["text"]});
                            if let Some(cache) = router_cache(part, cache_remaining) {
                                text["cache_control"] = cache;
                            }
                            text
                        })
                        .collect();
                    if content
                        .iter()
                        .any(|part| part.get("cache_control").is_some())
                    {
                        wire["content"] = json!(content);
                    }
                }
            }
            messages.push(wire);
        }
    }
    flush_attachments(&mut messages, &mut attachments, bridge);
    Ok(messages)
}
pub(crate) fn partial_input(text: &str) -> Value {
    if let Ok(value) = serde_json::from_str(text) {
        return value;
    }
    let mut repaired = text.to_owned();
    let mut stack = Vec::new();
    let mut quoted = false;
    let mut escaped = false;
    for character in text.chars() {
        if escaped {
            escaped = false;
            continue;
        }
        if quoted && character == '\\' {
            escaped = true;
            continue;
        }
        if character == '"' {
            quoted = !quoted;
            continue;
        }
        if quoted {
            continue;
        }
        match character {
            '{' => stack.push('}'),
            '[' => stack.push(']'),
            '}' | ']' => {
                stack.pop();
            }
            _ => {}
        }
    }
    if quoted {
        if escaped {
            repaired.pop();
        }
        repaired.push('"');
    }
    repaired.extend(stack.iter().rev());
    serde_json::from_str(&repaired).unwrap_or_else(|_| json!({}))
}
fn context_overflow(message: &str) -> bool {
    static OVERFLOW: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(r"(?i)prompt is too long|input is too long for (?:the )?(?:requested|selected) model|too large for (?:the )?model'?s configured input limit|exceed(?:ed|s)? (?:this |the |the model'?s )?(?:context window|maximum context length|maximum (?:allowed )?input length)|tokens in request more than max tokens allowed|input length.*exceeds.*context length|input(?: \([^)]*\))? is longer than (?:the )?model'?s context length|prompt has [\d,]+ tokens?, but the configured context size|range of input length should be|too many tokens|token limit exceeded|prompt (?:too long|exceeds max length|超长)|context window exceeded|`inputs` tokens \+ `max_new_tokens` must be <=|context[_ ]length[_ ]exceeded").unwrap()
    });
    static EXCLUDED: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(r"(?i)^(throttling error|service unavailable):|rate limit|too many requests|max[_ ]tokens must be less than|too many tokens(?: per day)?, please wait").unwrap()
    });
    !EXCLUDED.is_match(message) && OVERFLOW.is_match(message)
}

fn wire_tool_id(id: &Value, model: &Value) -> Value {
    let Some(id) = id.as_str() else {
        return id.clone();
    };
    if matches!(model["provider"].as_str(), Some("openai" | "azure"))
        || model["id"]
            .as_str()
            .is_some_and(|id| id.starts_with("openai/"))
    {
        return json!(id.chars().take(40).collect::<String>());
    }
    json!(id)
}

pub(crate) fn merge_model_options(caller: &mut Value) -> Result<(), Error> {
    for key in ["providerOptions", "headers"] {
        let mut merged = serde_json::Map::new();
        for value in [caller["model"]["options"].get(key), caller.get(key)]
            .into_iter()
            .flatten()
        {
            merged.extend(
                value
                    .as_object()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid model request options"))?
                    .clone(),
            );
        }
        if !merged.is_empty() {
            caller[key] = json!(merged);
        }
    }
    for key in ["body", "query"] {
        let mut merged = serde_json::Map::new();
        for value in [
            caller["model"]["options"]["http"].get(key),
            caller["http"].get(key),
        ]
        .into_iter()
        .flatten()
        {
            merged.extend(
                value
                    .as_object()
                    .ok_or_else(|| error("INVALID_REQUEST", "Invalid HTTP options"))?
                    .clone(),
            );
        }
        if !merged.is_empty() {
            if !caller["http"].is_object() {
                caller["http"] = json!({});
            }
            caller["http"][key] = json!(merged);
        }
    }
    Ok(())
}
fn groq_options(caller: &Value, body: &mut Value) -> Result<(), Error> {
    let invalid = || error("INVALID_REQUEST", "Invalid Groq provider options");
    let options = caller
        .get("providerOptions")
        .map(|value| value.as_object().ok_or_else(invalid))
        .transpose()?;
    if let Some(options) = options {
        if options
            .get("includeReasoning")
            .is_some_and(|value| !value.is_boolean())
            || options.get("user").is_some_and(|value| !value.is_string())
        {
            return Err(invalid());
        }
        for (source, target) in [
            ("reasoningEffort", "reasoning_effort"),
            ("serviceTier", "service_tier"),
            ("user", "user"),
        ] {
            if let Some(value) = options.get(source) {
                if !value.is_string() {
                    return Err(invalid());
                }
                body[target] = value.clone();
            }
        }
    }
    let gpt_oss = caller["model"]["id"]
        .as_str()
        .is_some_and(|id| id.starts_with("openai/gpt-oss-"));
    if gpt_oss {
        if let Some(include) = options.and_then(|options| options.get("includeReasoning")) {
            body["include_reasoning"] = include.clone();
        }
    } else {
        body["reasoning_format"] = json!("parsed");
    }
    if body
        .get("tools")
        .and_then(Value::as_array)
        .is_some_and(|tools| !tools.is_empty())
    {
        let parallel = options.and_then(|options| options.get("parallelToolCalls"));
        if let Some(parallel) = parallel {
            if !parallel.is_boolean() {
                return Err(invalid());
            }
            body["parallel_tool_calls"] = parallel.clone();
        } else if let Some(disabled) = caller["toolChoice"]["disableParallelToolUse"].as_bool() {
            body["parallel_tool_calls"] = json!(!disabled);
        }
    }
    Ok(())
}

fn minimax_options(caller: &Value, body: &mut Value) -> Result<(), Error> {
    let invalid = || error("INVALID_REQUEST", "Invalid MiniMax Chat provider options");
    let options = caller
        .get("providerOptions")
        .map(|value| value.as_object().ok_or_else(invalid))
        .transpose()?;
    body["reasoning_split"] = json!(true);
    if let Some(options) = options {
        if let Some(split) = options.get("reasoningSplit") {
            if !split.is_boolean() {
                return Err(invalid());
            }
            body["reasoning_split"] = split.clone();
        }
        if let Some(thinking) = options.get("thinking") {
            if !thinking.is_object() || !thinking["type"].is_string() {
                return Err(invalid());
            }
            body["thinking"] = json!({"type":thinking["type"]});
        }
    }
    Ok(())
}

fn moonshot_options(caller: &Value, body: &mut Value) -> Result<(), Error> {
    let invalid = || error("INVALID_REQUEST", "Invalid Moonshot Chat provider options");
    let options = caller
        .get("providerOptions")
        .map(|value| value.as_object().ok_or_else(invalid))
        .transpose()?;
    if let Some(options) = options {
        if let Some(effort) = options.get("reasoningEffort") {
            if !effort.is_string() {
                return Err(invalid());
            }
            body["reasoning_effort"] = effort.clone();
        }
        if let Some(thinking) = options.get("thinking") {
            if !thinking.is_object() || !thinking["type"].is_string() {
                return Err(invalid());
            }
            let mut mapped = json!({"type":thinking["type"]});
            if let Some(keep) = thinking.get("keep") {
                if !keep.is_string() && !keep.is_null() {
                    return Err(error(
                        "INVALID_REQUEST",
                        "Invalid Moonshot Chat thinking.keep: expected a string or null",
                    ));
                }
                mapped["keep"] = keep.clone();
            }
            body["thinking"] = mapped;
        }
    }
    Ok(())
}

fn zai_options(caller: &Value, body: &mut Value) -> Result<(), Error> {
    let invalid = || error("INVALID_REQUEST", "Invalid Z.AI Chat provider options");
    let options = caller
        .get("providerOptions")
        .map(|value| value.as_object().ok_or_else(invalid))
        .transpose()?;
    if let Some(options) = options {
        for (source, target) in [
            ("reasoningEffort", "reasoning_effort"),
            ("requestID", "request_id"),
            ("userID", "user_id"),
        ] {
            if let Some(value) = options.get(source) {
                if !value.is_string() {
                    return Err(invalid());
                }
                body[target] = value.clone();
            }
        }
        for (source, target) in [("toolStream", "tool_stream"), ("doSample", "do_sample")] {
            if let Some(value) = options.get(source) {
                if !value.is_boolean() {
                    return Err(invalid());
                }
                body[target] = value.clone();
            }
        }
        if let Some(thinking) = options.get("thinking") {
            if !thinking.is_object() {
                return Err(invalid());
            }
            let mut mapped = json!({});
            if let Some(kind) = thinking.get("type") {
                if !kind.is_string() {
                    return Err(invalid());
                }
                mapped["type"] = kind.clone();
            }
            if let Some(clear) = thinking.get("clear_thinking") {
                if !clear.is_boolean() {
                    return Err(invalid());
                }
                mapped["clear_thinking"] = clear.clone();
            }
            body["thinking"] = mapped;
        }
        if let Some(format) = options.get("responseFormat") {
            if !format.is_object() || !format["type"].is_string() {
                return Err(invalid());
            }
            body["response_format"] = json!({"type":format["type"]});
        }
    }
    if body.get("tool_stream").is_none()
        && body
            .get("tools")
            .and_then(Value::as_array)
            .is_some_and(|tools| !tools.is_empty())
    {
        static GLM: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
            regex::Regex::new(r"(?i)(?:^|/)glm-(\d+)(?:\.(\d+))?(?:-|$)").unwrap()
        });
        if let Some(version) = caller["model"]["id"]
            .as_str()
            .and_then(|id| GLM.captures(id))
        {
            let major = version[1].parse::<u64>().unwrap_or(u64::MAX);
            let minor = version
                .get(2)
                .map_or(0, |minor| minor.as_str().parse::<u64>().unwrap_or(u64::MAX));
            if major > 4 || (major == 4 && minor >= 6) {
                body["tool_stream"] = json!(true);
            }
        }
    }
    Ok(())
}

fn quota_text(text: &str) -> bool {
    static QUOTA: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
        regex::Regex::new(r"(?i)insufficient[-_\s]?(?:quota|balance)|quota[-_\s]?exceeded|budget exceeded|usage limit|limit exhausted|package has expired|plan does not yet include").unwrap()
    });
    // Match the protocol's negative lookbehinds with bounded prefix checks;
    // scanning the whole body for each quota match would be quadratic.
    let ends = |prefix: &str, suffix: &[u8]| {
        prefix
            .as_bytes()
            .get(prefix.len().saturating_sub(suffix.len())..)
            .is_some_and(|tail| tail.eq_ignore_ascii_case(suffix))
    };
    QUOTA.find_iter(text).any(|quota| {
        let prefix = &text[..quota.start()];
        let matched = quota.as_str();
        if matched
            .get(..5)
            .is_some_and(|start| start.eq_ignore_ascii_case("quota"))
            && ends(prefix, b"token_")
        {
            return false;
        }
        if matched
            .get(..5)
            .is_some_and(|start| start.eq_ignore_ascii_case("limit"))
        {
            if ends(prefix, b"rate") {
                return false;
            }
            if let Some(separator) = prefix.chars().next_back().filter(|character| {
                *character == '-' || *character == '_' || character.is_whitespace()
            }) {
                if ends(&prefix[..prefix.len() - separator.len_utf8()], b"rate") {
                    return false;
                }
            }
        }
        true
    })
}

fn openrouter_options(caller: &Value, body: &mut Value) {
    let options = caller.get("providerOptions").and_then(Value::as_object);
    let mut extensions = serde_json::Map::new();
    if let Some(options) = options {
        for (key, value) in options {
            let valid = match key.as_str() {
                "models" => value
                    .as_array()
                    .is_some_and(|values| values.iter().all(Value::is_string)),
                "plugins" => value
                    .as_array()
                    .is_some_and(|values| values.iter().all(Value::is_object)),
                "provider" | "debug" | "web_search_options" | "reasoning" => value.is_object(),
                "user" => value.is_string(),
                "usage" | "promptCacheKey" => false,
                _ => !body.as_object().unwrap().contains_key(key),
            };
            if valid {
                extensions.insert(key.clone(), value.clone());
            }
        }
    }
    if let Some(mut reasoning) = extensions.remove("reasoning") {
        if let (Some(budget), Some(max)) = (
            reasoning["max_tokens"].as_f64(),
            caller["generation"]["maxTokens"].as_f64(),
        ) {
            if budget > max / 2.0 {
                reasoning["max_tokens"] = json!((max / 2.0).floor().max(1024.0) as u64);
            }
        }
        extensions.insert("reasoning".into(), reasoning);
    }
    match options.and_then(|options| options.get("usage")) {
        None | Some(Value::Bool(true)) => {
            extensions.insert("usage".into(), json!({"include":true}));
        }
        Some(Value::Bool(false)) => {
            extensions.insert("usage".into(), json!({"include":false}));
        }
        Some(value) if value.is_object() => {
            extensions.insert("usage".into(), value.clone());
        }
        _ => {}
    }
    body.as_object_mut().unwrap().extend(extensions);
}

fn router_cache(part: &Value, remaining: &mut usize) -> Option<Value> {
    let cache = part.get("cache")?;
    if *remaining == 0 {
        return None;
    }
    *remaining -= 1;
    let mut value = json!({"type":"ephemeral"});
    if let Some(ttl) = cache.get("ttl") {
        value["ttl"] = ttl.clone();
    }
    Some(value)
}

// Match the gateway cache policy before lowering: manual hints reserve budget;
// automatic hints depend on the upstream family, not the gateway hostname.
pub(crate) fn router_policy(caller: &mut Value) {
    // Leave malformed public inputs to the existing request validator.
    if caller
        .get("messages")
        .is_some_and(|messages| !messages.is_array())
        || (caller.get("messages").is_none() && !caller["prompt"].is_string())
    {
        return;
    }
    let policy = caller.get("cache").cloned().unwrap_or(Value::Null);
    let auto = policy.is_null()
        || policy == "auto"
        || policy.as_object().is_some_and(|p| {
            ["tools", "system", "messages"]
                .iter()
                .all(|key| !p.contains_key(*key))
        });
    let format = caller["model"]["compatibility"]["cacheFormat"].as_str();
    let id = caller["model"]["id"]
        .as_str()
        .unwrap_or("")
        .strip_prefix('~')
        .unwrap_or(caller["model"]["id"].as_str().unwrap_or(""));
    let qwen = format == Some("alibaba")
        || (format != Some("anthropic")
            && (id.starts_with("qwen/") || id.starts_with("alibaba/qwen")));
    let enabled = format.is_some_and(|format| matches!(format, "alibaba" | "anthropic"))
        || id.starts_with("anthropic/")
        || qwen;
    let tools = if auto {
        enabled && !qwen
    } else {
        policy["tools"] == true && format != Some("alibaba")
    };
    let system = if auto {
        enabled
    } else {
        policy["system"] == true
    };
    let strategy = if auto && enabled {
        json!({"tail":1})
    } else {
        policy["messages"].clone()
    };
    let mut messages = caller
        .get("messages")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_else(|| {
            caller["prompt"]
                .as_str()
                .map(|text| vec![json!({"role":"user","content":text})])
                .unwrap_or_default()
        });
    if let Some(system) = caller.get("system") {
        let content = if let Some(text) = system.as_str() {
            json!(text)
        } else {
            system.clone()
        };
        if content.as_str().is_some_and(|text| !text.is_empty()) || content.is_array() {
            messages.insert(0, json!({"role":"system","content":content}));
        }
    }
    let manual = caller["tools"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|tool| tool.get("cache").is_some())
        .count()
        + messages
            .iter()
            .flat_map(|message| message["content"].as_array().into_iter().flatten())
            .filter(|part| part.get("cache").is_some())
            .count();
    let mut remaining = 4usize.saturating_sub(manual);
    let mut hint = json!({"type":"ephemeral"});
    if let Some(ttl) = policy.get("ttl") {
        hint["ttl"] = ttl.clone();
    }
    if tools {
        if let Some(tool) = caller
            .get_mut("tools")
            .and_then(Value::as_array_mut)
            .and_then(|tools| tools.last_mut())
        {
            router_mark(tool, &hint, &mut remaining);
        }
    }
    if system {
        let positions: Vec<_> = messages
            .iter()
            .enumerate()
            .filter(|(_, message)| message["role"] == "system")
            .map(|(index, _)| index)
            .collect();
        let mut boundaries = Vec::new();
        for index in positions {
            if let Some(parts) = messages[index]["content"].as_array() {
                for part in 0..parts.len() {
                    boundaries.push((index, Some(part)));
                }
            } else {
                boundaries.push((index, None));
            }
        }
        if let Some(first) = boundaries.first().copied() {
            router_mark_boundary(&mut messages, first, &hint, &mut remaining);
        }
        if boundaries.len() > 1 {
            router_mark_boundary(
                &mut messages,
                *boundaries.last().unwrap(),
                &hint,
                &mut remaining,
            );
        }
    }
    let selected: Vec<_> = match strategy.as_str() {
        Some("latest-user-message") => messages
            .iter()
            .rposition(|message| message["role"] == "user")
            .into_iter()
            .collect(),
        Some("latest-assistant") => messages
            .iter()
            .rposition(|message| message["role"] == "assistant")
            .into_iter()
            .collect(),
        _ => {
            let count = strategy["tail"].as_u64().unwrap_or(0) as usize;
            let positions: Vec<_> = messages
                .iter()
                .enumerate()
                .filter(|(_, message)| message["role"] != "system")
                .map(|(index, _)| index)
                .collect();
            positions
                .into_iter()
                .rev()
                .take(count)
                .collect::<Vec<_>>()
                .into_iter()
                .rev()
                .collect()
        }
    };
    for index in selected {
        let part = messages[index]["content"].as_array().and_then(|parts| {
            parts
                .iter()
                .rposition(|part| part["type"] == "text")
                .or_else(|| {
                    parts.iter().rposition(|part| {
                        !matches!(part["type"].as_str(), Some("compaction" | "effort"))
                    })
                })
        });
        router_mark_boundary(&mut messages, (index, part), &hint, &mut remaining);
    }
    caller["messages"] = json!(messages);
}

fn router_mark(part: &mut Value, hint: &Value, remaining: &mut usize) {
    if *remaining > 0 && part.is_object() && part.get("cache").is_none() {
        part["cache"] = hint.clone();
        *remaining -= 1;
    }
}

fn router_mark_boundary(
    messages: &mut [Value],
    (index, part): (usize, Option<usize>),
    hint: &Value,
    remaining: &mut usize,
) {
    if let Some(part) = part {
        router_mark(&mut messages[index]["content"][part], hint, remaining);
        return;
    }
    if let Some(text) = messages[index]["content"].as_str() {
        if *remaining > 0 {
            messages[index]["content"] = json!([{"type":"text","text":text,"cache":hint}]);
            *remaining -= 1;
        }
    }
}
