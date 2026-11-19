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

    titles = binding["titles"]
    requests = []
    result = {
        "status": "failed", "sessionID": None, "requests": requests,
        "durable": {"mediaType": None, "frames": []},
        "volatile": {"mediaType": None, "frames": []},
        "cleanup": {"exitCode": None, "reaped": False, "listenerRefused": False, "pid": None},
        "baseline": binding["baseline"], "titles": titles,
    }
    child = None
    streams = []
    phase = "version"
    process_stdin = None
    try:
        version = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=READ_CAP, check=False)
        if version.returncode != 0 or version.stdout != VERSION + "\n" or version.stderr:
            raise ScenarioError("version", "approved executable version check failed")

        phase = "launch"
        env = os.environ.copy()
        password = env.get("OPENCODE_PASSWORD")
        if not password:
            raise ScenarioError("launch", "synthetic OPENCODE_PASSWORD was not supplied")
        child = subprocess.Popen(
            [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=root / "workspace", env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
        )
        result["cleanup"]["pid"] = child.pid
        process_stdin = child.stdin
        stdout_queue = queue.Queue()

        def read_ready():
            line = child.stdout.readline(8193)
            stdout_queue.put(line if len(line) <= 8192 else b"")

        threading.Thread(target=read_ready, daemon=True).start()
        def drain_stderr():
            while child.stderr.readline(8193):
                pass

        threading.Thread(target=drain_stderr, daemon=True).start()
        try:
            ready_line = stdout_queue.get(timeout=min(READY_CAP, max(0.1, OUTER_CAP - (time.monotonic() - started))))
            ready = json.loads(ready_line.decode("utf-8"))
        except (queue.Empty, UnicodeDecodeError, json.JSONDecodeError):
            raise ScenarioError("ready", "server did not provide a valid readiness record")
        url = ready.get("url") if isinstance(ready, dict) else None
        from urllib.parse import urlsplit
        base = urlsplit(url or "")
        if base.scheme != "http" or base.hostname != "127.0.0.1" or not base.port:
            raise ScenarioError("ready", "server readiness URL was not loopback HTTP")
        auth = base64.b64encode(("opencode:" + password).encode("utf-8")).decode("ascii")
        phase = "readiness"
        readiness_deadline = time.monotonic() + READY_CAP
        while time.monotonic() < readiness_deadline:
            if time.monotonic() - started > OUTER_CAP:
                raise ScenarioError("readiness", "outer deadline exceeded")
            try:
                status, info = request(base, auth, "GET", "/api/info", timeout=2, outer_deadline=outer_deadline)
                if status == 200 and isinstance(info, dict) and info.get("version") == "2.0.16":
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
    args = parser.parse_args()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
