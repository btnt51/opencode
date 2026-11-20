#!/usr/bin/env python3
"""Offline install/rollback evidence runner for M0.63.r04."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import selectors
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


class CheckFailure(Exception):
    def __init__(self, phase: str, message: str):
        super().__init__(message)
        self.phase = phase


def require(condition: bool, phase: str, message: str) -> None:
    if not condition:
        raise CheckFailure(phase, message)


def digest(path: Path) -> tuple[int, str]:
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def verify_bound_file(root: Path, entry: dict, phase: str) -> Path:
    path = (root / entry["path"]).resolve()
    require(path.is_file(), phase, "bound file missing")
    size, sha = digest(path)
    require(size == entry["bytes"] and sha == entry["sha256"], phase, "bound file identity mismatch")
    return path


def binding_shape_valid(binding: dict) -> bool:
    return all(
        isinstance(binding.get(name), dict)
        and isinstance(binding[name].get("path"), str)
        and isinstance(binding[name].get("bytes"), int)
        and isinstance(binding[name].get("sha256"), str)
        and (name == "installer" or isinstance(binding[name].get("version"), str))
        for name in ("binary", "restore", "installer")
    )


def active_excludes(active: object, session_id: str) -> bool:
    return isinstance(active, dict) and session_id not in active


def shared_credential(parent_env: dict[str, str]) -> tuple[str, dict[str, str]]:
    password = parent_env.get("OPENCODE_PASSWORD", "")
    if not password:
        raise CheckFailure("credential", "launcher credential missing")
    child_env = dict(parent_env)
    child_env["OPENCODE_PASSWORD"] = password
    return password, child_env


FORWARDING_SHIM = b'#!/bin/sh\nexec "$(dirname "$0")/opencode" "$@"\n'


def canonical_digest(value: object) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(canonical).hexdigest()


def basic_header(password: str) -> str:
    return "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()


def process_env(home: Path, work: Path, tmp: Path, config: Path, data: Path, cache: Path, state: Path, runtime: Path) -> dict[str, str]:
    env = dict(os.environ)
    for key in ("OPENCODE_TEST_HOME", "HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR", "TMPDIR"):
        env.pop(key, None)
    env.update({
        "HOME": str(home), "OPENCODE_TEST_HOME": str(home),
        "XDG_CONFIG_HOME": str(config), "XDG_DATA_HOME": str(data),
        "XDG_CACHE_HOME": str(cache), "XDG_STATE_HOME": str(state),
        "XDG_RUNTIME_DIR": str(runtime), "TMPDIR": str(tmp),
    })
    return env


def snapshot_sentinels(home: Path, config: Path, data: Path) -> dict[str, bytes]:
    paths = {
        "home": home / ".bashrc",
        "config": config / "opencode" / "rollback-sentinel.txt",
        "data": data / "opencode" / "rollback-sentinel.txt",
    }
    return {name: path.read_bytes() for name, path in paths.items()}


def sentinels_unchanged(home: Path, config: Path, data: Path, expected: dict[str, bytes]) -> bool:
    try:
        return snapshot_sentinels(home, config, data) == expected
    except OSError:
        return False


def request(url: str, method: str = "GET", body: dict | None = None, auth: str | None = None, timeout: float = 20) -> tuple[int, object]:
    headers = {"Accept": "application/json"}
    payload = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body, separators=(",", ":")).encode()
    if auth:
        headers["Authorization"] = basic_header(auth)
    req = urllib.request.Request(url, data=payload, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            parsed = json.loads(raw) if raw else None
        except (ValueError, UnicodeDecodeError):
            parsed = None
        return error.code, parsed


def wait_ready(proc: subprocess.Popen, auth: str, deadline: float, phase: str = "B_start") -> tuple[str, dict]:
    selector = selectors.DefaultSelector()
    selector.register(proc.stdout, selectors.EVENT_READ)
    pending = b""
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise CheckFailure(phase, "server exited before readiness")
        ready = selector.select(timeout=min(0.1, max(0, deadline - time.monotonic())))
        if not ready:
            continue
        chunk = os.read(proc.stdout.fileno(), 4096)
        if not chunk:
            continue
        pending += chunk
        while b"\n" in pending:
            line, pending = pending.split(b"\n", 1)
            try:
                payload = json.loads(line)
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(payload, dict) and isinstance(payload.get("url"), str):
                url = payload["url"].rstrip("/")
                status, info = request(url + "/api/info", auth=auth, timeout=20)
                if status == 200 and isinstance(info, dict) and isinstance(info.get("version"), str):
                    selector.close()
                    return url, info
    selector.close()
    raise CheckFailure(phase, "readiness deadline expired")


def run(args: argparse.Namespace) -> dict:
    outer = Path(args.owned_root).resolve()
    binding_path = Path(args.binding).resolve()
    repo = Path.cwd().parent.parent.resolve()
    binding = json.loads(binding_path.read_text())
    require(binding_shape_valid(binding), "binding", "binding schema mismatch")
    b_source = verify_bound_file(repo, binding["binary"], "binding")
    a_source = verify_bound_file(repo, binding["restore"], "binding")
    installer = verify_bound_file(repo, binding["installer"], "binding")
    require(Path(args.binary).resolve() == b_source, "binding", "--binary does not match bound B binary")
    require(binding["binary"]["version"] == "9.8.8" and binding["restore"]["version"] == "9.8.7", "binding", "pinned version mismatch")

    outer.mkdir(parents=True, exist_ok=True)
    owned = Path(tempfile.mkdtemp(prefix="rollback-", dir=outer)).resolve()
    home, workspace = owned / "home", owned / "workspace"
    config, data, cache, state, runtime, tmp = (home / "config", home / "data", home / "cache", home / "state", home / "runtime", home / "tmp")
    for path in (home, workspace, config, data, cache, state, runtime, tmp):
        path.mkdir(parents=True, exist_ok=True)
    (runtime).chmod(0o700)
    for path, content in ((home / ".bashrc", b"M063_HOME_SENTINEL\x00v1\n"),
                          (config / "opencode" / "rollback-sentinel.txt", b"M063_CONFIG_SENTINEL\x00v1\n"),
                          (data / "opencode" / "rollback-sentinel.txt", b"M063_DATA_SENTINEL\x00v1\n")):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    sentinel = snapshot_sentinels(home, config, data)
    env = process_env(home, workspace, tmp, config, data, cache, state, runtime)
    result = {"status": "failed", "phase": "setup", "checks": {}, "identity": {"b_version": "9.8.8", "a_version": "9.8.7"}}
    child: subprocess.Popen | None = None
    server_pid: int | None = None
    listener: tuple[str, int] | None = None
    try:
        result["phase"] = "install_B"
        install = subprocess.run(["/bin/bash", str(installer), "--binary", str(b_source), "--no-modify-path"], cwd=workspace, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
        require(install.returncode == 0, "install_B", "pinned B installer returned failure")
        b_installed = home / ".opencode" / "bin" / "opencode"
        b_previous = home / ".opencode" / "bin" / "opencode2"
        require(b_installed.is_file() and os.access(b_installed, os.X_OK), "install_B", "installed B is not executable")
        require(b_previous.is_file() and os.access(b_previous, os.X_OK), "install_B", "preserved A is not executable")
        require(b_previous.read_bytes() == FORWARDING_SHIM, "install_B", "forwarding shim bytes mismatch")
        require(digest(b_installed) == (binding["binary"]["bytes"], binding["binary"]["sha256"]), "install_B", "installed B identity mismatch")
        for binary, version in ((b_installed, "9.8.8"), (b_previous, "9.8.8")):
            version_run = subprocess.run([str(binary), "--version"], cwd=workspace, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=False)
            require(version_run.returncode == 0 and version_run.stdout.decode(errors="replace") == f"opencode v{version}\n", "install_B", "installed version banner mismatch")
        result["identity"]["b_executable_sha256"] = digest(b_installed)[1]
        result["identity"]["b_shim_sha256"] = hashlib.sha256(b_previous.read_bytes()).hexdigest()
        result["checks"]["b_banners_verified"] = True
        result["checks"]["install_B"] = True

        result["phase"] = "B_session"
        password, served_env = shared_credential(env)
        child = subprocess.Popen([str(b_installed), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"], cwd=workspace, env=served_env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        url, info = wait_ready(child, password, time.monotonic() + 30)
        require(info.get("version") == "9.8.8" and isinstance(info.get("pid"), int) and info["pid"] == child.pid and info.get("urls") == [url], "B_session", "B info identity mismatch")
        server_pid = info["pid"]
        parsed_url = urllib.parse.urlsplit(url)
        require(parsed_url.hostname in ("127.0.0.1", "localhost") and parsed_url.port is not None, "B_session", "readiness URL is not loopback")
        listener = (parsed_url.hostname, parsed_url.port)
        result["identity"].update({"b_pid": server_pid, "b_url_host": parsed_url.hostname, "b_url_port": parsed_url.port})

        loc = urllib.parse.urlencode({"location[directory]": str(workspace)})
        activated = False
        for attempt in range(5):
            status, response = request(url + "/api/integration?" + loc, auth=password, timeout=20)
            if status == 200:
                activated = True
                break
            code = response.get("code") if isinstance(response, dict) else None
            if status != 503 or code not in ("service_starting", "service_stopping"):
                raise CheckFailure("B_session", "integration activation failed")
            if attempt < 4:
                time.sleep(0.2)
        require(activated, "B_session", "integration activation retries exhausted")
        status, session = request(url + "/api/session", "POST", {"location": {"directory": str(workspace)}, "title": "M063_ROLLBACK", "metadata": {"rollbackFixture": True}}, password)
        require(status == 200 and isinstance(session, dict) and isinstance(session.get("data"), dict) and isinstance(session["data"].get("id"), str), "B_session", "session creation failed")
        session_id = session["data"]["id"]
        status, admitted = request(url + f"/api/session/{urllib.parse.quote(session_id, safe='')}/prompt", "POST", {"text": "M063_ROLLBACK_PENDING", "resume": False}, password)
        require(status == 200 and isinstance(admitted, dict) and isinstance(admitted.get("data"), dict) and isinstance(admitted["data"].get("id"), str), "B_session", "prompt admission failed")
        item_id = admitted["data"]["id"]
        status, inbox = request(url + f"/api/session/{urllib.parse.quote(session_id, safe='')}/inbox", auth=password)
        require(status == 200 and isinstance(inbox, dict) and isinstance(inbox.get("data"), list), "B_session", "inbox read failed")
        matches = [item for item in inbox["data"] if isinstance(item, dict) and item.get("id") == item_id and item.get("sessionID") == session_id and item.get("type") == "user" and isinstance(item.get("payload"), dict) and item["payload"].get("text") == "M063_ROLLBACK_PENDING"]
        require(len(matches) == 1 and len(inbox["data"]) == 1, "B_session", "admitted item not uniquely pending")
        status, messages = request(url + f"/api/session/{urllib.parse.quote(session_id, safe='')}/message?order=asc&limit=20", auth=password)
        require(status == 200 and isinstance(messages, dict) and messages.get("data") == [], "B_session", "visible messages are not empty")
        status, active = request(url + "/api/session/active", auth=password)
        require(status == 200 and isinstance(active, dict) and active_excludes(active.get("data"), session_id), "B_session", "admitted session is active")
        status, exported = request(url + f"/api/experimental/session/{urllib.parse.quote(session_id, safe='')}/export", auth=password)
        require(status == 200 and isinstance(exported, dict) and set(exported) == {"data"} and isinstance(exported.get("data"), dict) and set(exported["data"]) == {"info", "messages"}, "B_session", "export envelope mismatch")
        export_info = exported["data"]["info"]
        require(isinstance(export_info, dict) and export_info.get("id") == session_id and export_info.get("title") == "M063_ROLLBACK" and export_info.get("metadata") == {"rollbackFixture": True}, "B_session", "export session identity mismatch")
        saved_export = owned / "export.json"
        saved_inbox = owned / "inbox.json"
        saved_export.write_text(json.dumps(exported, sort_keys=True, separators=(",", ":")))
        saved_inbox.write_text(json.dumps(inbox, sort_keys=True, separators=(",", ":")))
        result["checks"]["B_pending_state"] = True
        result["identity"]["session_id"] = session_id
        result["identity"]["item_id"] = item_id

        result["phase"] = "stop_B"
        child.stdin.close()
        try:
            code = child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
            raise CheckFailure("stop_B", "B did not exit before cleanup deadline")
        require(code == 0, "stop_B", "B exit status was not zero")
        child = None
        pid_absent = not Path(f"/proc/{server_pid}").exists()
        refused = False
        try:
            with socket.create_connection(listener, timeout=2):
                pass
        except ConnectionRefusedError:
            refused = True
        require(pid_absent and refused, "stop_B", "B process or listener remained")
        result["checks"]["B_stopped"] = True

        result["phase"] = "install_A"
        install = subprocess.run(["/bin/bash", str(installer), "--binary", str(a_source), "--no-modify-path"], cwd=workspace, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
        require(install.returncode == 0, "install_A", "pinned A installer returned failure")
        a_installed = home / ".opencode" / "bin" / "opencode"
        require(a_installed.is_file() and os.access(a_installed, os.X_OK), "install_A", "restored A is not executable")
        require(digest(a_installed) == (binding["restore"]["bytes"], binding["restore"]["sha256"]), "install_A", "restored A identity mismatch")
        a_previous = home / ".opencode" / "bin" / "opencode2"
        require(a_previous.is_file() and os.access(a_previous, os.X_OK) and a_previous.read_bytes() == FORWARDING_SHIM, "install_A", "restored forwarding shim bytes mismatch")
        for binary in (a_installed, a_previous):
            version_run = subprocess.run([str(binary), "--version"], cwd=workspace, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=False)
            require(version_run.returncode == 0 and version_run.stdout.decode(errors="replace") == "opencode v9.8.7\n", "install_A", "restored version banner mismatch")
        result["identity"]["a_executable_sha256"] = digest(a_installed)[1]
        result["identity"]["a_shim_sha256"] = hashlib.sha256(a_previous.read_bytes()).hexdigest()
        result["checks"]["a_banners_verified"] = True
        result["checks"]["install_A"] = True

        result["phase"] = "A_rollback"
        child = subprocess.Popen([str(a_installed), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"], cwd=workspace, env=served_env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        a_url, a_info = wait_ready(child, password, time.monotonic() + 30, "A_start")
        require(a_info.get("version") == "9.8.7" and isinstance(a_info.get("pid"), int) and a_info["pid"] == child.pid and a_info.get("urls") == [a_url], "A_rollback", "A info identity mismatch")
        a_status, a_export = request(a_url + f"/api/experimental/session/{urllib.parse.quote(session_id, safe='')}/export", auth=password)
        require(a_status == 200, "A_rollback", "export read failed after rollback")
        a_status, a_inbox = request(a_url + f"/api/session/{urllib.parse.quote(session_id, safe='')}/inbox", auth=password)
        require(a_status == 200, "A_rollback", "inbox read failed after rollback")
        result["identity"]["export_sha256_before"] = canonical_digest(exported)
        result["identity"]["export_sha256_after"] = canonical_digest(a_export)
        result["identity"]["inbox_sha256_before"] = canonical_digest(inbox)
        result["identity"]["inbox_sha256_after"] = canonical_digest(a_inbox)
        result["checks"]["canonical_json_digests_match"] = result["identity"]["export_sha256_before"] == result["identity"]["export_sha256_after"] and result["identity"]["inbox_sha256_before"] == result["identity"]["inbox_sha256_after"]
        require(a_export == json.loads(saved_export.read_text()) and a_inbox == json.loads(saved_inbox.read_text()), "A_rollback", "rollback JSON changed")
        require(result["checks"]["canonical_json_digests_match"], "A_rollback", "canonical JSON digests differ")
        result["checks"]["rollback_exact_match"] = True
        result["phase"] = "stop_A"
        child.stdin.close()
        try:
            code = child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
            raise CheckFailure("stop_A", "A did not exit before cleanup deadline")
        require(code == 0, "stop_A", "A exit status was not zero")
        a_listener_refused = False
        try:
            with socket.create_connection((urllib.parse.urlsplit(a_url).hostname, urllib.parse.urlsplit(a_url).port), timeout=2):
                pass
        except ConnectionRefusedError:
            a_listener_refused = True
        child = None
        result["checks"]["A_cleanup"] = not Path(f"/proc/{a_info['pid']}").exists() and a_listener_refused
        require(result["checks"]["A_cleanup"], "stop_A", "A process or listener remained after cleanup")
        result["status"] = "passed"
        result["phase"] = "complete"
    except CheckFailure as error:
        result["status"] = "failed"
        result["phase"] = error.phase
        result["failure"] = str(error)
    except Exception as error:
        result["status"] = "failed"
        result["failure"] = type(error).__name__
    finally:
        if child is not None and child.poll() is None:
            try:
                child.stdin.close()
                child.wait(timeout=15)
            except Exception:
                child.kill()
                child.wait(timeout=5)
        result["checks"]["sentinels_preserved"] = sentinels_unchanged(home, config, data, sentinel)
        result["checks"]["sources_preserved"] = digest(b_source) == (binding["binary"]["bytes"], binding["binary"]["sha256"]) and digest(a_source) == (binding["restore"]["bytes"], binding["restore"]["sha256"]) and digest(installer) == (binding["installer"]["bytes"], binding["installer"]["sha256"])
        if not result["checks"]["sentinels_preserved"]:
            result["status"] = "failed"
            result["phase"] = "sentinels"
            result["failure"] = "owned sentinel bytes changed"
        if not result["checks"]["sources_preserved"]:
            result["status"] = "failed"
            result["phase"] = "source_identity"
            result["failure"] = "bound source bytes changed"
        result["owned_profile"] = str(owned)
        result["result_path"] = str(outer / "result.json")
        (outer / "result.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True, help="absolute repository path; used as the repository root")
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--offline-check", action="store_true", help="validate public response and binding fixture shapes without launching a binary")
    args = parser.parse_args()
    if args.offline_check:
        fixture_binding = {
            "binary": {"path": "bin/opencode-b", "bytes": 1, "sha256": "a" * 64, "version": "9.8.8"},
            "restore": {"path": "bin/opencode-a", "bytes": 1, "sha256": "b" * 64, "version": "9.8.7"},
            "installer": {"path": "install.sh", "bytes": 1, "sha256": "c" * 64},
        }
        require(binding_shape_valid(fixture_binding), "offline_check", "binding fixture shape rejected")
        mocked_active_response = {"data": {"other-session": "running"}}
        require(active_excludes(mocked_active_response["data"], "seeded-session"), "offline_check", "active mapping rejected")
        mocked_active_response = {"data": {}}
        require(active_excludes(mocked_active_response["data"], "seeded-session"), "offline_check", "empty active mapping rejected")
        mocked_active_response = {"data": {"seeded-session": "running"}}
        require(not active_excludes(mocked_active_response["data"], "seeded-session"), "offline_check", "seeded session was not detected")
        require(FORWARDING_SHIM == b'#!/bin/sh\nexec "$(dirname "$0")/opencode" "$@"\n', "offline_check", "shim fixture bytes mismatch")
        offline_password, served_env = shared_credential({"OPENCODE_PASSWORD": "M063_OFFLINE_SYNTHETIC"})
        require(served_env.get("OPENCODE_PASSWORD") == offline_password and basic_header(offline_password) == "Basic " + base64.b64encode(b"opencode:M063_OFFLINE_SYNTHETIC").decode(), "offline_check", "served credential and auth header differ")
        print(json.dumps({"status": "passed", "phase": "offline_check"}, sort_keys=True))
        return 0
    try:
        result = run(args)
    except Exception as error:
        outer = Path(args.owned_root).resolve()
        outer.mkdir(parents=True, exist_ok=True)
        result = {"status": "failed", "phase": "binding", "failure": type(error).__name__, "checks": {}, "identity": {}, "result_path": str(outer / "result.json")}
        (outer / "result.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "phase": result["phase"], "result_path": result["result_path"]}, sort_keys=True))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
