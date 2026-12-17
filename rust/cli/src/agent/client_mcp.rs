//! Private transport for attached MCP calls; the native owner retains execution.
use super::{emit, Result};
use opencode_rust::session_execution::CancelSignal;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::sync::{
    atomic::{AtomicU64, Ordering},
    Mutex,
};
use tokio::sync::oneshot;

#[derive(Default)]
pub(super) struct Client {
    sequence: AtomicU64,
    pending: Mutex<HashMap<u64, oneshot::Sender<Value>>>,
}
impl Client {
    pub(super) fn receive(&self, frame: &Value) {
        if let Some(id) = frame["requestID"].as_u64() {
            if let Some(reply) = self.pending.lock().unwrap().remove(&id) {
                let _ = reply.send(frame["response"].clone());
            }
        }
    }
    pub(super) async fn call(
        &self,
        directory: &str,
        session: &str,
        source: &Value,
        arguments: Value,
        cancel: &CancelSignal,
    ) -> Result<(String, bool)> {
        if !arguments.is_object() {
            return Err("MCP_INVALID_INPUT");
        }
        let id = self.sequence.fetch_add(1, Ordering::SeqCst) + 1;
        let (reply, receive) = oneshot::channel();
        {
            let mut pending = self.pending.lock().unwrap();
            if pending.len() >= 32 {
                return Err("BUSY");
            }
            pending.insert(id, reply);
        }
        let guard = Pending { client: self, id };
        emit(
            json!({"transport":"mcp.call","requestID":id,"connectionID":source["connectionID"],"directory":directory,"sessionID":session,"tool":source["tool"],"arguments":arguments}),
        );
        let response = tokio::select! {
            result = receive => result.map_err(|_| "MCP_FAILED")?,
            _ = cancel.cancelled() => {
                emit(json!({"transport":"mcp.cancel","requestID":id,"connectionID":source["connectionID"],"directory":directory}));
                return Err("INTERRUPTED");
            },
        };
        drop(guard);
        let failure = |message: &str| {
            (
                error(&format!(
                    "MCP tool \"{}\" on client \"{}\" failed: {message}",
                    source["tool"].as_str().unwrap_or(""),
                    source["client"].as_str().unwrap_or("")
                )),
                true,
            )
        };
        if let Some(problem) = response.get("error") {
            return Ok(failure(
                problem["message"].as_str().unwrap_or("MCP_PROTOCOL"),
            ));
        }
        let content = response["result"]["content"]
            .as_array()
            .ok_or("MCP_PROTOCOL")?;
        let text = content
            .iter()
            .filter(|part| part["type"] == "text")
            .map(|part| part["text"].as_str().ok_or("MCP_PROTOCOL"))
            .collect::<Result<Vec<_>>>()?
            .join("\n");
        if response["result"]["isError"] == true {
            return Ok((error(&text), true));
        }
        Ok((text, false))
    }
}
struct Pending<'a> {
    client: &'a Client,
    id: u64,
}
impl Drop for Pending<'_> {
    fn drop(&mut self) {
        self.client.pending.lock().unwrap().remove(&self.id);
    }
}
fn error(message: &str) -> String {
    format!(
        r#"{{"error":{{"type":"tool.execution","message":{}}},"content":[]}}"#,
        json!(message)
    )
}
