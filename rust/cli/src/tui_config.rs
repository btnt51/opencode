use crate::plugin_config::parse_jsonc;
use serde_json::{json, Map, Value};
use std::path::{Path, PathBuf};

#[path = "tui_config_catalog.rs"]
mod catalog;
#[path = "tui_variants.rs"]
mod variants;

pub(crate) struct Config {
    pub(crate) entries: Vec<Value>,
    pub(super) providers: Vec<Value>,
    pub(crate) models: Vec<Value>,
}

impl Config {
    pub(crate) fn load(directory: &str) -> Self {
        Self::load_scope(directory, true)
    }
    pub(crate) fn load_base(directory: &str) -> Self {
        Self::load_scope(directory, false)
    }
    fn load_scope(directory: &str, include_project: bool) -> Self {
        let mut config = Self {
            entries: Vec::new(),
            providers: Vec::new(),
            models: Vec::new(),
        };
        let global = std::env::var_os("OPENCODE_CONFIG_DIR")
            .map(absolute)
            .or_else(|| {
                std::env::var_os("XDG_CONFIG_HOME")
                    .map(|path| absolute(path).join("opencode"))
                    .or_else(|| {
                        std::env::var_os("HOME").map(|path| absolute(path).join(".config/opencode"))
                    })
            });
        if let Some(path) = &global {
            if path.is_dir() || std::env::var_os("OPENCODE_CONFIG_DIR").is_some() {
                config.load_directory(path);
            }
        }
        if let Some(path) = std::env::var_os("OPENCODE_CONFIG") {
            config.load_file(&absolute(path));
        }
        let directory = absolute(directory);
        let ancestors: Vec<_> = directory.ancestors().collect();
        let project = include_project && project_enabled();
        for path in ancestors.iter().rev().filter(|_| project) {
            for name in ["opencode.json", "opencode.jsonc"] {
                let file = path.join(name);
                if global
                    .as_ref()
                    .is_some_and(|root| file.parent() == Some(root))
                {
                    continue;
                }
                config.load_file(&file);
            }
        }
        for path in ancestors.iter().rev().filter(|_| project) {
            let path = path.join(".opencode");
            if path.is_dir() && global.as_ref() != Some(&path) {
                config.load_directory(&path);
            }
        }
        if let Ok(content) = std::env::var("OPENCODE_CONFIG_CONTENT") {
            config.load_document(&content, None);
        }
        if Path::new("/etc/opencode").is_dir() {
            config.load_directory(Path::new("/etc/opencode"));
        }
        config.fold();
        config
    }

    fn load_directory(&mut self, path: &Path) {
        for name in ["opencode.json", "opencode.jsonc"] {
            self.load_file(&path.join(name));
        }
        self.entries.push(json!({"type":"directory", "path":path}));
    }

    fn load_file(&mut self, path: &Path) {
        if let Ok(content) = std::fs::read_to_string(path) {
            self.load_document(&content, Some(path));
        }
    }

    fn load_document(&mut self, content: &str, path: Option<&Path>) {
        let Some(mut info) = parse_jsonc(content).filter(Value::is_object) else {
            return;
        };
        crate::plugin_config::normalize(&mut info, path);
        let mut entry = json!({"type":"document","info":info});
        if let Some(path) = path {
            entry["path"] = json!(path);
        }
        self.entries.push(entry);
    }

    pub(super) fn claude_models(&self, discovered: &[Value]) -> Vec<Value> {
        let mut config = Self {
            entries: self.entries.clone(),
            providers: Vec::new(),
            models: Vec::new(),
        };
        config.fold_with_claude(discovered);
        config
            .models
            .into_iter()
            .filter(|model| model["providerID"] == "claude-agent")
            .collect()
    }

    fn fold(&mut self) {
        self.fold_with_claude(&[]);
    }

    fn fold_with_claude(&mut self, claude: &[Value]) {
        let mut ids: Vec<_> = self
            .entries
            .iter()
            .filter_map(|entry| entry["info"]["providers"].as_object())
            .flat_map(|providers| {
                providers.iter().flat_map(|(id, item)| {
                    std::iter::once(id.clone()).chain(item["canonical"].as_str().map(str::to_owned))
                })
            })
            .collect();
        if !claude.is_empty() && !ids.iter().any(|id| id == "claude-agent") {
            ids.push("claude-agent".into());
        }
        if ids.is_empty() {
            return;
        }
        let (mut providers, mut bases) = catalog::load(&ids);
        if ids.iter().any(|id| id == "claude-agent") {
            providers.insert("claude-agent".into(), json!({"id":"claude-agent","name":"Claude Agent","activation":"auto","package":"aisdk:@opencode/claude-agent"}));
            let prices = catalog::claude_prices();
            bases.insert(
                "claude-agent".into(),
                Value::Object(
                    claude
                        .iter()
                        .map(|model| {
                            let mut model = model.clone();
                            let source = model["priceSource"].as_str().unwrap_or("");
                            let id = model["resolvedModel"]
                                .as_str()
                                .unwrap_or_else(|| model["id"].as_str().unwrap_or(""));
                            let id = id.strip_suffix("[1m]").unwrap_or(id);
                            let priced = prices.get(source);
                            model["cost"] = priced
                                .and_then(|priced| {
                                    priced
                                        .get(id)
                                        .or_else(|| {
                                            priced.get(id.strip_prefix("anthropic.").unwrap_or(id))
                                        })
                                        .or_else(|| priced.get(format!("{id}@default")))
                                })
                                .cloned()
                                .unwrap_or_else(|| json!([]));
                            model.as_object_mut().unwrap().remove("priceSource");
                            model.as_object_mut().unwrap().remove("resolvedModel");
                            (model["id"].as_str().unwrap().to_owned(), model)
                        })
                        .collect(),
                ),
            );
            if !claude.is_empty() {
                providers.get_mut("claude-agent").unwrap()["activation"] = json!("enabled");
            }
        }
        let catalog_packages: Map<String, Value> = providers
            .iter()
            .filter_map(|(id, provider)| {
                provider
                    .get("package")
                    .map(|package| (id.clone(), package.clone()))
            })
            .collect();
        let mut definitions: Map<String, Value> = bases
            .iter()
            .map(|(id, models)| {
                (
                    id.clone(),
                    Value::Object(
                        models
                            .as_object()
                            .unwrap()
                            .keys()
                            .map(|id| (id.clone(), json!({})))
                            .collect(),
                    ),
                )
            })
            .collect();
        for entry in &self.entries {
            let Some(items) = entry["info"]["providers"].as_object() else {
                continue;
            };
            for (id, item) in items {
                if !item.is_object() {
                    continue;
                }
                // Copy the source at this document's position. Later source
                // overlays must not change an already configured alias.
                if let Some(canonical) = item["canonical"].as_str() {
                    if providers
                        .get(id)
                        .and_then(|provider: &Value| provider["canonical"].as_str())
                        != Some(canonical)
                    {
                        let mut provider = providers
                            .get(canonical)
                            .cloned()
                            .unwrap_or_else(|| json!({"name":id}));
                        if let Some(integration) = providers
                            .get(id)
                            .and_then(|provider| provider.get("integrationID"))
                        {
                            provider["integrationID"] = integration.clone();
                        } else {
                            provider.as_object_mut().unwrap().remove("integrationID");
                        }
                        provider["id"] = json!(id);
                        provider["canonical"] = json!(canonical);
                        provider["activation"] = json!("enabled");
                        providers.insert(id.clone(), provider);
                    }
                }
                let source_id = item["canonical"]
                    .as_str()
                    .or_else(|| {
                        providers
                            .get(id)
                            .and_then(|provider| provider["canonical"].as_str())
                    })
                    .unwrap_or(id)
                    .to_owned();
                if let Some(models) = item["models"].as_object() {
                    for (model_id, definition) in models {
                        if bases
                            .get(id)
                            .and_then(|models| models.get(model_id))
                            .is_some()
                        {
                            continue;
                        }
                        let base = bases
                            .get(&source_id)
                            .and_then(|models| {
                                models
                                    .get(definition["modelID"].as_str().unwrap_or(model_id))
                                    .or_else(|| models.get(model_id))
                            })
                            .cloned();
                        if let Some(mut base) = base {
                            if item.get("package").is_some() {
                                base.as_object_mut().unwrap().remove("package");
                            }
                            bases.entry(id.clone()).or_insert_with(|| json!({}))[model_id] = base;
                        }
                    }
                }
                if item["settings"].get("baseURL").is_some() {
                    if let Some(models) = bases.get_mut(id).and_then(Value::as_object_mut) {
                        for model in models.values_mut() {
                            if let Some(settings) =
                                model.get_mut("settings").and_then(Value::as_object_mut)
                            {
                                settings.remove("baseURL");
                            }
                        }
                    }
                }
                let provider = providers.entry(id.clone()).or_insert_with(
                    || json!({"id":id,"name":id,"activation":"enabled","package":""}),
                );
                overlay(provider, item);
                provider["activation"] = json!("enabled");
                // Canonical aliases copy the normalized state at this point
                // in the document fold, including provider-specific routing.
                let canonical = provider["canonical"].as_str().map(str::to_owned);
                normalize(provider, id, canonical.as_deref(), None);
                if let Some(models) = item["models"].as_object() {
                    let defined = definitions.entry(id.clone()).or_insert_with(|| json!({}));
                    for (id, item) in models {
                        if !item.is_object() {
                            continue;
                        }
                        let model = defined
                            .as_object_mut()
                            .unwrap()
                            .entry(id.clone())
                            .or_insert_with(|| json!({}));
                        overlay(model, item);
                        for key in [
                            "type",
                            "family",
                            "releaseDate",
                            "capabilities",
                            "variants",
                            "cost",
                            "disabled",
                        ] {
                            if let Some(value) = item.get(key) {
                                if key == "capabilities" {
                                    merge(&mut model[key], value);
                                } else if key == "variants" {
                                    if !model[key].is_array() {
                                        model[key] = json!([]);
                                    }
                                    for variant in value.as_array().into_iter().flatten() {
                                        let items = model[key].as_array_mut().unwrap();
                                        let index = items
                                            .iter()
                                            .position(|item| item["id"] == variant["id"])
                                            .unwrap_or_else(|| {
                                                items.push(json!({"id":variant["id"]}));
                                                items.len() - 1
                                            });
                                        overlay(&mut items[index], variant);
                                    }
                                } else {
                                    model[key] = value.clone();
                                }
                            }
                        }
                        if let Some(limit) = item.get("limit") {
                            merge(&mut model["limit"], limit);
                        }
                    }
                }
            }
        }
        for (provider_id, models) in definitions {
            let provider = &providers[&provider_id];
            for (id, definition) in models.as_object().unwrap() {
                let base = bases.get(&provider_id).and_then(|models| models.get(id));
                let mut definition = definition.clone();
                if definition.get("package").is_none() {
                    if let Some(package) = base
                        .and_then(|base| base.get("package"))
                        .or_else(|| provider.get("package"))
                    {
                        definition["package"] = package.clone();
                    }
                }
                // Translate the model's own legacy request before it overlays
                // provider defaults, preserving model-level precedence.
                let model_id = definition["modelID"].as_str().unwrap_or(id).to_owned();
                normalize(
                    &mut definition,
                    &provider_id,
                    provider["canonical"].as_str(),
                    Some(&model_id),
                );
                let mut model = json!({"id":id,"modelID":id,"providerID":provider_id,"name":id,"enabled":true,"status":"active","variants":[],"time":{"released":0},"cost":[],"limit":{"context":200000,"output":32000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]}});
                if let Some(base) = base {
                    merge(&mut model, base);
                }
                overlay(&mut model, provider);
                // Provider display names describe the provider, not its models.
                model["name"] = base
                    .and_then(|base| base.get("name"))
                    .cloned()
                    .unwrap_or_else(|| json!(id));
                if let Some(base) = base {
                    overlay(&mut model, base);
                }
                model["id"] = json!(id);
                model["providerID"] = json!(provider_id);
                overlay(&mut model, &definition);
                if let Some(limit) = definition.get("limit") {
                    merge(&mut model["limit"], limit);
                }
                let base_package = base.and_then(|base| base.get("package")).or_else(|| {
                    catalog_packages.get(provider["canonical"].as_str().unwrap_or(&provider_id))
                });
                model_metadata(&mut model, &definition, base, base_package);
                if provider_id == "opencode"
                    && provider["settings"]["apiKey"] == "public"
                    && model["cost"].as_array().is_some_and(|costs| {
                        costs
                            .iter()
                            .any(|cost| cost["input"].as_f64().unwrap_or(0.0) > 0.0)
                    })
                    && definition.get("disabled").is_none()
                {
                    model["enabled"] = json!(false);
                }
                if let Some(settings) = model
                    .get_mut("settings")
                    .and_then(Value::as_object_mut)
                    .filter(|_| provider_id != "claude-agent")
                {
                    for key in [
                        "timeout",
                        "headerTimeout",
                        "chunkTimeout",
                        "transport",
                        "tls",
                    ] {
                        settings.remove(key);
                    }
                }
                if provider["activation"] == "enabled"
                    && (model["enabled"] == true || provider_id == "claude-agent")
                    && !(enabled("OPENCODE_DISABLE_FREE_MODELS")
                        && matches!(provider_id.as_str(), "opencode" | "opencode-go")
                        && !model["cost"].as_array().is_some_and(|costs| {
                            costs
                                .iter()
                                .any(|cost| cost["input"].as_f64().unwrap_or(0.0) > 0.0)
                        }))
                {
                    self.models.push(model);
                }
            }
        }
        self.providers = providers
            .into_iter()
            .map(|(_, provider)| provider)
            .filter(|provider| provider["activation"] == "enabled")
            .collect();
        self.models.sort_by(|left, right| {
            right["time"]["released"]
                .as_i64()
                .unwrap_or(0)
                .cmp(&left["time"]["released"].as_i64().unwrap_or(0))
        });
        if self
            .models
            .iter()
            .filter(|model| model["type"].as_str().unwrap_or("chat") == "chat")
            .all(|model| {
                model["providerID"] == "opencode"
                    && !model["cost"].as_array().is_some_and(|costs| {
                        costs
                            .iter()
                            .any(|cost| cost["input"].as_f64().unwrap_or(0.0) > 0.0)
                    })
            })
        {
            let mut preferred = Vec::new();
            for id in [
                "big-pickle",
                "deepseek-v4.1-flash-free",
                "glm-5.3-flash-free",
                "muse-spark-1.3-contributor-free",
            ] {
                if let Some(index) = self.models.iter().position(|model| {
                    model["id"] == id && model["type"].as_str().unwrap_or("chat") == "chat"
                }) {
                    preferred.push(self.models.remove(index));
                }
            }
            preferred.append(&mut self.models);
            self.models = preferred;
        }
    }
}

fn absolute(path: impl AsRef<Path>) -> PathBuf {
    std::path::absolute(path).unwrap_or_else(|_| PathBuf::from("/"))
}

fn overlay(target: &mut Value, source: &Value) {
    if let Some(name) = source
        .get("name")
        .filter(|name| name.as_str().is_some_and(|name| !name.is_empty()))
    {
        target["name"] = name.clone();
    }
    for key in ["package", "modelID", "canonical"] {
        if let Some(value) = source.get(key) {
            target[key] = value.clone();
        }
    }
    for key in ["settings", "body", "compatibility"] {
        if let Some(value) = source.get(key) {
            merge(&mut target[key], value);
        }
    }
    if let Some(headers) = source["headers"].as_object() {
        if !target["headers"].is_object() {
            target["headers"] = json!({});
        }
        let result = target["headers"].as_object_mut().unwrap();
        for (key, value) in headers {
            let previous = result
                .keys()
                .find(|item| item.eq_ignore_ascii_case(key))
                .cloned();
            if let Some(previous) = previous {
                result.remove(&previous);
            }
            result.insert(key.clone(), value.clone());
        }
    }
}

fn model_metadata(
    model: &mut Value,
    definition: &Value,
    base: Option<&Value>,
    base_package: Option<&Value>,
) {
    for key in ["type", "family"] {
        if let Some(value) = definition.get(key) {
            model[key] = value.clone();
        }
    }
    if let Some(date) = definition["releaseDate"].as_str() {
        model["time"] = json!({"released":catalog::released(date)});
    }
    if let Some(capabilities) = definition["capabilities"].as_object() {
        for key in ["tools", "input", "output", "freeform", "temperature"] {
            if let Some(value) = capabilities.get(key) {
                model["capabilities"][key] = value.clone();
            }
        }
    }
    if let Some(disabled) = definition["disabled"].as_bool() {
        model["enabled"] = json!(!disabled);
    }
    if let Some(costs) = definition.get("cost") {
        let costs = costs
            .as_array()
            .cloned()
            .unwrap_or_else(|| vec![costs.clone()]);
        model["cost"] = json!(costs.iter().map(|cost| {
            let mut item = json!({"input":cost["input"],"output":cost["output"],"cache":{"read":cost["cache"].get("read").cloned().unwrap_or(json!(0)),"write":cost["cache"].get("write").cloned().unwrap_or(json!(0))}});
            if let Some(tier) = cost.get("tier") { item["tier"] = tier.clone(); }
            item
        }).collect::<Vec<_>>());
    }
    let reasoning = definition["capabilities"].get("reasoning");
    let repackaged = base.is_some_and(|base| {
        base_package.is_some_and(|package| Some(package) != model.get("package"))
            && base["variants"]
                .as_array()
                .is_some_and(|variants| !variants.is_empty())
    });
    if reasoning.is_some() || definition.get("variants").is_none() && (base.is_none() || repackaged)
    {
        model["variants"] = json!(variants::resolve(model, reasoning));
    }
    if let Some(configured) = definition["variants"].as_array() {
        for variant in configured {
            let items = model["variants"].as_array_mut().unwrap();
            let position = items.iter().position(|item| item["id"] == variant["id"]);
            let index = position.unwrap_or_else(|| {
                items.push(json!({"id":variant["id"]}));
                items.len() - 1
            });
            overlay(&mut items[index], variant);
        }
    }
}

// Normalize only the effective catalog; document entries retain their original
// package spelling and legacy request options for /api/config.
fn normalize(
    target: &mut Value,
    provider_id: &str,
    canonical: Option<&str>,
    model_id: Option<&str>,
) {
    let Some(specifier) = target["package"].as_str() else {
        return;
    };
    let Some(package) = resolve_package(specifier, provider_id, &target["settings"], model_id)
    else {
        return;
    };
    let identity = package == "@opencode/ai/providers/openai-compatible"
        && !BUILTIN_PACKAGES.contains(&specifier);
    target["package"] = json!(package);
    let Some(settings) = target.get("settings").and_then(Value::as_object).cloned() else {
        return;
    };
    let settings = Value::Object(settings);
    let mut kept = settings.clone();
    for key in [
        "headers",
        "extraBody",
        "useCompletionUrls",
        "appName",
        "appUrl",
        "api_keys",
        "compatibility",
    ] {
        kept.as_object_mut().unwrap().remove(key);
    }
    if identity {
        kept["provider"] = json!(canonical.unwrap_or(provider_id));
    }
    let mut request = json!({});
    if package == "@opencode/ai/providers/openrouter" {
        for (setting, header) in [
            ("appName", "X-OpenRouter-Title"),
            ("appUrl", "HTTP-Referer"),
        ] {
            if let Some(value) = settings.get(setting).and_then(Value::as_str) {
                request["headers"][header] = json!(value);
            }
        }
        if let Some(keys) = settings["api_keys"]
            .as_object()
            .filter(|keys| !keys.is_empty())
        {
            request["headers"]["X-Provider-API-Keys"] = json!(serde_json::to_string(keys).unwrap());
        }
    }
    // Settings headers override computed OpenRouter headers. Explicit request
    // fields are overlaid last, after any Bedrock conversion.
    let mut legacy = json!({});
    if let Some(headers) = settings.get("headers") {
        legacy["headers"] = headers.clone();
    }
    if let Some(body) = settings.get("extraBody") {
        legacy["body"] = body.clone();
    }
    overlay(&mut request, &legacy);
    if package.starts_with("@opencode/ai/providers/amazon-bedrock") {
        bedrock_settings(&mut kept, &settings);
        if package == "@opencode/ai/providers/amazon-bedrock" {
            if let Some(model_id) = model_id {
                bedrock_request(&mut request, &mut kept, &settings, model_id);
            }
        }
    }
    overlay(&mut request, target);
    target["settings"] = kept;
    for key in ["headers", "body"] {
        if let Some(value) = request.get(key) {
            target[key] = value.clone();
        }
    }
}

fn resolve_package(
    specifier: &str,
    provider_id: &str,
    settings: &Value,
    model_id: Option<&str>,
) -> Option<String> {
    let npm = specifier.strip_prefix("aisdk:").unwrap_or(specifier);
    let npm = npm
        .strip_prefix("@opencode-ai/ai/")
        .map(|suffix| format!("@opencode/ai/{suffix}"))
        .unwrap_or_else(|| npm.to_owned());
    if specifier.starts_with("aisdk:") && npm.starts_with("@opencode/ai/") {
        return None;
    }
    let protocol = match npm.as_str() {
        "@ai-sdk/openai-compatible" => Some("chat"),
        "@ai-sdk/anthropic" => Some("messages"),
        "@ai-sdk/openai" => Some("responses"),
        _ => None,
    };
    let host = match provider_id {
        "alibaba"
        | "alibaba-cn"
        | "alibaba-coding-plan"
        | "alibaba-coding-plan-cn"
        | "alibaba-token-plan"
        | "alibaba-token-plan-cn" => Some("alibaba"),
        "kimi-for-coding" | "moonshotai" | "moonshotai-cn" => Some("moonshot"),
        "meta" => Some("meta"),
        "minimax" | "minimax-cn" | "minimax-coding-plan" | "minimax-cn-coding-plan" => {
            Some("minimax")
        }
        "zai-coding-plan" | "zhipuai-coding-plan" => Some("zai-coding-plan"),
        _ => None,
    };
    if let (Some(host), Some(protocol)) = (host, protocol) {
        return Some(format!("@opencode/ai/providers/{host}/{protocol}"));
    }
    if provider_id == "cloudflare-ai-gateway"
        && (protocol.is_some() || npm == "ai-gateway-provider")
    {
        return Some("@opencode/ai/providers/cloudflare-ai-gateway".into());
    }
    if npm == "@ai-sdk/openai-compatible" {
        let host = match provider_id {
            "baseten" => Some("baseten"),
            "cohere" => Some("cohere/chat"),
            "cloudflare-workers-ai" => Some("cloudflare-workers-ai"),
            "deepseek" => Some("deepseek"),
            "digitalocean" => Some("digitalocean"),
            "fireworks-ai" => Some("fireworks"),
            "google-vertex" => Some("google-vertex/chat"),
            "zai" | "zhipuai" => Some("zai/chat"),
            _ => None,
        };
        if let Some(host) = host {
            return Some(format!("@opencode/ai/providers/{host}"));
        }
    }
    if provider_id == "google-vertex" && npm == "@ai-sdk/mistral" {
        return Some("@opencode/ai/providers/google-vertex/mistral".into());
    }
    if npm == "@ai-sdk/amazon-bedrock/mantle" && !specifier.starts_with("aisdk:") {
        return None;
    }
    if matches!(
        npm.as_str(),
        "@ai-sdk/amazon-bedrock/mantle"
            | "@opencode/ai/providers/amazon-bedrock/mantle"
            | "@opencode/ai/providers/amazon-bedrock-mantle"
    ) {
        let suffix = model_id
            .map(|id| {
                if id.contains("anthropic.") {
                    return "/messages";
                }
                if id.contains("gpt-oss") {
                    return "/chat";
                }
                "/responses"
            })
            .unwrap_or("");
        return Some(format!(
            "@opencode/ai/providers/amazon-bedrock/mantle{suffix}"
        ));
    }
    if matches!(
        npm.as_str(),
        "@ai-sdk/azure" | "@opencode/ai/providers/azure" | "@opencode/ai/providers/azure/responses"
    ) && settings["useCompletionUrls"] == true
    {
        return Some("@opencode/ai/providers/azure/chat".into());
    }
    let mapped = match npm.as_str() {
        "@ai-sdk/amazon-bedrock" => Some("amazon-bedrock"),
        "@ai-sdk/alibaba" => Some("alibaba/chat"),
        "@ai-sdk/anthropic" => Some("anthropic"),
        "@ai-sdk/azure" => Some("azure/responses"),
        "@ai-sdk/cerebras" => Some("cerebras"),
        "@ai-sdk/cohere" => Some("cohere"),
        "@ai-sdk/deepinfra" => Some("deepinfra"),
        "@ai-sdk/google" => Some("google"),
        "@ai-sdk/google-vertex" => Some("google-vertex"),
        "@ai-sdk/google-vertex/anthropic" => Some("google-vertex/messages"),
        "@ai-sdk/groq" => Some("groq"),
        "@ai-sdk/mistral" => Some("mistral"),
        "@ai-sdk/openai" => Some("openai"),
        "@ai-sdk/openai-compatible" => Some("openai-compatible"),
        "@ai-sdk/togetherai" => Some("togetherai"),
        "@ai-sdk/xai" => Some("xai"),
        "@ai-sdk/gateway" => Some("vercel-ai-gateway"),
        "@openrouter/ai-sdk-provider" => Some("openrouter"),
        "ai-gateway-provider" => Some("cloudflare-ai-gateway"),
        "venice-ai-sdk-provider" => Some("venice"),
        _ => None,
    };
    if let Some(mapped) = mapped {
        return Some(format!("@opencode/ai/providers/{mapped}"));
    }
    // aisdk: explicitly requests SDK translation; native names behind it have
    // no SDK mapping and must retain their original spelling and options.
    if specifier.starts_with("aisdk:") {
        return None;
    }
    if let Some(suffix) = npm.strip_prefix("@opencode/ai/providers/google-vertex-") {
        if matches!(suffix, "chat" | "responses" | "interactions" | "mistral") {
            return Some(format!("@opencode/ai/providers/google-vertex/{suffix}"));
        }
    }
    BUILTIN_PACKAGES.contains(&npm.as_str()).then_some(npm)
}

fn bedrock_settings(kept: &mut Value, settings: &Value) {
    let region = settings
        .get("region")
        .and_then(Value::as_str)
        .or_else(|| settings["credentials"]["region"].as_str());
    for key in [
        "bearerToken",
        "endpoint",
        "credentials",
        "credentialProvider",
        "accessKeyId",
        "secretAccessKey",
        "sessionToken",
    ] {
        kept.as_object_mut().unwrap().remove(key);
    }
    if let Some(url) = settings
        .get("baseURL")
        .or_else(|| settings.get("endpoint"))
        .and_then(Value::as_str)
    {
        kept["baseURL"] = json!(region
            .map(|region| url.replace("${AWS_REGION}", region))
            .unwrap_or_else(|| url.to_owned()));
    }
    if settings.get("apiKey").is_none() {
        if let Some(token) = settings.get("bearerToken").and_then(Value::as_str) {
            kept["apiKey"] = json!(token);
        }
    }
    let credentials = settings
        .get("credentials")
        .filter(|credentials| {
            credentials["accessKeyId"].is_string() && credentials["secretAccessKey"].is_string()
        })
        .unwrap_or(settings);
    if credentials["accessKeyId"].is_string() && credentials["secretAccessKey"].is_string() {
        let mut result = json!({"accessKeyId":credentials["accessKeyId"],"secretAccessKey":credentials["secretAccessKey"]});
        if let Some(region) = region {
            result["region"] = json!(region);
        }
        if let Some(token) = credentials.get("sessionToken").and_then(Value::as_str) {
            result["sessionToken"] = json!(token);
        }
        kept["credentials"] = result;
    }
}

fn bedrock_request(request: &mut Value, kept: &mut Value, settings: &Value, model_id: &str) {
    for key in [
        "additionalModelRequestFields",
        "reasoningConfig",
        "anthropicBeta",
        "serviceTier",
    ] {
        kept.as_object_mut().unwrap().remove(key);
    }
    let mut fields = settings
        .get("additionalModelRequestFields")
        .filter(|fields| fields.is_object())
        .cloned()
        .unwrap_or_else(|| json!({}));
    // The reference decodes these optional legacy fields leniently: an
    // invalid field disappears without discarding the other additional fields.
    for key in ["output_config", "reasoning"] {
        if fields.get(key).is_some_and(|value| !value.is_object()) {
            fields.as_object_mut().unwrap().remove(key);
        }
    }
    if fields.get("anthropic_beta").is_some_and(|value| {
        !value
            .as_array()
            .is_some_and(|items| items.iter().all(Value::is_string))
    }) {
        fields.as_object_mut().unwrap().remove("anthropic_beta");
    }
    if let Some(betas) = settings["anthropicBeta"]
        .as_array()
        .filter(|betas| !betas.is_empty())
    {
        let mut combined = fields["anthropic_beta"]
            .as_array()
            .cloned()
            .unwrap_or_default();
        combined.extend(betas.iter().cloned());
        fields["anthropic_beta"] = json!(combined);
    }
    let reasoning = &settings["reasoningConfig"];
    let anthropic = model_id.contains("anthropic");
    let openai = model_id.contains("openai.");
    if anthropic {
        if reasoning["type"] == "enabled" && reasoning.get("budgetTokens").is_some() {
            kept["thinking"] = json!({"type":"enabled","budgetTokens":reasoning["budgetTokens"]});
        }
        if reasoning["type"] == "adaptive" {
            fields["thinking"] = json!({"type":"adaptive"});
            if let Some(display) = reasoning.get("display") {
                fields["thinking"]["display"] = display.clone();
            }
        }
    }
    if let Some(effort) = reasoning.get("maxReasoningEffort") {
        if anthropic {
            fields["output_config"]["effort"] = effort.clone();
        } else if openai && model_id.contains("openai.gpt-oss") {
            fields["reasoning_effort"] = effort.clone();
        } else if openai {
            fields["reasoning"]["effort"] = effort.clone();
        } else {
            let mut config = json!({"maxReasoningEffort":effort});
            if let Some(kind) = reasoning.get("type").filter(|kind| *kind != "adaptive") {
                config["type"] = kind.clone();
            }
            if let Some(budget) = reasoning.get("budgetTokens") {
                config["budgetTokens"] = budget.clone();
            }
            fields["reasoningConfig"] = config;
        }
    }
    let mut body = json!({});
    if !fields.as_object().unwrap().is_empty() {
        body["additionalModelRequestFields"] = fields;
    }
    if let Some(tier) = settings.get("serviceTier").and_then(Value::as_str) {
        body["serviceTier"] = json!({"type":tier});
    }
    if !body.as_object().unwrap().is_empty() {
        request["body"] = body;
    }
}

fn merge(target: &mut Value, source: &Value) {
    if let (Some(left), Some(right)) = (target.as_object_mut(), source.as_object()) {
        for (key, value) in right {
            merge(left.entry(key.clone()).or_insert(Value::Null), value);
        }
        return;
    }
    *target = source.clone();
}

// Native provider entrypoints shipped by the 2.3.2 reference.
const BUILTIN_PACKAGES: &[&str] = &[
    "@opencode/ai/providers/alibaba",
    "@opencode/ai/providers/alibaba/chat",
    "@opencode/ai/providers/alibaba/messages",
    "@opencode/ai/providers/alibaba/responses",
    "@opencode/ai/providers/alibaba/images",
    "@opencode/ai/providers/alibaba/embeddings",
    "@opencode/ai/providers/amazon-bedrock",
    "@opencode/ai/providers/amazon-bedrock/mantle",
    "@opencode/ai/providers/amazon-bedrock/mantle/chat",
    "@opencode/ai/providers/amazon-bedrock/mantle/messages",
    "@opencode/ai/providers/amazon-bedrock/mantle/responses",
    "@opencode/ai/providers/anthropic",
    "@opencode/ai/providers/anthropic-compatible",
    "@opencode/ai/providers/azure",
    "@opencode/ai/providers/azure/chat",
    "@opencode/ai/providers/azure/responses",
    "@opencode/ai/providers/azure/images",
    "@opencode/ai/providers/azure/embeddings",
    "@opencode/ai/providers/azure/messages",
    "@opencode/ai/providers/baseten",
    "@opencode/ai/providers/baseten/decisions",
    "@opencode/ai/providers/byteplus/videos",
    "@opencode/ai/providers/cerebras",
    "@opencode/ai/providers/cloudflare-ai-gateway",
    "@opencode/ai/providers/cloudflare-ai-gateway/decisions",
    "@opencode/ai/providers/cloudflare-workers-ai",
    "@opencode/ai/providers/cloudflare-workers-ai/decisions",
    "@opencode/ai/providers/cloudflare-workers-ai/images",
    "@opencode/ai/providers/cohere",
    "@opencode/ai/providers/cohere/chat",
    "@opencode/ai/providers/cohere/embeddings",
    "@opencode/ai/providers/deepinfra",
    "@opencode/ai/providers/deepinfra/embeddings",
    "@opencode/ai/providers/deepseek",
    "@opencode/ai/providers/digitalocean",
    "@opencode/ai/providers/digitalocean/decisions",
    "@opencode/ai/providers/digitalocean/embeddings",
    "@opencode/ai/providers/digitalocean/images",
    "@opencode/ai/providers/digitalocean/responses",
    "@opencode/ai/providers/fireworks",
    "@opencode/ai/providers/fireworks/embeddings",
    "@opencode/ai/providers/google",
    "@opencode/ai/providers/google/decisions",
    "@opencode/ai/providers/google/interactions",
    "@opencode/ai/providers/google/embeddings",
    "@opencode/ai/providers/google/images",
    "@opencode/ai/providers/google/videos",
    "@opencode/ai/providers/google-vertex",
    "@opencode/ai/providers/google-vertex/chat",
    "@opencode/ai/providers/google-vertex/gemini",
    "@opencode/ai/providers/google-vertex/interactions",
    "@opencode/ai/providers/google-vertex/messages",
    "@opencode/ai/providers/google-vertex/mistral",
    "@opencode/ai/providers/google-vertex/responses",
    "@opencode/ai/providers/google-vertex/embeddings",
    "@opencode/ai/providers/google-vertex/images",
    "@opencode/ai/providers/google-vertex-messages",
    "@opencode/ai/providers/groq",
    "@opencode/ai/providers/meta",
    "@opencode/ai/providers/meta/chat",
    "@opencode/ai/providers/meta/images",
    "@opencode/ai/providers/meta/messages",
    "@opencode/ai/providers/meta/responses",
    "@opencode/ai/providers/minimax",
    "@opencode/ai/providers/minimax/chat",
    "@opencode/ai/providers/minimax/images",
    "@opencode/ai/providers/minimax/messages",
    "@opencode/ai/providers/minimax/responses",
    "@opencode/ai/providers/minimax/videos",
    "@opencode/ai/providers/mistral",
    "@opencode/ai/providers/moonshot",
    "@opencode/ai/providers/moonshot/chat",
    "@opencode/ai/providers/moonshot/messages",
    "@opencode/ai/providers/moonshot/responses",
    "@opencode/ai/providers/openai",
    "@opencode/ai/providers/openai/chat",
    "@opencode/ai/providers/openai/responses",
    "@opencode/ai/providers/openai/images",
    "@opencode/ai/providers/openai/embeddings",
    "@opencode/ai/providers/openai-compatible",
    "@opencode/ai/providers/openai-compatible/responses",
    "@opencode/ai/providers/openai-compatible/images",
    "@opencode/ai/providers/openai-compatible/decisions",
    "@opencode/ai/providers/openai-compatible/embeddings",
    "@opencode/ai/providers/openai-compatible-responses",
    "@opencode/ai/providers/opencode/decisions",
    "@opencode/ai/providers/openrouter",
    "@opencode/ai/providers/openrouter/decisions",
    "@opencode/ai/providers/openrouter/embeddings",
    "@opencode/ai/providers/openrouter/images",
    "@opencode/ai/providers/openrouter/videos",
    "@opencode/ai/providers/openrouter/responses",
    "@opencode/ai/providers/togetherai",
    "@opencode/ai/providers/typesafe-ai/decisions",
    "@opencode/ai/providers/venice",
    "@opencode/ai/providers/venice/responses",
    "@opencode/ai/providers/volcengine/videos",
    "@opencode/ai/providers/vercel-ai-gateway",
    "@opencode/ai/providers/vercel-ai-gateway/chat",
    "@opencode/ai/providers/vercel-ai-gateway/messages",
    "@opencode/ai/providers/vercel-ai-gateway/responses",
    "@opencode/ai/providers/vercel-ai-gateway/decisions",
    "@opencode/ai/providers/vercel-ai-gateway/images",
    "@opencode/ai/providers/vercel-ai-gateway/embeddings",
    "@opencode/ai/providers/xai",
    "@opencode/ai/providers/xai/images",
    "@opencode/ai/providers/xai/videos",
    "@opencode/ai/providers/zai",
    "@opencode/ai/providers/zai/chat",
    "@opencode/ai/providers/zai/images",
    "@opencode/ai/providers/zai-coding-plan",
    "@opencode/ai/providers/zai-coding-plan/chat",
    "@opencode/ai/providers/zai-coding-plan/messages",
    "@opencode/ai/providers/zai-coding-plan/responses",
];

pub(super) fn project_enabled() -> bool {
    !std::env::var("OPENCODE_CONFIG_PROJECT_DISABLE")
        .ok()
        .or_else(|| std::env::var("OPENCODE_DISABLE_PROJECT_CONFIG").ok())
        .is_some_and(|value| value == "1" || value.eq_ignore_ascii_case("true"))
}

pub(super) fn enabled(key: &str) -> bool {
    std::env::var(key).is_ok_and(|value| value == "1" || value.eq_ignore_ascii_case("true"))
}

// Native plugin selections follow document and operation order, like supervisor.
pub(super) fn plugin_enabled(entries: &[Value], id: &str) -> bool {
    let mut enabled = true;
    for selection in entries
        .iter()
        .filter_map(|entry| entry["info"]["plugins"].as_array())
        .flatten()
    {
        let (selector, add) = match selection {
            Value::String(value) => value
                .strip_prefix('-')
                .map_or((value.as_str(), true), |value| (value, false)),
            Value::Object(value) => match value.get("package").and_then(Value::as_str) {
                Some(value) => (value, true),
                None => continue,
            },
            _ => continue,
        };
        if selector == "*"
            || selector == id
            || selector
                .strip_suffix(".*")
                .is_some_and(|prefix| id.starts_with(&format!("{prefix}.")))
        {
            enabled = add;
        }
    }
    enabled
}
