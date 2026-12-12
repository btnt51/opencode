use super::Result;
use opencode_rust::session_execution::CancelSignal;
use serde_json::{json, Value};
use std::io::Read;
use std::os::fd::AsRawFd;
use std::path::{Component, Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

pub(super) struct SearchResult {
    pub output: Value,
    pub content: String,
    pub is_error: bool,
    pub error_type: &'static str,
    pub metadata: Value,
}
pub(super) fn tools() -> Vec<Value> {
    ["glob", "grep"].map(|name| {
        let mut properties = json!({"pattern":{"type":"string"},"path":{"type":"string"},"limit":{"type":"integer","minimum":1}});
        if name == "glob" {
            properties["hidden"] = json!({"type":"boolean"});
        } else {
            properties["pattern"]["minLength"] = json!(1);
            properties["include"] = json!({"type":"string"});
            properties["literal"] = json!({"type":"boolean"});
            properties["caseSensitive"] = json!({"type":"boolean"});
        }
        json!({"type":"function","function":{"name":name,"description":"Search files on the trusted host with ripgrep.","parameters":{"type":"object","properties":properties,"required":["pattern"],"additionalProperties":false}}})
    }).to_vec()
}
pub(super) async fn execute(
    name: &str,
    args: &Value,
    directory: &str,
    binary: &str,
    cancel: &CancelSignal,
    gate: &super::permission::Gate,
) -> Result<SearchResult> {
    let Some(object) = args.as_object() else {
        return Ok(invalid());
    };
    let Some(pattern) = args["pattern"].as_str() else {
        return Ok(invalid());
    };
    if name == "grep" && pattern.is_empty()
        || object.get("path").is_some_and(|value| !value.is_string())
        || object
            .get("limit")
            .is_some_and(|value| value.as_u64().is_none_or(|value| value == 0))
        || (if name == "glob" {
            &["hidden"][..]
        } else {
            &["literal", "caseSensitive"][..]
        })
        .iter()
        .any(|key| object.get(*key).is_some_and(|value| !value.is_boolean()))
        || name == "grep"
            && object
                .get("include")
                .is_some_and(|value| !value.is_string())
    {
        return Ok(invalid());
    }
    let requested = args["path"]
        .as_str()
        .filter(|path| name != "glob" || !["undefined", "null"].contains(path));
    let input = requested.unwrap_or(".");
    let root = normalize(&Path::new(directory).join(input));
    if gate.config.permission.is_some() && !internal_target(&root, Path::new(directory)) {
        if name == "glob"
            && !super::permission::available_resource(
                &gate.config,
                &gate.db.lock().unwrap(),
                &gate.session,
                "external_directory",
                &root.join("*").to_string_lossy().replace('\\', "/"),
            )?
        {
            return Ok(SearchResult {
                error_type: "permission.rejected",
                ..error(
                    "PERMISSION_DENIED",
                    "Permission denied: external_directory".into(),
                )
            });
        }
        return Ok(error(
            "EXTERNAL_DIRECTORY_UNSUPPORTED",
            "External-directory search is not supported by this permission profile".into(),
        ));
    }
    let mut permission_metadata = json!({"root":if name == "glob" { input } else { "." }});
    if let Some(path) = requested {
        permission_metadata["path"] = json!(path);
    }
    let options = if name == "glob" {
        &["hidden", "limit"][..]
    } else {
        &["include", "literal", "caseSensitive", "limit"][..]
    };
    for key in options {
        if let Some(value) = object.get(*key) {
            permission_metadata[*key] = value.clone();
        }
    }
    gate.authorize(name, vec![pattern.to_owned()], permission_metadata)
        .await?;
    let metadata = match std::fs::metadata(&root) {
        Ok(value) => value,
        Err(value) if value.kind() == std::io::ErrorKind::NotFound => {
            return Ok(error(
                "NOT_FOUND",
                format!("Search path does not exist: {input}"),
            ))
        }
        Err(_) => return Ok(error("SEARCH_FAILED", format!("Unable to search {input}"))),
    };
    if name == "glob" && !metadata.is_dir() {
        return Ok(error(
            "NOT_DIRECTORY",
            format!("Search path is not a directory: {input}"),
        ));
    }
    if !metadata.is_dir() && !metadata.is_file() {
        return Ok(error("SEARCH_FAILED", format!("Unable to search {input}")));
    }
    let cwd = if metadata.is_dir() {
        root.as_path()
    } else {
        root.parent().unwrap()
    };
    let limit = usize::try_from(args["limit"].as_u64().unwrap_or(100)).unwrap_or(usize::MAX - 1);
    let mut command = Command::new(binary);
    command.arg("--no-config");
    if name == "glob" {
        command.arg("--files");
        if args["hidden"] == true {
            command.arg("--hidden");
        }
        command.arg(format!("--glob={pattern}"));
        if args["hidden"] != true {
            command.arg("--glob=!**/.*");
        }
        command.arg("--glob=!**/.git/**");
    } else {
        command.args(["--json", "--hidden", "--no-messages"]);
        if args["literal"] == true {
            command.arg("--fixed-strings");
        }
        if args["caseSensitive"] == false {
            command.arg("--ignore-case");
        }
        if let Some(include) = args["include"].as_str().filter(|value| !value.is_empty()) {
            command.arg(format!("--glob={include}"));
        }
        command.args(["--glob=!**/.git/**", "--", pattern]);
        command.arg(if metadata.is_file() {
            root.file_name().unwrap()
        } else {
            std::ffi::OsStr::new(".")
        });
    }
    if cancel.is_cancelled() {
        return Err("INTERRUPTED");
    }
    let mut child = match command
        .current_dir(cwd)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
    {
        Ok(value) => value,
        Err(_) => return Ok(error("SEARCH_FAILED", "Unable to start search".into())),
    };
    let pipes = (|| {
        Ok((
            Pipe::new(child.stdout.take().ok_or("TOOL_FAILED")?)?,
            Pipe::new(child.stderr.take().ok_or("TOOL_FAILED")?)?,
        ))
    })();
    let (mut stdout, mut stderr) = match pipes {
        Ok(value) => value,
        Err(code) => {
            let _ = child.kill();
            let _ = child.wait();
            return Err(code);
        }
    };
    let started = Instant::now();
    let mut rows = Vec::new();
    let mut status = None;
    let mut stopped = None;
    let mut timed_out = false;
    let mut interrupted = false;
    let mut parse_failed = false;
    let mut consumed = 0;
    let mut scanned = 0;
    loop {
        stdout.drain(None);
        stderr.drain(Some(8192));
        while rows.len() <= limit {
            let end = stdout.bytes[scanned..]
                .iter()
                .position(|byte| *byte == b'\n')
                .map(|offset| scanned + offset);
            let end = match end {
                Some(end) => end + 1,
                None => {
                    scanned = stdout.bytes.len();
                    if !stdout.closed || consumed == stdout.bytes.len() {
                        break;
                    }
                    stdout.bytes.len()
                }
            };
            let line = String::from_utf8_lossy(&stdout.bytes[consumed..end]);
            consumed = end;
            scanned = end;
            if line.trim_end_matches(['\n', '\r']).is_empty() {
                continue;
            }
            match row(name, &line, cwd, Path::new(directory)) {
                Ok(Some(value)) => rows.push(value),
                Ok(None) => {}
                Err(()) => {
                    parse_failed = true;
                    break;
                }
            }
            if rows.len() > limit {
                break;
            }
        }
        if consumed != 0 {
            stdout.bytes.drain(..consumed);
            scanned -= consumed;
            consumed = 0;
        }
        if status.is_none() {
            match child.try_wait() {
                Ok(value) => status = value,
                Err(_) => {
                    parse_failed = true;
                }
            }
        }
        interrupted |= cancel.is_cancelled();
        timed_out |= started.elapsed() >= Duration::from_secs(30);
        if stopped.is_none() && (rows.len() > limit || interrupted || timed_out || parse_failed) {
            let _ = child.kill();
            stopped = Some(Instant::now());
        }
        if status.is_some() && stdout.closed && stderr.closed
            || stopped.is_some_and(|at| at.elapsed() >= Duration::from_secs(1))
        {
            break;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    // Even on cancellation/timeout, reap the owned process and drop both pipe handles.
    if status.is_none() {
        let _ = child.kill();
        status = child.wait().ok();
    }
    if interrupted {
        return Err("INTERRUPTED");
    }
    if timed_out {
        return Ok(error(
            "SEARCH_TIMEOUT",
            "Search timed out after 30 seconds. Consider using a more specific path or pattern."
                .into(),
        ));
    }
    let diagnostic = String::from_utf8_lossy(&stderr.bytes);
    if name == "grep"
        && status.as_ref().and_then(std::process::ExitStatus::code) == Some(2)
        && (diagnostic.contains("regex parse error") || diagnostic.contains("error parsing regex"))
    {
        return Ok(error(
            "INVALID_PATTERN",
            format!("Invalid regex pattern: {}", diagnostic.trim()),
        ));
    }
    if parse_failed
        || status
            .as_ref()
            .and_then(std::process::ExitStatus::code)
            .is_none_or(|code| ![0, 1, 2].contains(&code))
            && rows.len() <= limit
    {
        return Ok(error("SEARCH_FAILED", "Unable to complete search".into()));
    }
    let truncated = rows.len() > limit;
    rows.truncate(limit);
    let content = model_content(name, &rows, directory, truncated);
    let metadata = if name == "glob" {
        json!({"count":rows.len(),"truncated":truncated})
    } else {
        json!({"matches":rows.len(),"truncated":truncated})
    };
    Ok(SearchResult {
        output: json!(rows),
        content,
        is_error: false,
        error_type: "tool.execution",
        metadata,
    })
}

// Provisional placement guard only: checking existing ancestors does not make
// filesystem access race-resistant or implement external-directory permissions.
fn internal_target(target: &Path, directory: &Path) -> bool {
    if !target.starts_with(normalize(directory)) {
        return false;
    }
    let Ok(root) = std::fs::canonicalize(directory) else {
        return false;
    };
    let mut ancestor = target;
    loop {
        match std::fs::canonicalize(ancestor) {
            Ok(path) => return path.starts_with(&root),
            Err(error)
                if matches!(
                    error.kind(),
                    std::io::ErrorKind::NotFound | std::io::ErrorKind::NotADirectory
                ) =>
            {
                let Some(parent) = ancestor.parent() else {
                    return false;
                };
                ancestor = parent;
            }
            Err(_) => return false,
        }
    }
}

struct Pipe {
    reader: Box<dyn Read + Send>,
    bytes: Vec<u8>,
    closed: bool,
}
impl Pipe {
    fn new(reader: impl Read + AsRawFd + Send + 'static) -> Result<Self> {
        if unsafe { libc::fcntl(reader.as_raw_fd(), libc::F_SETFL, libc::O_NONBLOCK) } == -1 {
            return Err("TOOL_FAILED");
        }
        Ok(Self {
            reader: Box::new(reader),
            bytes: Vec::new(),
            closed: false,
        })
    }
    fn drain(&mut self, retained: Option<usize>) {
        for _ in 0..16 {
            let mut buffer = [0; 8192];
            match self.reader.read(&mut buffer) {
                Ok(0) => {
                    self.closed = true;
                    break;
                }
                Ok(count) => {
                    let count = retained.map_or(count, |limit| {
                        count.min(limit.saturating_sub(self.bytes.len()))
                    });
                    self.bytes.extend_from_slice(&buffer[..count]);
                }
                Err(value) if value.kind() == std::io::ErrorKind::WouldBlock => break,
                Err(value) if value.kind() == std::io::ErrorKind::Interrupted => continue,
                Err(_) => {
                    self.closed = true;
                    break;
                }
            }
        }
    }
}
fn normalize(path: &Path) -> PathBuf {
    let mut output = PathBuf::new();
    for part in path.components() {
        match part {
            Component::CurDir => {}
            Component::ParentDir => {
                output.pop();
            }
            _ => output.push(part),
        }
    }
    output
}
fn relative(path: &Path, directory: &Path) -> String {
    let path = path.components().collect::<Vec<_>>();
    let directory = directory.components().collect::<Vec<_>>();
    let common = path
        .iter()
        .zip(&directory)
        .take_while(|(a, b)| a == b)
        .count();
    let mut output = PathBuf::new();
    for _ in common..directory.len() {
        output.push("..");
    }
    for part in &path[common..] {
        output.push(part.as_os_str());
    }
    output.to_string_lossy().into_owned()
}
fn row(
    name: &str,
    line: &str,
    cwd: &Path,
    directory: &Path,
) -> std::result::Result<Option<Value>, ()> {
    if name == "glob" {
        return Ok(Some(
            json!({"path":relative(&normalize(&cwd.join(line.trim_end_matches(['\n', '\r']))), &normalize(directory)),"type":"file"}),
        ));
    }
    let value: Value = serde_json::from_str(line).map_err(|_| ())?;
    if value["type"] != "match" {
        return Ok(None);
    }
    let data = &value["data"];
    let path = data["path"]["text"].as_str().ok_or(())?;
    let text = data["lines"]["text"].as_str().ok_or(())?;
    let text = if text.encode_utf16().count() > 2000 {
        format!(
            "{}...",
            String::from_utf16_lossy(&text.encode_utf16().take(2000).collect::<Vec<_>>())
        )
    } else {
        text.to_owned()
    };
    let submatches = data["submatches"]
        .as_array()
        .ok_or(())?
        .iter()
        .take(100)
        .map(|item| json!({"text":item["match"]["text"],"start":item["start"],"end":item["end"]}))
        .collect::<Vec<_>>();
    Ok(Some(
        json!({"entry":{"path":relative(&normalize(&cwd.join(path)), &normalize(directory)),"type":"file"},"line":data["line_number"],"offset":data["absolute_offset"],"text":text,"submatches":submatches}),
    ))
}
fn model_content(name: &str, rows: &[Value], directory: &str, truncated: bool) -> String {
    let mut lines = Vec::new();
    if rows.is_empty() {
        lines.push(
            if name == "glob" {
                "No files found"
            } else {
                "No matches found"
            }
            .to_owned(),
        );
    }
    if name == "glob" {
        lines.extend(rows.iter().map(|row| {
            normalize(&Path::new(directory).join(row["path"].as_str().unwrap()))
                .to_string_lossy()
                .into_owned()
        }));
    } else if !rows.is_empty() {
        lines.push(format!("Found {} matches", rows.len()));
        let mut current = "";
        for row in rows {
            let path = row["entry"]["path"].as_str().unwrap();
            if path != current {
                if !current.is_empty() {
                    lines.push(String::new());
                }
                current = path;
                lines.push(format!(
                    "{}:",
                    normalize(&Path::new(directory).join(path)).display()
                ));
            }
            lines.push(format!(
                "  Line {}: {}",
                row["line"],
                row["text"].as_str().unwrap()
            ));
        }
    }
    if truncated {
        lines.push(String::new());
        lines.push(format!("(Results are truncated: showing first {} results. Consider using a more specific path or pattern.)", rows.len()));
    }
    lines.join("\n")
}
fn invalid() -> SearchResult {
    error("INVALID_ARGUMENTS", "Invalid search arguments".into())
}
fn error(code: &str, message: String) -> SearchResult {
    SearchResult {
        output: json!({"type":"error","code":code,"message":message}),
        content: message,
        is_error: true,
        error_type: "tool.execution",
        metadata: Value::Null,
    }
}
