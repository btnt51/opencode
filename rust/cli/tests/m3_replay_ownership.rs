use opencode_rust::session_replay::{ReplayOptions, ReplayRuntime, SerializedEvent};
use serde_json::{json, Value};
use std::path::Path;

// This integration-test entrypoint is also the small public-API driver used by
// the black-box Python fixture. It reads and writes only files in that fixture's
// temporary directory.
#[test]
#[ignore = "file-driven public replay owner invoked by the black-box e2e fixture"]
fn m3_replay_owner_driver() {
    let operation_path = std::env::var("OPENCODE_M3_REPLAY_OPERATION")
        .expect("explicit public replay operation path is required");
    let input: Value = serde_json::from_slice(
        &std::fs::read(&operation_path).expect("read public replay operation"),
    )
    .expect("decode public replay operation");
    let db = input["db"].as_str().expect("db path");
    let actions = input["actions"].as_array().expect("actions");
    let mut output = Vec::new();

    let runtime = match ReplayRuntime::open(Path::new(db)) {
        Ok(runtime) => runtime,
        Err(error) => {
            output.push(json!({"open_error": format!("{error:?}")}));
            write_output(&operation_path, &output);
            return;
        }
    };

    for action in actions {
        match action["op"].as_str().expect("action op") {
            "replay" => {
                let record = &action["event"];
                let durable = &record["durable"];
                let version = durable["version"].as_u64().expect("event version");
                let event = SerializedEvent {
                    id: record["id"].as_str().expect("event id").to_owned(),
                    created: record["created"].as_u64().expect("event created"),
                    event_type: format!(
                        "{}.{}",
                        record["type"].as_str().expect("event type"),
                        version
                    ),
                    aggregate_id: durable["aggregateID"]
                        .as_str()
                        .expect("aggregate id")
                        .to_owned(),
                    seq: durable["seq"].as_u64().expect("event sequence"),
                    data: record["data"].clone(),
                };
                let options = ReplayOptions {
                    owner_id: action["ownerID"].as_str().map(str::to_owned),
                    strict_owner: action["strictOwner"].as_bool().unwrap_or(false),
                };
                let result = runtime.replay(event, options);
                output.push(json!({
                    "op": "replay",
                    "result": result.map(|_| "ok".to_owned()).unwrap_or_else(|error| format!("{error:?}")),
                }));
            }
            "claim" => {
                let result = runtime.claim(
                    action["sessionID"].as_str().expect("session id"),
                    action["ownerID"].as_str().expect("owner id"),
                );
                output.push(json!({
                    "op": "claim",
                    "result": result.map(|_| "ok".to_owned()).unwrap_or_else(|error| format!("{error:?}")),
                }));
            }
            other => panic!("unsupported public operation: {other}"),
        }
    }

    drop(runtime);
    write_output(&operation_path, &output);
}

fn write_output(operation_path: &str, output: &[Value]) {
    let output_path = Path::new(operation_path).with_extension("result.json");
    std::fs::write(
        output_path,
        serde_json::to_vec(output).expect("encode public replay result"),
    )
    .expect("write public replay result");
}
