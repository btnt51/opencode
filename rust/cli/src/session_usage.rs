//! Normalize provider usage once and freeze the execution-time price.
use serde_json::{json, Value};

pub fn tokens(usage: &Value) -> Value {
    let read = number(&usage["cacheReadInputTokens"]);
    let write = number(&usage["cacheWriteInputTokens"]);
    let reasoning = number(&usage["reasoningTokens"]);
    json!({"input":usage.get("nonCachedInputTokens").map(number).unwrap_or_else(|| (number(&usage["inputTokens"])-read-write).max(0.0)) as u64,
        "output":usage.get("visibleOutputTokens").map(number).unwrap_or_else(|| (number(&usage["outputTokens"])-reasoning).max(0.0)) as u64,
        "reasoning":reasoning as u64,"cache":{"read":read as u64,"write":write as u64}})
}

pub fn record(message: &mut Value, prices: &Value) {
    let Some(usage) = message.get("usage").filter(|usage| usage.is_object()) else {
        return;
    };
    let normalized = tokens(usage);
    let cost = reported_cost(usage).unwrap_or_else(|| calculate_cost(prices, &normalized));
    message["tokens"] = normalized;
    message["cost"] = json!(cost);
}

pub fn calculate_cost(prices: &Value, tokens: &Value) -> f64 {
    let Some(prices) = prices.as_array() else {
        return 0.0;
    };
    let context = number(&tokens["input"])
        + number(&tokens["cache"]["read"])
        + number(&tokens["cache"]["write"]);
    let price = prices
        .iter()
        .filter(|price| {
            price["tier"]["type"] == "context"
                && price["tier"]["size"]
                    .as_f64()
                    .is_some_and(|size| context > size)
        })
        .max_by(|a, b| number(&a["tier"]["size"]).total_cmp(&number(&b["tier"]["size"])))
        .or_else(|| prices.iter().find(|price| price.get("tier").is_none()));
    let Some(price) = price else {
        return 0.0;
    };
    (number(&tokens["input"]) * number(&price["input"])
        + (number(&tokens["output"]) + number(&tokens["reasoning"])) * number(&price["output"])
        + number(&tokens["cache"]["read"]) * number(&price["cache"]["read"])
        + number(&tokens["cache"]["write"]) * number(&price["cache"]["write"]))
        / 1_000_000.0
}

pub fn number(value: &Value) -> f64 {
    value
        .as_f64()
        .filter(|value| value.is_finite() && *value >= 0.0)
        .unwrap_or(0.0)
}

pub fn reported_cost(usage: &Value) -> Option<f64> {
    usage["cost"]
        .as_f64()
        .filter(|cost| cost.is_finite() && *cost >= 0.0)
        .or_else(|| {
            usage["providerMetadata"]
                .as_object()?
                .values()
                .find_map(|raw| {
                    raw["cost"]
                        .as_f64()
                        .filter(|cost| cost.is_finite() && *cost >= 0.0)
                })
        })
}
