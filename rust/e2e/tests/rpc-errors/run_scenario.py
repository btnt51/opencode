#!/usr/bin/env python3
"""Bounded public HTTP scenario for native plugin RPC error responses."""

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
    return status, raw, data


def read_record(pipe):
    line = pipe.readline(8193)
    if not line or len(line) > 8192 or not line.endswith(b"\n"):
        return None
    try:
        return json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def assert_response(case, status, raw, data, sentinel):
    if status != case["status"]:
        raise ScenarioError("rpc-" + case["id"], "RPC status did not match public contract")
    expected = case["expected"]
    if "jsonShape" in expected:
        return
    if data != expected.get("json"):
        raise ScenarioError("rpc-" + case["id"], "RPC JSON body did not match public contract")
    if case["id"] == "normalized":
        rendered = raw.decode("utf-8", errors="replace").lower()
        if sentinel in rendered or "stack" in rendered or "handler" in rendered:
            raise ScenarioError("rpc-normalized", "normalized response exposed forbidden detail")


def run(args):
    started = time.monotonic()
    outer_deadline = started + OUTER_CAP
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    if binding.get("version") != 1 or binding.get("task") != "M0.40.r03":
        raise ScenarioError("binding", "approved binding mismatch")
    if binding.get("runtimeProfile") != PROFILE:
        raise ScenarioError("binding", "approved runtime profile mismatch")

    repo = binding_path.parents[3]
    binary = Path(args.binary).resolve()
    entrypoint = Path(args.server_entrypoint).resolve()
    approved_binary = Path(binding["binary"]["path"]).resolve()
    if binary != approved_binary:
        raise ScenarioError("binding", "binary path mismatch")
    fixture_paths = [repo / item["path"] for item in binding["fixtures"]]
    verified = {}
    for label, path, expected in (
        ("binary", binary, binding["binary"]),
        ("entrypoint", entrypoint, binding["entrypoint"]),
        ("fixtureSource0", fixture_paths[0], binding["fixtures"][0]),
        ("fixtureSource1", fixture_paths[1], binding["fixtures"][1]),
    ):
        observed = file_digest(path)
        if observed != {"sha256": expected["sha256"], "bytes": expected["bytes"]}:
            raise ScenarioError("binding", label + " digest or size mismatch")
        verified[label] = observed

    installed_paths = [root / item["installed"] for item in binding["fixtures"]]

    result = {
        "status": "failed",
        "baseline": binding["baseline"],
        "profile": binding["runtimeProfile"],
        "activation": None,
        "calls": [],
        "fixtureDigests": {
            "sourceBefore": [verified["fixtureSource0"], verified["fixtureSource1"]],
            "installedBefore": None,
            "sourceAfter": None,
            "installedAfter": None,
        },
        "cleanup": {"pid": None, "exitCode": None, "reaped": False,
                    "listenerRefused": False, "marker": None},
    }
    child = None
    stdin = None
    base = None
    phase = "version"
    try:
        version = subprocess.run([str(binary), "--version"], capture_output=True,
                                 text=True, timeout=10, check=False)
        if version.returncode != 0 or version.stdout != binding["bunVersion"] + "\n" or version.stderr:
            raise ScenarioError("version", "approved executable version check failed")

        phase = "launch"
        password = os.environ.get("OPENCODE_PASSWORD")
        if not password:
            raise ScenarioError("launch", "synthetic authorization was not supplied")
        child = subprocess.Popen(
            [str(binary), "--no-env-file", "run", str(entrypoint), str(binding_path)],
            cwd=workspace, env=os.environ.copy(), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
        )
        stdin = child.stdin
        result["cleanup"]["pid"] = child.pid
        ready_queue = queue.Queue(maxsize=1)

        def read_stdout():
            while True:
                record = read_record(child.stdout)
                if record is None:
                    if child.poll() is not None:
                        return
                    continue
                if isinstance(record, dict) and record.get("profile") == PROFILE:
                    try:
                        ready_queue.put_nowait(record)
                    except queue.Full:
                        pass

        def drain_stderr():
            while child.stderr.readline(8193):
                pass

        threading.Thread(target=read_stdout, daemon=True).start()
        threading.Thread(target=drain_stderr, daemon=True).start()
        try:
            ready = ready_queue.get(timeout=min(READY_CAP, max(0.1, outer_deadline - time.monotonic())))
        except queue.Empty:
            raise ScenarioError("ready", "server did not provide readiness")
        if (set(ready) != {"url", "profile", "pid", "version"} or ready.get("pid") != child.pid
                or isinstance(ready.get("pid"), bool) or ready.get("version") != binding["applicationVersion"]):
            raise ScenarioError("ready", "readiness fields did not match contract")
        base = urlsplit(ready.get("url", ""))
        if (base.scheme != "http" or base.hostname != "127.0.0.1" or not base.port
                or base.username or base.password or base.path not in ("", "/") or base.query or base.fragment):
            raise ScenarioError("ready", "readiness URL did not match contract")
        auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")

        phase = "api-info"
        status, _, info = request(base, auth, "GET", "/api/info", outer_deadline=outer_deadline)
        if status != 200 or not isinstance(info, dict) or info.get("pid") != child.pid or info.get("version") != binding["applicationVersion"]:
            raise ScenarioError("api-info", "public server information did not match readiness")

        location = "location%5Bdirectory%5D=" + quote(str(workspace.resolve()), safe="")
        plugin_ids = binding["plugins"]
        activation_deadline = min(outer_deadline, time.monotonic() + READY_CAP)
        active_plugins = set()
        while time.monotonic() < activation_deadline and len(active_plugins) != len(plugin_ids):
            status, _, plugins = request(base, auth, "GET", "/api/plugin?" + location,
                                         timeout=2, outer_deadline=activation_deadline)
            entries = plugins.get("data") if isinstance(plugins, dict) else plugins
            entries = entries if isinstance(entries, list) else []
            active_plugins = {
                item.get("id") for item in entries
                if isinstance(item, dict) and item.get("id") in plugin_ids
                and isinstance(item.get("state"), dict) and item["state"].get("status") == "active"
            } if status == 200 else set()
            if len(active_plugins) != len(plugin_ids):
                time.sleep(0.1)
        if len(active_plugins) != len(plugin_ids):
            raise ScenarioError("activation", "fixture plugins did not become active")
        result["activation"] = {"status": 200, "plugins": sorted(active_plugins)}

        result["fixtureDigests"]["installedBefore"] = [file_digest(path) for path in installed_paths]
        if result["fixtureDigests"]["installedBefore"] != result["fixtureDigests"]["sourceBefore"]:
            raise ScenarioError("fixture", "installed fixtures did not match approved sources")

        phase = "rpc-cases"
        for case in binding["cases"]:
            path = ("/api/rpc/" + quote(case["rpcID"], safe="") + "/" +
                    quote(case["method"], safe="") + "?" + location)
            submitted = time.time()
            status, raw, data = request(base, auth, "POST", path, case["body"], outer_deadline=outer_deadline)
            completed = time.time()
            call = {"id": case["id"], "status": status, "submittedAt": submitted,
                    "completedAt": completed, "responseBytes": len(raw),
                    "responseSha256": hashlib.sha256(raw).hexdigest()}
            if case["id"] == "bad-envelope":
                valid = False
                try:
                    actual_body = raw.decode("utf-8")
                    actual = json.loads(actual_body)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    actual_body = None
                    actual = None
                expected_shape = case["expected"]["jsonShape"]
                if isinstance(actual, dict):
                    shape = {
                        "jsonObject": True,
                        "keys": sorted(actual.keys()),
                        "statusMatches": status == case["status"],
                        "tagMatches": actual.get("_tag") == expected_shape["equals"]["_tag"],
                        "kindMatches": actual.get("kind") == expected_shape["equals"]["kind"],
                        "messageIsNonemptyString": isinstance(actual.get("message"), str) and bool(actual["message"]),
                    }
                    valid = (status == case["status"]
                             and set(actual.keys()) == set(expected_shape["keys"])
                             and shape["tagMatches"] and shape["kindMatches"]
                             and shape["messageIsNonemptyString"])
                else:
                    shape = {"jsonObject": False, "utf8Json": actual_body is not None,
                             "statusMatches": status == case["status"]}
                if valid:
                    call["responseBody"] = actual_body
                    call["actualDiagnostic"] = actual
                else:
                    call["responseShape"] = shape
                result["calls"].append(call)
                if not valid:
                    raise ScenarioError("rpc-bad-envelope", "RPC diagnostic did not match public shape contract")
                continue
            assert_response(case, status, raw, data, binding["privateSentinel"])
            if data is not None:
                call["response"] = data
            result["calls"].append(call)

        phase = "dispose"
        if stdin:
            stdin.close()
            stdin = None
        try:
            result["cleanup"]["exitCode"] = child.wait(timeout=DISPOSAL_CAP)
            result["cleanup"]["reaped"] = True
        except subprocess.TimeoutExpired:
            raise ScenarioError("dispose", "server did not exit within disposal cap")
        marker = workspace / "cleanup-marker"
        result["cleanup"]["marker"] = marker.read_text(encoding="utf-8") if marker.is_file() else None
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as error:
            result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
        result["fixtureDigests"]["sourceAfter"] = [file_digest(path) for path in fixture_paths]
        result["fixtureDigests"]["installedAfter"] = [file_digest(path) for path in installed_paths]
        if result["fixtureDigests"]["sourceAfter"] != result["fixtureDigests"]["sourceBefore"] or result["fixtureDigests"]["installedAfter"] != result["fixtureDigests"]["installedBefore"]:
            raise ScenarioError("fixture", "fixture digest changed during scenario")
        if result["cleanup"]["marker"] != "done" or result["cleanup"]["exitCode"] != 0 or not result["cleanup"]["listenerRefused"]:
            raise ScenarioError("dispose", "cleanup assertions failed")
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
