#!/usr/bin/env python3
"""Collector-launched public regression scenario for unknown migration schemas."""

import argparse
import errno
import gzip
import hashlib
import io
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path


PORT = 31641
OUTPUT_LIMIT = 1024 * 1024


class ScenarioError(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_bound_file(repo, item):
    path = repo / item["path"]
    data = path.read_bytes()
    require(len(data) == item["bytes"], "bound input length mismatch")
    require(digest(data) == item["sha256"], "bound input digest mismatch")
    return data


def require(condition, message):
    if not condition:
        raise ScenarioError(message)


def make_profile(root, name, binding, master_bytes):
    owned = root / name
    paths = {key: owned / key for key in ("home", "workspace", "config", "data", "cache", "state", "runtime", "tmp")}
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    paths["runtime"].chmod(0o700)
    (paths["config"] / "config.json").write_text("{}", encoding="utf-8")
    if master_bytes is not None:
        (paths["data"] / "opencode.db").write_bytes(master_bytes)
    return owned, paths


def bounded_drain(stream, result):
    total = 0
    kept = bytearray()
    hasher = hashlib.sha256()
    while True:
        chunk = stream.read(65536)
        if not chunk:
            break
        total += len(chunk)
        hasher.update(chunk)
        if len(kept) < OUTPUT_LIMIT:
            kept.extend(chunk[: OUTPUT_LIMIT - len(kept)])
        result["live"].extend(chunk[: max(0, OUTPUT_LIMIT - len(result["live"]))])
    result["total"] = total
    result["bytes"] = bytes(kept)
    result["sha256"] = hasher.hexdigest()


def launch(binary, entrypoint, port, owned, paths, binding):
    argv = [str(binary), "--no-env-file", "run", str(entrypoint), str(port)]
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(paths["home"]),
            "XDG_CONFIG_HOME": str(paths["config"]),
            "XDG_DATA_HOME": str(paths["data"]),
            "XDG_CACHE_HOME": str(paths["cache"]),
            "XDG_STATE_HOME": str(paths["state"]),
            "XDG_RUNTIME_DIR": str(paths["runtime"]),
            "TMPDIR": str(paths["tmp"]),
            "OPENCODE_TEST_ROOT": str(owned),
        }
    )
    proc = subprocess.Popen(
        argv,
        cwd=paths["workspace"],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    outputs = [{"live": bytearray()}, {"live": bytearray()}]
    threads = [
        threading.Thread(target=bounded_drain, args=(proc.stdout, outputs[0]), daemon=True),
        threading.Thread(target=bounded_drain, args=(proc.stderr, outputs[1]), daemon=True),
    ]
    for thread in threads:
        thread.start()
    return proc, outputs, threads


def wait_until(predicate, timeout, label):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.05)
    raise ScenarioError(label)


def http_json(url, timeout=1):
    password = os.environ.get("OPENCODE_PASSWORD")
    require(bool(password), "synthetic auth credential missing")
    manager = urllib.request.HTTPPasswordMgrWithDefaultRealm()
    manager.add_password(None, url, "opencode", password)
    opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(manager))
    with opener.open(url, timeout=timeout) as response:
        return response.status, json.loads(response.read())


def connection_refused(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return False
    except OSError as error:
        return error.errno == errno.ECONNREFUSED


def finish_process(proc, threads, timeout, expected):
    code = proc.wait(timeout=timeout)
    for thread in threads:
        thread.join(timeout=2)
    require(all(not thread.is_alive() for thread in threads), "output streams did not drain")
    if proc.stdin and not proc.stdin.closed:
        proc.stdin.close()
    for stream in (proc.stdout, proc.stderr):
        if stream and not stream.closed:
            stream.close()
    require(proc.poll() == code, "process was not reaped")
    require(code == expected, "unexpected process exit status")
    return code


def stop_process(proc, threads):
    if proc.poll() is None:
        proc.kill()
    if proc.stdin and not proc.stdin.closed:
        proc.stdin.close()
    proc.wait()
    for thread in threads:
        thread.join(timeout=2)
    for stream in (proc.stdout, proc.stderr):
        if stream and not stream.closed:
            stream.close()


def inspect_scope(path, pid, cap):
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line]
    require(len(rows) == 2, "host scope event count mismatch")
    require([row.get("event") for row in rows] == ["before-app-disposal", "after-app-disposal"], "host scope event order mismatch")
    pattern = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$")
    parsed = []
    for row in rows:
        require(set(row) == {"event", "pid", "at"}, "host scope event shape mismatch")
        require(row["pid"] == pid, "host scope PID mismatch")
        require(isinstance(row["at"], str) and pattern.fullmatch(row["at"]), "host scope timestamp is not UTC ISO8601")
        parsed.append(datetime.fromisoformat(row["at"].replace("Z", "+00:00")))
    require(parsed[1] >= parsed[0], "host scope timestamps are out of order")
    require((parsed[1] - parsed[0]).total_seconds() <= cap, "host scope disposal exceeded cap")
    return raw


def safe_output_record(outputs):
    return [
        {"stream": name, "bytes": item.get("total", 0), "sha256": item.get("sha256", digest(item.get("bytes", b"")))}
        for name, item in zip(("stdout", "stderr"), outputs)
    ]


def run(args, receipt):
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    repo = binding_path.parents[3]
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    binary = Path(args.binary).resolve()
    entrypoint = Path(args.server_entrypoint).resolve()
    binary_data = binary.read_bytes()
    require(len(binary_data) == binding["binary"]["bytes"], "binary length mismatch")
    require(digest(binary_data) == binding["binary"]["sha256"], "binary digest mismatch")
    entry_data = entrypoint.read_bytes()
    require(len(entry_data) == binding["entrypoint"]["bytes"], "entrypoint length mismatch")
    require(digest(entry_data) == binding["entrypoint"]["sha256"], "entrypoint digest mismatch")
    version = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=5, check=False)
    require(version.returncode == 0 and binding["bunVersion"] in version.stdout, "binary version mismatch")
    master = read_bound_file(repo, binding["master"])
    negative_gzip = read_bound_file(repo, binding["negative"]["gzip"])
    master_before = digest(master)
    gzip_before = digest(negative_gzip)

    control_root, control_paths = make_profile(root, "control", binding, master)
    port = binding["port"]
    control, control_output, control_threads = launch(binary, entrypoint, port, control_root, control_paths, binding)
    receipt["control"] = {"pid": control.pid, "readyCount": 0, "status": None}
    receipt["cleanup"] = {"pid": control.pid}
    receipt["stages"].append("control-started")
    try:
        ready = None
        ready_deadline = time.monotonic() + binding["readyCapSeconds"]
        while time.monotonic() < ready_deadline and control.poll() is None:
            combined = b"\n".join(bytes(item["live"]) for item in control_output)
            ready_lines = [line for line in combined.decode("utf-8", "replace").splitlines() if line.strip()]
            ready = None
            for line in ready_lines:
                try:
                    candidate = json.loads(line)
                except ValueError:
                    continue
                if isinstance(candidate, dict) and set(candidate) == {"url", "profile", "pid", "version"}:
                    ready = candidate
                    receipt["control"]["readyCount"] += 1
                    break
            if ready:
                break
            time.sleep(0.05)
        require(ready is not None, "control did not emit a valid ready record")
        require(ready["profile"] == binding["runtimeProfile"], "ready profile mismatch")
        require(ready["version"] == binding["applicationVersion"], "ready version mismatch")
        require(isinstance(ready["pid"], int) and ready["pid"] == control.pid, "ready PID mismatch")
        require(ready["url"].startswith("http://127.0.0.1:"), "ready URL is not loopback")
        require(urllib.parse.urlparse(ready["url"]).port == PORT, "ready port mismatch")
        status, info = http_json(ready["url"] + "/api/info")
        receipt["control"]["status"] = status
        require(status == 200 and info.get("pid") == control.pid and info.get("version") == binding["applicationVersion"], "public info response mismatch")
        status, session = http_json(ready["url"] + "/api/session/" + binding["seededSession"]["id"])
        receipt["control"]["sessionStatus"] = status
        session = session.get("data", {})
        require(status == 200 and session.get("id") == binding["seededSession"]["id"] and session.get("title") == binding["seededSession"]["title"], "seeded session response mismatch")
        control.stdin.close()
        finish_process(control, control_threads, binding["disposalCapSeconds"], 0)
        wait_until(lambda: connection_refused(port), 2, "control listener remained open after disposal")
        scope_file = control_root / "host-scope.jsonl"
        scope_raw = inspect_scope(scope_file, control.pid, binding["disposalCapSeconds"])
        outer_scope = root / "host-scope.jsonl"
        outer_scope.write_bytes(scope_raw)
        receipt["control"].update({"exit": 0, "reaped": control.poll() == 0, "refused": True, "scopeEvents": 2})
        receipt["cleanup"] = {"pid": control.pid, "hostScopeCopied": True}
        receipt["stages"].append("control-complete")
    except Exception:
        stop_process(control, control_threads)
        receipt["control"].update({"exit": control.returncode, "reaped": control.poll() is not None, "outputs": safe_output_record(control_output)})
        raise

    with gzip.GzipFile(fileobj=io.BytesIO(negative_gzip)) as compressed:
        negative_raw = compressed.read(binding["negative"]["rawBytes"] + 1)
    require(len(negative_raw) == binding["negative"]["rawBytes"], "negative fixture length mismatch")
    require(digest(negative_raw) == binding["negative"]["rawSHA256"], "negative fixture digest mismatch")
    negative_root, negative_paths = make_profile(root, "negative", binding, negative_raw)
    negative, negative_output, negative_threads = launch(binary, entrypoint, port, negative_root, negative_paths, binding)
    receipt["negative"] = {"pid": negative.pid, "readyCount": 0, "reaped": False, "refused": False}
    receipt["stages"].append("negative-started")
    try:
        code = finish_process(negative, negative_threads, binding["negativeCapSeconds"], binding["negativeExitCode"])
    except Exception:
        stop_process(negative, negative_threads)
        receipt["negative"].update({"exit": negative.returncode, "reaped": negative.poll() is not None, "outputs": safe_output_record(negative_output)})
        raise
    outputs = safe_output_record(negative_output)
    receipt["negative"].update({"exit": code, "reaped": negative.poll() == code, "outputs": outputs})
    require(receipt["negative"]["reaped"], "negative process was not reaped")
    refused = connection_refused(port)
    receipt["negative"]["refused"] = refused
    require(refused, "negative listener remained open after process exit")
    stdout = negative_output[0].get("bytes", b"").decode("utf-8", "replace")
    stderr = negative_output[1].get("bytes", b"").decode("utf-8", "replace")
    diagnostic_stream = "stdout" if binding["diagnostic"] in stdout else "stderr" if binding["diagnostic"] in stderr else None
    receipt["negative"]["diagnostic"] = {"stream": diagnostic_stream, "text": binding["diagnostic"]}
    require(diagnostic_stream is not None, "bound migration diagnostic missing")
    output = stdout + "\n" + stderr
    ready_seen = False
    for line in output.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and set(value) == {"url", "profile", "pid", "version"}:
            ready_seen = True
            receipt["negative"]["readyCount"] += 1
    require(not ready_seen, "negative process emitted an application-ready record")
    receipt["stages"].append("negative-complete")
    require(digest(read_bound_file(repo, binding["master"])) == master_before, "master fixture changed")
    require(digest(read_bound_file(repo, binding["negative"]["gzip"])) == gzip_before, "negative fixture changed")
    return {
        "ok": True,
        "status": "passed",
        "elapsedSeconds": time.monotonic() - receipt["startedMonotonic"],
        "control": {"exit": 0, "status": receipt["control"]["status"], "sessionStatus": receipt["control"]["sessionStatus"], "readyCount": receipt["control"]["readyCount"], "ready": {"pid": control.pid, "version": binding["applicationVersion"], "profile": binding["runtimeProfile"]}},
        "negative": {"exit": code, "pid": negative.pid, "reaped": True, "refused": True, "diagnostic": receipt["negative"]["diagnostic"], "outputs": outputs, "ready": False, "readyCount": receipt["negative"]["readyCount"]},
        "cleanup": {"pid": control.pid, "scopeEvents": 2, "hostScopeCopied": True},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    args = parser.parse_args()
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    receipt = {"status": "running", "stages": [], "cleanup": {"pid": None}, "startedMonotonic": time.monotonic()}
    try:
        result = run(args, receipt)
    except Exception as error:
        result = receipt
        result.update({"ok": False, "status": "failed", "failure": str(error)[:240], "elapsedSeconds": time.monotonic() - receipt["startedMonotonic"]})
        result.pop("startedMonotonic", None)
        (root / "result.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
        return 1
    result.update({"status": "passed", "elapsedSeconds": result["elapsedSeconds"]})
    result.pop("startedMonotonic", None)
    (root / "result.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
