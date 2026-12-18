use icu_collator::Collator;
use icu_locale_core::locale;
use reqwest::Url;
use serde_json::{json, Value};
use std::fs;
use std::path::{Component, Path, PathBuf};

pub(super) struct Policy {
    roots: Vec<PathBuf>,
}
impl Policy {
    pub(super) fn load(directory: &str) -> super::Result<Option<Self>> {
        let Some(path) = std::env::var_os("OPENCODE_CONFIG") else {
            return Ok(None);
        };
        let root = fs::canonicalize(directory).map_err(|_| "INVALID_ARGUMENTS")?;
        let Ok(path) = fs::canonicalize(path) else {
            return Ok(None);
        };
        if path.starts_with(&root) {
            return Ok(None);
        }
        let Ok(content) = fs::read_to_string(path) else {
            return Ok(None);
        };
        let Some(document) = crate::plugin_config::parse_jsonc(&content) else {
            return Ok(None);
        };
        let sandbox = &document["sandbox"];
        if sandbox["enabled"] != true || sandbox.get("filesystem").is_none() {
            return Ok(None);
        }
        let mut roots = vec![root];
        for path in sandbox["filesystem"]["read"]
            .as_array()
            .ok_or("INVALID_ARGUMENTS")?
        {
            let path = Path::new(path.as_str().ok_or("INVALID_ARGUMENTS")?);
            if !path.is_absolute() {
                return Err("INVALID_ARGUMENTS");
            }
            let path = fs::canonicalize(path).map_err(|_| "INVALID_ARGUMENTS")?;
            if !path.is_dir() {
                return Err("INVALID_ARGUMENTS");
            }
            roots.push(path);
        }
        Ok(Some(Self { roots }))
    }
    fn resolve(&self, path: &Path) -> Option<PathBuf> {
        let path = fs::canonicalize(path).ok()?;
        self.roots
            .iter()
            .any(|root| path.starts_with(root))
            .then_some(path)
    }
}

pub(super) struct ReadResult {
    pub output: Value,
    pub content: String,
    pub is_error: bool,
}

pub(super) fn tool() -> Value {
    json!({"type":"function","function":{"name":"read","description":"Read a text file or directory. Lines and entries are 1-based. Use offset and limit to read a page.","parameters":{"type":"object","properties":{"path":{"type":"string"},"offset":{"type":"integer","minimum":0},"limit":{"type":"integer","minimum":0}},"required":["path"],"additionalProperties":false}}})
}

pub(super) async fn execute(
    args: &Value,
    directory: &str,
    gate: &super::permission::Gate,
) -> super::Result<ReadResult> {
    if args.as_object().is_none_or(|object| {
        args["path"].as_str().is_none()
            || ["offset", "limit"].iter().any(|key| {
                object
                    .get(*key)
                    .is_some_and(|value| value.as_u64().is_none())
            })
    }) {
        return Ok(error("INVALID_ARGUMENTS", "Invalid read arguments".into()));
    }
    let path = normalize(&Path::new(directory).join(args["path"].as_str().unwrap()));
    let mut resolved = args.clone();
    if let Some(policy) = &gate.config.read_policy {
        let Some(path) = policy.resolve(&path) else {
            return Ok(error(
                "READ_FAILED",
                format!("Unable to read {}", args["path"].as_str().unwrap()),
            ));
        };
        resolved["path"] = json!(path);
    }
    gate.authorize("read", vec![gate.resource(&path)?], Value::Null)
        .await?;
    Ok(read(&resolved, directory))
}

fn read(args: &Value, directory: &str) -> ReadResult {
    let object = args.as_object().unwrap();
    let input = args["path"].as_str().unwrap();
    let path = normalize(&Path::new(directory).join(input));
    let root = normalize(Path::new(directory));
    let resource = path
        .strip_prefix(&root)
        .unwrap_or(&path)
        .to_string_lossy()
        .into_owned();
    let offset = args["offset"].as_u64().unwrap_or(1).max(1);
    let limit = args["limit"]
        .as_u64()
        .filter(|value| *value != 0)
        .unwrap_or(2000)
        .min(2000) as usize;
    let metadata = match fs::metadata(&path) {
        Ok(value) => value,
        Err(value) => return io_error(value, input),
    };
    if metadata.is_dir() {
        let listing = match fs::read_dir(&path) {
            Ok(value) => value,
            Err(value) => return io_error(value, input),
        };
        let mut entries = Vec::new();
        for entry in listing {
            let entry = match entry {
                Ok(value) => value,
                Err(value) => return io_error(value, input),
            };
            let kind = match entry.file_type() {
                Ok(value) => value,
                Err(value) => return io_error(value, input),
            };
            let kind = if kind.is_symlink() {
                "symlink"
            } else if kind.is_dir() {
                "directory"
            } else if kind.is_file() {
                "file"
            } else {
                continue;
            };
            let name = format!(
                "{}{}",
                entry.file_name().to_string_lossy(),
                if kind == "directory" { "/" } else { "" }
            );
            entries.push((name, kind));
        }
        let collator = match Collator::try_new(locale!("en-US").into(), Default::default()) {
            Ok(value) => value,
            Err(_) => return error("READ_FAILED", format!("Unable to read {input}")),
        };
        entries.sort_by(|a, b| {
            (a.1 != "directory")
                .cmp(&(b.1 != "directory"))
                .then_with(|| collator.compare(&a.0, &b.0))
        });
        let start = usize::try_from(offset - 1)
            .unwrap_or(usize::MAX)
            .min(entries.len());
        let selected = &entries[start..start.saturating_add(limit).min(entries.len())];
        let truncated = start + selected.len() < entries.len();
        let mut output = json!({"type":"list-page","entries":selected.iter().map(|(path, kind)| json!({"path":path,"type":kind})).collect::<Vec<_>>(),"truncated":truncated});
        let mut content = if selected.is_empty() {
            format!("Read directory {input}, 0 entries")
        } else {
            format!(
                "Read directory {input}, entries {offset}-{}",
                offset + selected.len() as u64 - 1
            )
        };
        for (name, _) in selected {
            content.push('\n');
            content.push_str(name);
        }
        if truncated {
            continuation(&mut output, &mut content, offset + selected.len() as u64);
        }
        return success(output, content);
    }
    // Inspect the kind before opening, so named pipes and devices cannot block a read.
    if !metadata.is_file() {
        return error(
            "UNSUPPORTED_TYPE",
            format!("Path is not a file or directory: {resource}"),
        );
    }
    let bytes = match fs::read(&path) {
        Ok(value) => value,
        Err(value) => return io_error(value, input),
    };
    if bytes.starts_with(b"\x89PNG\r\n\x1a\n")
        || bytes.starts_with(b"\xff\xd8\xff")
        || bytes.starts_with(b"GIF87a")
        || bytes.starts_with(b"GIF89a")
        || bytes.starts_with(b"%PDF-")
        || (bytes.starts_with(b"RIFF") && bytes.get(8..12) == Some(b"WEBP"))
    {
        return error(
            "UNSUPPORTED_MEDIA",
            format!("Unsupported media file: {resource}"),
        );
    }
    let decoded = String::from_utf8_lossy(&bytes);
    let text = decoded.strip_prefix('\u{feff}').unwrap_or(&decoded);
    let mime = mime(&path);
    let paged =
        bytes.len() > 50 * 1024 || object.contains_key("offset") || object.contains_key("limit");
    if !paged {
        if bytes.contains(&0) {
            return error(
                "BINARY_FILE",
                format!("Cannot read binary file: {resource}"),
            );
        }
        let content = text.split('\n').map(clamp).collect::<Vec<_>>().join("\n");
        let output = json!({"type":"file","uri":Url::from_file_path(&path).unwrap().as_str(),"name":path.file_name().unwrap_or_default().to_string_lossy(),"content":content,"encoding":"utf8","mime":mime});
        let lines = if content.is_empty() {
            Vec::new()
        } else {
            content
                .strip_suffix('\n')
                .unwrap_or(&content)
                .split('\n')
                .collect()
        };
        return success(output, model_file(input, 1, &lines));
    }
    let mut available = text.split('\n').collect::<Vec<_>>();
    if available.last() == Some(&"") {
        available.pop();
    }
    let start = usize::try_from(offset - 1)
        .unwrap_or(usize::MAX)
        .min(available.len());
    let mut selected = Vec::new();
    let mut size = 0;
    for line in available.iter().skip(start) {
        let line = clamp(line.strip_suffix('\r').unwrap_or(line));
        let length = line.len() + usize::from(!selected.is_empty());
        if selected.len() >= limit || size + length > 50 * 1024 {
            break;
        }
        size += length;
        selected.push(line);
    }
    let consumed = start + selected.len();
    // Binary detection follows the source's consumed prefix, including skipped lines.
    let checked = bytes
        .split_inclusive(|byte| *byte == b'\n')
        .take(consumed)
        .map(<[u8]>::len)
        .sum::<usize>();
    if bytes[..checked.min(bytes.len())].contains(&0) {
        return error(
            "BINARY_FILE",
            format!("Cannot read binary file: {resource}"),
        );
    }
    if selected.is_empty() && offset != 1 {
        return error(
            "OFFSET_OUT_OF_RANGE",
            format!(
                "Offset {offset} is out of range for this file ({} {})",
                available.len(),
                if available.len() == 1 {
                    "line"
                } else {
                    "lines"
                }
            ),
        );
    }
    let truncated = consumed < available.len();
    let mut output = json!({"type":"text-page","content":selected.join("\n"),"mime":mime,"offset":offset,"truncated":truncated});
    let lines = if output["content"] == "" {
        Vec::new()
    } else {
        selected.iter().map(String::as_str).collect()
    };
    let mut content = model_file(input, offset, &lines);
    if truncated {
        continuation(&mut output, &mut content, offset + selected.len() as u64);
    }
    success(output, content)
}

fn normalize(path: &Path) -> PathBuf {
    let mut result = PathBuf::new();
    for part in path.components() {
        match part {
            Component::CurDir => {}
            Component::ParentDir => {
                result.pop();
            }
            _ => result.push(part.as_os_str()),
        }
    }
    result
}
fn clamp(line: &str) -> String {
    if line.encode_utf16().count() <= 2000 {
        return line.to_owned();
    }
    let units = line.encode_utf16().take(2000).collect::<Vec<_>>();
    format!(
        "{}... (line truncated to 2000 chars)",
        String::from_utf16_lossy(&units)
    )
}
fn mime(path: &Path) -> &'static str {
    match path
        .extension()
        .and_then(|value| value.to_str())
        .unwrap_or("")
        .to_ascii_lowercase()
        .as_str()
    {
        "txt" | "text" | "log" => "text/plain",
        "md" | "markdown" => "text/markdown",
        "json" => "application/json",
        "js" | "mjs" => "text/javascript",
        "ts" => "video/mp2t",
        "html" | "htm" => "text/html",
        "css" => "text/css",
        "csv" => "text/csv",
        "xml" => "application/xml",
        _ => "application/octet-stream",
    }
}
fn model_file(input: &str, offset: u64, lines: &[&str]) -> String {
    let mut content = if lines.is_empty() {
        format!("Read file {input}, 0 lines")
    } else {
        format!(
            "Read file {input}, lines {offset}-{}",
            offset + lines.len() as u64 - 1
        )
    };
    for (index, line) in lines.iter().enumerate() {
        content.push_str(&format!("\n{}: {line}", offset + index as u64));
    }
    content
}
fn continuation(output: &mut Value, content: &mut String, next: u64) {
    output["next"] = json!(next);
    content.push_str(&format!(
        "\n[Output truncated. Continue reading with offset: {next}]"
    ));
}
fn success(output: Value, content: String) -> ReadResult {
    ReadResult {
        output,
        content,
        is_error: false,
    }
}
fn error(code: &str, message: String) -> ReadResult {
    ReadResult {
        output: json!({"type":"error","code":code,"message":message}),
        content: message,
        is_error: true,
    }
}
fn io_error(value: std::io::Error, input: &str) -> ReadResult {
    if value.kind() == std::io::ErrorKind::NotFound {
        return error("NOT_FOUND", format!("File not found: {input}"));
    }
    error("READ_FAILED", format!("Unable to read {input}"))
}
