use super::{write, Bridge, Result};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Arc;

pub(super) struct PatchResult {
    pub output: Value,
    pub content: String,
    pub is_error: bool,
    pub metadata: Value,
}
pub(super) fn tool() -> Value {
    json!({"type":"function","function":{"name":"patch","description":"Apply add, delete, update and move hunks enclosed in *** Begin Patch and *** End Patch.","parameters":{"type":"object","properties":{"patchText":{"type":"string"}},"required":["patchText"],"additionalProperties":false}}})
}
#[derive(Clone)]
struct Chunk {
    old: Vec<String>,
    new: Vec<String>,
    context: Option<String>,
    eof: bool,
}
enum Hunk {
    Add {
        path: String,
        contents: String,
    },
    Delete {
        path: String,
    },
    Update {
        path: String,
        destination: Option<String>,
        chunks: Vec<Chunk>,
    },
}
impl Hunk {
    fn path(&self) -> &str {
        match self {
            Self::Add { path, .. } | Self::Delete { path } | Self::Update { path, .. } => path,
        }
    }
}
struct Target {
    path: PathBuf,
    resource: String,
}
struct Prepared {
    kind: &'static str,
    target: Target,
    destination: Option<Target>,
    content: String,
    before: String,
    after: String,
}
impl Prepared {
    fn final_target(&self) -> &Target {
        self.destination.as_ref().unwrap_or(&self.target)
    }
}

pub(super) async fn execute(
    args: &Value,
    directory: &str,
    formatter: bool,
    bridge: &Arc<tokio::sync::Mutex<Bridge>>,
    gate: &super::permission::Gate,
) -> Result<PatchResult> {
    let Some(text) = args
        .get("patchText")
        .and_then(Value::as_str)
        .filter(|_| args.is_object())
    else {
        return Ok(error("INVALID_ARGUMENTS", "Invalid patch arguments".into()));
    };
    if text.is_empty() {
        return Ok(error("INVALID_ARGUMENTS", "patchText is required".into()));
    }
    let hunks = match parse(text) {
        Ok(value) => value,
        Err(message) => {
            return Ok(error(
                "INVALID_PATCH",
                format!("patch verification failed: {message}"),
            ))
        }
    };
    if hunks.is_empty() {
        return Ok(error("EMPTY_PATCH", "patch rejected: empty patch".into()));
    }
    let locks = hunks
        .iter()
        .flat_map(|hunk| {
            let mut paths = vec![target(directory, hunk.path()).path];
            if let Hunk::Update {
                destination: Some(path),
                ..
            } = hunk
            {
                paths.push(target(directory, path).path);
            }
            paths
        })
        .collect::<Vec<_>>();
    for path in &locks {
        gate.resource(path)?;
    }
    let _guards = write::lock_paths(&locks).await;
    let prepared = match prepare(hunks, directory) {
        Ok(value) => value,
        Err(message) => return Ok(error("PREPARATION_FAILED", message)),
    };
    let files = prepared
        .iter()
        .map(|change| patch_file(change, None))
        .collect::<Vec<_>>();
    let mut resources = Vec::new();
    for change in &prepared {
        for target in std::iter::once(&change.target).chain(change.destination.iter()) {
            let resource = gate.resource(&target.path)?;
            if !resources.contains(&resource) {
                resources.push(resource);
            }
        }
    }
    gate.authorize("edit", resources.clone(), json!({"filepath":resources.join(", "),"files":files,"diff":files.iter().fold(String::new(), |mut diff, file| { diff.push_str(file["patch"].as_str().unwrap()); diff.push('\n'); diff })})).await?;
    let mut applied = Vec::new();
    for change in &prepared {
        let destination = change.final_target();
        let outcome = if change.kind == "delete" {
            remove(&change.target.path).map_err(|message| {
                format!("Failed to delete {}: {message}", change.target.resource)
            })
        } else {
            write_file(&destination.path, &change.content)
                .map_err(|message| format!("Failed to write {}: {message}", destination.resource))
                .and_then(|()| {
                    if change.destination.is_some() {
                        remove(&change.target.path).map_err(|message| {
                            format!(
                                "Wrote {} but failed to remove {}: {message}",
                                destination.resource, change.target.resource
                            )
                        })
                    } else {
                        Ok(())
                    }
                })
        };
        if let Err(message) = outcome {
            return Ok(error("APPLY_FAILED", completed(message, &applied)));
        }
        applied.push(json!({"type":change.kind,"resource":destination.resource,"target":destination.path.to_string_lossy()}));
    }
    let mut formatted = HashMap::new();
    for change in prepared.iter().filter(|change| change.kind != "delete") {
        let destination = change.final_target();
        if formatted.contains_key(&destination.path) {
            continue;
        }
        let current = match read_text(&destination.path) {
            Ok(value) => value,
            Err(message) => {
                return Ok(error(
                    "APPLY_FAILED",
                    completed(
                        format!("Failed to read {}: {message}", destination.path.display()),
                        &applied,
                    ),
                ))
            }
        };
        let body = current.trim_start_matches('\u{feff}');
        let success =
            formatter && super::formatter::file(bridge, &destination.path, directory).await?;
        let after = if success {
            let bytes = match read_text(&destination.path) {
                Ok(value) => value,
                Err(message) => {
                    return Ok(error(
                        "APPLY_FAILED",
                        completed(
                            format!("Failed to sync {}: {message}", destination.path.display()),
                            &applied,
                        ),
                    ))
                }
            };
            let synced = write::with_bom(&bytes, current.starts_with('\u{feff}'));
            if synced != bytes {
                if let Err(message) = write_file(&destination.path, &synced) {
                    return Ok(error(
                        "APPLY_FAILED",
                        completed(
                            format!("Failed to sync {}: {message}", destination.path.display()),
                            &applied,
                        ),
                    ));
                }
            }
            bytes.trim_start_matches('\u{feff}').to_owned()
        } else {
            body.to_owned()
        };
        formatted.insert(destination.path.clone(), after);
    }
    let files = prepared
        .iter()
        .map(|change| {
            patch_file(
                change,
                formatted
                    .get(&change.final_target().path)
                    .map(String::as_str),
            )
        })
        .collect::<Vec<_>>();
    let mut lines = vec!["Success. Updated the following files:".to_owned()];
    lines.extend(applied.iter().map(|item| {
        format!(
            "{} {}",
            match item["type"].as_str().unwrap() {
                "add" => "A",
                "delete" => "D",
                _ => "M",
            },
            item["resource"].as_str().unwrap()
        )
    }));
    Ok(PatchResult {
        output: json!({"applied":applied,"files":files}),
        content: lines.join("\n"),
        is_error: false,
        metadata: json!({"files":files}),
    })
}

fn prepare(hunks: Vec<Hunk>, directory: &str) -> std::result::Result<Vec<Prepared>, String> {
    let mut prepared = Vec::new();
    let mut updates: HashMap<PathBuf, String> = HashMap::new();
    for hunk in hunks {
        let target = target(directory, hunk.path());
        let change = match hunk {
            Hunk::Add { contents, .. } => {
                let content = if contents.is_empty() || contents.ends_with('\n') {
                    contents
                } else {
                    format!("{contents}\n")
                };
                let after = content.trim_start_matches('\u{feff}').to_owned();
                Prepared {
                    kind: "add",
                    target,
                    destination: None,
                    content,
                    before: String::new(),
                    after,
                }
            }
            Hunk::Delete { .. } => {
                let before = read_text(&target.path)
                    .map_err(|message| {
                        format!(
                            "patch verification failed: Failed to delete {}: {message}",
                            target.resource
                        )
                    })?
                    .trim_start_matches('\u{feff}')
                    .to_owned();
                Prepared {
                    kind: "delete",
                    target,
                    destination: None,
                    content: String::new(),
                    before,
                    after: String::new(),
                }
            }
            Hunk::Update {
                path,
                destination,
                chunks,
            } => {
                let original = match updates.get(&target.path) {
                    Some(content) => content.clone(),
                    None => read_text(&target.path).map_err(|message| format!("patch verification failed: Failed to read file to update {}: {message}", target.path.display()))?,
                };
                let before = original.trim_start_matches('\u{feff}').to_owned();
                let (after, bom) = derive(&path, &chunks, &original)
                    .map_err(|message| format!("patch verification failed: {message}"))?;
                let content = write::with_bom(&after, bom);
                let destination = destination
                    .as_ref()
                    .map(|path| self::target(directory, path));
                if destination.is_none() {
                    updates.insert(target.path.clone(), content.clone());
                }
                Prepared {
                    kind: "update",
                    target,
                    destination,
                    content,
                    before,
                    after,
                }
            }
        };
        prepared.push(change);
    }
    Ok(prepared)
}

fn parse(text: &str) -> std::result::Result<Vec<Hunk>, String> {
    let text = strip_heredoc(trim(text));
    let lines = text
        .split('\n')
        .map(|line| line.strip_suffix('\r').unwrap_or(line))
        .collect::<Vec<_>>();
    if lines.first().map(|line| trim(line)) != Some("*** Begin Patch") {
        return Err("The first line of the patch must be '*** Begin Patch'".into());
    }
    if lines.len() < 2 || lines.last().map(|line| trim(line)) != Some("*** End Patch") {
        return Err("The last line of the patch must be '*** End Patch'".into());
    }
    let end = lines.len() - 1;
    let mut index = 1;
    let mut hunks = Vec::new();
    while index < end {
        let header = trim(lines[index]);
        if index == 1
            && header
                .strip_prefix("*** Environment ID:")
                .is_some_and(|value| !trim(value).is_empty())
        {
            index += 1;
            continue;
        }
        if let Some(path) = header.strip_prefix("*** Add File: ") {
            let path = trim(path).to_owned();
            index += 1;
            let mut content = Vec::new();
            while index < end && !boundary(trim(lines[index])) {
                let Some(line) = lines[index].strip_prefix('+') else {
                    let line = trim(lines[index]);
                    return Err(invalid(index, &format!("Invalid Add File line for '{path}': expected a line starting with '+', got '{line}'")));
                };
                content.push(line);
                index += 1;
            }
            hunks.push(Hunk::Add {
                path,
                contents: content.join("\n"),
            });
            continue;
        }
        if let Some(path) = header.strip_prefix("*** Delete File: ") {
            let path = trim(path).to_owned();
            if index + 1 < end && !boundary(trim(lines[index + 1])) {
                let next = trim(lines[index + 1]);
                return Err(if next.starts_with("*** ") {
                    invalid_header(index + 1, next)
                } else {
                    invalid(index + 1, &format!("Unexpected line after Delete File '{path}': '{next}'. Delete hunks do not contain body lines"))
                });
            }
            hunks.push(Hunk::Delete { path });
            index += 1;
            continue;
        }
        if let Some(path) = header.strip_prefix("*** Update File: ") {
            let path = trim(path).to_owned();
            let hunk = index;
            index += 1;
            while lines
                .get(index)
                .is_some_and(|line| trim_end(line) == "*** End of File")
            {
                index += 1;
            }
            let mut destination = None;
            if let Some(line) = lines
                .get(index)
                .map(|line| trim_end(line))
                .filter(|line| *line == "*** Move to:" || line.starts_with("*** Move to: "))
            {
                let value = trim(line.strip_prefix("*** Move to:").unwrap());
                if value.is_empty() {
                    return Err(invalid(
                        index,
                        &format!("Move destination for '{path}' must not be empty"),
                    ));
                }
                destination = Some(value.to_owned());
                index += 1;
            }
            let chunks = parse_update(&lines, &mut index, end, &path, hunk)?;
            hunks.push(Hunk::Update {
                path,
                destination,
                chunks,
            });
            continue;
        }
        return Err(invalid_header(index, header));
    }
    Ok(hunks)
}
fn parse_update(
    lines: &[&str],
    index: &mut usize,
    end: usize,
    path: &str,
    hunk: usize,
) -> std::result::Result<Vec<Chunk>, String> {
    let mut chunks: Vec<Chunk> = Vec::new();
    let mut after_eof = false;
    while *index < end {
        let line = lines[*index];
        let update = trim_end(line);
        if after_eof {
            if update.is_empty() {
                *index += 1;
                continue;
            }
            if update == "@@" || update.starts_with("@@ ") {
                after_eof = false;
            } else if boundary(update) {
                break;
            } else {
                return Err(invalid(
                    *index,
                    &format!(
                        "Expected update hunk to start with a @@ context marker, got: '{line}'"
                    ),
                ));
            }
        }
        if update == "*** End of File" {
            if let Some(chunk) = chunks.last_mut() {
                if chunk.old.is_empty() && chunk.new.is_empty() {
                    return Err(invalid(*index, "Update hunk does not contain any lines"));
                }
                chunk.eof = true;
                after_eof = true;
            }
            *index += 1;
            continue;
        }
        if boundary(update) {
            break;
        }
        if update == "@@" || update.starts_with("@@ ") {
            if chunks
                .last()
                .is_some_and(|chunk| chunk.old.is_empty() && chunk.new.is_empty())
            {
                return Err(unexpected(*index, line));
            }
            chunks.push(Chunk {
                old: Vec::new(),
                new: Vec::new(),
                context: update.strip_prefix("@@ ").map(str::to_owned),
                eof: false,
            });
            *index += 1;
            continue;
        }
        if chunks.is_empty() {
            chunks.push(Chunk {
                old: Vec::new(),
                new: Vec::new(),
                context: None,
                eof: false,
            });
        }
        let chunk = chunks.last_mut().unwrap();
        if line.is_empty() {
            chunk.old.push(String::new());
            chunk.new.push(String::new());
        } else if let Some(value) = line.strip_prefix(' ') {
            chunk.old.push(value.to_owned());
            chunk.new.push(value.to_owned());
        } else if let Some(value) = line.strip_prefix('-') {
            chunk.old.push(value.to_owned());
        } else if let Some(value) = line.strip_prefix('+') {
            chunk.new.push(value.to_owned());
        } else {
            return Err(if !chunk.old.is_empty() || !chunk.new.is_empty() {
                invalid(
                    *index,
                    &format!(
                        "Expected update hunk to start with a @@ context marker, got: '{line}'"
                    ),
                )
            } else {
                unexpected(*index, line)
            });
        }
        *index += 1;
    }
    let Some(last) = chunks.last() else {
        return Err(invalid(
            hunk,
            &format!("Update file hunk for path '{path}' is empty"),
        ));
    };
    if last.old.is_empty() && last.new.is_empty() {
        return Err(if trim(lines[*index]) == "*** End Patch" {
            invalid(*index, "Update hunk does not contain any lines")
        } else {
            unexpected(*index, trim(lines[*index]))
        });
    }
    Ok(chunks)
}
fn boundary(line: &str) -> bool {
    line == "*** End Patch"
        || ["*** Add File: ", "*** Delete File: ", "*** Update File: "]
            .iter()
            .any(|header| line.starts_with(header))
}
fn invalid(index: usize, reason: &str) -> String {
    format!("Invalid hunk at line {}: {reason}", index + 1)
}
fn invalid_header(index: usize, line: &str) -> String {
    invalid(index, &format!("'{line}' is not a valid hunk header. Valid hunk headers: '*** Add File: {{path}}', '*** Delete File: {{path}}', '*** Update File: {{path}}'"))
}
fn unexpected(index: usize, line: &str) -> String {
    invalid(index, &format!("Unexpected line found in update hunk: '{line}'. Every line should start with ' ' (context line), '+' (added line), or '-' (removed line)"))
}
fn whitespace(value: char) -> bool {
    matches!(
        value,
        '\t' | '\n' | '\u{b}' | '\u{c}' | '\r' | ' ' | '\u{a0}' | '\u{1680}' | '\u{2000}'
            ..='\u{200a}'
                | '\u{2028}'
                | '\u{2029}'
                | '\u{202f}'
                | '\u{205f}'
                | '\u{3000}'
                | '\u{feff}'
    )
}
fn trim(value: &str) -> &str {
    value.trim_matches(whitespace)
}
fn trim_end(value: &str) -> &str {
    value.trim_end_matches(whitespace)
}
fn strip_heredoc(input: &str) -> &str {
    static HEREDOC: std::sync::OnceLock<regex::Regex> = std::sync::OnceLock::new();
    let expression = HEREDOC.get_or_init(|| {
        let space = r"[\t\n\x0b\x0c\r \x{a0}\x{1680}\x{2000}-\x{200a}\x{2028}\x{2029}\x{202f}\x{205f}\x{3000}\x{feff}]";
        regex::Regex::new(&format!(r#"(?s)^(?:cat{space}+)?<<(['"]?)([A-Za-z0-9_]+)(['"]?){space}*\n(.*?)\n([A-Za-z0-9_]+){space}*$"#)).unwrap()
    });
    let Some(captures) = expression.captures(input) else {
        return input;
    };
    if captures[1] != captures[3] || captures[2] != captures[5] {
        return input;
    }
    captures.get(4).unwrap().as_str()
}

fn derive(
    path: &str,
    chunks: &[Chunk],
    original: &str,
) -> std::result::Result<(String, bool), String> {
    let source = original.trim_start_matches('\u{feff}');
    let mut lines = source.split('\n').map(str::to_owned).collect::<Vec<_>>();
    if lines.last().is_some_and(String::is_empty) {
        lines.pop();
    }
    let mut replacements = Vec::new();
    let mut line_index = 0;
    for chunk in chunks {
        if let Some(context) = chunk.context.as_ref().filter(|value| !value.is_empty()) {
            line_index = seek(&lines, std::slice::from_ref(context), line_index, false)
                .ok_or_else(|| format!("Failed to find context '{context}' in {path}"))?
                + 1;
        }
        if chunk.old.is_empty() {
            replacements.push((lines.len(), 0, chunk.new.clone()));
            continue;
        }
        let mut old = chunk.old.as_slice();
        let mut new = chunk.new.as_slice();
        let mut found = seek(&lines, old, line_index, chunk.eof);
        if found.is_none() && old.last().is_some_and(String::is_empty) {
            old = &old[..old.len() - 1];
            if new.last().is_some_and(String::is_empty) {
                new = &new[..new.len() - 1];
            }
            found = seek(&lines, old, line_index, chunk.eof);
        }
        let Some(found) = found else {
            if chunk.old.iter().all(String::is_empty) {
                let expected = if chunk.old.len() == 1 {
                    "an expected blank line".to_owned()
                } else {
                    format!("{} consecutive blank lines", chunk.old.len())
                };
                return Err(format!("Failed to find {expected} in {path}"));
            }
            return Err(format!(
                "Failed to find expected lines in {path}:\n{}",
                chunk.old.join("\n")
            ));
        };
        replacements.push((found, old.len(), new.to_vec()));
        line_index = found + old.len();
    }
    replacements.sort_by_key(|item| item.0);
    for (start, remove, insert) in replacements.into_iter().rev() {
        lines.splice(start..start + remove, insert);
    }
    if lines.last().is_none_or(|value| !value.is_empty()) {
        lines.push(String::new());
    }
    let content = lines.join("\n");
    let bom = original.starts_with('\u{feff}') || content.starts_with('\u{feff}');
    Ok((content.trim_start_matches('\u{feff}').to_owned(), bom))
}
fn seek(lines: &[String], pattern: &[String], start: usize, eof: bool) -> Option<usize> {
    if pattern.is_empty() || pattern.len() > lines.len() {
        return None;
    }
    let last = lines.len() - pattern.len();
    if last < start {
        return None;
    }
    for mode in 0..4 {
        for offset in if eof { last..=last } else { start..=last } {
            if pattern.iter().enumerate().all(|(index, right)| {
                let left = lines[offset + index].as_str();
                match mode {
                    0 => left == right,
                    1 => trim_end(left) == trim_end(right),
                    2 => trim(left) == trim(right),
                    _ => trim(left)
                        .chars()
                        .map(write::normalize_char)
                        .eq(trim(right).chars().map(write::normalize_char)),
                }
            }) {
                return Some(offset);
            }
        }
    }
    None
}
fn target(directory: &str, input: &str) -> Target {
    let path = write::normalize(&Path::new(directory).join(input));
    let root = write::normalize(Path::new(directory));
    let resource = path
        .strip_prefix(root)
        .unwrap_or(&path)
        .to_string_lossy()
        .into_owned();
    Target { path, resource }
}
fn read_text(path: &Path) -> std::result::Result<String, String> {
    let metadata = fs::metadata(path).map_err(io_message)?;
    if !metadata.is_file() {
        return Err(if metadata.is_dir() {
            "path is a directory"
        } else {
            "path is other"
        }
        .into());
    }
    fs::read(path)
        .map(|bytes| String::from_utf8_lossy(&bytes).into_owned())
        .map_err(io_message)
}
fn io_message(error: std::io::Error) -> String {
    if error.kind() == std::io::ErrorKind::NotFound {
        "file does not exist".into()
    } else {
        error.to_string()
    }
}
fn write_file(path: &Path, content: &str) -> std::result::Result<(), String> {
    fs::create_dir_all(path.parent().unwrap())
        .and_then(|()| fs::write(path, content))
        .map_err(|error| error.to_string())
}
fn remove(path: &Path) -> std::result::Result<(), String> {
    match fs::symlink_metadata(path) {
        Ok(metadata) if metadata.is_dir() => fs::remove_dir_all(path).map_err(io_message),
        Ok(_) => fs::remove_file(path).map_err(io_message),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(error) => Err(io_message(error)),
    }
}
fn patch_file(change: &Prepared, after: Option<&str>) -> Value {
    let mut file = write::file_diff(
        &change.target.path.to_string_lossy(),
        &change.before,
        after
            .filter(|_| change.kind != "delete")
            .unwrap_or(&change.after),
    );
    file["file"] = json!(change.final_target().resource);
    file["status"] = json!(match change.kind {
        "add" => "added",
        "delete" => "deleted",
        _ => "modified",
    });
    let patch = file["patch"].as_str().unwrap();
    let lines = patch.split('\n').collect::<Vec<_>>();
    let content = |line: &str| {
        line.starts_with(['+', '-', ' ']) && !line.starts_with("---") && !line.starts_with("+++")
    };
    let indent = lines
        .iter()
        .filter(|line| content(line))
        .filter_map(|line| {
            let value = &line[1..];
            (!trim(value).is_empty())
                .then(|| value.chars().take_while(|value| whitespace(*value)).count())
        })
        .min()
        .unwrap_or(0);
    if indent > 0 {
        file["patch"] = json!(lines
            .iter()
            .map(|line| {
                if content(line) {
                    format!(
                        "{}{}",
                        &line[..1],
                        line[1..].chars().skip(indent).collect::<String>()
                    )
                } else {
                    (*line).to_owned()
                }
            })
            .collect::<Vec<_>>()
            .join("\n"));
    }
    file
}
fn completed(message: String, applied: &[Value]) -> String {
    if applied.is_empty() {
        return message;
    }
    format!(
        "{message}. Completed before failure: {}",
        applied
            .iter()
            .map(|item| item["resource"].as_str().unwrap())
            .collect::<Vec<_>>()
            .join(", ")
    )
}
fn error(code: &str, message: String) -> PatchResult {
    PatchResult {
        output: json!({"type":"error","code":code,"message":message}),
        content: message,
        is_error: true,
        metadata: Value::Null,
    }
}
