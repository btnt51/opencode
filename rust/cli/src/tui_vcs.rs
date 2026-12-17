//! Read-only Git views for the source and worktrees registered by this server.
use super::{failure, reply, rpc, Api, Body, State};
use http::Response;
use icu_collator::Collator;
use icu_locale_core::locale;
use rusqlite::OptionalExtension;
use serde_json::{json, Value};
use std::sync::Arc;
use std::{
    collections::BTreeMap,
    path::{Path, PathBuf},
    process::Stdio,
    time::Duration,
};

pub(super) async fn route(
    state: &Arc<State>,
    api: &Api,
    path: &str,
    query: &str,
) -> Response<Body> {
    let query = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
    let pairs = query.query_pairs().collect::<BTreeMap<_, _>>();
    let get = |key: &str| pairs.get(key).map(|value| value.as_ref());
    let directory = get("location[directory]").unwrap_or(&api.directory);
    let Some(directory) = selected(api, directory) else {
        return failure(400, "Unsupported location");
    };
    if path == "/api/vcs" {
        match callback(state, &directory, "info", json!({})).await {
            Ok(Some(data)) => {
                return reply(200, json!({"location":{"directory":directory},"data":data}))
            }
            Err(message) => return unavailable(&message),
            Ok(None) => {}
        }
        return match info(&directory).await {
            Ok(data) => reply(200, json!({"location":{"directory":directory},"data":data})),
            Err(message) => unavailable(&message),
        };
    }
    let invalid = |message: &str| {
        reply(
            400,
            json!({"_tag":"InvalidRequestError","message":message,"kind":"Query"}),
        )
    };
    let Some(mode) = get("mode") else {
        return invalid("Missing key\n  at [\"mode\"]");
    };
    if !["working", "branch", "committed"].contains(&mode) {
        return invalid("Expected Vcs.Mode\n  at [\"mode\"]");
    }
    let context = match get("context") {
        None => 2_147_483_647,
        Some(value) => {
            let Ok(value) = value.parse::<f64>() else {
                return invalid("Expected NumberFromString\n  at [\"context\"]");
            };
            if value < 0.0 {
                return invalid("Expected a value greater than or equal to 0\n  at [\"context\"]");
            }
            if !value.is_finite() || value.fract() != 0.0 {
                return invalid("Expected an integer\n  at [\"context\"]");
            }
            value.min(2_147_483_647.0) as u64
        }
    };
    let untracked = get("untracked").unwrap_or("files");
    if !["files", "folders"].contains(&untracked) {
        return invalid("Expected Vcs.Untracked\n  at [\"untracked\"]");
    }
    let mut input = json!({"mode":mode,"context":context,"maxOutputBytes":10000000});
    if let Some(base) = get("base") {
        input["base"] = json!(base);
    }
    if let Some(untracked) = get("untracked") {
        input["untracked"] = json!(untracked);
    }
    match callback(state, &directory, "diff", input).await {
        Ok(Some(data)) => {
            return reply(200, json!({"location":{"directory":directory},"data":data}))
        }
        Err(message) => return unavailable(&message),
        Ok(None) => {}
    }
    match diff(api, &directory, mode, get("base"), context, untracked).await {
        Ok(data) => reply(200, json!({"location":{"directory":directory},"data":data})),
        Err(message) => unavailable(&message),
    }
}

async fn callback(
    state: &Arc<State>,
    directory: &Path,
    operation: &str,
    mut input: Value,
) -> Result<Option<Value>, String> {
    let (success, store) = git(
        directory,
        &["rev-parse", "--path-format=absolute", "--git-common-dir"],
    )
    .await?;
    if !success.success() {
        return Ok(None);
    }
    let store = Path::new(store.trim())
        .canonicalize()
        .map_err(|_| "Git unavailable")?;
    let canonical = store.parent().ok_or("Git unavailable")?;
    let worktree = text(directory, &["rev-parse", "--show-toplevel"]).await?;
    input["directory"] = json!(directory);
    input["worktree"] = json!(worktree.trim());
    input["canonical"] = json!(canonical);
    input["store"] = json!(store);
    let result = rpc(
        state,
        json!({"op":"vcs.call","operation":operation,"input":input}),
    )
    .await
    .map_err(|_| "VCS callback unavailable")?;
    Ok((result["handled"] == true).then(|| result["value"].clone()))
}

fn selected(api: &Api, directory: &str) -> Option<PathBuf> {
    if !Path::new(directory).is_absolute() || !(api.worktree_access)(Path::new(directory)) {
        return None;
    }
    let directory = Path::new(directory).canonicalize().ok()?;
    if !(api.worktree_access)(&directory) {
        return None;
    }
    if directory == Path::new(&api.directory).canonicalize().ok()? {
        return Some(directory);
    }
    let registered = api
        .db
        .lock()
        .unwrap()
        .query_row(
            "SELECT 1 FROM tui_worktrees WHERE project=?1 AND directory=?2",
            rusqlite::params![api.project["id"].as_str()?, directory.to_str()?],
            |_| Ok(()),
        )
        .optional()
        .ok()?
        .is_some();
    registered.then_some(directory)
}
fn unavailable(message: &str) -> Response<Body> {
    reply(
        503,
        json!({"_tag":"ServiceUnavailableError","message":message,"service":"vcs"}),
    )
}

async fn git(
    directory: &Path,
    args: &[&str],
) -> Result<(std::process::ExitStatus, String), String> {
    let mut command = std::process::Command::new("git");
    command
        .current_dir(directory)
        .args([
            "--no-optional-locks",
            "--literal-pathspecs",
            "-c",
            "core.autocrlf=false",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.longpaths=true",
            "-c",
            "core.symlinks=true",
            "-c",
            "core.quotepath=false",
        ])
        .args(args)
        .stdin(Stdio::null())
        .stderr(Stdio::null());
    super::super::super::configure_child(&mut command).map_err(|_| "Git unavailable")?;
    let mut command = tokio::process::Command::from(command);
    command.kill_on_drop(true);
    let output = tokio::time::timeout(Duration::from_secs(15), command.output())
        .await
        .map_err(|_| "Git operation timed out")?
        .map_err(|_| "Git unavailable")?;
    let text = String::from_utf8(output.stdout).map_err(|_| "Invalid Git response")?;
    Ok((output.status, text))
}
async fn text(directory: &Path, args: &[&str]) -> Result<String, String> {
    let (success, text) = git(directory, args).await?;
    if !success.success() {
        return Err("Unable to read Git changes".into());
    }
    Ok(text)
}
async fn default_branch(directory: &Path) -> Result<Option<(String, String)>, String> {
    let remotes = text(directory, &["remote"]).await?;
    let remotes = remotes.lines().collect::<Vec<_>>();
    let remote = remotes
        .iter()
        .find(|remote| **remote == "origin")
        .or_else(|| {
            if remotes.len() == 1 {
                remotes.first()
            } else {
                remotes.iter().find(|remote| **remote == "upstream")
            }
        })
        .or_else(|| remotes.first());
    if let Some(remote) = remote {
        let (success, head) = git(
            directory,
            &["symbolic-ref", &format!("refs/remotes/{remote}/HEAD")],
        )
        .await?;
        if success.success() {
            let head = head
                .trim()
                .strip_prefix("refs/remotes/")
                .unwrap_or(head.trim());
            if let Some(name) = head
                .strip_prefix(&format!("{remote}/"))
                .filter(|name| !name.is_empty())
            {
                return Ok(Some((name.to_owned(), head.to_owned())));
            }
        }
    }
    let branches = text(
        directory,
        &["for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads"],
    )
    .await?;
    let (_, configured) = git(directory, &["config", "init.defaultBranch"]).await?;
    let configured = configured.trim();
    let name = if !configured.is_empty() && branches.lines().any(|name| name == configured) {
        Some(configured)
    } else {
        ["main", "master"]
            .into_iter()
            .find(|name| branches.lines().any(|branch| branch == *name))
    };
    Ok(name.map(|name| (name.to_owned(), name.to_owned())))
}
async fn info(directory: &Path) -> Result<Value, String> {
    let (repository, _) = git(directory, &["rev-parse", "--show-toplevel"]).await?;
    if !repository.success() {
        return Ok(json!({"branch":{}}));
    }
    let (success, current) =
        git(directory, &["symbolic-ref", "--quiet", "--short", "HEAD"]).await?;
    let mut branch = json!({});
    if success.success() {
        branch["current"] = json!(current.trim());
    }
    if let Some((name, _)) = default_branch(directory).await? {
        branch["default"] = json!(name);
    }
    Ok(json!({"provider":"git","branch":branch}))
}

async fn diff(
    api: &Api,
    directory: &Path,
    mode: &str,
    base: Option<&str>,
    context: u64,
    untracked: &str,
) -> Result<Vec<Value>, String> {
    let (has_head, _) = git(directory, &["rev-parse", "--verify", "HEAD"]).await?;
    let has_head = has_head.success();
    if !has_head && mode == "committed" {
        return Ok(Vec::new());
    }
    let reference = if mode == "working" || !has_head {
        has_head.then(|| "HEAD".to_owned())
    } else {
        let base = match base {
            Some(base) => Some(base.to_owned()),
            None => default_branch(directory)
                .await?
                .map(|(_, reference)| reference),
        };
        let message = || {
            base.as_ref().map_or_else(
                || "No review base available".to_owned(),
                |base| format!("No merge base available for {base}"),
            )
        };
        let base = base.as_deref().ok_or_else(message)?;
        let (valid, resolved) = git(
            directory,
            &[
                "rev-parse",
                "--verify",
                "--end-of-options",
                &format!("{base}^{{commit}}"),
            ],
        )
        .await?;
        if !valid.success() {
            return Err(message());
        }
        let (valid, merged) = git(directory, &["merge-base", "HEAD", resolved.trim()]).await?;
        if !valid.success() || merged.trim().is_empty() {
            return Err(message());
        }
        Some(merged.trim().to_owned())
    };
    let mut files = BTreeMap::<String, (String, bool)>::new();
    if let Some(reference) = &reference {
        let mut args = vec![
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "--name-status",
            "-z",
            reference.as_str(),
        ];
        if mode == "committed" {
            args.push("HEAD");
        }
        args.extend(["--", "."]);
        let names = text(directory, &args).await?;
        let parts = names
            .split('\0')
            .filter(|part| !part.is_empty())
            .collect::<Vec<_>>();
        for pair in parts.chunks_exact(2) {
            let status = match pair[0] {
                "A" => "added",
                "D" => "deleted",
                _ => "modified",
            };
            files.insert(pair[1].to_owned(), (status.to_owned(), false));
        }
    }
    if mode != "committed" {
        let names = text(
            directory,
            &[
                "status",
                "--porcelain=v1",
                if untracked == "folders" {
                    "--untracked-files=normal"
                } else {
                    "--untracked-files=all"
                },
                "--no-renames",
                "-z",
                "--",
                ".",
            ],
        )
        .await?;
        for record in names.split('\0').filter(|part| !part.is_empty()) {
            if record.starts_with("?? ") || reference.is_none() {
                let file = record.get(3..).ok_or("Invalid Git response")?;
                let status = if record[..2].contains('D') {
                    "deleted"
                } else {
                    "added"
                };
                files
                    .entry(file.to_owned())
                    .or_insert((status.to_owned(), true));
            }
        }
    }
    let mut files = files.into_iter().collect::<Vec<_>>();
    let collator = Collator::try_new(locale!("en-US").into(), Default::default())
        .map_err(|_| "Git sort unavailable")?;
    files.sort_by(|left, right| collator.compare(&left.0, &right.0));
    let mut result = Vec::new();
    for (file, (status, untracked)) in files {
        if !(api.worktree_access)(&directory.join(&file)) {
            return Err("Filesystem access denied".into());
        }
        let patch = if file.ends_with('/') {
            format!(
                "Index: {file}\n{}\n--- {file}\t\n+++ {file}\t\n",
                "=".repeat(67)
            )
        } else {
            let unified = format!("--unified={context}");
            let mut args = vec![
                "diff",
                "--patch",
                "--no-ext-diff",
                "--no-textconv",
                "--no-renames",
                "--no-color",
                unified.as_str(),
            ];
            if untracked {
                args.push("--no-index");
                args.extend(["--", "/dev/null", file.as_str()]);
            } else {
                args.push(reference.as_deref().ok_or("Missing Git base")?);
                if mode == "committed" {
                    args.push("HEAD");
                }
                args.extend(["--", file.as_str()]);
            }
            let (success, patch) = git(directory, &args).await?;
            if !(success.success() || untracked && success.code() == Some(1)) {
                return Err("Unable to read Git patch".into());
            }
            patch
        };
        let mut in_hunk = false;
        let mut additions = 0;
        let mut deletions = 0;
        for line in patch.lines() {
            if line.starts_with("diff --git ") {
                in_hunk = false;
            }
            if line.starts_with("@@ ") {
                in_hunk = true;
                continue;
            }
            // Prefixes resembling file headers are ordinary content inside a hunk.
            if in_hunk {
                additions += usize::from(line.starts_with('+'));
                deletions += usize::from(line.starts_with('-'));
            }
        }
        result.push(json!({"file":file,"patch":patch,"additions":additions,"deletions":deletions,"status":status}));
    }
    Ok(result)
}
