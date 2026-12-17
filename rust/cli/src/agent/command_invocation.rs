//! Explicit, trusted command interpolation owned by the native Agent.
use super::{permission, shell, shell_parse, storage_guard, Config, Connection, Result};
use opencode_rust::session_execution::CancelSignal;
use serde_json::{json, Value};
use std::{
    path::Path,
    process::Command,
    sync::{Arc, Mutex},
};

pub(super) async fn render(
    c: Arc<Config>,
    db: Arc<Mutex<Connection>>,
    session: &str,
    request: &Value,
    cancel: CancelSignal,
) -> Result<Value> {
    if c.filesystem_policy.is_some() || c.permission.is_none() {
        return Err("PERMISSION_DENIED");
    }
    let name = request["name"].as_str().ok_or("INVALID_REQUEST")?;
    let template = request["template"].as_str().ok_or("INVALID_REQUEST")?;
    let input = request["text"].as_str().ok_or("INVALID_REQUEST")?;
    let root = std::fs::canonicalize(&c.directory).map_err(|_| "PERMISSION_DENIED")?;
    let external = std::env::var_os("OPENCODE_CONFIG").ok_or("PERMISSION_DENIED")?;
    let external = std::fs::canonicalize(external).map_err(|_| "PERMISSION_DENIED")?;
    if external.starts_with(&root) {
        return Err("PERMISSION_DENIED");
    }
    let document = crate::plugin_config::parse_jsonc(
        &std::fs::read_to_string(external).map_err(|_| "PERMISSION_DENIED")?,
    )
    .ok_or("PERMISSION_DENIED")?;
    if document["commands"][name]["template"].as_str() != Some(template) {
        return Err("PERMISSION_DENIED");
    }
    let rendered = crate::command_render::arguments(template, input);
    let original = crate::command_render::shells(template);
    let fragments = crate::command_render::shells(&rendered);
    if original.is_empty()
        || original
            .iter()
            .map(|(_, code)| code)
            .ne(fragments.iter().map(|(_, code)| code))
    {
        return Err("PERMISSION_DENIED");
    }
    let gate = permission::Gate {
        config: c.clone(),
        db,
        session: session.to_owned(),
        source: json!({"type":"command","name":name}),
        cancel: cancel.clone(),
    };
    // Validate every static program before executing any of them. Argument
    // expansion may change prose, but must never contribute executable text.
    for (_, code) in &fragments {
        let parsed = shell_parse::scan(code)?;
        if parsed.commands.is_empty()
            || parsed.directories.iter().any(|target| {
                !shell_parse::internal(&super::write::normalize(&root.join(target)), &root)
            })
        {
            return Err("PERMISSION_DENIED");
        }
        let resources = parsed
            .commands
            .iter()
            .map(|command| command.resource.clone())
            .collect::<Vec<_>>();
        if !permission::explicitly_allowed(&c, "shell", &resources) {
            return Err("PERMISSION_DENIED");
        }
        gate.authorize("shell", resources, Value::Null).await?;
    }
    let mut output = String::new();
    let mut offset = 0;
    for (range, code) in fragments {
        let (process, _masks) = isolated(&c, &root, code)?;
        let result = shell::run(
            process,
            true,
            120000,
            &cancel,
            json!({"sessionID":session,"name":"shell","source":{"type":"command","name":name}}),
        )
        .await
        .map_err(|error| error.code)?;
        if result["cancelled"] == true {
            return Err("INTERRUPTED");
        }
        if result["timedOut"] == true || result["truncated"] == true || result["exit"] != 0 {
            return Err("TOOL_FAILED");
        }
        output.push_str(&rendered[offset..range.start]);
        output.push_str(result["stdout"].as_str().ok_or("TOOL_FAILED")?);
        offset = range.end;
    }
    output.push_str(&rendered[offset..]);
    Ok(json!(output))
}

#[cfg(target_os = "linux")]
fn isolated(c: &Config, root: &Path, code: &str) -> Result<(Command, Vec<std::fs::File>)> {
    let mut process = Command::new("/usr/bin/bwrap");
    process.args([
        "--die-with-parent",
        "--new-session",
        "--unshare-all",
        "--cap-drop",
        "ALL",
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
    process.args([
        "--dir",
        "/etc",
        "--ro-bind-try",
        "/etc/ld.so.cache",
        "/etc/ld.so.cache",
    ]);
    process.arg("--bind").arg(root).arg(root);
    let masks = storage_guard::protect(&mut process, c, Some(root))?;
    process
        .arg("--chdir")
        .arg(root)
        .args(["--", "/bin/bash", "--noprofile", "--norc", "-c", code]);
    process
        .env_clear()
        .env("PATH", "/usr/bin:/bin")
        .env("LANG", "C.UTF-8")
        .current_dir(root);
    Ok((process, masks))
}
#[cfg(not(target_os = "linux"))]
fn isolated(_: &Config, _: &Path, _: &str) -> Result<(Command, Vec<std::fs::File>)> {
    Err("PERMISSION_DENIED")
}
