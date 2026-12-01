use serde_json::{json, Value};

pub(super) fn normalize(raw: &Value) -> Value {
    let input = counter(raw.get("prompt_tokens"));
    let output = counter(raw.get("completion_tokens"));
    let read = [
        raw.pointer("/prompt_tokens_details/cached_tokens"),
        raw.get("prompt_cache_hit_tokens"),
        raw.get("cached_tokens"),
    ]
    .into_iter()
    .find_map(counter);
    let write = counter(raw.pointer("/prompt_tokens_details/cache_write_tokens"));
    let reasoning = counter(raw.pointer("/completion_tokens_details/reasoning_tokens"));
    let mut usage = json!({"providerMetadata":{"openai":raw}});
    for (name, value) in [
        ("inputTokens", input),
        ("outputTokens", output),
        ("cacheReadInputTokens", read),
        ("cacheWriteInputTokens", write),
        ("reasoningTokens", reasoning),
        (
            "nonCachedInputTokens",
            input.map(|input| (input - read.unwrap_or(0.0) - write.unwrap_or(0.0)).max(0.0)),
        ),
        (
            "totalTokens",
            counter(raw.get("total_tokens")).or_else(|| {
                (input.is_some() || output.is_some())
                    .then(|| input.unwrap_or(0.0) + output.unwrap_or(0.0))
            }),
        ),
    ] {
        if let Some(value) = value.and_then(serde_json::Number::from_f64) {
            usage[name] = Value::Number(value);
        }
    }
    usage
}

fn counter(value: Option<&Value>) -> Option<f64> {
    value
        .and_then(Value::as_f64)
        .filter(|value| value.is_finite())
}
