#!/usr/bin/env python3
"""Public RPC disconnect scenario for the pinned native server host."""

import argparse
import base64
import errno
import hashlib
import http.client
import json
import os
import queue
import select
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit


PROFILE = "server-process-bun-persist"


class ScenarioError(Exception):
    def __init__(self, phase, message):
        super().__init__(message)
        self.phase = phase


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return {"sha256": hasher.hexdigest(), "bytes": path.stat().st_size}


def read_record(pipe):
    line = pipe.readline(8193)
    if not line or len(line) > 8192 or not line.endswith(b"\n"):
        return None
    try:
        value = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def http_request(base, auth, method, path, body=None, timeout=5):
    connection = http.client.HTTPConnection(base.hostname, base.port, timeout=timeout)
    headers = {"Authorization": "Basic " + auth, "Accept": "application/json"}
    encoded = None
    if body is not None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    connection.request(method, path, body=encoded, headers=headers)
    response = connection.getresponse()
    raw = response.read(1_000_001)
    status = response.status
    response.close()
    connection.close()
    try:
        data = json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        data = None
    return status, raw, data


def wait_json(path, expected, deadline, child):
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise ScenarioError("receipt", "server exited before receipt")
        if path.is_file():
            try:
                observed = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                observed = None
            if observed is not None:
                if observed != expected:
                    raise ScenarioError("receipt", "public receipt did not match contract")
                return time.monotonic()
        time.sleep(0.02)
    raise ScenarioError("receipt", "public receipt did not arrive before deadline")


def run(args):
    started = time.monotonic()
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    if binding.get("version") != 1 or binding.get("task") != "M0.40.r04":
        raise ScenarioError("binding", "approved binding mismatch")
    if binding.get("runtimeProfile") != PROFILE:
        raise ScenarioError("binding", "approved runtime profile mismatch")

    repo = binding_path.parents[3]
    binary = Path(args.binary).resolve()
    entrypoint = Path(args.server_entrypoint or (repo / binding["entrypoint"]["path"])).resolve()
    if binary != Path(binding["binary"]["path"]).resolve():
        raise ScenarioError("binding", "binary path mismatch")
    source_paths = [repo / fixture["path"] for fixture in binding["fixtures"]]
    installed_paths = [root / fixture["installed"] for fixture in binding["fixtures"]]
    verified = [digest(path) for path in source_paths]
    expected_digests = [{"sha256": item["sha256"], "bytes": item["bytes"]} for item in binding["fixtures"]]
    if verified != expected_digests:
        raise ScenarioError("binding", "approved fixture source digest mismatch")
    for path, expected in ((binary, binding["binary"]), (entrypoint, binding["entrypoint"])):
        if digest(path) != {"sha256": expected["sha256"], "bytes": expected["bytes"]}:
            raise ScenarioError("binding", "approved runtime input digest mismatch")

    result = {
        "status": "failed", "baseline": binding["baseline"], "profile": PROFILE,
        "activation": None, "pending": {}, "healthy": None,
        "fixtureDigests": {"sourceBefore": verified, "ownedAfterActivation": None, "sourceAfter": None, "ownedAfter": None},
        "cleanup": {"pid": None, "exitCode": None, "reaped": False, "listenerRefused": False,
                    "markers": None, "scope": []},
    }
    child = None
    stdin = None
    pending_socket = None
    base = None
    phase = "launch"
    records = []
    records_lock = threading.Lock()
    start_event_queue = queue.Queue(maxsize=1)
    try:
        password = os.environ.get("OPENCODE_PASSWORD")
        if not password or os.environ.get("OPENCODE_TEST_ROOT") != str(root):
            raise ScenarioError("launch", "synthetic authorization or owned test root was not supplied")
        environment = os.environ.copy()
        child = subprocess.Popen(
            [str(binary), "--no-env-file", "run", str(entrypoint), str(binding_path)],
            cwd=workspace, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0,
        )
        stdin = child.stdin
        result["cleanup"]["pid"] = child.pid

        def drain_stdout():
            while True:
                record = read_record(child.stdout)
                if record is None:
                    if child.poll() is not None:
                        return
                    continue
                with records_lock:
                    records.append(record)
                if record.get("profile") == PROFILE:
                    try:
                        start_event_queue.put_nowait(record)
                    except queue.Full:
                        pass

        def drain_stderr():
            while child.stderr.readline(8193):
                pass

        threading.Thread(target=drain_stdout, daemon=True).start()
        threading.Thread(target=drain_stderr, daemon=True).start()
        try:
            ready = start_event_queue.get(timeout=binding["readyCapSeconds"])
        except queue.Empty:
            raise ScenarioError("ready", "server readiness timed out")
        if (set(ready) != {"url", "profile", "pid", "version"} or ready.get("pid") != child.pid
                or isinstance(ready.get("pid"), bool) or ready.get("version") != binding["applicationVersion"]):
            raise ScenarioError("ready", "readiness did not match the public contract")
        base = urlsplit(ready.get("url", ""))
        if base.scheme != "http" or base.hostname != "127.0.0.1" or not base.port or base.username or base.password:
            raise ScenarioError("ready", "readiness URL did not match the loopback contract")
        auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")
        phase = "api-info"
        status, _, info = http_request(base, auth, "GET", "/api/info")
        if status != 200 or not isinstance(info, dict) or info.get("pid") != child.pid or info.get("version") != binding["applicationVersion"]:
            raise ScenarioError("api-info", "authenticated server information did not match readiness")
        location = "location%5Bdirectory%5D=" + quote(str(workspace), safe="")
        phase = "activation"
        active = set()
        activation_deadline = time.monotonic() + binding["readyCapSeconds"]
        while time.monotonic() < activation_deadline and len(active) != len(binding["plugins"]):
            status, _, plugins = http_request(base, auth, "GET", "/api/plugin?" + location, timeout=2)
            entries = plugins.get("data") if isinstance(plugins, dict) else plugins
            entries = entries if isinstance(entries, list) else []
            active = {item.get("id") for item in entries if isinstance(item, dict)
                      and item.get("id") in binding["plugins"] and isinstance(item.get("state"), dict)
                      and item["state"].get("status") == "active"} if status == 200 else set()
            if len(active) != len(binding["plugins"]):
                time.sleep(0.1)
        if active != set(binding["plugins"]):
            raise ScenarioError("activation", "both contract plugins did not become active")
        result["activation"] = {"status": 200, "plugins": sorted(active)}
        result["fixtureDigests"]["ownedAfterActivation"] = [digest(path) for path in installed_paths]
        if result["fixtureDigests"]["ownedAfterActivation"] != verified:
            raise ScenarioError("fixture", "host-installed fixture digest did not match source")

        phase = "pending-admission"
        pending = binding["pending"]
        pending_path = ("/api/rpc/" + quote(pending["rpcID"], safe="") + "/" + quote(pending["method"], safe="") + "?" + location)
        pending_socket = socket.create_connection((base.hostname, base.port), timeout=5)
        pending_socket.settimeout(5)
        request_body = json.dumps(pending["body"], separators=(",", ":")).encode("utf-8")
        request_bytes = (f"POST {pending_path} HTTP/1.1\r\nHost: {base.hostname}:{base.port}\r\n"
                         f"Authorization: Basic {auth}\r\nAccept: application/json\r\n"
                         "Content-Type: application/json\r\nConnection: keep-alive\r\n"
                         f"Content-Length: {len(request_body)}\r\n\r\n").encode("ascii") + request_body
        submitted_at = time.monotonic()
        pending_socket.sendall(request_bytes)
        admission_path = workspace / pending["admissionPath"]
        admission_at = wait_json(admission_path, pending["admission"], submitted_at + pending["timerSeconds"], child)
        admission_observed = json.loads(admission_path.read_text(encoding="utf-8"))
        if admission_at - submitted_at >= pending["timerSeconds"]:
            raise ScenarioError("pending-admission", "admission arrived outside the pending interval")
        readable, _, _ = select.select([pending_socket], [], [], 0)
        if readable:
            peek = pending_socket.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
            if peek:
                raise ScenarioError("pending-barrier", "pending RPC produced response bytes before disconnect")
        result["pending"]["admittedAt"] = time.time()
        result["pending"]["submittedAt"] = time.time() - (admission_at - submitted_at)
        result["pending"]["admission"] = admission_observed
        result["pending"]["admissionSeconds"] = round(admission_at - submitted_at, 6)
        result["pending"]["responseBytesAtBarrier"] = 0
        phase = "disconnect"
        pending_socket.shutdown(socket.SHUT_RDWR)
        pending_socket.close()
        pending_socket = None
        closed_at = time.monotonic()
        result["pending"]["closedAt"] = time.time()
        terminal_path = workspace / pending["terminalPath"]
        terminal_at = wait_json(terminal_path, pending["terminal"], closed_at + pending["abortCapSeconds"], child)
        terminal_observed = json.loads(terminal_path.read_text(encoding="utf-8"))
        result["pending"]["terminalAt"] = time.time()
        result["pending"]["terminal"] = terminal_observed
        result["pending"]["abortSeconds"] = round(terminal_at - closed_at, 6)
        result["pending"]["terminalDigest"] = digest(terminal_path)

        phase = "healthy-rpc"
        healthy = binding["healthy"]
        healthy_path = ("/api/rpc/" + quote(healthy["rpcID"], safe="") + "/" + quote(healthy["method"], safe="") + "?" + location)
        healthy_started = time.time()
        status, raw, data = http_request(base, auth, "POST", healthy_path, healthy["body"],
                                         timeout=binding["operationCapSeconds"])
        if status != healthy["status"] or data != healthy["expected"]:
            raise ScenarioError("healthy-rpc", "independent healthy RPC response did not match contract")
        if json.dumps(data, separators=(",", ":")) != json.dumps(healthy["expected"], separators=(",", ":")):
            raise ScenarioError("healthy-rpc", "healthy RPC output was not exact")
        if json.loads(terminal_path.read_text(encoding="utf-8")) != pending["terminal"]:
            raise ScenarioError("healthy-rpc", "terminal receipt changed after healthy RPC")
        result["pending"]["terminalDigestAfterHealthy"] = digest(terminal_path)
        if result["pending"]["terminalDigestAfterHealthy"] != result["pending"]["terminalDigest"]:
            raise ScenarioError("healthy-rpc", "terminal receipt identity changed after healthy RPC")
        result["healthy"] = {"status": status, "response": data, "responseBytes": len(raw),
                              "startedAt": healthy_started, "completedAt": time.time()}

        phase = "dispose"
        if stdin:
            stdin.close()
            stdin = None
        try:
            result["cleanup"]["exitCode"] = child.wait(timeout=binding["disposalCapSeconds"])
            result["cleanup"]["reaped"] = True
        except subprocess.TimeoutExpired:
            raise ScenarioError("dispose", "server did not exit within disposal cap")
        result["cleanup"]["markers"] = {
            marker: (workspace / marker).read_text(encoding="utf-8") if (workspace / marker).is_file() else None
            for marker in binding["cleanupMarkers"]
        }
        if any(value != "done" for value in result["cleanup"]["markers"].values()):
            raise ScenarioError("dispose", "cleanup markers did not match contract")
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as error:
            result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
        if not result["cleanup"]["listenerRefused"]:
            raise ScenarioError("dispose", "listener did not refuse connections after disposal")

        scope_path = root / "host-scope.jsonl"
        try:
            scope_lines = scope_path.read_text(encoding="utf-8").splitlines()
            scope = [json.loads(line) for line in scope_lines]
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            raise ScenarioError("dispose", "host disposal scope receipt was invalid")
        result["cleanup"]["scope"] = scope
        if (len(scope) != 2
                or any(not isinstance(record, dict) or set(record) != {"event", "pid", "at"} for record in scope)
                or [record.get("event") for record in scope] != ["before-app-disposal", "after-app-disposal"]
                or any(record.get("pid") != child.pid or isinstance(record.get("pid"), bool) for record in scope)):
            raise ScenarioError("dispose", "actual-process disposal scope pair was incomplete")
        try:
            scope_times = [
                datetime.fromisoformat(record["at"][:-1] + "+00:00")
                for record in scope
                if isinstance(record["at"], str) and record["at"].endswith("Z")
            ]
        except (TypeError, ValueError):
            raise ScenarioError("dispose", "host disposal scope timestamps were invalid")
        if (len(scope_times) != 2 or any(value.utcoffset() != timezone.utc.utcoffset(value) for value in scope_times)
                or (scope_times[1] - scope_times[0]).total_seconds() < 0
                or (scope_times[1] - scope_times[0]).total_seconds() > binding["disposalCapSeconds"]):
            raise ScenarioError("dispose", "host disposal scope timestamps exceeded the disposal contract")
        if result["cleanup"]["exitCode"] != 0:
            raise ScenarioError("dispose", "server exited unsuccessfully")
        result["pending"]["terminalDigestAfterEof"] = digest(terminal_path)
        if result["pending"]["terminalDigestAfterEof"] != result["pending"]["terminalDigest"]:
            raise ScenarioError("dispose", "terminal receipt identity changed after EOF")
        result["fixtureDigests"]["sourceAfter"] = [digest(path) for path in source_paths]
        result["fixtureDigests"]["ownedAfter"] = [digest(path) for path in installed_paths]
        if result["fixtureDigests"]["sourceAfter"] != verified or result["fixtureDigests"]["ownedAfter"] != verified:
            raise ScenarioError("fixture", "fixture digests changed during scenario")
        result["status"] = "passed"
    except ScenarioError as error:
        result["failure"] = {"phase": error.phase, "message": str(error)}
    except Exception as error:
        result["failure"] = {"phase": phase, "message": type(error).__name__}
    finally:
        if pending_socket:
            try:
                pending_socket.close()
            except OSError:
                pass
        if stdin:
            try:
                stdin.close()
            except OSError:
                pass
        if child is not None and child.poll() is None:
            child.kill()
            try:
                child.wait(timeout=binding["disposalCapSeconds"])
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
    parser.add_argument("--server-entrypoint")
    return run(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
