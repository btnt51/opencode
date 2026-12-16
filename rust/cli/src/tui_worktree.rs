use super::*;
use std::path::{Component, Path};

pub(super) async fn route(api: &Api, method: &str, query: &str, body: &Value) -> Response<Body> {
    let query = reqwest::Url::parse(&format!("http://localhost/?{query}")).unwrap();
    let project = if method == "GET" {
        query
            .query_pairs()
            .find(|(key, _)| key == "projectID")
            .map(|(_, value)| value.into_owned())
    } else {
        body["projectID"].as_str().map(str::to_owned)
    };
    if project.as_deref() != api.project["id"].as_str() {
        return reply(
            404,
            json!({"name":"ProjectNotFoundError","projectID":project,"message":format!("Project not found: {}",project.as_deref().unwrap_or(""))}),
        );
    }
    let root = api.project["canonical"].as_str().unwrap();
    if method == "GET" {
        let db = api.db.lock().unwrap();
        let rows = (|| -> rusqlite::Result<Vec<String>> {
            let mut statement = db.prepare(
                "SELECT directory FROM tui_worktrees WHERE project=? ORDER BY directory",
            )?;
            let rows = statement.query_map([project.as_deref().unwrap()], |row| row.get(0))?;
            rows.collect()
        })();
        return match rows {
            Ok(rows) => {
                let mut entries = vec![json!({"directory":root})];
                entries.extend(
                    rows.into_iter()
                        .map(|directory| json!({"directory":directory,"strategy":"git"})),
                );
                reply(200, json!(entries))
            }
            Err(_) => failure(503, "Worktree inventory unavailable"),
        };
    }
    if method != "POST" {
        return failure(405, "Method not allowed");
    }
    // Serialize creation and inventory publication without holding SQLite across Git.
    let _admission = api.admission.lock().await;
    match create(api, root, body).await {
        Ok(directory) => {
            if api
                .db
                .lock()
                .unwrap()
                .execute(
                    "INSERT INTO tui_worktrees(project,directory) VALUES (?,?)",
                    params![project, directory],
                )
                .is_err()
            {
                return failure(503, "Worktree inventory unavailable");
            }
            api.event("worktree.updated", json!({"projectID":project}));
            reply(200, json!({"directory":directory}))
        }
        Err(message) => reply(
            400,
            json!({"name":"WorktreeError","data":{"message":message}}),
        ),
    }
}

async fn create(api: &Api, root: &str, body: &Value) -> Result<String, &'static str> {
    let source = match body.get("from") {
        None => Path::new(root).to_path_buf(),
        Some(Value::String(value)) if Path::new(value).is_absolute() => Path::new(value)
            .canonicalize()
            .map_err(|_| "Worktree source unavailable")?,
        _ => return Err("Invalid worktree source"),
    };
    // This atom accepts the canonical checkout and this server's checkout only.
    let checkout = Path::new(&api.directory)
        .canonicalize()
        .map_err(|_| "Worktree source unavailable")?;
    if source != Path::new(root) && source != checkout {
        return Err("Worktree source is not a known checkout of this project");
    }
    let parent = body["directory"]
        .as_str()
        .filter(|value| Path::new(value).is_absolute())
        .ok_or("Worktree parent directory required")?;
    let name = body["name"]
        .as_str()
        .filter(|value| {
            let mut parts = Path::new(value).components();
            matches!(parts.next(), Some(Component::Normal(_)))
                && parts.next().is_none()
                && !value.contains(['/', '\\'])
        })
        .ok_or("Invalid worktree name")?;
    let branch = match body.get("branch") {
        None => "HEAD",
        Some(Value::String(value)) if !value.trim().is_empty() => value.trim(),
        _ => return Err("Invalid worktree branch"),
    };
    let target = Path::new(parent).join(name);
    if !(api.worktree_access)(&source) || !(api.worktree_access)(&target) {
        return Err("Worktree filesystem access denied");
    }
    let parent = prospective_directory(Path::new(parent))?;
    let target = parent.join(name);
    if !(api.worktree_access)(&target)
        || target.symlink_metadata().is_ok()
        || source.starts_with(&target)
    {
        return Err("Worktree destination already exists or is inaccessible");
    }
    // Git writes both the target and the shared administrative directory.
    let common = git(&source, &["rev-parse", "--git-common-dir"]).await?;
    let common = source
        .join(common.trim())
        .canonicalize()
        .map_err(|_| "Git directory unavailable")?;
    if !(api.worktree_access)(&common) {
        return Err("Worktree filesystem access denied");
    }
    let directory = target.to_str().ok_or("Invalid worktree directory")?;
    std::fs::create_dir_all(&parent).map_err(|_| "Worktree parent unavailable")?;
    // Recheck resolved paths after creating the parent, before Git can write.
    if parent
        .canonicalize()
        .map_err(|_| "Worktree parent unavailable")?
        != parent
        || !(api.worktree_access)(&target)
        || target.symlink_metadata().is_ok()
    {
        return Err("Worktree destination already exists or is inaccessible");
    }
    git(
        &source,
        &["worktree", "add", "--detach", "--", directory, branch],
    )
    .await?;
    target
        .canonicalize()
        .map_err(|_| "Created worktree unavailable")?
        .into_os_string()
        .into_string()
        .map_err(|_| "Invalid worktree directory")
}

// Resolve existing symlinks before extending a path through missing directories.
fn prospective_directory(path: &Path) -> Result<std::path::PathBuf, &'static str> {
    let mut resolved = std::path::PathBuf::new();
    for component in path.components() {
        match component {
            Component::ParentDir => {
                resolved.pop();
            }
            Component::CurDir => {}
            component => {
                resolved.push(component.as_os_str());
                match resolved.symlink_metadata() {
                    Ok(_) => {
                        resolved = resolved
                            .canonicalize()
                            .map_err(|_| "Worktree parent unavailable")?;
                        if !resolved.is_dir() {
                            return Err("Worktree parent unavailable");
                        }
                    }
                    Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                    Err(_) => return Err("Worktree parent unavailable"),
                }
            }
        }
    }
    Ok(resolved)
}

async fn git(directory: &Path, args: &[&str]) -> Result<String, &'static str> {
    let mut command = tokio::process::Command::new("git");
    command
        .current_dir(directory)
        .args(args)
        .stdin(std::process::Stdio::null())
        .kill_on_drop(true);
    let output = tokio::time::timeout(Duration::from_secs(15), command.output())
        .await
        .map_err(|_| "Git worktree operation timed out")?
        .map_err(|_| "Git worktree operation failed")?;
    if !output.status.success() {
        return Err("Git worktree operation failed");
    }
    String::from_utf8(output.stdout).map_err(|_| "Invalid Git response")
}
