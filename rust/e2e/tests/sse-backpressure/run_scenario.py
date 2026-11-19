#!/usr/bin/env python3
"""Bounded public HTTP/SSE backpressure and cancellation scenario."""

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
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


class ScenarioError(Exception):
    def __init__(self, phase, message, fragment=b""):
        super().__init__(message)
        self.phase = phase
        self.fragment = fragment


class Stream:
    def __init__(self, conn, response):
        self.conn = conn
        self.response = response
        self.pending = bytearray()
        self.media_type = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
        self.total_bytes = 0

    def frame(self, deadline, byte_cap):
        while True:
            # SSE permits CRLF and LF line endings. Find a blank line without
            # assuming that one HTTP chunk or one socket read contains a frame.
            for marker in (b"\n\n", b"\r\n\r\n"):
                end = self.pending.find(marker)
                if end >= 0:
                    size = end + len(marker)
                    raw = bytes(self.pending[:size])
                    del self.pending[:size]
                    return raw
            if len(self.pending) > byte_cap:
                raise ScenarioError("sse-frame", "SSE frame exceeded byte cap")
            left = deadline - time.monotonic()
            if left <= 0:
                raise ScenarioError("sse-read", "SSE read timed out")
            self.conn.sock.settimeout(left)
            try:
                line = self.response.readline(min(65537, byte_cap + 1))
            except (socket.timeout, TimeoutError):
                raise ScenarioError("sse-timeout", "SSE read timed out")
            except (OSError, http.client.HTTPException) as exc:
                if isinstance(exc, ConnectionResetError) or isinstance(exc, http.client.IncompleteRead):
                    raise ScenarioError("sse-reset", type(exc).__name__, getattr(exc, "partial", b""))
                raise ScenarioError("sse-read", type(exc).__name__)
            if not line:
                raise EOFError("eof")
            if len(self.pending) + len(line) > byte_cap:
                raise ScenarioError("sse-frame", "SSE bytes exceeded read cap")
            self.total_bytes += len(line)
            self.pending.extend(line)

    def close(self):
        try:
            self.response.close()
        finally:
            self.conn.close()


def parse_frame(raw):
    fields = {}
    for line in raw.decode("utf-8").replace("\r\n", "\n").split("\n"):
        if not line or line.startswith(":"):
            continue
        key, sep, value = line.partition(":")
        if sep and value.startswith(" "):
            value = value[1:]
        fields.setdefault(key, []).append(value if sep else "")
    body = "\n".join(fields.get("data", []))
    return fields.get("id", [None])[0], json.loads(body) if body else None


def app_event(stream, deadline, byte_cap):
    while True:
        raw = stream.frame(deadline, byte_cap)
        _, payload = parse_frame(raw)
        if payload is None:
            continue
        if isinstance(payload, dict) and payload.get("type") == "server.heartbeat":
            continue
        return raw, payload


def request(base, auth, method, path, body=None, timeout=5):
    conn = http.client.HTTPConnection(base.hostname, base.port, timeout=timeout)
    headers = {"Authorization": "Basic " + auth, "Accept": "application/json"}
    encoded = None
    if body is not None:
        encoded = json.dumps(body, separators=(",", ":")).encode()
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=encoded, headers=headers)
    response = conn.getresponse()
    raw = response.read(1_000_001)
    status = response.status
    response.close()
    conn.close()
    if len(raw) > 1_000_000:
        raise ScenarioError("http", "response exceeded byte cap")
    return status, json.loads(raw) if raw else None


def open_stream(base, auth, receive_buffer=None):
    conn = http.client.HTTPConnection(base.hostname, base.port, timeout=8)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    actual = None
    if receive_buffer is not None:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, receive_buffer)
        actual = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
    sock.settimeout(8)
    sock.connect((base.hostname, base.port))
    conn.sock = sock
    conn.putrequest("GET", "/api/event")
    conn.putheader("Authorization", "Basic " + auth)
    conn.putheader("Accept", "text/event-stream")
    conn.putheader("Accept-Encoding", "identity")
    conn.endheaders()
    response = conn.getresponse()
    if response.status != 200:
        conn.close()
        raise ScenarioError("subscribe", "event endpoint did not return HTTP 200")
    stream = Stream(conn, response)
    if stream.media_type != "text/event-stream":
        stream.close()
        raise ScenarioError("subscribe", "unexpected content type")
    return stream, actual


def get_application(raw, payload):
    if not isinstance(payload, dict) or payload.get("type") != "installation.update-available":
        raise ScenarioError("event", "unexpected application event")
    app_id = payload.get("id")
    data = payload.get("data")
    if not isinstance(app_id, str) or not app_id or not isinstance(data, dict):
        raise ScenarioError("event", "application event omitted identity or data")
    return app_id, data.get("version")


def encoded_frame(raw):
    return {"base64": base64.b64encode(raw).decode("ascii"), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def marker_event(stream, marker, deadline, cap):
    while True:
        raw, payload = app_event(stream, deadline, cap)
        app_id, version = get_application(raw, payload)
        if version == marker:
            return raw, app_id


def read_json_lines(pipe, output, stop):
    while not stop.is_set():
        line = pipe.readline(8193)
        if not line:
            return
        if len(line) > 8192 or not line.endswith(b"\n"):
            continue
        try:
            item = json.loads(line)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(item, dict) and (set(item) == {"url", "profile", "pid", "version"} or item.get("ack") in ("marker", "emit")):
            output.put(item)


def discard_pipe(pipe):
    while pipe.read(8192):
        pass


def command(child, queue_out, command, expected, deadline):
    child.stdin.write((json.dumps(command, separators=(",", ":")) + "\n").encode())
    child.stdin.flush()
    while time.monotonic() < deadline:
        try:
            item = queue_out.get(timeout=min(0.25, deadline - time.monotonic()))
        except queue.Empty:
            if child.poll() is not None:
                break
            continue
        if item == expected:
            return
    raise ScenarioError("host-ack", "host acknowledgement timed out or mismatched")


def read_host_scope(path, pid, cap_seconds):
    if not path.is_file() or path.stat().st_size > 65536:
        raise ScenarioError("host-scope", "host lifecycle receipt missing or oversized")
    records = []
    for line in path.read_bytes().splitlines():
        if len(line) > 4096:
            continue
        try:
            record = json.loads(line)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(record, dict) and record.get("pid") == pid:
            records.append(record)
    found = {}
    order = []
    for record in records:
        name = record.get("event")
        if name in ("before-app-disposal", "after-app-disposal"):
            order.append(name)
            stamp = record.get("at")
            if isinstance(stamp, str) and stamp.endswith("Z"):
                try:
                    found[name] = datetime.fromisoformat(stamp[:-1] + "+00:00").timestamp()
                except ValueError:
                    pass
    if set(found) != {"before-app-disposal", "after-app-disposal"} or order != ["before-app-disposal", "after-app-disposal"]:
        raise ScenarioError("host-scope", "PID-matched disposal markers missing")
    elapsed = found["after-app-disposal"] - found["before-app-disposal"]
    if elapsed < 0 or elapsed > cap_seconds:
        raise ScenarioError("host-scope", "disposal elapsed outside bound")
    return {"beforeAt": found["before-app-disposal"], "afterAt": found["after-app-disposal"], "elapsedSeconds": elapsed}


def run(args):
    binding = json.loads(Path(args.binding).read_text(encoding="utf-8"))
    budget = binding["operationCapSeconds"]
    started = time.monotonic()
    deadline = started + binding["outerCapSeconds"]
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    result = {"status": "failed", "failedStage": "binding", "caps": {k: binding[k] for k in ("outerCapSeconds", "operationCapSeconds", "commandCapSeconds", "slowDrainCapSeconds", "slowDrainByteCap", "fastReadCapBytes", "fastReceiptCapBytes")}, "cleanup": {"pid": None, "exitCode": None, "reaped": False, "listenerRefused": False}, "streams": {}, "events": {"fastCount": 0, "fastIds": [], "slowPrefixCount": 0}}
    child = None
    streams = []
    output_queue = queue.Queue(maxsize=8)
    stop_reader = threading.Event()
    stdout_thread = None
    stderr_thread = None
    try:
        executable = Path(args.binary).resolve()
        entrypoint = Path(args.server_entrypoint).resolve()
        for path, spec in ((executable, binding["binary"]), (entrypoint, binding["entrypoint"])):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != spec["sha256"] or path.stat().st_size != spec["bytes"]:
                raise ScenarioError("binding", "opaque executable input mismatch")
        if not os.environ.get("OPENCODE_PASSWORD"):
            raise ScenarioError("launch", "synthetic password missing")
        version = subprocess.run([str(executable), "--version"], capture_output=True, timeout=8, check=False)
        if version.returncode or version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
            raise ScenarioError("binding", "executable version mismatch")
        child = subprocess.Popen([str(executable), "--no-env-file", "run", str(entrypoint)], cwd=workspace, env=os.environ.copy(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        result["cleanup"]["pid"] = child.pid
        stdout_thread = threading.Thread(target=read_json_lines, args=(child.stdout, output_queue, stop_reader), daemon=True)
        stdout_thread.start()
        stderr_thread = threading.Thread(target=discard_pipe, args=(child.stderr,), daemon=True)
        stderr_thread.start()
        ready = output_queue.get(timeout=binding["readyCapSeconds"])
        base = urlsplit(ready.get("url", ""))
        if base.scheme != "http" or base.hostname != "127.0.0.1" or not base.port or base.username or base.password or base.path not in ("", "/") or base.query or base.fragment:
            raise ScenarioError("ready", "host readiness URL outside approved loopback origin")
        if ready.get("pid") != child.pid or ready.get("version") != binding["applicationVersion"] or ready.get("profile") != binding["runtimeProfile"]:
            raise ScenarioError("ready", "host readiness identity mismatch")
        auth = base64.b64encode(("opencode:" + os.environ["OPENCODE_PASSWORD"]).encode()).decode()
        status, info = request(base, auth, "GET", "/api/info")
        if status != 200 or info.get("version") != binding["applicationVersion"] or info.get("pid") != child.pid:
            raise ScenarioError("info", "authenticated API identity mismatch")
        result["info"] = {"status": status, "version": info.get("version"), "pid": info.get("pid")}

        fast, _ = open_stream(base, auth)
        streams.append(fast)
        slow, actual_rcvbuf = open_stream(base, auth, binding["receiveBufferBytes"])
        streams.append(slow)
        third, _ = open_stream(base, auth)
        streams.append(third)
        result["slowSocket"] = {"requestedBytes": binding["receiveBufferBytes"], "actualBytes": actual_rcvbuf}
        for name, stream in (("fast", fast), ("slow", slow), ("third", third)):
            if stream.media_type != "text/event-stream":
                raise ScenarioError("subscribe", "unexpected SSE media type")
            _, payload = app_event(stream, min(deadline, time.monotonic() + budget), 131072)
            if not isinstance(payload, dict) or payload.get("type") != "server.connected" or not payload.get("id"):
                raise ScenarioError("subscribe", "connection marker missing")
            result["streams"][name] = {"connectedID": payload["id"]}

        cmd_queue = queue.Queue(maxsize=8)
        # Route subsequent host stdout JSON records into the acknowledgement queue.
        # Startup readiness has already been consumed; use a bounded dispatcher.
        def dispatch():
            while not stop_reader.is_set():
                try:
                    item = output_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                cmd_queue.put(item)
        dispatcher = threading.Thread(target=dispatch, daemon=True)
        dispatcher.start()
        command(child, cmd_queue, {"marker": binding["markers"]["ready"]}, {"ack": "marker", "marker": binding["markers"]["ready"]}, min(deadline, time.monotonic() + binding["commandCapSeconds"]))
        for name, stream in (("fast", fast), ("slow", slow), ("third", third)):
            raw, app_id = marker_event(stream, binding["markers"]["ready"], min(deadline, time.monotonic() + budget), 131072)
            result["streams"][name]["readyID"] = app_id
            result["streams"][name]["readyFrame"] = encoded_frame(raw)
        ready_ids = [result["streams"][name]["readyID"] for name in ("fast", "slow", "third")]
        if len(set(ready_ids)) != 1:
            raise ScenarioError("ready-event", "subscribers observed different ready application identities")
        # Cancel the third subscriber after all clients observed common readiness,
        # before any numbered emission command is issued.
        third_fd = third.conn.sock.fileno()
        third.close()
        streams.remove(third)
        result["streams"]["third"]["close"] = {"fd": third_fd, "socketClosed": True, "closedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}

        fast_records = []
        fast_lock = threading.Lock()
        fast_error = queue.Queue(maxsize=1)
        first_raw = None
        last_raw = None
        fast_hash = hashlib.sha256()
        emission_deadline = min(deadline, time.monotonic() + binding["operationCapSeconds"])
        def consume_fast():
            nonlocal first_raw, last_raw
            expected_n = 1
            try:
                while expected_n <= binding["count"]:
                    raw, payload = app_event(fast, deadline, 262144)
                    app_id, version_value = get_application(raw, payload)
                    expected_version = "bp:%06d:" % expected_n + "x" * binding["versionPaddingBytes"]
                    if version_value != expected_version:
                        raise ScenarioError("fast-event", "numbered event payload mismatch")
                    if app_id in result["events"]["fastIds"]:
                        raise ScenarioError("fast-event", "duplicate application event ID")
                    if first_raw is None:
                        first_raw = raw
                    last_raw = raw
                    if fast.total_bytes > binding["fastReadCapBytes"]:
                        raise ScenarioError("fast-event", "fast reader exceeded byte cap")
                    fast_hash.update(raw)
                    result["events"]["fastIds"].append(app_id)
                    result["events"]["fastCount"] = expected_n
                    with fast_lock:
                        fast_records.append((expected_n, app_id))
                    expected_n += 1
                raw, payload = app_event(fast, deadline, 262144)
                app_id, marker = get_application(raw, payload)
                if marker != binding["markers"]["final"]:
                    raise ScenarioError("fast-event", "final marker missing")
                result["events"]["final"] = {"id": app_id, "frame": encoded_frame(raw)}
                while True:
                    raw, payload = app_event(fast, deadline, 262144)
                    app_id, marker = get_application(raw, payload)
                    if marker == binding["markers"]["healthy"]:
                        result["events"]["fastHealthy"] = {"id": app_id, "frame": encoded_frame(raw)}
                        break
            except Exception as exc:
                fast_error.put(type(exc).__name__ + (":" + getattr(exc, "phase", "") if isinstance(exc, ScenarioError) else ""))
        fast_thread = threading.Thread(target=consume_fast, daemon=True)
        fast_thread.start()
        for first in range(1, binding["count"] + 1, binding["batchSize"]):
            last = first + binding["batchSize"] - 1
            command(child, cmd_queue, {"emit": {"first": first, "count": binding["batchSize"]}}, {"ack": "emit", "first": first, "count": binding["batchSize"], "last": last}, min(emission_deadline, time.monotonic() + binding["commandCapSeconds"]))
            barrier = min(emission_deadline, time.monotonic() + binding["commandCapSeconds"])
            while time.monotonic() < barrier:
                if not fast_error.empty():
                    raise ScenarioError("fast-event", "fast reader failed")
                with fast_lock:
                    progress = len(fast_records)
                if progress >= last:
                    break
                time.sleep(0.005)
            else:
                raise ScenarioError("fast-barrier", "fast reader did not reach batch barrier")
        command(child, cmd_queue, {"marker": binding["markers"]["final"]}, {"ack": "marker", "marker": binding["markers"]["final"]}, min(emission_deadline, time.monotonic() + binding["commandCapSeconds"]))
        final_wait = min(deadline, time.monotonic() + binding["commandCapSeconds"])
        while "final" not in result["events"] and time.monotonic() < final_wait:
            if not fast_error.empty():
                break
            time.sleep(0.005)
        if "final" not in result["events"]:
            raise ScenarioError("fast-final", "fast reader did not observe final marker")
        if not fast_error.empty() or result["events"]["fastCount"] != binding["count"]:
            raise ScenarioError("fast-complete", "fast reader did not validate all numbered events")
        result["events"]["firstFrame"] = encoded_frame(first_raw)
        result["events"]["lastFrame"] = encoded_frame(last_raw)
        result["events"]["streamSha256"] = fast_hash.hexdigest()
        result["events"]["fastReadBytes"] = fast.total_bytes
        if len(json.dumps(result, separators=(",", ":"))) > binding["fastReceiptCapBytes"]:
            raise ScenarioError("receipt", "fast receipt byte cap exceeded")

        # Slow is untouched during publication; drain only after fast completes.
        slow_ids = []
        slow_raw_hash = hashlib.sha256()
        slow_deadline = min(deadline, time.monotonic() + binding["slowDrainCapSeconds"])
        slow_started = time.monotonic()
        terminal = None
        fragment = b""
        bytes_read = 0
        slow_start_bytes = slow.total_bytes
        while bytes_read < binding["slowDrainByteCap"] and time.monotonic() < slow_deadline:
            try:
                raw = slow.frame(slow_deadline, min(262144, binding["slowDrainByteCap"] - bytes_read))
                bytes_read = slow.total_bytes - slow_start_bytes
                _, payload = parse_frame(raw)
            except EOFError:
                terminal = "eof"
                fragment = bytes(slow.pending)
                break
            except ScenarioError as exc:
                if exc.phase == "sse-timeout":
                    raise ScenarioError("slow-drain", "slow drain timed out without transport termination")
                if exc.phase == "sse-reset":
                    terminal = "reset"
                    fragment = bytes(slow.pending) + exc.fragment
                    break
                raise
            if payload is None or isinstance(payload, dict) and payload.get("type") == "server.heartbeat":
                continue
            slow_raw_hash.update(raw)
            app_id, version_value = get_application(raw, payload)
            if version_value == binding["markers"]["final"]:
                raise ScenarioError("slow-drain", "slow stream received final marker")
            if not isinstance(version_value, str) or not version_value.startswith("bp:"):
                continue
            number = int(version_value[3:9])
            if number != len(slow_ids) + 1 or number > binding["count"]:
                raise ScenarioError("slow-drain", "slow stream was not a contiguous prefix")
            expected_version = "bp:%06d:" % number + "x" * binding["versionPaddingBytes"]
            if version_value != expected_version:
                raise ScenarioError("slow-drain", "slow numbered payload mismatch")
            if app_id != result["events"]["fastIds"][number - 1]:
                raise ScenarioError("slow-drain", "slow and fast application IDs differed")
            slow_ids.append(app_id)
        if terminal is None:
            raise ScenarioError("slow-drain", "slow drain cap reached without transport termination")
        if len(slow_ids) >= binding["count"]:
            raise ScenarioError("slow-drain", "slow stream did not terminate before the complete numbered sequence")
        result["events"]["slowPrefixCount"] = len(slow_ids)
        result["events"]["slowIdsSha256"] = hashlib.sha256("\n".join(slow_ids).encode()).hexdigest()
        result["events"]["slowRawSha256"] = slow_raw_hash.hexdigest()
        result["events"]["slowTerminal"] = terminal
        result["events"]["slowTerminalFragmentSha256"] = hashlib.sha256(fragment).hexdigest() if fragment else None
        result["events"]["slowDrainBytes"] = bytes_read
        result["events"]["slowDrainElapsedSeconds"] = time.monotonic() - slow_started

        fourth, _ = open_stream(base, auth)
        streams.append(fourth)
        _, connected = app_event(fourth, min(deadline, time.monotonic() + budget), 131072)
        if not isinstance(connected, dict) or connected.get("type") != "server.connected":
            raise ScenarioError("fourth", "fresh connection marker missing")
        command(child, cmd_queue, {"marker": binding["markers"]["healthy"]}, {"ack": "marker", "marker": binding["markers"]["healthy"]}, min(deadline, time.monotonic() + binding["commandCapSeconds"]))
        healthy_raw, healthy_id = marker_event(fourth, binding["markers"]["healthy"], min(deadline, time.monotonic() + budget), 131072)
        healthy_wait = min(deadline, time.monotonic() + binding["commandCapSeconds"])
        while "fastHealthy" not in result["events"] and time.monotonic() < healthy_wait:
            if not fast_error.empty():
                break
            time.sleep(0.005)
        if result["events"].get("fastHealthy", {}).get("id") != healthy_id:
            raise ScenarioError("healthy", "fourth and fast application identities differed")
        if not fast_error.empty() or "fastHealthy" not in result["events"]:
            raise ScenarioError("healthy", "fast subscription did not receive the healthy marker")
        result["events"]["healthy"] = {"id": healthy_id, "frame": encoded_frame(healthy_raw)}

        for stream in streams:
            stream.close()
        streams.clear()
        child.stdin.close()
        result["cleanup"]["exitCode"] = child.wait(timeout=binding["disposalCapSeconds"])
        result["cleanup"]["reaped"] = True
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as exc:
            result["cleanup"]["listenerRefused"] = exc.errno == errno.ECONNREFUSED
        if result["cleanup"]["exitCode"] != 0 or not result["cleanup"]["listenerRefused"]:
            raise ScenarioError("cleanup", "process exit or listener refusal check failed")
        result["hostScope"] = read_host_scope(root / "host-scope.jsonl", child.pid, binding["disposalCapSeconds"])
        result["status"] = "passed"
        result["failedStage"] = None
    except ScenarioError as exc:
        result["failedStage"] = exc.phase
        result["failure"] = str(exc)
    except Exception as exc:
        result["failedStage"] = "runner"
        result["failure"] = type(exc).__name__
    finally:
        for stream in streams:
            try:
                stream.close()
            except OSError:
                pass
        stop_reader.set()
        if child is not None:
            if child.stdin and not child.stdin.closed:
                try:
                    child.stdin.close()
                except OSError:
                    pass
            if child.poll() is None:
                child.kill()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
            if child.poll() is not None:
                result["cleanup"]["exitCode"] = child.returncode
                result["cleanup"]["reaped"] = True
        result["elapsedSeconds"] = time.monotonic() - started
        output = json.dumps(result, separators=(",", ":"))
        if len(output.encode()) > 500000:
            output = json.dumps({"status": "failed", "failedStage": "receipt", "failure": "receipt exceeded cap", "cleanup": result["cleanup"], "caps": result["caps"]}, separators=(",", ":"))
        (root / "result.json").write_text(output + "\n", encoding="utf-8")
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
