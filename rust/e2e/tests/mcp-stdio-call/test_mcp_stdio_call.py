"""Public stdio MCP call outcomes and late-timeout stability checks."""

import hashlib
import http.server
import json
import os
import queue
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path


FIXTURE_SHA256 = "ad850c9ef09c8ac0435b45341a96b807aae79ea66cd52c3955f48dd28fb427db"
VALUES = ["STDIO_SUCCESS", "STDIO_ISERROR", "STDIO_PROTOCOL_ERROR", "STDIO_TIMEOUT"]
ERROR_MESSAGES = {
    "STDIO_ISERROR": "fixture isError failure",
    "STDIO_PROTOCOL_ERROR": 'MCP tool "echo" on server "echo" failed: fixture protocol failure',
    "STDIO_TIMEOUT": 'MCP tool "echo" on server "echo" failed: Request timed out',
}
EXPECTED_SUCCESS = "Echo: STDIO_SUCCESS"
FINAL_TEXT = {value: "FINISHED_" + value for value in VALUES}


class JsonlAgent:
    def __init__(self, process):
        self.process = process
        self.frames = []
        self.pending = queue.Queue()
        self.backlog = []
        self.errors = []
        self.eof = threading.Event()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        try:
            for line in self.process.stdout:
                try:
                    frame = json.loads(line.decode("utf-8"))
                    self.frames.append(frame)
                    self.pending.put(frame)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.errors.append("non-JSONL stdout record")
                    return
        finally:
            self.eof.set()

    def send(self, request, timeout=30):
        self.process.stdin.write(json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + timeout
        for index, frame in enumerate(self.backlog):
            if frame.get("id") == request["id"]:
                return self.backlog.pop(index)
        while time.monotonic() < deadline:
            try:
                frame = self.pending.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if frame.get("id") == request["id"]:
                return frame
            self.backlog.append(frame)
        raise AssertionError("Agent JSONL reply did not arrive before deadline")

    def event(self, predicate, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for index, frame in enumerate(self.backlog):
                if predicate(frame):
                    return self.backlog.pop(index)
            try:
                frame = self.pending.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                if self.eof.is_set():
                    break
                continue
            if predicate(frame):
                return frame
            self.backlog.append(frame)
        raise AssertionError("Agent JSONL event did not arrive before deadline")


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        super().__init__(("127.0.0.1", 0), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        messages = body.get("messages", [])
        latest_user = next((message.get("content", "") for message in reversed(messages)
                            if message.get("role") == "user"), "")
        value = next((item for item in VALUES if item in str(latest_user)), None)
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        stage = "continue" if tool_messages else "call"
        with self.server.lock:
            self.server.requests.append({
                "path": self.path,
                "value": value,
                "stage": stage,
                "received_at_ns": time.monotonic_ns(),
                "body": body,
                "toolMessages": tool_messages,
            })

        if stage == "continue":
            delta = {"role": "assistant", "content": FINAL_TEXT.get(value, "FINISHED_UNKNOWN")}
            finish_reason = "stop"
        else:
            delta = {"role": "assistant", "tool_calls": [{
                "index": 0,
                "id": "stdio-model-call-" + str(value),
                "type": "function",
                "function": {"name": "echo_echo", "arguments": json.dumps({"message": value})},
            }]}
            finish_reason = "tool_calls"

        model = body.get("model", "fixture-model")
        first = {
            "id": "mcp-stdio-call-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
        }
        terminal = {
            "id": "mcp-stdio-call-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}],
        }
        payload = (b"data: " + json.dumps(first).encode() + b"\n\n" + b"data: "
                   + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()


class MCPStdioCallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-stdio-call-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.jsonl = None
        self.provider = ModelServer()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=3)
        if self.jsonl is not None:
            self.jsonl.thread.join(timeout=2)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(
                self.json_types_equal(expected[key], actual[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(
                self.json_types_equal(left, right) for left, right in zip(expected, actual)
            )
        return expected == actual

    def read_call_events(self, path):
        if not path.is_file():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows

    def wait_for_event_count(self, path, event_name, count, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rows = self.read_call_events(path)
            if sum(row.get("event") == event_name for row in rows) >= count:
                return rows
            time.sleep(0.02)
        self.fail("expected stdio call event did not arrive before deadline: " + event_name)

    def server_runs(self, rows):
        runs = []
        current = None
        for row in rows:
            if row.get("event") == "start":
                current = {"start": row, "events": [row]}
                runs.append(current)
            elif current is not None:
                current["events"].append(row)
        return runs

    def find_call_run(self, rows, value):
        matches = []
        for run in self.server_runs(rows):
            for index, row in enumerate(run["events"]):
                if row.get("event") == "call" and row.get("arguments", {}).get("message") == value:
                    matches.append((run, index, row))
        self.assertEqual(len(matches), 1, "stdio call was not uniquely associated with its server run")
        return matches[0]

    def run_call_outcome(self, run, call_index):
        stop = next((index for index in range(call_index + 1, len(run["events"]))
                     if run["events"][index].get("event") == "call"), len(run["events"]))
        responses = [(index, row) for index, row in enumerate(run["events"][call_index + 1:stop],
                       start=call_index + 1) if row.get("event") == "response"]
        self.assertLessEqual(len(responses), 1, "one stdio call had multiple responses in its server run")
        response = responses[0][1] if responses else None
        eof = next((row for row in run["events"][call_index + 1:]
                    if row.get("event") == "eof"), None)
        return response, eof

    def wait_timeout_server_outcome(self, path, value):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            rows = self.read_call_events(path)
            run, call_index, call = self.find_call_run(rows, value)
            response, eof = self.run_call_outcome(run, call_index)
            if response is not None or eof is not None:
                return call, response, eof
            time.sleep(0.02)
        self.fail("timed-out stdio server run neither responded nor reported EOF")

    def bridge_profiles(self, tmp):
        profiles = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                profiles.append(path)
        return profiles

    def start_agent(self, root, control, tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state,
                    database, instructions, permissions, policy):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            str(binary), "agent", "--db", str(database), "--directory", str(root),
            "--base-url", "http://127.0.0.1:" + str(self.provider.server_address[1]) + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(instructions), "--permission-config", str(permissions),
            "--tool-policy", "auto", "--max-steps", "2", "--timeout-ms", "10000",
            "--mcp-policy", str(policy),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_STATE_HOME": str(xdg_state),
            "TMPDIR": str(tmp),
            "OPENCODE_CONFIG": str(control / "config.json"),
            "MCP_CATALOG_PRIVATE": "must-not-inherit",
        }
        self.process = subprocess.Popen(
            command, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.jsonl = JsonlAgent(self.process)
        ready = self.jsonl.event(lambda frame: frame.get("event") == "ready", timeout=70)
        self.assertTrue(self.json_types_equal(ready, {"event": "ready", "protocol": "m2a/2"}),
                        "Agent ready event mismatch")

    def call_id(self, value):
        return "stdio-model-call-" + value

    def history(self, session_id, request_id):
        response = self.jsonl.send({
            "id": request_id,
            "op": "session.history",
            "sessionID": session_id,
        })
        self.assertIs(response.get("ok"), True, "session.history failed")
        result = response.get("result")
        self.assertTrue(isinstance(result, dict), "session.history result is missing")
        return result

    def history_when_completed(self, session_id, item_id, case_index):
        deadline = time.monotonic() + 30
        attempt = 0
        while time.monotonic() < deadline:
            result = self.history(session_id, "history-completed-" + str(case_index) + "-" + str(attempt))
            last_execution = result.get("lastExecution")
            if (isinstance(last_execution, dict) and last_execution.get("itemID") == item_id
                    and last_execution.get("status") == "completed"):
                return result
            attempt += 1
            time.sleep(0.05)
        self.fail("completed public session history did not arrive before deadline")

    def validate_history(self, history, session_id, item_id, value, expected_tool_content):
        messages = history.get("messages")
        self.assertTrue(isinstance(messages, list), "session.history messages are missing")
        call_id = self.call_id(value)
        tool_messages = [message for message in messages
                         if message.get("role") == "tool" and message.get("tool_call_id") == call_id]
        self.assertEqual(len(tool_messages), 1, "session history did not have one flat tool message")
        self.assertTrue(self.json_types_equal(tool_messages[0].get("content"), expected_tool_content),
                        "session history tool content mismatch")
        expected_is_error = value != "STDIO_SUCCESS"
        self.assertIs(tool_messages[0].get("isError"), expected_is_error, "tool history isError mismatch")
        final_messages = [message for message in messages
                          if message.get("role") == "assistant" and message.get("content") == FINAL_TEXT[value]]
        self.assertEqual(len(final_messages), 1, "final assistant text mismatch")
        last_execution = history.get("lastExecution")
        self.assertTrue(isinstance(last_execution, dict), "lastExecution is missing")
        self.assertEqual(last_execution.get("itemID"), item_id)
        self.assertEqual(last_execution.get("status"), "completed")
        self.assertIn("reason", last_execution)
        self.assertIsNone(last_execution.get("reason"))
        self.assertEqual(last_execution.get("steps"), 2)

    def expected_content(self, value):
        if value == "STDIO_SUCCESS":
            return EXPECTED_SUCCESS
        message = ERROR_MESSAGES[value]
        return json.dumps({
            "error": {"type": "tool.execution", "message": message},
            "content": [],
        }, ensure_ascii=False, separators=(",", ":"))

    def run_case(self, value, case_index, call_events_path):
        session_id = "s-" + str(case_index) + "-" + uuid.uuid4().hex[:12]
        item_id = "i-" + str(case_index) + "-" + uuid.uuid4().hex[:12]
        created = self.jsonl.send({
            "id": "create-" + str(case_index),
            "op": "session.create",
            "sessionID": session_id,
        })
        self.assertIs(created.get("ok"), True, "session.create failed")
        prompted = self.jsonl.send({
            "id": "prompt-" + str(case_index),
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": item_id,
            "text": "Run stdio case " + value + " and finish the continuation.",
            "resume": True,
        })
        self.assertIs(prompted.get("ok"), True, "session.prompt failed")
        model_call_id = self.call_id(value)
        expected_tool_content = self.expected_content(value)
        history_before = self.history_when_completed(session_id, item_id, case_index)
        self.validate_history(history_before, session_id, item_id, value, expected_tool_content)
        with self.provider.lock:
            requests = list(self.provider.requests)
        for stage in ("call", "continue"):
            matching = [request for request in requests
                        if request.get("value") == value and request.get("stage") == stage]
            self.assertEqual(len(matching), 1, "model request stage count mismatch for " + value)
        continuation = next(request for request in requests
                            if request.get("value") == value and request.get("stage") == "continue")
        tool_messages = [message for message in continuation.get("toolMessages", [])
                         if message.get("tool_call_id") == model_call_id]
        self.assertEqual(len(tool_messages), 1, "model continuation did not receive exactly one tool message")
        self.assertTrue(self.json_types_equal(tool_messages[0].get("content"), expected_tool_content),
                        "model continuation tool content mismatch")
        continuation_received_at = continuation["received_at_ns"]
        if value == "STDIO_TIMEOUT":
            timeout_call, timeout_response, timeout_eof = self.wait_timeout_server_outcome(
                call_events_path, value,
            )
            if timeout_response is not None:
                late_frame = timeout_response.get("frame", {})
                self.assertIs(type(late_frame.get("id")), type(timeout_call.get("request_id")))
                self.assertEqual(late_frame.get("id"), timeout_call.get("request_id"))
                late_received_at = timeout_response["monotonic_ns"]
                self.assertGreater(late_received_at, continuation_received_at,
                                   "late stdio response preceded normalized model continuation")
                self.assertGreaterEqual(late_received_at - timeout_call["monotonic_ns"], 3_200_000_000,
                                        "late stdio response arrived before its documented delay")
                self.assertEqual(late_frame.get("result", {}).get("content", [{}])[0].get("text"),
                                 "LATE_STDIO_SUCCESS")
            else:
                self.assertIsNotNone(timeout_eof, "timeout server run ended without a response or same-run EOF")

            self.assertNotIn("LATE_STDIO_SUCCESS", json.dumps(history_before, ensure_ascii=False))
            history_after = self.history(session_id, "history-after-timeout")
            self.assertTrue(self.json_types_equal(history_before, history_after),
                            "timeout history changed after delayed stdio response")
            self.assertNotIn("LATE_STDIO_SUCCESS", json.dumps(history_after, ensure_ascii=False))
            completions_after_reread = sum(
                frame.get("event") == "execution.completed"
                and frame.get("sessionID") == session_id and frame.get("itemID") == item_id
                for frame in self.jsonl.frames
            )
            self.assertLessEqual(completions_after_reread, 1,
                                 "timeout reread produced duplicate execution.completed events")
            with self.provider.lock:
                later_requests = list(self.provider.requests)
            self.assertEqual(len(later_requests), 8, "late stdio response caused another model request")
            self.assertEqual(sum(request.get("value") == value for request in later_requests), 2,
                             "timeout case produced an additional model request")
            self.assertEqual(len([message for message in history_after.get("messages", [])
                                 if message.get("role") == "tool"
                                 and message.get("tool_call_id") == model_call_id]), 1,
                             "timeout history contains a second tool result")
        return session_id, item_id

    def test_all_stdio_outcomes_are_correlated_and_late_timeout_is_ignored(self):
        outer = self.root
        root = outer / "project"
        control = outer / "control"
        tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state = [
            control / name for name in ("tmp", "home", "xdg-config", "xdg-data", "xdg-cache", "xdg-state")
        ]
        for path in (root, control, tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state):
            path.mkdir(parents=True, exist_ok=True)

        fixture_source = self.required_path("OPENCODE_TEST_MCP_STDIO_FIXTURE")
        python = self.required_path("OPENCODE_TEST_MCP_STDIO_PYTHON")
        fixture_bytes = fixture_source.read_bytes()
        self.assertEqual(hashlib.sha256(fixture_bytes).hexdigest(), FIXTURE_SHA256,
                         "provided stdio-call fixture SHA-256 mismatch")
        server_path = root / "call-server.py"
        server_path.write_bytes(fixture_bytes)
        self.assertEqual(server_path.read_bytes(), fixture_bytes, "stdio-call fixture copy changed during setup")

        mcp_config = {
            "servers": {"echo": {
                "type": "local",
                "command": [str(python), str(server_path)],
                "cwd": str(root),
                "environment": {"MCP_CATALOG_MARKER": "local-catalog"},
                "codemode": False,
                "protocol": "legacy",
                "timeout": {"execution": 2000},
            }},
        }
        config = {
            "mcp": mcp_config,
            "sandbox": {"enabled": True, "network": {"tools": "none", "mcp": {"allow": ["echo"]}}},
        }
        (control / "config.json").write_text(json.dumps(config), encoding="utf-8")
        (control / "policy.json").write_text(json.dumps({"enabled": True, "allow": ["echo"]}), encoding="utf-8")
        (control / "permissions.json").write_text(json.dumps({
            "projectID": "p",
            "agentRules": [{"action": "echo_echo", "resource": "*", "effect": "allow"}],
        }), encoding="utf-8")
        instructions = control / "instructions"
        instructions.mkdir()
        database = control / "session.sqlite"

        self.start_agent(root, control, tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state,
                         database, instructions, control / "permissions.json", control / "policy.json")
        call_events_path = root / "call-events.jsonl"
        sessions = {}
        for index, value in enumerate(VALUES, start=1):
            sessions[value] = self.run_case(value, index, call_events_path)

        rows = self.wait_for_event_count(call_events_path, "call", 4, timeout=2)
        calls = [row for row in rows if row.get("event") == "call"]
        self.assertEqual(len(calls), 4, "stdio server call count mismatch")
        active_server_starts = [run["start"].get("monotonic_ns") for run in self.server_runs(rows)
                                if not any(event.get("event") == "eof" for event in run["events"])]

        profiles = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                profiles.append(path)
        self.assertTrue(profiles, "no bridge profile was observed before close")
        close_started = time.monotonic()
        close_started_ns = time.monotonic_ns()
        close_deadline = close_started + 10
        closed = self.jsonl.send({"id": "close", "op": "close"},
                                 timeout=max(0, close_deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(closed, {"id": "close", "ok": True, "result": None}),
                        "Agent close response mismatch")
        self.assertEqual(self.process.wait(timeout=max(0, close_deadline - time.monotonic())), 0)
        self.jsonl.thread.join(timeout=max(0, close_deadline - time.monotonic()))
        self.assertFalse(self.jsonl.thread.is_alive(), "Agent stdout reader did not reach EOF")
        self.assertFalse(self.jsonl.errors, "Agent JSONL reader reported invalid output")
        while time.monotonic() < close_deadline:
            if not any(path.name.startswith("opencode-rust-bridge-") for path in tmp.iterdir()) \
                    and all(not profile.exists() for profile in profiles):
                break
            time.sleep(min(0.05, max(0, close_deadline - time.monotonic())))
        self.assertTrue(not any(path.name.startswith("opencode-rust-bridge-") for path in tmp.iterdir())
                        and all(not profile.exists() for profile in profiles),
                        "bridge profile remained after close")
        self.assertLessEqual(time.monotonic() - close_started, 10, "Agent close exceeded ten seconds")
        self.assertEqual(sum(frame.get("id") == "close" for frame in self.jsonl.frames), 1,
                         "Agent emitted duplicate close responses")

        rows = self.read_call_events(call_events_path)
        final_runs = self.server_runs(rows)
        for start_time in active_server_starts:
            same_run = next((run for run in final_runs
                             if run["start"].get("monotonic_ns") == start_time), None)
            self.assertIsNotNone(same_run, "active stdio server run disappeared from its event journal")
            same_run_eof = next((event for event in same_run["events"] if event.get("event") == "eof"), None)
            self.assertIsNotNone(same_run_eof, "active stdio server run did not observe stdin EOF during close")
            self.assertGreaterEqual(same_run_eof.get("monotonic_ns", 0), close_started_ns,
                                    "stdio server run closed before Agent close began")
        calls = [row for row in rows if row.get("event") == "call"]
        self.assertEqual(len(calls), 4, "stdio server call count changed")
        for value in VALUES:
            run, call_index, call = self.find_call_run(rows, value)
            self.assertEqual(call.get("name"), "echo")
            self.assertTrue(self.json_types_equal(call.get("arguments"), {"message": value}),
                            "stdio server call arguments mismatch")
            response, eof = self.run_call_outcome(run, call_index)
            if value != "STDIO_TIMEOUT":
                self.assertIsNotNone(response, "stdio call response is missing")
            elif response is None:
                self.assertIsNotNone(eof, "timeout call had neither a delayed response nor same-run EOF")
            if response is None:
                continue
            frame = response.get("frame", {})
            self.assertIs(type(frame.get("id")), type(call.get("request_id")),
                          "stdio response request ID JSON type mismatch")
            self.assertEqual(frame.get("id"), call.get("request_id"),
                             "stdio response request ID mismatch")
            if value == "STDIO_SUCCESS":
                self.assertTrue(self.json_types_equal(frame.get("result", {}).get("content"),
                                                       [{"type": "text", "text": "Echo: STDIO_SUCCESS"}]))
            elif value == "STDIO_ISERROR":
                self.assertIs(frame.get("result", {}).get("isError"), True)
                self.assertTrue(self.json_types_equal(frame.get("result", {}).get("content"),
                                                       [{"type": "text", "text": "fixture isError failure"}]))
            elif value == "STDIO_PROTOCOL_ERROR":
                self.assertEqual(frame.get("error", {}).get("message"), "fixture protocol failure")
            else:
                self.assertEqual(frame.get("result", {}).get("content", [{}])[0].get("text"),
                                 "LATE_STDIO_SUCCESS")
        timeout_session, timeout_item = sessions["STDIO_TIMEOUT"]
        timeout_completions = [frame for frame in self.jsonl.frames
                               if frame.get("event") == "execution.completed"
                               and frame.get("sessionID") == timeout_session
                               and frame.get("itemID") == timeout_item]
        self.assertEqual(len(timeout_completions), 1,
                         "timeout session did not emit exactly one execution.completed through Agent EOF")
        with self.provider.lock:
            self.assertEqual(len(self.provider.requests), 8,
                             "delayed stdio response caused an extra model request before Agent EOF")
        self.assertEqual(hashlib.sha256(fixture_source.read_bytes()).hexdigest(), FIXTURE_SHA256,
                         "provided stdio-call fixture changed during run")
        self.assertEqual(server_path.read_bytes(), fixture_bytes, "stdio-call fixture copy changed during run")


if __name__ == "__main__":
    unittest.main()
