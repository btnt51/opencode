use opencode_rust::session_store::{
    Admission, Delivery, SessionError, SessionStore, SyntheticInput,
};
use serde_json::{json, Map, Value};
use std::fs;
use std::path::PathBuf;

#[test]
#[ignore = "invoked by the public 4-024 e2e harness"]
fn public_operation() {
    let request_path = PathBuf::from(
        std::env::var("OPENCODE_M3_SYNTHETIC_OPERATION")
            .expect("missing OPENCODE_M3_SYNTHETIC_OPERATION"),
    );
    let operation: Value =
        serde_json::from_slice(&fs::read(&request_path).expect("read public synthetic operation"))
            .expect("decode public synthetic operation");
    let db = PathBuf::from(required_string(&operation, "db"));
    let session_id = required_string(&operation, "sessionID");
    let input = operation
        .get("input")
        .and_then(Value::as_object)
        .expect("public synthetic input must be an object");
    let id = required_string_value(input.get("id"), "input.id");
    let text = required_string_value(input.get("text"), "input.text");
    let description = optional_string_value(input.get("description"), "input.description");
    let metadata = optional_object_value(input.get("metadata"), "input.metadata");
    let delivery = match required_string_value(input.get("delivery"), "input.delivery").as_str() {
        "queue" => Delivery::Queue,
        "steer" => Delivery::Steer,
        _ => panic!("unsupported public delivery value"),
    };

    let result = match SessionStore::open(&db) {
        Ok(store) => match store.for_session(&session_id).synthetic(SyntheticInput {
            id,
            text,
            description,
            metadata,
            delivery,
        }) {
            Ok(admission) => json!({"ok": true, "admission": normalize(admission)}),
            Err(error) => json!({"ok": false, "error": error_name(error)}),
        },
        Err(error) => json!({"ok": false, "error": error_name(error)}),
    };

    let result_path = request_path.with_extension("result.json");
    fs::write(
        result_path,
        serde_json::to_vec(&result).expect("encode public synthetic result"),
    )
    .expect("write public synthetic result");
}

fn required_string(value: &Value, key: &str) -> String {
    required_string_value(value.get(key), key)
}

fn required_string_value(value: Option<&Value>, field: &str) -> String {
    value
        .and_then(Value::as_str)
        .map(str::to_owned)
        .unwrap_or_else(|| panic!("public synthetic field {field} must be a string"))
}

fn optional_string_value(value: Option<&Value>, field: &str) -> Option<String> {
    match value {
        None | Some(Value::Null) => None,
        Some(Value::String(value)) => Some(value.clone()),
        _ => panic!("public synthetic field {field} must be a string or null"),
    }
}

fn optional_object_value(value: Option<&Value>, field: &str) -> Option<Map<String, Value>> {
    match value {
        None | Some(Value::Null) => None,
        Some(Value::Object(value)) => Some(value.clone()),
        _ => panic!("public synthetic field {field} must be an object or null"),
    }
}

fn normalize(admission: Admission) -> Value {
    json!({
        "id": admission.id,
        "sessionID": admission.session_id,
        "created": admission.created,
        "delivery": delivery_name(admission.delivery),
        "payload": {
            "text": admission.payload.text,
            "description": admission.payload.description,
            "metadata": admission.payload.metadata,
        },
    })
}

fn delivery_name(delivery: Delivery) -> &'static str {
    match delivery {
        Delivery::Queue => "queue",
        Delivery::Steer => "steer",
    }
}

fn error_name(error: SessionError) -> &'static str {
    match error {
        SessionError::NotFound => "NotFound",
        SessionError::InvalidInput => "InvalidInput",
        SessionError::Conflict => "Conflict",
        SessionError::Storage => "Storage",
    }
}
