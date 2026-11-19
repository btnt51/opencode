#!/usr/bin/env python3
"""Bounded public HTTP scenario for native plugin RPC success."""

import argparse
import base64
import errno
import hashlib
import http.client
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlsplit


OUTER_CAP = 65
READY_CAP = 30
DISPOSAL_CAP = 10
PROFILE = "server-process-bun-persist"


class ScenarioError(Exception):
    def __init__(self, phase, message):
        super().__init__(message)
        self.phase = phase


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"sha256": digest.hexdigest(), "bytes": path.stat().st_size}


def request(base, auth, method, path, body=None, timeout=10, outer_deadline=None):
    if outer_deadline is not None:
        timeout = min(timeout, outer_deadline - time.monotonic())
    if timeout <= 0:
        raise ScenarioError("deadline", "operation deadline exceeded")
    conn = http.client.HTTPConnection(base.hostname, base.port, timeout=timeout)
    headers = {"Authorization": "Basic " + auth, "Accept": "application/json"}
    encoded = None
    if body is not None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=encoded, headers=headers)
    response = conn.getresponse()
    raw = response.read(1_000_001)
    status = response.status
    response.close()
    conn.close()
    if len(raw) > 1_000_000:
        raise ScenarioError("http", "HTTP response size limit exceeded")
    try:
        data = json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        data = None
    return status, data


def read_record(pipe):
    line = pipe.readline(8193)
    if not line or len(line) > 8192 or not line.endswith(b"\n"):
        return None
    try:
        return json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def run(args):
    started = time.monotonic()
    outer_deadline = started + OUTER_CAP
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    binding = json.loads(Path(args.binding).read_text(encoding="utf-8"))
    if binding.get("version") != 1 or binding.get("task") != "M0.40.r02":
        raise ScenarioError("binding", "approved binding mismatch")

    repo = Path(args.binding).resolve().parents[3]
    binary = Path(args.binary).resolve()
    entrypoint = Path(args.server_entrypoint).resolve()
    fixture = (repo / binding["fixture"]["path"]).resolve()
    helper = repo / binding["publicTestHelper"]["path"]
    approved_binary = Path(binding["binary"]["path"]).resolve()
    if binary != approved_binary:
        raise ScenarioError("binding", "binary path mismatch")
    verified = {}
    for label, path, expected in (
        ("binary", binary, binding["binary"]),
        ("entrypoint", entrypoint, binding["entrypoint"]),
        ("helper", helper, binding["publicTestHelper"]),
        ("fixture", fixture, binding["fixture"]),
    ):
        observed = file_digest(path)
        if observed != {"sha256": expected["sha256"], "bytes": expected["bytes"]}:
            raise ScenarioError("binding", label + " digest or size mismatch")
        verified[label] = observed

    result = {
        "status": "failed",
        "baseline": binding["baseline"],
        "profile": binding["runtimeProfile"],
        "activation": None,
        "calls": [],
        "fixtureDigests": {"sourceBefore": verified["fixture"], "installedBefore": None,
                           "sourceAfter": None, "installedAfter": None},
        "cleanup": {"pid": None, "exitCode": None, "reaped": False,
                    "listenerRefused": False, "marker": None},
        "overlap": None,
    }
    child = None
    stdin = None
    base = None
    phase = "version"
    try:
        version = subprocess.run([str(binary), "--version"], capture_output=True,
                                 text=True, timeout=10, check=False)
        if version.returncode != 0 or version.stdout != "1.4.2\n" or version.stderr:
            raise ScenarioError("version", "approved executable version check failed")

        phase = "launch"
        password = os.environ.get("OPENCODE_PASSWORD")
        if not password:
            raise ScenarioError("launch", "synthetic authorization was not supplied")
        child = subprocess.Popen(
            [str(binary), "--no-env-file", "run", str(entrypoint), str(fixture)],
            cwd=workspace, env=os.environ.copy(), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
        )
        stdin = child.stdin
        result["cleanup"]["pid"] = child.pid
        ready_queue = queue.Queue(maxsize=1)

        def read_stdout():
            while True:
                line = child.stdout.readline(8193)
                if not line:
                    return
                if len(line) > 8192 or not line.endswith(b"\n"):
                    continue
                try:
                    record = json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if not isinstance(record, dict):
                    continue
                if record.get("profile") == PROFILE:
                    try:
                        ready_queue.put_nowait(record)
                    except queue.Full:
                        pass

        def drain_stderr():
            while child.stderr.readline(8193):
                pass

        stdout_reader = threading.Thread(target=read_stdout, daemon=True)
        stderr_reader = threading.Thread(target=drain_stderr, daemon=True)
        stdout_reader.start()
        stderr_reader.start()
        try:
            ready = ready_queue.get(timeout=min(READY_CAP, max(0.1, outer_deadline - time.monotonic())))
        except queue.Empty:
            raise ScenarioError("ready", "server did not provide readiness")
        if (set(ready) != {"url", "profile", "pid", "version"} or ready.get("pid") != child.pid
                or isinstance(ready.get("pid"), bool) or ready.get("version") != "2.0.16"):
            raise ScenarioError("ready", "readiness fields did not match contract")
        base = urlsplit(ready.get("url", ""))
        if (base.scheme != "http" or base.hostname != "127.0.0.1" or not base.port
                or base.username or base.password or base.path not in ("", "/") or base.query or base.fragment):
            raise ScenarioError("ready", "readiness URL did not match contract")
        auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")

        phase = "api-info"
        status, info = request(base, auth, "GET", "/api/info", outer_deadline=outer_deadline)
        if status != 200 or not isinstance(info, dict) or info.get("pid") != child.pid or info.get("version") != "2.0.16":
            raise ScenarioError("api-info", "public server information did not match readiness")

        workspace_q = quote(str(workspace.resolve()), safe="")
        location = "location%5Bdirectory%5D=" + workspace_q
        phase = "activation"
        plugin_id = binding["pluginID"]
        activation_deadline = min(outer_deadline, time.monotonic() + READY_CAP)
        active = False
        while time.monotonic() < activation_deadline:
            status, plugins = request(base, auth, "GET", "/api/plugin?" + location,
                                      timeout=2, outer_deadline=activation_deadline)
            data = plugins.get("data") if isinstance(plugins, dict) else None
            entries = data if isinstance(data, list) else plugins if isinstance(plugins, list) else []
            found = next((item for item in entries if isinstance(item, dict) and item.get("id") == plugin_id), None)
            if status == 200 and isinstance(found, dict) and isinstance(found.get("state"), dict) and found["state"].get("status") == "active":
                active = True
                result["activation"] = {"status": status, "pluginID": plugin_id, "state": "active"}
                break
            time.sleep(0.1)
        if not active:
            raise ScenarioError("activation", "fixture plugin did not become active")

        installed = root / binding["installedFixture"]
        result["fixtureDigests"]["installedBefore"] = file_digest(installed)
        if result["fixtureDigests"]["installedBefore"] != verified["fixture"]:
            raise ScenarioError("fixture", "installed fixture did not match approved source")

        def rpc(payload):
            return "/api/rpc/" + quote(plugin_id, safe="") + "/echo", {"input": payload}

        def call(name, payload, phase_name):
            path, body = rpc(payload)
            submitted = time.time()
            status, data = request(base, auth, "POST", path + "?" + location, body,
                                   outer_deadline=outer_deadline)
            completed = time.time()
            result["calls"].append({"name": name, "status": status,
                                    "submittedAt": submitted, "completedAt": completed,
                                    "input": payload, "output": data})
            if status != 200 or data != {"output": payload}:
                raise ScenarioError(phase_name, "RPC response did not match public contract")
            return submitted, completed

        phase = "echo"
        call("echo", binding["payloads"]["echo"], "echo")

        phase = "hold"
        slow_path = "/api/rpc/" + quote(plugin_id, safe="") + "/hold"
        slow_body = {"input": binding["payloads"]["slow"]}
        hold_result = {}

        def hold_request():
            hold_result["submitted"] = time.time()
            try:
                hold_result["status"], hold_result["data"] = request(
                    base, auth, "POST", slow_path + "?" + location, slow_body,
                    outer_deadline=outer_deadline)
            except Exception as error:
                hold_result["error"] = type(error).__name__
            hold_result["completed"] = time.time()

        hold_thread = threading.Thread(target=hold_request, daemon=True)
        hold_thread.start()
        marker = workspace / "started-marker"
        marker_deadline = min(outer_deadline, time.monotonic() + READY_CAP)
        while time.monotonic() < marker_deadline and not marker.exists():
            if not hold_thread.is_alive():
                result["holdEarly"] = {
                    "status": hold_result.get("status"),
                    "errorCategory": hold_result.get("error"),
                }
                raise ScenarioError("hold", "hold request ended before started marker")
            time.sleep(0.02)
        if not marker.is_file() or marker.read_text(encoding="utf-8") != "started":
            raise ScenarioError("hold", "started marker did not match contract")
        if not hold_thread.is_alive():
            raise ScenarioError("hold", "hold request was not outstanding at started marker")

        phase = "overlap-fast"
        fast_submitted, fast_completed = call("fast", binding["payloads"]["fast"], "overlap-fast")
        hold_thread.join(timeout=max(0, outer_deadline - time.monotonic()))
        if hold_thread.is_alive() or "error" in hold_result:
            raise ScenarioError("hold", "hold request did not complete successfully")
        if hold_result.get("status") != 200 or hold_result.get("data") != {"output": binding["payloads"]["slow"]}:
            raise ScenarioError("hold", "hold RPC response did not match public contract")
        result["calls"].append({"name": "slow", "status": hold_result["status"],
                                "submittedAt": hold_result["submitted"],
                                "completedAt": hold_result["completed"],
                                "input": binding["payloads"]["slow"],
                                "output": hold_result["data"]})
        result["overlap"] = {
            "slowSubmittedAt": hold_result["submitted"],
            "fastSubmittedAt": fast_submitted,
            "fastCompletedAt": fast_completed,
            "slowCompletedAt": hold_result["completed"],
            "observed": hold_result["submitted"] <= fast_submitted <= fast_completed <= hold_result["completed"],
        }
        if not result["overlap"]["observed"]:
            raise ScenarioError("overlap", "calls did not overlap by observed timestamps")

        phase = "dispose"
        if stdin:
            stdin.close()
            stdin = None
        try:
            result["cleanup"]["exitCode"] = child.wait(timeout=DISPOSAL_CAP)
            result["cleanup"]["reaped"] = True
        except subprocess.TimeoutExpired:
            raise ScenarioError("dispose", "server did not exit within disposal cap")
        marker_path = workspace / "cleanup-marker"
        result["cleanup"]["marker"] = marker_path.read_text(encoding="utf-8") if marker_path.is_file() else None
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as error:
            result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
        if result["cleanup"]["marker"] != "done" or result["cleanup"]["exitCode"] != 0 or not result["cleanup"]["listenerRefused"]:
            raise ScenarioError("dispose", "cleanup assertions failed")
        result["fixtureDigests"]["sourceAfter"] = file_digest(fixture)
        result["fixtureDigests"]["installedAfter"] = file_digest(installed)
        if result["fixtureDigests"]["sourceAfter"] != verified["fixture"] or result["fixtureDigests"]["installedAfter"] != verified["fixture"]:
            raise ScenarioError("fixture", "fixture digest changed during scenario")
        result["status"] = "passed"
    except ScenarioError as error:
        result["failure"] = {"phase": error.phase, "message": str(error)}
    except Exception as error:
        result["failure"] = {"phase": phase, "message": type(error).__name__}
    finally:
        if stdin:
            try:
                stdin.close()
            except OSError:
                pass
        if child is not None and child.poll() is None:
            child.kill()
            try:
                child.wait(timeout=DISPOSAL_CAP)
            except subprocess.TimeoutExpired:
                pass
        if child is not None and child.poll() is not None:
            result["cleanup"]["exitCode"] = child.returncode
            result["cleanup"]["reaped"] = True
        result["durationSeconds"] = round(time.monotonic() - started, 6)
        (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    return run(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
