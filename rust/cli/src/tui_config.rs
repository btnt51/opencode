use serde_json::{json, Map, Value};
use std::path::{Path, PathBuf};

pub(super) struct Config {
    pub(super) entries: Vec<Value>,
    pub(super) providers: Vec<Value>,
    pub(super) models: Vec<Value>,
}

impl Config {
    pub(super) fn load(directory: &str) -> Self {
        let mut config = Self {
            entries: Vec::new(),
            providers: Vec::new(),
            models: Vec::new(),
        };
        let global = std::env::var_os("OPENCODE_CONFIG_DIR").map(absolute);
        if let Some(path) = &global {
            config.load_directory(path);
        }
        if let Some(path) = std::env::var_os("OPENCODE_CONFIG") {
            config.load_file(&absolute(path));
        }
        let directory = absolute(directory);
        let ancestors: Vec<_> = directory.ancestors().collect();
        for path in ancestors.iter().rev() {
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
        for path in ancestors.iter().rev() {
            let path = path.join(".opencode");
            if path.is_dir() && global.as_ref() != Some(&path) {
                config.load_directory(&path);
            }
        }
        if let Ok(content) = std::env::var("OPENCODE_CONFIG_CONTENT") {
            config.load_document(&content, None);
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
        let Some(info) = parse_jsonc(content).filter(Value::is_object) else {
            return;
        };
        let mut entry = json!({"type":"document","info":info});
        if let Some(path) = path {
            entry["path"] = json!(path);
        }
        self.entries.push(entry);
    }

    fn fold(&mut self) {
        let mut providers = Map::new();
        let mut definitions = Map::new();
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
                        provider["id"] = json!(id);
                        provider["canonical"] = json!(canonical);
                        provider["activation"] = json!("enabled");
                        providers.insert(id.clone(), provider);
                    }
                }
                let provider = providers
                    .entry(id.clone())
                    .or_insert_with(|| json!({"id":id,"name":id,"activation":"enabled"}));
                overlay(provider, item);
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
                        if let Some(limit) = item.get("limit") {
                            merge(&mut model["limit"], limit);
                        }
                    }
                }
            }
        }
        for provider in providers.values_mut() {
            normalize(provider);
        }
        for (provider_id, models) in definitions {
            let provider = &providers[&provider_id];
            for (id, definition) in models.as_object().unwrap() {
                let mut definition = definition.clone();
                if definition.get("package").is_none() {
                    if let Some(package) = provider.get("package") {
                        definition["package"] = package.clone();
                    }
                }
                // Translate the model's own legacy request before it overlays
                // provider defaults, preserving model-level precedence.
                normalize(&mut definition);
                let mut model = json!({"id":id,"modelID":id,"providerID":provider_id,"name":id,"enabled":true,"status":"active","variants":[],"time":{"released":0},"cost":[],"limit":{"context":200000,"output":32000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]}});
                overlay(&mut model, provider);
                // Provider display names describe the provider, not its models.
                model["name"] = json!(id);
                overlay(&mut model, &definition);
                if let Some(limit) = definition.get("limit") {
                    merge(&mut model["limit"], limit);
                }
                if let Some(settings) = model.get_mut("settings").and_then(Value::as_object_mut) {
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
                self.models.push(model);
            }
        }
        self.providers = providers
            .into_iter()
            .map(|(_, provider)| provider)
            .collect();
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
    for key in ["package", "modelID"] {
        if let Some(value) = source.get(key) {
            target[key] = value.clone();
        }
    }
    for key in ["settings", "body"] {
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

// Normalize only the effective catalog; document entries retain their original
// package spelling and legacy request options for /api/config.
fn normalize(target: &mut Value) {
    let Some(package) = target["package"].as_str() else {
        return;
    };
    let package = package.strip_prefix("aisdk:").unwrap_or(package);
    let package = package.replacen("@opencode-ai/ai/", "@opencode/ai/", 1);
    let package = match package.as_str() {
        "@ai-sdk/openai" => "@opencode/ai/providers/openai".to_owned(),
        _ => package,
    };
    target["package"] = json!(package);
    if !package.starts_with("@opencode/ai/providers/") {
        return;
    }
    let Some(settings) = target.get_mut("settings").and_then(Value::as_object_mut) else {
        return;
    };
    let headers = settings.remove("headers");
    let body = settings.remove("extraBody");
    let mut request = json!({});
    if let Some(headers) = headers {
        request["headers"] = headers;
    }
    if let Some(body) = body {
        request["body"] = body;
    }
    overlay(&mut request, target);
    for key in ["headers", "body"] {
        if let Some(value) = request.get(key) {
            target[key] = value.clone();
        }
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

// Remove only JSONC trivia outside strings; serde_json retains ownership of JSON
// validation, including malformed escapes, literals, and unterminated strings.
fn parse_jsonc(content: &str) -> Option<Value> {
    let mut bytes = content.as_bytes().to_vec();
    let mut index = 0;
    let mut string = false;
    while index < bytes.len() {
        match bytes[index] {
            b'\\' if string => index += 2,
            b'"' => {
                string = !string;
                index += 1;
            }
            b'/' if !string && bytes.get(index + 1) == Some(&b'/') => {
                while index < bytes.len() && bytes[index] != b'\n' {
                    bytes[index] = b' ';
                    index += 1;
                }
            }
            b'/' if !string && bytes.get(index + 1) == Some(&b'*') => {
                bytes[index] = b' ';
                bytes[index + 1] = b' ';
                index += 2;
                while index + 1 < bytes.len() && &bytes[index..index + 2] != b"*/" {
                    bytes[index] = b' ';
                    index += 1;
                }
                if index + 1 == bytes.len() || index == bytes.len() {
                    return None;
                }
                bytes[index] = b' ';
                bytes[index + 1] = b' ';
                index += 2;
            }
            _ => index += 1,
        }
    }
    index = 0;
    string = false;
    while index < bytes.len() {
        match bytes[index] {
            b'\\' if string => index += 2,
            b'"' => {
                string = !string;
                index += 1;
            }
            b',' if !string => {
                let next = bytes[index + 1..]
                    .iter()
                    .find(|byte| !byte.is_ascii_whitespace());
                let previous = bytes[..index]
                    .iter()
                    .rev()
                    .find(|byte| !byte.is_ascii_whitespace());
                if matches!(next, Some(b'}' | b']'))
                    && !matches!(previous, None | Some(b'[' | b'{' | b',' | b':'))
                {
                    bytes[index] = b' ';
                }
                index += 1;
            }
            _ => index += 1,
        }
    }
    serde_json::from_slice(&bytes).ok()
}
