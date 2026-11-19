#!/usr/bin/env python3
"""Collector-launched public corrupt-schema startup regression scenario."""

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


OUTPUT_LIMIT = 1024 * 1024


class ScenarioError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ScenarioError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_bound_file(repo, item):
    data = (repo / item["path"]).read_bytes()
    require(len(data) == item["bytes"], "bound input length mismatch")
    require(digest(data) == item["sha256"], "bound input digest mismatch")
    return data


def profile(root, name, content):
    owned = root / name
    paths = {key: owned / key for key in ("home", "workspace", "config", "data", "cache", "state", "runtime", "tmp")}
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    paths["runtime"].chmod(0o700)
    (paths["config"] / "config.json").write_text("{}", encoding="utf-8")
    (paths["data"] / "opencode.db").write_bytes(content)
    return owned, paths


def drain(stream, result):
    total = 0
    kept = bytearray()
    hasher = hashlib.sha256()
    while True:
        chunk = stream.read(65536)
        if not chunk:
            break
        total += len(chunk)
        hasher.update(chunk)
        retained = chunk[: max(0, OUTPUT_LIMIT - len(kept))]
        kept.extend(retained)
        with result["lock"]:
            result["live"].extend(retained)
    with result["lock"]:
        result.update({"total": total, "bytes": bytes(kept), "sha256": hasher.hexdigest()})


def launch(binary, entrypoint, port, owned, paths):
    env = os.environ.copy()
    env.update({
        "HOME": str(paths["home"]),
        "XDG_CONFIG_HOME": str(paths["config"]),
        "XDG_DATA_HOME": str(paths["data"]),
        "XDG_CACHE_HOME": str(paths["cache"]),
        "XDG_STATE_HOME": str(paths["state"]),
        "XDG_RUNTIME_DIR": str(paths["runtime"]),
        "TMPDIR": str(paths["tmp"]),
        "OPENCODE_TEST_ROOT": str(owned),
    })
    proc = subprocess.Popen(
        [str(binary), "--no-env-file", "run", str(entrypoint), str(port)],
        cwd=paths["workspace"], env=env, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
    )
    output = [{"live": bytearray(), "lock": threading.Lock()}, {"live": bytearray(), "lock": threading.Lock()}]
    threads = [
        threading.Thread(target=drain, args=(proc.stdout, output[0]), daemon=True),
        threading.Thread(target=drain, args=(proc.stderr, output[1]), daemon=True),
    ]
    for thread in threads:
        thread.start()
    return proc, output, threads


def output_receipt(output):
    return [
        {"stream": name, "bytes": item.get("total", 0), "sha256": item.get("sha256", digest(item.get("bytes", b"")))}
        for name, item in zip(("stdout", "stderr"), output)
    ]


def stop(proc, threads):
    if proc.poll() is None:
        proc.kill()
    if proc.stdin and not proc.stdin.closed:
        proc.stdin.close()
    proc.wait()
    for thread in threads:
        thread.join(timeout=2)


def finish(proc, threads, timeout):
    code = proc.wait(timeout=timeout)
    for thread in threads:
        thread.join(timeout=2)
    require(all(not thread.is_alive() for thread in threads), "output streams did not drain")
    require(proc.poll() == code, "process was not reaped")
    return code


def refused(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return False
    except OSError as error:
        return error.errno == errno.ECONNREFUSED


def wait_refused(port, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if refused(port):
            return True
        time.sleep(0.05)
    return False


def http_json(url, timeout=1):
    password = os.environ.get("OPENCODE_PASSWORD")
    require(bool(password), "synthetic auth credential missing")
    manager = urllib.request.HTTPPasswordMgrWithDefaultRealm()
    manager.add_password(None, url, "opencode", password)
    opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(manager))
    with opener.open(url, timeout=timeout) as response:
        return response.status, json.loads(response.read())


def ready_record(output):
    for item in output:
        with item["lock"]:
            current = bytes(item.get("live", b""))
        for line in current.decode("utf-8", "replace").splitlines():
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if isinstance(value, dict) and set(value) == {"url", "profile", "pid", "version"}:
                return value
    return None


def scope_pair(path, pid, cap):
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line]
    require(len(rows) == 2, "host scope event count mismatch")
    require([row.get("event") for row in rows] == ["before-app-disposal", "after-app-disposal"], "host scope event order mismatch")
    pattern = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$")
    parsed = []
    for row in rows:
        require(set(row) == {"event", "pid", "at"} and row["pid"] == pid, "host scope record mismatch")
        require(isinstance(row["at"], str) and pattern.fullmatch(row["at"]), "host scope timestamp mismatch")
        parsed.append(datetime.fromisoformat(row["at"].replace("Z", "+00:00")))
    require(parsed[1] >= parsed[0], "host scope timestamps are out of order")
    require((parsed[1] - parsed[0]).total_seconds() <= cap, "host scope disposal exceeded cap")
    return raw


def run(args, receipt):
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    repo = binding_path.parents[3]
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    binary = Path(args.binary).resolve()
    entrypoint = Path(args.server_entrypoint).resolve()
    binary_data = binary.read_bytes()
    require(len(binary_data) == binding["binary"]["bytes"] and digest(binary_data) == binding["binary"]["sha256"], "binary binding mismatch")
    entry_data = entrypoint.read_bytes()
    require(len(entry_data) == binding["entrypoint"]["bytes"] and digest(entry_data) == binding["entrypoint"]["sha256"], "entrypoint binding mismatch")
    version = subprocess.run([str(binary), "--version"], capture_output=True, timeout=5, check=False)
    require(version.returncode == 0 and version.stdout == (binding["bunVersion"] + "\n").encode() and version.stderr == b"", "binary version response mismatch")
    master = read_bound_file(repo, binding["master"])
    master_hash = digest(master)
    port = binding["port"]

    control_root, control_paths = profile(root, "control", master)
    control, control_output, control_threads = launch(binary, entrypoint, port, control_root, control_paths)
    receipt["control"] = {"pid": control.pid, "ready": False, "status": None, "sessionStatus": None}
    receipt["cleanup"] = {"pid": control.pid}
    try:
        deadline = time.monotonic() + binding["readyCapSeconds"]
        ready = None
        while time.monotonic() < deadline and control.poll() is None:
            ready = ready_record(control_output)
            if ready:
                break
            time.sleep(0.05)
        require(ready is not None, "positive control did not emit ready record")
        receipt["control"]["ready"] = True
        require(ready["profile"] == binding["runtimeProfile"] and ready["version"] == binding["applicationVersion"] and ready["pid"] == control.pid, "ready record mismatch")
        require(urllib.parse.urlparse(ready["url"]).hostname == "127.0.0.1" and urllib.parse.urlparse(ready["url"]).port == port, "ready URL mismatch")
        status, info = http_json(ready["url"] + "/api/info")
        receipt["control"]["status"] = status
        require(status == 200 and info.get("version") == binding["applicationVersion"] and info.get("pid") == control.pid, "public info response mismatch")
        status, session = http_json(ready["url"] + "/api/session/" + binding["seededSession"]["id"])
        receipt["control"]["sessionStatus"] = status
        session = session.get("data", {})
        require(status == 200 and session.get("id") == binding["seededSession"]["id"] and session.get("title") == binding["seededSession"]["title"], "seeded session response mismatch")
        control.stdin.close()
        code = finish(control, control_threads, binding["disposalCapSeconds"])
        require(code == 0, "positive control exit mismatch")
        require(wait_refused(port, 2), "positive control listener remained open")
        scope = scope_pair(control_root / "host-scope.jsonl", control.pid, binding["disposalCapSeconds"])
        (root / "host-scope.jsonl").write_bytes(scope)
        receipt["control"].update({"exit": 0, "reaped": True, "refused": True, "outputs": output_receipt(control_output)})
        receipt["cleanup"].update({"pid": control.pid, "hostScopeCopied": True})
    except Exception:
        stop(control, control_threads)
        receipt["control"].update({"exit": control.returncode, "reaped": control.poll() is not None, "outputs": output_receipt(control_output)})
        raise

    cases = []
    receipt["cases"] = cases
    for case in binding["negativeCases"]:
        case_result = {"id": case["id"], "pid": None, "exit": None, "reaped": False, "refused": False, "ready": False, "diagnostic": {"expected": case["diagnostic"], "stream": None}, "outputs": []}
        cases.append(case_result)
        compressed = read_bound_file(repo, case["gzip"])
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as fixture:
            raw = fixture.read(case["rawBytes"] + 1)
        require(len(raw) == case["rawBytes"] and digest(raw) == case["rawSHA256"], "negative fixture raw binding mismatch: " + case["id"])
        owned, paths = profile(root, case["id"], raw)
        proc, output, threads = launch(binary, entrypoint, port, owned, paths)
        case_result["pid"] = proc.pid
        try:
            try:
                code = finish(proc, threads, binding["negativeCapSeconds"])
                case_result["completion"] = "natural"
            except subprocess.TimeoutExpired:
                case_result["completion"] = "timeout"
                case_result["fallback"] = "forced-kill"
                stop(proc, threads)
                code = proc.returncode
            case_result["exit"] = code
            case_result["reaped"] = proc.poll() is not None
            case_result["outputs"] = output_receipt(output)
            ready = ready_record(output)
            case_result["ready"] = ready is not None
            text = [item.get("bytes", b"").decode("utf-8", "replace") for item in output]
            stream_index = next((index for index, value in enumerate(text) if case["diagnostic"] in value), None)
            case_result["diagnostic"]["stream"] = ("stdout", "stderr")[stream_index] if stream_index is not None else None
            case_result["refused"] = wait_refused(port, 2)
            case_result["passed"] = code == case["exitCode"] and case_result["completion"] == "natural" and case_result["reaped"] and not case_result["ready"] and case_result["diagnostic"]["stream"] is not None and case_result["refused"]
            if not case_result["passed"]:
                receipt["status"] = "failed"
                receipt.setdefault("failures", []).append("negative case failed: " + case["id"])
        except Exception:
            if proc.poll() is None:
                stop(proc, threads)
            case_result.update({"exit": proc.returncode, "reaped": proc.poll() is not None, "outputs": output_receipt(output), "completion": "error"})
            raise

    require(digest(read_bound_file(repo, binding["master"])) == master_hash, "master fixture changed")
    receipt["reusedEvidence"] = {"qualifiedJSON": binding["qualifiedJSON"], "formatReference": binding["formatReference"], "status": "reused; not executed"}
    return all(item.get("passed") for item in cases)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    args = parser.parse_args()
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    receipt = {"status": "running", "cleanup": {"pid": None}, "started": time.monotonic()}
    try:
        passed = run(args, receipt)
        receipt.update({"ok": passed, "status": "passed" if passed else "failed"})
    except Exception as error:
        receipt.update({"ok": False, "status": "failed", "failure": str(error)[:240]})
    receipt["elapsedSeconds"] = time.monotonic() - receipt.pop("started")
    (root / "result.json").write_text(json.dumps(receipt, separators=(",", ":")), encoding="utf-8")
    return 0 if receipt["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
