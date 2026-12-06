use super::{permission, Config, Result};
use opencode_rust::session_execution::CancelSignal;
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Write};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

struct Interpreter(Child);
impl Drop for Interpreter {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

pub(super) fn tool() -> Value {
    json!({"type":"function","function":{"name":"execute","description":"Execute confined JavaScript using the Code Mode tools catalog.","parameters":{"type":"object","properties":{"code":{"type":"string"}},"required":["code"],"additionalProperties":false}}})
}

pub(super) async fn execute(
    config: &Config,
    args: &Value,
    connection: &mut super::mcp::Connection,
    gate: &permission::Gate,
    cancel: &CancelSignal,
) -> Result<String> {
    if args.as_object().is_none_or(|args| args.len() != 1)
        || args["code"].as_str().is_none_or(|code| code.len() > 65536)
    {
        return Err("CODEMODE_INVALID_INPUT");
    }
    gate.authorize("execute", vec!["*".into()], Value::Null)
        .await?;
    let mut command = Command::new(&config.bun);
    command
        .arg(std::path::Path::new(&config.host).with_file_name("codemode.ts"))
        .current_dir(
            std::path::Path::new(&config.host)
                .parent()
                .ok_or("CODEMODE_FAILED")?,
        )
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
    super::super::configure_child(&mut command).map_err(|_| "CODEMODE_FAILED")?;
    let mut child = Interpreter(command.spawn().map_err(|_| "CODEMODE_FAILED")?);
    let mut input = child.0.stdin.take().ok_or("CODEMODE_FAILED")?;
    let output = child.0.stdout.take().ok_or("CODEMODE_FAILED")?;
    let (send, mut receive) = tokio::sync::mpsc::channel(1);
    std::thread::spawn(move || {
        let mut reader = BufReader::new(output);
        loop {
            let mut line = Vec::new();
            // Bound every frame even if the child fails before completing a line.
            let read = std::io::Read::take(&mut reader, 1048577).read_until(b'\n', &mut line);
            if !matches!(read, Ok(1..)) || line.len() > 1048576 {
                break;
            }
            let Ok(value) = serde_json::from_slice::<Value>(&line) else {
                break;
            };
            if send.blocking_send(value).is_err() {
                break;
            }
        }
    });
    writeln!(input, "{args}").map_err(|_| "CODEMODE_FAILED")?;
    let execution = async {
        let mut remaining = Duration::from_secs(5);
        for count in 0..17 {
            let started = Instant::now();
            let frame = tokio::select! {
                result = tokio::time::timeout(remaining, receive.recv()) => result.map_err(|_| "CODEMODE_TIMEOUT")?.ok_or("CODEMODE_FAILED")?,
                _ = cancel.cancelled() => return Err("INTERRUPTED"),
            };
            remaining = remaining.saturating_sub(started.elapsed());
            if frame["kind"] == "result" {
                if frame["result"]["ok"] != true || frame["result"]["truncated"] == true {
                    return Err("CODEMODE_FAILED");
                }
                return match frame["result"]["value"].as_str() {
                    Some(text) => Ok(text.to_owned()),
                    None => serde_json::to_string(&frame["result"]["value"])
                        .map_err(|_| "CODEMODE_FAILED"),
                };
            }
            if frame["kind"] != "call" || frame["name"] != "echo_echo" {
                return Err("CODEMODE_PROTOCOL");
            }
            if count == 16 {
                return Err("CODEMODE_LIMIT");
            }
            // Human permission waits and transport time do not spend the interpreter budget.
            gate.authorize("echo_echo", vec!["*".into()], Value::Null)
                .await?;
            let (content, is_error) = tokio::select! {
                result = connection.call(frame["args"].clone()) => result?,
                _ = cancel.cancelled() => return Err("INTERRUPTED"),
            };
            writeln!(input, "{}", json!({"ok":!is_error,"content":content}))
                .map_err(|_| "CODEMODE_FAILED")?;
            if is_error {
                return Err("MCP_FAILED");
            }
        }
        Err("CODEMODE_LIMIT")
    };
    execution.await
}
