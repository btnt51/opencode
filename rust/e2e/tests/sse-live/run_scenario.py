#!/usr/bin/env python3
"""Bounded public-HTTP SSE replay/live scenario runner."""

import argparse
import base64
import hashlib
import http.client
import json
import errno
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote


OUTER_CAP = 65
READY_CAP = 30
READ_CAP = 10
DISPOSAL_CAP = 10
VERSION = "opencode v2.0.16"
BUN_VERSION = "1.4.2"
PERSISTENT_PROFILE = "server-process-bun-persist"


class ScenarioError(Exception):
    def __init__(self, phase, message):
        super().__init__(message)
        self.phase = phase


class SSE:
    def __init__(self, connection, response, path, outer_deadline):
        self.connection = connection
        self.response = response
        self.path = path
        self.media_type = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
        self.raw = bytearray()
        self.frames = []
        self.deadline = min(time.monotonic() + READ_CAP, outer_deadline)
        self.pending = bytearray()
        self.last_received_at = None

    def next_frame(self):
        while True:
            end = self.pending.find(b"\n\n")
            if end >= 0:
                frame = bytes(self.pending[:end + 2])
                del self.pending[:end + 2]
                self.raw.extend(frame)
                if len(self.raw) > 2_000_000:
                    raise ScenarioError("stream", "capture byte limit exceeded")
                self.last_received_at = time.time()
                return frame
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise ScenarioError("stream", "SSE read deadline exceeded")
            self.connection.sock.settimeout(remaining)
            line = self.response.readline(65537)
            if not line:
                raise ScenarioError("stream", "SSE stream ended before assertion")
            if len(line) > 65536 or len(self.pending) + len(line) > 131072:
                raise ScenarioError("stream", "SSE frame size limit exceeded")
            self.pending.extend(line)

    def close(self):
        self.response.close()
        self.connection.close()


def parse_frame(frame):
    fields = {}
    for line in frame.decode("utf-8").split("\n"):
        if not line or line.startswith(":"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            value = ""
        elif value.startswith(" "):
            value = value[1:]
        fields.setdefault(key, []).append(value.rstrip("\r"))
    data = "\n".join(fields.get("data", []))
    payload = json.loads(data) if data else None
    return fields.get("event", [None])[0], fields.get("id", [None])[0], payload


def request(base, auth, method, path, body=None, timeout=READ_CAP, outer_deadline=None):
    if outer_deadline is not None:
        timeout = min(timeout, outer_deadline - time.monotonic())
    if timeout <= 0:
        raise ScenarioError("deadline", "outer deadline exceeded")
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


def open_sse(base, auth, path, outer_deadline):
    remaining = min(READ_CAP, outer_deadline - time.monotonic())
    if remaining <= 0:
        raise ScenarioError("deadline", "outer deadline exceeded")
    conn = http.client.HTTPConnection(base.hostname, base.port, timeout=remaining)
    conn.request("GET", path, headers={"Authorization": "Basic " + auth, "Accept": "text/event-stream"})
    response = conn.getresponse()
    if response.status != 200:
        conn.close()
        raise ScenarioError("subscribe", f"SSE endpoint returned HTTP {response.status}")
    stream = SSE(conn, response, path, outer_deadline)
    if stream.media_type != "text/event-stream":
        conn.close()
        raise ScenarioError("subscribe", "SSE endpoint returned unexpected media type")
    return stream


def pipe_stats():
    return {"lines": 0, "bytes": 0, "digest": hashlib.sha256(), "categories": {}}


def add_pipe_category(stats, lock, category):
    with lock:
        stats["categories"][category] = stats["categories"].get(category, 0) + 1


def read_pipe_line(pipe, stats, lock):
    part = pipe.readline(8193)
    if not part:
        return None
    line = bytearray()
    byte_count = 0
    complete = False
    while part:
        with lock:
            stats["bytes"] += len(part)
            stats["digest"].update(part)
        byte_count += len(part)
        if len(line) < 8193:
            line.extend(part[:8193 - len(line)])
        if part.endswith(b"\n"):
            complete = True
            break
        part = pipe.readline(8193)
    with lock:
        stats["lines"] += 1
    return bytes(line), byte_count > 8192, complete


def readiness_record(record, profile, child_pid):
    if not isinstance(record, dict):
        return None
    if profile == PERSISTENT_PROFILE:
        if record.get("profile") != PERSISTENT_PROFILE:
            return None
        if set(record) != {"url", "profile", "pid", "version"}:
            return "invalid"
        if record.get("pid") != child_pid or isinstance(record.get("pid"), bool) or record.get("version") != "2.0.16":
            return "invalid"
    else:
        if set(record) != {"url"}:
            return None
    from urllib.parse import urlsplit
    base = urlsplit(record.get("url", ""))
    if base.scheme != "http" or base.hostname != "127.0.0.1" or not base.port or base.username or base.password or base.path not in ("", "/") or base.query or base.fragment:
        return "invalid"
    return record


def drain_pipe(pipe, stats, lock, readiness_queue, profile, child_pid):
    while True:
        item = read_pipe_line(pipe, stats, lock)
        if item is None:
            add_pipe_category(stats, lock, "eof")
            if readiness_queue is not None:
                try:
                    readiness_queue.put_nowait(("eof", None))
                except queue.Full:
                    pass
            return
        line, oversized, complete = item
        if oversized:
            add_pipe_category(stats, lock, "oversized")
            continue
        if not complete:
            add_pipe_category(stats, lock, "incomplete")
            continue
        try:
            record = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            add_pipe_category(stats, lock, "non_json")
            continue
        if readiness_queue is None:
            add_pipe_category(stats, lock, "json")
            continue
        candidate = readiness_record(record, profile, child_pid)
        if candidate == "invalid":
            add_pipe_category(stats, lock, "invalid_readiness")
            try:
                readiness_queue.put_nowait(("invalid", None))
            except queue.Full:
                pass
            continue
        if candidate is None:
            add_pipe_category(stats, lock, "unrelated_json")
            continue
        add_pipe_category(stats, lock, "readiness")
        try:
            readiness_queue.put_nowait(("ready", candidate))
        except queue.Full:
            pass


def pipe_summary(stats, lock):
    with lock:
        return {"lines": stats["lines"], "bytes": stats["bytes"], "sha256": stats["digest"].hexdigest(), "categories": dict(stats["categories"])}


def title_body(title):
    return {"title": title}


def run(args):
    started = time.monotonic()
    outer_deadline = started + OUTER_CAP
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    (root / "workspace").mkdir(parents=True, exist_ok=True)
    binding = json.loads(Path(args.binding).read_text(encoding="utf-8"))
    if binding.get("version") != 1 or binding.get("applicationVersion") != "2.0.16":
        raise ScenarioError("binding", "approved binding version mismatch")
    approved = (Path(args.binding).resolve().parents[3] / binding["binary"]["path"]).resolve()
    binary = Path(args.binary).resolve()
    if approved != binary or not binary.is_file():
        raise ScenarioError("binding", "binary path does not match approved binding")
    digest = hashlib.sha256()
    with binary.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != binding["binary"]["sha256"] or binary.stat().st_size != binding["binary"]["bytes"]:
        raise ScenarioError("binding", "binary digest or size does not match approved binding")
    profile = binding.get("runtimeProfile")
    server_entrypoint = None
    if profile == PERSISTENT_PROFILE:
        if not args.server_entrypoint:
            raise ScenarioError("binding", "persistent profile requires an authorized copied server entrypoint")
        entrypoint_ref = binding.get("entrypoint")
        server_entrypoint = Path(args.server_entrypoint).resolve()
        if not isinstance(entrypoint_ref, dict) or not server_entrypoint.is_file():
            raise ScenarioError("binding", "persistent profile entrypoint is unavailable")
        entrypoint_digest = hashlib.sha256()
        with server_entrypoint.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                entrypoint_digest.update(chunk)
        if entrypoint_digest.hexdigest() != entrypoint_ref["sha256"] or server_entrypoint.stat().st_size != entrypoint_ref["bytes"]:
            raise ScenarioError("binding", "copied entrypoint digest or size does not match approved binding")
    elif args.server_entrypoint:
        raise ScenarioError("binding", "server entrypoint is only valid for the persistent profile")

    titles = binding["titles"]
    requests = []
    result = {
        "status": "failed", "sessionID": None, "requests": requests,
        "durable": {"mediaType": None, "frames": []},
        "volatile": {"mediaType": None, "frames": []},
        "cleanup": {"exitCode": None, "reaped": False, "listenerRefused": False, "pid": None},
        "info": None,
        "baseline": binding["baseline"], "titles": titles,
        "diagnostics": {"stdout": None, "stderr": None},
    }
    child = None
    streams = []
    phase = "version"
    process_stdin = None
    try:
        version = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=READ_CAP, check=False)
        expected_version = BUN_VERSION if profile == PERSISTENT_PROFILE else VERSION
        if version.returncode != 0 or version.stdout != expected_version + "\n" or version.stderr:
            raise ScenarioError("version", "approved executable version check failed")

        phase = "launch"
        env = os.environ.copy()
        password = env.get("OPENCODE_PASSWORD")
        if not password:
            raise ScenarioError("launch", "synthetic OPENCODE_PASSWORD was not supplied")
        command = [str(binary), "--no-env-file", "run", str(server_entrypoint)] if profile == PERSISTENT_PROFILE else [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"]
        child = subprocess.Popen(
            command,
            cwd=root / "workspace", env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
        )
        result["cleanup"]["pid"] = child.pid
        process_stdin = child.stdin
        stdout_queue = queue.Queue(maxsize=1)
        stdout_stats = pipe_stats()
        stderr_stats = pipe_stats()
        pipe_lock = threading.Lock()
        stdout_thread = threading.Thread(target=drain_pipe, args=(child.stdout, stdout_stats, pipe_lock, stdout_queue, profile, child.pid), daemon=True)
        stderr_thread = threading.Thread(target=drain_pipe, args=(child.stderr, stderr_stats, pipe_lock, None, profile, child.pid), daemon=True)
        stdout_thread.start()
        stderr_thread.start()
        try:
            ready_state, ready = stdout_queue.get(timeout=min(READY_CAP, max(0.1, outer_deadline - time.monotonic())))
        except queue.Empty:
            raise ScenarioError("ready", "server did not provide a valid readiness record")
        if ready_state != "ready":
            raise ScenarioError("ready", "server reached EOF or emitted an invalid matching readiness record")
        from urllib.parse import urlsplit
        base = urlsplit(ready["url"])
        if profile == PERSISTENT_PROFILE and (ready.get("profile") != PERSISTENT_PROFILE or ready.get("pid") != child.pid or ready.get("version") != "2.0.16"):
            raise ScenarioError("ready", "persistent readiness profile, version, or PID did not match")
        auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")
        phase = "readiness"
        readiness_deadline = time.monotonic() + READY_CAP
        while time.monotonic() < readiness_deadline:
            if time.monotonic() - started > OUTER_CAP:
                raise ScenarioError("readiness", "outer deadline exceeded")
            try:
                status, info = request(base, auth, "GET", "/api/info", timeout=2, outer_deadline=outer_deadline)
                if status == 200 and isinstance(info, dict) and info.get("version") == "2.0.16":
                    if profile == PERSISTENT_PROFILE and info.get("pid") != child.pid:
                        raise ScenarioError("readiness", "HTTP info PID did not match server PID")
                    result["info"] = {"status": status, "version": info.get("version"), "pid": info.get("pid")}
                    break
            except (OSError, http.client.HTTPException):
                time.sleep(0.1)
        else:
            raise ScenarioError("readiness", "authorized API readiness timed out")

        phase = "create"
        now = time.time()
        status, data = request(base, auth, "POST", "/api/session", {"location": {"directory": str((root / "workspace").resolve())}, "title": titles["initial"]}, outer_deadline=outer_deadline)
        submitted = time.time()
        requests.append({"name": "create", "status": status, "submittedAt": now, "completedAt": submitted})
        if status != 200:
            raise ScenarioError("create", f"session create returned HTTP {status}, expected 200")
        session_data = data.get("data") if isinstance(data, dict) else None
        session_id = session_data.get("id") if isinstance(session_data, dict) else None
        if not isinstance(session_id, str) or not session_id:
            raise ScenarioError("create", "session response omitted data.id")
        result["sessionID"] = session_id
        phase = "replay-rename"
        submitted = time.time()
        status, _ = request(base, auth, "PATCH", "/api/session/" + quote(session_id, safe=""), title_body(titles["replay"]), outer_deadline=outer_deadline)
        requests.append({"name": "replay", "status": status, "submittedAt": submitted, "completedAt": time.time()})
        if status != 204:
            raise ScenarioError("replay-rename", f"replay rename returned HTTP {status}, expected 204")

        phase = "volatile-subscribe"
        volatile = open_sse(base, auth, "/api/event", outer_deadline)
        streams.append(volatile)
        result["volatile"]["mediaType"] = volatile.media_type
        event, _, payload = volatile_frame(volatile)
        if not isinstance(payload, dict) or payload.get("type") != "server.connected":
            raise ScenarioError("volatile-subscribe", "first volatile event was not server.connected")
        result["volatile"]["frames"].append({"receivedAt": volatile.last_received_at, "payload": payload})

        phase = "durable-subscribe"
        durable = open_sse(base, auth, "/api/experimental/session/" + quote(session_id, safe="") + "/log?follow=true", outer_deadline)
        streams.append(durable)
        result["durable"]["mediaType"] = durable.media_type
        selected = []
        while len(selected) == 0:
            frame = durable.next_frame()
            _, _, payload = parse_frame(frame)
            record = payload if isinstance(payload, dict) else {}
            data = record.get("data", {})
            durable_meta = record.get("durable", {})
            if record.get("type") == "session.created" and data.get("sessionID") == session_id and data.get("title") == titles["initial"] and record.get("id") and durable_meta.get("aggregateID") == session_id and durable_meta.get("seq") == 0 and durable_meta.get("version") == 1:
                selected.append((0, event, record.get("id"), payload, frame, durable.last_received_at))
        result["durable"]["frames"].append({"receivedAt": selected[-1][5], "payload": selected[-1][3]})

        phase = "boundary-rename"
        submitted = time.time()
        status, _ = request(base, auth, "PATCH", "/api/session/" + quote(session_id, safe=""), title_body(titles["boundary"]), outer_deadline=outer_deadline)
        requests.append({"name": "boundary", "status": status, "submittedAt": submitted, "completedAt": time.time()})
        if status != 204:
            raise ScenarioError("boundary-rename", f"boundary rename returned HTTP {status}, expected 204")
        while len(selected) < 4:
            frame = durable.next_frame()
            _, _, payload = parse_frame(frame)
            record = payload if isinstance(payload, dict) else {}
            durable_meta = record.get("durable", {})
            matches = durable_meta.get("aggregateID") == session_id and durable_meta.get("version") == 1
            if ("durable" in record or record.get("type") == "log.synced") and not matches and record.get("aggregateID") != session_id:
                raise ScenarioError("durable-identity", "durable stream included a record for a different aggregate")
            if record.get("aggregateID") == session_id or durable_meta.get("aggregateID") == session_id:
                if record.get("type") == "log.synced":
                    if record.get("seq") != 1 or any(item[0] == "synced1" for item in selected):
                        raise ScenarioError("durable-order", "unexpected or repeated log.synced marker")
                    selected.append(("synced1", None, None, payload, frame, durable.last_received_at))
                    continue
                if not matches or durable_meta.get("seq") not in (1, 2):
                    raise ScenarioError("durable-order", "unexpected durable session record")
                seq = durable_meta.get("seq")
                if any(item[0] == seq for item in selected):
                    raise ScenarioError("durable-order", "repeated durable sequence")
                expected_title = titles["replay"] if seq == 1 else titles["boundary"]
                data = record.get("data", {})
                if record.get("type") != "session.renamed" or data.get("sessionID") != session_id or data.get("title") != expected_title:
                    raise ScenarioError("durable-payload", "rename payload did not match the public contract")
                if not record.get("id"):
                    raise ScenarioError("durable-identity", "selected durable frame omitted application ID")
                selected.append((seq, None, record.get("id"), payload, frame, durable.last_received_at))
        if [x[0] for x in selected] != [0, 1, "synced1", 2]:
            raise ScenarioError("durable-order", "durable replay and live sequence order was unexpected")
        ids = [x[2] for x in selected if x[2] is not None]
        if len(ids) != len(set(ids)):
            raise ScenarioError("durable-identity", "selected durable event IDs were not unique")
        for item in selected[1:]:
            result["durable"]["frames"].append({"receivedAt": item[5], "payload": item[3]})

        phase = "unicode-rename"
        submitted = time.time()
        status, _ = request(base, auth, "PATCH", "/api/session/" + quote(session_id, safe=""), title_body(titles["unicode"]), outer_deadline=outer_deadline)
        requests.append({"name": "unicode", "status": status, "submittedAt": submitted, "completedAt": time.time()})
        if status != 204:
            raise ScenarioError("unicode-rename", f"Unicode rename returned HTTP {status}, expected 204")
        while True:
            frame = durable.next_frame()
            _, _, payload = parse_frame(frame)
            record = payload if isinstance(payload, dict) else {}
            data = record.get("data", {})
            durable_meta = record.get("durable", {})
            if durable_meta.get("aggregateID") == session_id and durable_meta.get("seq") == 3:
                if record.get("type") != "session.renamed" or data.get("sessionID") != session_id or data.get("title") != titles["unicode"] or durable_meta.get("version") != 1:
                    raise ScenarioError("durable-payload", "Unicode rename payload did not match the public contract")
                selected.append((3, None, record.get("id"), payload, frame, durable.last_received_at))
                if record.get("id") in [item[2] for item in selected[:-1] if item[2] is not None]:
                    raise ScenarioError("durable-identity", "selected durable event IDs were not unique")
                if not record.get("id"):
                    raise ScenarioError("durable-identity", "selected durable frame omitted application ID")
                result["durable"]["frames"].append({"receivedAt": durable.last_received_at, "payload": payload})
                break
            if "durable" in record or record.get("type") == "log.synced":
                raise ScenarioError("durable-order", "unexpected durable record before sequence 3")
        if [x[0] for x in selected] != [0, 1, "synced1", 2, 3]:
            raise ScenarioError("durable-order", "selected durable order was unexpected")

        phase = "volatile-live"
        while True:
            frame = volatile.next_frame()
            _, _, payload = parse_frame(frame)
            record = payload if isinstance(payload, dict) else {}
            data = record.get("data", {})
            durable_meta = record.get("durable", {})
            if record.get("id") == selected[-1][2] and durable_meta.get("aggregateID") == session_id and durable_meta.get("seq") == 3 and data.get("title") == titles["unicode"]:
                result["volatile"]["frames"].append({"receivedAt": volatile.last_received_at, "payload": payload})
                break
            if record.get("type") is not None and not str(record.get("type")).startswith("server."):
                result["volatile"]["frames"].append({"receivedAt": volatile.last_received_at, "payload": payload})

        phase = "capture"
        for stream, name in ((durable, "durable.sse"), (volatile, "volatile.sse")):
            (root / name).write_bytes(stream.raw)

        phase = "dispose"
        for stream in streams:
            (root / ("durable.sse" if stream is durable else "volatile.sse")).write_bytes(stream.raw)
            stream.close()
        streams.clear()
        if process_stdin:
            process_stdin.close()
            process_stdin = None
        try:
            result["cleanup"]["exitCode"] = child.wait(timeout=DISPOSAL_CAP)
            result["cleanup"]["reaped"] = True
        except subprocess.TimeoutExpired:
            raise ScenarioError("dispose", "server did not exit within disposal cap")
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as error:
            result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
        if result["cleanup"]["exitCode"] != 0 or not result["cleanup"]["listenerRefused"]:
            raise ScenarioError("dispose", "server cleanup assertions failed")
        result["status"] = "passed"
    except ScenarioError as error:
        phase = error.phase
        result["failure"] = {"phase": phase, "message": str(error)}
    except Exception as error:
        result["failure"] = {"phase": phase, "message": type(error).__name__}
    finally:
        for stream in streams:
            (root / ("durable.sse" if stream.path != "/api/event" else "volatile.sse")).write_bytes(stream.raw)
            stream.close()
        if process_stdin:
            try:
                process_stdin.close()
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
        if "stdout_stats" in locals():
            stdout_thread.join(timeout=1)
            stderr_thread.join(timeout=1)
            result["diagnostics"]["stdout"] = pipe_summary(stdout_stats, pipe_lock)
            result["diagnostics"]["stderr"] = pipe_summary(stderr_stats, pipe_lock)
    (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


def volatile_frame(stream):
    frame = stream.next_frame()
    event, event_id, payload = parse_frame(frame)
    return event, event_id, payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint")
    args = parser.parse_args()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
