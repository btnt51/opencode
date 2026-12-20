use serde_json::{json, Map, Value};

// ModelsDev.decodeSnapshot from OpenCode 2.3.2 at
// 0cb1d0f04eade50562487292f53f5146cb07734d. The product asset contains
// normalized definitions, not materialized HTTP responses.
const SNAPSHOT: &str = include_str!("models-dev-2.3.2.json");

pub(super) fn load(ids: &[String]) -> (Map<String, Value>, Map<String, Value>) {
    let catalog: Vec<Value> =
        serde_json::from_str(SNAPSHOT).expect("bundled models.dev snapshot is JSON");
    let mut providers = Map::new();
    let mut models = Map::new();
    for source in catalog {
        let id = source["info"]["id"].as_str().expect("catalog provider ID");
        if !ids.iter().any(|value| value == id) && id != "opencode" {
            continue;
        }
        if matches!(id, "azure-cognitive-services" | "google-vertex-anthropic") {
            continue;
        }
        let mut provider = source["info"].clone();
        provider["integrationID"] = json!(id);
        if id == "opencode"
            && !super::enabled("OPENCODE_DISABLE_FREE_MODELS")
            && std::env::var("OPENCODE_API_KEY")
                .ok()
                .is_none_or(|key| key.is_empty())
        {
            provider["activation"] = json!("enabled");
            provider["settings"]["apiKey"] = json!("public");
        }
        // Credential values stay in the integration service. Only availability
        // is needed to decide whether these definitions can be offered.
        let connected = source["environment"].as_array().is_some_and(|names| {
            names
                .iter()
                .filter_map(Value::as_str)
                .any(|name| std::env::var(name).is_ok_and(|value| !value.is_empty()))
        });
        if connected {
            provider["activation"] = json!("enabled");
        }
        let definitions = source["models"]
            .as_array()
            .expect("catalog model definitions")
            .iter()
            .filter(|model| {
                model["status"] != "deprecated"
                    && (model["type"] != "chat" || supports_text(model))
                    && !(id == "amazon-bedrock"
                        && BEDROCK_PROFILE_ONLY.contains(&model["modelID"].as_str().unwrap_or("")))
            })
            .map(|model| {
                (
                    model["id"].as_str().expect("catalog model ID").to_owned(),
                    model.clone(),
                )
            })
            .collect();
        models.insert(id.into(), Value::Object(definitions));
        providers.insert(id.into(), provider);
    }
    (providers, models)
}

pub(super) fn supports_text(model: &Value) -> bool {
    ["input", "output"].iter().all(|key| {
        model["capabilities"][*key].as_array().is_some_and(|items| {
            items.is_empty()
                || items
                    .iter()
                    .any(|item| item.as_str().is_some_and(|item| item.starts_with("text")))
        })
    })
}

const BEDROCK_PROFILE_ONLY: &[&str] = &[
    "amazon.nova-2-lite-v1:0",
    "anthropic.claude-fable-5",
    "anthropic.claude-fable-5-1",
    "anthropic.claude-haiku-4-5-20251001-v1:0",
    "anthropic.claude-haiku-5-5",
    "anthropic.claude-opus-4-1-20250805-v1:0",
    "anthropic.claude-opus-4-5-20251101-v1:0",
    "anthropic.claude-opus-4-7",
    "anthropic.claude-opus-4-8",
    "anthropic.claude-opus-5",
    "anthropic.claude-sonnet-4-5-20250929-v1:0",
    "anthropic.claude-sonnet-5",
    "anthropic.claude-sonnet-5-5",
    "deepseek.r1-v1:0",
    "meta.llama4-maverick-17b-instruct-v1:0",
    "meta.llama4-scout-17b-instruct-v1:0",
    "mistral.pixtral-large-2502-v1:0",
    "writer.palmyra-x4-v1:0",
    "writer.palmyra-x5-v1:0",
];

pub(super) fn released(value: &str) -> i64 {
    let parts: Vec<_> = value
        .split('-')
        .filter_map(|part| part.parse::<i64>().ok())
        .collect();
    let Some(&year) = parts.first().filter(|&&year| (1970..=9999).contains(&year)) else {
        return 0;
    };
    let month = parts.get(1).copied().unwrap_or(1);
    let day = parts.get(2).copied().unwrap_or(1);
    if !(1..=12).contains(&month) || !(1..=31).contains(&day) {
        return 0;
    }
    let leap = |year: i64| year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    let days = (1970..year)
        .map(|year| if leap(year) { 366 } else { 365 })
        .sum::<i64>();
    let months = [
        31,
        if leap(year) { 29 } else { 28 },
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ];
    (days + months[..(month - 1) as usize].iter().sum::<i64>() + day - 1) * 86400000
}

// Derive Claude's price lookup from the existing production catalog once.
// This keeps the bridge independent of a second shipped copy of the prices.
pub(super) fn claude_prices() -> &'static Map<String, Value> {
    static PRICES: std::sync::LazyLock<Map<String, Value>> = std::sync::LazyLock::new(|| {
        serde_json::from_str::<Vec<Value>>(SNAPSHOT)
            .expect("bundled models.dev snapshot is JSON")
            .into_iter()
            .filter(|provider| {
                matches!(
                    provider["info"]["id"].as_str(),
                    Some("anthropic" | "amazon-bedrock" | "google-vertex" | "azure")
                )
            })
            .map(|provider| {
                let models = provider["models"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|model| {
                        (
                            model["id"].as_str().unwrap().to_owned(),
                            model["cost"].clone(),
                        )
                    })
                    .collect();
                (
                    provider["info"]["id"].as_str().unwrap().to_owned(),
                    Value::Object(models),
                )
            })
            .collect()
    });
    &PRICES
}
