use super::agent::Result;
use serde_json::{json, Value};
use std::path::{Component, Path, PathBuf};

// This initial registry owns project-root JSON local references only. It never
// materializes Git references or rereads configuration after Location startup.
pub(super) fn load(directory: &str) -> Result<Value> {
    let directory = Path::new(directory);
    let root = directory
        .ancestors()
        .find(|path| path.join(".git").exists() || path.join(".hg").exists())
        .unwrap_or(directory);
    let path = root.join("opencode.json");
    let raw = match std::fs::read(path) {
        Ok(raw) => raw,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(json!([])),
        Err(_) => return Err("INSTRUCTIONS_UNAVAILABLE"),
    };
    let config: Value = serde_json::from_slice(&raw).map_err(|_| "INSTRUCTIONS_UNAVAILABLE")?;
    let mut entries = serde_json::Map::new();
    for key in ["reference", "references"] {
        if let Some(value) = config.get(key) {
            entries.extend(value.as_object().ok_or("INSTRUCTIONS_UNAVAILABLE")?.clone());
        }
    }
    let mut references = Vec::new();
    for (name, entry) in entries {
        if name.is_empty()
            || name
                .chars()
                .any(|character| character.is_whitespace() || "/\\`,\u{feff}".contains(character))
        {
            continue;
        }
        let local = entry
            .as_str()
            .filter(|value| {
                value.starts_with('.') || value.starts_with('/') || value.starts_with('~')
            })
            .or_else(|| entry.get("path").and_then(Value::as_str));
        let Some(local) = local else {
            continue;
        };
        let path = if let Some(relative) = local.strip_prefix("~/") {
            normalize(
                &PathBuf::from(
                    std::env::var_os("OPENCODE_TEST_HOME")
                        .or_else(|| std::env::var_os("HOME"))
                        .ok_or("INSTRUCTIONS_UNAVAILABLE")?,
                )
                .join(relative),
            )
        } else if Path::new(local).is_absolute() {
            PathBuf::from(local)
        } else {
            normalize(&root.join(local))
        };
        let mut info = json!({"name":name,"path":path,"source":{"type":"local","path":path}});
        if let Some(description) = entry.get("description") {
            info["description"] = json!(description.as_str().ok_or("INSTRUCTIONS_UNAVAILABLE")?);
        }
        if let Some(hidden) = entry.get("hidden") {
            info["hidden"] = json!(hidden.as_bool().ok_or("INSTRUCTIONS_UNAVAILABLE")?);
        }
        references.push(info);
    }
    Ok(json!(references))
}
fn normalize(path: &Path) -> PathBuf {
    path.components()
        .fold(PathBuf::new(), |mut output, component| {
            match component {
                Component::CurDir => {}
                Component::ParentDir => {
                    output.pop();
                }
                component => output.push(component.as_os_str()),
            }
            output
        })
}
