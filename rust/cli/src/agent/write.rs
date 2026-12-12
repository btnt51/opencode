use serde_json::{json, Value};
use std::collections::HashMap;
use std::fs;
use std::path::{Component, Path, PathBuf};
use std::rc::Rc;
use std::sync::{Arc, Mutex, OnceLock, Weak};

pub(super) struct WriteResult {
    pub output: Value,
    pub content: String,
    pub is_error: bool,
    pub metadata: Value,
}

pub(super) fn tools() -> Vec<Value> {
    ["write", "edit"].map(|name| {
        let properties = if name == "write" {
            json!({"path":{"type":"string"},"content":{"type":"string"}})
        } else {
            json!({"path":{"type":"string"},"oldString":{"type":"string"},"newString":{"type":"string"},"replaceAll":{"type":"boolean"}})
        };
        let required = if name == "write" { vec!["path", "content"] } else { vec!["path", "oldString", "newString"] };
        json!({"type":"function","function":{"name":name,"description":if name == "write" { "Create or overwrite a UTF-8 file, creating missing parent directories." } else { "Replace unique exact text in a UTF-8 file; replaceAll replaces all nonoverlapping matches." },"parameters":{"type":"object","properties":properties,"required":required,"additionalProperties":false}}})
    }).to_vec()
}

pub(super) async fn execute(
    name: &str,
    args: &Value,
    directory: &str,
    formatter: bool,
    bridge: &Arc<tokio::sync::Mutex<super::Bridge>>,
    gate: &super::permission::Gate,
) -> super::Result<WriteResult> {
    if let Some(error) = validation(name, args) {
        return Ok(error);
    }
    let input = args["path"].as_str().unwrap();
    let path = normalize(&Path::new(directory).join(input));
    let resource = gate.resource(&path)?;
    let _guards = lock_paths(std::slice::from_ref(&path)).await;
    if gate
        .config
        .filesystem_policy
        .as_ref()
        .is_some_and(|profile| !profile.permits(&path))
    {
        return Ok(io_error(name, input));
    }
    let preview = mutate(name, args, directory, false);
    if preview.is_error
        && !["NO_MATCH", "MULTIPLE_MATCHES"]
            .iter()
            .any(|code| preview.output["code"] == *code)
    {
        return Ok(preview);
    }
    gate.authorize("edit", vec![resource], preview.metadata.clone())
        .await?;
    if preview.is_error {
        return Ok(preview);
    }
    // Permission prompts may suspend execution while filesystem entries change.
    if gate
        .config
        .filesystem_policy
        .as_ref()
        .is_some_and(|profile| !profile.permits(&path))
    {
        return Ok(io_error(name, input));
    }
    let before = if formatter && name == "edit" {
        fs::read(&path).ok()
    } else {
        None
    };
    let mut result = mutate(name, args, directory, true);
    if result.is_error || !formatter {
        return Ok(result);
    }
    let current = match fs::read(&path) {
        Ok(value) => value,
        Err(_) => return Ok(io_error(name, input)),
    };
    let required_bom = current.starts_with(b"\xef\xbb\xbf");
    let formatted = super::formatter::file(bridge, &path, directory).await?;
    if formatted || name == "edit" {
        let final_bytes = match fs::read(&path) {
            Ok(value) => value,
            Err(_) => return Ok(io_error(name, input)),
        };
        let decoded = String::from_utf8_lossy(&final_bytes);
        if formatted {
            let repaired = with_bom(&decoded, required_bom);
            if repaired.as_bytes() != final_bytes && fs::write(&path, repaired).is_err() {
                return Ok(io_error(name, input));
            }
        }
        if let Some(before) = before {
            let before = String::from_utf8_lossy(&before);
            let resource = result.output["files"][0]["file"].as_str().unwrap();
            let file = file_diff(
                resource,
                before.trim_start_matches('\u{feff}'),
                decoded.trim_start_matches('\u{feff}'),
            );
            result.output["files"] = json!([file]);
            result.metadata = json!({"files":[file]});
        }
    }
    Ok(result)
}

pub(super) async fn lock_paths(paths: &[PathBuf]) -> Vec<tokio::sync::OwnedMutexGuard<()>> {
    type MutationLock = tokio::sync::Mutex<()>;
    static LOCKS: OnceLock<Mutex<HashMap<PathBuf, Weak<MutationLock>>>> = OnceLock::new();
    let mut paths = paths.to_vec();
    paths.sort();
    paths.dedup();
    let locks = {
        let mut registry = LOCKS.get_or_init(Mutex::default).lock().unwrap();
        registry.retain(|_, lock| lock.strong_count() > 0);
        paths
            .into_iter()
            .map(|path| match registry.get(&path).and_then(Weak::upgrade) {
                Some(lock) => lock,
                None => {
                    let lock = Arc::new(MutationLock::new(()));
                    registry.insert(path, Arc::downgrade(&lock));
                    lock
                }
            })
            .collect::<Vec<_>>()
    };
    let mut guards = Vec::new();
    for lock in locks {
        guards.push(lock.lock_owned().await);
    }
    guards
}

fn validation(name: &str, args: &Value) -> Option<WriteResult> {
    if !args.is_object()
        || args["path"].as_str().is_none()
        || (if name == "write" {
            &["content"][..]
        } else {
            &["oldString", "newString"][..]
        })
        .iter()
        .any(|key| args[*key].as_str().is_none())
        || name == "edit"
            && args
                .get("replaceAll")
                .is_some_and(|value| !value.is_boolean())
    {
        return Some(error("INVALID_ARGUMENTS", "Invalid write arguments".into()));
    }
    if name == "edit" && args["oldString"] == args["newString"] {
        return Some(error(
            "NO_CHANGES",
            "No changes to apply: oldString and newString are identical.".into(),
        ));
    }
    if name == "edit" && args["oldString"] == "" {
        return Some(error(
            "EMPTY_OLD_STRING",
            "oldString must not be empty. Use write to create or overwrite a file.".into(),
        ));
    }
    None
}
fn mutate(name: &str, args: &Value, directory: &str, commit: bool) -> WriteResult {
    let input = args["path"].as_str().unwrap();
    let path = normalize(&Path::new(directory).join(input));
    let root = normalize(Path::new(directory));
    let resource = path
        .strip_prefix(&root)
        .unwrap_or(&path)
        .to_string_lossy()
        .into_owned();
    let current = match fs::metadata(&path) {
        Ok(metadata) if metadata.is_file() => match fs::read(&path) {
            Ok(value) => Some(value),
            Err(_) => return io_error(name, input),
        },
        Ok(_) => return io_error(name, input),
        Err(value) if value.kind() == std::io::ErrorKind::NotFound => None,
        Err(_) => return io_error(name, input),
    };
    if name == "write" {
        let content = args["content"].as_str().unwrap();
        let bom = current
            .as_ref()
            .is_some_and(|bytes| bytes.starts_with(b"\xef\xbb\xbf"))
            || content.starts_with('\u{feff}');
        if commit
            && (fs::create_dir_all(path.parent().unwrap()).is_err()
                || fs::write(&path, with_bom(content, bom)).is_err())
        {
            return io_error(name, input);
        }
        return WriteResult {
            output: json!({"operation":"write","target":path.to_string_lossy(),"resource":resource,"existed":current.is_some()}),
            content: format!(
                "{} file successfully: {resource}",
                if current.is_some() {
                    "Wrote"
                } else {
                    "Created"
                }
            ),
            is_error: false,
            metadata: if commit {
                Value::Null
            } else {
                let before = current
                    .as_ref()
                    .map(|bytes| {
                        String::from_utf8_lossy(bytes)
                            .trim_start_matches('\u{feff}')
                            .to_owned()
                    })
                    .unwrap_or_default();
                let mut file =
                    file_diff(&resource, &before, content.trim_start_matches('\u{feff}'));
                file["status"] = json!(if current.is_some() {
                    "modified"
                } else {
                    "added"
                });
                json!({"files":[file]})
            },
        };
    }
    let Some(current) = current else {
        return error("NOT_FOUND", format!("File not found: {input}"));
    };
    let decoded = String::from_utf8_lossy(&current);
    let source = decoded.trim_start_matches('\u{feff}');
    let ending = if source.contains("\r\n") {
        "\r\n"
    } else {
        "\n"
    };
    let old = args["oldString"]
        .as_str()
        .unwrap()
        .replace("\r\n", "\n")
        .replace('\n', ending);
    let new = args["newString"]
        .as_str()
        .unwrap()
        .replace("\r\n", "\n")
        .replace('\n', ending);
    let exact = occurrences(source, &old);
    let matches = if !exact.is_empty() {
        exact
    } else {
        let unicode = normalized_occurrences(source, &old);
        if !unicode.is_empty() {
            unicode
        } else {
            line_occurrences(source, &old)
        }
    };
    if matches.is_empty() {
        return error("NO_MATCH", format!("Could not find oldString in {input}. It must match exactly, including whitespace and indentation."));
    }
    if matches.len() > 1 && args["replaceAll"] != true {
        return error("MULTIPLE_MATCHES", format!("Found {} matches for oldString, but expected exactly one. Add more surrounding context to make oldString unique, or set replaceAll to true to replace every occurrence.", matches.len()));
    }
    let mut replaced = String::new();
    let mut cursor = 0;
    for (start, end) in &matches {
        replaced.push_str(&source[cursor..*start]);
        replaced.push_str(&new);
        cursor = *end;
    }
    replaced.push_str(&source[cursor..]);
    let bom = decoded.starts_with('\u{feff}') || replaced.starts_with('\u{feff}');
    let formatted = replaced.trim_start_matches('\u{feff}');
    let file = file_diff(&resource, source, formatted);
    if commit && fs::write(&path, with_bom(formatted, bom)).is_err() {
        return io_error(name, input);
    }
    WriteResult {
        output: json!({"files":[file],"replacements":matches.len()}),
        content: format!(
            "Edited {resource} ({} replacement{})",
            matches.len(),
            if matches.len() == 1 { "" } else { "s" }
        ),
        is_error: false,
        metadata: json!({"files":[file]}),
    }
}

pub(super) fn normalize(path: &Path) -> PathBuf {
    let mut result = PathBuf::new();
    for part in path.components() {
        match part {
            Component::CurDir => {}
            Component::ParentDir => {
                result.pop();
            }
            _ => result.push(part),
        }
    }
    result
}
pub(super) fn with_bom(text: &str, bom: bool) -> String {
    format!(
        "{}{}",
        if bom { "\u{feff}" } else { "" },
        text.trim_start_matches('\u{feff}')
    )
}
fn occurrences(source: &str, old: &str) -> Vec<(usize, usize)> {
    source
        .match_indices(old)
        .map(|(start, value)| (start, start + value.len()))
        .collect()
}
pub(super) fn normalize_char(value: char) -> char {
    match value {
        '‘' | '’' | '‚' | '‛' => '\'',
        '“' | '”' | '„' | '‟' => '"',
        '‐' | '‑' | '‒' | '–' | '—' | '―' | '−' => '-',
        '\u{a0}' | '\u{2002}'..='\u{200a}' | '\u{202f}' | '\u{205f}' | '\u{3000}' => ' ',
        _ => value,
    }
}
fn normalized_occurrences(source: &str, old: &str) -> Vec<(usize, usize)> {
    let mut offsets = Vec::new();
    let mut normalized = String::new();
    for (offset, value) in source.char_indices() {
        offsets.push((normalized.len(), offset));
        normalized.push(normalize_char(value));
    }
    offsets.push((normalized.len(), source.len()));
    let old = old.chars().map(normalize_char).collect::<String>();
    occurrences(&normalized, &old)
        .into_iter()
        .map(|(start, end)| {
            (
                offsets[offsets.binary_search_by_key(&start, |item| item.0).unwrap()].1,
                offsets[offsets.binary_search_by_key(&end, |item| item.0).unwrap()].1,
            )
        })
        .collect()
}
fn line_occurrences(source: &str, old: &str) -> Vec<(usize, usize)> {
    let trailing = old.ends_with('\n');
    let expected = old
        .strip_suffix('\n')
        .unwrap_or(old)
        .split('\n')
        .map(trim_normalized)
        .collect::<Vec<_>>();
    let mut offset = 0;
    let lines = source
        .split_inclusive('\n')
        .map(|text| {
            let start = offset;
            offset += text.len();
            (start, offset, text.strip_suffix('\n').unwrap_or(text))
        })
        .collect::<Vec<_>>();
    let mut matches = Vec::new();
    for (index, line) in lines.iter().enumerate() {
        let Some(actual) = lines.get(index..index + expected.len()) else {
            continue;
        };
        if actual
            .iter()
            .zip(&expected)
            .any(|(item, expected)| trim_normalized(item.2) != *expected)
        {
            continue;
        }
        let last = actual.last().unwrap();
        if trailing && !source[..last.1].ends_with('\n') {
            continue;
        }
        let end = if trailing {
            last.1
        } else {
            last.0 + last.2.strip_suffix('\r').unwrap_or(last.2).len()
        };
        if matches
            .last()
            .is_some_and(|previous: &(usize, usize)| previous.1 > line.0)
        {
            continue;
        }
        matches.push((line.0, end));
    }
    matches
}
fn trim_normalized(text: &str) -> String {
    text.trim_end_matches(|value: char| value.is_whitespace() || value == '\u{feff}')
        .chars()
        .map(normalize_char)
        .collect()
}

#[derive(Clone)]
struct DiffPath {
    old: isize,
    last: Option<Rc<Change>>,
}
struct Change {
    kind: char,
    count: usize,
    previous: Option<Rc<Change>>,
}
impl DiffPath {
    fn push(&mut self, kind: char, count: usize) {
        if count == 0 {
            return;
        }
        self.last = Some(Rc::new(match &self.last {
            Some(last) if last.kind == kind => Change {
                kind,
                count: last.count + count,
                previous: last.previous.clone(),
            },
            _ => Change {
                kind,
                count,
                previous: self.last.clone(),
            },
        }));
    }
    fn common(&mut self, before: &[&str], after: &[&str], diagonal: isize) -> isize {
        let mut new = self.old - diagonal;
        let mut count = 0;
        while self.old + 1 < before.len() as isize
            && new + 1 < after.len() as isize
            && before[(self.old + 1) as usize] == after[(new + 1) as usize]
        {
            self.old += 1;
            new += 1;
            count += 1;
        }
        self.push(' ', count);
        new
    }
}
// Myers frontier and tie-breaking mirror the source line differ. Persistent components
// share path prefixes, so matching long files does not require a quadratic LCS table.
fn diff_lines<'a>(before: &[&'a str], after: &[&'a str]) -> Vec<(char, &'a str)> {
    let max = before.len() + after.len();
    let center = max + 1;
    let mut best = vec![None; max * 2 + 3];
    let mut initial = DiffPath {
        old: -1,
        last: None,
    };
    let new = initial.common(before, after, 0);
    let mut finished = (initial.old + 1 == before.len() as isize
        && new + 1 == after.len() as isize)
        .then_some(initial.clone());
    best[center] = Some(initial);
    let mut min = -(max as isize);
    let mut upper = max as isize;
    'distance: for distance in 1..=max {
        if finished.is_some() {
            break;
        }
        let distance = distance as isize;
        let mut diagonal = min.max(-distance);
        while diagonal <= upper.min(distance) {
            let index = (center as isize + diagonal) as usize;
            let remove = best[index - 1].take();
            let add = best[index + 1].clone();
            let can_add = add.as_ref().is_some_and(|path| {
                let new = path.old - diagonal;
                new >= 0 && new < after.len() as isize
            });
            let can_remove = remove
                .as_ref()
                .is_some_and(|path| path.old + 1 < before.len() as isize);
            if !can_add && !can_remove {
                best[index] = None;
                diagonal += 2;
                continue;
            }
            let mut path = if !can_remove
                || can_add && remove.as_ref().unwrap().old < add.as_ref().unwrap().old
            {
                let mut path = add.unwrap();
                path.push('+', 1);
                path
            } else {
                let mut path = remove.unwrap();
                path.old += 1;
                path.push('-', 1);
                path
            };
            let new = path.common(before, after, diagonal);
            if path.old + 1 == before.len() as isize && new + 1 == after.len() as isize {
                finished = Some(path);
                break 'distance;
            }
            if path.old + 1 >= before.len() as isize {
                upper = upper.min(diagonal - 1);
            }
            if new + 1 >= after.len() as isize {
                min = min.max(diagonal + 1);
            }
            best[index] = Some(path);
            diagonal += 2;
        }
    }
    let mut components = Vec::new();
    let mut last = finished.unwrap().last;
    while let Some(component) = last {
        last = component.previous.clone();
        components.push(component);
    }
    components.reverse();
    let mut old = 0;
    let mut new = 0;
    let mut rows = Vec::new();
    for component in components {
        let tokens = if component.kind == '-' {
            &before[old..old + component.count]
        } else {
            &after[new..new + component.count]
        };
        rows.extend(tokens.iter().map(|text| (component.kind, *text)));
        if component.kind != '+' {
            old += component.count;
        }
        if component.kind != '-' {
            new += component.count;
        }
    }
    rows
}
pub(super) fn file_diff(resource: &str, before: &str, after: &str) -> Value {
    let before = before.split_inclusive('\n').collect::<Vec<_>>();
    let after = after.split_inclusive('\n').collect::<Vec<_>>();
    let rows = diff_lines(&before, &after);
    let changes = rows
        .iter()
        .enumerate()
        .filter_map(|(index, (kind, _))| (*kind != ' ').then_some(index))
        .collect::<Vec<_>>();
    let mut ranges: Vec<(usize, usize)> = Vec::new();
    for change in changes {
        if let Some(last) = ranges.last_mut().filter(|last| change <= last.1 + 9) {
            last.1 = change;
        } else {
            ranges.push((change, change));
        }
    }
    let mut patch = format!("Index: {resource}\n===================================================================\n--- {resource}\n+++ {resource}\n");
    for (first, last) in ranges {
        let start = first.saturating_sub(4);
        let end = (last + 5).min(rows.len());
        let old_start = rows[..start]
            .iter()
            .filter(|(kind, _)| *kind != '+')
            .count()
            + 1;
        let new_start = rows[..start]
            .iter()
            .filter(|(kind, _)| *kind != '-')
            .count()
            + 1;
        let old_count = rows[start..end]
            .iter()
            .filter(|(kind, _)| *kind != '+')
            .count();
        let new_count = rows[start..end]
            .iter()
            .filter(|(kind, _)| *kind != '-')
            .count();
        patch.push_str(&format!(
            "@@ -{},{} +{},{} @@\n",
            old_start - usize::from(old_count == 0),
            old_count,
            new_start - usize::from(new_count == 0),
            new_count
        ));
        for (kind, line) in &rows[start..end] {
            patch.push(*kind);
            patch.push_str(line.strip_suffix('\n').unwrap_or(line));
            patch.push('\n');
            if !line.ends_with('\n') {
                patch.push_str("\\ No newline at end of file\n");
            }
        }
    }
    json!({"file":resource,"patch":patch,"status":"modified","additions":rows.iter().filter(|(kind, _)| *kind == '+').count(),"deletions":rows.iter().filter(|(kind, _)| *kind == '-').count()})
}
fn io_error(name: &str, input: &str) -> WriteResult {
    error("IO_ERROR", format!("Unable to {name} {input}"))
}
fn error(code: &str, message: String) -> WriteResult {
    WriteResult {
        output: json!({"type":"error","code":code,"message":message}),
        content: message,
        is_error: true,
        metadata: Value::Null,
    }
}
