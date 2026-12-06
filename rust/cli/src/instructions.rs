use super::{
    instruction_json::{self, Json},
    params, Connection, Result, Value,
};
use rusqlite::OptionalExtension;
use serde_json::json;
use std::path::{Path, PathBuf};

pub(super) struct Profile {
    pub config: String,
    directory: PathBuf,
    home: PathBuf,
    root: PathBuf,
    git: bool,
}
impl Profile {
    pub fn resolve(
        mode: &str,
        explicit: Option<&str>,
        logical: bool,
        directory: &str,
    ) -> Result<Option<Self>> {
        if mode == "off" {
            return if explicit.is_none() {
                Ok(None)
            } else {
                Err("INVALID_ARGUMENTS")
            };
        }
        if mode != "v2" || !logical {
            return Err("INVALID_ARGUMENTS");
        }
        let home = std::env::var_os("OPENCODE_TEST_HOME")
            .or_else(|| std::env::var_os("HOME"))
            .map(PathBuf::from)
            .ok_or("INVALID_ARGUMENTS")?;
        let config = match explicit {
            Some(path) if Path::new(path).is_absolute() => PathBuf::from(path),
            Some(_) => return Err("INVALID_ARGUMENTS"),
            None => std::env::var_os("XDG_CONFIG_HOME")
                .map(PathBuf::from)
                .unwrap_or_else(|| {
                    std::env::var_os("HOME")
                        .map(PathBuf::from)
                        .unwrap_or_default()
                        .join(".config")
                })
                .join("opencode"),
        };
        if explicit.is_none() {
            std::fs::create_dir_all(&config).map_err(|_| "INVALID_ARGUMENTS")?;
        }
        if !config.is_dir() || std::fs::read_dir(&config).is_err() {
            return Err("INVALID_ARGUMENTS");
        }
        let config = std::fs::canonicalize(config).map_err(|_| "INVALID_ARGUMENTS")?;
        let directory = std::fs::canonicalize(directory).map_err(|_| "INVALID_ARGUMENTS")?;
        let home = std::fs::canonicalize(home).map_err(|_| "INVALID_ARGUMENTS")?;
        let root = directory
            .ancestors()
            .find(|path| path.join(".git").exists() || path.join(".hg").exists())
            .unwrap_or(&directory)
            .to_path_buf();
        let git = root.join(".git").exists();
        Ok(Some(Self {
            config: config.to_str().ok_or("INVALID_ARGUMENTS")?.into(),
            directory,
            home,
            root,
            git,
        }))
    }
}
pub(super) fn initialize(db: &Connection) -> Result<()> {
    db.execute_batch("CREATE TABLE IF NOT EXISTS instruction_entries(session TEXT NOT NULL,key TEXT NOT NULL,value TEXT NOT NULL,PRIMARY KEY(session,key)); CREATE TABLE IF NOT EXISTS instruction_blobs(hash TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE IF NOT EXISTS instruction_state(session TEXT PRIMARY KEY,state TEXT NOT NULL);")
        .map_err(|_| "STORAGE_FAILED")
}
fn discovery(profile: &Profile) -> Result<Value> {
    let mut files = Vec::new();
    let global = Path::new(&profile.config).join("AGENTS.md");
    match std::fs::read_to_string(&global) {
        Ok(content) => files.push(json!({"path":global,"content":content})),
        Err(error)
            if matches!(
                error.kind(),
                std::io::ErrorKind::NotFound | std::io::ErrorKind::PermissionDenied
            ) => {}
        Err(_) => return Err("INSTRUCTIONS_UNAVAILABLE"),
    }
    let stop = if profile.directory.starts_with(&profile.home) {
        &profile.home
    } else {
        &profile.root
    };
    for directory in profile.directory.ancestors() {
        let path = directory.join("AGENTS.md");
        if path != global {
            match std::fs::read_to_string(&path) {
                Ok(content) => files.push(json!({"path":path,"content":content})),
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(_) => return Err("INSTRUCTIONS_UNAVAILABLE"),
            }
        }
        if directory == stop {
            break;
        }
    }
    Ok(json!(files))
}
fn hash(raw: &str) -> String {
    ring::digest::digest(&ring::digest::SHA256, raw.as_bytes())
        .as_ref()
        .iter()
        .flat_map(|byte| {
            let digits = b"0123456789abcdef";
            [
                digits[(byte >> 4) as usize] as char,
                digits[(byte & 15) as usize] as char,
            ]
        })
        .collect()
}
fn date() -> Result<String> {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| "INSTRUCTIONS_UNAVAILABLE")?
        .as_secs() as libc::time_t;
    let mut local = std::mem::MaybeUninit::<libc::tm>::uninit();
    // localtime_r writes an owned tm and respects the process's local timezone.
    let local = unsafe {
        if libc::localtime_r(&now, local.as_mut_ptr()).is_null() {
            return Err("INSTRUCTIONS_UNAVAILABLE");
        }
        local.assume_init()
    };
    let weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    let months = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ];
    Ok(format!(
        "{} {} {:02} {}",
        weekdays[local.tm_wday as usize],
        months[local.tm_mon as usize],
        local.tm_mday,
        local.tm_year + 1900
    ))
}
fn discovery_delta(prior: Option<&Value>, value: &Value) -> Result<String> {
    let empty = Vec::new();
    let old = prior.and_then(Value::as_array).unwrap_or(&empty);
    let new = value.as_array().ok_or("STORAGE_FAILED")?;
    let mut blocks = old
        .iter()
        .filter(|file| !new.iter().any(|current| current["path"] == file["path"]))
        .map(|file| {
            Ok(format!(
                "The instructions from {} no longer apply.",
                file["path"].as_str().ok_or("STORAGE_FAILED")?
            ))
        })
        .collect::<Result<Vec<_>>>()?;
    blocks.extend(
        new.iter()
            .filter(|file| !old.iter().any(|previous| previous["path"] == file["path"]))
            .map(|file| {
                file_block(file).map(|block| format!("New instructions apply from:\n{block}"))
            })
            .collect::<Result<Vec<_>>>()?,
    );
    for file in new {
        let Some(previous) = old.iter().find(|previous| previous["path"] == file["path"]) else {
            continue;
        };
        if file["content"] == previous["content"] {
            continue;
        }
        let replacement = format!("The instructions changed:\n{}", file_block(file)?);
        let patch = patch(
            previous["content"].as_str().ok_or("STORAGE_FAILED")?,
            file["content"].as_str().ok_or("STORAGE_FAILED")?,
        );
        let diff = format!(
            "The instructions from {} changed. Here's the diff:\n```diff\n{}\n```",
            file["path"].as_str().ok_or("STORAGE_FAILED")?,
            patch.trim_end_matches(|character: char| matches!(character, '\u{0009}'..='\u{000d}' | ' ' | '\u{00a0}' | '\u{1680}' | '\u{2000}'..='\u{200a}' | '\u{2028}' | '\u{2029}' | '\u{202f}' | '\u{205f}' | '\u{3000}' | '\u{feff}'))
        );
        blocks.push(
            if diff.encode_utf16().count() < replacement.encode_utf16().count() {
                diff
            } else {
                replacement
            },
        );
    }
    Ok(blocks.join("\n\n"))
}
/*
The line diff and patch algorithm below is ported from diff 5.2.2.
BSD 3-Clause License

Copyright (c) 2009-2015, Kevin Decker <kpdecker@gmail.com>
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.
3. Neither the name of the copyright holder nor the names of its
   contributors may be used to endorse or promote products derived from
   this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
*/
#[derive(Clone)]
struct DiffPath {
    old: isize,
    components: Vec<(char, usize)>,
}
fn extend(path: &mut DiffPath, kind: char, count: usize) {
    if count == 0 {
        return;
    }
    if let Some(last) = path.components.last_mut().filter(|last| last.0 == kind) {
        last.1 += count;
    } else {
        path.components.push((kind, count));
    }
}
fn common(path: &mut DiffPath, diagonal: isize, old: &[&str], new: &[&str]) -> isize {
    let mut next = path.old - diagonal;
    let mut count = 0;
    while next + 1 < new.len() as isize
        && path.old + 1 < old.len() as isize
        && new[(next + 1) as usize] == old[(path.old + 1) as usize]
    {
        next += 1;
        path.old += 1;
        count += 1;
    }
    extend(path, ' ', count);
    next
}
fn line_diff(old: &str, new: &str) -> Vec<(char, Vec<String>)> {
    let old = old.split_inclusive('\n').collect::<Vec<_>>();
    let new = new.split_inclusive('\n').collect::<Vec<_>>();
    let mut initial = DiffPath {
        old: -1,
        components: Vec::new(),
    };
    let next = common(&mut initial, 0, &old, &new);
    let mut best = std::collections::BTreeMap::from([(0, initial.clone())]);
    let mut result = initial;
    if result.old + 1 < old.len() as isize || next + 1 < new.len() as isize {
        'search: for distance in 1..=old.len() + new.len() {
            for diagonal in (-(distance as isize)..=distance as isize).step_by(2) {
                let remove = best.remove(&(diagonal - 1));
                let add = best.get(&(diagonal + 1));
                let can_add = add.is_some_and(|path| {
                    path.old - diagonal >= 0 && path.old - diagonal < new.len() as isize
                });
                let can_remove = remove
                    .as_ref()
                    .is_some_and(|path| path.old + 1 < old.len() as isize);
                if !can_add && !can_remove {
                    best.remove(&diagonal);
                    continue;
                }
                let mut path = if !can_remove
                    || can_add && remove.as_ref().unwrap().old + 1 < add.unwrap().old
                {
                    let mut path = add.unwrap().clone();
                    extend(&mut path, '+', 1);
                    path
                } else {
                    let mut path = remove.unwrap();
                    path.old += 1;
                    extend(&mut path, '-', 1);
                    path
                };
                let next = common(&mut path, diagonal, &old, &new);
                if path.old + 1 >= old.len() as isize && next + 1 >= new.len() as isize {
                    result = path;
                    break 'search;
                }
                best.insert(diagonal, path);
            }
        }
    }
    let mut old_pos = 0;
    let mut new_pos = 0;
    let mut values: Vec<(char, Vec<String>)> = Vec::new();
    for (kind, count) in result.components {
        let raw = if kind == '-' {
            let raw = old[old_pos..old_pos + count].concat();
            old_pos += count;
            raw
        } else {
            let raw = new[new_pos..new_pos + count].concat();
            new_pos += count;
            if kind == ' ' {
                old_pos += count;
            }
            raw
        };
        values.push((
            kind,
            raw.strip_suffix('\n')
                .unwrap_or(&raw)
                .split('\n')
                .map(str::to_owned)
                .collect(),
        ));
        let length = values.len();
        if kind == '-' && length > 1 && values[length - 2].0 == '+' {
            values.swap(length - 1, length - 2);
        }
    }
    values
}
fn patch(old: &str, new: &str) -> String {
    let mut diff = line_diff(old, new);
    diff.push((' ', Vec::new()));
    let mut old_line = 1;
    let mut new_line = 1;
    let mut old_start = 0;
    let mut new_start = 0;
    let mut range = Vec::new();
    let mut hunks = Vec::new();
    for (index, (kind, lines)) in diff.iter().enumerate() {
        if *kind != ' ' {
            if old_start == 0 {
                old_start = old_line;
                new_start = new_line;
                if index > 0 {
                    range = diff[index - 1]
                        .1
                        .iter()
                        .rev()
                        .take(3)
                        .collect::<Vec<_>>()
                        .into_iter()
                        .rev()
                        .map(|line| format!(" {line}"))
                        .collect();
                    old_start -= range.len();
                    new_start -= range.len();
                }
            }
            range.extend(lines.iter().map(|line| format!("{kind}{line}")));
            if *kind == '+' {
                new_line += lines.len();
            } else {
                old_line += lines.len();
            }
            continue;
        }
        if old_start != 0 {
            if lines.len() <= 6 && index < diff.len() - 2 {
                range.extend(lines.iter().map(|line| format!(" {line}")));
            } else {
                let context = lines.len().min(3);
                range.extend(lines.iter().take(context).map(|line| format!(" {line}")));
                let old_count = old_line - old_start + context;
                let new_count = new_line - new_start + context;
                if index >= diff.len() - 2 && lines.len() <= 3 {
                    let before_adds = lines.is_empty() && range.len() > old_count;
                    if !old.ends_with('\n') && before_adds && !old.is_empty() {
                        range.insert(old_count, "\\ No newline at end of file".into());
                    }
                    if !old.ends_with('\n') && !before_adds || !new.ends_with('\n') {
                        range.push("\\ No newline at end of file".into());
                    }
                }
                hunks.push(format!(
                    "@@ -{},{} +{},{} @@\n{}",
                    old_start - usize::from(old_count == 0),
                    old_count,
                    new_start - usize::from(new_count == 0),
                    new_count,
                    range.join("\n")
                ));
                old_start = 0;
                new_start = 0;
                range.clear();
            }
        }
        old_line += lines.len();
        new_line += lines.len();
    }
    hunks.join("\n")
}
pub(super) fn command(db: &Connection, session: &str, op: &str, request: &Json) -> Result<Json> {
    if op == "session.instructions.entry.list" {
        return Ok(Json::Array(
            entries(db, session)?
                .into_iter()
                .map(|(key, value)| {
                    let mut entry = Json::object();
                    entry.set("key", Json::string(&key));
                    entry.set("value", value);
                    entry
                })
                .collect(),
        ));
    }
    let key = request
        .get("key")
        .and_then(Json::text)
        .filter(|key| {
            !key.is_empty()
                && key
                    .bytes()
                    .next()
                    .is_some_and(|b| b.is_ascii_lowercase() || b.is_ascii_digit())
                && key
                    .bytes()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b"._-".contains(&b))
        })
        .ok_or("INVALID_REQUEST")?;
    if op == "session.instructions.entry.remove" {
        db.execute(
            "DELETE FROM instruction_entries WHERE session=? AND key=?",
            params![session, key],
        )
        .map_err(|_| "STORAGE_FAILED")?;
        return Ok(Json::Null);
    }
    let value = request.get("value").ok_or("INVALID_REQUEST")?;
    let raw = value.compact();
    if raw.len() > 262144 {
        return Err("LIMIT_EXCEEDED");
    }
    db.execute("INSERT INTO instruction_entries VALUES (?,?,?) ON CONFLICT(session,key) DO UPDATE SET value=excluded.value",params![session,key,raw]).map_err(|_| "STORAGE_FAILED")?;
    Ok(Json::Null)
}
fn entries(db: &Connection, session: &str) -> Result<Vec<(String, Json)>> {
    let mut statement = db
        .prepare("SELECT key,value FROM instruction_entries WHERE session=? ORDER BY key")
        .map_err(|_| "STORAGE_FAILED")?;
    let rows = statement
        .query_map([session], |row| {
            Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
        })
        .map_err(|_| "STORAGE_FAILED")?
        .collect::<std::result::Result<Vec<_>, _>>()
        .map_err(|_| "STORAGE_FAILED")?;
    rows.into_iter()
        .map(|(key, raw)| {
            Ok((
                key,
                instruction_json::parse(raw.as_bytes()).map_err(|_| "STORAGE_FAILED")?,
            ))
        })
        .collect()
}
fn state(db: &Connection, session: &str) -> Result<Option<Value>> {
    db.query_row(
        "SELECT state FROM instruction_state WHERE session=?",
        [session],
        |row| row.get::<_, String>(0),
    )
    .optional()
    .map_err(|_| "STORAGE_FAILED")?
    .map(|raw| serde_json::from_str(&raw).map_err(|_| "STORAGE_FAILED"))
    .transpose()
}
fn blob(db: &Connection, hash: &str) -> Result<Json> {
    let raw = db
        .query_row(
            "SELECT value FROM instruction_blobs WHERE hash=?",
            [hash],
            |row| row.get::<_, String>(0),
        )
        .map_err(|_| "STORAGE_FAILED")?;
    instruction_json::parse(raw.as_bytes()).map_err(|_| "STORAGE_FAILED")
}
pub(super) fn observe(
    db: &Connection,
    session: &str,
    profile: &Profile,
    skills: &Value,
    references: &Value,
) -> Result<()> {
    let previous = state(db, session)?;
    let tmp = std::env::temp_dir().join("opencode");
    std::fs::create_dir_all(&tmp).map_err(|_| "INSTRUCTIONS_UNAVAILABLE")?;
    let platform = match std::env::consts::OS {
        "macos" => "darwin",
        "windows" => "win32",
        other => other,
    };
    let environment = format!("<env>\n  Working directory: {}\n  Workspace root folder: {}\n  Is directory a git repo: {}\n  Platform: {}\n  Prefer {} over generic system temporary directories such as /tmp; it is pre-created and approved for external access.\n</env>",profile.directory.display(),profile.root.display(),if profile.git {"yes"} else {"no"},platform,tmp.display());
    let discovered = discovery(profile);
    if discovered.is_err() && previous.is_none() {
        super::emit(
            json!({"event":"instructions.blocked","sessionID":session,"keys":["core/instructions"]}),
        );
        return Err("INSTRUCTIONS_UNAVAILABLE");
    }
    let available = skills["data"].as_array().ok_or("BRIDGE_FAILED")?
        .iter().filter(|skill| skill["description"].is_string() && skill["autoinvoke"] != false)
        .map(|skill| json!({"id":skill["id"],"name":skill["name"],"description":skill["description"]}))
        .collect::<Vec<_>>();
    let described = references.as_array().ok_or("INSTRUCTIONS_UNAVAILABLE")?.iter()
        .filter(|reference| reference.get("description").is_some())
        .map(|reference| json!({"name":reference["name"],"path":reference["path"],"description":reference["description"]}))
        .collect::<Vec<_>>();
    let mut sources = vec![
        (
            "core/reference-guidance".into(),
            Json::from_value(&json!(described)),
        ),
        (
            "core/skill-guidance".into(),
            Json::from_value(&json!(available)),
        ),
        ("core/environment".into(), Json::string(&environment)),
        ("core/date".into(), Json::string(&date()?)),
    ];
    if let Ok(value) = discovered {
        sources.push(("core/instructions".into(), Json::from_value(&value)));
    } else if let Some(hash) = previous
        .as_ref()
        .and_then(|state| state["current"]["core/instructions"].as_str())
    {
        sources.push(("core/instructions".into(), blob(db, hash)?));
    }
    sources.extend(
        entries(db, session)?
            .into_iter()
            .map(|(key, value)| (format!("api/{key}"), value)),
    );
    sources.retain(|(key, value)| {
        !["core/skill-guidance", "core/reference-guidance"].contains(&key.as_str())
            || value
                .value()
                .ok()
                .and_then(|v| v.as_array().map(|a| !a.is_empty()))
                .unwrap_or(false)
    });
    sources.sort_by(|a, b| order(&a.0).cmp(&order(&b.0)));
    let mut current = serde_json::Map::new();
    let mut candidates = std::collections::BTreeMap::new();
    for (key, value) in sources {
        let hash = hash(&value.canonical());
        current.insert(key, json!(hash));
        candidates.insert(hash, value);
    }
    let mut delta = serde_json::Map::new();
    for (key, hash) in &current {
        if previous
            .as_ref()
            .is_none_or(|state| state["current"].get(key) != Some(hash))
        {
            delta.insert(key.clone(), hash.clone());
        }
    }
    if let Some(old) = previous
        .as_ref()
        .and_then(|state| state["current"].as_object())
    {
        for key in old.keys().filter(|key| !current.contains_key(*key)) {
            delta.insert(key.clone(), json!("removed"));
        }
    }
    if delta.is_empty() {
        return Ok(());
    }
    let messages = super::raw_messages(db, session)?;
    let revision = previous
        .as_ref()
        .and_then(|state| state["revision"].as_u64())
        .into_iter()
        .chain(
            messages
                .iter()
                .filter_map(|message| message.get("instructionRevision").and_then(Json::integer)),
        )
        .max()
        .unwrap_or(0)
        + 1;
    db.execute_batch("SAVEPOINT instruction_observation;")
        .map_err(|_| "STORAGE_FAILED")?;
    let saved: Result<Vec<u16>> = (|| {
        for (hash, value) in candidates {
            db.execute(
                "INSERT OR IGNORE INTO instruction_blobs VALUES (?,?)",
                params![hash, value.compact()],
            )
            .map_err(|_| "STORAGE_FAILED")?;
        }
        let mut blocks = Vec::new();
        if let Some(previous) = &previous {
            for (key, hash) in &delta {
                if hash == "removed" {
                    blocks.push(text(&format!(
                        "The context under \"{}\" no longer applies. Disregard it.",
                        key.trim_start_matches("api/")
                    )));
                    continue;
                }
                let old = previous["current"]
                    .get(key)
                    .and_then(Value::as_str)
                    .map(|hash| blob(db, hash))
                    .transpose()?;
                blocks.push(render(
                    key,
                    &blob(db, hash.as_str().ok_or("STORAGE_FAILED")?)?,
                    old.as_ref(),
                )?);
            }
        }
        let text = join(blocks);
        let initial = previous
            .as_ref()
            .map_or(json!(current), |state| state["initial"].clone());
        let next = json!({"initial":initial,"current":current,"epoch":previous.as_ref().map_or(0,|state|state["epoch"].as_u64().unwrap_or(0)),"revision":revision,"through_seq":messages.len() + 1,"epoch_start":previous.as_ref().map_or(messages.len() as u64 + 1, |state| state["epoch_start"].as_u64().unwrap_or(0))});
        db.execute("INSERT INTO instruction_state VALUES (?,?) ON CONFLICT(session) DO UPDATE SET state=excluded.state",params![session,next.to_string()]).map_err(|_| "STORAGE_FAILED")?;
        if !text.is_empty() {
            let mut message = Json::from_value(
                &json!({"id":format!("instructions-{session}-{revision}"),"role":"system","type":"instructions","instructionRevision":revision}),
            );
            message.set("content", Json::String(text.clone()));
            super::append_json(db, session, vec![message])?;
        }
        db.execute_batch("RELEASE instruction_observation;")
            .map_err(|_| "STORAGE_FAILED")?;
        Ok(text)
    })();
    if saved.is_err() {
        let _ = db
            .execute_batch("ROLLBACK TO instruction_observation; RELEASE instruction_observation;");
    }
    let text = saved?;
    let mut event = Json::from_value(
        &json!({"event":"instructions.updated","sessionID":session,"revision":revision,"delta":delta}),
    );
    if !text.is_empty() {
        event.set("text", Json::String(text));
    }
    super::emit_json(event);
    Ok(())
}
pub(super) fn advance_epoch(db: &Connection, session: &str, through: usize) -> Result<()> {
    if epoch_start(db, session)?.is_none() {
        return Ok(());
    }
    let Some(mut state) = state(db, session)? else {
        return Ok(());
    };
    state["initial"] = state["current"].clone();
    state["epoch"] = json!(state["epoch"].as_u64().unwrap_or(0) + 1);
    // Filtering starts at the first future raw row; rewind uses the inclusive processed row.
    state["epoch_start"] = json!(through + 1);
    state["through_seq"] = json!(through);
    db.execute(
        "UPDATE instruction_state SET state=? WHERE session=?",
        params![state.to_string(), session],
    )
    .map_err(|_| "STORAGE_FAILED")?;
    Ok(())
}

pub(super) fn baseline(db: &Connection, session: &str) -> Result<Option<Json>> {
    let Some(state) = state(db, session)? else {
        return Ok(None);
    };
    let mut blocks = Vec::new();
    for (key, hash) in state["initial"].as_object().ok_or("STORAGE_FAILED")? {
        blocks.push(render_initial(
            key,
            &blob(db, hash.as_str().ok_or("STORAGE_FAILED")?)?,
        )?);
    }
    let mut message = Json::from_value(&json!({"role":"system"}));
    message.set("content", Json::String(join(blocks)));
    Ok(Some(message))
}
fn order(key: &str) -> (u8, &str) {
    (
        match key {
            "core/reference-guidance" => 0,
            "core/skill-guidance" => 1,
            "core/instructions" => 2,
            "core/date" => 3,
            "core/environment" => 4,
            _ => 5,
        },
        key,
    )
}
fn text(value: &str) -> Vec<u16> {
    value.encode_utf16().collect()
}
fn join(blocks: Vec<Vec<u16>>) -> Vec<u16> {
    blocks
        .into_iter()
        .filter(|block| !block.is_empty())
        .enumerate()
        .flat_map(|(index, block)| {
            if index == 0 {
                block
            } else {
                [text("\n\n"), block].concat()
            }
        })
        .collect()
}
fn render_initial(key: &str, value: &Json) -> Result<Vec<u16>> {
    Ok(match key {
        "core/reference-guidance" => text(&reference_guidance(value)?),
        "core/skill-guidance" => text(&guidance(value)?),
        "core/environment" => text(&format!(
            "Here is some useful information about the environment you are running in:\n{}",
            value.text().ok_or("STORAGE_FAILED")?
        )),
        "core/date" => text(&format!(
            "Today's date: {}",
            value.text().ok_or("STORAGE_FAILED")?
        )),
        "core/instructions" => text(
            &value
                .value()?
                .as_array()
                .ok_or("STORAGE_FAILED")?
                .iter()
                .map(file_block)
                .collect::<Result<Vec<_>>>()?
                .join("\n\n"),
        ),
        _ => [
            text(&format!(
                "<context key=\"{}\">\n",
                key.trim_start_matches("api/")
            )),
            match value {
                Json::String(units) => units.clone(),
                _ => text(&value.pretty()),
            },
            text("\n</context>"),
        ]
        .concat(),
    })
}
fn file_block(file: &Value) -> Result<String> {
    Ok(format!(
        "Instructions from: {}\n{}",
        file["path"].as_str().ok_or("STORAGE_FAILED")?,
        file["content"].as_str().ok_or("STORAGE_FAILED")?
    ))
}
fn render(key: &str, value: &Json, prior: Option<&Json>) -> Result<Vec<u16>> {
    Ok(match key {
        "core/environment" => text(&format!(
            "The environment you are running in is now:\n{}",
            value.text().ok_or("STORAGE_FAILED")?
        )),
        "core/date" => text(&format!(
            "Today's date is now: {}",
            value.text().ok_or("STORAGE_FAILED")?
        )),
        "core/instructions" => text(&discovery_delta(
            prior.map(Json::value).transpose()?.as_ref(),
            &value.value()?,
        )?),
        _ if prior.is_some() => [
            text(&format!(
                "The context under \"{}\" changed and supersedes the previous value:\n",
                key.trim_start_matches("api/")
            )),
            render_initial(key, value)?,
        ]
        .concat(),
        _ => render_initial(key, value)?,
    })
}

fn guidance(value: &Json) -> Result<String> {
    let value = value.value()?;
    let mut skills = value
        .as_array()
        .ok_or("STORAGE_FAILED")?
        .iter()
        .collect::<Vec<_>>();
    skills.sort_by(|a, b| a["id"].as_str().cmp(&b["id"].as_str()));
    let mut lines = vec![
        "Skills provide specialized instructions and workflows for specific tasks.".to_owned(),
        "Use the skill tool to load a skill when a task matches its description.".to_owned(),
        "The user may also invoke a skill directly. When that happens, its instructions appear in the conversation as a <skill_content> block, the same shape the skill tool returns. A skill that is already present this way does not need to be invoked again.".to_owned(),
    ];
    if skills.is_empty() {
        lines.push("No skills are currently available.".to_owned());
    } else {
        lines.push("<available_skills>".to_owned());
        for skill in skills {
            lines.push(format!("  <skill>\n    <id>{}</id>\n    <name>{}</name>\n    <description>{}</description>\n  </skill>", skill["id"].as_str().ok_or("BRIDGE_FAILED")?, skill["name"].as_str().ok_or("BRIDGE_FAILED")?, skill["description"].as_str().ok_or("BRIDGE_FAILED")?));
        }
        lines.push("</available_skills>".to_owned());
    }
    Ok(lines.join("\n"))
}

fn reference_guidance(value: &Json) -> Result<String> {
    let value = value.value()?;
    let mut references = value
        .as_array()
        .ok_or("STORAGE_FAILED")?
        .iter()
        .collect::<Vec<_>>();
    references.sort_by(|a, b| a["name"].as_str().cmp(&b["name"].as_str()));
    let mut lines = vec![
        "Project references provide additional directories that can be accessed when relevant."
            .to_owned(),
        "<available_references>".to_owned(),
    ];
    for reference in references {
        lines.push(format!("  <reference>\n    <name>{}</name>\n    <path>{}</path>\n    <description>{}</description>\n  </reference>", reference["name"].as_str().ok_or("STORAGE_FAILED")?, reference["path"].as_str().ok_or("STORAGE_FAILED")?, reference["description"].as_str().ok_or("STORAGE_FAILED")?));
    }
    lines.push("</available_references>".to_owned());
    Ok(lines.join("\n"))
}

// A fold only survives truncation when all instruction observations survive.
pub(super) fn rewind(db: &Connection, session: &str, boundary: usize) -> Result<()> {
    let Some(state) = state(db, session)? else {
        return Ok(());
    };
    let through = state["through_seq"].as_u64().unwrap_or_else(|| {
        super::raw_messages(db, session)
            .ok()
            .and_then(|messages| {
                messages
                    .iter()
                    .rposition(|message| {
                        message
                            .get("type")
                            .is_some_and(|kind| kind.is("instructions"))
                    })
                    .map(|index| index as u64 + 1)
            })
            .unwrap_or(1)
    });
    if through >= boundary as u64 {
        db.execute("DELETE FROM instruction_state WHERE session=?", [session])
            .map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}
pub(super) fn seed(db: &Connection, parent: &str, child: &str) -> Result<()> {
    db.execute("INSERT INTO instruction_entries SELECT ?1,key,value FROM instruction_entries WHERE session=?2", params![child,parent]).map_err(|_| "STORAGE_FAILED")?;
    if let Some(mut state) = state(db, parent)? {
        state["current"]
            .as_object_mut()
            .ok_or("STORAGE_FAILED")?
            .retain(|key, _| !key.starts_with("api/"));
        for (key, value) in entries(db, parent)? {
            let hash = hash(&value.canonical());
            db.execute(
                "INSERT OR IGNORE INTO instruction_blobs VALUES (?,?)",
                params![hash, value.compact()],
            )
            .map_err(|_| "STORAGE_FAILED")?;
            state["current"][format!("api/{key}")] = json!(hash);
        }
        state["initial"] = state["current"].clone();
        state["epoch"] = json!(state["epoch"].as_u64().unwrap_or(0) + 1);
        // Original initializes the fold at the child's fork event, before its
        // copied chronology. Only genuine child observations advance it.
        state["through_seq"] = json!(0);
        // A fork's baseline is seeded before its copied chronology.
        state["epoch_start"] = json!(0);
        db.execute(
            "INSERT INTO instruction_state VALUES (?,?)",
            params![child, state.to_string()],
        )
        .map_err(|_| "STORAGE_FAILED")?;
    }
    Ok(())
}

pub(super) fn epoch_start(db: &Connection, session: &str) -> Result<Option<u64>> {
    let initialized: bool = db.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name='instruction_state')",[],|row|row.get(0)).map_err(|_| "STORAGE_FAILED")?;
    if !initialized {
        return Ok(None);
    }
    Ok(state(db, session)?.map(|state| state["epoch_start"].as_u64().unwrap_or(0)))
}
