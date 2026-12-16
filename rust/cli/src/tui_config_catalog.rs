use super::{resolve_package, BUILTIN_PACKAGES};
use serde_json::{json, Map, Value};

// Product snapshot from OpenCode 2.3.2, revision
// 0cb1d0f04eade50562487292f53f5146cb07734d:
// packages/core/src/models-dev/snapshot.txt
// Git blob: a3f790d8a5ab25e8af831afba69940c2f98ed602.
// This embedded asset never reads the acceptance workspace or fetches a catalog.
const SNAPSHOT: &str = include_str!("../assets/models-dev-2.3.2.json");

pub(super) fn load(ids: &[String]) -> (Map<String, Value>, Map<String, Value>) {
    let catalog: Value =
        serde_json::from_str(SNAPSHOT).expect("bundled models.dev snapshot is JSON");
    let mut providers = Map::new();
    let mut models = Map::new();
    for id in ids {
        let source = &catalog[id];
        let Some(entries) = source["models"].as_object() else {
            continue;
        };
        let entries: Vec<_> = entries
            .values()
            .filter_map(|model| {
                if model["type"] != "chat" {
                    return None;
                }
                let (package, url) = route(id, model)?;
                Some((model, package, url))
            })
            .collect();
        let Some(package) = most_common(entries.iter().map(|(_, package, _)| package.as_str()))
        else {
            continue;
        };
        let url = entries
            .iter()
            .all(|(_, _, url)| url.is_some())
            .then(|| most_common(entries.iter().filter_map(|(_, _, url)| url.as_deref())))
            .flatten();
        let mut provider =
            json!({"id":id,"name":source["name"],"activation":"auto","package":package});
        if let Some(url) = url {
            provider["settings"] = json!({"baseURL":url});
        }
        let mut definitions = Map::new();
        for (model, model_package, model_url) in &entries {
            let Some(model_id) = model["id"].as_str() else {
                continue;
            };
            let mut item = json!({"id":model_id,"modelID":model_id,"providerID":id,"name":model["name"],"type":"chat","enabled":true,"status":model.get("status").filter(|status| matches!(status.as_str(),Some("alpha"|"beta"|"deprecated"))).cloned().unwrap_or(json!("active")),"variants":[],"time":{"released":released(model["release_date"].as_str().unwrap_or(""))},"cost":cost(&model["cost"]),"capabilities":{"tools":model["capabilities"]["tools"]["supported"],"input":modalities(&model["modalities"]["input"]),"output":modalities(&model["modalities"]["output"])} ,"limit":{"context":model["limit"].get("context").cloned().unwrap_or(json!(0)),"output":model["limit"].get("output").cloned().unwrap_or(json!(0))}});
            if let Some(input) = model["limit"].get("input") {
                item["limit"]["input"] = input.clone();
            }
            if let Some(family) = model.get("family") {
                item["family"] = family.clone();
            }
            if let Some(temperature) = model["capabilities"].get("temperature") {
                item["capabilities"]["temperature"] = temperature.clone();
            }
            if model_package != package {
                item["package"] = json!(model_package);
            }
            if model_url
                .as_deref()
                .is_some_and(|model_url| Some(model_url) != url)
            {
                item["settings"]["baseURL"] = json!(model_url);
            }
            if matches!(
                model_package.as_str(),
                "@opencode/ai/providers/openai-compatible"
                    | "@opencode/ai/providers/anthropic-compatible"
            ) {
                item["settings"]["provider"] = json!(id);
            }
            definitions.insert(model_id.to_owned(), item);
        }
        providers.insert(id.clone(), provider);
        models.insert(id.clone(), Value::Object(definitions));
    }
    (providers, models)
}

fn route(id: &str, model: &Value) -> Option<(String, Option<String>)> {
    for (protocol, api) in model["api"].as_object()? {
        let native = api["sdk"]["opencodeai"]
            .as_str()
            .filter(|name| !name.starts_with("@opencode/ai/") || BUILTIN_PACKAGES.contains(name));
        let sdk = api["sdk"]["aisdk"].as_str();
        let package = native.map(str::to_owned).or_else(|| {
            let sdk = sdk?;
            let specifier = format!("aisdk:{sdk}");
            let settings = json!({"useCompletionUrls":protocol == "chat-completions"});
            Some(
                resolve_package(&specifier, id, &settings, model["id"].as_str())
                    .unwrap_or(specifier),
            )
        });
        let Some(package) = package else {
            continue;
        };
        let own_url = matches!(
            package.as_str(),
            "@opencode/ai/providers/amazon-bedrock"
                | "@opencode/ai/providers/azure/chat"
                | "@opencode/ai/providers/azure/images"
                | "@opencode/ai/providers/azure/messages"
                | "@opencode/ai/providers/azure/responses"
                | "@opencode/ai/providers/cloudflare-ai-gateway"
                | "@opencode/ai/providers/cloudflare-ai-gateway/decisions"
                | "@opencode/ai/providers/cloudflare-workers-ai"
                | "@opencode/ai/providers/cloudflare-workers-ai/decisions"
                | "@opencode/ai/providers/cloudflare-workers-ai/images"
                | "@opencode/ai/providers/google-vertex/gemini"
                | "@opencode/ai/providers/google-vertex/images"
                | "@opencode/ai/providers/google-vertex/messages"
                | "aisdk:@jerome-benoit/sap-ai-provider-v2"
                | "aisdk:watsonx-ai-provider"
        );
        let url = (!own_url)
            .then(|| {
                api["base_url"]
                    .as_str()
                    .filter(|url| !url.is_empty())
                    .map(str::to_owned)
            })
            .flatten();
        return Some((package, url));
    }
    None
}

fn most_common<'a>(values: impl Iterator<Item = &'a str>) -> Option<&'a str> {
    let mut counts: Vec<(&str, usize)> = Vec::new();
    for value in values {
        if let Some((_, count)) = counts.iter_mut().find(|(key, _)| *key == value) {
            *count += 1;
            continue;
        }
        counts.push((value, 1));
    }
    counts
        .iter()
        .fold(None, |best: Option<(&str, usize)>, entry| {
            if best.is_none_or(|(_, count)| entry.1 > count) {
                return Some(*entry);
            }
            best
        })
        .map(|(value, _)| value)
}

fn modalities(value: &Value) -> Vec<String> {
    let mut result = Vec::new();
    for value in value
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
    {
        let kind = if value == "application/pdf" {
            "pdf"
        } else {
            value.split('/').next().unwrap_or(value)
        };
        let kind = if matches!(kind, "text" | "image" | "audio" | "video" | "pdf") {
            kind
        } else {
            value
        };
        if !result.iter().any(|value| value == kind) {
            result.push(kind.to_owned());
        }
    }
    result
}

fn released(value: &str) -> i64 {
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

fn cost(value: &Value) -> Value {
    let input = &value["text"]["input"];
    let output = &value["text"]["output"];
    let cache = &input["cache"];
    let write = cache
        .get("write")
        .or_else(|| cache["explicit"].get("write"));
    let write = write.map(|write| {
        write
            .as_object()
            .and_then(|values| values.values().next())
            .unwrap_or(write)
    });
    json!([{"input":input.get("price").cloned().unwrap_or(json!(0)),"output":output.get("price").cloned().unwrap_or(json!(0)),"cache":{"read":cache.get("read").cloned().unwrap_or(json!(0)),"write":write.cloned().unwrap_or(json!(0))}}])
}
