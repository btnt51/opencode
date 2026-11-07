"""Public black-box coverage for the M1B model and streaming operations."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from fixtures.m1b.server import FixtureServer, SECRET_SENTINEL


ROOT = Path(__file__).resolve().parents[2]
RUST_DIR = ROOT / "rust"


class Bridge:
    def __init__(self, directory: str, plugins=(), open_bridge=True, mode="promise", extra_args=(), child_env=None):
        executable = os.environ.get("OPENCODE_RUST_BIN", str(RUST_DIR / "target/release/opencode-rust"))
        bun = os.environ.get("OPENCODE_BUN", str(Path.home() / ".bun/bin/bun"))
        host = os.environ.get("OPENCODE_BRIDGE_HOST", str(RUST_DIR / "bridge-host/main.ts"))
        environment = os.environ.copy()
        environment.pop("OPENROUTER_API_KEY", None)
        if child_env:
            environment.update(child_env)
        self.process = subprocess.Popen(
            [executable, "bridge", "--bun", bun, "--host", host, *extra_args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            cwd=RUST_DIR,
            env=environment,
        )
        self.records = queue.Queue()
        self.records_seen = []
        self.wire_sizes = []
        self.records_lock = threading.Lock()
        self.stderr = queue.Queue()
        self.reader_enabled = threading.Event()
        self.reader_enabled.set()
        self.pending = []
        self.stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self.stderr_thread = threading.Thread(target=self._read_stderr, daemon=True)
        self.stdout_thread.start()
        self.stderr_thread.start()
        if open_bridge:
            self.open(directory, plugins, mode)

    def open(self, directory, plugins=(), mode="promise"):
        self.send({"id": 1, "op": "open", "mode": mode, "directory": directory, "plugins": list(plugins)})
        reply = self.receive(lambda row: row.get("id") == 1, timeout=60)
        if not reply.get("ok"):
            raise AssertionError("public open operation failed")

    def _read_stdout(self):
        while True:
            self.reader_enabled.wait()
            line = self.process.stdout.readline()
            if not line:
                return
            try:
                row = json.loads(line)
            except Exception:
                row = {"_invalid_json": True}
            with self.records_lock:
                self.records_seen.append(row)
                self.wire_sizes.append((row, len(line.encode("utf-8"))))
            self.records.put(row)

    def _read_stderr(self):
        for line in self.process.stderr:
            self.stderr.put(line)

    def send(self, row):
        self.process.stdin.write(json.dumps(row, separators=(",", ":")) + "\n")
        self.process.stdin.flush()

    def receive(self, predicate, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            match = next((index for index, row in enumerate(self.pending) if predicate(row)), None)
            if match is not None:
                return self.pending.pop(match)
            try:
                row = self.records.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if predicate(row):
                return row
            self.pending.append(row)
        raise AssertionError("expected public bridge record was not received")

    def drain(self, duration=0.3):
        rows = self.pending
        self.pending = []
        deadline = time.monotonic() + duration
        while time.monotonic() < deadline:
            try:
                rows.append(self.records.get(timeout=max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                break
        return rows

    def close(self, timeout=7):
        if self.process.poll() is None:
            self.send({"id": 9000, "op": "close"})
            self.receive(lambda row: row.get("id") == 9000, timeout=timeout)
            self.process.wait(timeout=timeout)
        self.close_pipes()

    def terminate(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=3)
        self.close_pipes()

    def close_pipes(self):
        self.stdout_thread.join(timeout=1)
        self.stderr_thread.join(timeout=1)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None and not stream.closed:
                stream.close()


class M1BBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="opencode-m1b-")
        self.http = FixtureServer()
        self.http.start()
        self.bridge = Bridge(self.tmp.name)

    def tearDown(self):
        self.bridge.terminate()
        self.http.close()
        self.tmp.cleanup()

    def create_model(self, model_id="fixture"):
        self.bridge.send({
            "id": 2,
            "op": "model.create",
            "provider": "openai-compatible",
            "modelID": model_id,
            "settings": {"baseURL": self.http.base_url, "apiKey": "fixture-key"},
        })
        reply = self.bridge.receive(lambda row: row.get("id") == 2)
        self.assertTrue(reply.get("ok"), "model creation should succeed")
        self.assertIsInstance(reply["result"].get("handle"), str)
        self.assertTrue(reply["result"]["handle"])
        return reply["result"]["handle"]

    def create_openrouter(self, request_id=46):
        self.bridge.send({"id": request_id, "op": "model.create", "provider": "openrouter", "modelID": "fixture", "settings": {"baseURL": self.http.base_url}})
        return self.bridge.receive(lambda row: row.get("id") == request_id)

    def start_stream(self, handle, request_id=3, **kwargs):
        self.bridge.send({"id": request_id, "op": "stream.start", "handle": handle, "prompt": "fixture prompt", **kwargs})
        reply = self.bridge.receive(lambda row: row.get("id") == request_id)
        self.assertTrue(reply.get("ok"), "stream start should be acknowledged")
        self.assertTrue(reply["result"].get("stream"))
        return reply["result"]["stream"]

    def read_stream(self, stream, timeout=8):
        events = []
        sequences = []
        while True:
            row = self.bridge.receive(lambda item: item.get("stream") == stream, timeout=timeout)
            events.append(row["event"])
            sequences.append(row["seq"])
            if row["event"].get("type") == "end":
                self.assertEqual(sequences, list(range(len(sequences))))
                return events

    def test_text_stream_has_ordered_deltas_finish_usage_and_completed_end(self):
        handle = self.create_model()
        stream = self.start_stream(handle)
        events = self.read_stream(stream)
        with self.bridge.records_lock:
            output_order = list(self.bridge.records_seen)
        ack_index = next(index for index, row in enumerate(output_order) if row.get("id") == 3)
        event_index = next(index for index, row in enumerate(output_order) if row.get("stream") == stream)
        self.assertLess(ack_index, event_index)
        self.assertEqual([event["type"] for event in events], ["text-delta", "text-delta", "finish", "end"])
        self.assertEqual("".join(event["text"] for event in events if event["type"] == "text-delta"), "hello world")
        self.assertEqual(events[-2]["reason"], "stop")
        self.assertEqual(events[-2]["usage"], {"inputTokens": 3, "outputTokens": 2, "totalTokens": 5})
        self.assertEqual(events[-1]["status"], "completed")
        with self.http.lock:
            request = self.http.requests[-1]
        self.assertEqual(request["path"], "/v1/chat/completions")
        self.assertEqual(request["payload"]["model"], "fixture")
        self.assertEqual(request["payload"]["messages"][-1]["content"], "fixture prompt")
        self.assertEqual(request["headers"].get("authorization"), "Bearer fixture-key")

    def test_tool_arguments_are_assembled_and_reported_without_execution(self):
        handle = self.create_model("tool")
        stream = self.start_stream(handle, tools=[{"name": "mark", "description": "fixture", "inputSchema": {}}], toolChoice={"type": "tool", "name": "mark"})
        events = self.read_stream(stream)
        calls = [event for event in events if event["type"] == "tool-call"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["name"], "mark")
        self.assertEqual(calls[0]["input"], {"marker": "ok"})
        self.assertEqual(events[-1]["status"], "completed")

    def test_cancel_is_cooperative_and_model_can_be_reused(self):
        handle = self.create_model("cancel")
        stream = self.start_stream(handle)
        first = self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "text-delta")
        self.assertTrue(first["event"]["text"])
        started = time.monotonic()
        self.bridge.send({"id": 4, "op": "stream.cancel", "stream": stream})
        end = self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "end", timeout=5)
        reply = self.bridge.receive(lambda row: row.get("id") == 4, timeout=5)
        self.assertEqual(end["event"]["status"], "cancelled")
        self.assertTrue(reply.get("ok"))
        self.assertIsNone(reply.get("result"))
        self.assertLessEqual(time.monotonic() - started, 5)
        time.sleep(0.3)
        self.assertFalse(any(row.get("stream") == stream for row in self.bridge.drain(0.1)))
        deadline = time.monotonic() + 2
        while self.http.disconnects == 0 and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertGreater(self.http.disconnects, 0)

        next_stream = self.start_stream(handle, request_id=5, prompt="reuse")
        self.assertEqual(self.read_stream(next_stream)[-1]["status"], "completed")

    def test_active_model_release_and_competing_start_are_busy(self):
        handle = self.create_model("cancel")
        stream = self.start_stream(handle)
        self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "text-delta")
        self.bridge.send({"id": 40, "op": "model.release", "handle": handle})
        release = self.bridge.receive(lambda row: row.get("id") == 40)
        self.assertFalse(release.get("ok"))
        self.assertEqual(release["error"]["code"], "RESOURCE_BUSY")
        self.bridge.send({"id": 41, "op": "stream.start", "handle": handle, "prompt": "competing"})
        competing = self.bridge.receive(lambda row: row.get("id") == 41)
        self.assertFalse(competing.get("ok"))
        self.assertEqual(competing["error"]["code"], "RESOURCE_BUSY")
        self.bridge.send({"id": 42, "op": "stream.cancel", "stream": stream})
        end = self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "end")
        cancelled = self.bridge.receive(lambda row: row.get("id") == 42)
        self.assertEqual(end["event"]["status"], "cancelled")
        self.assertTrue(cancelled.get("ok"))

    def test_unknown_and_finished_stream_cannot_be_cancelled(self):
        handle = self.create_model()
        stream = self.start_stream(handle)
        self.assertEqual(self.read_stream(stream)[-1]["status"], "completed")
        for request_id, name in ((43, stream), (44, "unknown-stream")):
            self.bridge.send({"id": request_id, "op": "stream.cancel", "stream": name})
            reply = self.bridge.receive(lambda row, expected=request_id: row.get("id") == expected)
            self.assertFalse(reply.get("ok"))
            self.assertEqual(reply["error"]["code"], "INVALID_HANDLE")

    def test_close_waits_for_active_stream_cancellation(self):
        handle = self.create_model("cancel")
        stream = self.start_stream(handle)
        self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "text-delta")
        self.bridge.send({"id": 9000, "op": "close"})
        end = self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "end", timeout=5)
        close = self.bridge.receive(lambda row: row.get("id") == 9000, timeout=5)
        self.assertEqual(end["event"]["status"], "cancelled")
        self.assertTrue(close.get("ok"))
        with self.bridge.records_lock:
            rows = list(self.bridge.records_seen)
        self.assertLess(rows.index(end), rows.index(close))
        self.bridge.process.wait(timeout=5)

    def test_eof_cancels_active_stream_and_waits_for_end(self):
        handle = self.create_model("cancel")
        stream = self.start_stream(handle)
        self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "text-delta")
        self.bridge.process.stdin.close()
        end = self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "end", timeout=5)
        self.assertEqual(end["event"]["status"], "cancelled")
        self.bridge.process.wait(timeout=5)
        self.assertEqual(self.bridge.process.returncode, 0)

    def test_slow_reader_preserves_large_burst_framing(self):
        handle = self.create_model("burst")
        self.bridge.reader_enabled.clear()
        self.bridge.send({"id": 45, "op": "stream.start", "handle": handle, "prompt": "slow reader"})
        time.sleep(0.3)
        self.bridge.reader_enabled.set()
        ack = self.bridge.receive(lambda row: row.get("id") == 45)
        stream = ack["result"]["stream"]
        events = self.read_stream(stream, timeout=15)
        self.assertEqual(len([event for event in events if event["type"] == "text-delta"]), 150)
        self.assertEqual(events[-1]["status"], "completed")

    def test_stream_option_bounds_are_rejected(self):
        handle = self.create_model()
        self.bridge.send({"id": 30, "op": "stream.start", "handle": handle, "prompt": "x", "maxTokens": 513})
        too_many = self.bridge.receive(lambda row: row.get("id") == 30)
        self.assertFalse(too_many.get("ok"))
        self.assertEqual(too_many["error"]["code"], "INVALID_REQUEST")
        self.bridge.send({"id": 31, "op": "stream.start", "handle": handle, "prompt": "x", "timeoutMs": 0})
        too_short = self.bridge.receive(lambda row: row.get("id") == 31)
        self.assertFalse(too_short.get("ok"))
        self.assertEqual(too_short["error"]["code"], "INVALID_REQUEST")

    def test_reserved_provider_controls_are_rejected_before_and_after_open(self):
        keys = ("model", "messages", "stream", "max_tokens", "max_completion_tokens", "tools", "tool_choice")
        unopened = Bridge(self.tmp.name, open_bridge=False)
        try:
            for key in keys:
                for nested in (False, True):
                    for value in (None, "reserved"):
                        settings = {"baseURL": self.http.base_url}
                        if nested:
                            settings["body"] = {key: value}
                        else:
                            settings[key] = value
                        unopened.send({"id": 300, "op": "model.create", "provider": "openai-compatible", "modelID": "fixture", "settings": settings})
                        result = unopened.receive(lambda row: row.get("id") == 300)
                        self.assertFalse(result.get("ok"))
                        self.assertEqual(result["error"]["code"], "INVALID_REQUEST")

            unopened.send({"id": 301, "op": "model.create", "provider": "openai-compatible", "modelID": "fixture", "settings": {"baseURL": self.http.base_url}})
            before_open = unopened.receive(lambda row: row.get("id") == 301)
            self.assertFalse(before_open.get("ok"))
            self.assertEqual(before_open["error"]["code"], "INVALID_STATE")
            unopened.open(self.tmp.name)
            for key in keys:
                for nested in (False, True):
                    for value in (None, "reserved"):
                        settings = {"baseURL": self.http.base_url}
                        if nested:
                            settings["body"] = {key: value}
                        else:
                            settings[key] = value
                        unopened.send({"id": 302, "op": "model.create", "provider": "openai-compatible", "modelID": "fixture", "settings": settings})
                        result = unopened.receive(lambda row: row.get("id") == 302)
                        self.assertFalse(result.get("ok"))
                        self.assertEqual(result["error"]["code"], "INVALID_REQUEST")

            for body in (None, "not-an-object", [], 17):
                unopened.send({"id": 303, "op": "model.create", "provider": "openai-compatible", "modelID": "fixture", "settings": {"baseURL": self.http.base_url, "body": body}})
                result = unopened.receive(lambda row: row.get("id") == 303)
                self.assertFalse(result.get("ok"))
                self.assertEqual(result["error"]["code"], "INVALID_REQUEST")
        finally:
            unopened.terminate()

        for body in (None, "not-an-object", [], 17):
            self.bridge.send({"id": 304, "op": "model.create", "provider": "openai-compatible", "modelID": "fixture", "settings": {"baseURL": self.http.base_url, "body": body}})
            result = self.bridge.receive(lambda row: row.get("id") == 304)
            self.assertFalse(result.get("ok"))
            self.assertEqual(result["error"]["code"], "INVALID_REQUEST")

    def test_unrelated_settings_body_field_reaches_provider(self):
        self.bridge.send({"id": 305, "op": "model.create", "provider": "openai-compatible", "modelID": "fixture", "settings": {"baseURL": self.http.base_url, "apiKey": "fixture-key", "body": {"fixture_marker": "kept"}}})
        created = self.bridge.receive(lambda row: row.get("id") == 305)
        self.assertTrue(created.get("ok"))
        stream = self.start_stream(created["result"]["handle"], request_id=306)
        self.assertEqual(self.read_stream(stream)[-1]["status"], "completed")
        with self.http.lock:
            request = self.http.requests[-1]
        self.assertEqual(request["payload"]["fixture_marker"], "kept")
        self.assertEqual(request["headers"].get("authorization"), "Bearer fixture-key")

    def test_effect_mode_stream_release_and_close(self):
        self.bridge.terminate()
        self.bridge = Bridge(self.tmp.name, mode="effect")
        handle = self.create_model()
        stream = self.start_stream(handle)
        self.assertEqual(self.read_stream(stream)[-1]["status"], "completed")
        self.bridge.send({"id": 307, "op": "model.release", "handle": handle})
        released = self.bridge.receive(lambda row: row.get("id") == 307)
        self.assertTrue(released.get("ok"))
        self.assertIsNone(released.get("result"))
        self.bridge.close()

    def test_provider_error_does_not_expose_provider_body_or_secret(self):
        handle = self.create_model("http500")
        stream = self.start_stream(handle)
        events = self.read_stream(stream)
        self.assertEqual(events[-1]["status"], "failed")
        self.assertEqual(events[-1]["error"]["code"], "STREAM_FAILED")
        self.assertNotIn(SECRET_SENTINEL, json.dumps(events))

    def test_openrouter_key_is_scrubbed_without_opt_in(self):
        synthetic = "M1B_SYNTHETIC_OPENROUTER_KEY"
        self.http.expected_authorization = "Bearer " + synthetic
        self.bridge.terminate()
        self.bridge = Bridge(self.tmp.name, child_env={"OPENROUTER_API_KEY": synthetic})
        created = self.create_openrouter()
        if created.get("ok"):
            stream = self.start_stream(created["result"]["handle"], request_id=47)
            events = self.read_stream(stream)
            self.assertEqual(events[-1]["status"], "failed")
        with self.http.lock:
            requests = list(self.http.requests)
        self.assertTrue(all(request["headers"].get("authorization") != "Bearer " + synthetic for request in requests))

    def test_stream_candidate_near_byte_cap_is_refused_with_terminal_room(self):
        limit = 8 * 1024 * 1024
        self.http.boundary_ready.clear()
        self.http.boundary_candidate_bytes = None
        handle = self.create_model("boundary")
        stream = self.start_stream(handle)
        prelude = [
            self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == "text-delta", timeout=20)
            for _ in range(8)
        ]
        self.assertEqual([row["seq"] for row in prelude], list(range(8)))
        self.assertTrue(all(len(row["event"]["text"]) == 930 * 1024 for row in prelude))
        with self.bridge.records_lock:
            prefix_bytes = sum(size for row, size in self.bridge.wire_sizes if row.get("stream") == stream)
            last_wire_size = next(size for row, size in self.bridge.wire_sizes if row is prelude[-1])
        overhead = last_wire_size - len(prelude[-1]["event"]["text"].encode("utf-8"))
        candidate_bytes = limit - 32 - prefix_bytes - overhead
        self.assertGreater(candidate_bytes, 0)
        self.assertLess(candidate_bytes + overhead, 1024 * 1024)
        self.assertEqual(prefix_bytes + candidate_bytes + overhead, limit - 32)
        self.http.boundary_candidate_bytes = candidate_bytes
        self.http.boundary_ready.set()

        following = []
        while True:
            row = self.bridge.receive(lambda item: item.get("stream") == stream, timeout=20)
            following.append(row)
            if row.get("event", {}).get("type") == "end":
                break
        self.assertEqual([row["seq"] for row in prelude + following], list(range(len(prelude + following))))
        self.assertTrue(all(row.get("event", {}).get("type") != "text-delta" or len(row["event"]["text"]) != candidate_bytes for row in following))
        self.assertEqual(following[-1]["event"]["status"], "failed")
        self.assertEqual(following[-1]["event"]["error"]["code"], "LIMIT_EXCEEDED")
        with self.bridge.records_lock:
            stream_bytes = sum(size for row, size in self.bridge.wire_sizes if row.get("stream") == stream)
        self.assertLessEqual(stream_bytes, limit)

    def test_openrouter_key_is_forwarded_only_with_explicit_opt_in(self):
        self.bridge.terminate()
        synthetic = "M1B_SYNTHETIC_OPENROUTER_KEY"
        self.http.expected_authorization = "Bearer " + synthetic
        self.bridge = Bridge(
            self.tmp.name,
            extra_args=["--allow-provider-env", "OPENROUTER_API_KEY"],
            child_env={"OPENROUTER_API_KEY": synthetic},
        )
        created = self.create_openrouter(request_id=48)
        self.assertTrue(created.get("ok"), "OpenRouter model creation should succeed with explicit synthetic key opt-in")
        stream = self.start_stream(created["result"]["handle"], request_id=49)
        events = self.read_stream(stream)
        self.assertEqual(events[-1]["status"], "completed")
        with self.http.lock:
            request = self.http.requests[-1]
        self.assertEqual(request["headers"].get("authorization"), "Bearer " + synthetic)
        with self.bridge.records_lock:
            public_output = json.dumps(self.bridge.records_seen)
        self.assertNotIn(synthetic, public_output)

    def test_missing_finish_is_a_stream_failure(self):
        handle = self.create_model("missing-finish")
        events = self.read_stream(self.start_stream(handle))
        self.assertEqual(events[-1]["status"], "failed")
        self.assertEqual(events[-1]["error"]["code"], "STREAM_FAILED")

    def test_stream_byte_cap_fails_with_limit_exceeded(self):
        handle = self.create_model("large")
        events = self.read_stream(self.start_stream(handle), timeout=15)
        self.assertEqual(events[-1]["status"], "failed")
        self.assertEqual(events[-1]["error"]["code"], "LIMIT_EXCEEDED")
        with self.bridge.records_lock:
            stream_id = next(row["stream"] for row in self.bridge.records_seen if row.get("event", {}).get("type") == "end")
            stream_bytes = sum(size for row, size in self.bridge.wire_sizes if row.get("stream") == stream_id)
        self.assertLessEqual(stream_bytes, 8 * 1024 * 1024)

    def test_stream_deadline_reports_timeout(self):
        handle = self.create_model("stall")
        stream = self.start_stream(handle, timeoutMs=1000)
        events = self.read_stream(stream, timeout=5)
        self.assertEqual(events[-1]["status"], "failed")
        self.assertEqual(events[-1]["error"]["code"], "TIMEOUT")

    def test_model_handle_cap_and_released_handle_validation(self):
        handles = []
        for index in range(64):
            self.bridge.send({
                "id": 100 + index,
                "op": "model.create",
                "provider": "openai-compatible",
                "modelID": "fixture",
                "settings": {"baseURL": self.http.base_url},
            })
            reply = self.bridge.receive(lambda row, expected=100 + index: row.get("id") == expected)
            self.assertTrue(reply.get("ok"), "model should fit within public model cap")
            handles.append(reply["result"]["handle"])
        self.bridge.send({"id": 200, "op": "model.create", "provider": "openai-compatible", "modelID": "fixture", "settings": {"baseURL": self.http.base_url}})
        capped = self.bridge.receive(lambda row: row.get("id") == 200)
        self.assertFalse(capped.get("ok"))
        self.assertEqual(capped["error"]["code"], "LIMIT_EXCEEDED")
        self.bridge.send({"id": 201, "op": "model.release", "handle": handles[0]})
        released = self.bridge.receive(lambda row: row.get("id") == 201)
        self.assertTrue(released.get("ok"))
        self.assertIsNone(released.get("result"))
        self.bridge.send({"id": 202, "op": "model.release", "handle": handles[0]})
        invalid = self.bridge.receive(lambda row: row.get("id") == 202)
        self.assertFalse(invalid.get("ok"))
        self.assertEqual(invalid["error"]["code"], "INVALID_HANDLE")

    def test_missing_and_foreign_handles_are_rejected(self):
        self.bridge.send({"id": 210, "op": "model.release", "handle": "not-a-live-handle"})
        missing = self.bridge.receive(lambda row: row.get("id") == 210)
        self.assertFalse(missing.get("ok"))
        self.assertEqual(missing["error"]["code"], "INVALID_HANDLE")
        handle = self.create_model()
        other = Bridge(self.tmp.name)
        try:
            other.send({"id": 211, "op": "model.release", "handle": handle})
            foreign = other.receive(lambda row: row.get("id") == 211)
            self.assertFalse(foreign.get("ok"))
            self.assertEqual(foreign["error"]["code"], "INVALID_HANDLE")
        finally:
            other.terminate()

    def test_oversized_input_frame_is_fatal_with_null_id(self):
        self.bridge.process.stdin.write(json.dumps({"id": 220, "op": "unknown", "padding": "x" * (1024 * 1024 + 1)}) + "\n")
        self.bridge.process.stdin.flush()
        row = self.bridge.receive(lambda item: item.get("id") is None, timeout=5)
        self.assertFalse(row.get("ok"))
        self.assertEqual(row["error"]["code"], "FRAME_TOO_LARGE")
        self.bridge.process.wait(timeout=5)
        self.assertEqual(self.bridge.process.returncode, 1)

    def test_output_frame_limit_on_large_public_rpc_result(self):
        self.bridge.terminate()
        plugin = ROOT / "rust/e2e/fixtures/m1b/large-result.ts"
        self.bridge = Bridge(self.tmp.name, plugins=[str(plugin)])
        self.bridge.send({"id": 20, "op": "rpc.call", "rpcID": "fixture.m1b.large", "method": "result", "input": None})
        row = self.bridge.receive(lambda item: item.get("id") is None, timeout=10)
        self.assertFalse(row.get("ok"))
        self.assertEqual(row["error"]["code"], "FRAME_TOO_LARGE")
        self.bridge.process.wait(timeout=5)
        self.assertEqual(self.bridge.process.returncode, 1)


if __name__ == "__main__":
    unittest.main()
