#!/usr/bin/env python3
"""Black-box checks for the unchanged Direnv plugin on the v2.3.2 CLI binding."""

import argparse
import errno
import hashlib
import json
import os
import pathlib
import re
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


PLUGIN_ID = "direnv"
MARKER = "direnv-231"
STDOUT_TAIL_BYTES = 4096


class StartupOutput:
    def __init__(self):
        self.count = 0
        self.digest = hashlib.sha256()
        self.tail = bytearray()
        self.match_buffer = bytearray()
        self.port = None
        self.ready = threading.Event()

    def read(self, stream):
        pattern = re.compile(rb"server listening on http://127\.0\.0\.1:(\d+)")
        while chunk := os.read(stream.fileno(), 4096):
            self.count += len(chunk)
            self.digest.update(chunk)
            self.tail.extend(chunk)
            if len(self.tail) > STDOUT_TAIL_BYTES:
                del self.tail[:-STDOUT_TAIL_BYTES]
            self.match_buffer.extend(chunk)
            match = pattern.search(self.match_buffer)
            if match and self.port is None:
                self.port = int(match.group(1))
                self.ready.set()
            if len(self.match_buffer) > 8192:
                del self.match_buffer[:-8192]


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify_ref(path, ref):
    if not path.is_file():
        raise AssertionError(f"bound file missing: {path.name}")
    if path.stat().st_size != int(ref["bytes"]):
        raise AssertionError(f"size mismatch: {path.name}")
    if digest(path) != str(ref["sha256"]).lower():
        raise AssertionError(f"SHA-256 mismatch: {path.name}")


def read_binding(path):
    binding = json.loads(path.read_text())
    return binding, binding["binary"], binding["pluginArchive"], binding["direnv"]


def locate(ref, binding_path):
    path = pathlib.Path(ref["path"])
    return path if path.is_absolute() else binding_path.parent / path


def safe_extract(archive_path, destination, member_names):
    names = set(member_names)
    if not names:
        raise AssertionError("binding has no bounded archive member list")
    with tarfile.open(archive_path, "r:*") as archive:
        members = {item.name: item for item in archive.getmembers() if item.name in names}
        if set(members) != names:
            raise AssertionError("archive does not contain exactly the bound members")
        for name, item in members.items():
            target = (destination / name).resolve()
            if not target.is_relative_to(destination.resolve()) or not (item.isfile() or item.isdir()):
                raise AssertionError("unsafe archive member")
        archive.extractall(destination, members=[members[name] for name in sorted(names)], filter="data")


def request(base, password, method, route, body=None, expected=None, timeout=3):
    headers = {"Authorization": "Basic " + __import__("base64").b64encode(("opencode:" + password).encode()).decode()}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(base + route, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    if expected is not None and status != expected:
        raise AssertionError(f"{method} {route} returned HTTP {status}, expected {expected}")
    return status, json.loads(raw) if raw else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    root = pathlib.Path(args.owned_root).resolve()
    binding_path = pathlib.Path(args.binding).resolve()
    result = {"stage": "DE231", "checks": {}, "cleanup": {}}
    proc = None
    port = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        binding, cli_ref, archive_ref, direnv_ref = read_binding(binding_path)
        stage_limit = int(binding["outerCapSeconds"])
        cli = pathlib.Path(args.binary).resolve()
        if cli != locate(cli_ref, binding_path).resolve():
            raise AssertionError("binary argument does not match binding.binary.path")
        archive = locate(archive_ref, binding_path)
        direnv = locate(direnv_ref, binding_path)
        verify_ref(cli, cli_ref)
        verify_ref(archive, archive_ref)
        verify_ref(direnv, direnv_ref)
        for ref in binding["pinnedSources"]:
            verify_ref(locate(ref, binding_path), ref)
        result["checks"]["bound_refs"] = "pass"
        result["checks"]["pinned_sources"] = "pass"

        members = binding["entryFiles"]
        if not isinstance(members, list) or not members or any(not name.startswith("package/") for name in members):
            raise AssertionError("binding entryFiles must be the exact package/ member list")
        package = root / "plugin"
        package.mkdir()
        safe_extract(archive, package, [str(name) for name in members])
        package = package / "package"
        result["checks"]["bounded_extract"] = "pass"

        home = root / "home"
        config = root / "config"
        project = root / "project"
        xdg = root / "xdg"
        state = root / "state"
        runtime = root / "runtime"
        tmp = root / "tmp"
        for path in (config, project, xdg, state, runtime, tmp):
            path.mkdir(parents=True, exist_ok=True)
        (project / ".envrc").write_text(f"export EPIC1_DIRENV={MARKER}\n")
        (config / "opencode.json").write_text(json.dumps({"plugins": [str(package)]}))
        password = "owned-DE231-synthetic-password"
        env = {"PATH": str(direnv.parent) + os.pathsep + os.environ.get("PATH", ""), "HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"), "XDG_DATA_HOME": str(xdg / "data"), "XDG_CACHE_HOME": str(xdg / "cache"), "XDG_STATE_HOME": str(state), "XDG_RUNTIME_DIR": str(runtime), "TMPDIR": str(tmp), "OPENCODE_CONFIG_DIR": str(config), "OPENCODE_PASSWORD": password, "OPENCODE_DISABLE_MODELS_FETCH": "1", "OPENCODE_DISABLE_AUTOUPDATE": "1", "NO_COLOR": "1"}
        allow = subprocess.run([str(direnv), "allow"], cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8, check=False)
        if allow.returncode != 0:
            raise AssertionError("direnv allow failed")
        result["checks"]["allow"] = "pass"

        proc = subprocess.Popen([str(cli), "serve", "--hostname", "127.0.0.1", "--port", "0"], cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
        capture = StartupOutput()
        reader = threading.Thread(target=capture.read, args=(proc.stdout,), daemon=True)
        reader.start()
        deadline = min(started + stage_limit, time.monotonic() + int(binding["readinessSeconds"]))
        while time.monotonic() < deadline and not capture.ready.wait(0.25):
            if proc.poll() is not None:
                raise AssertionError("published server exited before readiness")
        if capture.ready.is_set():
            port = capture.port
        if not port:
            raise AssertionError("server readiness deadline exceeded")
        result["checks"]["server_ready"] = "pass"
        base = f"http://127.0.0.1:{port}"
        query = urllib.parse.urlencode({"location[directory]": str(project)})
        result["http_stage"] = "config"
        config_deadline = min(started + stage_limit, time.monotonic() + 30)
        _, config_entries = request(base, password, "GET", "/api/config?" + query, expected=200, timeout=min(30, max(0.1, config_deadline - time.monotonic())))
        if not isinstance(config_entries, list):
            raise AssertionError("public config response is not an array")
        configured = any(str(package) in entry["info"].get("plugins", []) for entry in config_entries if isinstance(entry, dict) and isinstance(entry.get("info"), dict) and isinstance(entry["info"].get("plugins", []), list))
        result["config_check"] = {"document_count": len(config_entries), "plugin_configured": configured}
        if not configured:
            raise AssertionError("scoped public config does not include the owned plugin directory")
        result["http_stage"] = "plugin_inventory"
        inventory_requests = 0
        inventory_diagnostics = {"request_count": 0, "state_counts": {}, "direnv_states": [], "direnv_errors": []}
        inventory_deadline = min(started + stage_limit, time.monotonic() + 30)
        while time.monotonic() < inventory_deadline:
            _, plugins = request(base, password, "GET", "/api/plugin?" + query, expected=200, timeout=min(8, max(0.1, inventory_deadline - time.monotonic())))
            inventory_requests += 1
            rows = plugins["data"]
            state_counts = {}
            direnv_rows = []
            for row in rows:
                state = row.get("state", {})
                status = str(state.get("status", "unknown"))
                state_counts[status] = state_counts.get(status, 0) + 1
                if row.get("id") == PLUGIN_ID:
                    direnv_rows.append(row)
            inventory_diagnostics["request_count"] = inventory_requests
            inventory_diagnostics["state_counts"] = state_counts
            inventory_diagnostics["direnv_states"] = [row.get("state", {}).get("status", "unknown") for row in direnv_rows]
            inventory_diagnostics["direnv_errors"] = [str(row.get("state", {}).get("error", "")).replace(str(root), "<owned-root>").replace(password, "<synthetic-credential>")[:150] for row in direnv_rows if row.get("state", {}).get("error")]
            if any(row.get("state", {}).get("status") == "active" for row in direnv_rows):
                result["checks"]["basic_auth"] = "pass"
                result["checks"]["plugin_active"] = "pass"
                break
            time.sleep(0.25)
        result["plugin_inventory"] = inventory_diagnostics
        if "plugin_active" not in result["checks"]:
            raise AssertionError("Direnv plugin did not become active")

        result["http_stage"] = "shell_create"
        _, shell = request(base, password, "POST", "/api/shell?" + query, {"command": "printf '%s' \"$EPIC1_DIRENV\"", "cwd": str(project)}, expected=200, timeout=8)
        shell_id = shell["data"]["id"]
        result["checks"]["shell_create"] = "pass"
        deadline = min(started + stage_limit, time.monotonic() + 25)
        while time.monotonic() < deadline:
            _, state = request(base, password, "GET", f"/api/shell/{urllib.parse.quote(shell_id)}?{query}", expected=200)
            if state["data"].get("status") == "exited":
                break
            time.sleep(0.2)
        else:
            raise AssertionError("shell process did not exit before deadline")
        if state["data"].get("exit") != 0:
            raise AssertionError("shell process exited unsuccessfully")
        _, output = request(base, password, "GET", f"/api/shell/{urllib.parse.quote(shell_id)}/output?{query}", expected=200)
        if output["data"].get("output") != MARKER:
            raise AssertionError("shell output did not contain the expected direnv marker")
        result["checks"]["shell_marker"] = "pass"
        request(base, password, "DELETE", f"/api/shell/{urllib.parse.quote(shell_id)}?{query}", expected=204)
        request(base, password, "GET", f"/api/shell/{urllib.parse.quote(shell_id)}?{query}", expected=404)
        result["checks"]["shell_delete"] = "pass"
    except Exception as error:
        result["failure"] = str(error)
    finally:
        result["cleanup"]["readiness_reached_before_cleanup"] = bool(port)
        result["cleanup"]["child_exit_code_before_cleanup"] = proc.poll() if proc is not None else None
        if proc is not None and proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        if "reader" in locals():
            reader.join()
        if "capture" in locals():
            tail = bytes(capture.tail).replace(str(root).encode(), b"<owned-root>").replace(password.encode(), b"<synthetic-credential>")
            result["startup_stdout"] = {
                "byte_count": capture.count,
                "sha256": capture.digest.hexdigest(),
                "tail": tail[-STDOUT_TAIL_BYTES:].decode("utf-8", errors="replace"),
            }
        if proc is not None:
            result["cleanup"]["server_reaped"] = proc.poll() is not None
        if port is not None:
            result["cleanup"]["observed_address"] = f"127.0.0.1:{port}"
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    result["cleanup"]["connection_refused"] = False
                    result["cleanup"]["connection_error"] = "connection accepted"
            except OSError as error:
                result["cleanup"]["connection_refused"] = error.errno == errno.ECONNREFUSED
                result["cleanup"]["connection_error"] = "ECONNREFUSED" if error.errno == errno.ECONNREFUSED else type(error).__name__
        result["elapsed_seconds"] = round(time.monotonic() - started, 2)
        root.mkdir(parents=True, exist_ok=True)
        (root / "result.json").write_text(json.dumps(result, sort_keys=True) + "\n")
    return 1 if "failure" in result or result["cleanup"].get("connection_error") != "ECONNREFUSED" else 0


if __name__ == "__main__":
    sys.exit(main())
