use super::tui_config;
use reqwest::{Client, Url};
use serde_json::{json, Map, Value};
use std::collections::{HashSet, VecDeque};
use std::fmt::Write;
use std::path::{Component, Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Duration;

pub(super) struct Catalog {
    pub(super) skills: Arc<Mutex<Vec<Value>>>,
    pub(super) commands: Vec<Value>,
    pub(super) templates: Map<String, Value>,
    pub(super) trusted_commands: HashSet<String>,
    pub(super) command_agents: Map<String, Value>,
    pub(super) builtin_commands: HashSet<String>,
}

impl Catalog {
    pub(super) fn load(
        entries: &[Value],
        directory: &str,
        access: impl Fn(&Path) -> bool + Send + Sync + 'static,
    ) -> Self {
        let home = std::env::var_os("HOME")
            .map(absolute)
            .unwrap_or_else(|| PathBuf::from("/"));
        let project = absolute(directory);
        let mut skills = builtins(entries);
        let mut commands = Map::new();
        let mut templates = Map::new();
        let mut trusted_commands = HashSet::new();
        let trusted_config = std::env::var_os("OPENCODE_CONFIG")
            .and_then(|path| std::fs::canonicalize(path).ok())
            .filter(|path| {
                std::fs::canonicalize(directory).is_ok_and(|root| !path.starts_with(root))
            });
        let mut command_agents = Map::new();
        let mut builtin_commands = HashSet::new();
        for (name, description) in [
            ("init", "guided AGENTS.md setup"),
            (
                "review",
                "review changes [commit|branch|pr], defaults to uncommitted",
            ),
            (
                "goal",
                "keep working until an objective is met [pause|resume|clear]",
            ),
        ] {
            let plugin = if name == "goal" {
                "opencode.goal"
            } else {
                "opencode.command"
            };
            if tui_config::plugin_enabled(entries, plugin) {
                commands.insert(name.into(), json!({"name":name,"description":description}));
                let template = match name {
                    "init" => Some(include_str!("../assets/initialize.txt")),
                    "review" => Some(include_str!("../assets/review.txt")),
                    "goal" => Some(""),
                    _ => None,
                };
                if let Some(template) = template {
                    templates.insert(name.into(), json!(template));
                    builtin_commands.insert(name.to_owned());
                }
            }
        }
        let mut compatibility = Vec::new();
        let project_enabled = tui_config::project_enabled();
        let claude_enabled = !tui_config::enabled("OPENCODE_DISABLE_CLAUDE_CODE")
            && !tui_config::enabled("OPENCODE_DISABLE_CLAUDE_CODE_SKILLS");
        let ancestors: Vec<_> = project.ancestors().collect();
        for name in [".claude", ".agents"] {
            if name == ".claude" && !claude_enabled {
                continue;
            }
            compatibility.push(home.join(name).join("skills"));
            if project_enabled {
                compatibility.extend(
                    ancestors
                        .iter()
                        .rev()
                        .map(|path| path.join(name).join("skills")),
                );
            }
        }
        let mut compatibility_seen = HashSet::new();
        for source in compatibility
            .into_iter()
            .filter_map(|path| path.canonicalize().ok())
        {
            if compatibility_seen.insert(source.clone()) {
                load_skills(&source, &access, &mut skills);
            }
        }
        // Compatibility and native config transforms have independent source
        // deduplication. Reusing a compatibility root later is an overlay.
        let mut sources = Vec::new();
        for entry in entries {
            if entry["type"] == "directory" {
                if let Some(path) = entry["path"].as_str() {
                    sources.extend([
                        Path::new(path).join("skill"),
                        Path::new(path).join("skills"),
                    ]);
                }
            }
        }
        let mut seen = HashSet::new();
        for source in sources {
            if seen.insert(source.clone()) {
                load_skills(&source, &access, &mut skills);
            }
        }
        let mut layers = vec![skills];
        let mut remote = Vec::new();
        let mut urls = HashSet::new();
        for source in entries
            .iter()
            .filter_map(|entry| entry["info"]["skills"].as_array())
            .flatten()
            .filter_map(Value::as_str)
        {
            if let Ok(url) = Url::parse(source) {
                if matches!(url.scheme(), "http" | "https") && urls.insert(source.to_owned()) {
                    remote.push((layers.len(), url));
                    layers.push(Map::new());
                }
                continue;
            }
            let root = source
                .strip_prefix("~/")
                .map(|path| home.join(path))
                .unwrap_or_else(|| {
                    if Path::new(source).is_absolute() {
                        absolute(source)
                    } else {
                        absolute(project.join(source))
                    }
                });
            if seen.insert(root.clone()) {
                let mut skills = Map::new();
                load_skills(&root, &access, &mut skills);
                layers.push(skills);
            }
        }
        let config_commands = tui_config::plugin_enabled(entries, "opencode.config.command");
        for entry in entries.iter().filter(|_| config_commands) {
            if let Some(items) = entry["info"]["commands"].as_object() {
                for (name, item) in items {
                    if !item["template"].is_string() {
                        continue;
                    }
                    let mut command = json!({"name":name});
                    if let Some(description) = item.get("description").and_then(Value::as_str) {
                        command["description"] = json!(description);
                    }
                    builtin_commands.remove(name);
                    command_agents.remove(name);
                    if let Some(agent) = item.get("agent").filter(|agent| agent.is_string()) {
                        command_agents.insert(name.clone(), agent.clone());
                    }
                    trusted_commands.remove(name);
                    if entry["path"]
                        .as_str()
                        .and_then(|path| std::fs::canonicalize(path).ok())
                        .as_ref()
                        .is_some_and(|path| Some(path) == trusted_config.as_ref())
                    {
                        trusted_commands.insert(name.clone());
                    }
                    templates.insert(name.clone(), item["template"].clone());
                    commands.insert(name.clone(), command);
                }
            }
            if entry["type"] != "directory" {
                continue;
            }
            let Some(root) = entry["path"].as_str().map(Path::new) else {
                continue;
            };
            let mut files = Vec::new();
            for name in ["command", "commands"] {
                scan_commands(&root.join(name), &access, &mut HashSet::new(), &mut files);
            }
            files.sort_by(|left, right| left.as_os_str().cmp(right.as_os_str()));
            for file in files {
                let Some((data, content)) = std::fs::read_to_string(&file)
                    .ok()
                    .and_then(|text| markdown(&text))
                else {
                    continue;
                };
                if data
                    .get("description")
                    .is_some_and(|value| !value.is_string())
                {
                    continue;
                }
                let Some(relative) = file.strip_prefix(root).ok().and_then(|path| path.to_str())
                else {
                    continue;
                };
                let Some(name) = relative
                    .split_once('/')
                    .and_then(|(_, path)| path.strip_suffix(".md"))
                else {
                    continue;
                };
                let mut command = json!({"name":name});
                if let Some(description) = data.get("description") {
                    command["description"] = description.clone();
                }
                trusted_commands.remove(name);
                builtin_commands.remove(name);
                command_agents.remove(name);
                if let Some(agent) = data.get("agent").filter(|agent| agent.is_string()) {
                    command_agents.insert(name.to_owned(), agent.clone());
                }
                templates.insert(
                    name.to_owned(),
                    json!(crate::command_render::trim(&content)),
                );
                commands.insert(name.to_owned(), command);
            }
        }
        let policies = skill_policies(entries);
        let skills = Arc::new(Mutex::new(fold_skills(&layers, &policies)));
        if !remote.is_empty() {
            let published = skills.clone();
            tokio::spawn(async move {
                let Ok(client) = Client::builder()
                    .no_proxy()
                    .redirect(reqwest::redirect::Policy::none())
                    .timeout(Duration::from_secs(5))
                    .build()
                else {
                    return;
                };
                for (index, url) in remote {
                    for root in pull(&client, url, &home, &access).await {
                        load_skills(&root, &access, &mut layers[index]);
                    }
                    // Re-fold fixed source positions so a late URL response
                    // never wins over a higher-priority local document source.
                    *published.lock().unwrap() = fold_skills(&layers, &policies);
                }
            });
        }
        Self {
            skills,
            commands: commands.into_iter().map(|(_, command)| command).collect(),
            templates,
            trusted_commands,
            command_agents,
            builtin_commands,
        }
    }
}

fn fold_skills(layers: &[Map<String, Value>], policies: &[(regex::Regex, bool)]) -> Vec<Value> {
    let mut skills = Map::new();
    for layer in layers {
        skills.extend(layer.iter().map(|(id, skill)| (id.clone(), skill.clone())));
    }
    skills
        .into_iter()
        .filter(|(id, _)| {
            policies
                .iter()
                .rev()
                .find(|(pattern, _)| pattern.is_match(&id.replace('\\', "/")))
                .is_none_or(|(_, allowed)| *allowed)
        })
        .map(|(_, skill)| skill)
        .collect()
}

fn skill_policies(entries: &[Value]) -> Vec<(regex::Regex, bool)> {
    if !tui_config::plugin_enabled(entries, "opencode.config.policy") {
        return Vec::new();
    }
    // ManagedPolicy reverses documents and then uses the last matching rule.
    entries
        .iter()
        .filter(|entry| entry["type"] == "document")
        .rev()
        .filter_map(|entry| entry["info"]["policies"].as_array())
        .flatten()
        .filter_map(|policy| {
            let resource = policy["resource"].as_str()?;
            let resource = match policy["action"].as_str()? {
                "skill.use" => resource,
                "integration.use" => resource.strip_prefix("skill:")?,
                _ => return None,
            };
            let allowed = match policy["effect"].as_str()? {
                "allow" => true,
                "deny" => false,
                _ => return None,
            };
            let pattern = resource
                .replace('\\', "/")
                .chars()
                .map(|character| match character {
                    '*' => ".*".to_owned(),
                    '?' => ".".to_owned(),
                    _ => regex::escape(&character.to_string()),
                })
                .collect::<String>();
            let pattern = pattern
                .strip_suffix(" .*")
                .map_or_else(|| pattern.clone(), |prefix| format!("{prefix}( .*)?"));
            Some((
                regex::Regex::new(&format!("(?s)^{pattern}$")).ok()?,
                allowed,
            ))
        })
        .collect()
}

fn absolute(path: impl AsRef<Path>) -> PathBuf {
    std::path::absolute(path)
        .unwrap_or_else(|_| PathBuf::from("/"))
        .components()
        .fold(PathBuf::new(), |mut output, part| {
            match part {
                Component::CurDir => {}
                Component::ParentDir => {
                    output.pop();
                }
                part => output.push(part.as_os_str()),
            }
            output
        })
}

fn load_skills(root: &Path, access: &impl Fn(&Path) -> bool, skills: &mut Map<String, Value>) {
    let mut files = Vec::new();
    let mut queue = VecDeque::from([(root.to_path_buf(), 0)]);
    while let Some((directory, depth)) = queue.pop_front() {
        if !access(&directory) {
            continue;
        }
        let children: Vec<_> = std::fs::read_dir(&directory)
            .into_iter()
            .flatten()
            .filter_map(Result::ok)
            .filter(|entry| {
                let name = entry.file_name();
                let name = name.to_string_lossy();
                !name.starts_with('.')
                    && !["node_modules", "venv", "__pycache__"].contains(&name.as_ref())
            })
            .map(|entry| entry.path())
            .filter(|path| access(path))
            .collect();
        if let Some(skill) = children
            .iter()
            .find(|path| path.is_file() && path.file_name().is_some_and(|name| name == "SKILL.md"))
        {
            files.push(skill.clone());
            continue;
        }
        if depth == 0 {
            files.extend(
                children
                    .iter()
                    .filter(|path| {
                        path.is_file()
                            && path.extension().is_some_and(|extension| extension == "md")
                    })
                    .cloned(),
            );
        }
        if depth < 6 {
            queue.extend(
                children
                    .into_iter()
                    .filter(|path| path.is_dir())
                    .map(|path| (path, depth + 1)),
            );
        }
    }
    files.sort_by(|left, right| left.as_os_str().cmp(right.as_os_str()));
    for file in files {
        let Some((data, content)) = std::fs::read_to_string(&file)
            .ok()
            .filter(|content| !content.is_empty())
            .and_then(|text| markdown(&text))
        else {
            continue;
        };
        if ["name", "description"]
            .iter()
            .any(|key| data.get(*key).is_some_and(|value| !value.is_string()))
        {
            continue;
        }
        let id = if file.parent() == Some(root)
            && file.file_name().is_some_and(|name| name != "SKILL.md")
        {
            file.file_stem()
        } else {
            file.parent().and_then(Path::file_name)
        }
        .and_then(|name| name.to_str());
        let Some(id) = id else {
            continue;
        };
        let mut skill = json!({"id":id,"name":data.get("name").and_then(Value::as_str).unwrap_or(id),"path":absolute(&file),"content":content});
        if let Some(description) = data.get("description") {
            skill["description"] = description.clone();
        }
        let autoinvoke = boolean(&data["metadata"]["opencode/autoinvoke"]).or_else(|| {
            (boolean(&data["disable-model-invocation"]) == Some(true)).then_some(false)
        });
        if let Some(value) = autoinvoke {
            skill["autoinvoke"] = json!(value);
        }
        skills.insert(id.to_owned(), skill);
    }
}

fn scan_commands(
    root: &Path,
    access: &impl Fn(&Path) -> bool,
    seen: &mut HashSet<PathBuf>,
    files: &mut Vec<PathBuf>,
) {
    if !access(root) {
        return;
    }
    let Ok(canonical) = root.canonicalize() else {
        return;
    };
    if !seen.insert(canonical) {
        return;
    }
    for entry in std::fs::read_dir(root)
        .into_iter()
        .flatten()
        .filter_map(Result::ok)
    {
        let path = entry.path();
        if !access(&path) {
            continue;
        }
        if path.is_dir() {
            scan_commands(&path, access, seen, files);
            continue;
        }
        if path.is_file() && path.extension().is_some_and(|extension| extension == "md") {
            files.push(path);
        }
    }
}

fn boolean(value: &Value) -> Option<bool> {
    if let Some(value) = value.as_bool() {
        return Some(value);
    }
    match value
        .as_str()
        .map(|value| value.trim().to_ascii_lowercase())
        .as_deref()
    {
        Some("true" | "yes" | "on" | "1") => Some(true),
        Some("false" | "no" | "off" | "0") => Some(false),
        _ => value.as_i64().and_then(|value| match value {
            0 => Some(false),
            1 => Some(true),
            _ => None,
        }),
    }
}

static TAGGED_FRONTMATTER: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| {
    regex::Regex::new(r"^(\[.*\]|\{.*\})\s*\S").expect("valid frontmatter pattern")
});

fn markdown(text: &str) -> Option<(Value, String)> {
    let Some(front) = text
        .strip_prefix("---\n")
        .or_else(|| text.strip_prefix("---\r\n"))
    else {
        return Some((json!({}), text.to_owned()));
    };
    let mut offset = 0;
    for line in front.split_inclusive('\n') {
        if line.trim_end_matches(['\r', '\n']) == "---" {
            let yaml = &front[..offset];
            if yaml.trim().is_empty() {
                return Some((json!({}), front[offset + line.len()..].to_owned()));
            }
            let data = serde_yaml_ng::from_str::<Value>(yaml).ok().or_else(|| {
                let sanitized = yaml
                    .lines()
                    .map(|line| {
                        if line.starts_with(char::is_whitespace) || line.starts_with('#') {
                            return line.to_owned();
                        }
                        let Some((key, value)) = line.split_once(':') else {
                            return line.to_owned();
                        };
                        let value = value.trim();
                        if value.is_empty()
                            || value.starts_with(['\'', '"'])
                            || matches!(value, ">" | "|")
                            || (!value.contains(':') && !TAGGED_FRONTMATTER.is_match(value))
                        {
                            return line.to_owned();
                        }
                        format!("{key}: |-\n  {value}")
                    })
                    .collect::<Vec<_>>()
                    .join("\n");
                serde_yaml_ng::from_str::<Value>(&sanitized).ok()
            })?;
            return data
                .is_object()
                .then(|| (data, front[offset + line.len()..].to_owned()));
        }
        offset += line.len();
    }
    None
}

async fn pull(
    client: &Client,
    mut base: Url,
    home: &Path,
    access: &impl Fn(&Path) -> bool,
) -> Vec<PathBuf> {
    if !base.username().is_empty()
        || base.password().is_some()
        || base.query().is_some()
        || base.fragment().is_some()
    {
        return Vec::new();
    }
    if !base.path().ends_with('/') {
        base.set_path(&format!("{}/", base.path()));
    }
    let Ok(index) = base.join("index.json") else {
        return Vec::new();
    };
    let Ok(response) = client.get(index).send().await else {
        return Vec::new();
    };
    if !response.status().is_success() {
        return Vec::new();
    }
    let Ok(value) = response.json::<Value>().await else {
        return Vec::new();
    };
    let Some(skills) = value["skills"].as_array() else {
        return Vec::new();
    };
    let digest = ring::digest::digest(
        &ring::digest::SHA1_FOR_LEGACY_USE_ONLY,
        base.as_str().as_bytes(),
    );
    let mut hash = String::with_capacity(digest.as_ref().len() * 2);
    for byte in digest.as_ref() {
        write!(&mut hash, "{byte:02x}").expect("write to String");
    }
    let cache = std::env::var_os("XDG_CACHE_HOME")
        .map(absolute)
        .unwrap_or_else(|| home.join(".cache"))
        .join("opencode/skills")
        .join(hash);
    let mut roots = Vec::new();
    for skill in skills {
        let Some(name) = skill["name"].as_str().filter(|name| safe_segment(name)) else {
            continue;
        };
        let Some(files) = skill["files"]
            .as_array()
            .and_then(|files| files.iter().map(Value::as_str).collect::<Option<Vec<_>>>())
        else {
            continue;
        };
        if !files
            .iter()
            .any(|file| *file == "SKILL.md" || *file == format!("{name}.md"))
            || !files.iter().all(|file| safe_file(file))
        {
            continue;
        }
        let root = cache.join(name);
        let mut source = base.clone();
        let Ok(mut segments) = source.path_segments_mut() else {
            continue;
        };
        segments.pop_if_empty().push(name).push("");
        drop(segments);
        for file in files {
            let destination = root.join(file);
            if !access(&destination) || destination.exists() {
                continue;
            }
            let Ok(url) = source.join(file) else {
                continue;
            };
            if url.origin() != base.origin() {
                continue;
            }
            let Ok(response) = client.get(url).send().await else {
                continue;
            };
            if !response.status().is_success() {
                continue;
            }
            let Ok(bytes) = response.bytes().await else {
                continue;
            };
            if let Some(parent) = destination.parent() {
                if std::fs::create_dir_all(parent).is_ok() {
                    let _ = std::fs::write(&destination, bytes);
                }
            }
        }
        if root.join("SKILL.md").is_file() || root.join(format!("{name}.md")).is_file() {
            roots.push(root);
        }
    }
    roots
}

fn safe_segment(value: &str) -> bool {
    !value.is_empty() && !matches!(value, "." | "..") && !value.contains(['/', '\\', '\0'])
}
fn safe_file(value: &str) -> bool {
    if value.contains(['\\', '\0', '?', '#'])
        || value
            .split('/')
            .next()
            .is_some_and(|segment| segment.contains(':'))
    {
        return false;
    }
    value.split('/').all(|segment| {
        let mut decoded = Vec::new();
        let mut bytes = segment.bytes();
        while let Some(byte) = bytes.next() {
            if byte == b'%' {
                let Some(high) = bytes.next().and_then(|byte| (byte as char).to_digit(16)) else {
                    return false;
                };
                let Some(low) = bytes.next().and_then(|byte| (byte as char).to_digit(16)) else {
                    return false;
                };
                decoded.push((high * 16 + low) as u8);
                continue;
            }
            decoded.push(byte);
        }
        String::from_utf8(decoded).is_ok_and(|segment| safe_segment(&segment))
    })
}

fn builtins(entries: &[Value]) -> Map<String, Value> {
    // Exact 2.3.2 texts: revision 0cb1d0f04eade50562487292f53f5146cb07734d,
    // packages/core/src/plugin/skill/{opencode,report}.md.
    let mut result = Map::new();
    let opencode = "Use this skill for any question about OpenCode itself, including how OpenCode works, using or configuring it, migrating from V1 to V2, troubleshooting it, developing plugins or integrations, using the OpenCode SDK, clients, server, or API, and contributing to the OpenCode codebase. Also use it for OpenCode agents, commands, skills, tools, permissions, MCP servers, providers, models, themes, keybinds, formatters, the CLI, TUI, desktop app, and web app.";
    let report = "Use when the user wants to report an opencode issue or bug. Collect standard diagnostics, add user-specific reproduction context, and publish the issue with GitHub CLI.";
    let terminal = ["TERM_PROGRAM", "TERM", "COLORTERM"]
        .iter()
        .filter_map(|key| {
            std::env::var(key)
                .ok()
                .map(|value| format!("{key}={value}"))
        })
        .collect::<Vec<_>>()
        .join(", ");
    let mut plugins: Vec<_> = entries
        .iter()
        .filter_map(|entry| entry["info"]["plugins"].as_array())
        .flatten()
        .filter_map(|value| value.as_str().or_else(|| value["package"].as_str()))
        .collect();
    plugins.sort();
    let release = std::fs::read_to_string("/proc/sys/kernel/osrelease").unwrap_or_default();
    let report_content = format!("{}\n\n## Runtime Diagnostics Snapshot\n\nThese values were captured when the built-in report skill was registered. Verify them before publishing.\n\n- opencode version: {}\n- install/channel: local Rust ({})\n- OS: Linux {} ({} {})\n- Terminal: {}\n- Shell: {}\n- Active plugins: {}", include_str!("../assets/skill-report.md"), env!("CARGO_PKG_VERSION"), if cfg!(debug_assertions) { "debug" } else { "release" }, release.trim(), std::env::consts::OS, if std::env::consts::ARCH == "aarch64" { "arm64" } else { std::env::consts::ARCH }, if terminal.is_empty() { "Unavailable: terminal environment variables are not set" } else { &terminal }, std::env::var("SHELL").unwrap_or_else(|_| "Unavailable: shell environment variable is not set".into()), if plugins.is_empty() { "None found in config".to_owned() } else { plugins.join(", ") });
    result.insert("opencode".into(), json!({"id":"opencode","name":"OpenCode","description":opencode,"path":"skill://opencode/SKILL.md","content":include_str!("../assets/skill-opencode.md")}));
    result.insert("report".into(), json!({"id":"report","name":"Report","description":report,"path":"skill://report/SKILL.md","content":report_content}));
    if tui_config::plugin_enabled(entries, "opencode.browser") {
        result.insert("browser".into(), json!({"id":"browser","name":"Browser","description":"Use the in-app browser: open and read pages, click and fill forms, take screenshots, check console and network logs, and profile performance and memory. Load it before your first browser tool call.","path":"skill://browser/SKILL.md","content":include_str!("../assets/skill-browser.md")}));
    }
    result
}
