#!/usr/bin/env python3
"""Black-box clean-install qualification runner (public binding contract only)."""

import argparse
import base64
import hashlib
import json
import os
import pathlib
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]


def repo_path(path):
    value = pathlib.Path(path)
    return value if value.is_absolute() else REPO_ROOT / value


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def identity(path, spec):
    p = pathlib.Path(path)
    return p.is_file() and p.stat().st_size == spec["bytes"] and digest(p) == spec["sha256"]


def record(gates, name, ok):
    gates[name] = "passed" if ok else "failed"
    if not ok:
        raise RuntimeError(name)


def run(argv, **kw):
    text = kw.pop("text", True)
    return subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=text, **kw)


def env_for(home):
    config = home / ".config"
    data = home / ".local/share"
    cache = home / ".cache"
    state = home / ".local/state"
    runtime = home / ".runtime"
    tmp = home.parent / "tmp"
    for path in (config, data, cache, state, runtime, tmp):
        path.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "OPENCODE_PASSWORD")}
    env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(config),
                "XDG_DATA_HOME": str(data), "XDG_CACHE_HOME": str(cache),
                "XDG_STATE_HOME": str(state), "XDG_RUNTIME_DIR": str(runtime), "TMPDIR": str(tmp),
                "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                "SHELL": "/bin/sh"})
    return env


def chroot_command(root, cwd, argv):
    return ["/usr/sbin/chroot", str(root), "/bin/sh", "-c",
            'cd "$1" || exit 125; shift; exec "$@"', "clean-install", str(cwd), *map(str, argv)]


def install_cli(binding, binary, owned, work, gates, alpine=None):
    installer = binding["installer"]["path"]
    record(gates, "installer_identity", identity(installer, binding["installer"]))
    record(gates, "supplied_binary_identity", identity(binary, binding["binary"]))
    owned.mkdir(parents=True, exist_ok=True)
    home = owned / "home"
    home.mkdir(exist_ok=True)
    record(gates, "owned_workdir", work.is_absolute() and work.is_dir())
    prefix = home / ".opencode"
    config, data = home / ".config", home / ".local/share"
    record(gates, "clean_home", not any(home.iterdir()))
    record(gates, "clean_xdg", not config.exists() and not data.exists())
    record(gates, "clean_install_prefix", not prefix.exists())
    sentinel = home / ".bashrc"
    sentinel.write_text("# clean-install-sentinel\n")
    before = digest(sentinel)
    env = env_for(home)
    result = run(["/bin/bash", installer, "--binary", str(pathlib.Path(binary).resolve()),
                  "--no-modify-path"], env=env, timeout=binding.get("outerCapSeconds", 145),
                 cwd=str(work))
    record(gates, "installer_exit", result.returncode == 0)
    record(gates, "shell_rc_unchanged", digest(sentinel) == before)
    installed_cli = prefix / "bin/opencode"
    shim = prefix / "bin/opencode2"
    record(gates, "installed_opencode", installed_cli.is_file() and os.access(installed_cli, os.X_OK)
           and digest(installed_cli) == binding["binary"]["sha256"])
    record(gates, "installed_opencode2", shim.is_file() and os.access(shim, os.X_OK)
           and shim.read_bytes() == b'#!/bin/sh\nexec "$(dirname "$0")/opencode" "$@"\n')
    record(gates, "mode_opencode", installed_cli.is_file() and bool(installed_cli.stat().st_mode & stat.S_IXUSR))
    record(gates, "mode_opencode2", shim.is_file() and bool(shim.stat().st_mode & stat.S_IXUSR))
    if alpine:
        projected_paths = (home, pathlib.Path(env["XDG_CONFIG_HOME"]), pathlib.Path(env["XDG_DATA_HOME"]),
                           pathlib.Path(env["XDG_CACHE_HOME"]), pathlib.Path(env["XDG_STATE_HOME"]),
                           pathlib.Path(env["XDG_RUNTIME_DIR"]), pathlib.Path(env["TMPDIR"]), work)
        for path in projected_paths:
            dest = alpine / str(path).lstrip("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path.is_dir():
                shutil.copytree(path, dest, dirs_exist_ok=True, symlinks=True)
            else:
                shutil.copy2(path, dest)
        guest_paths = [alpine / str(path).lstrip("/") for path in projected_paths]
        record(gates, "alpine_guest_paths", all(path.is_dir() for path in projected_paths + tuple(guest_paths)))
    version_commands = []
    for name, installed in (("opencode", installed_cli), ("opencode2", shim)):
        argv = [str(installed), "--version"]
        v = run(chroot_command(alpine, work, argv) if alpine else argv,
                env=env, cwd=str(work), timeout=20, text=False)
        banner = f"opencode v{binding['version']}\n".encode()
        accepted_banners = {banner}
        if binding.get("tupleId") == "N01":
            accepted_banners.add(f"opencode2-node v{binding['version']}\n".encode())
        matched = v.stdout if v.stdout in accepted_banners else None
        version_commands.append({
            "argv": [installed.name, "--version"],
            "exitCode": v.returncode,
            "matchedBanner": matched.decode() if matched else None,
            "safeBanner": matched.decode() if matched else "<unmatched stdout omitted>",
            "stdoutSha256": hashlib.sha256(v.stdout).hexdigest(),
        })
        record(gates, "version_" + name, v.returncode == 0 and matched is not None)
    record(gates, "version_shim_banner_matches", version_commands[0]["matchedBanner"] is not None
           and version_commands[0]["matchedBanner"] == version_commands[1]["matchedBanner"])
    return home, prefix, env, version_commands


def loopback_url(value):
    parsed = urllib.parse.urlparse(value)
    return parsed.scheme in ("http", "https") and parsed.hostname in ("127.0.0.1", "::1", "localhost") and parsed.port is not None


def wait_readiness(proc, timeout):
    import selectors

    selector = selectors.DefaultSelector()
    selector.register(proc.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + timeout
    pending = b""
    try:
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return None
            events = selector.select(max(0, deadline - time.monotonic()))
            if not events:
                return None
            chunk = os.read(proc.stdout.fileno(), 65536)
            if not chunk:
                return None
            pending += chunk
            while b"\n" in pending:
                line, pending = pending.split(b"\n", 1)
                try:
                    item = json.loads(line)
                except (UnicodeDecodeError, ValueError):
                    continue
                if isinstance(item, dict) and isinstance(item.get("url"), str) and loopback_url(item["url"]):
                    return item["url"]
        return None
    finally:
        selector.close()


def serve_invocation(binary, work, alpine_root=None):
    args = [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"]
    command = chroot_command(alpine_root, work, args) if alpine_root else args
    return command, str(work)


def serve_evidence(phase, exit_code, stderr_bytes, stderr_sha256):
    return {"phase": phase, "exitCode": exit_code, "stderrBytes": stderr_bytes,
            "stderrSha256": stderr_sha256}


def serve(home, prefix, work, env, binding, gates, output, alpine_root=None):
    guest_work = alpine_root / str(work).lstrip("/") if alpine_root else work
    record(gates, "serve_workdir", work.is_absolute() and work.is_dir() and guest_work.is_dir())
    binary = prefix / "bin/opencode"
    password = "clean-install-test-private"
    child_env = dict(env)
    child_env["OPENCODE_PASSWORD"] = password
    command, cwd = serve_invocation(binary, work, alpine_root)
    stderr_summary = {"bytes": 0, "sha256": hashlib.sha256()}
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=child_env, cwd=cwd)
    def drain_stderr():
        for chunk in iter(lambda: proc.stderr.read(65536), b""):
            stderr_summary["bytes"] += len(chunk)
            stderr_summary["sha256"].update(chunk)
    stderr_reader = threading.Thread(target=drain_stderr, daemon=True)
    stderr_reader.start()
    ready = None
    try:
        output["serve"] = {"phase": "stdio_readiness", "exitCode": proc.poll()}
        ready = wait_readiness(proc, binding.get("requestTimeoutSeconds", 18))
        output["serve"]["exitCode"] = proc.poll()
        record(gates, "stdio_readiness", bool(ready))
        output["serve"]["phase"] = "api_info"
        auth = base64.b64encode(("opencode:" + password).encode()).decode()
        req = urllib.request.Request(ready.rstrip("/") + "/api/info",
                                     headers={"Authorization": "Basic " + auth})
        with urllib.request.urlopen(req, timeout=binding.get("requestTimeoutSeconds", 18)) as response:
            data = json.loads(response.read())
            record(gates, "api_info", response.status == 200 and data.get("version") == binding["version"])
        proc.stdin.close()
        output["serve"]["phase"] = "natural_eof_exit"
        try:
            proc.wait(timeout=binding.get("requestTimeoutSeconds", 18))
            natural = proc.returncode == 0
        except subprocess.TimeoutExpired:
            natural = False
        record(gates, "natural_eof_exit", natural)
        output["serve"]["phase"] = "process_reaped"
        record(gates, "process_reaped", proc.poll() is not None)
        output["serve"]["phase"] = "pid_absent"
        record(gates, "pid_absent", not pathlib.Path("/proc", str(proc.pid)).exists())
        output["serve"]["phase"] = "port_connection_refused"
        parsed = urllib.parse.urlparse(ready)
        with socket.socket() as s:
            s.settimeout(1)
            try:
                s.connect((parsed.hostname, parsed.port))
                refused = False
            except ConnectionRefusedError:
                refused = True
            except OSError:
                refused = False
        record(gates, "port_connection_refused", refused)
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        stderr_reader.join(timeout=5)
        output["serve"] = serve_evidence(
            output.get("serve", {}).get("phase", "serve_cleanup"), proc.returncode,
            stderr_summary["bytes"], stderr_summary["sha256"].hexdigest(),
        )
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()


def mount_bind(source, target):
    return run(["mount", "--bind", str(source), str(target)]).returncode == 0


def alpine_mounts(root):
    mounted = []
    (root / "proc").mkdir(parents=True, exist_ok=True)
    (root / "dev").mkdir(parents=True, exist_ok=True)
    (root / "dev/urandom").touch(exist_ok=True)
    (root / "dev/null").touch(exist_ok=True)
    for source, target in (("/proc", root / "proc"), ("/dev/urandom", root / "dev/urandom"),
                           ("/dev/null", root / "dev/null")):
        if not mount_bind(source, target):
            for path in reversed(mounted):
                run(["umount", str(path)])
            raise RuntimeError("alpine_mount")
        mounted.append(target)
    return mounted


def desktop(binding, binary, owned, gates):
    spec = binding["binary"]
    record(gates, "appimage_identity", identity(binary, spec))
    copied = owned / pathlib.Path(binary).name
    shutil.copyfile(binary, copied)
    copied.chmod(0o755)
    record(gates, "appimage_copy_identity", identity(copied, spec))
    extract_dir = owned / "extract-run"
    extract_dir.mkdir()
    p = run([str(copied), "--appimage-extract"], cwd=str(extract_dir), timeout=binding["outerCapSeconds"])
    record(gates, "appimage_extract", p.returncode == 0)
    root = extract_dir / "squashfs-root"
    desktop_spec = binding["desktop"]
    relbase = pathlib.Path(desktop_spec["binary"]["path"]).parent
    paths = {key: root / pathlib.Path(desktop_spec[key]["path"]).relative_to(relbase)
             for key in ("binary", "bundledCli", "bundledVersion", "appAsar")}
    for key in paths:
        record(gates, "extracted_" + key, identity(paths[key], desktop_spec[key]))
    observer_spec = binding["desktopObserver"]
    observer = repo_path(observer_spec["path"])
    record(gates, "observer_identity", identity(observer, observer_spec))
    fresh = dict(desktop_spec)
    fresh["task"] = binding["task"]
    fresh["baseline"] = binding["baseline"]
    for key, path in paths.items():
        fresh[key] = dict(desktop_spec[key])
        fresh[key]["path"] = str(path.resolve())
    fresh["appimage"] = dict(desktop_spec["appimage"])
    fresh["appimage"]["path"] = str(copied.resolve())
    for spec in fresh.values():
        if isinstance(spec, dict) and isinstance(spec.get("path"), str):
            spec["path"] = str(repo_path(spec["path"]).resolve())
    for source in fresh.get("pinnedSources", []):
        if isinstance(source, dict) and isinstance(source.get("path"), str):
            source["path"] = str(repo_path(source["path"]).resolve())
    observer_binding = dict(binding)
    observer_binding.pop("desktop", None)
    observer_binding.update(fresh)
    target = pathlib.Path(binding["freshObserverBinding"])
    record(gates, "fresh_observer_binding_absolute", target.is_absolute())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(observer_binding, sort_keys=True, indent=2) + "\n")
    p = run([sys.executable, "-B", str(observer), "--binding", str(target), "--binary",
             str(paths["binary"]), "--owned-root", str(owned)], timeout=binding["outerCapSeconds"])
    result_path = owned / "observer-result.json"
    if (owned / "result.json").exists():
        shutil.copyfile(owned / "result.json", result_path)
        try:
            observed = json.loads(result_path.read_text())
        except ValueError:
            observed = {}
    else:
        observed = {}
    record(gates, "observer_exit", p.returncode == 0)
    desktop_observation = observed.get("observation", {}).get("desktop", {})
    backend_observation = observed.get("observation", {}).get("backend", {})
    record(gates, "desktop_observer_contract",
           desktop_observation.get("windowObserved") is True
           and desktop_observation.get("packaged") is True
           and desktop_observation.get("version") == binding["version"]
           and desktop_observation.get("naturalExit") is True
           and desktop_observation.get("reaped") is True
           and desktop_observation.get("exitCode") == 0
           and isinstance(desktop_observation.get("pid"), int)
           and backend_observation.get("status") == 200
           and backend_observation.get("version") == binding["version"]
           and backend_observation.get("bundledCLIMatches") is True
           and isinstance(backend_observation.get("pid"), int))
    record(gates, "packaged_window_backend", observed.get("status") == "passed")
    return observed


def public_observer_result(observed):
    observation = observed.get("observation", {})
    desktop_state = observation.get("desktop", {}) if isinstance(observation, dict) else {}
    backend_state = observation.get("backend", {}) if isinstance(observation, dict) else {}
    cleanup = observed.get("cleanup", {})
    return {
        "status": observed.get("status"),
        "observation": {
            "desktop": {key: desktop_state[key] for key in (
                "version", "packaged", "windowObserved", "naturalExit", "reaped", "exitCode", "pid"
            )
                        if isinstance(desktop_state, dict) and key in desktop_state},
            "backend": {key: backend_state[key] for key in ("status", "version", "bundledCLIMatches", "pid")
                        if isinstance(backend_state, dict) and key in backend_state},
        },
        "cleanup": {key: value for key, value in cleanup.items()
                    if isinstance(value, bool)} if isinstance(cleanup, dict) else {},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    binding = json.loads(pathlib.Path(args.binding).read_text())
    owned = pathlib.Path(args.owned_root).resolve()
    owned.mkdir(parents=True, exist_ok=True)
    work = owned / "work"
    work.mkdir(parents=True, exist_ok=True)
    gates = {}
    output = {"task": binding.get("task"), "attempt": binding.get("attempt"),
              "tupleId": binding.get("tupleId"), "status": "failed", "gates": gates,
              "cleanup": {"ownedRoot": str(owned), "complete": False}}
    mounted = []
    try:
        byte_probe = run(["/usr/bin/printf", "bytes"], text=False)
        record(gates, "bytes_subprocess", byte_probe.returncode == 0 and byte_probe.stdout == b"bytes")
        if binding.get("tupleId") == "D06":
            observed = desktop(binding, args.binary, owned, gates)
            output["identity"] = {"version": binding["version"], "binarySha256": binding["binary"]["sha256"]}
            output["observer"] = public_observer_result(observed)
            record(gates, "observer_status", observed.get("status") == "passed")
        else:
            alpine_root = None
            if binding.get("tupleId") == "B04":
                template = pathlib.Path(binding["alpineTemplate"])
                alpine_root = owned / "alpine"
                shutil.copytree(template, alpine_root, dirs_exist_ok=True, symlinks=True)
                record(gates, "alpine_template", alpine_root.is_dir())
                for path in ("/lib/ld-musl-aarch64.so.1", "/etc/alpine-release"):
                    record(gates, "alpine_file_" + pathlib.Path(path).name,
                           (alpine_root / path.lstrip("/")).is_file())
                release = (alpine_root / "etc/alpine-release").read_text().strip()
                record(gates, "alpine_release", release == "3.23.8")
                work = owned / "work"
                work.mkdir(parents=True, exist_ok=True)
                guest_work = alpine_root / str(work).lstrip("/")
                guest_work.mkdir(parents=True, exist_ok=True)
                record(gates, "alpine_probe_workdir", work.is_absolute() and work.is_dir() and guest_work.is_dir())
                probe = run(chroot_command(alpine_root, work, [
                    "/bin/sh", "-c",
                    'uname -m && cat /etc/alpine-release && /lib/ld-musl-aarch64.so.1 2>&1 | head -n 2',
                ]), cwd=str(work), text=False)
                lines = probe.stdout.decode("utf-8", errors="replace").splitlines()
                expected_lines = [
                    "aarch64", binding.get("alpineVersion", "3.23.8"),
                    "musl libc (aarch64)", "Version " + binding.get("muslVersion", "1.2.5"),
                ]
                output["alpineIdentityProbe"] = {
                    "exitCode": probe.returncode,
                    "expectedLinesMatched": probe.returncode == 0 and lines == expected_lines,
                    "stdoutSha256": hashlib.sha256(probe.stdout).hexdigest(),
                }
                record(gates, "alpine_public_probe", output["alpineIdentityProbe"]["expectedLinesMatched"])
                mounted = alpine_mounts(alpine_root)
                output["cleanup"]["mounts"] = []
                for path in mounted:
                    verified = run(["mountpoint", "-q", str(path)]).returncode == 0
                    record(gates, "mount_" + path.name, verified)
                    output["cleanup"]["mounts"].append({"path": str(path), "verified": verified})
            home, prefix, env, output["versionCommands"] = install_cli(
                binding, args.binary, owned, work, gates, alpine=alpine_root)
            output["identity"] = {"version": binding["version"], "binarySha256": binding["binary"]["sha256"]}
            if alpine_root:
                serve(home, prefix, work, env, binding, gates, output, alpine_root=alpine_root)
            else:
                serve(home, prefix, work, env, binding, gates, output)
        output["status"] = "passed"
    except Exception as exc:
        output["failure"] = str(exc) if str(exc).isidentifier() else "public_gate_failed"
    finally:
        failure_phase = next(reversed(gates), "setup")
        unmounted = True
        for path in reversed(mounted):
            unmounted = run(["umount", str(path)]).returncode == 0 and unmounted
        gates["mounts_released"] = "passed" if unmounted else "failed"
        output["cleanup"]["mountsReleased"] = unmounted
        output["cleanup"]["complete"] = unmounted
        output["phase"] = failure_phase
        if not unmounted:
            output["status"] = "failed"
            output["failure"] = "mounts_released"
        (owned / "result.json").write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
    return 0 if output["status"] == "passed" and output["cleanup"]["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
