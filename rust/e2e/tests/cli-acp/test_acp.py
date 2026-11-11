import hashlib
import json
import os
import queue
import select
import subprocess
import threading
import time
import unittest
import warnings
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import test_mcp_list


class LocalProvider(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, artifact_dir, on_change):
        super().__init__(("127.0.0.1", 0), ProviderHandler)
        self.artifact_dir = artifact_dir
        self.on_change = on_change
        self.requests = []
        self.request_lock = threading.Lock()
        self.barriers = {}
        self.handlers = 0
        self.closed_handlers = 0
        self.listener_stopped = False
        self.cleanup_errors = []

    def record_request(self, method, path, body):
        with self.request_lock:
            number = len(self.requests) + 1
            kind = self.classify(body)
            name = f"acp-private-provider-body-{number:02d}.json"
            (self.artifact_dir / name).write_bytes(body)
            record = {
                "number": number,
                "method": method,
                "path": path,
                "kind": kind,
                "body_sha256": hashlib.sha256(body).hexdigest(),
                "private_body": name,
                "milestones": [],
                "handler_closed": False,
            }
            self.requests.append(record)
            self.barriers[number] = {"first_flushed": threading.Event(), "release": threading.Event()}
        self.on_change()
        return number, kind

    @staticmethod
    def classify(body):
        try:
            payload = json.loads(body)
            users = [message for message in payload.get("messages", []) if message.get("role") == "user"]
            if not users:
                return "UNKNOWN"
            content = users[-1].get("content", "")
            if isinstance(content, list):
                text = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
            else:
                text = str(content)
            return next((kind for kind in ("SUCCESS", "CANCEL", "AFTER_CANCEL", "DISCONNECT") if f"ACP_{kind}_INPUT" in text), "UNKNOWN")
        except (TypeError, ValueError):
            return "UNKNOWN"

    def milestone(self, number, name):
        with self.request_lock:
            self.requests[number - 1]["milestones"].append(name)
        self.on_change()
        if name == "first_flushed":
            self.barriers[number]["first_flushed"].set()

    def wait_first(self, number, timeout):
        return self.barriers[number]["first_flushed"].wait(timeout)

    def release(self, number):
        self.barriers[number]["release"].set()

    def release_all(self):
        for barrier in self.barriers.values():
            barrier["release"].set()

    def wait_release(self, number, timeout=15):
        return self.barriers[number]["release"].wait(timeout)

    def wait_handler_closed(self, number, timeout=2):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with self.request_lock:
                if self.requests[number - 1]["handler_closed"]:
                    return True
            time.sleep(0.01)
        return False

    def snapshot(self):
        with self.request_lock:
            return json.loads(json.dumps(self.requests))

    def handler_started(self):
        with self.request_lock:
            self.handlers += 1

    def handler_finished(self, number=None):
        with self.request_lock:
            self.closed_handlers += 1
            if number is not None:
                self.requests[number - 1]["handler_closed"] = True
                self.requests[number - 1]["milestones"].append("handler_closed")
        self.on_change()


class ProviderHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def do_POST(self):
        self.handle_request("POST")

    def do_GET(self):
        self.handle_request("GET")

    def handle_request(self, method):
        self.server.handler_started()
        number = None
        try:
            body = self.rfile.read(int(self.headers.get("Content-Length", "0"))) if method == "POST" else b""
            number, kind = self.server.record_request(method, self.path, body)
            if method != "POST" or self.path != "/v1/chat/completions" or kind == "UNKNOWN":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            first, last = {
                "SUCCESS": ("ACP_SUCCESS_FIRST ", "ACP_SUCCESS_LAST"),
                "CANCEL": ("ACP_CANCEL_FIRST ", "ACP_CANCEL_LAST"),
                "AFTER_CANCEL": ("ACP_AFTER_CANCEL_FIRST ", "ACP_AFTER_CANCEL_LAST"),
                "DISCONNECT": ("ACP_DISCONNECT_FIRST ", "ACP_DISCONNECT_LAST"),
            }[kind]
            self.wfile.write(self.event({"role": "assistant"}))
            self.wfile.write(self.event({"content": first}))
            self.wfile.flush()
            self.server.milestone(number, "first_flushed")
            if kind in ("CANCEL", "DISCONNECT"):
                if not self.server.wait_release(number):
                    with self.server.request_lock:
                        self.server.requests[number - 1]["milestones"].append("barrier_timeout")
                    self.server.on_change()
                    return
                self.server.milestone(number, "released")
                return
            self.wfile.write(self.event({"content": last}))
            self.wfile.flush()
            self.server.milestone(number, "last_flushed")
            self.wfile.write(self.event({}, finish_reason="stop", usage={"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}))
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            self.server.milestone(number, "complete")
        except (BrokenPipeError, ConnectionResetError, OSError, ValueError):
            if number is not None:
                self.server.milestone(number, "client_closed")
        finally:
            self.server.handler_finished(number)

    @staticmethod
    def event(delta, finish_reason=None, usage=None):
        payload = {
            "id": "chatcmpl-owned-acp",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": "local",
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        if usage is not None:
            payload["usage"] = usage
        return b"data: " + json.dumps(payload, separators=(",", ":")).encode() + b"\n\n"


class ACPClient:
    MAX_FRAME_BYTES = 1_048_576

    def __init__(self, process, record_raw, record_frame):
        self.process = process
        self.record_raw = record_raw
        self.record_frame = record_frame
        self.events = queue.Queue()
        self.pending = []
        self.received = []
        self.reader_errors = []
        self.expected_stdout_close = False
        self.reader_closure = None
        self.stdout_reader_end = None
        self.stdout_close_intent = False
        self.stdout_close_started_monotonic = None
        self.partial_stdout_bytes = 0
        self.stderr_bytes = bytearray()
        self.stderr_errors = []
        self.transcript_lock = threading.Lock()
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.stderr_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self.reader.start()
        self.stderr_reader.start()

    def _read_stdout(self):
        fd = self.process.stdout.fileno()
        buffered = bytearray()
        try:
            while True:
                try:
                    ready, _, _ = select.select([fd], [], [], 0.25)
                except (OSError, ValueError):
                    if self.expected_stdout_close:
                        self.reader_closure = "owned-close"
                        self.stdout_reader_end = "owned-close-read-stop"
                        self.events.put(None)
                        return
                    raise
                if not ready:
                    continue
                try:
                    block = os.read(fd, 65_536)
                except (OSError, ValueError):
                    if self.expected_stdout_close:
                        self.reader_closure = "owned-close"
                        self.stdout_reader_end = "owned-close-read-stop"
                        self.events.put(None)
                        return
                    raise
                if not block:
                    if buffered:
                        self.record_raw("stdout-partial", bytes(buffered))
                        self.partial_stdout_bytes = len(buffered)
                        if not self.expected_stdout_close:
                            self.reader_errors.append("stdout ended without LF")
                    self.stdout_reader_end = "eof"
                    self.events.put(None)
                    return
                buffered.extend(block)
                while b"\n" in buffered:
                    end = buffered.index(b"\n") + 1
                    line = bytes(buffered[:end])
                    del buffered[:end]
                    if len(line) > self.MAX_FRAME_BYTES:
                        raise ValueError("ACP JSONL frame exceeded size limit")
                    self.record_raw("stdout", line)
                    frame = json.loads(line)
                    if not isinstance(frame, dict) or frame.get("jsonrpc") != "2.0" or not ("method" in frame or "id" in frame):
                        raise ValueError("invalid JSON-RPC 2.0 frame")
                    self.record_frame(frame)
                    self.received.append(frame)
                    self.events.put(frame)
                if len(buffered) > self.MAX_FRAME_BYTES:
                    raise ValueError("ACP JSONL frame exceeded size limit")
        except (OSError, ValueError, json.JSONDecodeError) as error:
            if buffered:
                self.partial_stdout_bytes = len(buffered)
                self.record_raw("stdout-partial", bytes(buffered))
            self.reader_errors.append(type(error).__name__)
            self.stdout_reader_end = "error"
            self.events.put(None)

    def _read_stderr(self):
        fd = self.process.stderr.fileno()
        try:
            while True:
                ready, _, _ = select.select([fd], [], [], 0.25)
                if not ready:
                    continue
                block = os.read(fd, 65_536)
                if not block:
                    return
                self.stderr_bytes.extend(block)
                self.record_raw("stderr", block)
        except OSError as error:
            self.stderr_errors.append(type(error).__name__)

    def send(self, value):
        raw = json.dumps(value, separators=(",", ":")).encode() + b"\n"
        self.record_raw("stdin", raw)
        self.process.stdin.write(raw)
        self.process.stdin.flush()

    def _receive(self, timeout):
        try:
            frame = self.events.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError("timed out waiting for ACP JSONL frame")
        if frame is None:
            raise AssertionError("ACP stdout ended before the expected response")
        return frame

    def response(self, request_id, timeout=90):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            frame = self._receive(max(0.01, end - time.monotonic()))
            if frame.get("id") == request_id:
                if frame.get("jsonrpc") != "2.0" or not ("result" in frame or "error" in frame):
                    raise AssertionError("invalid JSON-RPC response frame")
                return frame
            self.pending.append(frame)
        raise AssertionError("timed out waiting for ACP response")

    def request(self, request_id, method, params, timeout=90):
        self.send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        return self.response(request_id, timeout)

    def request_collect(self, request_id, method, params, timeout=90):
        self.send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        frames = []
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            frame = self._receive(max(0.01, end - time.monotonic()))
            if frame.get("id") == request_id:
                if frame.get("jsonrpc") != "2.0" or not ("result" in frame or "error" in frame):
                    raise AssertionError("invalid JSON-RPC response frame")
                return frame, frames
            if frame.get("id") is not None:
                self.pending.append(frame)
                continue
            frames.append(frame)
        raise AssertionError("timed out waiting for ACP operation completion")

    def assert_pending(self, request_id, duration=0.15):
        for frame in self.pending:
            if frame.get("id") == request_id:
                raise AssertionError("ACP prompt response arrived before provider barrier action")
        end = time.monotonic() + duration
        while time.monotonic() < end:
            try:
                frame = self.events.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                return
            if frame is None:
                raise AssertionError("ACP stdout ended before barrier action")
            if frame.get("id") == request_id:
                raise AssertionError("ACP prompt response arrived before provider barrier action")
            self.pending.append(frame)

    def discard_buffered_session_updates(self):
        retained = []
        for frame in self.pending:
            if frame.get("method") != "session/update":
                retained.append(frame)
        self.pending = retained
        while True:
            try:
                frame = self.events.get_nowait()
            except queue.Empty:
                return
            if frame is not None and frame.get("method") != "session/update":
                self.pending.append(frame)

    def answer_text(self, session_id, expected, timeout=90):
        return self.message_text(session_id, "agent_message_chunk", expected, timeout)

    def message_text(self, session_id, update_kind, expected, timeout=90):
        chunks = {}
        frames = self.pending
        self.pending = []
        for frame in frames:
            if frame.get("id") is not None:
                self.pending.append(frame)
                continue
            if self._text_kind(frame, session_id) != update_kind:
                self.pending.append(frame)
                continue
            self._collect_text(frame, session_id, update_kind, chunks)
        if expected in ("".join(parts) for parts in chunks.values()):
            return next(message_id for message_id, parts in chunks.items() if "".join(parts) == expected)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            frame = self._receive(max(0.01, end - time.monotonic()))
            if frame.get("id") is not None:
                self.pending.append(frame)
                continue
            if self._text_kind(frame, session_id) != update_kind:
                self.pending.append(frame)
                continue
            message_id = self._collect_text(frame, session_id, update_kind, chunks)
            if message_id is not None and "".join(chunks[message_id]) == expected:
                return message_id
        raise AssertionError("timed out waiting for expected ACP answer text")

    @staticmethod
    def _text_kind(frame, session_id):
        if frame.get("method") != "session/update":
            return None
        params = frame.get("params", {})
        if params.get("sessionId") != session_id:
            return None
        return params.get("update", {}).get("sessionUpdate")

    @staticmethod
    def _collect_text(frame, session_id, update_kind, chunks):
        if frame.get("method") != "session/update":
            return None
        params = frame.get("params", {})
        update = params.get("update", {})
        if params.get("sessionId") != session_id or update.get("sessionUpdate") != update_kind:
            return None
        message_id = update.get("messageId")
        chunks.setdefault(message_id, []).append(update.get("content", {}).get("text", ""))
        return message_id

class TestACP(unittest.TestCase):
    def setUp(self):
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(lambda: self.assertTrue(self.inner.doCleanups()))
        self.inner.setUp()
        self.inner.profile_roots = {"empty": self.inner.root / "project"}
        self.inner.bootstrap = self.inner.profile_roots["empty"]
        self.inner._configure_environment()
        self.inner._install_runtime()
        self.artifact_dir = Path(self.inner.artifact_dir)
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        self.public_evidence_path = self.artifact_dir / "acp-public-evidence.json"
        self.evidence = self.inner.evidence
        self.evidence["acp"] = {
            "operations": [],
            "frames": [],
            "lifecycles": [],
            "provider_requests": [],
            "private_artifacts": {},
            "harness_warnings": [],
            "cleanup": [],
            "public_evidence_path": str(self.public_evidence_path),
        }
        self.evidence_lock = threading.RLock()
        self.transcript_lock = threading.Lock()
        self.stream_close_attempts = set()
        self.stream_close_results = {}
        self._save_evidence()

    def _save_evidence(self):
        with self.evidence_lock:
            self.public_evidence_path.write_text(json.dumps(self.evidence, indent=2) + "\n", encoding="utf-8")
            self.inner._save_evidence()

    def _private_bytes(self, name, data):
        path = self.artifact_dir / name
        path.write_bytes(data)
        self.evidence["acp"]["private_artifacts"][name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        self._save_evidence()
        return path

    def _record_raw(self, lifecycle, direction, data):
        with self.transcript_lock:
            with (self.artifact_dir / f"acp-private-{lifecycle}-transcript.bin").open("ab") as output:
                output.write(direction.encode() + b" " + str(len(data)).encode() + b"\n" + data)

    def _record_frame(self, lifecycle, frame):
        with self.evidence_lock:
            self.evidence["acp"]["frames"].append({
                "lifecycle": lifecycle,
                "jsonrpc": frame.get("jsonrpc"),
                "id": frame.get("id"),
                "method": frame.get("method"),
                "sessionId": frame.get("params", {}).get("sessionId") if isinstance(frame.get("params"), dict) else None,
                "sha256": hashlib.sha256(json.dumps(frame, separators=(",", ":")).encode()).hexdigest(),
            })
        self._save_evidence()

    def _record_provider_change(self):
        with self.evidence_lock:
            self.evidence["acp"]["provider_requests"] = self.provider.snapshot()
        self._save_evidence()

    def _record_operation(self, name, result):
        private_name = f"acp-private-operation-{name}.json"
        private_bytes = json.dumps(result, indent=2, default=str).encode()
        self._private_bytes(private_name, private_bytes)
        projection = {key: result.get(key) for key in ("process_started", "exit", "timed_out", "reaped", "signal", "elapsed_seconds", "completed_monotonic", "completed_at_utc") if key in result}
        for stream in ("stdout", "stderr"):
            if stream in result:
                data = result[stream].encode() if isinstance(result[stream], str) else bytes(result[stream])
                projection[f"{stream}_bytes"] = len(data)
                projection[f"{stream}_sha256"] = hashlib.sha256(data).hexdigest()
        projection["private_result"] = private_name
        with self.evidence_lock:
            self.evidence["acp"]["operations"].append({"name": name, **projection})
        self._save_evidence()

    def test_finite_acp_reference(self):
        source_preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        status = self.inner._run(source_preflight, cwd=self.inner.bootstrap, timeout=90)
        self._record_operation("source_status", status)
        self.assertEqual(status["exit"], 0)
        self.assertEqual(status["stdout"], "stopped\n")
        self.assertEqual(status["stderr"], "")

        command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        version = self.inner._run(command + ["--version"], cwd=self.inner.bootstrap, timeout=30)
        self._record_operation("version", version)
        self.assertEqual(version["exit"], 0)
        self.assertEqual(version["stdout"], "opencode vlocal\n")
        self.assertEqual(version["stderr"], "")

        env = dict(self.inner.environment)
        self.assertEqual(env.get("OPENCODE_DISABLE_MODELS_FETCH"), "1")
        config_dir = Path(env["OPENCODE_CONFIG_DIR"])
        config_dir.mkdir(parents=True, exist_ok=True)
        model_path = self.inner.root / "models.json"
        model_bytes = b"{}\n"
        model_path.write_bytes(model_bytes)
        env["OPENCODE_MODELS_PATH"] = str(model_path.resolve())
        self.provider = LocalProvider(self.artifact_dir, self._record_provider_change)
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.addCleanup(self._stop_provider)
        self.provider_thread.start()
        config = {
            "model": "rooth/local",
            "default_agent": "rooth",
            "compaction": {"auto": False},
            "agents": {
                "rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 1},
                "title": {"disabled": True},
            },
            "providers": {
                "rooth": {
                    "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"apiKey": "synthetic-rooth-key", "baseURL": f"http://127.0.0.1:{self.provider.server_port}/v1", "transport": "http"},
                    "models": {"local": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}},
                }
            },
        }
        config_bytes = (json.dumps(config, indent=2) + "\n").encode()
        config_path = config_dir / "opencode.json"
        config_path.write_bytes(config_bytes)
        self._private_bytes("acp-private-provider-config.json", config_bytes)
        model_hash = hashlib.sha256(model_bytes).hexdigest()
        config_hash = hashlib.sha256(config_bytes).hexdigest()
        self.evidence["acp"].update({"catalog_sha256": model_hash, "provider_config_sha256": config_hash})
        self._save_evidence()

        self.assertEqual(len(self.provider.snapshot()), 0)
        lifecycle_a, session_a = self._start_lifecycle("A", command, env, expected_count=0)
        self._assert_config_options(lifecycle_a)
        client_a = lifecycle_a["client"]

        client_a.send({"jsonrpc": "2.0", "id": 3, "method": "session/prompt", "params": {"sessionId": session_a, "prompt": [{"type": "text", "text": "ACP_SUCCESS_INPUT"}]}})
        success_deadline = time.monotonic() + 90
        success = client_a.response(3, max(0.01, success_deadline - time.monotonic()))
        self._assert_prompt_response(success, 3, "end_turn", {"inputTokens": 10, "outputTokens": 4, "totalTokens": 14})
        success_id = client_a.answer_text(session_a, "ACP_SUCCESS_FIRST ACP_SUCCESS_LAST", max(0.01, success_deadline - time.monotonic()))

        client_a.send({"jsonrpc": "2.0", "id": 4, "method": "session/prompt", "params": {"sessionId": session_a, "prompt": [{"type": "text", "text": "ACP_CANCEL_INPUT"}]}})
        cancel_deadline = time.monotonic() + 15
        cancel_index = self._wait_request("CANCEL", max(0.01, cancel_deadline - time.monotonic()))
        self.assertTrue(self.provider.wait_first(cancel_index, max(0.01, cancel_deadline - time.monotonic())))
        client_a.assert_pending(4, 0.15)
        client_a.send({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": session_a}})
        cancelled = client_a.response(4, max(0.01, cancel_deadline - time.monotonic()))
        self._assert_prompt_response(cancelled, 4, "cancelled", None)
        self.provider.release(cancel_index)
        cancel_id = client_a.answer_text(session_a, "ACP_CANCEL_FIRST ", max(0.01, cancel_deadline - time.monotonic()))
        self.assertTrue(self.provider.wait_handler_closed(cancel_index, max(0.01, cancel_deadline - time.monotonic())))

        client_a.send({"jsonrpc": "2.0", "id": 5, "method": "session/prompt", "params": {"sessionId": session_a, "prompt": [{"type": "text", "text": "ACP_AFTER_CANCEL_INPUT"}]}})
        after_deadline = time.monotonic() + 90
        after_cancel = client_a.response(5, max(0.01, after_deadline - time.monotonic()))
        self._assert_prompt_response(after_cancel, 5, "end_turn", {"inputTokens": 10, "outputTokens": 4, "totalTokens": 14})
        after_cancel_id = client_a.answer_text(session_a, "ACP_AFTER_CANCEL_FIRST ACP_AFTER_CANCEL_LAST", max(0.01, after_deadline - time.monotonic()))

        listing = client_a.request(6, "session/list", {"cwd": str(self.inner.bootstrap)})
        self.assertNotIn("error", listing)
        self.assertIn(session_a, [item.get("sessionId") for item in listing["result"].get("sessions", [])])
        self.assertEqual([item["kind"] for item in self.provider.snapshot()], ["SUCCESS", "CANCEL", "AFTER_CANCEL"])

        client_a.discard_buffered_session_updates()
        load, replay_frames = client_a.request_collect(7, "session/load", {"cwd": str(self.inner.bootstrap), "sessionId": session_a, "mcpServers": []})
        self.assertNotIn("error", load)
        replay = self._aggregate_replay(replay_frames, session_a, [
            ("user_message_chunk", "ACP_SUCCESS_INPUT"),
            ("agent_message_chunk", "ACP_SUCCESS_FIRST ACP_SUCCESS_LAST"),
            ("user_message_chunk", "ACP_CANCEL_INPUT"),
            ("agent_message_chunk", "ACP_CANCEL_FIRST "),
            ("user_message_chunk", "ACP_AFTER_CANCEL_INPUT"),
            ("agent_message_chunk", "ACP_AFTER_CANCEL_FIRST ACP_AFTER_CANCEL_LAST"),
        ])
        self.assertEqual([item[2] for item in replay if item[0] == "agent_message_chunk"], [success_id, cancel_id, after_cancel_id])
        self.assertEqual([item["kind"] for item in self.provider.snapshot()], ["SUCCESS", "CANCEL", "AFTER_CANCEL"])
        closed = client_a.request(8, "session/close", {"sessionId": session_a}, timeout=10)
        self.assertEqual(closed.get("result"), {})
        self._finish_lifecycle(lifecycle_a, graceful=True)

        self.assertEqual([item["kind"] for item in self.provider.snapshot()], ["SUCCESS", "CANCEL", "AFTER_CANCEL"])
        lifecycle_b, session_b = self._start_lifecycle("B", command, env, expected_count=3)
        self._assert_config_options(lifecycle_b)
        client_b = lifecycle_b["client"]
        client_b.send({"jsonrpc": "2.0", "id": 3, "method": "session/prompt", "params": {"sessionId": session_b, "prompt": [{"type": "text", "text": "ACP_DISCONNECT_INPUT"}]}})
        disconnect_deadline = time.monotonic() + 90
        disconnect_index = self._wait_request("DISCONNECT", max(0.01, disconnect_deadline - time.monotonic()))
        self.assertTrue(self.provider.wait_first(disconnect_index, max(0.01, disconnect_deadline - time.monotonic())))
        client_b.assert_pending(3, 0.15)
        self._finish_lifecycle(lifecycle_b, graceful=False)
        self.provider.release(disconnect_index)
        self.assertTrue(self.provider.wait_handler_closed(disconnect_index, 2))

        self._assert_process_result(lifecycle_a, 0, "", False)
        self._assert_process_result(lifecycle_b, 0, "", True)
        self.assertEqual([item["kind"] for item in self.provider.snapshot()], ["SUCCESS", "CANCEL", "AFTER_CANCEL", "DISCONNECT"])
        self.assertTrue(all(item["method"] == "POST" and item["path"] == "/v1/chat/completions" for item in self.provider.snapshot()))
        self.assertEqual(self.provider.snapshot()[0]["milestones"], ["first_flushed", "last_flushed", "complete", "handler_closed"])
        self.assertEqual(self.provider.snapshot()[2]["milestones"], ["first_flushed", "last_flushed", "complete", "handler_closed"])
        self.assertEqual(self.provider.snapshot()[1]["milestones"], ["first_flushed", "released", "handler_closed"])
        self.assertEqual(self.provider.snapshot()[3]["milestones"], ["first_flushed", "released", "handler_closed"])
        self.assertEqual(hashlib.sha256(model_path.read_bytes()).hexdigest(), model_hash)
        self.assertEqual(hashlib.sha256(config_path.read_bytes()).hexdigest(), config_hash)
        self.evidence["acp"]["final_hashes_unchanged"] = True
        self._save_evidence()

    def _start_lifecycle(self, name, command, base_env, expected_count):
        self.assertEqual(len(self.provider.snapshot()), expected_count)
        env = dict(base_env)
        transcript = self.artifact_dir / f"acp-private-{name.lower()}-transcript.bin"
        transcript.write_bytes(b"")
        process_argv = command + ["acp"]
        started_at = time.monotonic()
        process = subprocess.Popen(process_argv, cwd=self.inner.bootstrap, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        lifecycle = {
            "name": name,
            "argv": process_argv,
            "cwd": str(self.inner.bootstrap),
            "pid": process.pid,
            "process_started": True,
            "started_monotonic": started_at,
            "process": process,
            "received": [],
            "transcript": transcript,
        }
        self.evidence["acp"]["lifecycles"].append({key: lifecycle[key] for key in ("name", "argv", "cwd", "pid", "process_started", "started_monotonic")})
        self.addCleanup(self._cleanup_lifecycle, lifecycle)
        self._save_evidence()

        def record_raw(direction, data):
            self._record_raw(name.lower(), direction, data)

        def record_frame(frame):
            lifecycle["received"].append(frame)
            self._record_frame(name, frame)

        client = ACPClient(process, record_raw, record_frame)
        lifecycle["client"] = client
        client.send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1, "clientInfo": {"name": "owned-acp-client", "version": "1"}, "clientCapabilities": {}}})
        startup_deadline = started_at + 90
        initialized = client.response(1, max(0.01, startup_deadline - time.monotonic()))
        self.assertNotIn("error", initialized)
        result = initialized["result"]
        self.assertEqual(result.get("protocolVersion"), 1)
        self.assertEqual(result.get("agentInfo", {}).get("name"), "OpenCode")
        self.assertEqual(result.get("agentInfo", {}).get("version"), "local")
        capabilities = result.get("agentCapabilities", {})
        self.assertTrue(capabilities.get("loadSession"))
        self.assertTrue(capabilities.get("promptCapabilities", {}).get("embeddedContext"))
        self.assertTrue(capabilities.get("promptCapabilities", {}).get("image"))
        self.assertTrue(capabilities.get("mcpCapabilities", {}).get("http"))
        self.assertFalse(capabilities.get("mcpCapabilities", {}).get("sse"))
        self.assertEqual(capabilities.get("sessionCapabilities", {}).get("close"), {})
        created = client.request(2, "session/new", {"cwd": str(self.inner.bootstrap), "mcpServers": []}, timeout=max(0.01, startup_deadline - time.monotonic()))
        self.assertNotIn("error", created)
        session_id = created["result"]["sessionId"]
        lifecycle["session_new"] = created["result"]
        self.assertEqual(len(self.provider.snapshot()), expected_count)
        return lifecycle, session_id

    def _assert_config_options(self, lifecycle):
        options = lifecycle["session_new"].get("configOptions", [])
        model = next((item for item in options if item.get("id") == "model"), None)
        mode = next((item for item in options if item.get("id") == "mode"), None)
        self.assertIsNotNone(model)
        self.assertEqual(model.get("type"), "select")
        self.assertEqual(model.get("category"), "model")
        self.assertEqual(model.get("currentValue"), "rooth/local")
        self.assertIn("rooth/local", [item if isinstance(item, str) else item.get("value") for item in model.get("options", [])])
        self.assertIsNotNone(mode)
        self.assertEqual(mode.get("type"), "select")
        self.assertEqual(mode.get("currentValue"), "rooth")
        self.assertIn("rooth", [item if isinstance(item, str) else item.get("value") for item in mode.get("options", [])])
        effort = next((item for item in options if item.get("id") == "effort"), None)
        if effort is not None:
            self.assertEqual(effort.get("currentValue"), "default")

    def _assert_prompt_response(self, frame, request_id, stop_reason, usage):
        self.assertEqual(frame.get("jsonrpc"), "2.0")
        self.assertEqual(frame.get("id"), request_id)
        self.assertNotIn("error", frame)
        result = frame["result"]
        self.assertEqual(result.get("stopReason"), stop_reason)
        self.assertEqual(result.get("_meta"), {})
        if usage is None:
            self.assertNotIn("usage", result)
        else:
            self.assertEqual(result.get("usage"), usage)

    def _aggregate_replay(self, frames, session_id, expected):
        groups = []
        by_message = {}
        for frame in frames:
            if frame.get("method") != "session/update":
                continue
            params = frame.get("params", {})
            update = params.get("update", {})
            kind = update.get("sessionUpdate")
            if params.get("sessionId") != session_id or kind not in ("user_message_chunk", "agent_message_chunk"):
                continue
            key = (kind, update.get("messageId"))
            if key not in by_message:
                block = {"kind": kind, "messageId": update.get("messageId"), "text": ""}
                by_message[key] = block
                groups.append(block)
            by_message[key]["text"] += update.get("content", {}).get("text", "")
        actual = [(group["kind"], group["text"], group["messageId"]) for group in groups]
        self.assertEqual([(kind, text) for kind, text, _ in actual], expected)
        return actual

    def _wait_request(self, kind, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            requests = self.provider.snapshot()
            for item in requests:
                if item["kind"] == kind:
                    return item["number"]
            time.sleep(0.01)
        raise AssertionError("timed out waiting for local provider request")

    def _finish_lifecycle(self, lifecycle, graceful):
        process = lifecycle["process"]
        client = lifecycle["client"]
        close_started = time.monotonic()
        lifecycle["pipe_close_started_monotonic"] = close_started
        client.stdout_close_intent = not graceful
        client.stdout_close_started_monotonic = close_started if not graceful else None
        lifecycle_row = next(item for item in self.evidence["acp"]["lifecycles"] if item["name"] == lifecycle["name"])
        lifecycle_row["pipe_close_started_monotonic"] = close_started
        lifecycle_row["stdout_close_intent"] = not graceful
        self._save_evidence()
        if process.stdin and not process.stdin.closed:
            self._close_owned_stream(process.stdin, "stdin")
        if not graceful and process.stdout and not process.stdout.closed:
            client.expected_stdout_close = True
            self._close_owned_stream(process.stdout, "stdout")
        end = close_started + 10
        timed_out = False
        try:
            exit_code = process.wait(timeout=max(0.01, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
            exit_code = None
        cleanup = {"timed_out": timed_out, "terminate_attempted": False, "kill_attempted": False, "reaped": process.poll() is not None}
        if timed_out and process.poll() is None:
            cleanup["terminate_attempted"] = True
            process.terminate()
            try:
                exit_code = process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                cleanup["kill_attempted"] = True
                process.kill()
                exit_code = process.wait(timeout=2)
        cleanup["reaped"] = process.poll() is not None
        client.reader.join(timeout=2)
        client.stderr_reader.join(timeout=2)
        cleanup["reader_joined"] = not client.reader.is_alive()
        cleanup["stderr_reader_joined"] = not client.stderr_reader.is_alive()
        self._close_owned_stream(process.stdout, "stdout")
        self._close_owned_stream(process.stderr, "stderr")
        self._close_owned_stream(process.stdin, "stdin")
        stderr = bytes(client.stderr_bytes)
        self._private_bytes(f"acp-private-{lifecycle['name'].lower()}-stderr.bin", stderr)
        private = lifecycle["transcript"]
        self.evidence["acp"]["private_artifacts"][private.name] = {"sha256": hashlib.sha256(private.read_bytes()).hexdigest(), "bytes": private.stat().st_size}
        result = {
            "exit": exit_code,
            "timed_out": timed_out,
            "reaped": cleanup["reaped"],
            "signal": -exit_code if isinstance(exit_code, int) and exit_code < 0 else None,
            "stderr_empty": stderr == b"",
            "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
            "reader_errors": client.reader_errors,
            "reader_closure": client.reader_closure,
            "stdout_reader_end": client.stdout_reader_end,
            "stdout_close_intent": client.stdout_close_intent,
            "stdout_close_started_monotonic": client.stdout_close_started_monotonic,
            "stderr_reader_errors": client.stderr_errors,
            **cleanup,
        }
        lifecycle["result"] = result
        lifecycle["completed_monotonic"] = time.monotonic()
        lifecycle["elapsed_seconds"] = lifecycle["completed_monotonic"] - lifecycle["started_monotonic"]
        self.evidence["acp"]["lifecycles"][-1].update({
            "result": result,
            "elapsed_seconds": lifecycle["elapsed_seconds"],
            "completed_monotonic": lifecycle["completed_monotonic"],
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        })
        self._record_operation(f"{lifecycle['name']}_process_result", result)

    def _close_owned_stream(self, stream, name):
        if stream is None or stream.closed or id(stream) in self.stream_close_attempts:
            return False
        self.stream_close_attempts.add(id(stream))
        closed = False
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            try:
                stream.close()
                closed = stream.closed
            except OSError as error:
                self.evidence["acp"]["harness_warnings"].append({"stream": name, "error": type(error).__name__})
            for warning in captured:
                self.evidence["acp"]["harness_warnings"].append({"stream": name, "warning": str(warning.message)})
        self.stream_close_results[id(stream)] = closed
        self._save_evidence()
        return closed

    def _cleanup_lifecycle(self, lifecycle):
        process = lifecycle["process"]
        client = lifecycle.get("client")
        outcome = {"pid": process.pid, "process_started": True, "stages": [], "cleanup_errors": []}

        def attempt(name, action, applicable=True):
            record = {"name": name, "attempted": applicable, "completed": False}
            if not applicable:
                record["status"] = "not_applicable"
                outcome["stages"].append(record)
                return record
            try:
                result = action()
                if isinstance(result, dict):
                    record.update(result)
                    record["completed"] = result.get("status") != "timed_out"
                else:
                    record["completed"] = result if isinstance(result, bool) else True
                if not record["completed"] and record.get("status") != "timed_out":
                    record["status"] = "not_completed"
                    outcome["cleanup_errors"].append({"stage": name, "error": "not_completed"})
            except BaseException as error:
                record["error"] = type(error).__name__
                outcome["cleanup_errors"].append({"stage": name, "error": type(error).__name__})
            outcome["stages"].append(record)
            return record

        def close_stream(name, stream):
            if stream is None:
                return attempt(f"close_{name}", lambda: False, applicable=False)
            if stream.closed:
                record = attempt(f"close_{name}", lambda: False, applicable=False)
                record["status"] = "already_closed"
                record["prior_close_succeeded"] = self.stream_close_results.get(id(stream))
                return record
            if id(stream) in self.stream_close_attempts:
                record = attempt(f"close_{name}", lambda: False, applicable=False)
                record["status"] = "already_attempted"
                record["prior_attempt_closed"] = self.stream_close_results.get(id(stream), False)
                return record
            return attempt(f"close_{name}", lambda: self._close_owned_stream(stream, "cleanup"))

        close_stream("stdin", process.stdin)
        attempt("release_provider", self.provider.release_all)

        try:
            running = process.poll() is None
            outcome["reaped_before_cleanup"] = not running
        except BaseException as error:
            running = True
            outcome["reaped_before_cleanup"] = False
            outcome["cleanup_errors"].append({"stage": "poll_before_cleanup", "error": type(error).__name__})

        if running:
            wait = attempt("wait_before_terminate", lambda: self._cleanup_wait(process, 2))
            if wait.get("status") == "timed_out" or "error" in wait:
                try:
                    still_running = process.poll() is None
                except BaseException as error:
                    still_running = True
                    outcome["cleanup_errors"].append({"stage": "poll_before_terminate", "error": type(error).__name__})
                terminate = attempt("terminate", process.terminate, applicable=still_running)
                if still_running:
                    waited = attempt("wait_after_terminate", lambda: self._cleanup_wait(process, 2))
                    if waited.get("status") == "timed_out" or "error" in waited:
                        try:
                            still_running = process.poll() is None
                        except BaseException as error:
                            still_running = True
                            outcome["cleanup_errors"].append({"stage": "poll_before_kill", "error": type(error).__name__})
                        attempt("kill", process.kill, applicable=still_running)
                        if still_running:
                            attempt("wait_after_kill", lambda: self._cleanup_wait(process, 2))
                        else:
                            attempt("wait_after_kill", lambda: False, applicable=False)
                    else:
                        attempt("kill", process.kill, applicable=False)
                        attempt("wait_after_kill", lambda: False, applicable=False)
                else:
                    attempt("wait_after_terminate", lambda: False, applicable=False)
                    attempt("kill", process.kill, applicable=False)
                    attempt("wait_after_kill", lambda: False, applicable=False)
                if not terminate["attempted"]:
                    outcome["termination_not_needed"] = True
            else:
                attempt("terminate", process.terminate, applicable=False)
                attempt("wait_after_terminate", lambda: False, applicable=False)
                attempt("kill", process.kill, applicable=False)
                attempt("wait_after_kill", lambda: False, applicable=False)
        else:
            attempt("wait_before_terminate", lambda: False, applicable=False)
            attempt("terminate", process.terminate, applicable=False)
            attempt("wait_after_terminate", lambda: False, applicable=False)
            attempt("kill", process.kill, applicable=False)
            attempt("wait_after_kill", lambda: False, applicable=False)

        for name, thread in (("stdout_reader", client.reader if client else None), ("stderr_reader", client.stderr_reader if client else None)):
            if thread is None:
                attempt(f"join_{name}", lambda: False, applicable=False)
                continue
            attempt(f"join_{name}", lambda thread=thread: self._join_reader(thread))

        close_stream("stdout", process.stdout)
        close_stream("stderr", process.stderr)
        close_stream("stdin", process.stdin)
        try:
            outcome["exit"] = process.poll()
            outcome["reaped"] = outcome["exit"] is not None
        except BaseException as error:
            outcome["exit"] = None
            outcome["reaped"] = False
            outcome["cleanup_errors"].append({"stage": "poll_after_cleanup", "error": type(error).__name__})
        outcome["terminate_attempted"] = any(stage["name"] == "terminate" and stage["attempted"] for stage in outcome["stages"])
        outcome["kill_attempted"] = any(stage["name"] == "kill" and stage["attempted"] for stage in outcome["stages"])
        transcript = lifecycle["transcript"]
        try:
            if transcript.exists():
                outcome["transcript_sha256"] = hashlib.sha256(transcript.read_bytes()).hexdigest()
                outcome["transcript_bytes"] = transcript.stat().st_size
        except BaseException as error:
            outcome["cleanup_errors"].append({"stage": "hash_transcript", "error": type(error).__name__})
        if client is not None:
            try:
                stderr = bytes(client.stderr_bytes)
                self._private_bytes(f"acp-private-{lifecycle['name'].lower()}-cleanup-stderr.bin", stderr)
                outcome["stderr_sha256"] = hashlib.sha256(stderr).hexdigest()
                outcome["stderr_bytes"] = len(stderr)
                outcome["reader_errors"] = list(client.reader_errors)
                outcome["reader_closure"] = client.reader_closure
                outcome["partial_stdout_bytes"] = client.partial_stdout_bytes
            except BaseException as error:
                outcome["cleanup_errors"].append({"stage": "retain_partial_streams", "error": type(error).__name__})
        self.evidence["acp"]["cleanup"].append(outcome)
        lifecycle_record = next((item for item in self.evidence["acp"]["lifecycles"] if item["name"] == lifecycle["name"]), None)
        if lifecycle_record is not None:
            lifecycle_record["cleanup_result"] = outcome
        try:
            self._save_evidence()
        except BaseException as error:
            outcome["cleanup_errors"].append({"stage": "save_cleanup_evidence", "error": type(error).__name__})
        if outcome["cleanup_errors"]:
            self.fail("ACP lifecycle cleanup reported errors")

    @staticmethod
    def _cleanup_wait(process, timeout):
        try:
            process.wait(timeout=timeout)
            return True
        except subprocess.TimeoutExpired:
            return {"status": "timed_out"}

    @staticmethod
    def _join_reader(thread):
        thread.join(timeout=2)
        return not thread.is_alive()

    def _assert_process_result(self, lifecycle, exit_code, stderr, stdout_close_intent):
        result = lifecycle["result"]
        self.assertEqual(result["exit"], exit_code)
        self.assertEqual(result["stderr_empty"], stderr == "")
        self.assertFalse(result["timed_out"])
        self.assertTrue(result["reaped"])
        self.assertFalse(result["terminate_attempted"])
        self.assertFalse(result["kill_attempted"])
        self.assertTrue(result["reader_joined"])
        self.assertTrue(result["stderr_reader_joined"])
        self.assertEqual(result["reader_errors"], [])
        self.assertEqual(result["stderr_reader_errors"], [])
        self.assertEqual(result["stdout_close_intent"], stdout_close_intent)
        if stdout_close_intent:
            self.assertIn(result["stdout_reader_end"], ("eof", "owned-close-read-stop"))
        else:
            self.assertEqual(result["stdout_reader_end"], "eof")

    def _stop_provider(self):
        stages = []
        errors = []

        def attempt(name, action, applicable=True):
            stage = {"name": name, "attempted": applicable, "completed": False}
            if not applicable:
                stage["status"] = "not_applicable"
                stages.append(stage)
                return stage
            try:
                result = action()
                stage["completed"] = result if isinstance(result, bool) else True
                if not stage["completed"]:
                    stage["status"] = "not_completed"
                    errors.append({"stage": name, "error": "not_completed"})
            except BaseException as error:
                stage["error"] = type(error).__name__
                errors.append({"stage": name, "error": type(error).__name__})
            stages.append(stage)
            return stage

        attempt("release_handlers", self.provider.release_all)
        if self.provider_thread.is_alive():
            def shutdown_bounded():
                shutdown_thread = threading.Thread(target=self.provider.shutdown, daemon=True)
                shutdown_thread.start()
                shutdown_thread.join(timeout=2)
                return not shutdown_thread.is_alive()

            attempt("shutdown_listener", shutdown_bounded)
        else:
            attempt("shutdown_listener", self.provider.shutdown, applicable=False)
        attempt("close_listener", self.provider.server_close)
        attempt("join_listener", lambda: self._join_reader(self.provider_thread))
        end = time.monotonic() + 2
        handlers_done = False
        while time.monotonic() < end:
            try:
                with self.provider.request_lock:
                    handlers_done = self.provider.handlers == self.provider.closed_handlers
            except BaseException as error:
                errors.append({"stage": "observe_handlers", "error": type(error).__name__})
                break
            if handlers_done:
                break
            time.sleep(0.01)
        handler_stage = {"name": "wait_handlers", "attempted": True, "completed": handlers_done}
        if not handlers_done:
            handler_stage["status"] = "not_completed"
            errors.append({"stage": "wait_handlers", "error": "not_completed"})
        stages.append(handler_stage)
        with self.provider.request_lock:
            result = {
                "stages": stages,
                "cleanup_errors": errors,
                "listener_stopped": not self.provider_thread.is_alive(),
                "handlers_started": self.provider.handlers,
                "handlers_closed": self.provider.closed_handlers,
                "all_handlers_closed": self.provider.handlers == self.provider.closed_handlers,
            }
        self.evidence["acp"]["cleanup"].append(result)
        try:
            self._save_evidence()
        except BaseException as error:
            errors.append({"stage": "save_provider_cleanup", "error": type(error).__name__})
        if errors or not result["listener_stopped"] or not result["all_handlers_closed"]:
            self.fail("ACP provider cleanup reported errors")


if __name__ == "__main__":
    unittest.main()
