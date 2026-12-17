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
    if method == "DELETE" {
        let invalid = |message: &str| {
            reply(
                400,
                json!({"_tag":"InvalidRequestError","message":message,"kind":"Payload"}),
            )
        };
        let Some(force) = body.get("force") else {
            return invalid("Missing key\n  at [\"force\"]");
        };
        let Some(force) = force.as_bool() else {
            return invalid("Expected boolean\n  at [\"force\"]");
        };
        let _admission = api.admission.lock().await;
        return match remove(api, root, body, force).await {
            Ok(directory) => {
                if api
                    .db
                    .lock()
                    .unwrap()
                    .execute(
                        "DELETE FROM tui_worktrees WHERE project=?1 AND directory=?2",
                        params![project, directory],
                    )
                    .is_err()
                {
                    return failure(503, "Worktree inventory unavailable");
                }
                api.event("worktree.updated", json!({"projectID":project}));
                Response::builder()
                    .status(204)
                    .body(Full::new(Bytes::new()).boxed_unsync())
                    .unwrap()
            }
            Err(message) => reply(
                400,
                json!({"_tag":"WorktreeError","name":"WorktreeError","data":{"message":message,"forceRequired":null}}),
            ),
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
        Err(error) => reply(
            400,
            json!({"_tag":"WorktreeError","name":"WorktreeError","data":{"message":error.message,"forceRequired":error.force_required}}),
        ),
    }
}

struct CreateError {
    message: String,
    force_required: Option<bool>,
}
impl From<&'static str> for CreateError {
    fn from(message: &'static str) -> Self {
        Self {
            message: message.to_owned(),
            force_required: None,
        }
    }
}

async fn create(api: &Api, root: &str, body: &Value) -> Result<String, CreateError> {
    let source = match body.get("from") {
        None => Path::new(root).to_path_buf(),
        Some(Value::String(value)) if Path::new(value).is_absolute() => Path::new(value)
            .canonicalize()
            .map_err(|_| "Worktree source unavailable")?,
        _ => return Err("Invalid worktree source".into()),
    };
    // This atom accepts the canonical checkout and this server's checkout only.
    let checkout = Path::new(&api.directory)
        .canonicalize()
        .map_err(|_| "Worktree source unavailable")?;
    if source != Path::new(root) && source != checkout {
        return Err("Worktree source is not a known checkout of this project".into());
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
        _ => return Err("Invalid worktree branch".into()),
    };
    let target = Path::new(parent).join(name);
    if !(api.worktree_access)(&source) || !(api.worktree_access)(&target) {
        return Err("Worktree filesystem access denied".into());
    }
    let parent = prospective_directory(Path::new(parent))?;
    let target = destination(api, &source, &parent, name)?;
    // Git writes both the target and the shared administrative directory.
    let common = git(&source, &["rev-parse", "--git-common-dir"]).await?;
    let common = source
        .join(common.trim())
        .canonicalize()
        .map_err(|_| "Git directory unavailable")?;
    if !(api.worktree_access)(&common) {
        return Err("Worktree filesystem access denied".into());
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
        return Err("Worktree destination already exists or is inaccessible".into());
    }
    let output = git_output(
        &source,
        &["worktree", "add", "--detach", "--", directory, branch],
    )
    .await?;
    if !output.status.success() {
        let message = String::from_utf8_lossy(&output.stderr).trim().to_owned();
        return Err(CreateError {
            message: if message.is_empty() {
                "Git worktree operation failed".to_owned()
            } else {
                message
            },
            force_required: Some(false),
        });
    }
    target
        .canonicalize()
        .map_err(|_| "Created worktree unavailable")?
        .into_os_string()
        .into_string()
        .map_err(|_| CreateError::from("Invalid worktree directory"))
}

fn destination(
    api: &Api,
    source: &Path,
    parent: &Path,
    name: &str,
) -> Result<std::path::PathBuf, CreateError> {
    for suffix in 1..=10 {
        let target = parent.join(if suffix == 1 {
            name.to_owned()
        } else {
            format!("{name}-{suffix}")
        });
        if !(api.worktree_access)(&target) || source.starts_with(&target) {
            return Err("Worktree filesystem access denied".into());
        }
        match target.symlink_metadata() {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(target),
            Err(_) => return Err("Worktree destination unavailable".into()),
            Ok(_) if suffix == 10 => {
                return Err(CreateError {
                    message: format!("Worktree destination already exists: {}", target.display()),
                    force_required: None,
                })
            }
            Ok(_) => {}
        }
    }
    Err("Worktree destination unavailable".into())
}

async fn remove(api: &Api, root: &str, body: &Value, force: bool) -> Result<String, String> {
    let directory = body["directory"]
        .as_str()
        .filter(|directory| Path::new(directory).is_absolute())
        .ok_or("Worktree directory required")?;
    let root = Path::new(root)
        .canonicalize()
        .map_err(|_| "Worktree source unavailable")?;
    let checkout = Path::new(&api.directory)
        .canonicalize()
        .map_err(|_| "Worktree source unavailable")?;
    if !(api.worktree_access)(Path::new(directory)) || !(api.worktree_access)(&root) {
        return Err("Worktree filesystem access denied".into());
    }
    let target = Path::new(directory)
        .canonicalize()
        .map_err(|_| "Worktree directory unavailable")?;
    if target == root
        || target == checkout
        || root.starts_with(&target)
        || checkout.starts_with(&target)
    {
        return Err(format!("Invalid worktree directory: {}", target.display()));
    }
    if target != Path::new(directory) || !(api.worktree_access)(&target) {
        return Err("Worktree directory must be canonical and accessible".into());
    }
    // Inventory contains only the Git strategy published after this server's creation.
    let registered = api
        .db
        .lock()
        .unwrap()
        .query_row(
            "SELECT 1 FROM tui_worktrees WHERE project=?1 AND directory=?2",
            params![
                api.project["id"].as_str().ok_or("Invalid project")?,
                directory
            ],
            |_| Ok(()),
        )
        .optional()
        .map_err(|_| "Worktree inventory unavailable")?
        .is_some();
    if !registered {
        return Err(format!("Invalid worktree directory: {}", target.display()));
    }
    let common = git(&root, &["rev-parse", "--git-common-dir"]).await?;
    let common = root
        .join(common.trim())
        .canonicalize()
        .map_err(|_| "Git directory unavailable")?;
    let target_common = git(&target, &["rev-parse", "--git-common-dir"]).await?;
    let target_common = target
        .join(target_common.trim())
        .canonicalize()
        .map_err(|_| "Git directory unavailable")?;
    if common != target_common
        || !(api.worktree_access)(&common)
        || !(api.worktree_access)(&target_common)
    {
        return Err("Worktree Git directory is not permitted".into());
    }
    let top = git(&target, &["rev-parse", "--show-toplevel"]).await?;
    if Path::new(top.trim())
        .canonicalize()
        .map_err(|_| "Worktree directory unavailable")?
        != target
    {
        return Err("Invalid worktree root".into());
    }
    let mut args = vec!["worktree", "remove"];
    if force {
        args.push("--force");
    }
    args.extend(["--", directory]);
    git(&root, &args).await?;
    Ok(directory.to_owned())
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

async fn git_output(directory: &Path, args: &[&str]) -> Result<std::process::Output, &'static str> {
    let mut command = std::process::Command::new("git");
    command
        .current_dir(directory)
        .args(args)
        .stdin(std::process::Stdio::null());
    super::super::super::configure_child(&mut command)
        .map_err(|_| "Git worktree operation failed")?;
    let mut command = tokio::process::Command::from(command);
    command.kill_on_drop(true);
    let output = tokio::time::timeout(Duration::from_secs(15), command.output())
        .await
        .map_err(|_| "Git worktree operation timed out")?
        .map_err(|_| "Git worktree operation failed")?;
    Ok(output)
}

async fn git(directory: &Path, args: &[&str]) -> Result<String, &'static str> {
    let output = git_output(directory, args).await?;
    if !output.status.success() {
        return Err("Git worktree operation failed");
    }
    String::from_utf8(output.stdout).map_err(|_| "Invalid Git response")
}
