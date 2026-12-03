use super::{Bridge, Result};
use serde_json::{json, Value};
use std::path::Path;
use std::sync::Arc;

pub(super) struct Profile {
    pub config: Value,
}
impl Profile {
    pub fn load(path: &str) -> Result<Self> {
        if !Path::new(path).is_absolute() {
            return Err("INVALID_ARGUMENTS");
        }
        let config: Value =
            serde_json::from_slice(&std::fs::read(path).map_err(|_| "INVALID_ARGUMENTS")?)
                .map_err(|_| "INVALID_ARGUMENTS")?;
        let object = config.as_object().ok_or("INVALID_ARGUMENTS")?;
        if object.len() != 1 || !object.contains_key("formatter") {
            return Err("INVALID_ARGUMENTS");
        }
        let formatter = &config["formatter"];
        if !formatter.is_boolean() {
            let entries = formatter.as_object().ok_or("INVALID_ARGUMENTS")?;
            for entry in entries.values() {
                let entry = entry.as_object().ok_or("INVALID_ARGUMENTS")?;
                if entry
                    .get("disabled")
                    .is_some_and(|value| !value.is_boolean())
                    || ["command", "extensions"].iter().any(|key| {
                        entry.get(*key).is_some_and(|value| {
                            value
                                .as_array()
                                .is_none_or(|items| items.iter().any(|item| !item.is_string()))
                        })
                    })
                    || entry.get("environment").is_some_and(|value| {
                        value
                            .as_object()
                            .is_none_or(|items| items.values().any(|item| !item.is_string()))
                    })
                {
                    return Err("INVALID_ARGUMENTS");
                }
            }
        }
        Ok(Self { config })
    }
}
pub(super) async fn file(
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    path: &Path,
    directory: &str,
) -> Result<bool> {
    let mut bridge = bridge.lock().await;
    let instance = bridge
        .formatter_instances
        .get(directory)
        .cloned()
        .ok_or("BRIDGE_FAILED")?;
    let result = bridge.call(json!({"op":"rpc.call","instance":instance,"rpcID":"opencode.bridge.formatter","method":"file","input":{"path":path.to_string_lossy()},"timeoutMs":45000})).await.map_err(|_| "BRIDGE_FAILED")?;
    result["formatted"].as_bool().ok_or("BRIDGE_FAILED")
}
