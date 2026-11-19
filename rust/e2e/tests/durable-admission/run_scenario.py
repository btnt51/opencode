#!/usr/bin/env python3
"""Bounded durable-admission public behavior scenario."""

import argparse
import base64
import datetime
import errno
import hashlib
import http.client
import json
import os
import queue
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit


OUTER_CAP = 110
READY_CAP = 30
DISPOSAL_CAP = 10
VERSION = "2.0.16"
PROFILE = "server-process-bun-persist"


class ScenarioError(Exception):
    def __init__(self, phase, message):
        super().__init__(message)
        self.phase = phase


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_line(pipe, limit=65536):
    line = pipe.readline(limit + 1)
    if len(line) > limit:
        raise ScenarioError("output", "application output line exceeded limit")
    return line


def drain_stderr(pipe, state):
    total = 0
    digest = hashlib.sha256()
    while True:
        part = pipe.read(8192)
        if not part:
            break
        total += len(part)
        digest.update(part)
    state.update({"bytes": total, "sha256": digest.hexdigest()})


def drain_matching_stdout(pipe, queue_out, marker, done):
    while True:
        line = pipe.readline(65537)
        if not line:
            try:
                queue_out.put_nowait(None)
            except queue.Full:
                pass
            done.set()
            return
        if len(line) > 65536 or not line.endswith(b"\n"):
            while line and not line.endswith(b"\n"):
                line = pipe.readline(65537)
            continue
        try:
            value = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        matches = isinstance(value, dict) and (value.get(marker[0]) == marker[1] or marker[0] == "probe" and value.get("profile") == PROFILE)
        if matches:
            try:
                queue_out.put_nowait(value)
            except queue.Full:
                try:
                    queue_out.get_nowait()
                except queue.Empty:
                    pass
                queue_out.put_nowait({"_duplicate": True})


def readiness(line, pid):
    try:
        value = json.loads(line)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or value.get("profile") != PROFILE:
        return None
    if set(value) != {"url", "profile", "pid", "version"}:
        raise ScenarioError("ready", "readiness record fields did not match")
    if value.get("pid") != pid or isinstance(value.get("pid"), bool) or value.get("version") != VERSION:
        raise ScenarioError("ready", "readiness identity did not match")
    parsed = urlsplit(value.get("url", ""))
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ScenarioError("ready", "readiness URL was invalid")
    return parsed


def request(base, auth, method, path, body=None, timeout=10):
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
    if len(raw) > 1_000_000:
        raise ScenarioError("http", "HTTP response exceeded limit")
    try:
        return status, json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        return status, None


def iso_z(value):
    return isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z", value) is not None


def unix_ms(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def verify_scope(path, pid, start, stop):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        records = [json.loads(line) for line in lines]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ScenarioError("scope", "scope receipt was unavailable or invalid")
    expected = ["before-app-disposal", "after-app-disposal"]
    if len(records) != 2:
        raise ScenarioError("scope", "scope receipt did not contain exactly two records")
    for record, event in zip(records, expected):
        if not isinstance(record, dict) or set(record) != {"event", "pid", "at"} or record.get("event") != event or record.get("pid") != pid or not iso_z(record.get("at")):
            raise ScenarioError("scope", "scope receipt did not match the public contract")
    moments = [datetime.datetime.fromisoformat(record["at"].replace("Z", "+00:00")).timestamp() for record in records]
    if moments[1] < moments[0] or moments[1] - moments[0] > DISPOSAL_CAP or moments[0] < start - 1 or moments[1] > stop + 1:
        raise ScenarioError("scope", "scope receipt timestamps exceeded the disposal interval")
    return records


def row_and_event(database, inbox_id, session_id):
    connection = sqlite3.connect("file:" + str(database.resolve()) + "?mode=ro", uri=True, timeout=2)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT id,session_id,type,delivery,payload,enqueued_seq,time_created FROM session_inbox WHERE id=? AND session_id=?",
            (inbox_id, session_id),
        ).fetchall()
        events = connection.execute(
            "SELECT id,aggregate_id,seq,type,data,created FROM event WHERE aggregate_id=? AND type='session.inbox.enqueued.1' AND json_extract(data,'$.inboxID')=?",
            (session_id, inbox_id),
        ).fetchall()
        return [dict(row) for row in rows], [dict(row) for row in events]
    finally:
        connection.close()


def payload_matches(raw, text, metadata=None):
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return False
    expected = {"text": text}
    if metadata is not None:
        expected["metadata"] = metadata
    return value == expected


def verify_snapshot(database, inbox_id, session_id, text, metadata=None):
    rows, events = row_and_event(database, inbox_id, session_id)
    if len(rows) != 1 or len(events) != 1:
        raise ScenarioError("durability", "expected exactly one committed inbox row and enqueue event")
    row, event = rows[0], events[0]
    if row["id"] != inbox_id or row["session_id"] != session_id or row["type"] != "user" or row["delivery"] != "steer" or not payload_matches(row["payload"], text, metadata):
        raise ScenarioError("durability", "committed inbox row did not match the public contract")
    try:
        data = json.loads(event["data"])
    except (TypeError, json.JSONDecodeError):
        raise ScenarioError("durability", "enqueue event data was invalid")
    item = {"type": "user", "delivery": "steer", "payload": {"text": text}}
    if metadata is not None:
        item["payload"]["metadata"] = metadata
    if event["aggregate_id"] != session_id or event["type"] != "session.inbox.enqueued.1" or data != {"inboxID": inbox_id, "sessionID": session_id, "item": item}:
        raise ScenarioError("durability", "enqueue event JSON did not match the public contract")
    if event["seq"] != row["enqueued_seq"] or event["created"] != row["time_created"]:
        raise ScenarioError("durability", "committed row and event sequence or timestamp differed")
    return {"inbox": [row], "events": [event]}


def run_host(args, binding, root, outer_deadline):
    result = {"status": "failed", "requests": [], "cleanup": {"pid": None, "exitCode": None, "reaped": False, "listenerRefused": False}, "failure": None}
    child = None
    stderr_state = {}
    stderr_thread = None
    started = time.time()
    phase = "launch"
    try:
        password = os.environ.get("OPENCODE_PASSWORD")
        if not password:
            raise ScenarioError("launch", "synthetic OPENCODE_PASSWORD was not supplied")
        env = os.environ.copy()
        env["OPENCODE_TEST_ROOT"] = str(root)
        child = subprocess.Popen([str(args.binary), "--no-env-file", "run", str(args.server_entrypoint)], cwd=root / "workspace", env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        result["cleanup"]["pid"] = child.pid
        stdout_queue = queue.Queue(maxsize=2)
        stdout_done = threading.Event()
        stdout_thread = threading.Thread(target=drain_matching_stdout, args=(child.stdout, stdout_queue, ("profile", PROFILE), stdout_done), daemon=True)
        stdout_thread.start()
        stderr_thread = threading.Thread(target=drain_stderr, args=(child.stderr, stderr_state), daemon=True)
        stderr_thread.start()
        phase = "ready"
        deadline = min(outer_deadline, time.monotonic() + READY_CAP)
        base = None
        readiness_raw = None
        try:
            ready_record = stdout_queue.get(timeout=max(0.1, deadline - time.monotonic()))
        except queue.Empty:
            ready_record = None
        if ready_record is None:
            raise ScenarioError("ready", "application readiness timed out or process ended")
        if ready_record.get("_duplicate"):
            raise ScenarioError("ready", "application emitted repeated readiness records")
        readiness_raw = json.dumps(ready_record, separators=(",", ":")).encode("utf-8")
        base = readiness(readiness_raw, child.pid)
        if base is None:
            raise ScenarioError("ready", "application readiness timed out")
        password_auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")
        phase = "readiness"
        info_status, info = request(base, password_auth, "GET", "/api/info", timeout=2)
        if info_status != 200 or not isinstance(info, dict) or info.get("pid") != child.pid or info.get("version") != VERSION:
            raise ScenarioError("readiness", "authorized API identity did not match the application")
        result["info"] = {"status": info_status, "pid": info["pid"], "version": info["version"]}
        workspace = str((root / "workspace").resolve())
        phase = "create"
        submitted = time.time()
        status, created = request(base, password_auth, "POST", "/api/session", {"location": {"directory": workspace}, "title": binding["sessionTitle"]})
        completed = time.time()
        result["requests"].append({"name": "create", "status": status, "submittedAt": submitted, "completedAt": completed})
        data = created.get("data") if isinstance(created, dict) else None
        session_id = data.get("id") if isinstance(data, dict) else None
        if status != 200 or not isinstance(session_id, str) or not session_id:
            raise ScenarioError("create", "session creation did not return data.id")
        result["sessionID"] = session_id
        prompt = binding["prompt"]
        phase = "prompt"
        submitted = time.time()
        status, response = request(base, password_auth, "POST", "/api/session/" + session_id + "/prompt", prompt)
        completed = time.time()
        result["requests"].append({"name": "prompt", "status": status, "submittedAt": submitted, "completedAt": completed})
        item = response.get("data") if isinstance(response, dict) else None
        expected_payload = {"text": prompt["text"], "metadata": prompt["metadata"]}
        if status != 200 or not isinstance(item, dict) or item != {"id": prompt["id"], "sessionID": session_id, "time": {"created": item.get("time", {}).get("created") if isinstance(item.get("time"), dict) else None}, "type": "user", "delivery": "steer", "payload": expected_payload} or isinstance(item["time"]["created"], bool) or not isinstance(item["time"]["created"], (int, float)):
            raise ScenarioError("prompt", "prompt response did not match the public contract")
        phase = "inbox"
        inbox_status, inbox = request(base, password_auth, "GET", "/api/session/" + session_id + "/inbox")
        if inbox_status != 200 or not isinstance(inbox, dict) or inbox.get("data") != [item]:
            raise ScenarioError("inbox", "inbox did not contain exactly the admitted item")
        phase = "export"
        export_status, export = request(base, password_auth, "GET", "/api/experimental/session/" + session_id + "/export")
        export_data = export.get("data") if isinstance(export, dict) else None
        if export_status != 200 or not isinstance(export_data, dict) or export_data.get("messages") != []:
            raise ScenarioError("export", "export contained visible messages before delivery")
        phase = "durability"
        snapshot = verify_snapshot(root / "data" / "opencode.db", prompt["id"], session_id, prompt["text"], prompt["metadata"])
        if item["time"]["created"] != snapshot["inbox"][0]["time_created"] or item["time"]["created"] != snapshot["events"][0]["created"]:
            raise ScenarioError("durability", "HTTP item, inbox row, and enqueue event timestamps differed")
        result["item"] = item
        result["snapshot"] = snapshot
        result["inbox"] = {"status": inbox_status, "data": inbox["data"]}
        result["export"] = {"status": export_status, "data": export_data}
        result["readiness"] = {"bytes": len(readiness_raw), "sha256": hashlib.sha256(readiness_raw).hexdigest()}
        phase = "dispose"
        if child.stdin:
            child.stdin.close()
        try:
            result["cleanup"]["exitCode"] = child.wait(timeout=min(DISPOSAL_CAP, max(0.1, outer_deadline - time.monotonic())))
            result["cleanup"]["reaped"] = True
        except subprocess.TimeoutExpired:
            raise ScenarioError("dispose", "application did not exit within disposal cap")
        if result["cleanup"]["exitCode"] != 0:
            raise ScenarioError("dispose", "application exited unsuccessfully")
        stdout_thread.join(timeout=1)
        if not stdout_done.is_set():
            raise ScenarioError("dispose", "application stdout did not reach EOF")
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=1)
            probe.close()
            raise ScenarioError("dispose", "application listener remained available after disposal")
        except OSError as error:
            if getattr(error, "errno", None) != errno.ECONNREFUSED:
                raise ScenarioError("dispose", "application listener disposition was not connection refused")
            result["cleanup"]["listenerRefused"] = True
        phase = "scope"
        result["scope"] = verify_scope(root / "host-scope.jsonl", child.pid, started, time.time())
        result["status"] = "passed"
    except ScenarioError as error:
        result["failure"] = {"phase": error.phase, "message": str(error)}
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, sqlite3.Error):
        result["failure"] = {"phase": phase, "message": "public scenario operation failed"}
    finally:
        if child is not None:
            if child.stdin and not child.stdin.closed:
                child.stdin.close()
            if child.poll() is None:
                child.kill()
                try:
                    child.wait(timeout=DISPOSAL_CAP)
                except subprocess.TimeoutExpired:
                    pass
            if child.poll() is not None:
                result["cleanup"]["exitCode"] = child.returncode
                result["cleanup"]["reaped"] = True
            child.stdout.close()
            child.stderr.close()
        if stderr_thread:
            stderr_thread.join(timeout=1)
        if "stdout_thread" in locals():
            stdout_thread.join(timeout=1)
        result["diagnostics"] = {"stderr": stderr_state}
    return result


def run_core(args, binding, root, outer_deadline):
    result = {"status": "failed", "cleanup": {"pid": None, "exitCode": None, "reaped": False}, "failure": None}
    child = None
    stderr_state = {}
    stderr_thread = None
    started = time.time()
    phase = "launch"
    try:
        env = os.environ.copy()
        env["OPENCODE_TEST_ROOT"] = str(root)
        child = subprocess.Popen([str(args.binary), "--no-env-file", "run", str(args.server_entrypoint), "observe-wake"], cwd=root / "workspace", env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        result["cleanup"]["pid"] = child.pid
        stdout_queue = queue.Queue(maxsize=2)
        stdout_done = threading.Event()
        stdout_thread = threading.Thread(target=drain_matching_stdout, args=(child.stdout, stdout_queue, ("probe", "wake-observer"), stdout_done), daemon=True)
        stdout_thread.start()
        stderr_thread = threading.Thread(target=drain_stderr, args=(child.stderr, stderr_state), daemon=True)
        stderr_thread.start()
        phase = "observe"
        deadline = min(outer_deadline, time.monotonic() + binding["coreCapSeconds"])
        try:
            record = stdout_queue.get(timeout=max(0.1, deadline - time.monotonic()))
        except queue.Empty:
            record = None
        if record is None:
            raise ScenarioError("observe", "expected one public observer record before the deadline")
        if record.get("_duplicate"):
            raise ScenarioError("observe", "multiple observer records were emitted")
        if record.get("pid") != child.pid or record.get("sessionID") != binding["coreSessionID"]:
            raise ScenarioError("observe", "observer identity did not match")
        admissions = record.get("admissions")
        expected_inputs = binding["coreAdmissions"]
        if not isinstance(admissions, list) or len(admissions) != len(expected_inputs):
            raise ScenarioError("admissions", "observer admission count did not match")
        committed_by_id = {}
        for actual, expected in zip(admissions, expected_inputs):
            inbox_id = expected["id"]
            text = expected["text"]
            expected_keys = {"id", "sessionID", "type", "delivery", "submittedAt", "returnedAt", "wakeCount", "committed"}
            if not isinstance(actual, dict) or set(actual) != expected_keys or actual.get("id") != inbox_id or actual.get("sessionID") != binding["coreSessionID"] or actual.get("type") != "user" or actual.get("delivery") != "steer" or actual.get("wakeCount") != expected["wakeCount"] or not unix_ms(actual.get("submittedAt")) or not unix_ms(actual.get("returnedAt")) or actual["submittedAt"] > actual["returnedAt"]:
                raise ScenarioError("admissions", "observer admission record did not match the public contract")
            snapshot = verify_snapshot(root / "data" / "admission-core.db", inbox_id, binding["coreSessionID"], text)
            if not isinstance(actual.get("committed"), dict) or actual["committed"] != snapshot:
                raise ScenarioError("admissions", "admission committed snapshot did not match the database")
            committed_by_id[inbox_id] = snapshot
        wakes = record.get("wakes")
        if not isinstance(wakes, list) or len(wakes) != 2:
            raise ScenarioError("wakes", "observer did not report exactly two wakes")
        expected_wake_ids = [binding["coreAdmissions"][0]["id"], binding["coreAdmissions"][1]["id"]]
        for wake, expected_id in zip(wakes, expected_wake_ids):
            if not isinstance(wake, dict) or set(wake) != {"id", "sessionID", "at", "committed"} or wake.get("id") != expected_id or wake.get("sessionID") != binding["coreSessionID"] or not unix_ms(wake.get("at")) or wake.get("committed") != committed_by_id[expected_id]:
                raise ScenarioError("wakes", "wake record did not match its committed admission")
            admission = next(item for item in admissions if item["id"] == expected_id)
            if not (admission["submittedAt"] <= wake["at"] <= admission["returnedAt"]):
                raise ScenarioError("wakes", "wake timestamp was outside its admission interval")
        if admissions[2].get("wakeCount") != 2 or record.get("resumeCalls") != 0:
            raise ScenarioError("admissions", "no-wake admission changed wake count or resume calls")
        result["observer"] = record
        phase = "dispose"
        if child.stdin:
            child.stdin.close()
        try:
            result["cleanup"]["exitCode"] = child.wait(timeout=min(DISPOSAL_CAP, max(0.1, outer_deadline - time.monotonic())))
            result["cleanup"]["reaped"] = True
        except subprocess.TimeoutExpired:
            raise ScenarioError("dispose", "observer did not exit within disposal cap")
        if result["cleanup"]["exitCode"] != 0:
            raise ScenarioError("dispose", "observer exited unsuccessfully")
        stdout_thread.join(timeout=1)
        if not stdout_done.is_set():
            raise ScenarioError("dispose", "observer stdout did not reach EOF")
        extra = stdout_queue.get_nowait() if not stdout_queue.empty() else None
        if extra is not None:
            raise ScenarioError("observe", "multiple observer records were emitted")
        phase = "scope"
        result["scope"] = verify_scope(root / "core-scope.jsonl", child.pid, started, time.time())
        result["status"] = "passed"
    except ScenarioError as error:
        result["failure"] = {"phase": error.phase, "message": str(error)}
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        result["failure"] = {"phase": phase, "message": "public scenario operation failed"}
    finally:
        if child is not None:
            if child.stdin and not child.stdin.closed:
                child.stdin.close()
            if child.poll() is None:
                child.kill()
                try:
                    child.wait(timeout=DISPOSAL_CAP)
                except subprocess.TimeoutExpired:
                    pass
            if child.poll() is not None:
                result["cleanup"]["exitCode"] = child.returncode
                result["cleanup"]["reaped"] = True
            child.stdout.close()
            child.stderr.close()
        if stderr_thread:
            stderr_thread.join(timeout=1)
        if "stdout_thread" in locals():
            stdout_thread.join(timeout=1)
        result["diagnostics"] = {"stderr": stderr_state}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    args = parser.parse_args()
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    (root / "workspace").mkdir(exist_ok=True)
    (root / "data").mkdir(exist_ok=True)
    try:
        binding_path = Path(args.binding).resolve()
        binding = json.loads(binding_path.read_text(encoding="utf-8"))
        binary = Path(args.binary).resolve()
        entrypoint = Path(args.server_entrypoint).resolve()
        if binding.get("version") != 1 or binding.get("runtimeProfile") != PROFILE or binding.get("applicationVersion") != VERSION:
            raise ScenarioError("binding", "approved runtime binding did not match")
        if binary != (binding_path.parents[3] / binding["binary"]["path"]).resolve() or not binary.is_file():
            raise ScenarioError("binding", "binary path did not match the approved binding")
        digest = hashlib.sha256(binary.read_bytes()).hexdigest()
        if digest != binding["binary"]["sha256"] or binary.stat().st_size != binding["binary"]["bytes"]:
            raise ScenarioError("binding", "binary digest did not match the approved binding")
        if not entrypoint.is_file() or hashlib.sha256(entrypoint.read_bytes()).hexdigest() != binding["entrypoint"]["sha256"] or entrypoint.stat().st_size != binding["entrypoint"]["bytes"]:
            raise ScenarioError("binding", "copied entrypoint did not match the approved binding")
    except ScenarioError as error:
        atomic_json(root / "result.json", {"status": "failed", "http": {"status": "failed", "failure": {"phase": error.phase, "message": str(error)}}, "cleanup": {"pid": None}})
        raise
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        atomic_json(root / "result.json", {"status": "failed", "http": {"status": "failed", "failure": {"phase": "binding", "message": "approved binding inputs were unavailable or invalid"}}, "cleanup": {"pid": None}})
        raise ScenarioError("binding", "approved binding inputs were unavailable or invalid")
    started = time.monotonic()
    outer_deadline = started + min(OUTER_CAP, binding["outerCapSeconds"])
    combined = {"status": "failed", "http": None, "observer": None, "cleanup": {"pid": None}}
    combined["http"] = run_host(args, binding, root, outer_deadline)
    combined["cleanup"]["pid"] = combined["http"]["cleanup"]["pid"]
    atomic_json(root / "result.json", combined)
    if combined["http"]["status"] != "passed":
        print(json.dumps({"status": "failed", "result": str(root / "result.json")}, separators=(",", ":")))
        return 1
    combined["observer"] = run_core(args, binding, root, outer_deadline)
    combined["status"] = "passed" if combined["observer"]["status"] == "passed" else "failed"
    atomic_json(root / "result.json", combined)
    print(json.dumps({"status": combined["status"], "result": str(root / "result.json")}, separators=(",", ":")))
    return 0 if combined["status"] == "passed" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ScenarioError as error:
        print(json.dumps({"status": "failed", "phase": error.phase, "message": str(error)}, separators=(",", ":")))
        sys.exit(1)
