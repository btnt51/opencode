#!/usr/bin/env python3
"""Black-box checks for the published Magic Context plugin on a bound CLI."""

import argparse
import errno
import hashlib
import json
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


PLUGIN_ID = "opencode-magic-context"
STDOUT_TAIL_BYTES = 4096
REQUEST_CAP_SECONDS = 8


class StartupOutput:
    def __init__(self):
        self.tail = bytearray()
        self.port = None
        self.ready = threading.Event()

    def read(self, stream):
        import re

        pattern = re.compile(rb"server listening on http://127\.0\.0\.1:(\d+)")
        pending = bytearray()
        while chunk := os.read(stream.fileno(), 4096):
            self.tail.extend(chunk)
            if len(self.tail) > STDOUT_TAIL_BYTES:
                del self.tail[:-STDOUT_TAIL_BYTES]
            pending.extend(chunk)
            match = pattern.search(pending)
            if match and self.port is None:
                self.port = int(match.group(1))
                self.ready.set()
            if len(pending) > 8192:
                del pending[:-8192]


def file_digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def locate(ref, binding_path):
    path = pathlib.Path(ref["path"])
    return path if path.is_absolute() else binding_path.parent / path


def verify_ref(path, ref):
    if not path.is_file():
        raise AssertionError("bound file missing")
    if path.stat().st_size != int(ref["bytes"]):
        raise AssertionError("bound file size mismatch")
    if file_digest(path) != str(ref["sha256"]).lower():
        raise AssertionError("bound file SHA-256 mismatch")


def archive_files(archive_path):
    result = {}
    with tarfile.open(archive_path, "r:*") as archive:
        for member in archive.getmembers():
            name = pathlib.PurePosixPath(member.name)
            if not name.parts or name.parts[0] != "package":
                continue
            if member.isfile():
                relative = pathlib.PurePosixPath(*name.parts[1:]).as_posix()
                stream = archive.extractfile(member)
                if stream is None:
                    raise AssertionError("archive contains unreadable regular file")
                result[relative] = stream.read()
            elif not (member.isdir() or member.issym() or member.islnk()):
                raise AssertionError("archive contains unsupported entry")
    if not result:
        raise AssertionError("archive has no package files")
    return result


def regular_files(package):
    result = {}
    for path in package.rglob("*"):
        if path.is_symlink():
            continue
        if path.is_file():
            result[path.relative_to(package).as_posix()] = path.read_bytes()
    return result


def request(base, password, method, route, timeout):
    import base64

    headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()}
    req = urllib.request.Request(base + route, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=max(0.1, timeout)) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    if status != 200:
        raise AssertionError(f"{method} public endpoint returned HTTP {status}")
    return json.loads(raw) if raw else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    root = pathlib.Path(args.owned_root).resolve()
    binding_path = pathlib.Path(args.binding).resolve()
    result = {"stage": "MC01", "checks": {}, "cleanup": {}}
    proc = None
    port = None
    password = "owned-MC01-synthetic-password"
    try:
        root.mkdir(parents=True, exist_ok=True)
        binding = json.loads(binding_path.read_text())
        binary_ref = binding["binary"]
        archive_ref = binding["pluginArchive"]
        lock_ref = binding["fixtureLock"]
        binary = pathlib.Path(args.binary).resolve()
        if binary != locate(binary_ref, binding_path).resolve():
            raise AssertionError("binary argument does not match binding.binary.path")
        archive = locate(archive_ref, binding_path)
        lockfile = locate(lock_ref, binding_path)
        verify_ref(binary, binary_ref)
        verify_ref(archive, archive_ref)
        verify_ref(lockfile, lock_ref)
        for ref in binding["pinnedSources"]:
            verify_ref(locate(ref, binding_path), ref)
        result["checks"]["bound_refs"] = "pass"

        fixture_root = pathlib.Path(binding["fixtureRoot"]).resolve()
        fixture_package = fixture_root / "node_modules" / "@cortexkit" / "opencode-magic-context"
        if not fixture_package.is_dir():
            raise AssertionError("staged installed plugin package is missing")
        expected = archive_files(archive)
        installed = regular_files(fixture_package)
        if installed.keys() != expected.keys() or any(installed[name] != expected[name] for name in expected):
            raise AssertionError("installed plugin regular files differ from the bound archive")
        result["checks"]["installed_archive_bytes"] = "pass"

        dependencies = root / "dependencies"
        shutil.copytree(fixture_root / "node_modules", dependencies / "node_modules", symlinks=True)
        package = dependencies / "node_modules" / "@cortexkit" / "opencode-magic-context"
        result["checks"]["fixture_copy"] = "pass"

        home = root / "home"
        xdg_config = home / ".config"
        config = root / "config"
        project = root / "project"
        xdg_data = root / "xdg-data"
        xdg_cache = root / "xdg-cache"
        xdg_state = root / "xdg-state"
        runtime = root / "runtime"
        tmp = root / "tmp"
        for path in (xdg_config, config, project, xdg_data, xdg_cache, xdg_state, runtime, tmp):
            path.mkdir(parents=True, exist_ok=True)
        magic_config = xdg_config / "cortexkit" / "magic-context.jsonc"
        magic_config.parent.mkdir(parents=True, exist_ok=True)
        magic_config.write_text(json.dumps({"auto_update": False, "embedding": {"provider": "off"}, "rerank": {"provider": "off"}, "compaction": {"enabled": False}}))
        (config / "opencode.json").write_text(json.dumps({"plugins": [str(package)], "compaction": {"auto": False, "prune": False}}))
        env = {
            "PATH": os.environ.get("PATH", ""), "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config), "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache), "XDG_STATE_HOME": str(xdg_state),
            "XDG_RUNTIME_DIR": str(runtime), "TMPDIR": str(tmp),
            "OPENCODE_CONFIG_DIR": str(config), "OPENCODE_PASSWORD": password,
            "OPENCODE_DISABLE_MODELS_FETCH": "1", "OPENCODE_DISABLE_AUTOUPDATE": "1", "NO_COLOR": "1",
        }
        proc = subprocess.Popen([str(binary), "serve", "--hostname", "127.0.0.1", "--port", "0"], cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
        capture = StartupOutput()
        reader = threading.Thread(target=capture.read, args=(proc.stdout,), daemon=True)
        reader.start()
        deadline = min(started + int(binding["outerCapSeconds"]), time.monotonic() + int(binding["readinessSeconds"]))
        while time.monotonic() < deadline and not capture.ready.wait(0.2):
            if proc.poll() is not None:
                raise AssertionError("published server exited before readiness")
        if not capture.port:
            raise AssertionError("server readiness deadline exceeded")
        port = capture.port
        result["checks"]["server_ready"] = "pass"
        base = f"http://127.0.0.1:{port}"
        query = urllib.parse.urlencode({"location[directory]": str(project)})

        result["stage"] = "MC01-config"
        config_deadline = min(started + int(binding["outerCapSeconds"]), time.monotonic() + 20)
        config_rows = request(base, password, "GET", "/api/config?" + query, min(REQUEST_CAP_SECONDS, config_deadline - time.monotonic()))
        configured = isinstance(config_rows, list) and any(
            isinstance(row, dict) and isinstance(row.get("info"), dict)
            and str(package) in row["info"].get("plugins", [])
            for row in config_rows
        )
        result["config_check"] = {"document_count": len(config_rows) if isinstance(config_rows, list) else 0, "plugin_configured": configured}
        if not configured:
            raise AssertionError("scoped public config does not include the owned plugin directory")
        result["checks"]["scoped_config"] = "pass"

        result["stage"] = "MC02-plugin"
        plugin_deadline = min(started + int(binding["outerCapSeconds"]), time.monotonic() + 25)
        plugin_states = []
        plugin_errors = []
        while time.monotonic() < plugin_deadline:
            response = request(base, password, "GET", "/api/plugin?" + query, min(REQUEST_CAP_SECONDS, plugin_deadline - time.monotonic()))
            rows = response.get("data") if isinstance(response, dict) else None
            if not isinstance(rows, list):
                raise AssertionError("public plugin response data is not an array")
            target = [row for row in rows if isinstance(row, dict) and row.get("id") == PLUGIN_ID]
            plugin_states = [row.get("state", {}).get("status", "unknown") for row in target]
            plugin_errors = [str(row.get("state", {}).get("error", "")).replace(str(root), "<owned-root>").replace(password, "<synthetic-credential>")[:160] for row in target if row.get("state", {}).get("error")]
            if any(state == "active" for state in plugin_states):
                break
            time.sleep(0.25)
        result["plugin_inventory"] = {"states": plugin_states, "errors": plugin_errors}
        if "active" not in plugin_states:
            raise AssertionError("Magic Context plugin did not become active")
        result["checks"]["plugin_active"] = "pass"

        result["stage"] = "MC03-command"
        commands = request(base, password, "GET", "/api/command?" + query, REQUEST_CAP_SECONDS)
        rows = commands.get("data") if isinstance(commands, dict) else None
        if not isinstance(rows, list) or not any(isinstance(row, dict) and row.get("name") == "ctx-status" for row in rows):
            raise AssertionError("public command list does not contain ctx-status")
        result["checks"]["command_registered"] = "pass"
    except Exception as error:
        result["failure"] = str(error).replace(str(root), "<owned-root>").replace(password, "<synthetic-credential>")[:300]
    finally:
        result["cleanup"]["readiness_reached_before_cleanup"] = bool(port)
        if proc is not None and proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        if "reader" in locals():
            reader.join(timeout=2)
        result["cleanup"]["server_reaped"] = proc is None or proc.poll() is not None
        if "capture" in locals():
            tail = bytes(capture.tail).replace(str(root).encode(), b"<owned-root>").replace(password.encode(), b"<synthetic-credential>")
            result["startup_output_tail"] = tail[-STDOUT_TAIL_BYTES:].decode("utf-8", errors="replace")
        if port is not None:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    refused = False
            except OSError as error:
                refused = error.errno == errno.ECONNREFUSED
            result["cleanup"]["connection_refused"] = refused
        result["elapsed_seconds"] = round(time.monotonic() - started, 2)
        root.mkdir(parents=True, exist_ok=True)
        (root / "result.json").write_text(json.dumps(result, sort_keys=True) + "\n")
    return 1 if "failure" in result or result["cleanup"].get("connection_refused") is not True or not result["cleanup"].get("server_reaped") else 0


if __name__ == "__main__":
    sys.exit(main())
