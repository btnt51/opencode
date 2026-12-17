use super::*;
use std::path::Path;
use std::process::Stdio;
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};

pub(super) struct Local {
    child: tokio::process::Child,
    input: Option<tokio::process::ChildStdin>,
    output: BufReader<tokio::process::ChildStdout>,
}

impl Local {
    #[cfg(target_os = "linux")]
    pub(super) fn spawn(directory: &str, server: &Value) -> Option<Self> {
        let command = server["command"].as_array()?;
        let command: Vec<_> = command.iter().map(Value::as_str).collect::<Option<_>>()?;
        let executable = *command.first().filter(|value| !value.is_empty())?;
        let cwd = server["cwd"].as_str().unwrap_or(directory);
        let cwd = if let Some(path) = cwd.strip_prefix("~/") {
            std::path::PathBuf::from(std::env::var_os("HOME")?).join(path)
        } else {
            Path::new(directory).join(cwd)
        };
        let lexical = super::super::write::normalize(&cwd);
        let workspace = Path::new(directory).canonicalize().ok()?;
        let cwd = cwd.canonicalize().ok()?;
        // This native profile has the workspace as its writable sandbox root.
        // A declared cwd cannot introduce another writable mount or escape via a link.
        if !cwd.is_dir()
            || !cwd.starts_with(&workspace)
            || !lexical.starts_with(super::super::write::normalize(Path::new(directory)))
        {
            return None;
        }
        let mut process = std::process::Command::new("/usr/bin/bwrap");
        process.args([
            "--die-with-parent",
            "--new-session",
            "--unshare-all",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
        ]);
        for path in ["/usr", "/bin", "/sbin", "/lib", "/lib64"] {
            process.args(["--ro-bind-try", path, path]);
        }
        process.args(["--dir", "/etc"]);
        for path in [
            "/etc/ld.so.cache",
            "/etc/nsswitch.conf",
            "/etc/hosts",
            "/etc/ssl",
        ] {
            process.args(["--ro-bind-try", path, path]);
        }
        process.arg("--bind").arg(&workspace).arg(&workspace);
        if Path::new(executable).is_absolute() && !Path::new(executable).starts_with(&cwd) {
            let canonical = Path::new(executable).canonicalize().ok()?;
            process.arg("--ro-bind").arg(&canonical).arg(executable);
        }
        process
            .arg("--chdir")
            .arg(&cwd)
            .arg("--")
            .args(&command)
            .current_dir(&cwd);
        process.env_clear();
        for (key, value) in std::env::vars_os() {
            if key.to_str().is_some_and(|key| {
                [
                    "COLORTERM",
                    "LANG",
                    "LC_ALL",
                    "LC_CTYPE",
                    "PATH",
                    "TERM",
                    "TZ",
                ]
                .contains(&key.to_uppercase().as_str())
            }) {
                process.env(key, value);
            }
        }
        if let Some(environment) = server.get("environment") {
            for (key, value) in environment.as_object()? {
                process.env(key, value.as_str()?);
            }
        }
        process
            .env("OPENCODE_TERMINAL", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        // Reuse the Agent's parent-death handling. bwrap also owns a PID
        // namespace, so terminating its supervisor cannot strand server children.
        super::super::super::configure_child(&mut process).ok()?;
        let mut process = tokio::process::Command::from(process);
        process.kill_on_drop(true);
        let mut child = process.spawn().ok()?;
        let input = child.stdin.take()?;
        let output = child.stdout.take()?;
        Some(Self {
            child,
            input: Some(input),
            output: BufReader::new(output),
        })
    }

    #[cfg(not(target_os = "linux"))]
    pub(super) fn spawn(_directory: &str, _server: &Value) -> Option<Self> {
        None
    }

    pub(super) async fn post(
        &mut self,
        body: Value,
        timeout: Duration,
        issued: Option<&AtomicBool>,
    ) -> Result<Option<Value>> {
        tokio::time::timeout(timeout, async {
            let input = self.input.as_mut().ok_or("MCP_FAILED")?;
            let mut frame = serde_json::to_vec(&body).map_err(|_| "MCP_PROTOCOL")?;
            frame.push(b'\n');
            input.write_all(&frame).await.map_err(|_| "MCP_FAILED")?;
            input.flush().await.map_err(|_| "MCP_FAILED")?;
            if let Some(issued) = issued {
                issued.store(true, Ordering::Relaxed);
            }
            if body.get("id").is_none() {
                return Ok(None);
            }
            loop {
                let mut frame = Vec::new();
                loop {
                    let buffer = self.output.fill_buf().await.map_err(|_| "MCP_FAILED")?;
                    if buffer.is_empty() {
                        return Err("MCP_FAILED");
                    }
                    let end = buffer.iter().position(|byte| *byte == b'\n');
                    let length = end.map_or(buffer.len(), |end| end + 1);
                    if frame.len() + length > 16 * 1024 * 1024 {
                        return Err("MCP_PROTOCOL");
                    }
                    frame.extend_from_slice(&buffer[..length]);
                    self.output.consume(length);
                    if end.is_some() {
                        break;
                    }
                }
                if frame.iter().all(u8::is_ascii_whitespace) {
                    continue;
                }
                let value: Value = serde_json::from_slice(&frame).map_err(|_| "MCP_PROTOCOL")?;
                if value["id"] == body["id"] {
                    return Ok(Some(value));
                }
            }
        })
        .await
        .map_err(|_| "MCP_TIMEOUT")?
    }

    pub(super) async fn close(&mut self) {
        drop(self.input.take());
        if tokio::time::timeout(Duration::from_secs(2), self.child.wait())
            .await
            .is_ok()
        {
            return;
        }
        #[cfg(unix)]
        if let Some(pid) = self.child.id() {
            unsafe {
                libc::kill(pid as i32, libc::SIGTERM);
            }
        }
        if tokio::time::timeout(Duration::from_secs(2), self.child.wait())
            .await
            .is_ok()
        {
            return;
        }
        let _ = self.child.start_kill();
        let _ = self.child.wait().await;
    }
}
