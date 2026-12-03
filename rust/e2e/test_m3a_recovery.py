"""Public black-box coverage for M3A managed restart recovery."""

import http.client
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


BIN = os.environ.get("OPENCODE_RUST_BIN", "/home/btnt51/ai/opencode/rust/target/release/opencode-rust")
BUN = os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun")
BRIDGE = os.environ.get("OPENCODE_BRIDGE_HOST", "/home/btnt51/ai/opencode/rust/bridge-host/main.ts")
TOKEN = "m3a_synthetic_http_token_0123456789abcdef"
KEY = "m3a_synthetic_provider_key"
RECOVERY_TEXT = "The server restarted while you were working. Continue from where you left off without repeating completed work."
LEGACY_BIN = "/tmp/opencode-m3a-legacy/rust/target/release/opencode-rust"
CHILDREN = []
READERS = {}


def close_pipe(pipe):
    if pipe is None or pipe.closed:
        return
    try:
        pipe.close()
    except (OSError, ValueError):
        pass


class Provider:
    def __init__(self):
        self.requests = queue.Queue()
        self.gates = {}
        self.lock = threading.Lock()
        self.request_count = 0
        self.budget_tools = False
        self.large_output = False
        self.release_only = False

        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length))
                gate = threading.Event()
                with owner.lock:
                    owner.request_count += 1
                    request_number = owner.request_count
                item = {"body": body, "gate": gate, "number": request_number}
                with owner.lock:
                    owner.gates.setdefault(body.get("model"), []).append(item)
                owner.requests.put(item)
                forced_echo = isinstance(body.get("tool_choice"), dict)
                budget_tool = owner.budget_tools and body.get("tool_choice") == "auto" and request_number % 4 != 0
                returns_tool = forced_echo or budget_tool
                content = f"M3A_PARTIAL_{request_number}"
                if owner.large_output:
                    content = "A" * 40000 if request_number == 1 else "" if request_number == 2 else "B" * 30000
                delta = ({"tool_calls": [{"index": 0, "id": "m3a-call-" + str(request_number), "type": "function",
                                           "function": {"name": "echo", "arguments": "{\"text\":\"M3A_TOOL\"}"}}]}
                         if returns_tool else {"content": content})
                first = {"id": "fixture", "object": "chat.completion.chunk",
                         "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
                tail = {"id": "fixture", "object": "chat.completion.chunk",
                        "choices": [{"index": 0, "delta": {} if returns_tool else {"content": "" if owner.large_output else f"M3A_OK_{request_number}"},
                                     "finish_reason": "tool_calls" if returns_tool else "stop"}]}
                data = ("data: " + json.dumps(first) + "\n\n" + "data: " + json.dumps(tail) + "\n\n" + "data: [DONE]\n\n").encode()
                split = 0 if returns_tool or owner.large_output and request_number == 2 else len(("data: " + json.dumps(first) + "\n\n").encode())
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data[:split])
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    return
                if owner.release_only:
                    gate.wait()
                else:
                    gate.wait(15)
                try:
                    self.wfile.write(data[split:])
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *_args):
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def next_request(self, timeout=8):
        return self.requests.get(timeout=timeout)

    def release(self, request):
        request["gate"].set()

    def close(self):
        with self.lock:
            for group in self.gates.values():
                for request in group:
                    request["gate"].set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class Agent:
    def __init__(self, root, provider, *extra, binary=BIN, directory=None, model="m3a-test", base_url=None,
                 max_steps=None, tool_policy=None, timeout_ms="5000"):
        self.root = root
        self.stdout = queue.Queue()
        self.pending = deque()
        self.received = []
        directory = directory or str(root / "project")
        args = [binary, "agent", "--db", str(root / "db.sqlite"), "--directory", directory,
                "--base-url", base_url or provider.url, "--model", model, "--bun", BUN, "--host", BRIDGE,
                "--timeout-ms", timeout_ms]
        if max_steps is not None:
            args.extend(["--max-steps", max_steps])
        if tool_policy is not None:
            args.extend(["--tool-policy", tool_policy])
        self.proc = subprocess.Popen(
            [*args, *extra],
            cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1,
        )
        CHILDREN.append(self.proc)
        self.reader = threading.Thread(target=self._read, daemon=True)
        READERS[self.proc] = [self.reader]
        self.reader.start()
        self.ready = self.line(timeout=70)

    def _read(self):
        for line in self.proc.stdout:
            self.stdout.put(line.rstrip("\n"))
        self.stdout.put(None)

    def line(self, timeout=5):
        if self.pending:
            return self.pending.popleft()
        value = self.stdout.get(timeout=timeout)
        if value is None:
            raise AssertionError("agent stdout closed before expected JSONL record")
        frame = json.loads(value)
        self.received.append(frame)
        return frame

    def command(self, value):
        self.proc.stdin.write(json.dumps(value) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.stdout.get(timeout=8)
            if line is None:
                raise AssertionError("agent stdout closed before matching reply")
            frame = json.loads(line)
            self.received.append(frame)
            if frame.get("id") == value.get("id"):
                return frame
            self.pending.append(frame)

    def wait_exit(self, timeout=10):
        code = self.proc.wait(timeout=timeout)
        self.reader.join(timeout=2)
        close_pipe(self.proc.stdin)
        close_pipe(self.proc.stdout)
        close_pipe(self.proc.stderr)
        return code

    def kill(self):
        self.proc.kill()
        self.proc.wait(timeout=10)
        self.reader.join(timeout=2)
        close_pipe(self.proc.stdin)
        close_pipe(self.proc.stdout)
        close_pipe(self.proc.stderr)


class Serve:
    def __init__(self, root, provider, *extra, timeout_ms="5000", command_timeout=8, event_timeout=10,
                 capture_diagnostics=False):
        self.root = root
        self.provider = provider
        self.command_timeout = command_timeout
        self.capture_diagnostics = capture_diagnostics
        self.env = {**os.environ, "OPENCODE_RUST_HTTP_TOKEN": TOKEN}
        self.stdout = queue.Queue()
        self.events = queue.Queue()
        self.reader_stop = threading.Event()
        self.reader_lock = threading.Lock()
        self.reader_state = "starting"
        self.reader_error = None
        self.frames = []
        self.parsed_events = []
        self.total_sse_bytes = 0
        self.incomplete_trailing = b""
        self.raw_limit = 8 * 1024 * 1024
        self.raw_bytes_written = 0
        self.raw_truncated = False
        self.raw_path = None
        self.manifest_path = None
        self.manifest_limit = 2 * 1024 * 1024
        self.manifest_error = None
        self.raw_stream = None
        self.artifact_error = None
        self.command_records = []
        self.diagnostic_sessions = set()
        self.public_close_ack = False
        self.terminal_observation = None
        if capture_diagnostics and os.environ.get("OPENCODE_NEAR_DIAGNOSTICS"):
            try:
                target = Path(os.environ["OPENCODE_NEAR_DIAGNOSTICS"])
                target.mkdir(parents=True, exist_ok=True)
                self.raw_path = target / f"m3a-near-{os.getpid()}-{time.monotonic_ns()}.sse"
                self.manifest_path = self.raw_path.with_suffix(".json")
                self.raw_stream = self.raw_path.open("wb")
            except OSError as error:
                self.artifact_error = self.sanitize_error(error)
        self.proc = subprocess.Popen(
            [BIN, "serve", "--db", str(root / "db.sqlite"), "--directory", str(root / "project"),
             "--base-url", provider.url, "--model", "m3a-test", "--bun", BUN, "--host", BRIDGE,
             "--timeout-ms", str(timeout_ms), "--port", "0", *extra],
            cwd=root, env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1,
        )
        CHILDREN.append(self.proc)
        self.stdout_reader = threading.Thread(target=self._read_stdout, daemon=True)
        READERS[self.proc] = [self.stdout_reader]
        self.stdout_reader.start()
        self.ready = self.stdout.get(timeout=70)
        if self.ready is None:
            raise AssertionError("serve exited before READY")
        ready = json.loads(self.ready)
        self.url = ready["url"]
        self.parts = urlsplit(self.url)
        self.event_connection = http.client.HTTPConnection(self.parts.hostname, self.parts.port, timeout=event_timeout)
        self.event_connection.request("GET", "/experimental/m2/events", headers={"Authorization": "Bearer " + TOKEN})
        self.event_response = self.event_connection.getresponse()
        if self.event_response.status != 200:
            raise AssertionError("SSE connection was not accepted")
        self.sse_reader = threading.Thread(target=self._read_events, daemon=True)
        READERS[self.proc].append(self.sse_reader)
        self.sse_reader.start()
        self.connected = self.next_event()
        if self.connected.get("event") != "connected":
            raise AssertionError("SSE did not begin with connected")

    def _read_stdout(self):
        for line in self.proc.stdout:
            self.stdout.put(line.rstrip("\n"))
        self.stdout.put(None)

    def _read_events(self):
        frame = bytearray()
        total = 0
        with self.reader_lock:
            self.reader_state = "reading"
        try:
            while True:
                raw_line = self.event_response.readline()
                if not raw_line:
                    self._record_trailing(bytes(frame), total)
                    with self.reader_lock:
                        self.reader_state = "intentional-stop" if self.reader_stop.is_set() else "eof"
                    self.events.put(None)
                    return
                total += len(raw_line)
                frame.extend(raw_line)
                if self.capture_diagnostics:
                    with self.reader_lock:
                        self.total_sse_bytes = total
                        self.incomplete_trailing = bytes(frame)
                if raw_line not in (b"\n", b"\r\n"):
                    continue
                raw = bytes(frame)
                frame.clear()
                if self.capture_diagnostics:
                    with self.reader_lock:
                        self.incomplete_trailing = b""
                name = None
                data = []
                for raw_field in raw.splitlines():
                    field = raw_field.decode("utf-8").rstrip("\r\n")
                    if field.startswith("event: "):
                        name = field[7:]
                    if field.startswith("data: "):
                        data.append(field[6:])
                value = None
                if data:
                    try:
                        value = json.loads("\n".join(data))
                    except json.JSONDecodeError:
                        pass
                    if value is not None:
                        value.setdefault("event", name)
                        if self.capture_diagnostics:
                            with self.reader_lock:
                                self.parsed_events.append(value)
                        self.events.put(value)
                if self.capture_diagnostics:
                    self._record_frame(raw, name, total, value is not None)
        except Exception as error:
            if self.capture_diagnostics:
                self._record_trailing(bytes(frame), total)
            if self.reader_stop.is_set():
                with self.reader_lock:
                    self.reader_state = "intentional-stop"
            else:
                sanitized = self.sanitize_error(error)
                with self.reader_lock:
                    self.reader_state = "error"
                    self.reader_error = sanitized
                self.events.put({"event": "_reader_error", "error": sanitized})
            self.events.put(None)

    @staticmethod
    def sanitize_error(error):
        return {"class": type(error).__name__, "message": str(error).replace(TOKEN, "[redacted]")[:512]}

    def _record_frame(self, raw, name, total, parsed):
        with self.reader_lock:
            self.frames.append({
                "ordinal": len(self.frames) + 1,
                "eventType": name,
                "utf8Bytes": len(raw),
                "totalBytes": total,
                "parsed": parsed,
            })
        self._write_raw(raw)

    def _record_trailing(self, raw, total):
        with self.reader_lock:
            self.total_sse_bytes = total
            self.incomplete_trailing = raw
        self._write_raw(raw)

    def _write_raw(self, raw):
        if not self.raw_stream or not raw:
            return
        with self.reader_lock:
            remaining = self.raw_limit - self.raw_bytes_written
            chunk = raw[:max(0, remaining)]
            if not chunk:
                self.raw_truncated = True
                return
            try:
                self.raw_stream.write(chunk)
                self.raw_stream.flush()
                self.raw_bytes_written += len(chunk)
                if len(chunk) < len(raw):
                    self.raw_truncated = True
            except OSError as error:
                self.artifact_error = self.sanitize_error(error)

    def reader_snapshot(self):
        with self.reader_lock:
            return {
                "state": self.reader_state,
                "error": self.reader_error,
                "alive": self.sse_reader.is_alive() if hasattr(self, "sse_reader") else False,
                "frames": list(self.frames),
                "parsedEventCount": len(self.parsed_events),
                "totalBytes": self.total_sse_bytes,
                "incompleteTrailingBytes": len(self.incomplete_trailing),
                "incompleteTrailingPreviewHex": self.incomplete_trailing[:128].hex(),
                "rawArtifact": str(self.raw_path) if self.raw_path else None,
                "rawBytesWritten": self.raw_bytes_written,
                "rawBytesLimit": self.raw_limit,
                "rawTruncated": self.raw_truncated,
                "artifactError": self.artifact_error,
            }

    @staticmethod
    def _id_summary(value):
        if value is None:
            return None
        text = str(value)
        if len(text) <= 256:
            return text
        return {"length": len(text), "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}

    def _summary_value(self, value):
        if isinstance(value, str) and len(value) > 256:
            return {"length": len(value), "sha256": hashlib.sha256(value.encode("utf-8")).hexdigest()}
        if isinstance(value, dict):
            return {key: self._summary_value(value[key]) for key in list(value)[:16]}
        if isinstance(value, list):
            return {"count": len(value), "items": [self._summary_value(item) for item in value[:16]]}
        return value

    def _command_summary(self, record):
        reply = record.get("reply")
        result = reply.get("result") if isinstance(reply, dict) else None
        if record.get("operation") == "session.history" and isinstance(result, dict):
            last = result.get("lastExecution")
            result_summary = {
                "sessionID": self._id_summary(result.get("sessionID")),
                "messageCount": len(result.get("messages", [])),
                "inboxCount": len(result.get("inbox", [])),
                "inbox": [{"itemID": self._id_summary(item.get("itemID")),
                           "textLength": len(item.get("text", ""))}
                          for item in result.get("inbox", [])[:16]],
                "lastExecution": {key: self._id_summary(last.get(key))
                                  if key == "itemID" else last.get(key)
                                  for key in ("itemID", "status", "reason", "steps")}
                if isinstance(last, dict) else last,
            }
        else:
            result_summary = self._summary_value(result)
        error = reply.get("error") if isinstance(reply, dict) else None
        if isinstance(error, dict):
            error_summary = {"code": error.get("code"),
                             "message": str(error.get("message", "")).replace(TOKEN, "[redacted]")[:512]}
        else:
            error_summary = self._summary_value(error)
        return {
            "requestID": self._id_summary(record.get("requestID")),
            "operation": record.get("operation"),
            "sessionID": self._id_summary(record.get("sessionID")),
            "status": record.get("status"),
            "replyID": self._id_summary(reply.get("id")) if isinstance(reply, dict) else None,
            "correlated": isinstance(reply, dict) and reply.get("id") == record.get("requestID"),
            "ok": reply.get("ok") if isinstance(reply, dict) else None,
            "hasResult": isinstance(reply, dict) and "result" in reply,
            "result": result_summary,
            "error": error_summary,
            "transportError": record.get("transportError"),
        }

    def command(self, value, request_timeout=None):
        request_timeout = self.command_timeout if request_timeout is None else request_timeout
        if self.capture_diagnostics and value.get("sessionID"):
            self.diagnostic_sessions.add(value["sessionID"])
        conn = http.client.HTTPConnection(self.parts.hostname, self.parts.port, timeout=request_timeout)
        try:
            conn.request("POST", "/experimental/m2/command", body=json.dumps(value),
                         headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
            response = conn.getresponse()
            body = json.loads(response.read())
            status = response.status
            record = {"requestID": value.get("id"), "operation": value.get("op"), "sessionID": value.get("sessionID"),
                      "status": status, "reply": body}
        except Exception as error:
            record = {"requestID": value.get("id"), "operation": value.get("op"), "sessionID": value.get("sessionID"),
                      "status": None,
                      "reply": None, "transportError": self.sanitize_error(error)}
            if self.capture_diagnostics:
                with self.reader_lock:
                    self.command_records.append(self._command_summary(record))
                    self.command_records = self.command_records[-16:]
            raise
        finally:
            conn.close()
        if self.capture_diagnostics:
            with self.reader_lock:
                self.command_records.append(self._command_summary(record))
                self.command_records = self.command_records[-16:]
        if (value.get("op") == "close" and status == 200 and isinstance(body, dict)
                and body.get("id") == value.get("id") and body.get("ok") is True):
            self.public_close_ack = True
        return status, body

    def _event_summary(self, event):
        result = {key: self._id_summary(event.get(key)) if key in ("sessionID", "itemID")
                  else event.get(key)
                  for key in ("event", "sessionID", "periodID", "itemID", "reason", "outcome", "code", "delivered")
                  if key in event}
        if "drainID" in event:
            result["drainID"] = self._id_summary(event["drainID"])
        return result

    def public_diagnostics(self, session):
        reader = self.reader_snapshot()
        with self.reader_lock:
            prior_commands = list(self.command_records[-8:])
            parsed = list(self.parsed_events)
        with self.provider.lock:
            arrivals = [{"model": model, "number": request["number"],
                         "toolChoice": self._summary_value(request["body"].get("tool_choice")),
                         "messageCount": len(request["body"].get("messages", [])),
                         "gateReleased": request["gate"].is_set()}
                        for model, requests in self.provider.gates.items() for request in requests]
            provider_request_count = self.provider.request_count
        queue_depth = self.provider.requests.qsize()
        probe_id = f"near-history-{time.monotonic_ns()}"
        history_probe = {"status": None, "reply": None, "error": None}
        try:
            status, reply = self.command({"id": probe_id, "op": "session.history", "sessionID": session}, request_timeout=8)
            history_probe = {"status": status,
                             "reply": self._command_summary({"requestID": probe_id, "operation": "session.history",
                                                             "sessionID": session, "status": status, "reply": reply})}
        except Exception as error:
            history_probe["error"] = self.sanitize_error(error)
        with self.reader_lock:
            commands = list(self.command_records[-8:])
        return {
            "httpCommandsBeforeHistoryProbe": prior_commands,
            "historyProbe": history_probe,
            "httpCommandsAfterHistoryProbe": commands,
            "reader": reader,
            "parsedEvents": [self._event_summary(event) for event in parsed[-64:]],
            "parsedEventCount": len(parsed),
            "providerRequestCount": provider_request_count,
            "providerArrivalQueueDepth": queue_depth,
            "providerArrivals": arrivals[-64:],
            "providerArrivalCount": len(arrivals),
        }

    def _ensure_history_observed(self):
        if not self.capture_diagnostics:
            return
        with self.reader_lock:
            observed = {record.get("sessionID") for record in self.command_records
                        if record.get("operation") == "session.history"}
        for session in sorted(self.diagnostic_sessions - observed):
            try:
                self.command({"id": f"near-final-history-{time.monotonic_ns()}",
                              "op": "session.history", "sessionID": session}, request_timeout=2)
            except Exception:
                pass

    def _persist_manifest(self, outcome):
        if not self.capture_diagnostics or not self.manifest_path:
            return
        reader = self.reader_snapshot()
        frames = reader.pop("frames")
        with self.reader_lock:
            commands = list(self.command_records)
            events = list(self.parsed_events)
        with self.provider.lock:
            arrivals = [{"model": model, "number": request["number"],
                         "toolChoice": self._summary_value(request["body"].get("tool_choice")),
                         "messageCount": len(request["body"].get("messages", [])),
                         "gateReleased": request["gate"].is_set()}
                        for model, requests in self.provider.gates.items() for request in requests]
            request_count = self.provider.request_count
        manifest = {
            "version": "M3A-NEAR01-05",
            "outcome": self.terminal_observation["cause"],
            "termination": dict(self.terminal_observation),
            "reader": reader,
            "frameCount": len(frames),
            "frames": frames,
            "parsedEventCount": len(events),
            "parsedEvents": [self._event_summary(event) for event in events[-64:]],
            "httpCommands": commands[-16:],
            "historyDiagnostics": [record for record in commands if record.get("operation") == "session.history"],
            "provider": {"requestCount": request_count,
                         "arrivalQueueDepth": self.provider.requests.qsize(),
                         "arrivals": arrivals[-64:], "arrivalCount": len(arrivals)},
            "rawArtifact": str(self.raw_path) if self.raw_path else None,
            "rawBytesWritten": self.raw_bytes_written,
            "rawBytesLimit": self.raw_limit,
            "rawTruncated": self.raw_truncated,
            "manifestTruncated": False,
            "frameMetadataTruncated": False,
            "manifestBytesLimit": self.manifest_limit,
        }
        encoded = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > self.manifest_limit:
            manifest["parsedEvents"] = manifest["parsedEvents"][-16:]
            manifest["httpCommands"] = manifest["httpCommands"][-8:]
            manifest["historyDiagnostics"] = manifest["historyDiagnostics"][-8:]
            manifest["provider"]["arrivals"] = manifest["provider"]["arrivals"][-16:]
            manifest["manifestTruncated"] = True
            encoded = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > self.manifest_limit:
            manifest["frames"] = frames if len(frames) <= 256 else frames[:128] + frames[-128:]
            manifest["omittedFrameMetadata"] = max(0, len(frames) - len(manifest["frames"]))
            manifest["manifestTruncated"] = True
            manifest["frameMetadataTruncated"] = manifest["omittedFrameMetadata"] > 0
            encoded = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > self.manifest_limit:
            self.manifest_error = {"class": "ManifestTooLarge", "message": f"encoded manifest exceeded {self.manifest_limit} bytes"}
            print(json.dumps({"nearLimitManifestError": self.manifest_error,
                              "manifestPath": str(self.manifest_path)}, separators=(",", ":")))
            return
        try:
            temporary = self.manifest_path.with_suffix(".json.tmp")
            temporary.write_bytes(encoded)
            temporary.replace(self.manifest_path)
        except OSError as error:
            self.manifest_error = self.sanitize_error(error)
            print(json.dumps({"nearLimitManifestError": self.manifest_error,
                              "manifestPath": str(self.manifest_path)}, separators=(",", ":")))

    def _diagnostic_failure(self, name, session, error):
        snapshot = self.public_diagnostics(session)
        original = self.sanitize_error(error)
        return AssertionError(
            f"waiting for public SSE event {name!r} failed with {original}; "
            f"public diagnostic={json.dumps(snapshot, ensure_ascii=False, separators=(',', ':'))}"
        )

    def next_event(self, timeout=8):
        try:
            value = self.events.get(timeout=timeout)
        except queue.Empty:
            snapshot = self.reader_snapshot()
            if snapshot["state"] == "error":
                raise AssertionError(f"SSE reader failed: {snapshot['error']}")
            raise
        if value is None:
            snapshot = self.reader_snapshot()
            if snapshot["state"] == "error":
                raise AssertionError(f"SSE reader failed: {snapshot['error']}")
            if snapshot["state"] == "eof":
                raise AssertionError("SSE reader reached EOF before expected public event")
            raise AssertionError("SSE reader stopped intentionally before expected public event")
        if value.get("event") == "_reader_error":
            raise AssertionError(f"SSE reader failed: {value.get('error')}")
        return value

    def wait_event(self, name, session, item=None, timeout=8):
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                event = self.next_event(timeout=max(0.1, deadline - time.monotonic()))
                if event.get("event") == name and event.get("sessionID") == session and (item is None or event.get("itemID") == item):
                    return event
            failure = AssertionError("matching public SSE event did not arrive")
        except Exception as error:
            failure = error
        if self.capture_diagnostics:
            raise self._diagnostic_failure(name, session, failure) from None
        raise failure

    def kill(self):
        was_alive = self.proc.poll() is None
        if was_alive:
            self.proc.kill()
        self.proc.wait(timeout=10)
        if self.capture_diagnostics:
            self.reader_stop.set()
            self.event_connection.close()
        self.sse_reader.join(timeout=5)
        if self.sse_reader.is_alive():
            raise AssertionError("SSE reader did not stop after server termination")
        if not self.capture_diagnostics:
            self.event_connection.close()
        self.stdout_reader.join(timeout=2)
        close_pipe(self.proc.stdout)
        close_pipe(self.proc.stderr)
        if self.capture_diagnostics:
            if self.terminal_observation is None:
                cause = "sigkill" if was_alive else "public-close" if self.public_close_ack else "already-exited"
                self.terminal_observation = {"cause": cause, "exitCode": self.proc.returncode}
            self._persist_manifest("killed")
        if self.raw_stream:
            self.raw_stream.close()

    def close(self):
        if self.capture_diagnostics:
            self._ensure_history_observed()
        if self.capture_diagnostics:
            self.reader_stop.set()
        was_alive = self.proc.poll() is None
        code = self.proc.wait(timeout=10)
        if self.capture_diagnostics:
            self.event_connection.close()
        self.sse_reader.join(timeout=5)
        if self.sse_reader.is_alive():
            raise AssertionError("SSE reader did not stop after graceful server shutdown")
        if not self.capture_diagnostics:
            self.event_connection.close()
        self.stdout_reader.join(timeout=2)
        close_pipe(self.proc.stdout)
        close_pipe(self.proc.stderr)
        if self.capture_diagnostics:
            if self.terminal_observation is None:
                cause = "public-close" if self.public_close_ack else "exited-without-close-ack"
                if not was_alive and not self.public_close_ack:
                    cause = "already-exited"
                self.terminal_observation = {"cause": cause, "exitCode": code}
            self._persist_manifest("closed")
        if self.raw_stream:
            self.raw_stream.close()
        return code


def wait_until(predicate, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.025)
    raise AssertionError("public observation did not arrive before deadline")


def generate_legacy_fixture():
    fixture = Path(__file__).parent / "fixtures" / "m3a-legacy.sqlite"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="m3a-legacy-fixture-") as temporary:
        root = Path(temporary)
        (root / "project").mkdir()
        provider = Provider()
        try:
            legacy = Agent(root, provider, binary=LEGACY_BIN, directory="/tmp")
            legacy.command({"id": "create", "op": "session.create", "sessionID": "legacy"})
            legacy.command({"id": "prompt", "op": "session.prompt", "sessionID": "legacy", "itemID": "root", "text": "held legacy work"})
            held = provider.next_request()
            legacy.command({"id": "enqueue", "op": "session.enqueue", "sessionID": "legacy", "itemID": "pending", "text": "preserve pending"})
            running = legacy.command({"id": "history", "op": "session.history", "sessionID": "legacy"})["result"]
            assert running["lastExecution"]["status"] == "running"
            assert running["inbox"][0]["itemID"] == "pending"
            legacy.kill()
            shutil.copyfile(root / "db.sqlite", fixture)
            digest = hashlib.sha256(fixture.read_bytes()).hexdigest()
            print(json.dumps({"fixture": str(fixture), "sha256": digest}, separators=(",", ":")))
            provider.release(held)
        finally:
            for child in CHILDREN:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
                for reader in READERS.pop(child, []):
                    reader.join(timeout=2)
                close_pipe(child.stdin)
                close_pipe(child.stdout)
                close_pipe(child.stderr)
            CHILDREN.clear()
            provider.close()


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3a-")
        self.root = Path(self.temp.name)
        (self.root / "project").mkdir()
        self.provider = Provider()

    def tearDown(self):
        for child in CHILDREN:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
            for reader in READERS.pop(child, []):
                reader.join(timeout=2)
            close_pipe(child.stdin)
            close_pipe(child.stdout)
            close_pipe(child.stderr)
        CHILDREN.clear()
        self.provider.close()
        self.temp.cleanup()

    def agent(self, *args, **kwargs):
        return Agent(self.root, self.provider, *args, **kwargs)

    def other_root(self, name="managed-profile"):
        root = self.root / name
        root.mkdir()
        (root / "project").mkdir()
        return root

    def event_and_history(self, agent, session, item, terminal):
        events = []
        while True:
            frame = agent.line(timeout=8)
            if frame.get("event"):
                events.append(frame)
                if frame.get("event") == terminal and frame.get("sessionID") == session and frame.get("itemID") == item:
                    break
        history = agent.command({"id": "history-" + item, "op": "session.history", "sessionID": session})
        self.assertTrue(history["ok"])
        self.assertEqual(history["result"]["lastExecution"]["itemID"], item)
        return events, history["result"]

    def wait_partial(self, agent, session, item):
        while True:
            frame = agent.line(timeout=8)
            if frame.get("event") == "text.delta" and frame.get("sessionID") == session and frame.get("itemID") == item:
                return frame

    def wait_step_delta(self, agent, session, item, step):
        while True:
            frame = agent.line(timeout=8)
            if frame.get("event") == "text.delta" and frame.get("sessionID") == session and frame.get("itemID") == item and frame.get("step") == step:
                return frame

    def test_defaults_are_inert_and_managed_recovery_records_notice(self):
        first = self.agent("--recovery-max-attempts", "10")
        self.assertEqual(first.ready, {"event": "ready", "protocol": "m2a/2"})
        self.assertTrue(first.command({"id": "c", "op": "session.create", "sessionID": "s"})["ok"])
        self.assertTrue(first.command({"id": "p", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "first", "resume": True})["ok"])
        request = self.provider.next_request()
        self.assertTrue(self.wait_partial(first, "s", "root")["content"].startswith("M3A_PARTIAL_"))
        first.kill()

        reopened = self.agent()
        self.assertEqual(reopened.command({"id": "h", "op": "session.history", "sessionID": "s"})["result"]["lastExecution"]["reason"], "restart")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.25)
        reopened.kill()

        root = self.other_root()
        managed = Agent(root, self.provider, "--restart-recovery", "managed")
        managed.command({"id": "c2", "op": "session.create", "sessionID": "s"})
        managed.command({"id": "p2", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "first", "resume": True})
        original = self.provider.next_request()
        self.assertTrue(self.wait_partial(managed, "s", "root")["content"].startswith("M3A_PARTIAL_"))
        prompt_reply = next(index for index, frame in enumerate(managed.received) if frame.get("id") == "p2")
        started_event = next(index for index, frame in enumerate(managed.received)
                             if frame.get("event") == "execution.started" and frame.get("sessionID") == "s" and frame.get("itemID") == "root")
        self.assertLess(prompt_reply, started_event)
        managed.kill()
        managed = Agent(root, self.provider, "--restart-recovery", "managed")
        self.assertEqual(managed.ready["event"], "ready")
        recovery = self.provider.next_request()
        self.assertEqual(recovery["body"]["messages"][-1]["content"], RECOVERY_TEXT)
        self.provider.release(original)
        self.provider.release(recovery)
        seen, history = self.event_and_history(managed, "s", "root", "execution.completed")
        starts = [event for event in seen if event.get("event") == "recovery.started"]
        self.assertEqual(len(starts), 1)
        self.assertEqual(starts[0]["itemID"], "root")
        self.assertEqual(starts[0]["attempt"], 1)
        self.assertEqual(sum(message.get("itemID") == "root" for message in history["messages"]), 1)
        self.assertEqual(history["lastExecution"]["steps"], 2)
        self.assertIn("M3A_PARTIAL_3", json.dumps(history["messages"]))
        self.assertNotIn("M3A_PARTIAL_2", json.dumps(history["messages"]))
        managed.command({"id": "close", "op": "close"})
        self.assertEqual(managed.wait_exit(), 0)

    def test_flag_validation_and_legacy_default(self):
        args = [BIN, "agent", "--db", str(self.root / "invalid.db"), "--directory", str(self.root / "project"),
                "--base-url", self.provider.url, "--model", "m3a-test", "--bun", BUN, "--host", BRIDGE,
                "--restart-recovery", "managed", "--restart-recovery", "off"]
        result = subprocess.run(args, cwd=self.root, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.1)
        default = self.agent()
        self.assertEqual(default.ready["protocol"], "m2a/2")
        default.command({"id": "close", "op": "close"})
        self.assertEqual(default.wait_exit(), 0)

    def test_legacy_profile_with_pending_item_does_not_autorun_managed(self):
        shutil.copyfile(Path(__file__).parent / "fixtures" / "m3a-legacy.sqlite", self.root / "db.sqlite")
        managed = Agent(self.root, self.provider, "--restart-recovery", "managed", directory="/tmp")
        reply = managed.command({"id": "history", "op": "session.history", "sessionID": "legacy"})
        self.assertTrue(reply["ok"])
        history = reply["result"]
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertEqual(history["lastExecution"]["reason"], "restart")
        self.assertEqual(history["inbox"][0]["itemID"], "pending")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        managed.command({"id": "close", "op": "close"})
        managed.wait_exit()

        base = [BIN, "agent", "--db", str(self.root / "bad-options.sqlite"), "--directory", str(self.root / "project"),
                "--base-url", self.provider.url, "--model", "m3a-test", "--bun", BUN, "--host", BRIDGE]
        invalid = [
            ["--restart-recovery"], ["--restart-recovery", "automatic"],
            ["--recovery-max-attempts"], ["--recovery-max-attempts", "0"],
            ["--recovery-max-attempts", "11"], ["--recovery-max-attempts", "1.5"],
            ["--recovery-max-attempts", "+1"], ["--restart-recovery", "off", "--restart-recovery", "managed"],
            ["--recovery-max-attempts", "1", "--recovery-max-attempts", "2"],
        ]
        for option in invalid:
            with self.subTest(option=option):
                result = subprocess.run(base + option, cwd=self.root, text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.1)

    def test_managed_attempt_limit_exhausts_without_extra_provider_request(self):
        first = self.agent("--restart-recovery", "managed", "--recovery-max-attempts", "1")
        first.command({"id": "c", "op": "session.create", "sessionID": "s"})
        first.command({"id": "p", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})
        held = self.provider.next_request()
        self.assertTrue(self.wait_partial(first, "s", "root")["content"].startswith("M3A_PARTIAL_"))
        first.kill()
        second = self.agent("--restart-recovery", "managed", "--recovery-max-attempts", "1")
        recovery = self.provider.next_request()
        self.assertTrue(self.wait_partial(second, "s", "root")["content"].startswith("M3A_PARTIAL_"))
        second.kill()
        third = self.agent("--restart-recovery", "managed", "--recovery-max-attempts", "1")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.4)
        events = []
        while True:
            event = third.line(timeout=5)
            events.append(event)
            if event.get("event") == "recovery.failed" and event.get("sessionID") == "s":
                break
        self.assertEqual(events[-1]["code"], "RECOVERY_EXHAUSTED")
        history = third.command({"id": "h", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["status"], "failed")
        self.assertEqual(history["lastExecution"]["itemID"], "root")
        third.command({"id": "close", "op": "close"})
        third.wait_exit()
        self.provider.release(held)
        self.provider.release(recovery)

    def test_default_ten_recovery_attempts_are_exhausted_only_on_eleven(self):
        first = self.agent("--restart-recovery", "managed", "--max-steps", "4", "--tool-policy", "none")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "root"})
        held = self.provider.next_request()
        self.wait_step_delta(first, "s", "root", 1)
        first.command({"id": "steer-1", "op": "session.steer", "sessionID": "s", "itemID": "steer-1", "text": "continue"})
        first.kill()

        for attempt in range(1, 11):
            recovered = self.agent("--restart-recovery", "managed", "--max-steps", "4", "--tool-policy", "none")
            started = None
            while started is None:
                event = recovered.line(timeout=8)
                if event.get("event") == "recovery.started" and event.get("sessionID") == "s" and event.get("itemID") == "root":
                    started = event
            self.assertEqual(started["attempt"], attempt)
            request = self.provider.next_request()
            self.assertEqual(request["number"], attempt * 2)
            notices = [message for message in request["body"]["messages"]
                       if message.get("role") == "system" and message.get("content") == RECOVERY_TEXT]
            self.assertEqual(len(notices), attempt)
            self.provider.release(request)
            promoted = recovered.line(timeout=8)
            while promoted.get("event") != "inbox.promoted" or promoted.get("sessionID") != "s":
                promoted = recovered.line(timeout=8)
            self.assertEqual(promoted["itemIDs"], [f"steer-{attempt}"])
            self.assertEqual(promoted["afterStep"], attempt * 2)
            abandoned = self.provider.next_request()
            self.assertEqual(abandoned["number"], attempt * 2 + 1)
            self.assertTrue(recovered.command({"id": "steer-next", "op": "session.steer", "sessionID": "s",
                                               "itemID": f"steer-{attempt + 1}", "text": "continue"})["ok"])
            self.wait_step_delta(recovered, "s", "root", attempt * 2 + 1)
            recovered.kill()
            self.provider.release(abandoned)
            self.provider.release(held)

        exhausted = self.agent("--restart-recovery", "managed", "--max-steps", "4", "--tool-policy", "none")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.4)
        failure = None
        while failure is None:
            event = exhausted.line(timeout=8)
            if event.get("event") == "recovery.failed" and event.get("sessionID") == "s":
                failure = event
        self.assertEqual(failure["code"], "RECOVERY_EXHAUSTED")
        self.assertEqual(failure["attempt"], 11)
        history = exhausted.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["steps"], 21)
        self.assertEqual(sum(message.get("role") == "system" and message.get("content") == RECOVERY_TEXT for message in history["messages"]), 10)
        inbox = exhausted.command({"id": "list", "op": "session.inbox.list", "sessionID": "s"})["result"]
        self.assertEqual(inbox[-1], {"itemID": "steer-11", "text": "continue", "delivery": "steer"})
        exhausted.command({"id": "close", "op": "close"})
        exhausted.wait_exit()

    def test_off_relinquishes_claim_for_later_managed_open(self):
        first = self.agent("--restart-recovery", "managed")
        first.command({"id": "c", "op": "session.create", "sessionID": "s"})
        first.command({"id": "p", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})
        held = self.provider.next_request()
        first.kill()
        off = self.agent("--restart-recovery", "off", model="changed-model", base_url="http://127.0.0.1:1",
                         max_steps="2", tool_policy="none")
        self.assertEqual(off.command({"id": "h", "op": "session.history", "sessionID": "s"})["result"]["lastExecution"]["reason"], "restart")
        off.kill()
        managed = self.agent("--restart-recovery", "managed")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.4)
        history = managed.command({"id": "h2", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["reason"], "restart")
        managed.command({"id": "close", "op": "close"})
        managed.wait_exit()
        self.provider.release(held)

    def test_http_recovery_busy_controls_and_named_interrupt(self):
        self.provider.release_only = True
        first = Serve(self.root, self.provider, timeout_ms="60000", command_timeout=75, event_timeout=75)
        recovered = None
        original = None
        running = None
        resumed = queue.Queue()
        idle_results = queue.Queue()
        waiter = None
        idle_threads = []
        try:
            self.assertEqual(first.command({"id": "create", "op": "session.create", "sessionID": "s"})[0], 200)
            self.assertEqual(first.command({"id": "create-idle-probe", "op": "session.create", "sessionID": "idle-probe"})[0], 200)
            self.assertEqual(first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})[0], 200)
            original = self.provider.next_request()
            first.wait_event("text.delta", "s", "root", timeout=75)
            first.kill()
            first = None

            recovered = Serve(self.root, self.provider, "--restart-recovery", "managed",
                              timeout_ms="60000", command_timeout=75, event_timeout=75)
            running = self.provider.next_request()
            running_delta = recovered.wait_event("text.delta", "s", "root", timeout=75)
            history_status, history_reply = recovered.command({"id": "running-history", "op": "session.history", "sessionID": "s"})
            self.assertEqual(history_status, 200)
            self.assertEqual(history_reply["id"], "running-history")
            self.assertTrue(history_reply["ok"])
            running_history = history_reply["result"]["lastExecution"]
            self.assertEqual((running_history["itemID"], running_history["status"]), ("root", "running"))

            def wait_for_resume():
                try:
                    resumed.put(recovered.command({"id": 501, "op": "session.resume", "sessionID": "s"}))
                except Exception as error:
                    resumed.put(error)

            waiter = threading.Thread(target=wait_for_resume)
            waiter.start()

            drain_status, drain_reply = recovered.command({"id": "drain", "op": "session.drain", "sessionID": "s"})
            self.assertEqual((drain_status, drain_reply["ok"], drain_reply["result"]), (200, True, None))
            empty_stop = recovered.wait_event("drain.stopped", "s", timeout=75)
            self.assertEqual((empty_stop["drainID"], empty_stop["delivered"], empty_stop["reason"]),
                             ("drain", 0, "empty"))
            prompt_status, prompt_reply = recovered.command({"id": "prompt-admit-only", "op": "session.prompt", "sessionID": "s",
                                                              "itemID": "busy-prompt", "text": "admit only", "resume": False})
            self.assertEqual((prompt_status, prompt_reply["result"]), (200, {"sessionID": "s", "itemID": "busy-prompt"}))
            with self.assertRaises(queue.Empty):
                self.provider.requests.get(timeout=0.2)
            self.assertEqual(recovered.command({"id": "read", "op": "session.history", "sessionID": "s"})[0], 200)
            self.assertEqual(recovered.command({"id": "enqueue", "op": "session.enqueue", "sessionID": "s", "itemID": "later", "text": "later"})[0], 200)
            status, listing = recovered.command({"id": "list", "op": "session.inbox.list", "sessionID": "s"})
            self.assertEqual(status, 200)
            self.assertEqual([item["itemID"] for item in listing["result"]], ["busy-prompt", "later"])
            self.assertEqual(recovered.command({"id": "cancel", "op": "session.inbox.cancel", "sessionID": "s", "itemID": "later"})[0], 200)
            self.assertEqual(recovered.command({"id": "enqueue-keep", "op": "session.enqueue", "sessionID": "s", "itemID": "keep", "text": "keep"})[0], 200)

            def wait_until_idle(request_id):
                try:
                    idle_results.put((request_id, recovered.command(
                        {"id": request_id, "op": "session.awaitIdle", "sessionID": "s"}
                    )))
                except Exception as error:
                    idle_results.put((request_id, error))

            for number in range(7):
                request_id = f"await-idle-{number}"
                thread = threading.Thread(target=wait_until_idle, args=(request_id,))
                idle_threads.append(thread)
                thread.start()

            deadline = time.monotonic() + 60
            for number in range(1000):
                probe_id = f"idle-witness-{number}"
                probe_status, probe_reply = recovered.command(
                    {"id": probe_id, "op": "session.awaitIdle", "sessionID": "idle-probe"}
                )
                self.assertEqual(probe_reply.get("id"), probe_id)
                if probe_status == 409:
                    self.assertEqual(probe_reply["error"]["code"], "BUSY")
                    break
                self.assertEqual((probe_status, probe_reply["ok"], probe_reply["result"]), (200, True, None))
                if time.monotonic() >= deadline:
                    self.fail("public idle await witness did not observe all eight recovered waiters")
                time.sleep(0.01)
            else:
                self.fail("public idle await witness did not observe all eight recovered waiters")

            witness_status, witness_reply = recovered.command(
                {"id": "history-after-busy-witness", "op": "session.history", "sessionID": "s"}
            )
            self.assertEqual(witness_status, 200)
            self.assertEqual(witness_reply.get("id"), "history-after-busy-witness")
            self.assertTrue(witness_reply["ok"])
            witness_execution = witness_reply["result"]["lastExecution"]
            self.assertEqual((witness_execution["itemID"], witness_execution["status"]), ("root", "running"))

            interrupt_status, interrupt_reply = recovered.command({"id": "interrupt", "op": "session.interrupt", "sessionID": "s"})
            self.assertEqual(interrupt_reply.get("id"), "interrupt")
            self.assertEqual((interrupt_status, interrupt_reply["result"]), (200, {"interrupted": True}))
            interrupted = recovered.wait_event("execution.interrupted", "s", "root", timeout=75)
            self.assertEqual(interrupted["reason"], "user")
            self.assertEqual(interrupted["periodID"], running_delta["periodID"])
            settled = recovered.wait_event("execution.period.settled", "s", timeout=75)
            self.assertEqual(settled["periodID"], running_delta["periodID"])
            self.assertEqual((settled["outcome"], settled["code"], settled["reason"]), ("interrupted", None, "user"))
            resume_result = resumed.get(timeout=60)
            waiter.join(timeout=10)
            self.assertFalse(waiter.is_alive())
            self.assertFalse(isinstance(resume_result, Exception), str(resume_result))
            resume_status, resume_reply = resume_result
            self.assertEqual(resume_reply.get("id"), 501)
            self.assertEqual((resume_status, resume_reply["error"]["code"]), (409, "INTERRUPTED"))
            for thread in idle_threads:
                thread.join(timeout=60)
                self.assertFalse(thread.is_alive())
            self.assertEqual(idle_results.qsize(), 7)
            results = [idle_results.get_nowait() for _ in range(7)]
            self.assertEqual({request_id for request_id, _ in results}, {f"await-idle-{number}" for number in range(7)})
            for request_id, result in results:
                self.assertFalse(isinstance(result, Exception), str(result))
                status, reply = result
                self.assertEqual(reply.get("id"), request_id)
                self.assertEqual((status, reply["ok"], reply["result"]), (200, True, None))
            history = recovered.command({"id": "history", "op": "session.history", "sessionID": "s"})[1]["result"]
            self.assertEqual(history["lastExecution"]["status"], "interrupted")
            self.assertEqual(history["lastExecution"]["reason"], "user")
            self.assertEqual([item["itemID"] for item in history["inbox"]], ["busy-prompt", "keep"])
            self.assertEqual(self.provider.request_count, 2)
            with self.assertRaises(queue.Empty):
                self.provider.requests.get(timeout=0.3)
            close_status, close_reply = recovered.command({"id": "close", "op": "close"})
            self.assertEqual((close_reply.get("id"), close_status, close_reply["ok"]), ("close", 200, True))
            self.assertEqual(recovered.close(), 0)
            recovered = None
        finally:
            if recovered is not None and recovered.proc.poll() is None:
                try:
                    recovered.command({"id": "cleanup-interrupt", "op": "session.interrupt", "sessionID": "s"},
                                      request_timeout=10)
                except Exception:
                    pass
                try:
                    recovered.command({"id": "cleanup-close", "op": "close"}, request_timeout=10)
                except Exception:
                    pass
                if recovered.proc.poll() is None:
                    recovered.kill()
                else:
                    recovered.close()
            if first is not None and first.proc.poll() is None:
                first.kill()
            if original is not None:
                self.provider.release(original)
            if running is not None:
                self.provider.release(running)
            if waiter is not None:
                waiter.join(timeout=10)
            for thread in idle_threads:
                thread.join(timeout=10)

    def test_user_interruption_is_terminal_for_managed_reopen(self):
        first = self.agent("--restart-recovery", "managed")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})
        held = self.provider.next_request()
        self.wait_partial(first, "s", "root")
        first.command({"id": "interrupt", "op": "session.interrupt", "sessionID": "s"})
        _, history = self.event_and_history(first, "s", "root", "execution.interrupted")
        self.assertEqual(history["lastExecution"]["reason"], "user")
        first.command({"id": "close", "op": "close"})
        first.wait_exit()

        reopened = self.agent("--restart-recovery", "managed")
        self.assertEqual(reopened.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]["lastExecution"]["reason"], "user")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        reopened.command({"id": "close", "op": "close"})
        reopened.wait_exit()
        self.provider.release(held)

    def test_close_preserves_managed_recovery_of_shutdown_work(self):
        first = self.agent("--restart-recovery", "managed")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})
        held = self.provider.next_request()
        self.wait_partial(first, "s", "root")
        self.assertTrue(first.command({"id": "close", "op": "close"})["ok"])
        self.assertEqual(first.wait_exit(), 0)

        reopened = self.agent("--restart-recovery", "managed")
        request = self.provider.next_request()
        self.assertEqual(request["body"]["messages"][-1]["content"], RECOVERY_TEXT)
        self.provider.release(request)
        self.provider.release(held)
        _, history = self.event_and_history(reopened, "s", "root", "execution.completed")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        reopened.command({"id": "close", "op": "close"})
        reopened.wait_exit()

    def test_default_reopen_keeps_shutdown_reason_without_provider_work(self):
        first = self.agent("--restart-recovery", "managed")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})
        held = self.provider.next_request()
        self.wait_partial(first, "s", "root")
        first.command({"id": "close", "op": "close"})
        first.wait_exit()

        reopened = self.agent()
        history = reopened.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["reason"], "shutdown")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        reopened.command({"id": "close", "op": "close"})
        reopened.wait_exit()
        self.provider.release(held)

    def test_second_live_opener_gets_db_busy_without_provider_work(self):
        first = self.agent("--restart-recovery", "managed")
        held = None
        released = False
        closed = False
        try:
            args = [BIN, "agent", "--db", str(self.root / "db.sqlite"), "--directory", str(self.root / "project"),
                    "--base-url", self.provider.url, "--model", "m3a-test", "--bun", BUN, "--host", BRIDGE,
                    "--restart-recovery", "managed"]
            baseline = subprocess.run(args, cwd=self.root, text=True, capture_output=True, timeout=20)
            self.assertEqual(baseline.returncode, 1)
            self.assertEqual(baseline.stdout, "")
            self.assertIn("DB_BUSY", baseline.stderr)
            self.assertEqual(self.provider.request_count, 0)
            with self.assertRaises(queue.Empty):
                self.provider.requests.get(timeout=0.2)

            self.assertTrue(first.command({"id": "create", "op": "session.create", "sessionID": "s"})["ok"])
            self.assertTrue(first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s",
                                          "itemID": "root", "text": "work"})["ok"])
            held = self.provider.next_request()
            self.wait_partial(first, "s", "root")
            period = next(frame for frame in first.received
                          if frame.get("event") == "execution.period.started" and frame.get("sessionID") == "s")
            started = next(frame for frame in first.received
                           if frame.get("event") == "execution.started" and frame.get("sessionID") == "s"
                           and frame.get("itemID") == "root")
            self.assertEqual(started.get("periodID"), period.get("periodID"))
            reply = first.command({"id": "running-before-second", "op": "session.history", "sessionID": "s"})
            self.assertTrue(reply["ok"])
            self.assertEqual(reply["result"]["lastExecution"]["itemID"], "root")
            self.assertEqual(reply["result"]["lastExecution"]["status"], "running")

            second = subprocess.run(args, cwd=self.root, text=True, capture_output=True, timeout=20)
            self.assertEqual(second.returncode, 1)
            self.assertEqual(second.stdout, "")
            self.assertIn("DB_BUSY", second.stderr)
            self.assertEqual(self.provider.request_count, 1)
            with self.assertRaises(queue.Empty):
                self.provider.requests.get(timeout=0.2)

            reply = first.command({"id": "running-after-second", "op": "session.history", "sessionID": "s"})
            self.assertTrue(reply["ok"])
            self.assertEqual(reply["result"]["lastExecution"]["itemID"], "root")
            self.assertEqual(reply["result"]["lastExecution"]["status"], "running")
            if reply["result"]["lastExecution"].get("periodID") is not None:
                self.assertEqual(reply["result"]["lastExecution"]["periodID"], period["periodID"])

            self.provider.release(held)
            released = True
            while True:
                settled = first.line(timeout=75)
                if (settled.get("event") == "execution.period.settled" and settled.get("sessionID") == "s"
                        and settled.get("periodID") == period.get("periodID")):
                    break
            self.assertEqual(settled.get("sessionID"), "s")
            self.assertEqual(settled.get("periodID"), period.get("periodID"))
            self.assertEqual(settled.get("outcome"), "succeeded")
            reply = first.command({"id": "completed-history", "op": "session.history", "sessionID": "s"})
            self.assertTrue(reply["ok"])
            history = reply["result"]
            self.assertEqual(history["lastExecution"]["status"], "completed")
            self.assertEqual([message["itemID"] for message in history["messages"]
                              if message.get("role") == "user"], ["root"])
            self.assertNotIn(RECOVERY_TEXT, json.dumps(history["messages"]))
            self.assertEqual(self.provider.request_count, 1)
            with self.assertRaises(queue.Empty):
                self.provider.requests.get(timeout=0.2)

            self.assertTrue(first.command({"id": "close", "op": "close"})["ok"])
            self.assertEqual(first.wait_exit(), 0)
            closed = True
        finally:
            if held is not None and not released:
                self.provider.release(held)
            if not closed:
                first.kill()
                first.wait_exit()

    def test_eof_sigint_and_sigterm_preserve_managed_recoverability(self):
        for method in ["eof", "sigint", "sigterm"]:
            with self.subTest(method=method):
                root = self.other_root(method)
                first = Agent(root, self.provider, "--restart-recovery", "managed")
                first.command({"id": "create", "op": "session.create", "sessionID": "s"})
                first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})
                held = self.provider.next_request()
                self.wait_partial(first, "s", "root")
                if method == "eof":
                    first.proc.stdin.close()
                    self.assertEqual(first.wait_exit(), 0)
                    reopened = Agent(root, self.provider, "--restart-recovery", "managed")
                    recovery = self.provider.next_request()
                    self.assertEqual(recovery["body"]["messages"][-1]["content"], RECOVERY_TEXT)
                    self.provider.release(held)
                    self.provider.release(recovery)
                    _, history = self.event_and_history(reopened, "s", "root", "execution.completed")
                    self.assertEqual(history["lastExecution"]["status"], "completed")
                    reopened.command({"id": "close", "op": "close"})
                    reopened.wait_exit()
                    continue
                else:
                    first.proc.send_signal(signal.SIGINT if method == "sigint" else signal.SIGTERM)
                    self.assertNotEqual(first.wait_exit(), 0)
                reopened = Agent(root, self.provider, "--restart-recovery", "managed")
                recovery = self.provider.next_request()
                self.assertEqual(recovery["body"]["messages"][-1]["content"], RECOVERY_TEXT)
                self.provider.release(held)
                self.provider.release(recovery)
                _, history = self.event_and_history(reopened, "s", "root", "execution.completed")
                self.assertEqual(history["lastExecution"]["status"], "completed")
                reopened.command({"id": "close", "op": "close"})
                reopened.wait_exit()

    def test_recovery_config_mismatch_fails_before_ready_then_original_config_recovers(self):
        first = self.agent("--restart-recovery", "managed", "--max-steps", "2", "--tool-policy", "none")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "work"})
        held = self.provider.next_request()
        self.wait_partial(first, "s", "root")
        first.kill()

        common = [BIN, "agent", "--db", str(self.root / "db.sqlite"), "--directory", str(self.root / "project"),
                  "--base-url", self.provider.url, "--model", "m3a-test", "--bun", BUN, "--host", BRIDGE,
                  "--timeout-ms", "6000", "--max-steps", "2", "--tool-policy", "none", "--restart-recovery", "managed"]
        mismatches = [
            ["--model", "changed-model"], ["--base-url", "http://127.0.0.1:1"],
            ["--max-steps", "3"], ["--tool-policy", "auto"],
        ]
        for changed in mismatches:
            args = common.copy()
            for flag, value in zip(changed[::2], changed[1::2]):
                args[args.index(flag) + 1] = value
            mismatch = subprocess.run(args, cwd=self.root, text=True, capture_output=True, timeout=30)
            self.assertEqual(mismatch.returncode, 1)
            self.assertEqual(mismatch.stdout, "")
            self.assertIn("RECOVERY_CONFIG_MISMATCH", mismatch.stderr)
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.2)

        recovered = self.agent("--restart-recovery", "managed", "--max-steps", "2", "--tool-policy", "none",
                                "--max-active-sessions", "2", "--recovery-max-attempts", "3", timeout_ms="6000")
        request = self.provider.next_request()
        self.assertEqual(request["body"]["model"], "m3a-test")
        self.provider.release(request)
        _, history = self.event_and_history(recovered, "s", "root", "execution.completed")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()
        self.provider.release(held)

    def test_recovery_claims_wait_for_capacity_and_cannot_be_displaced(self):
        first = self.agent("--restart-recovery", "managed", "--max-active-sessions", "3")
        claims = [("a", "a-root", "claim A"), ("b", "b-root", "claim B"), ("c", "c-root", "claim C")]
        for session, item, prompt in claims:
            first.command({"id": "create-" + session, "op": "session.create", "sessionID": session})
            first.command({"id": "prompt-" + session, "op": "session.prompt", "sessionID": session,
                           "itemID": item, "text": prompt})
        held = [self.provider.next_request(), self.provider.next_request(), self.provider.next_request()]
        for session, item, _ in claims:
            self.wait_partial(first, session, item)
        first.kill()

        recovered = self.agent("--restart-recovery", "managed", "--max-active-sessions", "1")
        started = recovered.line(timeout=5)
        while started.get("event") != "recovery.started":
            started = recovered.line(timeout=5)
        self.assertIn(started["sessionID"], ["a", "b", "c"])
        self.assertEqual(started["attempt"], 1)
        current = self.provider.next_request()
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.25)

        busy = recovered.command({"id": "new-d", "op": "session.create", "sessionID": "d"})
        self.assertTrue(busy["ok"])
        queued = recovered.command({"id": "new-prompt", "op": "session.prompt", "sessionID": "d", "itemID": "d-root", "text": "new work"})
        self.assertEqual(queued["result"], {"sessionID": "d", "itemID": "d-root"})
        self.assertEqual(recovered.command({"id": "active-d", "op": "session.execution.isActive", "sessionID": "d"})["result"], True)
        waiting = next(session for session in ["a", "b", "c"] if session != started["sessionID"])
        waiting_root = waiting + "-root"
        self.assertTrue(recovered.command({"id": "interrupt-waiting", "op": "session.interrupt", "sessionID": waiting})["ok"])
        interrupted_events, interrupted_history = self.event_and_history(recovered, waiting, waiting_root, "execution.interrupted")
        interrupted = next(event for event in interrupted_events if event.get("event") == "execution.interrupted")
        self.assertEqual(interrupted["reason"], "user")
        self.assertIsNone(interrupted.get("periodID"))
        self.assertEqual(interrupted_history["lastExecution"]["reason"], "user")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.25)
        self.provider.release(current)
        first_session = started["sessionID"]
        first_root = first_session + "-root"
        _, first_history = self.event_and_history(recovered, first_session, first_root, "execution.completed")
        self.assertEqual(first_history["lastExecution"]["status"], "completed")

        next_started = recovered.line(timeout=8)
        remaining = next(session for session in ["a", "b", "c"] if session not in [first_session, waiting])
        while next_started.get("event") != "recovery.started" or next_started.get("sessionID") != remaining:
            next_started = recovered.line(timeout=8)
        self.assertEqual(next_started["attempt"], 1)
        next_request = self.provider.next_request()
        second_session = next_started["sessionID"]
        self.provider.release(next_request)
        _, second_history = self.event_and_history(recovered, second_session, second_session + "-root", "execution.completed")
        self.assertEqual(second_history["lastExecution"]["status"], "completed")
        period = recovered.line(timeout=8)
        while period.get("event") != "execution.period.started" or period.get("sessionID") != "d":
            period = recovered.line(timeout=8)
        root = recovered.line(timeout=8)
        while root.get("event") != "execution.started" or root.get("sessionID") != "d":
            root = recovered.line(timeout=8)
        self.assertEqual(root["periodID"], period["periodID"])
        queued_request = self.provider.next_request()
        self.provider.release(queued_request)
        _, queued_history = self.event_and_history(recovered, "d", "d-root", "execution.completed")
        self.assertEqual(queued_history["lastExecution"]["status"], "completed")
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()
        for request in held:
            self.provider.release(request)

    def test_committed_tool_pair_survives_recovery_without_partial_continuation(self):
        first = self.agent("--restart-recovery", "managed", "--tool-policy", "echo-once")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "run the echo tool"})
        tool_request = self.provider.next_request()
        self.assertEqual(tool_request["body"]["tool_choice"], {"type": "function", "function": {"name": "echo"}})
        self.provider.release(tool_request)
        continuation = self.provider.next_request()
        self.assertEqual(continuation["body"]["tool_choice"], "none")
        self.wait_partial(first, "s", "root")
        first.kill()

        recovered = self.agent("--restart-recovery", "managed", "--tool-policy", "echo-once")
        resumed = self.provider.next_request()
        self.assertEqual(resumed["body"]["tool_choice"], "none")
        messages = resumed["body"]["messages"]
        assistant = [message for message in messages if message.get("role") == "assistant" and message.get("tool_calls")]
        results = [message for message in messages if message.get("role") == "tool"]
        self.assertEqual(len(assistant), 1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["tool_call_id"], assistant[0]["tool_calls"][0]["id"])
        self.assertEqual(json.loads(assistant[0]["tool_calls"][0]["function"]["arguments"]), {"text": "M3A_TOOL"})
        self.assertEqual(results[0]["content"], "JS:M3A_TOOL")
        self.assertNotIn("M3A_PARTIAL_2", json.dumps(messages))
        self.assertIn(RECOVERY_TEXT, json.dumps(messages))
        self.provider.release(continuation)
        self.provider.release(resumed)
        _, history = self.event_and_history(recovered, "s", "root", "execution.completed")
        self.assertEqual(history["lastExecution"]["steps"], 3)
        self.assertEqual(sum(message.get("itemID") == "root" for message in history["messages"]), 1)
        self.assertEqual(sum(message.get("role") == "tool" for message in history["messages"]), 1)
        self.assertIn("M3A_PARTIAL_3", json.dumps(history["messages"]))
        self.assertNotIn("M3A_PARTIAL_2", json.dumps(history["messages"]))
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()

    def test_drain_recovery_repeats_original_id_and_preserves_cumulative_delivery(self):
        first = self.agent("--restart-recovery", "managed")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        for item, text in [("one", "first queued item"), ("two", "second queued item"), ("three", "third queued item")]:
            first.command({"id": "enqueue-" + item, "op": "session.enqueue", "sessionID": "s", "itemID": item, "text": text})
        self.assertTrue(first.command({"id": "drain-owner", "op": "session.drain", "sessionID": "s", "maxItems": 2})["ok"])
        first_request = self.provider.next_request()
        self.provider.release(first_request)
        while True:
            event = first.line(timeout=8)
            if event.get("event") == "execution.completed" and event.get("sessionID") == "s" and event.get("itemID") == "one":
                break
        second_request = self.provider.next_request()
        self.assertTrue(self.wait_partial(first, "s", "two")["content"].startswith("M3A_PARTIAL_"))
        first.kill()

        recovered = self.agent("--restart-recovery", "managed")
        starts = []
        while not starts:
            event = recovered.line(timeout=8)
            if event.get("event") == "drain.started" and event.get("sessionID") == "s":
                starts.append(event)
        self.assertEqual(starts[0]["drainID"], "drain-owner")
        resumed = self.provider.next_request()
        self.assertIn("second queued item", json.dumps(resumed["body"]["messages"]))
        self.provider.release(second_request)
        self.provider.release(resumed)
        terminal_events = []
        while not any(event.get("event") == "drain.stopped" and event.get("sessionID") == "s" for event in terminal_events):
            terminal_events.append(recovered.line(timeout=8))
        stopped = next(event for event in terminal_events if event.get("event") == "drain.stopped")
        self.assertEqual(stopped["drainID"], "drain-owner")
        self.assertEqual(stopped["delivered"], 2)
        self.assertEqual(stopped["reason"], "limit")
        history = recovered.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["itemID"], "two")
        self.assertEqual([message["itemID"] for message in history["messages"] if message.get("role") == "user"], ["one", "two"])
        self.assertEqual(history["inbox"][0]["itemID"], "three")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()

    def test_recovery_exhaustion_stops_numeric_id_drain_with_cumulative_delivery(self):
        first = self.agent("--restart-recovery", "managed", "--recovery-max-attempts", "1")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        for item in ("one", "two", "three"):
            first.command({"id": "enqueue-" + item, "op": "session.enqueue", "sessionID": "s", "itemID": item, "text": item})
        self.assertTrue(first.command({"id": 42, "op": "session.drain", "sessionID": "s", "maxItems": 2})["ok"])
        started = first.line(timeout=8)
        while started.get("event") != "drain.started" or started.get("sessionID") != "s":
            started = first.line(timeout=8)
        self.assertEqual(started["drainID"], 42)
        original = self.provider.next_request()
        self.wait_step_delta(first, "s", "one", 1)
        first.kill()

        recovery = self.agent("--restart-recovery", "managed", "--recovery-max-attempts", "1")
        recovery_started = None
        drain_started = None
        while recovery_started is None or drain_started is None:
            event = recovery.line(timeout=8)
            if event.get("event") == "recovery.started" and event.get("sessionID") == "s":
                recovery_started = event
            if event.get("event") == "drain.started" and event.get("sessionID") == "s":
                drain_started = event
        self.assertEqual(recovery_started["attempt"], 1)
        self.assertEqual(recovery_started["itemID"], "one")
        self.assertEqual(drain_started["drainID"], 42)
        abandoned_recovery = self.provider.next_request()
        self.assertEqual(abandoned_recovery["number"], 2)
        self.wait_step_delta(recovery, "s", "one", 2)
        recovery.kill()

        exhausted = self.agent("--restart-recovery", "managed", "--recovery-max-attempts", "1")
        recovery_failure = execution_failure = drain_stopped = None
        while recovery_failure is None or execution_failure is None or drain_stopped is None:
            event = exhausted.line(timeout=8)
            if event.get("event") == "recovery.failed" and event.get("sessionID") == "s":
                recovery_failure = event
            if event.get("event") == "execution.failed" and event.get("sessionID") == "s" and event.get("itemID") == "one":
                execution_failure = event
            if event.get("event") == "drain.stopped" and event.get("sessionID") == "s":
                drain_stopped = event
        self.assertEqual(recovery_failure["attempt"], 2)
        self.assertEqual(recovery_failure["code"], "RECOVERY_EXHAUSTED")
        self.assertEqual(execution_failure["code"], "RECOVERY_EXHAUSTED")
        self.assertEqual(drain_stopped, {"event": "drain.stopped", "sessionID": "s", "drainID": 42,
                                         "reason": "failed", "delivered": 1, "code": "RECOVERY_EXHAUSTED"})
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        history = exhausted.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["status"], "failed")
        self.assertEqual(history["lastExecution"]["itemID"], "one")
        self.assertEqual(history["lastExecution"]["steps"], 2)
        failed_root = history["lastExecution"]
        pending = history["inbox"]
        self.assertEqual([entry["itemID"] for entry in pending], ["two", "three"])
        user_one = [message for message in history["messages"]
                    if message.get("role") == "user" and message.get("itemID") == "one"]
        self.assertEqual(len(user_one), 1)
        exhausted.command({"id": "close", "op": "close"})
        exhausted.wait_exit()

        terminal = self.agent("--restart-recovery", "managed", "--recovery-max-attempts", "1")
        reopened = terminal.command({"id": "history2", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(reopened["lastExecution"], failed_root)
        self.assertEqual(reopened["inbox"], pending)
        self.assertEqual([message for message in reopened["messages"]
                          if message.get("role") == "user" and message.get("itemID") == "one"], user_one)
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        terminal.command({"id": "close", "op": "close"})
        terminal.wait_exit()
        self.provider.release(original)
        self.provider.release(abandoned_recovery)

    def test_near_body_limit_http_drain_id_survives_recovery(self):
        first = None
        recovered = None
        original = None
        resumed = None
        try:
            first = Serve(self.root, self.provider, capture_diagnostics=True)
            self.assertEqual(first.command({"id": "create", "op": "session.create", "sessionID": "s"})[0], 200)
            self.assertEqual(first.command({"id": "enqueue", "op": "session.enqueue", "sessionID": "s", "itemID": "one", "text": "one item"})[0], 200)
            drain_id = "D" * 900000
            command = {"id": drain_id, "op": "session.drain", "sessionID": "s", "maxItems": 1}
            self.assertLess(len(json.dumps(command, separators=(",", ":")).encode()), 1048576)
            drain_status, drain_reply = first.command(command)
            self.assertEqual(drain_status, 200)
            self.assertEqual(drain_reply.get("id"), drain_id)
            self.assertIs(drain_reply.get("ok"), True)
            self.assertIsNone(drain_reply.get("result"))
            started = first.wait_event("drain.started", "s")
            self.assertEqual(started["drainID"], drain_id)
            original = self.provider.next_request()
            first.wait_event("text.delta", "s", "one")
            running_status, running_reply = first.command({"id": "history-before-kill", "op": "session.history", "sessionID": "s"})
            self.assertEqual(running_status, 200)
            self.assertEqual(running_reply.get("id"), "history-before-kill")
            self.assertIs(running_reply.get("ok"), True)
            self.assertEqual(running_reply["result"]["lastExecution"]["status"], "running")
            first.kill()

            recovered = Serve(self.root, self.provider, "--restart-recovery", "managed", capture_diagnostics=True)
            resumed = self.provider.next_request()
            self.provider.release(original)
            self.provider.release(resumed)
            stopped = recovered.wait_event("drain.stopped", "s", timeout=15)
            self.assertEqual(stopped["drainID"], drain_id)
            self.assertEqual(stopped["delivered"], 1)
            self.assertEqual(stopped["reason"], "limit")
            history_status, history_reply = recovered.command({"id": 700, "op": "session.history", "sessionID": "s"})
            self.assertEqual(history_status, 200)
            self.assertEqual(history_reply.get("id"), 700)
            self.assertIs(history_reply.get("ok"), True)
            self.assertEqual(recovered.command({"id": "close", "op": "close"})[0], 200)
            self.assertEqual(recovered.close(), 0)
            recovered = None
        finally:
            if original is not None:
                self.provider.release(original)
            if resumed is not None:
                self.provider.release(resumed)
            for server in (recovered, first):
                if server is None:
                    continue
                if server.proc.poll() is None:
                    server.kill()
                else:
                    server.close()

    def test_promotion_and_physical_request_budgets_survive_recovery(self):
        self.provider.budget_tools = True
        first = self.agent("--restart-recovery", "managed", "--max-steps", "4")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "budget root"})

        promoted = first.line(timeout=8)
        while (promoted.get("event") != "inbox.promoted" or promoted.get("sessionID") != "s"
               or promoted.get("itemID") != "root" or promoted.get("afterStep") != 0):
            promoted = first.line(timeout=8)
        self.assertEqual(promoted["itemIDs"], ["root"])
        promotion_events = [promoted]

        for number in range(1, 125):
            request = self.provider.next_request()
            self.assertEqual(request["number"], number)
            if number % 4 == 0:
                steer = f"steer-{number // 4:02d}"
                self.assertTrue(first.command({"id": "admit-" + steer, "op": "session.steer", "sessionID": "s",
                                               "itemID": steer, "text": "continue budget"})["ok"])
            self.provider.release(request)
            if number % 4 == 0:
                promoted = first.line(timeout=8)
                while True:
                    if (promoted.get("event") == "inbox.promoted" and promoted.get("sessionID") == "s"
                            and promoted.get("itemID") == "root"):
                        self.assertEqual(promoted["afterStep"], number)
                        promotion_events.append(promoted)
                        break
                    promoted = first.line(timeout=8)
                self.assertEqual(promoted["afterStep"], number)
                self.assertEqual(promoted["itemIDs"], [f"steer-{number // 4:02d}"])

        self.assertEqual([event["itemIDs"] for event in promotion_events],
                         [["root"], *[[f"steer-{number:02d}"] for number in range(1, 32)]])

        abandoned = self.provider.next_request()
        self.assertEqual(abandoned["number"], 125)
        first.kill()
        recovered = self.agent("--restart-recovery", "managed", "--max-steps", "4")
        continued = self.provider.next_request()
        self.assertEqual(continued["number"], 126)
        messages = continued["body"]["messages"]
        calls = [call for message in messages if message.get("role") == "assistant" for call in message.get("tool_calls", [])]
        results = [message for message in messages if message.get("role") == "tool"]
        self.assertEqual(len(calls), 93)
        self.assertEqual(len(results), 93)
        self.assertEqual({call["id"] for call in calls}, {message["tool_call_id"] for message in results})
        self.assertIn(RECOVERY_TEXT, json.dumps(messages))
        self.provider.release(continued)
        last = self.provider.next_request()
        self.assertEqual(last["number"], 127)
        self.provider.release(last)
        final = self.provider.next_request()
        self.assertEqual(final["number"], 128)
        root_step = self.wait_step_delta(recovered, "s", "root", 128)
        original_period = root_step["periodID"]
        self.assertTrue(recovered.command({"id": "admit-over-budget", "op": "session.steer", "sessionID": "s",
                                           "itemID": "steer-32", "text": "over budget"})["ok"])
        original_running = recovered.command({"id": "root-snapshot", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(original_running["lastExecution"]["itemID"], "root")
        self.assertEqual(original_running["lastExecution"]["steps"], 128)
        original_tool_pairs = [message for message in original_running["messages"] if message.get("role") == "tool"]
        self.assertEqual(len(original_tool_pairs), 95)
        self.provider.release(final)
        failure = None
        deadline = time.monotonic() + 20
        while failure is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if event.get("event") == "execution.failed" and event.get("sessionID") == "s" and event.get("itemID") == "root":
                failure = event
        self.assertIsNotNone(failure, f"root lifecycle={ [event for event in recovered.received if event.get('sessionID') == 's' and event.get('itemID') == 'root'] }")
        self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
        self.assertEqual(failure["periodID"], original_period)
        self.assertEqual([message["itemID"] for message in original_running["messages"] if message.get("role") == "user"],
                         ["root"] + [f"steer-{n:02d}" for n in range(1, 32)])
        self.assertEqual(len(original_tool_pairs), 95)
        self.assertEqual(original_running["inbox"][-1]["itemID"], "steer-32")
        successor = self.provider.next_request(timeout=10)
        self.assertEqual(successor["number"], 129)
        self.assertEqual(successor["body"]["tool_choice"], "auto")
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "continue budget"
                            for message in successor["body"]["messages"]))
        successor_started = None
        deadline = time.monotonic() + 10
        while successor_started is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if event.get("event") == "execution.started" and event.get("sessionID") == "s" and event.get("itemID") == "steer-32":
                successor_started = event
        self.assertIsNotNone(successor_started, f"successor lifecycle={ [event for event in recovered.received if event.get('sessionID') == 's'] }")
        successor_period = successor_started["periodID"]
        self.assertNotEqual(successor_period, original_period)
        successor_tool = None
        deadline = time.monotonic() + 10
        self.provider.release(successor)
        while successor_tool is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if event.get("event") == "tool.completed" and event.get("sessionID") == "s" and event.get("itemID") == "steer-32" and event.get("step") == 1:
                successor_tool = event
        self.assertIsNotNone(successor_tool)
        for expected_number in range(130, 133):
            request = self.provider.next_request(timeout=10)
            self.assertEqual(request["number"], expected_number)
            self.assertTrue(any(message.get("role") == "user" and message.get("content") == "continue budget"
                                for message in request["body"]["messages"]))
            self.provider.release(request)
        completed = False
        deadline = time.monotonic() + 10
        while not completed and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            completed = event.get("event") == "execution.completed" and event.get("sessionID") == "s" and event.get("itemID") == "steer-32"
        self.assertTrue(completed)
        self.assertEqual(recovered.command({"id": "idle", "op": "session.awaitIdle", "sessionID": "s"})["ok"], True)
        self.assertEqual(self.provider.request_count, 132)
        failure_index = recovered.received.index(failure)
        self.assertFalse(any(event.get("event") in ("text.delta", "tool.completed") and event.get("sessionID") == "s"
                             and event.get("itemID") == "root" and event.get("periodID") == original_period
                             for event in recovered.received[failure_index + 1:]))
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()

    def test_accumulated_output_bound_survives_recovery(self):
        self.provider.large_output = True
        first = self.agent("--restart-recovery", "managed")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "large output"})
        committed_request = self.provider.next_request()
        while True:
            event = first.line(timeout=8)
            if event.get("event") == "text.delta" and event.get("sessionID") == "s" and event.get("itemID") == "root":
                self.assertEqual(len(event["content"]), 40000)
                break
        self.assertTrue(first.command({"id": "steer", "op": "session.steer", "sessionID": "s", "itemID": "continue", "text": "continue"})["ok"])
        self.provider.release(committed_request)
        promoted = first.line(timeout=8)
        while promoted.get("event") != "inbox.promoted":
            promoted = first.line(timeout=8)
        abandoned = self.provider.next_request()
        self.assertEqual(abandoned["number"], 2)
        first.kill()

        recovered = self.agent("--restart-recovery", "managed")
        over_limit = self.provider.next_request()
        self.assertEqual(over_limit["number"], 3)
        failure = None
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if event.get("event") == "execution.failed" and event.get("sessionID") == "s" and event.get("itemID") == "root":
                failure = event
                break
        self.assertIsNotNone(failure)
        self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
        history = recovered.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["status"], "failed")
        self.assertEqual(history["lastExecution"]["steps"], 3)
        assistant_content = [message.get("content", "") for message in history["messages"] if message.get("role") == "assistant"]
        self.assertEqual(assistant_content, ["A" * 40000])
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()

        terminal = self.agent("--restart-recovery", "managed")
        self.assertEqual(terminal.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]["lastExecution"]["status"], "failed")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        terminal.command({"id": "close", "op": "close"})
        terminal.wait_exit()
        self.provider.release(abandoned)
        self.provider.release(over_limit)

    def test_max_steps_allowance_survives_recovery_without_extra_request(self):
        first = self.agent("--restart-recovery", "managed", max_steps="1", tool_policy="none")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "one allowance"})
        original = self.provider.next_request()
        self.wait_step_delta(first, "s", "root", 1)
        first.kill()

        recovered = self.agent("--restart-recovery", "managed", max_steps="1", tool_policy="none")
        failure = None
        while failure is None:
            event = recovered.line(timeout=8)
            if event.get("event") == "execution.failed" and event.get("sessionID") == "s" and event.get("itemID") == "root":
                failure = event
        self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        history = recovered.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["status"], "failed")
        self.assertEqual(history["lastExecution"]["steps"], 1)
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()

        terminal = self.agent("--restart-recovery", "managed", max_steps="1", tool_policy="none")
        self.assertEqual(terminal.command({"id": "history2", "op": "session.history", "sessionID": "s"})["result"]["lastExecution"]["status"], "failed")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        terminal.command({"id": "close", "op": "close"})
        terminal.wait_exit()
        self.provider.release(original)

    def test_promotion_budget_survives_recovery_and_rejects_user_thirty_three(self):
        self.provider.release_only = True
        first = self.agent("--restart-recovery", "managed", max_steps="4", tool_policy="none", timeout_ms="60000")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt", "op": "session.prompt", "sessionID": "s", "itemID": "root", "text": "root input"})
        first_request = self.provider.next_request()
        self.wait_step_delta(first, "s", "root", 1)
        promoted_ids = [f"promoted-{index:02d}" for index in range(1, 32)]
        for item in promoted_ids:
            self.assertTrue(first.command({"id": "admit-" + item, "op": "session.steer", "sessionID": "s",
                                           "itemID": item, "text": item})["ok"])
        self.provider.release(first_request)
        promotion = first.line(timeout=8)
        while promotion.get("event") != "inbox.promoted" or promotion.get("sessionID") != "s":
            promotion = first.line(timeout=8)
        self.assertEqual(promotion["itemIDs"], promoted_ids)
        self.assertEqual(promotion["afterStep"], 1)
        second_request = self.provider.next_request()
        self.wait_step_delta(first, "s", "root", 2)
        first.kill()

        recovered = self.agent("--restart-recovery", "managed", max_steps="4", tool_policy="none", timeout_ms="60000")
        third_request = self.provider.next_request()
        self.assertEqual(third_request["number"], 3)
        root_step = self.wait_step_delta(recovered, "s", "root", 3)
        original_period = root_step["periodID"]
        provider_inputs = [message["content"] for message in third_request["body"]["messages"] if message.get("role") == "user"]
        self.assertEqual(provider_inputs, ["root input", *promoted_ids])
        original_running = recovered.command({"id": "root-snapshot", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(original_running["lastExecution"]["itemID"], "root")
        self.assertEqual(original_running["lastExecution"]["steps"], 3)
        captured_events = recovered.received
        self.assertTrue(recovered.command({"id": "admit-thirty-three", "op": "session.steer", "sessionID": "s",
                                           "itemID": "user-33", "text": "user 33"})["ok"])
        # The loopback provider gates every response and has already selected its deterministic text response.
        self.provider.release(third_request)
        failure = None
        deadline = time.monotonic() + 20
        while failure is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if event.get("event") == "execution.failed" and event.get("sessionID") == "s" and event.get("itemID") == "root":
                failure = event
        self.assertIsNotNone(failure, f"root lifecycle={ [event for event in recovered.received if event.get('sessionID') == 's' and event.get('itemID') == 'root'] }")
        self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
        self.assertEqual(failure["periodID"], original_period)
        original_settled = None
        deadline = time.monotonic() + 10
        while original_settled is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if (event.get("event") == "execution.period.settled" and event.get("sessionID") == "s"
                    and event.get("periodID") == original_period):
                original_settled = event
        self.assertIsNotNone(original_settled)
        self.assertEqual(original_settled["outcome"], "failed")
        self.assertEqual([message["itemID"] for message in original_running["messages"] if message.get("role") == "user"], ["root", *promoted_ids])
        successor = self.provider.next_request(timeout=10)
        self.assertEqual(successor["number"], 4)
        self.assertEqual(successor["body"]["tool_choice"], "none")
        self.assertIn("user 33", [message["content"] for message in successor["body"]["messages"] if message.get("role") == "user"])
        successor_started = None
        deadline = time.monotonic() + 10
        while successor_started is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if event.get("event") == "execution.started" and event.get("sessionID") == "s" and event.get("itemID") == "user-33":
                successor_started = event
        self.assertIsNotNone(successor_started)
        successor_period = successor_started["periodID"]
        self.assertNotEqual(successor_period, original_period)
        successor_delta = None
        deadline = time.monotonic() + 10
        self.provider.release(successor)
        while successor_delta is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if event.get("event") == "text.delta" and event.get("sessionID") == "s" and event.get("itemID") == "user-33" and event.get("step") == 1:
                successor_delta = event
        self.assertIsNotNone(successor_delta)
        completed = False
        deadline = time.monotonic() + 10
        while not completed and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            completed = event.get("event") == "execution.completed" and event.get("sessionID") == "s" and event.get("itemID") == "user-33"
        self.assertTrue(completed)
        successor_settled = None
        deadline = time.monotonic() + 10
        while successor_settled is None and time.monotonic() < deadline:
            event = recovered.line(timeout=8)
            if (event.get("event") == "execution.period.settled" and event.get("sessionID") == "s"
                    and event.get("periodID") == successor_period):
                successor_settled = event
        self.assertIsNotNone(successor_settled)
        self.assertEqual(successor_settled["outcome"], "succeeded")
        self.assertEqual(recovered.command({"id": "idle", "op": "session.awaitIdle", "sessionID": "s"})["ok"], True)
        self.assertEqual(self.provider.request_count, 4)
        successor_promotions = [event for event in captured_events
                                if event.get("event") == "inbox.promoted" and event.get("sessionID") == "s"
                                and event.get("itemID") == "user-33" and event.get("periodID") == successor_period]
        self.assertEqual(len(successor_promotions), 1)
        self.assertEqual((successor_promotions[0]["itemIDs"], successor_promotions[0]["afterStep"]), (["user-33"], 0))
        completed_history = recovered.command({"id": "after-successor", "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(completed_history["lastExecution"]["steps"], 1)
        self.assertEqual([message["itemID"] for message in completed_history["messages"] if message.get("role") == "user"],
                         ["root", *promoted_ids, "user-33"])
        self.assertFalse(any(event.get("event") == "inbox.promoted" and event.get("sessionID") == "s"
                             and event.get("itemID") == "root" and event.get("periodID") == original_period
                             and "user-33" in event.get("itemIDs", []) for event in recovered.received))
        self.assertFalse(any(event.get("event") in ("text.delta", "tool.completed") and event.get("sessionID") == "s"
                             and event.get("itemID") == "root" and event.get("periodID") == original_period
                             and event.get("step", 0) > 3 for event in recovered.received))
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()
        self.provider.release(second_request)
        self.provider.release(first_request)

    def test_recovery_notice_exact_history_array_limit(self):
        def run_boundary(root, session, target_size):
            first = Agent(root, self.provider, "--restart-recovery", "managed")
            first.command({"id": "create", "op": "session.create", "sessionID": session})
            full_text = "x" * 65536
            for index in range(1, 8):
                item = f"large-{index}"
                first.command({"id": "prompt-" + item, "op": "session.prompt", "sessionID": session, "itemID": item, "text": full_text})
                response = self.provider.next_request()
                self.provider.release(response)
                _, history = self.event_and_history(first, session, item, "execution.completed")

            item = "boundary-root"
            next_seq = history["messages"][-1]["seq"] + 1

            def array_size(text, notice):
                messages = list(history["messages"])
                messages.append({"seq": next_seq, "role": "user", "content": text, "itemID": item})
                if notice:
                    messages.append({"seq": next_seq + 1, "role": "system", "content": RECOVERY_TEXT})
                return len(json.dumps(messages, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

            low, high = 1, 65536
            while low < high:
                middle = (low + high + 1) // 2
                if array_size("x" * middle, True) <= target_size:
                    low = middle
                else:
                    high = middle - 1
            text = "x" * low
            self.assertEqual(array_size(text, True), target_size)
            self.assertLessEqual(array_size(text, False), 524288)

            first.command({"id": "prompt-boundary", "op": "session.prompt", "sessionID": session, "itemID": item, "text": text})
            original = self.provider.next_request()
            self.wait_partial(first, session, item)
            first.kill()

            recovered = Agent(root, self.provider, "--restart-recovery", "managed")
            if target_size == 524288:
                request = self.provider.next_request()
                self.assertIn(RECOVERY_TEXT, json.dumps(request["body"]["messages"]))
                history = recovered.command({"id": "history-boundary", "op": "session.history", "sessionID": session})["result"]
                self.assertEqual(len(json.dumps(history["messages"], ensure_ascii=False, separators=(",", ":")).encode("utf-8")), 524288)
                self.assertEqual(history["messages"][-1], {"seq": next_seq + 1, "role": "system", "content": RECOVERY_TEXT})
                recovered.command({"id": "interrupt", "op": "session.interrupt", "sessionID": session})
                self.event_and_history(recovered, session, item, "execution.interrupted")
                recovered.command({"id": "close", "op": "close"})
                recovered.wait_exit()
                self.provider.release(request)
            else:
                failure = None
                lifecycle = []
                deadline = time.monotonic() + 20
                while failure is None and time.monotonic() < deadline:
                    event = recovered.line(timeout=8)
                    if event.get("event") in ("execution.period.started", "execution.period.settled", "execution.failed"):
                        lifecycle.append(event)
                    if event.get("event") == "execution.failed" and event.get("sessionID") == session and event.get("itemID") == item:
                        failure = event
                self.assertIsNotNone(failure, f"public lifecycle={lifecycle}")
                self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
                with self.assertRaises(queue.Empty):
                    self.provider.requests.get(timeout=0.3)
                after = recovered.command({"id": "history-overflow", "op": "session.history", "sessionID": session})["result"]
                self.assertEqual(after["lastExecution"]["status"], "failed")
                self.assertEqual(after["lastExecution"]["steps"], 1)
                self.assertEqual(after["messages"][-1], {"seq": next_seq, "role": "user", "content": text, "itemID": item})
                self.assertNotIn(RECOVERY_TEXT, json.dumps(after["messages"]))
                recovered.command({"id": "close", "op": "close"})
                recovered.wait_exit()
                reopened = Agent(root, self.provider, "--restart-recovery", "managed")
                reopened_history = reopened.command({"id": "inert-overflow", "op": "session.history", "sessionID": session})["result"]
                self.assertEqual(reopened_history["lastExecution"]["status"], "failed")
                with self.assertRaises(queue.Empty):
                    self.provider.requests.get(timeout=0.3)
                reopened.command({"id": "close-inert", "op": "close"})
                reopened.wait_exit()
            self.provider.release(original)

        run_boundary(self.root, "exact", 524288)
        run_boundary(self.other_root("history-plus-one"), "overflow", 524289)

    def test_completion_resets_recovery_attempts_for_next_busy_period(self):
        first = self.agent("--restart-recovery", "managed")
        first.command({"id": "create", "op": "session.create", "sessionID": "s"})
        first.command({"id": "prompt-1", "op": "session.prompt", "sessionID": "s", "itemID": "root-1", "text": "first period"})
        initial = self.provider.next_request()
        self.wait_partial(first, "s", "root-1")
        first.kill()

        recovered = self.agent("--restart-recovery", "managed")
        first_recovery = self.provider.next_request()
        self.provider.release(initial)
        self.provider.release(first_recovery)
        _, history = self.event_and_history(recovered, "s", "root-1", "execution.completed")
        self.assertEqual(history["lastExecution"]["steps"], 2)
        recovered.command({"id": "close", "op": "close"})
        recovered.wait_exit()

        reopened = self.agent("--restart-recovery", "managed")
        self.assertEqual(reopened.command({"id": "history", "op": "session.history", "sessionID": "s"})["result"]["lastExecution"]["status"], "completed")
        with self.assertRaises(queue.Empty):
            self.provider.requests.get(timeout=0.3)
        reopened.command({"id": "prompt-2", "op": "session.prompt", "sessionID": "s", "itemID": "root-2", "text": "second period"})
        second_initial = self.provider.next_request()
        self.wait_partial(reopened, "s", "root-2")
        reopened.kill()

        second_recovery = self.agent("--restart-recovery", "managed")
        started = None
        while started is None:
            event = second_recovery.line(timeout=8)
            if event.get("event") == "recovery.started" and event.get("sessionID") == "s" and event.get("itemID") == "root-2":
                started = event
        self.assertEqual(started["attempt"], 1)
        request = self.provider.next_request()
        self.provider.release(second_initial)
        self.provider.release(request)
        _, history = self.event_and_history(second_recovery, "s", "root-2", "execution.completed")
        self.assertEqual(history["lastExecution"]["steps"], 2)
        self.assertEqual([message["itemID"] for message in history["messages"] if message.get("role") == "user"], ["root-1", "root-2"])
        second_recovery.command({"id": "close", "op": "close"})
        second_recovery.wait_exit()


if __name__ == "__main__":
    unittest.main()
