use super::{emit, Result};
use opencode_rust::session_execution::CancelSignal;
use serde_json::{json, Value};
use std::io::Read;
use std::os::fd::AsRawFd;
use std::os::unix::process::{CommandExt, ExitStatusExt};
use std::path::Path;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};
const LIMIT: usize = 262144;
pub(super) fn tool() -> Value {
    json!({"type":"function","function":{"name":"shell","description":"Run a foreground bash command on the trusted host; stdin is closed. Timeout defaults to 120000 milliseconds.","parameters":{"type":"object","properties":{"command":{"type":"string"},"workdir":{"type":"string"},"timeout":{"type":"integer","minimum":1,"maximum":120000}},"required":["command"],"additionalProperties":false}}})
}
struct Pipe {
    reader: Box<dyn Read + Send>,
    bytes: Vec<u8>,
    emitted: usize,
    closed: bool,
    truncated: bool,
}
impl Pipe {
    fn new(reader: impl Read + AsRawFd + Send + 'static) -> Result<Self> {
        if unsafe { libc::fcntl(reader.as_raw_fd(), libc::F_SETFL, libc::O_NONBLOCK) } == -1 {
            return Err("TOOL_FAILED");
        }
        Ok(Self {
            reader: Box::new(reader),
            bytes: Vec::new(),
            emitted: 0,
            closed: false,
            truncated: false,
        })
    }
    fn output(&mut self, stream: &str, context: &Value, final_chunk: bool) {
        let mut end = self.emitted;
        // Keep an incomplete UTF-8 suffix until the next read; invalid complete sequences
        // can already be decoded with the same replacement policy as the final result.
        while end < self.bytes.len() {
            match std::str::from_utf8(&self.bytes[end..]) {
                Ok(_) => {
                    end = self.bytes.len();
                }
                Err(error) => {
                    end += error.valid_up_to();
                    match error.error_len() {
                        Some(length) => end += length,
                        None if final_chunk => {
                            end = self.bytes.len();
                        }
                        None => break,
                    }
                }
            }
        }
        if end == self.emitted {
            return;
        }
        let mut event = context.clone();
        event["event"] = json!("tool.output");
        event["stream"] = json!(stream);
        event["text"] = json!(String::from_utf8_lossy(&self.bytes[self.emitted..end]));
        emit(event);
        self.emitted = end;
    }
    fn drain(&mut self, stream: &str, context: &Value) {
        // Bound each pass so continuous output cannot starve cancellation.
        for _ in 0..16 {
            let mut chunk = [0; 8192];
            match self.reader.read(&mut chunk) {
                Ok(0) => {
                    self.closed = true;
                    self.output(stream, context, true);
                    break;
                }
                Ok(count) => {
                    let keep = count.min(LIMIT.saturating_sub(self.bytes.len()));
                    self.bytes.extend_from_slice(&chunk[..keep]);
                    self.truncated |= keep != count;
                    self.output(stream, context, self.bytes.len() == LIMIT);
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => break,
                Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
                Err(_) => {
                    self.closed = true;
                    self.output(stream, context, true);
                    break;
                }
            }
        }
    }
}
pub(super) async fn execute(
    args: &Value,
    directory: &str,
    cancel: &CancelSignal,
    context: Value,
    gate: &super::permission::Gate,
    bridge: &std::sync::Arc<tokio::sync::Mutex<super::Bridge>>,
) -> std::result::Result<Value, super::permission::Failure> {
    let object = args.as_object().ok_or("TOOL_FAILED")?;
    if object
        .keys()
        .any(|key| !["command", "workdir", "timeout"].contains(&key.as_str()))
    {
        return Err("TOOL_FAILED".into());
    }
    let command = args["command"].as_str().ok_or("TOOL_FAILED")?;
    let requested = match args.get("workdir") {
        Some(value) => value.as_str().ok_or("TOOL_FAILED")?,
        None => directory,
    };
    let configured = gate.config.permission.is_some();
    let workdir = if configured {
        super::write::normalize(&Path::new(directory).join(requested))
    } else {
        Path::new(requested).to_path_buf()
    };
    if !configured && (!workdir.is_absolute() || !workdir.is_dir()) {
        return Err("TOOL_FAILED".into());
    }
    let timeout = match args.get("timeout") {
        Some(value) => value
            .as_u64()
            .filter(|n| (1..=120000).contains(n))
            .ok_or("TOOL_FAILED")?,
        None => 120000,
    };
    if configured {
        let parsed = super::shell_parse::scan(command)?;
        if !super::shell_parse::internal(&workdir, Path::new(directory))
            || parsed.directories.iter().any(|target| {
                !super::shell_parse::internal(
                    &super::write::normalize(&workdir.join(target)),
                    Path::new(directory),
                )
            })
        {
            return Err("EXTERNAL_DIRECTORY_UNSUPPORTED".into());
        }
        if !parsed.commands.is_empty() {
            gate.authorize_with_feedback(
                "shell",
                parsed
                    .commands
                    .iter()
                    .map(|command| command.resource.clone())
                    .collect(),
                Value::Null,
                Some(
                    parsed
                        .commands
                        .iter()
                        .map(|command| command.save.clone())
                        .collect(),
                ),
            )
            .await?;
        }
        // A decision can outlive the target directory. Validate after approval,
        // immediately before launch, rather than starting the command's timeout while waiting.
        if !workdir.is_dir() {
            return Err("TOOL_FAILED".into());
        }
    }
    if cancel.is_cancelled() {
        return Err("INTERRUPTED".into());
    }
    let network = gate.config.shell_network_policy.as_ref();
    let workdir = match network {
        Some(profile) => profile.workdir(&workdir)?,
        None => workdir,
    };
    let lease = match network {
        Some(profile) => Some(super::shell_network::open(bridge, profile).await?),
        None => None,
    };
    let process = match (network, &lease) {
        (Some(profile), Some(lease)) => profile.command(&lease.root, &workdir, command),
        (None, None) => {
            let mut process = Command::new("/bin/bash");
            process
                .args(["--noprofile", "--norc", "-c", command])
                .current_dir(&workdir);
            process
        }
        _ => return Err("NETWORK_POLICY_UNAVAILABLE".into()),
    };
    let result = run(process, network.is_some(), timeout, cancel, context).await;
    if let Some(lease) = lease {
        let closed = super::shell_network::close(bridge, &lease.id).await;
        // Always release the broker, while retaining the command's primary error.
        if result.is_ok() {
            closed?;
        }
    }
    result
}

async fn run(
    mut process: Command,
    restricted: bool,
    timeout: u64,
    cancel: &CancelSignal,
    context: Value,
) -> std::result::Result<Value, super::permission::Failure> {
    if cancel.is_cancelled() {
        return Err("INTERRUPTED".into());
    }
    let mut child = process
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .process_group(0)
        .spawn()
        .map_err(|_| {
            if restricted {
                "NETWORK_POLICY_UNAVAILABLE"
            } else {
                "TOOL_FAILED"
            }
        })?;
    drop(child.stdin.take());
    let mut event = context.clone();
    event["event"] = json!("tool.started");
    event["pid"] = json!(child.id());
    emit(event);
    let pipes: Result<_> = (|| {
        Ok((
            Pipe::new(child.stdout.take().ok_or("TOOL_FAILED")?)?,
            Pipe::new(child.stderr.take().ok_or("TOOL_FAILED")?)?,
        ))
    })();
    let (mut stdout, mut stderr) = match pipes {
        Ok(pipes) => pipes,
        Err(error) => {
            unsafe {
                libc::kill(-(child.id() as i32), libc::SIGKILL);
            }
            let _ = child.wait();
            return Err(error.into());
        }
    };
    let started = Instant::now();
    let mut termination = None;
    let mut timed_out = false;
    let mut cancelled = false;
    let mut status = None;
    loop {
        stdout.drain("stdout", &context);
        stderr.drain("stderr", &context);
        if status.is_none() {
            status = match child.try_wait() {
                Ok(status) => status,
                Err(_) => {
                    unsafe {
                        libc::kill(-(child.id() as i32), libc::SIGKILL);
                    }
                    let _ = child.wait();
                    return Err("TOOL_FAILED".into());
                }
            };
        }
        cancelled |= cancel.is_cancelled();
        timed_out |= termination.is_none() && started.elapsed() >= Duration::from_millis(timeout);
        if termination.is_none() && (cancelled || timed_out || status.is_some()) {
            // Reap leftover descendants even after the foreground shell exits.
            unsafe {
                libc::kill(-(child.id() as i32), libc::SIGTERM);
            }
            termination = Some(Instant::now());
        }
        if termination.is_some_and(|at: Instant| at.elapsed() >= Duration::from_millis(200)) {
            unsafe {
                libc::kill(-(child.id() as i32), libc::SIGKILL);
            }
            if status.is_some() && stdout.closed && stderr.closed {
                break;
            }
        }
        if termination.is_some_and(|at| at.elapsed() >= Duration::from_millis(1000)) {
            break;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    stdout.output("stdout", &context, true);
    stderr.output("stderr", &context, true);
    let status = status.or_else(|| child.wait().ok());
    Ok(
        json!({"stdout":String::from_utf8_lossy(&stdout.bytes),"stderr":String::from_utf8_lossy(&stderr.bytes),"exit":status.and_then(|s| s.code()),"signal":status.and_then(|s| s.signal()),"timedOut":timed_out,"cancelled":cancelled,"truncated":stdout.truncated || stderr.truncated}),
    )
}
