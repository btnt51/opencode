use serde_json::{json, Map, Value};
use std::collections::HashSet;
use std::path::Path;

pub(crate) fn normalize(info: &mut Value, source: Option<&Path>) {
    let Some(plugins) = info.get_mut("plugins").and_then(Value::as_array_mut) else {
        return;
    };
    let mut index = 0;
    plugins.retain(|plugin| {
        let valid = plugin.is_string() || plugin.as_object().is_some_and(|plugin| plugin.get("package").is_some_and(Value::is_string) && plugin.get("options").is_none_or(Value::is_object));
        if !valid {
            eprintln!("{}", json!({"level":"WARN","path":format!("$.plugins.{index}"),"kind":"invalid","action":"skipped malformed recognized value","source":source}));
        }
        index += 1;
        valid
    });
}

// Only the explicitly selected document may supply options. Retain rejected
// target identities before normalization so malformed options cannot run as {}.
pub(crate) fn selected(paths: &[String]) -> (Map<String, Value>, HashSet<String>) {
    let document = std::env::var_os("OPENCODE_CONFIG")
        .and_then(|path| std::fs::read_to_string(path).ok())
        .and_then(|text| parse_jsonc(&text));
    let mut options = Map::new();
    let mut rejected = HashSet::new();
    for plugin in document
        .as_ref()
        .and_then(|value| value["plugins"].as_array())
        .into_iter()
        .flatten()
    {
        let Some(target) = plugin["package"]
            .as_str()
            .filter(|target| paths.iter().any(|path| path == target))
        else {
            continue;
        };
        match plugin.get("options") {
            None => {
                options.insert(target.into(), json!({}));
            }
            Some(value) if value.is_object() => {
                options.insert(target.into(), value.clone());
            }
            Some(_) => {
                rejected.insert(target.into());
            }
        }
    }
    (options, rejected)
}

// Remove only JSONC trivia outside strings; serde_json retains ownership of JSON
// validation, including malformed escapes, literals, and unterminated strings.
pub(crate) fn parse_jsonc(content: &str) -> Option<Value> {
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
