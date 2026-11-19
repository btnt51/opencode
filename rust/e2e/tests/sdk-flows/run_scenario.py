#!/usr/bin/env python3
"""Bounded public SDK consumer flows against one real TypeScript server."""

import argparse
import base64
import datetime
import errno
import hashlib
import json
import math
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit


class ScenarioError(Exception):
    def __init__(self, phase, message):
        super().__init__(message)
        self.phase = phase


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def file_record(path):
    return {"bytes": Path(path).stat().st_size, "sha256": digest(path)}


def pipe_stats():
    return {"lines": 0, "bytes": 0, "digest": hashlib.sha256(), "categories": {}}


def drain_pipe(pipe, stats, lock, readiness, child_pid, application_version, profile):
    while True:
        line = pipe.readline(8193)
        if not line:
            with lock:
                stats["categories"]["eof"] = stats["categories"].get("eof", 0) + 1
            return
        oversized = len(line) > 8192 and not line.endswith(b"\n")
        with lock:
            stats["lines"] += 1
            stats["bytes"] += len(line)
            stats["digest"].update(line)
            category = "oversized" if oversized else "non_json"
            stats["categories"][category] = stats["categories"].get(category, 0) + 1
        if readiness is None or oversized or not line.endswith(b"\n"):
            continue
        try:
            record = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(record, dict) or record.get("profile") != profile:
            continue
        if set(record) != {"url", "profile", "pid", "version"}:
            readiness.put(("invalid", None))
            continue
        base = urlsplit(record.get("url", ""))
        valid_url = (
            base.scheme == "http" and base.hostname == "127.0.0.1" and base.port
            and not base.username and not base.password and base.path in ("", "/")
            and not base.query and not base.fragment
        )
        if record.get("pid") != child_pid or isinstance(record.get("pid"), bool):
            readiness.put(("invalid", None))
            continue
        if record.get("version") != application_version or not valid_url:
            readiness.put(("invalid", None))
            continue
        readiness.put(("ready", record))


def pipe_summary(stats, lock):
    with lock:
        return {
            "lines": stats["lines"], "bytes": stats["bytes"],
            "sha256": stats["digest"].hexdigest(), "categories": dict(stats["categories"]),
        }


def normalized_session(value, case):
    if not isinstance(value, dict):
        raise ScenarioError("consumers", "session result is not an object")
    expected = dict(case["input"])
    created = value.pop("createdMilliseconds", None)
    if value != expected:
        raise ScenarioError("consumers", "session fields did not match the expected input")
    if isinstance(created, bool) or not isinstance(created, (int, float)) or not math.isfinite(created) or created <= 0:
        raise ScenarioError("consumers", "createdMilliseconds was not a positive finite number")
    return expected | {"createdMilliseconds": created}


def validate_receipt(receipt, binding):
    cases = binding["cases"]
    if not isinstance(receipt, dict) or set(receipt) != {"consumers"}:
        raise ScenarioError("consumers", "consumer receipt shape mismatch")
    consumers = receipt["consumers"]
    if not isinstance(consumers, list) or len(consumers) != len(cases):
        raise ScenarioError("consumers", "consumer receipt count mismatch")
    observed = []
    seen_ids = set()
    for index, (consumer, case) in enumerate(zip(consumers, cases)):
        if not isinstance(consumer, dict) or set(consumer) != {
            "id", "package", "version", "mode", "input", "created", "loaded", "requests"
        }:
            raise ScenarioError("consumers", "consumer receipt entry shape mismatch")
        if consumer["id"] != case["id"] or consumer["package"] != case["package"]:
            raise ScenarioError("consumers", "consumer order or package mismatch")
        if consumer["version"] != case["version"] or consumer["mode"] != case["mode"]:
            raise ScenarioError("consumers", "consumer version or mode mismatch")
        expected_input = {"id": case["sessionID"], "title": case["title"], "directory": binding["workspace"]}
        if consumer["input"] != expected_input:
            raise ScenarioError("consumers", "consumer input did not match the bound case")
        if case["sessionID"] in seen_ids:
            raise ScenarioError("binding", "case session IDs must be distinct")
        seen_ids.add(case["sessionID"])
        created = normalized_session(consumer["created"], {"input": expected_input})
        loaded = normalized_session(consumer["loaded"], {"input": expected_input})
        if created["createdMilliseconds"] != loaded["createdMilliseconds"]:
            raise ScenarioError("consumers", "create and readback timestamps differ")
        requests = consumer["requests"]
        expected_path = "/api/session/" + case["sessionID"]
        expected_requests = [
            {"method": "POST", "path": "/api/session", "status": 200, "authorizationPresent": True},
            {"method": "GET", "path": expected_path, "status": 200, "authorizationPresent": True},
        ]
        if requests != expected_requests:
            raise ScenarioError("consumers", "consumer HTTP observations did not match the contract")
        observed.append({
            "id": consumer["id"], "package": consumer["package"], "version": consumer["version"],
            "mode": consumer["mode"], "input": expected_input, "created": created,
            "loaded": loaded, "requests": requests,
        })
    if len(seen_ids) != len(cases):
        raise ScenarioError("binding", "case session IDs must be distinct")
    return observed


def validate_markers(path, host_pid, cap):
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
        markers = [json.loads(line) for line in lines]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ScenarioError("dispose", "host scope markers could not be read") from error
    if len(markers) != 2 or [item.get("event") for item in markers] != ["before-app-disposal", "after-app-disposal"]:
        raise ScenarioError("dispose", "host scope marker pair was invalid")
    times = []
    for marker in markers:
        if set(marker) != {"event", "pid", "at"} or type(marker["pid"]) is not int or marker["pid"] != host_pid:
            raise ScenarioError("dispose", "host scope marker PID or shape mismatch")
        if not isinstance(marker["at"], str) or not marker["at"].endswith("Z"):
            raise ScenarioError("dispose", "host scope marker timestamp was invalid")
        times.append(datetime.datetime.fromisoformat(marker["at"].replace("Z", "+00:00")))
    elapsed = (times[1] - times[0]).total_seconds()
    if elapsed < 0 or elapsed > cap:
        raise ScenarioError("dispose", "host scope marker interval exceeded its cap")
    return {"markers": markers, "elapsedSeconds": elapsed}


def run(args):
    started = time.monotonic()
    root = Path(args.owned_root).resolve()
    workspace = root / "workspace"
    root.mkdir(parents=True, exist_ok=True)
    workspace.mkdir(parents=True, exist_ok=True)
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    outer_deadline = started + binding["outerCapSeconds"]
    result = {
        "status": "failed", "task": binding.get("task"), "schemaVersion": binding.get("version"),
        "baseline": binding.get("baseline"), "binding": binding, "consumers": [],
        "process": {"host": {"pid": None, "exitCode": None, "reaped": False},
                    "consumer": {"pid": None, "exitCode": None, "reaped": False}},
        "cleanup": {"pid": None, "exitCode": None, "reaped": False, "listenerRefused": False,
                    "ownedRootRemoved": False},
        "observed": {"hostScope": None, "socketRefused": False},
        "diagnostics": {},
    }
    host = consumer = None
    phase = "binding"
    try:
        if not os.environ.get("OPENCODE_TEST_ROOT") or Path(os.environ["OPENCODE_TEST_ROOT"]).resolve() != root:
            raise ScenarioError(phase, "synthetic test root did not match owned root")
        for key, path in (("binary", args.binary), ("entrypoint", args.server_entrypoint)):
            artifact = binding[key]
            expected = (binding_path.parents[3] / artifact["path"]).resolve()
            actual = Path(path).resolve()
            if key == "entrypoint":
                if not actual.is_relative_to(root):
                    raise ScenarioError("binding", "server entrypoint copy is outside the owned root")
                if not expected.is_file() or expected.stat().st_size != artifact["bytes"] or digest(expected) != artifact["sha256"]:
                    raise ScenarioError("binding", "bound server entrypoint size or digest mismatch")
            if (key == "binary" and actual != expected) or not actual.is_file() or actual.stat().st_size != artifact["bytes"] or digest(actual) != artifact["sha256"]:
                raise ScenarioError("binding", key + " path, size, or digest mismatch")
        result["observed"]["executableBefore"] = {
            "binary": file_record(args.binary), "entrypoint": file_record(args.server_entrypoint),
        }
        consumer_ref = binding["consumerScript"]
        consumer_source = (binding_path.parents[3] / consumer_ref["path"]).resolve()
        if not consumer_source.is_file() or consumer_source.stat().st_size != consumer_ref["bytes"] or digest(consumer_source) != consumer_ref["sha256"]:
            raise ScenarioError("binding", "consumer script size or digest mismatch")
        consumer_bytes = consumer_source.read_bytes()
        if len(consumer_bytes) != consumer_ref["bytes"] or hashlib.sha256(consumer_bytes).hexdigest() != consumer_ref["sha256"]:
            raise ScenarioError("binding", "consumer script changed while being read")
        owned_script = root / "run-consumers.ts"
        owned_script.write_bytes(consumer_bytes)
        if owned_script.stat().st_size != consumer_ref["bytes"] or digest(owned_script) != consumer_ref["sha256"]:
            raise ScenarioError("binding", "owned consumer copy differs from bound script")
        result["observed"]["consumerScriptBefore"] = file_record(consumer_source)

        version = subprocess.run(
            [str(Path(args.binary).resolve()), "--version"], cwd=workspace, env=os.environ.copy(),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=min(5, max(0.1, outer_deadline - time.monotonic())), check=False,
        )
        if version.returncode != 0 or version.stdout.decode("utf-8", errors="replace").strip() != binding["bunVersion"]:
            raise ScenarioError("binding", "runtime version did not match the pinned Bun version")
        result["observed"]["bunVersion"] = binding["bunVersion"]

        env = os.environ.copy()
        phase = "launch"
        host = subprocess.Popen(
            [str(Path(args.binary).resolve()), "--no-env-file", "run", str(Path(args.server_entrypoint).resolve())],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
        )
        result["process"]["host"]["pid"] = host.pid
        result["cleanup"]["pid"] = host.pid
        pipe_lock = threading.Lock()
        ready_queue = queue.Queue(maxsize=4)
        stdout_stats = pipe_stats()
        stderr_stats = pipe_stats()
        stdout_thread = threading.Thread(target=drain_pipe, args=(host.stdout, stdout_stats, pipe_lock, ready_queue, host.pid, binding["applicationVersion"], binding["runtimeProfile"]), daemon=True)
        stderr_thread = threading.Thread(target=drain_pipe, args=(host.stderr, stderr_stats, pipe_lock, None, host.pid, binding["applicationVersion"], binding["runtimeProfile"]), daemon=True)
        stdout_thread.start()
        stderr_thread.start()
        try:
            state, ready = ready_queue.get(timeout=min(binding["readyCapSeconds"], 30, outer_deadline - time.monotonic()))
        except queue.Empty as error:
            raise ScenarioError("readiness", "host readiness deadline exceeded") from error
        if state != "ready":
            raise ScenarioError("readiness", "host readiness record was invalid")
        result["observed"]["ready"] = {"url": ready["url"], "pid": ready["pid"], "version": ready["version"], "profile": ready["profile"]}
        base = urlsplit(ready["url"])
        if not os.environ.get("OPENCODE_PASSWORD"):
            raise ScenarioError("launch", "synthetic password was not supplied")
        result["observed"]["authorizationPresent"] = True

        phase = "consumers"
        consumer = subprocess.Popen(
            [str(Path(args.binary).resolve()), "--no-env-file", "run", str(owned_script),
             "--base-url", ready["url"], "--owned-workspace", str(workspace)],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
        )
        result["process"]["consumer"]["pid"] = consumer.pid
        try:
            consumer_out, consumer_err = consumer.communicate(
                timeout=min(binding["operationCapSeconds"], 20, outer_deadline - time.monotonic())
            )
        except subprocess.TimeoutExpired as error:
            raise ScenarioError("consumers", "consumer operation deadline exceeded") from error
        if len(consumer_out) > 1_000_000 or len(consumer_err) > 1_000_000:
            raise ScenarioError("consumers", "consumer output exceeded capture limit")
        result["process"]["consumer"].update({"exitCode": consumer.returncode, "reaped": True})
        password = os.environ.get("OPENCODE_PASSWORD", "")
        authorization = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii") if password else ""
        consumer_stderr = consumer_err.decode("utf-8", errors="replace")
        if password:
            consumer_stderr = consumer_stderr.replace(password, "[redacted]")
        if authorization:
            consumer_stderr = consumer_stderr.replace(authorization, "[redacted]")
        result["diagnostics"]["consumer"] = {
            "stdoutBytes": len(consumer_out), "stdoutSha256": hashlib.sha256(consumer_out).hexdigest(),
            "stderrBytes": len(consumer_err), "stderrSha256": hashlib.sha256(consumer_err).hexdigest(),
            "stderrTail": consumer_stderr[-2048:],
        }
        if consumer.returncode != 0:
            raise ScenarioError("consumers", "consumer process failed")
        receipts = []
        for line in consumer_out.splitlines():
            try:
                candidate = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if isinstance(candidate, dict) and set(candidate) == {"consumers"}:
                receipts.append(candidate)
        if len(receipts) != 1:
            raise ScenarioError("consumers", "expected exactly one consumer receipt")
        binding["workspace"] = str(workspace)
        result["consumers"] = validate_receipt(receipts[0], binding)

        phase = "dispose"
        if consumer.stdin:
            consumer.stdin.close()
        if host.stdin:
            host.stdin.close()
        try:
            host.wait(timeout=min(binding["disposalCapSeconds"], 10, outer_deadline - time.monotonic()))
        except subprocess.TimeoutExpired as error:
            raise ScenarioError("dispose", "host did not exit after natural stdin EOF") from error
        result["process"]["host"].update({"exitCode": host.returncode, "reaped": True})
        result["cleanup"].update({"exitCode": host.returncode, "reaped": True})
        if host.returncode != 0:
            raise ScenarioError("dispose", "host did not exit successfully")
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as error:
            result["observed"]["socketRefused"] = error.errno == errno.ECONNREFUSED
        result["cleanup"]["listenerRefused"] = result["observed"]["socketRefused"]
        if not result["cleanup"]["listenerRefused"]:
            raise ScenarioError("dispose", "host listener did not refuse connections after exit")
        result["observed"]["hostScope"] = validate_markers(root / "host-scope.jsonl", host.pid, binding["disposalCapSeconds"])
        result["status"] = "passed"
    except ScenarioError as error:
        phase = error.phase
        result["failure"] = {"phase": phase, "message": str(error)}
    except Exception as error:
        result["failure"] = {"phase": phase, "message": type(error).__name__}
    finally:
        if consumer is not None and consumer.poll() is None:
            consumer.kill()
            try:
                consumer.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        if consumer is not None and consumer.poll() is not None:
            result["process"]["consumer"].update({"exitCode": consumer.returncode, "reaped": True})
        if host is not None:
            if host.stdin and not host.stdin.closed:
                try:
                    host.stdin.close()
                except OSError:
                    pass
            if host.poll() is None:
                host.kill()
                try:
                    host.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
            if host.poll() is not None:
                result["process"]["host"].update({"exitCode": host.returncode, "reaped": True})
                result["cleanup"].update({"exitCode": host.returncode, "reaped": True})
            stdout_thread.join(timeout=1)
            stderr_thread.join(timeout=1)
            result["diagnostics"]["host"] = {
                "stdout": pipe_summary(stdout_stats, pipe_lock),
                "stderr": pipe_summary(stderr_stats, pipe_lock),
            }
        if "executableBefore" in result["observed"]:
            result["observed"]["executableAfter"] = {
                "binary": file_record(args.binary), "entrypoint": file_record(args.server_entrypoint),
            }
            if result["observed"]["executableAfter"] != result["observed"]["executableBefore"]:
                result["status"] = "failed"
                result["failure"] = {"phase": "binding", "message": "executable input changed during execution"}
        if "consumerScriptBefore" in result["observed"]:
            result["observed"]["consumerScriptAfter"] = file_record(consumer_source)
            result["observed"]["ownedConsumerAfter"] = file_record(owned_script)
            if result["observed"]["consumerScriptAfter"] != result["observed"]["consumerScriptBefore"] or result["observed"]["ownedConsumerAfter"] != result["observed"]["consumerScriptBefore"]:
                result["status"] = "failed"
                result["failure"] = {"phase": "binding", "message": "consumer script input changed during execution"}
        result["cleanup"]["ownedRootRemoved"] = None
        result["elapsedSeconds"] = time.monotonic() - started
        result["observed"].pop("secret", None)
        output = Path(args.result) if args.result else root / "result.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    parser.add_argument("--result")
    args = parser.parse_args()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
