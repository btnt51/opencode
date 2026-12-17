use super::*;

// This protects only the native database's selected paths, not arbitrary JS or
// aliases/descriptors/future sidecars. Keep the existing filesystem and devices.
#[cfg(target_os = "linux")]
pub(super) fn command(c: &Config) -> Result<(Command, Vec<std::fs::File>)> {
    let mut command = Command::new("/usr/bin/bwrap");
    command.args([
        "--unshare-user",
        "--die-with-parent",
        "--bind",
        "/",
        "/",
        "--dev-bind",
        "/dev",
        "/dev",
        "--cap-drop",
        "ALL",
    ]);
    let masks = protect(&mut command, c, None)?;
    command.arg("--").arg(&c.bun);
    Ok((command, masks))
}

#[cfg(target_os = "linux")]
pub(super) fn protect(
    command: &mut Command,
    c: &Config,
    visible: Option<&std::path::Path>,
) -> Result<Vec<std::fs::File>> {
    use std::os::fd::AsRawFd;
    use std::os::unix::process::CommandExt;
    let mut masks = Vec::new();
    for suffix in ["", "-wal", "-shm", "-journal"] {
        let path = format!("{}{suffix}", c.db);
        if visible.is_some_and(|root| !std::path::Path::new(&path).starts_with(root)) {
            continue;
        }
        match std::fs::metadata(&path) {
            Ok(metadata) if metadata.is_file() => {}
            Err(error) if !suffix.is_empty() && error.kind() == io::ErrorKind::NotFound => continue,
            _ => return Err("BRIDGE_FAILED"),
        }
        // bwrap consumes and closes each descriptor. A separate empty source
        // supplies each read-only mode-000 mask without creating host files.
        let mask = std::fs::File::open("/dev/null").map_err(|_| "BRIDGE_FAILED")?;
        command.args([
            "--perms",
            "000",
            "--ro-bind-data",
            &mask.as_raw_fd().to_string(),
            &path,
        ]);
        masks.push(mask);
    }
    let descriptors: Vec<_> = masks.iter().map(AsRawFd::as_raw_fd).collect();
    // Inherit only these explicit empty sources through exec into bwrap. It
    // closes them during mount setup, before starting Bun; 0–2 remain pipes.
    unsafe {
        command.pre_exec(move || {
            for fd in &descriptors {
                if libc::fcntl(*fd, libc::F_SETFD, 0) == -1 {
                    return Err(io::Error::last_os_error());
                }
            }
            Ok(())
        });
    }
    Ok(masks)
}

#[cfg(not(target_os = "linux"))]
pub(super) fn command(c: &Config) -> Result<(Command, Vec<std::fs::File>)> {
    Ok((Command::new(&c.bun), Vec::new()))
}
