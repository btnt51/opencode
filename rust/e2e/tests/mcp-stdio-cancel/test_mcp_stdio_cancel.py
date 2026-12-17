"""Public stdio MCP cancellation checks for cooperative interrupt and Agent close."""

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


FIXTURE_SHA256 = "44e955dced4ddb04f1d3b833ed87338b56091e9f2c92f20c2a50e3aebdd6a9ad"
COOPERATIVE_VALUE = "STDIO_INTERRUPT"
HOLD_VALUE = "STDIO_HOLD"
ABORTED_CONTENT = json.dumps({
    "error": {"type": "aborted", "message": "Tool execution interrupted"},
    "content": [],
}, ensure_ascii=False, separators=(",", ":"))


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
        self.call_ids = {}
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
        text = str(latest_user)
        value = next((item for item in (COOPERATIVE_VALUE, HOLD_VALUE) if item in json.dumps(messages)), None)
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        is_next = "NEXT" in text
        stage = "next" if is_next else ("continue" if tool_messages else "call")
        with self.server.lock:
            self.server.requests.append({
                "path": self.path,
                "value": value,
                "stage": stage,
                "received_at_ns": time.monotonic_ns(),
                "body": body,
                "toolMessages": tool_messages,
            })
            model_call_id = self.server.call_ids.get(value)

        if is_next:
            delta = {"role": "assistant", "content": "STDIO_NEXT_DONE"}
            finish_reason = "stop"
        elif stage == "continue":
            delta = {"role": "assistant", "content": "UNEXPECTED_CONTINUATION"}
            finish_reason = "stop"
        else:
            delta = {"role": "assistant", "tool_calls": [{
                "index": 0,
                "id": model_call_id,
                "type": "function",
                "function": {"name": "echo_echo", "arguments": json.dumps({"message": value})},
            }]}
            finish_reason = "tool_calls"

        model = body.get("model", "fixture-model")
        first = {
            "id": "mcp-stdio-cancel-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
        }
        terminal = {
            "id": "mcp-stdio-cancel-model",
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


class MCPStdioCancelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-stdio-cancel-")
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

    def read_events(self, path):
        if not path.is_file():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows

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

    def matching_rows(self, run, event_name, after_index=0):
        return [row for row in run["events"][after_index + 1:] if row.get("event") == event_name]

    def wait_for_call_pending(self, event_path, value, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rows = self.read_events(event_path)
            matches = []
            for run in self.server_runs(rows):
                for index, row in enumerate(run["events"]):
                    if row.get("event") == "call" and row.get("arguments", {}).get("message") == value:
                        matches.append((run, index, row))
            self.assertLessEqual(len(matches), 1, "duplicate stdio call observed before cancellation")
            if matches:
                run, call_index, call = matches[0]
                pending = self.matching_rows(run, "pending", call_index)
                if pending:
                    return run, call_index, call, pending[0]
            time.sleep(0.02)
        self.fail("pending stdio call marker did not appear before deadline")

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

    def history_when_completed(self, session_id, item_id, request_prefix):
        deadline = time.monotonic() + 30
        attempt = 0
        while time.monotonic() < deadline:
            result = self.history(session_id, request_prefix + "-" + str(attempt))
            last_execution = result.get("lastExecution")
            if (isinstance(last_execution, dict) and last_execution.get("itemID") == item_id
                    and last_execution.get("status") == "completed"):
                return result
            attempt += 1
            time.sleep(0.05)
        self.fail("completed public session history did not arrive before deadline")

    def bridge_profiles(self, tmp):
        profiles = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                profiles.append(path)
        return profiles

    def create_profile(self, case):
        outer = self.root / case
        root = outer / "project"
        control = outer / "control"
        tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state = [
            control / name for name in ("tmp", "home", "xdg-config", "xdg-data", "xdg-cache", "xdg-state")
        ]
        for path in (root, control, tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state):
            path.mkdir(parents=True, exist_ok=True)
        source = self.required_path("OPENCODE_TEST_MCP_STDIO_FIXTURE")
        python = self.required_path("OPENCODE_TEST_MCP_STDIO_PYTHON")
        source_bytes = source.read_bytes()
        self.assertEqual(hashlib.sha256(source_bytes).hexdigest(), FIXTURE_SHA256,
                         "provided cancellation fixture SHA-256 mismatch")
        server_path = root / "cancel-server.py"
        server_path.write_bytes(source_bytes)
        self.assertEqual(server_path.read_bytes(), source_bytes, "cancellation fixture copy changed during setup")
        value = COOPERATIVE_VALUE if case == "cooperative" else HOLD_VALUE
        mcp = {"servers": {"echo": {
            "type": "local",
            "command": [str(python), str(server_path)],
            "cwd": str(root),
            "environment": {"MCP_CATALOG_MARKER": "local-catalog", "MCP_CANCEL_MODE": case},
            "codemode": False,
            "protocol": "legacy",
            "timeout": {"execution": 30000},
        }}}
        config = {
            "mcp": mcp,
            "sandbox": {"enabled": True, "network": {"tools": "none", "mcp": {"allow": ["echo"]}}},
        }
        (control / "config.json").write_text(json.dumps(config), encoding="utf-8")
        policy = control / "policy.json"
        policy.write_text(json.dumps({"enabled": True, "allow": ["echo"]}), encoding="utf-8")
        permissions = control / "permissions.json"
        permissions.write_text(json.dumps({
            "projectID": "p",
            "agentRules": [{"action": "echo_echo", "resource": "*", "effect": "allow"}],
        }), encoding="utf-8")
        instructions = control / "instructions"
        instructions.mkdir()
        database = control / "session.sqlite"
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
        return {"outer": outer, "root": root, "control": control, "tmp": tmp,
                "server_path": server_path, "server_source": source, "server_bytes": source_bytes,
                "value": value, "mode": case}

    def send_jsonl(self, request):
        response = self.jsonl.send(request)
        self.assertIs(response.get("ok"), True, "Agent JSONL request failed")
        return response

    def close_agent(self, profile, close_id, session_id=None, item_id=None, reason=None, model_call_id=None):
        active_rows = self.read_events(profile["root"] / "cancel-events.jsonl")
        active_runs = [run for run in self.server_runs(active_rows)
                       if not any(row.get("event") == "eof" for row in run["events"])]
        active_start_times = [run["start"].get("monotonic_ns") for run in active_runs]
        if reason == "shutdown":
            run, call_index, _ = self.find_call_run(active_rows, profile["value"])
            self.assertFalse(any(row.get("event") == "eof" for row in run["events"][call_index + 1:]),
                             "held stdio call closed before Agent close")
            self.assertIn(run["start"].get("monotonic_ns"), active_start_times,
                          "held stdio call server was not active before Agent close")
        profiles = self.bridge_profiles(profile["tmp"])
        self.assertTrue(profiles, "no bridge profile was observed before close")
        close_started = time.monotonic()
        close_started_ns = time.monotonic_ns()
        deadline = close_started + 10
        closed = self.jsonl.send({"id": close_id, "op": "close"}, timeout=max(0, deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(closed, {"id": close_id, "ok": True, "result": None}),
                        "Agent close response mismatch")
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.jsonl.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.jsonl.thread.is_alive(), "Agent stdout reader did not reach EOF")
        self.assertFalse(self.jsonl.errors, "Agent JSONL reader reported invalid output")
        frames = self.jsonl.frames
        if reason is not None:
            interruptions = [frame for frame in frames
                             if frame.get("event") == "execution.interrupted"
                             and frame.get("sessionID") == session_id and frame.get("itemID") == item_id
                             and frame.get("reason") == reason]
            self.assertEqual(len(interruptions), 1,
                             "active execution interruption was not reported exactly once")
            self.assertFalse(any(frame.get("event") == "execution.completed"
                                 and frame.get("sessionID") == session_id
                                 and frame.get("itemID") == item_id for frame in frames),
                             "interrupted execution completed successfully")
            self.assertFalse(any(frame.get("event") == "tool.completed"
                                 and frame.get("sessionID") == session_id
                                 and frame.get("itemID") == item_id
                                 and frame.get("callID") == model_call_id for frame in frames),
                             "held tool call emitted tool.completed")
        while time.monotonic() < deadline:
            current_profiles = self.bridge_profiles(profile["tmp"])
            rows = self.read_events(profile["root"] / "cancel-events.jsonl")
            runs = self.server_runs(rows)
            if not current_profiles and all(not path.exists() for path in profiles) \
                    and all(any(run["start"].get("monotonic_ns") == started
                                and any(row.get("event") == "eof" for row in run["events"])
                                and next(row.get("monotonic_ns", 0) for row in run["events"]
                                         if row.get("event") == "eof") >= close_started_ns
                                for run in runs) for started in active_start_times):
                break
            time.sleep(0.02)
        self.assertTrue(not self.bridge_profiles(profile["tmp"])
                        and all(not path.exists() for path in profiles),
                        "bridge profile remained after close")
        final_rows = self.read_events(profile["root"] / "cancel-events.jsonl")
        final_runs = self.server_runs(final_rows)
        for started in active_start_times:
            same_run = next((run for run in final_runs if run["start"].get("monotonic_ns") == started), None)
            self.assertIsNotNone(same_run, "active stdio server run disappeared")
            eof = next((row for row in same_run["events"] if row.get("event") == "eof"), None)
            self.assertIsNotNone(eof, "active stdio server run did not receive EOF")
            self.assertGreaterEqual(eof.get("monotonic_ns", 0), close_started_ns,
                                    "server run received EOF before Agent close began")
        self.assertLessEqual(time.monotonic() - close_started, 10, "Agent close exceeded ten seconds")
        self.assertEqual(sum(frame.get("id") == close_id for frame in frames), 1,
                         "Agent emitted duplicate close responses")
        return frames, time.monotonic() - close_started

    def model_call_id(self, value):
        with self.provider.lock:
            return self.provider.call_ids[value]

    def wait_call_pending(self, profile, value):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            rows = self.read_events(profile["root"] / "cancel-events.jsonl")
            matches = []
            for run in self.server_runs(rows):
                for index, row in enumerate(run["events"]):
                    if row.get("event") == "call" and row.get("arguments", {}).get("message") == value:
                        matches.append((run, index, row))
            self.assertLessEqual(len(matches), 1, "duplicate stdio call observed before cancellation")
            if matches:
                run, call_index, call = matches[0]
                pending = next((row for row in run["events"][call_index + 1:]
                                if row.get("event") == "pending"), None)
                if pending is not None:
                    return run, call_index, call, pending
            time.sleep(0.02)
        self.fail("server pending event did not appear")

    def assert_call_details(self, run, call, pending, value):
        self.assertEqual(call.get("name"), "echo")
        self.assertTrue(self.json_types_equal(call.get("arguments"), {"message": value}),
                        "stdio MCP call arguments mismatch")
        self.assertIs(type(pending.get("request_id")), type(call.get("request_id")))
        self.assertEqual(pending.get("request_id"), call.get("request_id"))
        self.assertEqual(sum(row.get("event") == "call" for row in run["events"]), 1,
                         "server run retried the held MCP call")
        self.assertFalse(any(row.get("event") == "watchdog" for row in run["events"]),
                         "cancellation fixture watchdog fired")

    def assert_cooperative_cancel(self, run, call):
        request_id = call.get("request_id")
        self.assertEqual(sum(row.get("event") == "call" for row in run["events"]), 1,
                         "cooperative server retried the interrupted call")
        cancels = [row for row in run["events"] if row.get("event") == "cancel"]
        self.assertEqual(len(cancels), 1, "cooperative run did not record exactly one cancel")
        cancel = cancels[0]
        self.assertEqual(cancel.get("version"), "2.0")
        self.assertIs(cancel.get("has_id"), False)
        self.assertIs(cancel.get("matches"), True)
        self.assertIs(type(cancel.get("request_id")), type(request_id))
        self.assertEqual(cancel.get("request_id"), request_id)
        stopped = [row for row in run["events"] if row.get("event") == "stopped"]
        self.assertEqual(len(stopped), 1, "cooperative worker did not report one stop")
        self.assertIs(type(stopped[0].get("request_id")), type(request_id))
        self.assertEqual(stopped[0].get("request_id"), request_id)

    def assert_fixture_unchanged(self, profile):
        self.assertEqual(hashlib.sha256(profile["server_source"].read_bytes()).hexdigest(), FIXTURE_SHA256,
                         "provided cancellation fixture changed during run")
        self.assertEqual(profile["server_path"].read_bytes(), profile["server_bytes"],
                         "cancellation fixture copy changed during run")

    def test_cooperative_cancel_preserves_next_prompt(self):
        profile = self.create_profile("cooperative")
        session_id = "s-c-" + uuid.uuid4().hex[:10]
        first_item = "i-c-" + uuid.uuid4().hex[:10]
        next_item = "i-n-" + uuid.uuid4().hex[:10]
        model_call_id = "model-coop-" + uuid.uuid4().hex[:10]
        with self.provider.lock:
            self.provider.call_ids[COOPERATIVE_VALUE] = model_call_id

        created = self.send_jsonl({"id": "create", "op": "session.create", "sessionID": session_id})
        self.assertTrue(self.json_types_equal(created.get("result"), {"sessionID": session_id}),
                        "cooperative session.create result mismatch")
        prompted = self.send_jsonl({
            "id": "prompt-interrupt",
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": first_item,
            "text": "Use echo_echo to call echo with STDIO_INTERRUPT.",
            "resume": True,
        })
        self.assertTrue(self.json_types_equal(prompted.get("result"), {
            "sessionID": session_id, "itemID": first_item,
        }), "cooperative prompt acknowledgement mismatch")
        run, call_index, call, pending = self.wait_call_pending(profile, COOPERATIVE_VALUE)
        self.assert_call_details(run, call, pending, COOPERATIVE_VALUE)
        self.assertEqual(run["start"].get("mode"), "cooperative")
        model_call_id = self.model_call_id(COOPERATIVE_VALUE)
        with self.provider.lock:
            requests_before_interrupt = list(self.provider.requests)
        self.assertEqual(len(requests_before_interrupt), 1, "model retried before cooperative interrupt")

        interrupted = self.jsonl.send({
            "id": "interrupt",
            "op": "session.interrupt",
            "sessionID": session_id,
            "awaitSettlement": True,
        }, timeout=10)
        self.assertIs(interrupted.get("ok"), True, "session.interrupt failed")
        self.assertIs(interrupted.get("result", {}).get("interrupted"), True,
                      "session.interrupt did not report interruption")
        current_rows = self.read_events(profile["root"] / "cancel-events.jsonl")
        current_run, _, current_call = self.find_call_run(current_rows, COOPERATIVE_VALUE)
        interrupted_event = self.jsonl.event(
            lambda frame: frame.get("event") == "execution.interrupted"
            and frame.get("sessionID") == session_id and frame.get("itemID") == first_item
            and frame.get("reason") == "user",
            timeout=10,
        )
        self.assertEqual(interrupted_event.get("reason"), "user")
        self.assert_cooperative_cancel(current_run, current_call)
        interrupted_history = self.history(session_id, "history-after-interrupt")
        interrupted_tool_messages = [message for message in interrupted_history.get("messages", [])
                                     if message.get("role") == "tool"
                                     and message.get("tool_call_id") == model_call_id]
        self.assertEqual(len(interrupted_tool_messages), 1,
                         "interrupted history omitted or duplicated the aborted tool result")
        self.assertEqual(interrupted_tool_messages[0].get("status"), "aborted")
        self.assertEqual(interrupted_tool_messages[0].get("error", {}).get("type"), "aborted")
        self.assertTrue(self.json_types_equal(interrupted_tool_messages[0].get("content"), ABORTED_CONTENT),
                        "interrupted history content differs from the normalized aborted result")
        frames = self.jsonl.frames
        self.assertEqual(sum(frame.get("event") == "execution.interrupted"
                             and frame.get("sessionID") == session_id and frame.get("itemID") == first_item
                             and frame.get("reason") == "user" for frame in frames), 1)
        self.assertFalse(any(frame.get("event") == "execution.completed" and frame.get("sessionID") == session_id
                             and frame.get("itemID") == first_item for frame in frames),
                         "interrupted first item completed successfully")
        self.assertFalse(any(frame.get("event") == "tool.completed" and frame.get("sessionID") == session_id
                             and frame.get("itemID") == first_item and frame.get("callID") == model_call_id
                             for frame in frames), "cancelled tool emitted tool.completed")
        with self.provider.lock:
            self.assertEqual(len(self.provider.requests), 1, "cooperative cancellation retried the model call")

        next_prompt = self.send_jsonl({
            "id": "prompt-next",
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": next_item,
            "text": "NEXT: finish with STDIO_NEXT_DONE.",
            "resume": True,
        })
        self.assertIs(next_prompt.get("ok"), True, "next cooperative prompt was not accepted")
        completed_event = self.jsonl.event(
            lambda frame: frame.get("event") == "execution.completed"
            and frame.get("sessionID") == session_id and frame.get("itemID") == next_item,
            timeout=30,
        )
        self.assertEqual(completed_event.get("itemID"), next_item)
        history = self.history_when_completed(session_id, next_item, "coop-completed")
        current_rows = self.read_events(profile["root"] / "cancel-events.jsonl")
        current_run, _, _ = self.find_call_run(current_rows, COOPERATIVE_VALUE)
        self.assertEqual(sum(row.get("event") == "call" for row in current_run["events"]), 1,
                         "cooperative continuation retried the cancelled MCP call")
        tool_messages = [message for message in history.get("messages", [])
                         if message.get("role") == "tool" and message.get("tool_call_id") == model_call_id]
        self.assertEqual(len(tool_messages), 1, "cooperative history duplicated or omitted the aborted tool result")
        self.assertEqual(tool_messages[0].get("status"), "aborted", "history tool status mismatch")
        self.assertEqual(tool_messages[0].get("error", {}).get("type"), "aborted")
        self.assertTrue(self.json_types_equal(tool_messages[0].get("content"), ABORTED_CONTENT),
                        "cooperative history did not retain the aborted tool result")
        self.assertEqual(json.loads(tool_messages[0]["content"]).get("error", {}).get("type"), "aborted")
        self.assertNotIn("Echo: STDIO_INTERRUPT", json.dumps(history, ensure_ascii=False))
        self.assertEqual(history.get("lastExecution", {}).get("itemID"), next_item)
        self.assertEqual(history.get("lastExecution", {}).get("status"), "completed")
        self.assertIsNone(history.get("lastExecution", {}).get("reason"),
                          "completed next item has a non-null terminal reason")
        messages = history.get("messages", [])
        next_user_index = next((index for index, message in enumerate(messages)
                                if message.get("role") == "user" and message.get("itemID") == next_item), None)
        self.assertIsNotNone(next_user_index, "next item user message is missing from history")
        self.assertEqual(messages[next_user_index].get("content"), "NEXT: finish with STDIO_NEXT_DONE.")
        self.assertLess(next_user_index + 1, len(messages), "assistant response after next item is missing")
        self.assertEqual(messages[next_user_index + 1].get("role"), "assistant")
        self.assertEqual(messages[next_user_index + 1].get("content"), "STDIO_NEXT_DONE",
                         "completed next item assistant content mismatch")
        with self.provider.lock:
            requests = list(self.provider.requests)
        self.assertEqual(len(requests), 2, "cooperative recovery issued an unexpected model request")
        continuation = [request for request in requests if request.get("stage") == "next"]
        self.assertEqual(len(continuation), 1)
        next_tool_messages = [message for message in continuation[0].get("toolMessages", [])
                              if message.get("tool_call_id") == model_call_id]
        self.assertEqual(len(next_tool_messages), 1)
        self.assertTrue(self.json_types_equal(next_tool_messages[0].get("content"), ABORTED_CONTENT))
        self.assertEqual(sum(message.get("role") == "tool" and message.get("tool_call_id") == model_call_id
                             for message in history.get("messages", [])), 1,
                         "cooperative history contains duplicate aborted results")

        frames, close_elapsed = self.close_agent(profile, "close", reason=None)
        self.assertLessEqual(close_elapsed, 10)
        final_rows = self.read_events(profile["root"] / "cancel-events.jsonl")
        run, _, final_call = self.find_call_run(final_rows, COOPERATIVE_VALUE)
        self.assertTrue(any(row.get("event") == "eof" for row in run["events"]),
                        "cooperative stdio server did not receive EOF")
        self.assert_cooperative_cancel(run, final_call)
        self.assertFalse(any(row.get("event") == "watchdog" for row in run["events"]))
        self.assertEqual(sum(frame.get("event") == "execution.interrupted"
                             and frame.get("sessionID") == session_id and frame.get("itemID") == first_item
                             and frame.get("reason") == "user" for frame in frames), 1)
        self.assertFalse(any(frame.get("event") == "execution.completed" and frame.get("sessionID") == session_id
                             and frame.get("itemID") == first_item for frame in frames))
        self.assertFalse(any(frame.get("event") == "retry.scheduled" and frame.get("sessionID") == session_id
                             and frame.get("itemID") == first_item for frame in frames),
                         "interrupted item scheduled a retry before EOF")
        self.assertFalse(any(frame.get("event") == "tool.completed" and frame.get("sessionID") == session_id
                             and frame.get("itemID") == first_item and frame.get("callID") == model_call_id
                             for frame in frames))
        with self.provider.lock:
            self.assertEqual(len(self.provider.requests), 2,
                             "cooperative cancellation produced an extra model retry before EOF")
        self.assert_fixture_unchanged(profile)
        stop = next(row for row in run["events"] if row.get("event") == "stopped")
        cancel = next(row for row in run["events"] if row.get("event") == "cancel")
        print("stdio cooperative evidence: pending-to-cancel="
              + format((cancel["monotonic_ns"] - pending["monotonic_ns"]) / 1_000_000, ".1f")
              + "ms; cancel-to-stop="
              + format((stop["monotonic_ns"] - cancel["monotonic_ns"]) / 1_000_000, ".1f")
              + "ms; close=" + format(close_elapsed * 1000, ".1f") + "ms")

    def test_hold_close_cancels_pending_stdio_call(self):
        profile = self.create_profile("hold")
        session_id = "s-h-" + uuid.uuid4().hex[:10]
        item_id = "i-h-" + uuid.uuid4().hex[:10]
        model_call_id = "model-hold-" + uuid.uuid4().hex[:10]
        with self.provider.lock:
            self.provider.call_ids[HOLD_VALUE] = model_call_id

        created = self.send_jsonl({"id": "create", "op": "session.create", "sessionID": session_id})
        self.assertTrue(self.json_types_equal(created.get("result"), {"sessionID": session_id}),
                        "hold session.create result mismatch")
        prompted = self.send_jsonl({
            "id": "prompt-hold",
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": item_id,
            "text": "Use echo_echo to call echo with STDIO_HOLD.",
            "resume": True,
        })
        self.assertTrue(self.json_types_equal(prompted.get("result"), {
            "sessionID": session_id, "itemID": item_id,
        }), "hold prompt acknowledgement mismatch")
        run, call_index, call, pending = self.wait_call_pending(profile, HOLD_VALUE)
        self.assert_call_details(run, call, pending, HOLD_VALUE)
        self.assertEqual(run["start"].get("mode"), "hold")
        with self.provider.lock:
            self.assertEqual(len(self.provider.requests), 1, "hold model request count mismatch")

        frames, close_elapsed = self.close_agent(profile, "close-held", session_id, item_id,
                                                 "shutdown", model_call_id)
        final_rows = self.read_events(profile["root"] / "cancel-events.jsonl")
        run, call_index, call = self.find_call_run(final_rows, HOLD_VALUE)
        self.assertTrue(any(row.get("event") == "eof" for row in run["events"][call_index + 1:]),
                        "hold server did not receive EOF after close")
        self.assertFalse(any(row.get("event") == "watchdog" for row in run["events"]),
                         "hold server watchdog fired")
        self.assertFalse(any(row.get("event") == "response" for row in run["events"][call_index + 1:]),
                         "hold server returned a tool result")
        with self.provider.lock:
            self.assertEqual(len(self.provider.requests), 1, "hold close caused an extra model request")
        self.assert_fixture_unchanged(profile)
        self.assertLessEqual(close_elapsed, 10)
        print("stdio hold evidence: EOF observed; close=" + format(close_elapsed * 1000, ".1f") + "ms")
