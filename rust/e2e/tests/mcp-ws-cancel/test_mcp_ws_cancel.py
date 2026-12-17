"""Public MCP WebSocket cancellation and disconnect checks."""

import json
import os
import queue
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


TESTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS_DIR / "mcp-ws-call"))
import test_mcp_ws_call as call_driver


ABORTED_ERROR = {"type": "aborted", "message": "Tool execution interrupted"}
ABORTED_CONTENT = json.dumps({"error": ABORTED_ERROR, "content": []}, separators=(",", ":"))
DISCONNECT_MESSAGE = 'MCP tool "open_terminal" on client "tui" failed: Connection closed'
DISCONNECT_CONTENT = json.dumps({
    "error": {"type": "tool.execution", "message": DISCONNECT_MESSAGE}, "content": [],
}, separators=(",", ":"))


class EventStream:
    def __init__(self, base_url, authorization):
        request = urllib.request.Request(base_url + "/api/event", headers={
            "Authorization": authorization,
            "Accept": "text/event-stream",
        })
        self.response = urllib.request.urlopen(request, timeout=20)
        self.status = self.response.status
        self.events = queue.Queue()
        self.seen = []
        self.errors = []
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        event_name = None
        data_lines = []
        try:
            while not self.stopping.is_set():
                line = self.response.readline()
                if not line:
                    break
                if line in (b"\n", b"\r\n"):
                    if data_lines:
                        raw = b"\n".join(data_lines).decode("utf-8")
                        try:
                            payload = json.loads(raw)
                            self.events.put({"sseEvent": event_name, "payload": payload})
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            self.errors.append("event stream emitted invalid JSON")
                    event_name = None
                    data_lines = []
                elif line.startswith(b"event:"):
                    event_name = line[6:].strip().decode("utf-8", errors="replace")
                elif line.startswith(b"data:"):
                    data_lines.append(line[5:].strip())
        except Exception:
            if not self.stopping.is_set():
                self.errors.append("event stream ended unexpectedly")
        finally:
            self.events.put(None)

    def next(self, timeout):
        try:
            item = self.events.get(timeout=timeout)
        except queue.Empty as error:
            raise AssertionError("event stream record did not arrive before deadline") from error
        if item is None:
            raise AssertionError("event stream reached EOF before expected record")
        self.seen.append(item)
        return item

    def wait_for(self, predicate, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            item = self.next(max(0.01, deadline - time.monotonic()))
            if predicate(item):
                return item
        raise AssertionError("expected public event did not arrive before deadline")

    def collect_quietly(self, timeout=0.15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                item = self.events.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                return
            if item is None:
                self.events.put(None)
                return
            self.seen.append(item)

    def close(self):
        self.stopping.set()
        self.response.close()
        self.thread.join(timeout=2)
        return not self.thread.is_alive()


class McpWebSocketCancelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-ws-cancel-")
        self.root = Path(self.temp.name).resolve()
        self.model = call_driver.ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()
        self.process = None
        self.client_process = None
        self.websockets = []
        self.event_stream = None

    def tearDown(self):
        if self.event_stream is not None:
            self.event_stream.close()
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        for process in (self.process, self.client_process):
            if process is not None:
                for stream in (process.stdin, process.stdout, process.stderr):
                    if stream is not None and not stream.closed:
                        stream.close()
        for websocket in self.websockets:
            try:
                websocket.socket.close()
            except OSError:
                pass
        if getattr(self, "product_output", None) is not None:
            self.product_output.thread.join(timeout=2)
        self.model.shutdown()
        self.model.server_close()
        self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def start_product(self, deny_tool=False):
        return call_driver.McpWebSocketCallTests.start_product(self, deny_tool)

    def api_request(self, method, path, body=None, timeout=10):
        return call_driver.McpWebSocketCallTests.api_request(self, method, path, body, timeout)

    def attach_raw(self):
        return call_driver.McpWebSocketCallTests.attach_raw(self)

    def wait_model_request(self, text, stage, timeout=15):
        return call_driver.McpWebSocketCallTests.wait_model_request(self, text, stage, timeout)

    def wait_idle(self, deadline):
        return call_driver.McpWebSocketCallTests.wait_idle(self, deadline)

    def history(self, session_id, deadline):
        return call_driver.McpWebSocketCallTests.history(self, session_id, deadline)

    def event_data(self, record):
        payload = record.get("payload")
        if not isinstance(payload, dict):
            return record.get("sseEvent"), {}
        kind = payload.get("type", payload.get("event", record.get("sseEvent")))
        data = payload.get("data", payload.get("properties", payload))
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                data = {}
        if isinstance(data, dict) and isinstance(data.get("properties"), dict) \
                and "sessionID" not in data:
            data = data["properties"]
        if kind is None and isinstance(data, dict):
            kind = data.get("type", data.get("event"))
        return kind, data if isinstance(data, dict) else {}

    def wait_interrupted_event(self, session_id):
        record = self.event_stream.wait_for(
            lambda item: self.event_data(item)[0] == "session.execution.interrupted"
            and self.event_data(item)[1].get("sessionID") == session_id,
            timeout=15,
        )
        kind, data = self.event_data(record)
        self.assertEqual(kind, "session.execution.interrupted")
        self.assertEqual(data.get("reason"), "user")
        return record

    def events_for_session(self, session_id):
        records = list(self.event_stream.seen)
        self.event_stream.collect_quietly()
        records.extend(self.event_stream.seen[len(records):])
        result = []
        for record in records:
            kind, data = self.event_data(record)
            if (isinstance(kind, str) and kind.startswith("session.execution.")
                    and data.get("sessionID") == session_id):
                result.append((kind, data))
        return result

    def terminal_events_for_session(self, session_id):
        terminal_names = {
            "session.execution.interrupted", "session.execution.completed",
            "session.execution.succeeded", "session.execution.failed", "session.execution.cancelled",
        }
        return [(kind, data) for kind, data in self.events_for_session(session_id)
                if kind in terminal_names]

    def create_prompt(self, suffix, value):
        status, response = self.api_request("POST", "/api/session", {
            "location": {"directory": str(self.project)},
        })
        self.assertIn(status, (200, 201), "public session creation failed")
        if isinstance(response, dict) and isinstance(response.get("data"), dict):
            response = response["data"]
        session_id = response.get("id", response.get("sessionID")) if isinstance(response, dict) else None
        self.assertTrue(isinstance(session_id, str) and session_id, "public session ID is missing")
        item_id = "item-" + uuid.uuid4().hex[:12]
        text = "WC_CALL:" + value + ":" + suffix + ":" + uuid.uuid4().hex[:8]
        status, _ = self.api_request("POST", "/api/session/" + urllib.parse.quote(session_id, safe="")
                                     + "/prompt", {"id": item_id, "text": text, "resume": True})
        self.assertIn(status, (200, 202), "public session prompt failed")
        return session_id, text

    def find_tool_history(self, messages, model_call_id):
        matches = []
        for index, message in enumerate(messages):
            if not isinstance(message, dict) or message.get("type") != "assistant":
                continue
            for block in message.get("content", []):
                if (isinstance(block, dict) and block.get("type") == "tool"
                        and block.get("id") == model_call_id):
                    matches.append((index, message, block))
        self.assertEqual(len(matches), 1, "history omitted or duplicated the original tool call")
        return matches[0]

    def assert_interrupted_history(self, messages, model_call_id):
        index, assistant, tool = self.find_tool_history(messages, model_call_id)
        self.assertEqual(assistant.get("finish"), "error")
        self.assertNotEqual(assistant.get("finish"), "tool-calls")
        self.assertEqual(tool.get("name"), call_driver.TOOL_NAME)
        state = tool.get("state", {})
        self.assertEqual(state.get("input"), {"message": "WS_INTERRUPT"})
        self.assertEqual(state.get("status"), "error")
        self.assertEqual(state.get("error"), ABORTED_ERROR)
        self.assertNotIn("LATE_WS_RESULT", json.dumps(messages, ensure_ascii=False))
        return index, assistant, tool

    def assert_disconnect_history(self, messages, model_call_id):
        index, assistant, tool = self.find_tool_history(messages, model_call_id)
        self.assertEqual(assistant.get("finish"), "tool-calls")
        self.assertEqual(tool.get("name"), call_driver.TOOL_NAME)
        state = tool.get("state", {})
        self.assertEqual(state.get("input"), {"message": "WS_DISCONNECT"})
        self.assertEqual(state.get("status"), "error")
        self.assertEqual(state.get("error"), {"type": "tool.execution", "message": DISCONNECT_MESSAGE})
        self.assertNotIn("Opened: WS_DISCONNECT", json.dumps(state, ensure_ascii=False),
                         "disconnected tool call contained a successful result")
        final_messages = [message for message in messages[index + 1:]
                          if isinstance(message, dict) and message.get("type") == "assistant"
                          and message.get("finish") == "stop"
                          and any(block.get("type") == "text" and block.get("text") == "FINISHED_WS_DISCONNECT"
                                  for block in message.get("content", []) if isinstance(block, dict))]
        self.assertEqual(len(final_messages), 1, "disconnect history omitted the final model answer")

    def assert_ws_frame_quiet(self, websocket, duration=0.1):
        deadline = time.monotonic() + duration
        received = []
        while time.monotonic() < deadline:
            try:
                frame = websocket.recv_json(timeout=max(0.01, deadline - time.monotonic()))
            except socket.timeout:
                break
            received.append(frame)
        return received

    def receive_cancelled(self, websocket, rpc_id, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = websocket.recv_json(timeout=max(0.01, deadline - time.monotonic()))
            if frame.get("method") != "notifications/cancelled":
                continue
            self.assertEqual(frame.get("jsonrpc"), "2.0")
            self.assertNotIn("id", frame)
            params = frame.get("params", {})
            self.assertIs(type(params.get("requestId")), type(rpc_id))
            self.assertEqual(params.get("requestId"), rpc_id)
            return frame
        self.fail("matching notifications/cancelled did not arrive before deadline")

    def close_raw_normally(self, websocket, timeout=5):
        websocket.send_frame(8, (1000).to_bytes(2, "big"))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            opcode, payload = websocket.recv_frame(timeout=max(0.01, deadline - time.monotonic()))
            if opcode == 9:
                websocket.send_frame(10, payload)
                continue
            if opcode != 8:
                continue
            self.assertGreaterEqual(len(payload), 2, "server close frame omitted status code")
            self.assertEqual(int.from_bytes(payload[:2], "big"), 1000,
                             "server did not acknowledge a normal WebSocket close")
            websocket.socket.close()
            return
        self.fail("server close acknowledgement did not arrive before deadline")

    def bridge_profiles(self):
        if not self.tmp.is_dir():
            return []
        return [path for path in self.tmp.iterdir() if path.name.startswith("opencode-rust-bridge-")]

    def capture_bridge_profiles(self):
        profiles = self.bridge_profiles()
        self.assertTrue(profiles, "no bridge profile existed before native close")
        for path in profiles:
            self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
            self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
        return profiles

    def wait_bridge_profiles_removed(self, profiles, deadline):
        while time.monotonic() < deadline:
            current = self.bridge_profiles()
            if not current and all(not profile.exists() for profile in profiles):
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profiles remained after native close")

    def native_close_request(self, timeout):
        request = urllib.request.Request(self.http_base + "/experimental/m2/command",
                                         data=json.dumps({"id": "close", "op": "close"}).encode(),
                                         headers={"Authorization": "Bearer " + self.token,
                                                  "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read())

    def close_product_with_profiles(self, timeout=10):
        profiles = self.capture_bridge_profiles()
        results = queue.Queue()

        def send_close():
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    results.put((None, None, "close deadline expired"))
                    return
                results.put((*self.native_close_request(remaining), None))
            except Exception:
                results.put((None, None, "close request failed"))

        started = time.monotonic()
        deadline = started + timeout
        thread = threading.Thread(target=send_close, daemon=True)
        thread.start()
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "native close deadline expired before response")
        status, body, error = results.get(timeout=remaining)
        self.assertIsNone(error, "native close request failed")
        self.assertEqual(status, 200, "native close control status mismatch")
        self.assertEqual(body, {"id": "close", "ok": True, "result": None})
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "native close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0, "product exit status mismatch")
        self.product_output.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.product_output.thread.is_alive(), "product output reader did not reach EOF")
        self.wait_bridge_profiles_removed(profiles, deadline)
        thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(thread.is_alive(), "native close request thread did not finish")
        self.assertLessEqual(time.monotonic() - started, timeout, "native close exceeded ten seconds")

    def test_user_interrupt_late_result_and_resume(self):
        self.start_product()
        self.event_stream = EventStream(self.http_base, self.basic)
        self.assertEqual(self.event_stream.status, 200, "public event stream did not open")
        websocket = self.attach_raw()
        value = "WS_INTERRUPT"
        model_call_id = "model-interrupt-" + uuid.uuid4().hex[:10]
        with self.model.lock:
            self.model.model_call_ids[value] = model_call_id
        session_id, text = self.create_prompt("interrupt", value)
        initial = self.wait_model_request(text, "call")
        self.assertEqual(initial.get("value"), value)
        self.assertEqual(initial.get("proposal", {}).get("id"), model_call_id)
        rpc_call = call_driver.McpWebSocketCallTests.receive_tool_call(
            self, websocket, session_id, value, timeout=15,
        )
        rpc_id = rpc_call.get("id")

        status, interrupted = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/interrupt", {},
        )
        self.assertEqual(status, 200, "public session interrupt failed")
        self.assertEqual(interrupted, {"interrupted": True})
        self.receive_cancelled(websocket, rpc_id)
        self.wait_interrupted_event(session_id)

        before_history = self.history(session_id, time.monotonic() + 15)
        self.assert_interrupted_history(before_history, model_call_id)
        with self.model.lock:
            self.assertEqual(len(self.model.requests), 1,
                             "user interrupt triggered an automatic model request")
        before_events = self.terminal_events_for_session(session_id)
        self.assertEqual([kind for kind, _ in before_events], ["session.execution.interrupted"],
                         "interrupted execution produced duplicate or conflicting terminal events")

        websocket.send_json({"jsonrpc": "2.0", "id": rpc_id, "result": {
            "content": [{"type": "text", "text": "LATE_WS_RESULT"}],
        }})
        after_history = self.history(session_id, time.monotonic() + 15)
        self.assertEqual(after_history, before_history, "late tool result changed public V2 history")
        self.assert_interrupted_history(after_history, model_call_id)
        with self.model.lock:
            self.assertEqual(len(self.model.requests), 1,
                             "late tool result triggered another model request before next prompt")
        quiet_frames = self.assert_ws_frame_quiet(websocket)
        self.assertFalse(any(frame.get("method") == "notifications/cancelled" for frame in quiet_frames),
                         "late result produced a duplicate cancellation notification")
        self.assertFalse(any(frame.get("error") for frame in quiet_frames),
                         "late result caused a JSON-RPC error before the next prompt")
        after_events = self.terminal_events_for_session(session_id)
        self.assertEqual([kind for kind, _ in after_events], ["session.execution.interrupted"],
                         "late result produced an additional terminal event")
        self.assertEqual(self.event_stream.errors, [], "public event stream emitted malformed records")

        next_item_id = "item-resume-" + uuid.uuid4().hex[:10]
        next_text = "WC_CALL:WS_INTERRUPT:resume:" + uuid.uuid4().hex[:8]
        status, _ = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt",
            {"id": next_item_id, "text": next_text, "resume": True},
        )
        self.assertIn(status, (200, 202), "resume prompt was not accepted")
        continuation = self.wait_model_request(next_text, "continue")
        call_driver.McpWebSocketCallTests.assert_model_continue(self, continuation, model_call_id, ABORTED_CONTENT)
        messages = self.history(session_id, time.monotonic() + 15)
        self.assert_interrupted_history(messages, model_call_id)
        final_messages = [message for message in messages
                          if isinstance(message, dict) and message.get("type") == "assistant"
                          and message.get("finish") == "stop"
                          and any(block.get("type") == "text" and block.get("text") == "FINISHED_WS_INTERRUPT"
                                  for block in message.get("content", []) if isinstance(block, dict))]
        self.assertEqual(len(final_messages), 1, "resume prompt did not finish with its expected model answer")
        with self.model.lock:
            self.assertEqual(len(self.model.requests), 2)
        resumed_frames = self.assert_ws_frame_quiet(websocket)
        self.assertFalse(any(frame.get("method") in ("tools/call", "notifications/cancelled")
                             or frame.get("error") for frame in resumed_frames),
                         "resumed prompt caused a replay or WebSocket error")
        self.close_raw_normally(websocket)
        self.assertTrue(self.event_stream.close(), "public event stream reader did not stop")
        self.event_stream = None
        self.close_product_with_profiles()

    def test_disconnect_error_then_owner_close(self):
        self.start_product()
        websocket = self.attach_raw()
        value = "WS_DISCONNECT"
        model_call_id = "model-disconnect-" + uuid.uuid4().hex[:10]
        with self.model.lock:
            self.model.model_call_ids[value] = model_call_id
        session_id, text = self.create_prompt("disconnect", value)
        initial = self.wait_model_request(text, "call")
        self.assertEqual(initial.get("proposal", {}).get("id"), model_call_id)
        call_driver.McpWebSocketCallTests.receive_tool_call(
            self, websocket, session_id, value, timeout=15,
        )
        self.close_raw_normally(websocket)
        continuation = self.wait_model_request(text, "continue")
        call_driver.McpWebSocketCallTests.assert_model_continue(
            self, continuation, model_call_id, DISCONNECT_CONTENT,
        )
        messages = self.history(session_id, time.monotonic() + 15)
        self.assert_disconnect_history(messages, model_call_id)
        with self.model.lock:
            self.assertEqual(sum(record.get("value") == value for record in self.model.requests), 2,
                             "disconnect caused a replay or extra model request")

        normal_value = "WS_AFTER_DISCONNECT"
        normal_model_id = "model-normal-" + uuid.uuid4().hex[:8]
        with self.model.lock:
            self.model.model_call_ids[normal_value] = normal_model_id
            self.model.request_counts[normal_value] = 1
        normal_item_id = "item-normal-" + uuid.uuid4().hex[:10]
        normal_text = "WC_CALL:" + normal_value + ":normal:" + uuid.uuid4().hex[:8]
        status, _ = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt",
            {"id": normal_item_id, "text": normal_text, "resume": True},
        )
        self.assertIn(status, (200, 202), "ordinary prompt after disconnect was not accepted")
        normal_request = self.wait_model_request(normal_text, "continue")
        tools = normal_request["body"].get("tools") or []
        self.assertFalse(any(tool.get("function", {}).get("name") == call_driver.TOOL_NAME for tool in tools),
                         "disconnected client tool remained advertised")
        normal_messages = self.history(session_id, time.monotonic() + 15)
        self.assertTrue(any(message.get("type") == "assistant" and message.get("finish") == "stop"
                            and any(block.get("type") == "text" and block.get("text") == "FINISHED_" + normal_value
                                    for block in message.get("content", []) if isinstance(block, dict))
                            for message in normal_messages if isinstance(message, dict)),
                        "ordinary prompt after disconnect did not complete")
        self.assert_disconnect_history(normal_messages, model_call_id)

        idle_websocket = self.attach_raw()
        self.assertIsNone(self.process.poll(), "product exited before owner close")
        self.close_product_from_control(idle_websocket)

    def close_product_from_control(self, websocket, timeout=10):
        profiles = self.capture_bridge_profiles()
        results = queue.Queue()

        def send_close():
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    results.put((None, None, "close deadline expired"))
                    return
                results.put((*self.native_close_request(remaining), None))
            except Exception:
                results.put((None, None, "close request failed"))

        started = time.monotonic()
        deadline = started + timeout
        thread = threading.Thread(target=send_close, daemon=True)
        thread.start()
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "owner close deadline expired before WebSocket response")
        opcode, payload = websocket.recv_frame(timeout=remaining)
        self.assertEqual(opcode, 8, "owner close did not send a WebSocket close frame")
        self.assertGreaterEqual(len(payload), 2, "owner close frame omitted its status code")
        self.assertEqual(int.from_bytes(payload[:2], "big"), 1012, "owner close status code mismatch")
        reason = payload[2:].decode("utf-8")
        self.assertEqual(reason, "location shut down", "owner close reason mismatch")
        websocket.socket.close()
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "owner close deadline expired before control response")
        status, body, error = results.get(timeout=remaining)
        self.assertIsNone(error, "native close control request failed")
        self.assertEqual(status, 200, "native close control status mismatch")
        self.assertEqual(body, {"id": "close", "ok": True, "result": None})
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "owner close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0,
                         "product exit status mismatch after owner close")
        self.product_output.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.product_output.thread.is_alive(), "product output reader did not reach EOF")
        self.wait_bridge_profiles_removed(profiles, deadline)
        thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(thread.is_alive(), "native close control did not finish")
        self.assertLessEqual(time.monotonic() - started, timeout, "owner close exceeded ten seconds")


if __name__ == "__main__":
    unittest.main()
