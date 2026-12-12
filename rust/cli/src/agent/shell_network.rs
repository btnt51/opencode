use serde_json::{json, Value};
use std::net::Ipv4Addr;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Arc;

pub(super) struct Profile {
    pub policy: Value,
    workspace: PathBuf,
}

impl Profile {
    pub fn load(path: &str, directory: &str) -> super::Result<Self> {
        if !Path::new(path).is_absolute() {
            return Err("INVALID_ARGUMENTS");
        }
        let policy: Value =
            serde_json::from_slice(&std::fs::read(path).map_err(|_| "INVALID_ARGUMENTS")?)
                .map_err(|_| "INVALID_ARGUMENTS")?;
        let rules = policy["allow"].as_array().ok_or("INVALID_ARGUMENTS")?;
        if policy.as_object().is_none_or(|value| value.len() != 1) || rules.len() != 1 {
            return Err("INVALID_ARGUMENTS");
        }
        let rule = &rules[0];
        let host = rule["host"].as_str().ok_or("INVALID_ARGUMENTS")?;
        let address = host.parse::<Ipv4Addr>().map_err(|_| "INVALID_ARGUMENTS")?;
        let ports = rule["ports"].as_array().ok_or("INVALID_ARGUMENTS")?;
        if rule.as_object().is_none_or(|value| value.len() != 3)
            || !address.is_private()
            || address.to_string() != host
            || rule["private"] != true
            || ports.len() != 1
            || ports[0]
                .as_u64()
                .is_none_or(|port| !(1..=65535).contains(&port))
        {
            return Err("INVALID_ARGUMENTS");
        }
        Ok(Self {
            policy,
            workspace: std::fs::canonicalize(directory).map_err(|_| "INVALID_ARGUMENTS")?,
        })
    }

    pub fn workdir(&self, path: &Path) -> super::Result<PathBuf> {
        let resolved = std::fs::canonicalize(path).map_err(|_| "EXTERNAL_DIRECTORY_UNSUPPORTED")?;
        if !path.is_dir() || !resolved.starts_with(&self.workspace) {
            return Err("EXTERNAL_DIRECTORY_UNSUPPORTED");
        }
        Ok(resolved)
    }

    pub fn command(&self, root: &str, workdir: &Path, command: &str) -> Command {
        let mut wrapper = Command::new("/usr/bin/bwrap");
        wrapper.args([
            "--die-with-parent",
            "--new-session",
            "--unshare-all",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
            "--ro-bind",
            root,
            "/run/opencode-network",
        ]);
        for path in ["/usr", "/bin", "/sbin", "/lib", "/lib64"] {
            wrapper.args(["--ro-bind-try", path, path]);
        }
        wrapper.args(["--dir", "/etc"]);
        for path in [
            "/etc/ld.so.cache",
            "/etc/nsswitch.conf",
            "/etc/hosts",
            "/etc/ssl",
        ] {
            wrapper.args(["--ro-bind-try", path, path]);
        }
        wrapper.args(["--ro-bind", "/bin/bash", "/bin/bash", "--bind"]);
        wrapper.arg(&self.workspace).arg(&self.workspace);
        wrapper.arg("--chdir").arg(workdir).args([
            "--",
            "/usr/bin/python3",
            "/run/opencode-network/relay.py",
            "/bin/bash",
            "--noprofile",
            "--norc",
            "-c",
            command,
        ]);
        wrapper.env_clear();
        for (key, value) in std::env::vars_os() {
            if key.to_str().is_some_and(|key| {
                [
                    "COLORTERM",
                    "LANG",
                    "LC_ALL",
                    "LC_CTYPE",
                    "PATH",
                    "TERM",
                    "TZ",
                ]
                .contains(&key.to_uppercase().as_str())
            }) {
                wrapper.env(key, value);
            }
        }
        for key in ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"] {
            wrapper.env(key, "http://127.0.0.1:18080");
        }
        wrapper
            .env("NO_PROXY", "")
            .env("no_proxy", "")
            .env("OPENCODE_TERMINAL", "1")
            .env(
                "OPENCODE_BROKER_SOCKET",
                "/run/opencode-network/broker.sock",
            );
        wrapper
    }
}

pub(super) struct Lease {
    pub id: String,
    pub root: String,
}

pub(super) async fn open(
    bridge: &Arc<tokio::sync::Mutex<super::Bridge>>,
    profile: &Profile,
) -> super::Result<Lease> {
    let value = bridge
        .lock()
        .await
        .call(json!({"op":"shell.network.open","policy":profile.policy}))
        .await
        .map_err(|_| "NETWORK_POLICY_UNAVAILABLE")?;
    let id = value["lease"]
        .as_str()
        .filter(|value| !value.is_empty())
        .ok_or("NETWORK_POLICY_UNAVAILABLE")?
        .to_owned();
    let Some(root) = value["root"]
        .as_str()
        .filter(|root| Path::new(root).is_absolute())
    else {
        let _ = close(bridge, &id).await;
        return Err("NETWORK_POLICY_UNAVAILABLE");
    };
    Ok(Lease {
        id,
        root: root.to_owned(),
    })
}

pub(super) async fn close(
    bridge: &Arc<tokio::sync::Mutex<super::Bridge>>,
    id: &str,
) -> super::Result<()> {
    bridge
        .lock()
        .await
        .call(json!({"op":"shell.network.close","lease":id}))
        .await
        .map(|_| ())
        .map_err(|_| "NETWORK_POLICY_UNAVAILABLE")
}
