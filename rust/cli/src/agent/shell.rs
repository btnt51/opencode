use super::{emit, Result};
use opencode_rust::session_execution::CancelSignal;
use serde_json::{json, Value};
use std::io::Read;
use std::os::fd::{AsRawFd, FromRawFd};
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
    fn drain(&mut self, stream: &str, context: Option<&Value>) {
        // Bound each pass so continuous output cannot starve cancellation.
        for _ in 0..16 {
            let mut chunk = [0; 8192];
            match self.reader.read(&mut chunk) {
                Ok(0) => {
                    self.closed = true;
                    if let Some(context) = context {
                        self.output(stream, context, true);
                    }
                    break;
                }
                Ok(count) => {
                    let keep = count.min(LIMIT.saturating_sub(self.bytes.len()));
                    self.bytes.extend_from_slice(&chunk[..keep]);
                    self.truncated |= keep != count;
                    if let Some(context) = context {
                        self.output(stream, context, self.bytes.len() == LIMIT);
                    }
                }
                Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => break,
                Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
                Err(_) => {
                    self.closed = true;
                    if let Some(context) = context {
                        self.output(stream, context, true);
                    }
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

// The owner must observe cancellation even while the current-thread executor
// is inside synchronous durable storage. Keep all process/group operations on
// one blocking worker, and retain the unreaped leader until cleanup finishes.
struct RunCancellation(std::sync::Arc<std::sync::atomic::AtomicBool>);
impl Drop for RunCancellation {
    fn drop(&mut self) {
        self.0.store(true, std::sync::atomic::Ordering::SeqCst);
    }
}
pub(super) async fn run(
    process: Command,
    restricted: bool,
    timeout: u64,
    cancel: &CancelSignal,
    context: Value,
) -> std::result::Result<Value, super::permission::Failure> {
    let dropped = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
    let _owner = RunCancellation(dropped.clone());
    let cancel = cancel.clone();
    tokio::task::spawn_blocking(move || {
        run_owned(process, restricted, timeout, cancel, dropped, context)
    })
    .await
    .map_err(|_| "TOOL_FAILED")?
}
fn run_owned(
    mut process: Command,
    restricted: bool,
    timeout: u64,
    cancel: CancelSignal,
    dropped: std::sync::Arc<std::sync::atomic::AtomicBool>,
    context: Value,
) -> std::result::Result<Value, super::permission::Failure> {
    if cancel.is_cancelled() || dropped.load(std::sync::atomic::Ordering::SeqCst) {
        return Err("INTERRUPTED".into());
    }
    let child = process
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
    let mut child = ChildOwner { child, owned: true };
    drop(child.child.stdin.take());
    let mut event = context.clone();
    event["event"] = json!("tool.started");
    event["pid"] = json!(child.child.id());
    emit(event);
    let pipes: Result<_> = (|| {
        Ok((
            Pipe::new(child.child.stdout.take().ok_or("TOOL_FAILED")?)?,
            Pipe::new(child.child.stderr.take().ok_or("TOOL_FAILED")?)?,
        ))
    })();
    let (mut stdout, mut stderr) = match pipes {
        Ok(pipes) => pipes,
        Err(error) => return Err(error.into()),
    };
    let started = Instant::now();
    let mut termination = None;
    let mut timed_out = false;
    let mut cancelled = false;
    let mut exited = false;
    loop {
        stdout.drain("stdout", Some(&context));
        stderr.drain("stderr", Some(&context));
        if !exited {
            exited = child.exited().map_err(|_| "TOOL_FAILED")?;
        }
        cancelled |= cancel.is_cancelled() || dropped.load(std::sync::atomic::Ordering::SeqCst);
        timed_out |= termination.is_none() && started.elapsed() >= Duration::from_millis(timeout);
        if termination.is_none() && (cancelled || timed_out || exited) {
            // Reap leftover descendants even after the foreground shell exits.
            child.signal(libc::SIGTERM);
            termination = Some(Instant::now());
        }
        if termination.is_some_and(|at: Instant| at.elapsed() >= Duration::from_millis(200)) {
            child.signal(libc::SIGKILL);
            if exited && stdout.closed && stderr.closed {
                break;
            }
        }
        if termination.is_some_and(|at| at.elapsed() >= Duration::from_millis(1000)) {
            break;
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    stdout.output("stdout", &context, true);
    stderr.output("stderr", &context, true);
    let status = child.finish().ok();
    Ok(
        json!({"stdout":String::from_utf8_lossy(&stdout.bytes),"stderr":String::from_utf8_lossy(&stderr.bytes),"exit":status.and_then(|s| s.code()),"signal":status.and_then(|s| s.signal()),"timedOut":timed_out,"cancelled":cancelled,"truncated":stdout.truncated || stderr.truncated}),
    )
}

#[derive(Default)]
pub(super) struct Registry {
    entries: Vec<OwnedProcess>,
    sequence: u64,
}
struct OwnedProcess {
    id: String,
    record: std::sync::Arc<std::sync::Mutex<ProcessRecord>>,
    stop: std::sync::mpsc::Sender<()>,
    worker: Option<std::thread::JoinHandle<()>>,
}
struct ProcessRecord {
    info: Result<Value>,
    bytes: Vec<u8>,
    truncated: bool,
}
// Ownership begins immediately after spawn, including failures while preparing pipes
// or transferring the child to its worker.
struct ChildOwner {
    child: std::process::Child,
    owned: bool,
}
impl ChildOwner {
    fn exited(&mut self) -> std::io::Result<bool> {
        if !self.owned {
            return Err(std::io::Error::from_raw_os_error(libc::ECHILD));
        }
        loop {
            let mut status = unsafe { std::mem::zeroed::<libc::siginfo_t>() };
            // WNOWAIT keeps the group leader unreaped and its numeric identity
            // reserved until all process-group signals have been sent.
            let result = unsafe {
                libc::waitid(
                    libc::P_PID,
                    self.child.id() as libc::id_t,
                    &mut status,
                    libc::WEXITED | libc::WNOHANG | libc::WNOWAIT,
                )
            };
            if result == 0 {
                return Ok(unsafe { status.si_pid() } != 0);
            }
            let error = std::io::Error::last_os_error();
            if error.kind() == std::io::ErrorKind::Interrupted {
                continue;
            }
            // No later cleanup may signal an identity whose ownership we
            // cannot establish, including ECHILD from an external reaper.
            self.owned = false;
            return Err(error);
        }
    }
    fn signal(&mut self, signal: i32) {
        if self.exited().is_ok() {
            unsafe {
                libc::kill(-(self.child.id() as i32), signal);
            }
        }
    }
    fn finish(&mut self) -> std::io::Result<std::process::ExitStatus> {
        self.signal(libc::SIGKILL);
        if !self.owned {
            return Err(std::io::Error::from_raw_os_error(libc::ECHILD));
        }
        let result = self.child.wait();
        self.owned = false;
        result
    }
}
impl Drop for ChildOwner {
    fn drop(&mut self) {
        if self.owned {
            let _ = self.finish();
        }
    }
}
impl Registry {
    pub(super) fn create(&mut self, request: &Value, directory: &str) -> Result<Value> {
        if request.as_object().is_none_or(|object| {
            object
                .keys()
                .any(|key| !["id", "op", "command", "cwd", "timeout"].contains(&key.as_str()))
        }) {
            return Err("INVALID_REQUEST");
        }
        let command = request["command"].as_str().ok_or("INVALID_REQUEST")?;
        let cwd = request.get("cwd").map_or(Ok(directory), |value| {
            value.as_str().ok_or("INVALID_REQUEST")
        })?;
        if !Path::new(cwd).is_absolute() || !Path::new(cwd).is_dir() {
            return Err("INVALID_REQUEST");
        }
        let cwd = std::fs::canonicalize(cwd).map_err(|_| "INVALID_REQUEST")?;
        let cwd = cwd.to_str().ok_or("INVALID_REQUEST")?;
        let timeout = request.get("timeout").map_or(Ok(120000), |value| {
            value
                .as_u64()
                .filter(|timeout| (1..=120000).contains(timeout))
                .ok_or("INVALID_REQUEST")
        })?;
        let started = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_err(|_| "TOOL_FAILED")?
            .as_millis();
        let mut pipes = [-1; 2];
        if unsafe { libc::pipe2(pipes.as_mut_ptr(), libc::O_CLOEXEC) } == -1 {
            return Err("TOOL_FAILED");
        }
        // Immediately own both descriptors before any fallible setup.
        let reader = unsafe { std::fs::File::from_raw_fd(pipes[0]) };
        let writer = unsafe { std::os::fd::OwnedFd::from_raw_fd(pipes[1]) };
        let error_writer = writer.try_clone().map_err(|_| "TOOL_FAILED")?;
        let mut process = Command::new("/bin/bash");
        process
            .args(["--noprofile", "--norc", "-c", command])
            .current_dir(cwd)
            .stdin(Stdio::piped())
            .stdout(Stdio::from(writer))
            .stderr(Stdio::from(error_writer))
            .process_group(0);
        let mut child = ChildOwner {
            child: process.spawn().map_err(|_| "TOOL_FAILED")?,
            owned: true,
        };
        // Command retains configured Stdio handles after spawn. Close both
        // parent writer copies so the capture reader can observe child EOF.
        drop(process);
        drop(child.child.stdin.take());
        let mut output = Pipe::new(reader)?;
        self.sequence += 1;
        let id = format!("sh_{}", self.sequence);
        let info = json!({"id":id,"command":command,"cwd":cwd,"metadata":{},"time":{"started":started},"pid":child.child.id(),"status":"running"});
        let record = std::sync::Arc::new(std::sync::Mutex::new(ProcessRecord {
            info: Ok(info.clone()),
            bytes: Vec::new(),
            truncated: false,
        }));
        let published = record.clone();
        let mut terminal = info.clone();
        let (stop, receive) = std::sync::mpsc::channel();
        let worker = std::thread::Builder::new()
            .name("owned-shell".to_owned())
            .spawn(move || {
                let begun = Instant::now();
                let mut termination = None;
                let mut exited = false;
                loop {
                    output.drain("combined", None);
                    {
                        let mut record = published.lock().unwrap();
                        let offset = record.bytes.len();
                        record.bytes.extend_from_slice(&output.bytes[offset..]);
                        record.truncated = output.truncated;
                    }
                    let closing = match receive.recv_timeout(Duration::from_millis(10)) {
                        Ok(()) | Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => true,
                        Err(std::sync::mpsc::RecvTimeoutError::Timeout) => false,
                    };
                    if !exited {
                        match child.exited() {
                            Ok(status) => exited = status,
                            Err(_) => break,
                        }
                    }
                    if termination.is_none() {
                        let reason = match (
                            exited,
                            closing,
                            begun.elapsed() >= Duration::from_millis(timeout),
                        ) {
                            (true, _, _) => Some("exited"),
                            (_, true, _) => Some("killed"),
                            (_, _, true) => Some("timeout"),
                            _ => None,
                        };
                        if let Some(reason) = reason {
                            child.signal(libc::SIGTERM);
                            termination = Some((Instant::now(), reason));
                        }
                    }
                    if termination.is_some_and(|(at, _): (Instant, &str)| {
                        at.elapsed() >= Duration::from_millis(200)
                    }) {
                        child.signal(libc::SIGKILL);
                        if exited && output.closed {
                            break;
                        }
                    }
                    if termination
                        .is_some_and(|(at, _)| at.elapsed() >= Duration::from_millis(1000))
                    {
                        break;
                    }
                }
                let outcome = child.finish();
                drop(child);
                output.drain("combined", None);
                let Pipe {
                    reader,
                    bytes,
                    truncated,
                    ..
                } = output;
                drop(reader);
                let result = outcome.map_err(|_| "TOOL_FAILED").and_then(|outcome| {
                    let completed = std::time::SystemTime::now()
                        .duration_since(std::time::UNIX_EPOCH)
                        .map_err(|_| "TOOL_FAILED")?
                        .as_millis()
                        .max(started);
                    terminal["status"] = json!(termination.ok_or("TOOL_FAILED")?.1);
                    terminal["time"]["completed"] = json!(completed);
                    if let Some(exit) = outcome.code() {
                        terminal["exit"] = json!(exit);
                    }
                    if let Some(signal) = outcome.signal().and_then(signal_name) {
                        terminal["signal"] = json!(signal);
                    }
                    Ok(terminal)
                });
                // Publish one complete outcome only after final group cleanup,
                // leader reap and pipe closure. Ownership failure remains an error.
                let mut record = published.lock().unwrap();
                record.bytes = bytes;
                record.truncated = truncated;
                record.info = result;
            })
            .map_err(|_| "TOOL_FAILED")?;
        self.entries.push(OwnedProcess {
            id,
            record,
            stop,
            worker: Some(worker),
        });
        Ok(info)
    }
    pub(super) fn get(&self, request: &Value) -> Result<Value> {
        if request.as_object().is_none_or(|object| {
            object
                .keys()
                .any(|key| !["id", "op", "shellID"].contains(&key.as_str()))
        }) {
            return Err("INVALID_REQUEST");
        }
        let id = request["shellID"]
            .as_str()
            .filter(|id| !id.is_empty())
            .ok_or("INVALID_REQUEST")?;
        self.entries
            .iter()
            .find(|entry| entry.id == id)
            .ok_or("NOT_FOUND")?
            .record
            .lock()
            .map_err(|_| "TOOL_FAILED")?
            .info
            .clone()
    }
    pub(super) fn output(&self, request: &Value) -> Result<Value> {
        if request.as_object().is_none_or(|object| {
            object
                .keys()
                .any(|key| !["id", "op", "shellID", "cursor", "limit"].contains(&key.as_str()))
        }) {
            return Err("INVALID_REQUEST");
        }
        let id = request["shellID"]
            .as_str()
            .filter(|id| !id.is_empty())
            .ok_or("INVALID_REQUEST")?;
        let cursor = request
            .get("cursor")
            .map_or(Ok(0), |value| value.as_u64().ok_or("INVALID_REQUEST"))?;
        let limit = request
            .get("limit")
            .map_or(Ok(65536), |value| value.as_u64().ok_or("INVALID_REQUEST"))?;
        let record = self
            .entries
            .iter()
            .find(|entry| entry.id == id)
            .ok_or("NOT_FOUND")?
            .record
            .lock()
            .map_err(|_| "TOOL_FAILED")?;
        let size = record.bytes.len();
        let cursor = cursor.min(size as u64) as usize;
        if limit == 0 || cursor == size {
            return Ok(
                json!({"output":"","cursor":cursor,"size":size,"truncated":record.truncated}),
            );
        }
        let running = record
            .info
            .as_ref()
            .is_ok_and(|info| info["status"] == "running");
        let to = cursor
            .saturating_add(limit.min(size as u64) as usize)
            .min(size);
        let first = split_character(&record.bytes, cursor, running)
            .and_then(|(_, end)| end)
            .unwrap_or(cursor);
        let end = match split_character(&record.bytes, to, running) {
            Some((start, Some(end))) if start == first => end,
            Some((start, _)) => start,
            None => to,
        }
        .max(first);
        Ok(
            json!({"output":String::from_utf8_lossy(&record.bytes[first..end]),"cursor":end,"size":size,"truncated":record.truncated}),
        )
    }

    pub(super) fn stop(&mut self, request: &Value) -> Result<Value> {
        if request.as_object().is_none_or(|object| {
            object
                .keys()
                .any(|key| !["id", "op", "shellID"].contains(&key.as_str()))
        }) {
            return Err("INVALID_REQUEST");
        }
        let id = request["shellID"]
            .as_str()
            .filter(|id| !id.is_empty())
            .ok_or("INVALID_REQUEST")?;
        let Some(index) = self.entries.iter().position(|entry| entry.id == id) else {
            return Ok(Value::Null);
        };
        let entry = &mut self.entries[index];
        // A disconnected receiver may already have completed naturally. Join
        // either way, and retain the handle if its owner cannot confirm cleanup.
        let _ = entry.stop.send(());
        if let Some(worker) = entry.worker.take() {
            worker.join().map_err(|_| "TOOL_FAILED")?;
        }
        {
            let record = entry.record.lock().map_err(|_| "TOOL_FAILED")?;
            if record.info.as_ref().map_err(|error| *error)?["status"] == "running" {
                return Err("TOOL_FAILED");
            }
        }
        self.entries.remove(index);
        Ok(Value::Null)
    }

    pub(super) fn close(&mut self) {
        for entry in &self.entries {
            let _ = entry.stop.send(());
        }
        for entry in &mut self.entries {
            if let Some(worker) = entry.worker.take() {
                let _ = worker.join();
            }
        }
    }
}
impl Drop for Registry {
    fn drop(&mut self) {
        self.close();
    }
}

// Only valid crossing characters change a window. An incomplete valid prefix
// at live EOF keeps the cursor before it until the rest of the bytes arrive.
fn split_character(bytes: &[u8], cut: usize, running: bool) -> Option<(usize, Option<usize>)> {
    for start in (cut.saturating_sub(3)..cut).rev() {
        let lead = bytes[start];
        if lead & 0xc0 == 0x80 {
            continue;
        }
        if !(0xc2..=0xf4).contains(&lead) {
            return None;
        }
        let end = start
            + match lead {
                0xc2..=0xdf => 2,
                0xe0..=0xef => 3,
                _ => 4,
            };
        if end <= cut {
            return None;
        }
        if end <= bytes.len() {
            return std::str::from_utf8(&bytes[start..end])
                .ok()
                .map(|_| (start, Some(end)));
        }
        if running
            && std::str::from_utf8(&bytes[start..])
                .is_err_and(|error| error.valid_up_to() == 0 && error.error_len().is_none())
        {
            return Some((start, None));
        }
        return None;
    }
    None
}

fn signal_name(signal: i32) -> Option<&'static str> {
    Some(match signal {
        libc::SIGHUP => "SIGHUP",
        libc::SIGINT => "SIGINT",
        libc::SIGQUIT => "SIGQUIT",
        libc::SIGILL => "SIGILL",
        libc::SIGTRAP => "SIGTRAP",
        libc::SIGABRT => "SIGABRT",
        libc::SIGBUS => "SIGBUS",
        libc::SIGFPE => "SIGFPE",
        libc::SIGKILL => "SIGKILL",
        libc::SIGUSR1 => "SIGUSR1",
        libc::SIGSEGV => "SIGSEGV",
        libc::SIGUSR2 => "SIGUSR2",
        libc::SIGPIPE => "SIGPIPE",
        libc::SIGALRM => "SIGALRM",
        libc::SIGTERM => "SIGTERM",
        libc::SIGSTKFLT => "SIGSTKFLT",
        libc::SIGCHLD => "SIGCHLD",
        libc::SIGCONT => "SIGCONT",
        libc::SIGSTOP => "SIGSTOP",
        libc::SIGTSTP => "SIGTSTP",
        libc::SIGTTIN => "SIGTTIN",
        libc::SIGTTOU => "SIGTTOU",
        libc::SIGURG => "SIGURG",
        libc::SIGXCPU => "SIGXCPU",
        libc::SIGXFSZ => "SIGXFSZ",
        libc::SIGVTALRM => "SIGVTALRM",
        libc::SIGPROF => "SIGPROF",
        libc::SIGWINCH => "SIGWINCH",
        libc::SIGIO => "SIGIO",
        libc::SIGPWR => "SIGPWR",
        libc::SIGSYS => "SIGSYS",
        _ => return None,
    })
}
