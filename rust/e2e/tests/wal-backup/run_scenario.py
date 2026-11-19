#!/usr/bin/env python3
"""Public WAL-consistent SQLite backup scenario."""

import argparse
import base64
import datetime
import errno
import hashlib
import http.client
import importlib.util
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def file_record(path):
    return {"bytes": Path(path).stat().st_size, "sha256": digest(path)}


def public_request(base, auth, method, path, body, timeout):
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
    parsed = None
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        pass
    return status, parsed, raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    args = parser.parse_args()

    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    env_test_root = os.environ.get("OPENCODE_TEST_ROOT")
    (root / "workspace").mkdir(parents=True, exist_ok=True)
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    source = data_dir / "opencode.db"
    master = (binding_path.parents[3] / binding["master"]["path"]).resolve()
    destination = Path(binding["retainedBackup"]).resolve()

    result = {
        "status": "failed",
        "task": binding.get("task"),
        "baseline": binding.get("baseline"),
        "sessionID": None,
        "titles": binding.get("titles"),
        "observations": {"operations": [], "rows": {}},
        "cleanup": {"pid": None, "exitCode": None, "reaped": False, "listenerRefused": False},
    }
    child = None
    writer = None
    old_reader = None
    backup_reader = None
    backup_writer = None
    negative_reader = None
    standalone_created = False
    temp_backup = root / "verified-backup.tmp"
    phase = "binding"
    try:
        if not env_test_root or Path(env_test_root).resolve() != root:
            raise RuntimeError("OPENCODE_TEST_ROOT did not match the owned root")
        if binding.get("version") != 1 or binding.get("applicationVersion") != "2.0.16":
            raise RuntimeError("binding version mismatch")
        if digest(master) != binding["master"]["sha256"] or master.stat().st_size != binding["master"]["bytes"]:
            raise RuntimeError("master digest or size mismatch")
        result["observations"]["masterBefore"] = file_record(master)
        if source.exists():
            raise RuntimeError("owned source database already exists")
        shutil.copyfile(master, source)
        if digest(source) != binding["master"]["sha256"] or source.stat().st_size != binding["master"]["bytes"]:
            raise RuntimeError("owned source copy differs from bound master")

        helper_path = Path(__file__).resolve().parents[1] / "sse-live" / "run_scenario.py"
        helper_ref = binding["publicTestHelper"]
        if digest(helper_path) != helper_ref["sha256"] or helper_path.stat().st_size != helper_ref["bytes"]:
            raise RuntimeError("approved public helper digest or size mismatch")
        spec = importlib.util.spec_from_file_location("approved_public_http_helper", helper_path)
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)

        binary = Path(args.binary).resolve()
        expected_binary = (binding_path.parents[3] / binding["binary"]["path"]).resolve()
        if binary != expected_binary or digest(binary) != binding["binary"]["sha256"] or binary.stat().st_size != binding["binary"]["bytes"]:
            raise RuntimeError("approved binary path, digest, or size mismatch")
        entrypoint = Path(args.server_entrypoint).resolve()
        if digest(entrypoint) != binding["entrypoint"]["sha256"] or entrypoint.stat().st_size != binding["entrypoint"]["bytes"]:
            raise RuntimeError("approved server entrypoint digest or size mismatch")

        phase = "launch"
        env = os.environ.copy()
        password = env.get("OPENCODE_PASSWORD")
        if not password:
            raise RuntimeError("synthetic password was not supplied")
        child = subprocess.Popen(
            [str(binary), "--no-env-file", "run", str(entrypoint)],
            cwd=root / "workspace", env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
        )
        result["cleanup"]["pid"] = child.pid
        stdout_queue = helper.queue.Queue(maxsize=1)
        stdout_stats = helper.pipe_stats()
        stderr_stats = helper.pipe_stats()
        pipe_lock = helper.threading.Lock()
        stdout_thread = helper.threading.Thread(target=helper.drain_pipe, args=(child.stdout, stdout_stats, pipe_lock, stdout_queue, binding["runtimeProfile"], child.pid), daemon=True)
        stderr_thread = helper.threading.Thread(target=helper.drain_pipe, args=(child.stderr, stderr_stats, pipe_lock, None, binding["runtimeProfile"], child.pid), daemon=True)
        stdout_thread.start()
        stderr_thread.start()
        state, ready = stdout_queue.get(timeout=binding["readyCapSeconds"])
        if state != "ready":
            raise RuntimeError("host did not provide a valid readiness record")
        from urllib.parse import urlsplit
        base = urlsplit(ready["url"])
        if ready.get("profile") != binding["runtimeProfile"] or ready.get("pid") != child.pid or ready.get("version") != binding["applicationVersion"]:
            raise RuntimeError("readiness record did not match the bound host")
        auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")
        deadline = time.monotonic() + binding["outerCapSeconds"]
        ready_deadline = time.monotonic() + binding["readyCapSeconds"]
        while True:
            submitted = time.time()
            status, info, raw = public_request(base, auth, "GET", "/api/info", None, min(2, max(0.1, deadline - time.monotonic())))
            result["observations"]["operations"].append({"name": "readiness-info", "status": status, "responseBytes": len(raw), "responseSha256": hashlib.sha256(raw).hexdigest(), "submittedAt": submitted, "completedAt": time.time()})
            if status == 200 and isinstance(info, dict) and info.get("pid") == child.pid and info.get("version") == binding["applicationVersion"]:
                break
            if time.monotonic() >= ready_deadline:
                raise RuntimeError("authenticated API readiness timed out")
            time.sleep(0.1)

        phase = "create"
        workspace = str((root / "workspace").resolve())
        submitted = time.time()
        status, body, raw = public_request(base, auth, "POST", "/api/session", {"location": {"directory": workspace}, "title": binding["titles"]["initial"]}, min(10, max(0.1, deadline - time.monotonic())))
        completed = time.time()
        result["observations"]["operations"].append({"name": "create", "status": status, "responseBytes": len(raw), "responseSha256": hashlib.sha256(raw).hexdigest(), "submittedAt": submitted, "completedAt": completed})
        session_data = body.get("data") if isinstance(body, dict) else None
        session_id = session_data.get("id") if isinstance(session_data, dict) else None
        if status != 200 or not isinstance(session_id, str) or not session_id or session_data.get("title") != binding["titles"]["initial"]:
            raise RuntimeError("session creation response did not match contract")
        result["sessionID"] = session_id

        phase = "initial-get"
        session_path = "/api/session/" + quote(session_id, safe="")
        submitted = time.time()
        status, body, raw = public_request(base, auth, "GET", session_path, None, min(10, max(0.1, deadline - time.monotonic())))
        result["observations"]["operations"].append({"name": "initial-get", "status": status, "responseBytes": len(raw), "responseSha256": hashlib.sha256(raw).hexdigest(), "submittedAt": submitted, "completedAt": time.time()})
        api_row = body.get("data", {}) if isinstance(body, dict) else {}
        if status != 200 or api_row.get("id") != session_id or api_row.get("title") != binding["titles"]["initial"]:
            raise RuntimeError("initial GET did not match created session")
        result["observations"]["rows"]["initialGet"] = {"id": api_row["id"], "title": api_row["title"]}

        phase = "checkpoint"
        writer = sqlite3.connect(source, timeout=5)
        checkpoint = writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if checkpoint != (0, 0, 0):
            raise RuntimeError("WAL truncate checkpoint did not succeed")
        result["observations"]["checkpoint"] = list(checkpoint)
        writer.close()
        writer = None
        old_reader = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=5)
        old_reader.execute("BEGIN")
        initial_row = old_reader.execute("SELECT id, title FROM session_v2 WHERE id = ?", (session_id,)).fetchone()
        old_seed_row = old_reader.execute("SELECT id, title FROM session_v2 WHERE id = ?", (binding["seededSession"]["id"],)).fetchone()
        if initial_row != (session_id, binding["titles"]["initial"]) or old_seed_row != (binding["seededSession"]["id"], binding["seededSession"]["title"]):
            raise RuntimeError("initial SQLite snapshot rows did not match contract")
        seed_row = old_seed_row
        result["observations"]["rows"]["initialSnapshot"] = {"created": list(initial_row), "seeded": list(old_seed_row)}

        phase = "patch"
        submitted = time.time()
        status, _, raw = public_request(base, auth, "PATCH", session_path, {"title": binding["titles"]["final"]}, min(10, max(0.1, deadline - time.monotonic())))
        result["observations"]["operations"].append({"name": "patch", "status": status, "responseBytes": len(raw), "responseSha256": hashlib.sha256(raw).hexdigest(), "submittedAt": submitted, "completedAt": time.time()})
        if status != 204 or raw:
            raise RuntimeError("PATCH response did not have status 204 and an empty body")
        submitted = time.time()
        status, body, raw = public_request(base, auth, "GET", session_path, None, min(10, max(0.1, deadline - time.monotonic())))
        result["observations"]["operations"].append({"name": "final-get", "status": status, "responseBytes": len(raw), "responseSha256": hashlib.sha256(raw).hexdigest(), "submittedAt": submitted, "completedAt": time.time()})
        api_row = body.get("data", {}) if isinstance(body, dict) else {}
        if status != 200 or api_row.get("id") != session_id or api_row.get("title") != binding["titles"]["final"]:
            raise RuntimeError("HTTP GET did not return the final session")
        result["observations"]["rows"]["finalGet"] = {"id": api_row["id"], "title": api_row["title"]}
        if old_reader.execute("SELECT id, title FROM session_v2 WHERE id = ?", (session_id,)).fetchone() != initial_row:
            raise RuntimeError("older read transaction did not preserve the initial row")
        if old_reader.execute("SELECT id, title FROM session_v2 WHERE id = ?", (binding["seededSession"]["id"],)).fetchone() != old_seed_row:
            raise RuntimeError("older read transaction changed seeded session row")
        wal = Path(str(source) + "-wal")
        if not wal.is_file() or wal.stat().st_size == 0:
            raise RuntimeError("source WAL was not present and nonempty after update")
        result["observations"]["sourceAfterPatch"] = {"main": file_record(source), "wal": file_record(wal), "walPresent": True}

        phase = "stop"
        before_disposal = time.time()
        child.stdin.close()
        child.stdin = None
        result["cleanup"]["exitCode"] = child.wait(timeout=binding["disposalCapSeconds"])
        result["cleanup"]["reaped"] = True
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as error:
            result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
        if result["cleanup"]["exitCode"] != 0 or not result["cleanup"]["listenerRefused"]:
            raise RuntimeError("host did not stop cleanly or listener still accepted connections")
        after_disposal = time.time()
        if after_disposal < before_disposal or after_disposal - before_disposal > binding["disposalCapSeconds"]:
            raise RuntimeError("EOF-to-reap receipt interval exceeded the disposal cap")
        result["observations"]["hostDisposalReceipt"] = {
            "pid": child.pid,
            "hostname": base.hostname,
            "port": base.port,
            "beforeEOFAt": before_disposal,
            "afterReapAt": after_disposal,
        }
        scope_path = root / "host-scope.jsonl"
        marker_lines = scope_path.read_text(encoding="utf-8").splitlines()
        if len(marker_lines) != 2:
            raise RuntimeError("host scope marker file did not contain exactly two events")
        scope_markers = [json.loads(line) for line in marker_lines]
        if [item.get("event") for item in scope_markers] != ["before-app-disposal", "after-app-disposal"]:
            raise RuntimeError("host scope marker event order mismatch")
        scope_times = []
        for marker in scope_markers:
            if set(marker) != {"event", "pid", "at"} or type(marker.get("pid")) is not int or marker["pid"] != child.pid:
                raise RuntimeError("host scope marker shape or PID mismatch")
            if not isinstance(marker.get("at"), str) or not marker["at"].endswith("Z"):
                raise RuntimeError("host scope marker timestamp was not ISO8601 UTC")
            scope_times.append(datetime.datetime.fromisoformat(marker["at"].replace("Z", "+00:00")))
        scope_elapsed = (scope_times[1] - scope_times[0]).total_seconds()
        if scope_elapsed < 0 or scope_elapsed > binding["disposalCapSeconds"]:
            raise RuntimeError("host scope marker interval exceeded the disposal cap")
        result["observations"]["hostScope"] = {"markers": scope_markers, "elapsedSeconds": scope_elapsed}
        result["observations"]["stoppedAt"] = after_disposal
        if not wal.is_file() or wal.stat().st_size == 0:
            raise RuntimeError("source WAL was not present and nonempty after host stop")
        source_after_stop = {"main": file_record(source), "wal": file_record(wal) if wal.exists() else None}
        result["observations"]["sourceAfterStop"] = source_after_stop
        result["observations"]["backupStartedAt"] = time.time()

        phase = "backup"
        if temp_backup.exists():
            raise RuntimeError("temporary backup already exists")
        backup_reader = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=5)
        backup_writer = sqlite3.connect(temp_backup)
        backup_reader.backup(backup_writer)
        backup_writer.close()
        backup_writer = None
        backup_reader.close()
        backup_reader = None
        verified = sqlite3.connect(f"file:{temp_backup}?mode=ro", uri=True)
        quick_check = verified.execute("PRAGMA quick_check").fetchone()
        final_row = verified.execute("SELECT id, title FROM session_v2 WHERE id = ?", (session_id,)).fetchone()
        backup_seed_row = verified.execute("SELECT id, title FROM session_v2 WHERE id = ?", (binding["seededSession"]["id"],)).fetchone()
        verified.close()
        if quick_check != ("ok",) or final_row != (session_id, binding["titles"]["final"]):
            raise RuntimeError("standalone backup verification failed")
        if backup_seed_row != (binding["seededSession"]["id"], binding["seededSession"]["title"]):
            raise RuntimeError("standalone backup changed seeded session row")
        result["observations"]["backupCompletedAt"] = time.time()
        if not wal.is_file() or wal.stat().st_size == 0:
            raise RuntimeError("source WAL was not present and nonempty after backup")
        source_after_backup = {"main": file_record(source), "wal": file_record(wal) if wal.exists() else None}
        if source_after_backup != source_after_stop:
            raise RuntimeError("source main or WAL changed during backup")

        phase = "negative-control"
        source_reader = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
        source_seed_row = source_reader.execute("SELECT id, title FROM session_v2 WHERE id = ?", (binding["seededSession"]["id"],)).fetchone()
        source_reader.close()
        if source_seed_row != (binding["seededSession"]["id"], binding["seededSession"]["title"]):
            raise RuntimeError("source changed seeded session row")
        result["observations"]["rows"]["sourceSeededAfterStop"] = list(source_seed_row)
        result["observations"]["rows"]["backupSeeded"] = list(backup_seed_row)
        negative = root / "main-only-negative.db"
        shutil.copyfile(source, negative)
        negative_reader = sqlite3.connect(f"file:{negative}?mode=ro&immutable=1", uri=True)
        negative_row = negative_reader.execute("SELECT id, title FROM session_v2 WHERE id = ?", (session_id,)).fetchone()
        negative_reader.close()
        negative_reader = None
        if negative_row != initial_row:
            raise RuntimeError("main-only immutable negative control did not show initial row")

        phase = "retain"
        old_reader.close()
        old_reader = None
        result["observations"]["sourceAfterReaderClose"] = {
            "walPresent": wal.exists(),
            "walBytes": wal.stat().st_size if wal.exists() else None,
        }
        if destination.exists():
            raise RuntimeError("retained destination already exists")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with temp_backup.open("rb") as source_file, destination.open("xb") as destination_file:
            standalone_created = True
            shutil.copyfileobj(source_file, destination_file)
            destination_file.flush()
            os.fsync(destination_file.fileno())
        if digest(destination) != digest(temp_backup) or destination.stat().st_size != temp_backup.stat().st_size:
            raise RuntimeError("retained artifact differs from verified backup")
        sidecars = [str(destination) + suffix for suffix in ("-wal", "-shm", "-journal")]
        if any(Path(item).exists() for item in sidecars):
            raise RuntimeError("retained destination has SQLite sidecars")
        result["observations"]["sourceAfterBackup"] = source_after_backup
        result["observations"]["negativeControl"] = {"row": list(negative_row)}
        result["observations"]["backup"] = {
            "path": str(destination), "bytes": destination.stat().st_size, "sha256": digest(destination),
            "sqliteVersion": sqlite3.sqlite_version, "applicationVersion": binding["applicationVersion"],
            "quickCheck": quick_check[0], "row": list(final_row),
            "sidecarsAbsent": True, "sourceIdentity": str(source), "destinationIdentity": str(destination),
        }
        result["observations"]["masterAfter"] = file_record(master)
        if result["observations"]["masterBefore"] != result["observations"]["masterAfter"]:
            raise RuntimeError("source master changed")
        result["status"] = "passed"
    except Exception as error:
        result["failure"] = {"phase": phase, "message": type(error).__name__}
    finally:
        for connection in (writer, old_reader, backup_reader, backup_writer, negative_reader):
            if connection is not None:
                try:
                    connection.close()
                except sqlite3.Error:
                    pass
        if child is not None:
            if child.stdin and not child.stdin.closed:
                try:
                    child.stdin.close()
                except OSError:
                    pass
            if child.poll() is None:
                child.kill()
                try:
                    child.wait(timeout=binding["disposalCapSeconds"])
                except subprocess.TimeoutExpired:
                    pass
            if child.poll() is not None:
                result["cleanup"]["exitCode"] = child.returncode
                result["cleanup"]["reaped"] = True
        if temp_backup.exists():
            temp_backup.unlink()
        if standalone_created and result["status"] != "passed" and destination.exists():
            destination.unlink()
        (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
