mod agent;
mod command_render;
mod model_selection;
mod plugin_config;
mod reference;
mod retry;
mod serve;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::io::{self, BufRead, BufReader, Write};
use std::process::{Command, ExitCode, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc, Arc};
use std::time::{Duration, Instant};

fn main() -> ExitCode {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.first().and_then(|arg| arg.to_str()) == Some("serve") {
        return serve::main(&args[1..]);
    }
    // The serve subprocess uses an envelope protocol, separate from public agent JSONL.
    if args.first().and_then(|arg| arg.to_str()) == Some("__serve-agent") {
        return agent::transport_main(&args[1..], false);
    }
    if args.first().and_then(|arg| arg.to_str()) == Some("__serve-tui-agent") {
        return agent::transport_main(&args[1..], true);
    }
    if args.first().and_then(|arg| arg.to_str()) == Some("agent") {
        return agent::main(&args[1..]);
    }
    if args.first().and_then(|arg| arg.to_str()) == Some("bridge") {
        return bridge(&args[1..]);
    }
    if args.len() != 1 {
        eprintln!("error: expected exactly one command");
        return ExitCode::from(2);
    }
    let output = match args[0].to_str() {
        Some("inventory") => include_str!("../../baseline.inventory.json"),
        Some("baseline") => "{\"commit\":\"3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a\",\"version\":\"2.0.16\",\"package_manager\":\"bun@1.4.2\"}\n",
        Some("--help") => "opencode-rust\n\nCommands:\n  inventory  Print the embedded declaration inventory\n  baseline   Print the pinned baseline\n  bridge --bun <absolute-executable> --host <absolute-script>\n             Run the experimental Bun plugin host\n\nOptions:\n  --help\n  --version\n",
        Some("--version") => concat!("opencode-rust ", env!("CARGO_PKG_VERSION"), "\n"),
        _ => {
            eprintln!("error: unknown command");
            return ExitCode::from(2);
        }
    };
    match io::stdout().lock().write_all(output.as_bytes()) {
        Ok(()) => ExitCode::SUCCESS,
        Err(_) => {
            eprintln!("error: could not write output");
            ExitCode::FAILURE
        }
    }
}

fn bridge(args: &[std::ffi::OsString]) -> ExitCode {
    let invalid = || {
        eprintln!("error: bridge requires --bun <absolute-executable> --host <absolute-script> once each and optional --allow-provider-env OPENROUTER_API_KEY");
        ExitCode::from(2)
    };
    let mut bun = None;
    let mut host = None;
    let mut allow = false;
    if args.len() == 4 || args.len() == 6 {
        for pair in args.chunks_exact(2) {
            if pair[0] == "--allow-provider-env" && pair[1] == "OPENROUTER_API_KEY" && !allow {
                allow = true;
                continue;
            }
            let slot = match pair[0].to_str() {
                Some("--bun") => &mut bun,
                Some("--host") => &mut host,
                _ => return invalid(),
            };
            if slot.is_some() || !std::path::Path::new(&pair[1]).is_absolute() {
                return invalid();
            }
            *slot = Some(&pair[1]);
        }
    }
    let (Some(bun), Some(host)) = (bun, host) else {
        return invalid();
    };
    let mut command = Command::new(bun);
    command
        .arg(host)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped());
    if allow {
        command
            .arg("--allow-provider-env")
            .arg("OPENROUTER_API_KEY");
    }
    if let Err(error) = configure_child(&mut command) {
        eprintln!("error: could not configure bridge host: {error}");
        return ExitCode::FAILURE;
    }
    let mut child = match command.spawn() {
        Ok(child) => child,
        Err(error) => {
            eprintln!("error: could not spawn bridge host: {error}");
            return ExitCode::FAILURE;
        }
    };
    let expected = Arc::new(AtomicBool::new(false));
    let requested = expected.clone();
    let (input, input_done) = writer(child.stdin.take().expect("piped stdin"));
    let reverse = input.clone();
    let output = child.stdout.take().expect("piped stdout");
    let (send, receive) = mpsc::sync_channel(1);
    let input_send = send.clone();
    std::thread::spawn(move || {
        let result = forward(BufReader::new(io::stdin()), |frame| {
            let value = serde_json::from_slice::<Value>(frame);
            if value
                .as_ref()
                .is_ok_and(|value| value.get("op").and_then(Value::as_str) == Some("close"))
            {
                requested.store(true, Ordering::SeqCst);
            }
            let blank = std::str::from_utf8(frame).is_ok_and(|text| {
                text.chars()
                    .all(|character| character.is_whitespace() || character == '\u{feff}')
            });
            let frame = if !blank && value.map_or(true, |value| value.get("bridge").is_some()) {
                format!("{}\n", json!({"bridge":"invalid", "bytes":frame.len() - 1})).into_bytes()
            } else {
                frame.to_vec()
            };
            input.send(frame).map_err(io::Error::other)
        });
        if result.is_err() {
            let _ = input_send.send(HostMessage::Limit);
            return;
        }
        requested.store(true, Ordering::SeqCst);
        let _ = input.send(b"{\"bridge\":\"m1c\",\"kind\":\"eof\"}\n".to_vec());
    });
    std::thread::spawn(move || {
        let result = forward(BufReader::new(output), |frame| {
            send.send(HostMessage::Frame(frame.to_vec()))
                .map_err(io::Error::other)
        });
        let _ = send.send(if result.is_err() {
            HostMessage::Limit
        } else {
            HostMessage::Eof
        });
    });
    let (output, output_done) = writer(io::stdout());
    let mut state = State::default();
    let mut terminal = false;
    let mut ended = None;
    let mut eof = false;
    let mut eof_since = None;
    let mut failure = None;
    let mut pending_output = 0usize;
    let mut output_progress = Instant::now();
    loop {
        if interrupted() {
            break;
        }
        if eof_since.is_some_and(|started: Instant| started.elapsed() >= Duration::from_millis(200))
            && ended.is_none()
        {
            if !terminal {
                failure = Some("HOST_FAILED");
            }
            break;
        }
        if ended.is_none() {
            match child.try_wait() {
                Ok(Some(status)) => ended = Some((status, Instant::now())),
                Ok(None) => {}
                Err(_) => {
                    failure = Some("HOST_FAILED");
                    break;
                }
            }
        }
        if let Some((status, observed)) = ended {
            if eof || observed.elapsed() >= Duration::from_millis(200) {
                if !terminal && (!status.success() || !expected.load(Ordering::SeqCst)) {
                    failure = Some("HOST_FAILED");
                }
                break;
            }
        }
        while let Ok(written) = output_done.try_recv() {
            if !written {
                failure = Some("HOST_FAILED");
                break;
            }
            pending_output = pending_output.saturating_sub(1);
            output_progress = Instant::now();
        }
        while let Ok(written) = input_done.try_recv() {
            if !written && ended.is_none() && !expected.load(Ordering::SeqCst) {
                failure = Some("HOST_FAILED");
                break;
            }
        }
        if failure.is_some()
            || (pending_output > 0 && output_progress.elapsed() >= Duration::from_secs(3))
        {
            failure = Some("HOST_FAILED");
            break;
        }
        match receive.recv_timeout(Duration::from_millis(20)) {
            Ok(HostMessage::Limit) => {
                failure = Some("FRAME_TOO_LARGE");
                break;
            }
            Ok(HostMessage::Eof) => {
                eof = true;
                eof_since.get_or_insert_with(Instant::now);
            }
            Ok(HostMessage::Frame(frame)) => {
                let value = match serde_json::from_slice::<Value>(&frame) {
                    Ok(value) if valid_host(&value) => value,
                    _ => {
                        failure = Some("HOST_PROTOCOL_ERROR");
                        break;
                    }
                };
                if value.get("bridge").is_some() {
                    if value["kind"] == "terminal" {
                        terminal = true;
                        continue;
                    }
                    let mut reply = serde_json::to_vec(&state.call(&value)).expect("JSON reply");
                    if reply.len() > 1_048_576 {
                        failure = Some("FRAME_TOO_LARGE");
                        break;
                    }
                    reply.push(b'\n');
                    if !queue(&reverse, reply) {
                        failure = Some("HOST_FAILED");
                        break;
                    }
                    continue;
                }
                terminal = value
                    .get("error")
                    .and_then(|error| error.get("code"))
                    .and_then(Value::as_str)
                    .is_some_and(|code| {
                        matches!(code, "OPEN_FAILED" | "CLOSE_FAILED" | "FRAME_TOO_LARGE")
                            || (code == "LIMIT_EXCEEDED" && value["id"].is_null())
                    });
                if pending_output == 0 {
                    output_progress = Instant::now();
                }
                pending_output += 1;
                if !queue(&output, frame) {
                    failure = Some("HOST_FAILED");
                    break;
                }
            }
            Err(mpsc::RecvTimeoutError::Timeout) => {}
            Err(mpsc::RecvTimeoutError::Disconnected) => {
                eof = true;
                eof_since.get_or_insert_with(Instant::now);
            }
        }
    }
    let success =
        failure.is_none() && !interrupted() && ended.is_some_and(|(status, _)| status.success());
    if ended.is_none() {
        let _ = child.kill();
    }
    let _ = child.wait();
    if let Some(code) = failure {
        let message = match code {
            "FRAME_TOO_LARGE" => "Frame exceeds limit",
            "HOST_PROTOCOL_ERROR" => "Invalid host protocol",
            _ => "Bridge host failed",
        };
        let _ = queue_for(
            &output,
            format!(
                "{}\n",
                json!({"id":null,"ok":false,"error":{"code":code,"message":message}})
            )
            .into_bytes(),
            Duration::from_millis(200),
        );
    }
    drop(output);
    if !interrupted() {
        let deadline = Instant::now() + Duration::from_millis(500);
        while Instant::now() < deadline {
            match output_done.recv_timeout(deadline.saturating_duration_since(Instant::now())) {
                Ok(true) => {}
                _ => break,
            }
        }
    }
    if success {
        ExitCode::SUCCESS
    } else {
        ExitCode::FAILURE
    }
}

enum HostMessage {
    Frame(Vec<u8>),
    Limit,
    Eof,
}

fn writer(
    mut output: impl Write + Send + 'static,
) -> (mpsc::SyncSender<Vec<u8>>, mpsc::Receiver<bool>) {
    let (send, receive) = mpsc::sync_channel::<Vec<u8>>(1);
    let (done, completion) = mpsc::sync_channel(64);
    std::thread::spawn(move || {
        for frame in receive {
            if output
                .write_all(&frame)
                .and_then(|()| output.flush())
                .is_err()
            {
                break;
            }
            let _ = done.send(true);
        }
        let _ = done.send(false);
    });
    (send, completion)
}

fn queue(send: &mpsc::SyncSender<Vec<u8>>, frame: Vec<u8>) -> bool {
    queue_for(send, frame, Duration::from_secs(3))
}

fn queue_for(send: &mpsc::SyncSender<Vec<u8>>, mut frame: Vec<u8>, timeout: Duration) -> bool {
    let deadline = Instant::now() + timeout;
    loop {
        match send.try_send(frame) {
            Ok(()) => return true,
            Err(mpsc::TrySendError::Disconnected(_)) => return false,
            Err(mpsc::TrySendError::Full(value)) => frame = value,
        }
        if interrupted() || Instant::now() >= deadline {
            return false;
        }
        std::thread::sleep(Duration::from_millis(10));
    }
}

fn valid_host(value: &Value) -> bool {
    if !value.is_object() {
        return false;
    }
    if value.get("bridge").is_some() {
        if value["bridge"] == "m1c" && value["kind"] == "terminal" {
            return true;
        }
        return value["bridge"] == "m1c"
            && value["kind"] == "call"
            && value["callID"].is_string()
            && value["method"].is_string();
    }
    let reply = value.get("id").is_some_and(|id| {
        (id.is_null() || id.is_string() || safe_integer(id, false))
            && match value["ok"].as_bool() {
                Some(true) => value.get("result").is_some(),
                Some(false) => {
                    value["error"].is_object()
                        && value["error"]["code"].is_string()
                        && value["error"]["message"].is_string()
                }
                None => false,
            }
    });
    reply
        || (value["stream"].is_string()
            && safe_integer(&value["seq"], true)
            && value["event"].is_object())
}

fn safe_integer(value: &Value, positive: bool) -> bool {
    value.as_f64().is_some_and(|value| {
        value.fract() == 0.0
            && value.abs() <= 9_007_199_254_740_991.0
            && (!positive || value >= 0.0)
    })
}

#[cfg(target_os = "linux")]
static SIGNAL: AtomicBool = AtomicBool::new(false);
#[cfg(target_os = "linux")]
extern "C" fn on_signal(_: i32) {
    SIGNAL.store(true, Ordering::SeqCst);
}
fn interrupted() -> bool {
    #[cfg(target_os = "linux")]
    {
        SIGNAL.load(Ordering::SeqCst)
    }
    #[cfg(not(target_os = "linux"))]
    {
        false
    }
}
fn configure_child(command: &mut Command) -> io::Result<()> {
    #[cfg(target_os = "linux")]
    {
        use std::os::unix::process::CommandExt;
        unsafe extern "C" {
            fn signal(signal: i32, handler: usize) -> usize;
            fn prctl(option: i32, ...) -> i32;
            fn getppid() -> i32;
        }
        let parent = std::process::id() as i32;
        // Only async-signal-safe system calls run between fork and exec.
        unsafe {
            if signal(2, on_signal as usize) == usize::MAX
                || signal(15, on_signal as usize) == usize::MAX
            {
                return Err(io::Error::last_os_error());
            }
            command.pre_exec(move || {
                if prctl(1, 9, 0, 0, 0) != 0 {
                    return Err(io::Error::last_os_error());
                }
                if getppid() != parent {
                    return Err(io::Error::from_raw_os_error(10));
                }
                Ok(())
            });
        }
    }
    #[cfg(not(target_os = "linux"))]
    let _ = command;
    Ok(())
}

fn forward(reader: impl BufRead, write: impl FnMut(&[u8]) -> io::Result<()>) -> io::Result<()> {
    forward_with_limit(reader, 1_048_576, write)
}
fn forward_with_limit(
    mut reader: impl BufRead,
    limit: usize,
    mut write: impl FnMut(&[u8]) -> io::Result<()>,
) -> io::Result<()> {
    let mut frame = Vec::new();
    loop {
        let buffer = reader.fill_buf()?;
        if buffer.is_empty() {
            if !frame.is_empty() {
                frame.push(b'\n');
                write(&frame)?;
            }
            return Ok(());
        }
        let newline = buffer.iter().position(|byte| *byte == b'\n');
        let length = newline.unwrap_or(buffer.len());
        if frame.len() + length > limit {
            return Err(io::Error::other("frame limit"));
        }
        frame.extend_from_slice(&buffer[..length]);
        reader.consume(length + usize::from(newline.is_some()));
        if newline.is_some() {
            frame.push(b'\n');
            write(&frame)?;
            frame.clear();
        }
    }
}

#[derive(Default)]
struct Store {
    revision: u64,
    values: HashMap<String, (u64, Value)>,
}
#[derive(Default)]
struct State {
    generation: u64,
    stores: HashMap<String, Store>,
}
impl State {
    fn call(&mut self, call: &Value) -> Value {
        let result = self.dispatch(call);
        match result {
            Ok(result) => {
                json!({"bridge":"m1c","kind":"reply","callID":call["callID"],"ok":true,"result":result})
            }
            Err(code) => {
                json!({"bridge":"m1c","kind":"reply","callID":call["callID"],"ok":false,"error":{"code":code,"message":code}})
            }
        }
    }
    fn dispatch(&mut self, call: &Value) -> Result<Value, &'static str> {
        let method = call["method"].as_str().ok_or("INVALID_REQUEST")?;
        let handle = call["instance"].as_str().unwrap_or("");
        if method == "instance.create" || method == "instance.replace" {
            let store = if method == "instance.replace" {
                self.stores.remove(handle).ok_or("INVALID_HANDLE")?
            } else {
                if self.stores.len() >= 4 {
                    return Err("LIMIT_EXCEEDED");
                }
                Store::default()
            };
            self.generation += 1;
            let handle = format!("instance-{}-{}", std::process::id(), self.generation);
            self.stores.insert(handle.clone(), store);
            return Ok(json!({"instance":handle}));
        }
        if method == "instance.release" {
            self.stores.remove(handle).ok_or("INVALID_HANDLE")?;
            return Ok(Value::Null);
        }
        if method != "kv.get" && method != "kv.put" {
            return Err("INVALID_REQUEST");
        }
        let input = call["input"].as_object().ok_or("INVALID_REQUEST")?;
        let key = input
            .get("key")
            .and_then(Value::as_str)
            .filter(|key| !key.is_empty() && key.len() <= 128)
            .ok_or("INVALID_REQUEST")?;
        if method == "kv.put" && !input.contains_key("value") {
            return Err("INVALID_REQUEST");
        }
        let store = self.stores.get_mut(handle).ok_or("INVALID_HANDLE")?;
        if method == "kv.get" {
            return Ok(store.values.get(key).map_or(
                json!({"revision":0,"value":null}),
                |(revision, value)| json!({"revision":revision,"value":value}),
            ));
        }
        let value = &input["value"];
        let size: usize = store
            .values
            .iter()
            .filter(|(entry, _)| entry.as_str() != key)
            .map(|(_, (_, value))| serde_json::to_vec(value).expect("JSON value").len())
            .sum();
        if (!store.values.contains_key(key) && store.values.len() >= 64)
            || size + serde_json::to_vec(value).expect("JSON value").len() > 1_048_576
        {
            return Err("LIMIT_EXCEEDED");
        }
        store.revision += 1;
        store
            .values
            .insert(key.to_owned(), (store.revision, value.clone()));
        Ok(json!({"revision":store.revision,"value":value}))
    }
}
