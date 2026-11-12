use super::Result;
use std::ffi::CStr;
use std::path::{Path, PathBuf};
use tree_sitter::{Node, Parser};

pub(super) struct Command {
    pub resource: String,
    pub save: String,
}
pub(super) struct Scan {
    pub commands: Vec<Command>,
    pub directories: Vec<PathBuf>,
}

pub(super) fn scan(source: &str) -> Result<Scan> {
    let mut parser = Parser::new();
    parser
        .set_language(&tree_sitter_bash::LANGUAGE.into())
        .map_err(|_| "TOOL_FAILED")?;
    let tree = parser.parse(source, None).ok_or("TOOL_FAILED")?;
    let mut result = Scan {
        commands: Vec::new(),
        directories: Vec::new(),
    };
    let mut cursor = tree.walk();
    // Preorder matches descendantsOfType("command"), including nested substitutions
    // and unexecuted branches. Grammar error nodes do not blanket-reject Bash input.
    loop {
        let node = cursor.node();
        if node.kind() == "command" {
            let tokens = parts(node, source)?;
            if let Some(name) = tokens.first() {
                if [
                    "cd",
                    "chdir",
                    "popd",
                    "pushd",
                    "push-location",
                    "set-location",
                ]
                .contains(name)
                {
                    for token in tokens
                        .iter()
                        .skip(1)
                        .filter(|token| !token.starts_with('-'))
                    {
                        if let Some(directory) = directory(token)? {
                            result.directories.push(directory);
                        }
                    }
                } else {
                    let resource = node
                        .parent()
                        .filter(|parent| parent.kind() == "redirected_statement")
                        .unwrap_or(node)
                        .utf8_text(source.as_bytes())
                        .map_err(|_| "TOOL_FAILED")?;
                    result.commands.push(Command {
                        resource: trim(resource).to_owned(),
                        save: format!("{} *", prefix(&tokens).join(" ")),
                    });
                }
            }
        }
        if cursor.goto_first_child() {
            continue;
        }
        loop {
            if cursor.goto_next_sibling() {
                break;
            }
            if !cursor.goto_parent() {
                return Ok(result);
            }
        }
    }
}
fn parts<'a>(node: Node<'_>, source: &'a str) -> Result<Vec<&'a str>> {
    let mut parts = Vec::new();
    for index in 0..node.child_count() {
        let Some(child) = node.child(index) else {
            continue;
        };
        if child.kind() == "command_elements" {
            for index in 0..child.child_count() {
                let Some(item) = child.child(index) else {
                    continue;
                };
                if ["command_argument_sep", "redirection"].contains(&item.kind()) {
                    continue;
                }
                parts.push(
                    item.utf8_text(source.as_bytes())
                        .map_err(|_| "TOOL_FAILED")?,
                );
            }
            continue;
        }
        if ![
            "command_name",
            "command_name_expr",
            "word",
            "string",
            "raw_string",
            "concatenation",
        ]
        .contains(&child.kind())
        {
            continue;
        }
        parts.push(
            child
                .utf8_text(source.as_bytes())
                .map_err(|_| "TOOL_FAILED")?,
        );
    }
    Ok(parts)
}
fn trim(text: &str) -> &str {
    text.trim_matches(|value| {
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
    })
}
fn directory(value: &str) -> Result<Option<PathBuf>> {
    let text = if let Some(quote) = value
        .chars()
        .next()
        .filter(|quote| ['\'', '"'].contains(quote))
    {
        value
            .strip_prefix(quote)
            .and_then(|value| value.strip_suffix(quote))
            .unwrap_or(value)
    } else {
        value
    };
    if text.contains(['$', '`']) || text.starts_with('(') {
        return Ok(None);
    }
    if text == "~" {
        return home().map(Some);
    }
    if let Some(tail) = text.strip_prefix("~/") {
        return home().map(|home| Some(home.join(tail)));
    }
    Ok(Some(PathBuf::from(text)))
}
fn home() -> Result<PathBuf> {
    if let Some(home) = std::env::var_os("HOME") {
        return Ok(PathBuf::from(home));
    }
    let mut buffer = vec![0u8; 16384];
    loop {
        let mut record = std::mem::MaybeUninit::<libc::passwd>::uninit();
        let mut found = std::ptr::null_mut();
        let status = unsafe {
            libc::getpwuid_r(
                libc::geteuid(),
                record.as_mut_ptr(),
                buffer.as_mut_ptr().cast(),
                buffer.len(),
                &mut found,
            )
        };
        if status == libc::ERANGE {
            buffer.resize(buffer.len() * 2, 0);
            continue;
        }
        if status != 0 || found.is_null() {
            return Err("TOOL_FAILED");
        }
        let record = unsafe { record.assume_init() };
        if record.pw_dir.is_null() {
            return Err("TOOL_FAILED");
        }
        let directory = unsafe { CStr::from_ptr(record.pw_dir) };
        return Ok(PathBuf::from(directory.to_string_lossy().into_owned()));
    }
}
fn prefix<'a>(tokens: &[&'a str]) -> Vec<&'a str> {
    for length in (1..=tokens.len().min(3)).rev() {
        if let Some(arity) = arity(&tokens[..length].join(" ")) {
            return tokens[..arity.min(tokens.len())].to_vec();
        }
    }
    tokens.iter().take(1).copied().collect()
}
fn arity(prefix: &str) -> Option<usize> {
    Some(match prefix {
        "cat" => 1,
        "cd" => 1,
        "chmod" => 1,
        "chown" => 1,
        "cp" => 1,
        "echo" => 1,
        "env" => 1,
        "export" => 1,
        "grep" => 1,
        "kill" => 1,
        "killall" => 1,
        "ln" => 1,
        "ls" => 1,
        "mkdir" => 1,
        "mv" => 1,
        "ps" => 1,
        "pwd" => 1,
        "rm" => 1,
        "rmdir" => 1,
        "sleep" => 1,
        "source" => 1,
        "tail" => 1,
        "touch" => 1,
        "unset" => 1,
        "which" => 1,
        "aws" => 3,
        "az" => 3,
        "bazel" => 2,
        "brew" => 2,
        "bun" => 2,
        "bun run" => 3,
        "bun x" => 3,
        "cargo" => 2,
        "cargo add" => 3,
        "cargo run" => 3,
        "cdk" => 2,
        "cf" => 2,
        "cmake" => 2,
        "composer" => 2,
        "consul" => 2,
        "consul kv" => 3,
        "crictl" => 2,
        "deno" => 2,
        "deno task" => 3,
        "doctl" => 3,
        "docker" => 2,
        "docker builder" => 3,
        "docker compose" => 3,
        "docker container" => 3,
        "docker image" => 3,
        "docker network" => 3,
        "docker volume" => 3,
        "eksctl" => 2,
        "eksctl create" => 3,
        "firebase" => 2,
        "flyctl" => 2,
        "gcloud" => 3,
        "gh" => 3,
        "git" => 2,
        "git config" => 3,
        "git remote" => 3,
        "git stash" => 3,
        "go" => 2,
        "gradle" => 2,
        "helm" => 2,
        "heroku" => 2,
        "hugo" => 2,
        "ip" => 2,
        "ip addr" => 3,
        "ip link" => 3,
        "ip netns" => 3,
        "ip route" => 3,
        "kind" => 2,
        "kind create" => 3,
        "kubectl" => 2,
        "kubectl kustomize" => 3,
        "kubectl rollout" => 3,
        "kustomize" => 2,
        "make" => 2,
        "mc" => 2,
        "mc admin" => 3,
        "minikube" => 2,
        "mongosh" => 2,
        "mysql" => 2,
        "mvn" => 2,
        "ng" => 2,
        "npm" => 2,
        "npm exec" => 3,
        "npm init" => 3,
        "npm run" => 3,
        "npm view" => 3,
        "npx" => 2,
        "nvm" => 2,
        "nx" => 2,
        "openssl" => 2,
        "openssl req" => 3,
        "openssl x509" => 3,
        "pip" => 2,
        "pipenv" => 2,
        "pnpm" => 2,
        "pnpm dlx" => 3,
        "pnpm exec" => 3,
        "pnpm run" => 3,
        "poetry" => 2,
        "podman" => 2,
        "podman container" => 3,
        "podman image" => 3,
        "psql" => 2,
        "pulumi" => 2,
        "pulumi stack" => 3,
        "python" => 2,
        "pyenv" => 2,
        "rake" => 2,
        "rbenv" => 2,
        "redis-cli" => 2,
        "rustup" => 2,
        "serverless" => 2,
        "sfdx" => 3,
        "skaffold" => 2,
        "sls" => 2,
        "sst" => 2,
        "swift" => 2,
        "systemctl" => 2,
        "terraform" => 2,
        "terraform workspace" => 3,
        "tmux" => 2,
        "turbo" => 2,
        "ufw" => 2,
        "vault" => 2,
        "vault auth" => 3,
        "vault kv" => 3,
        "vercel" => 2,
        "volta" => 2,
        "wp" => 2,
        "yarn" => 2,
        "yarn dlx" => 3,
        "yarn run" => 3,
        _ => return None,
    })
}

// Provisional placement guard; this does not authorize external directories,
// inspect arbitrary file arguments, or provide race-resistant filesystem access.
pub(super) fn internal(target: &Path, directory: &Path) -> bool {
    if !target.starts_with(super::write::normalize(directory)) {
        return false;
    }
    let Ok(root) = std::fs::canonicalize(directory) else {
        return false;
    };
    let mut ancestor = target;
    loop {
        match std::fs::canonicalize(ancestor) {
            Ok(path) => return path.starts_with(&root),
            Err(error)
                if matches!(
                    error.kind(),
                    std::io::ErrorKind::NotFound | std::io::ErrorKind::NotADirectory
                ) =>
            {
                let Some(parent) = ancestor.parent() else {
                    return false;
                };
                ancestor = parent;
            }
            Err(_) => return false,
        }
    }
}
