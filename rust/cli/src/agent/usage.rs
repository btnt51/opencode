use serde_json::Value;

pub(super) fn normalize(raw: &Value) -> Value {
    opencode_rust::openai_chat::usage_value(raw, "openai", &Value::Null)
}
