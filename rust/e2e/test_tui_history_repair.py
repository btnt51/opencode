"""Public compatibility checks for historical TUI history repair."""

import base64
import json
import os
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BUN = os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun")
TOKEN = "history_repair_token_0123456789_abcdefghijklmnopqrstuvwxyz"
MODEL = "fixture"
REPLY = "identical assistant reply"


class Provider:
    def __init__(self):
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                owner.requests.append(payload)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                try:
                    for chunk in ("identical assistant ", "reply"):
                        event = {"id": "history-fixture", "object": "chat.completion.chunk", "model": MODEL,
                                 "choices": [{"index": 0, "delta": {"content": chunk}, "finish_reason": None}]}
                        self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
                        self.wfile.flush()
                    final = {"id": "history-fixture", "object": "chat.completion.chunk", "model": MODEL,
                             "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
                    self.wfile.write(("data: " + json.dumps(final) + "\n\n").encode())
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)


class NativeServer:
    def __init__(self, binary, db, directory, provider):
        self.db = Path(db)
        self.directory = Path(directory)
        self.provider = provider
        self.process = None
        env = os.environ.copy()
        env.update({"OPENCODE_RUST_HTTP_TOKEN": TOKEN,
                    "OPENCODE_TEST_HOME": str(self.db.parent / "home"),
                    "XDG_CONFIG_HOME": str(self.db.parent / "config"),
                    "XDG_DATA_HOME": str(self.db.parent / "data"),
                    "XDG_STATE_HOME": str(self.db.parent / "state"),
                    "XDG_CACHE_HOME": str(self.db.parent / "cache")})
        env.pop("OPENROUTER_API_KEY", None)
        self.env = env
        self.binary = str(binary)
        self.base = None
        try:
            self.start()
        except Exception:
            self._kill()
            raise

    def start(self):
        command = [self.binary, "serve", "--tui-compat", "on", "--tool-policy", "none", "--db", str(self.db),
                   "--directory", str(self.directory), "--base-url", self.provider.url, "--model", MODEL,
                   "--bun", BUN, "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0",
                   "--timeout-ms", "15000", "--max-steps", "1"]
        self.process = subprocess.Popen(command, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=True, start_new_session=True)
        selector = selectors.DefaultSelector()
        selector.register(self.process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + 75
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError("compiled server exited before public ready response")
            if selector.select(0.2):
                line = self.process.stdout.readline()
                if not line:
                    continue
                ready = json.loads(line)
                if ready.get("event") == "ready" and ready.get("url", "").startswith("http://127.0.0.1:"):
                    self.base = ready["url"].rstrip("/")
                    return
        raise AssertionError("compiled server did not become ready within 75 seconds")

    def api(self, method, path, data=None, token=TOKEN):
        headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=None if data is None else json.dumps(data).encode(),
                          headers=headers, method=method)
        try:
            with urlopen(request, timeout=5) as response:
                body = response.read()
                return response.status, json.loads(body) if body else None
        except HTTPError as error:
            body = error.read()
            try:
                parsed = json.loads(body)
            except (ValueError, UnicodeDecodeError):
                parsed = body.decode("utf-8", "replace")
            return error.code, parsed

    def command(self, payload):
        request = Request(self.base + "/experimental/m2/command", data=json.dumps(payload).encode(),
                          headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
        with urlopen(request, timeout=5) as response:
            return json.loads(response.read())

    def stop(self):
        if self.process is None:
            return
        if self.process.poll() is None:
            try:
                self.command({"id": 90, "op": "close"})
                self.process.wait(timeout=10)
            except Exception:
                self._kill()
        if self.process.stdout is not None:
            self.process.stdout.close()

    def _kill(self):
        if self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=2)
        if self.process.stdout is not None:
            self.process.stdout.close()


class JsonlAgent:
    def __init__(self, binary, db, directory, provider):
        env = os.environ.copy()
        env.update({"OPENCODE_RUST_HTTP_TOKEN": TOKEN,
                    "OPENCODE_TEST_HOME": str(Path(db).parent / "home"),
                    "XDG_CONFIG_HOME": str(Path(db).parent / "config"),
                    "XDG_DATA_HOME": str(Path(db).parent / "data"),
                    "XDG_STATE_HOME": str(Path(db).parent / "state"),
                    "XDG_CACHE_HOME": str(Path(db).parent / "cache")})
        env.pop("OPENROUTER_API_KEY", None)
        command = [str(binary), "agent", "--db", str(db), "--directory", str(directory), "--base-url", provider.url,
                   "--model", MODEL, "--bun", BUN, "--host", os.environ["OPENCODE_BRIDGE_HOST"],
                   "--timeout-ms", "15000", "--max-steps", "1"]
        self.process = subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, start_new_session=True, bufsize=0)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)
        self.buffer = bytearray()
        self.events = []
        try:
            ready = self.read(timeout=75)
            if ready.get("event") != "ready" or ready.get("protocol") != "m2a/2":
                raise AssertionError("compiled agent did not report its public ready protocol")
        except Exception:
            self.close()
            raise

    def read(self, timeout):
        deadline = time.monotonic() + timeout
        while True:
            newline = self.buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.buffer[:newline])
                del self.buffer[:newline + 1]
                return json.loads(line)
            if self.process.poll() is not None:
                raise AssertionError("compiled agent exited before its public JSONL reply")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError("compiled agent did not produce a public JSONL frame in time")
            if self.selector.select(min(0.2, remaining)):
                chunk = os.read(self.process.stdout.fileno(), 4096)
                if not chunk:
                    raise AssertionError("compiled agent closed its public JSONL stream")
                self.buffer.extend(chunk)

    def send(self, payload):
        self.process.stdin.write((json.dumps(payload) + "\n").encode())
        self.process.stdin.flush()

    def read_reply(self, request_id, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self.read(max(0.1, deadline - time.monotonic()))
            if frame.get("id") == request_id:
                return frame
            self.events.append(frame)
        raise AssertionError("compiled agent did not return the requested public JSONL reply")

    def close(self):
        if self.process.poll() is None:
            try:
                self.send({"id": 3, "op": "close"})
                reply = self.read_reply(3, timeout=10)
                if reply.get("ok") is not True:
                    raise AssertionError("compiled agent did not acknowledge close")
                self.process.wait(timeout=10)
            except Exception:
                if self.process.poll() is None:
                    try:
                        os.killpg(self.process.pid, signal.SIGTERM)
                        self.process.wait(timeout=2)
                    except (ProcessLookupError, subprocess.TimeoutExpired):
                        try:
                            os.killpg(self.process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        self.process.wait(timeout=2)
        for stream in (self.process.stdin, self.process.stdout):
            if stream is not None:
                stream.close()


class HistoryRepairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="tui-history-repair-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "history.db"
        self.directory = self.root / "project"
        self.directory.mkdir()
        self.provider = Provider()
        self.addCleanup(self.provider.close)
        self.servers = []
        self.addCleanup(self.stop_servers)
        self.agents = []
        self.addCleanup(self.close_agents)

    def stop_servers(self):
        for server in reversed(self.servers):
            server.stop()

    def close_agents(self):
        for agent in reversed(self.agents):
            agent.close()

    def server(self, binary):
        result = NativeServer(binary, self.db, self.directory, self.provider)
        self.servers.append(result)
        return result

    def api_create(self, server, session_id):
        status, result = server.api("POST", "/api/session", {"id": session_id, "agent": "rust",
                                "model": {"id": MODEL, "providerID": "rust"},
                                "location": {"directory": str(self.directory)}})
        self.assertEqual(status, 200)
        self.assertEqual(result["data"]["id"], session_id)

    def api_prompt(self, server, session_id, item_id, text):
        status, result = server.api("POST", f"/api/session/{session_id}/prompt", {"id": item_id, "text": text})
        self.assertEqual(status, 200)
        self.assertEqual(result["data"]["id"], item_id)
        return result["data"]

    def wait_for_assistants(self, server, session_id, count):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            status, page = server.api("GET", f"/api/session/{session_id}/message?limit=20&order=asc")
            self.assertEqual(status, 200)
            assistants = [message for message in page["data"] if message.get("type") == "assistant"]
            if len(assistants) >= count:
                return page["data"]
            time.sleep(0.05)
        raise AssertionError("public message history did not reach the expected assistant count")

    def native_history(self, server, session_id, command_id=1):
        response = server.command({"id": command_id, "op": "session.history", "sessionID": session_id})
        self.assertEqual(response.get("id"), command_id)
        self.assertIs(response.get("ok"), True)
        self.assertEqual(response.get("result", {}).get("sessionID"), session_id)
        return response["result"]

    @staticmethod
    def visible_text(message):
        if message.get("type") == "user":
            return message.get("text", "")
        return "".join(part.get("text", "") for part in message.get("content", []))

    def test_old_projection_repairs_history_and_stays_stable(self):
        old = self.server(os.environ["OPENCODE_RUST_OLD_BIN"])
        session_id = "repair_history"
        self.api_create(old, session_id)
        first_admission = self.api_prompt(old, session_id, "history_user_one", "HISTORY_ONE")
        old_messages = self.wait_for_assistants(old, session_id, 1)
        second_admission = self.api_prompt(old, session_id, "history_user_two", "HISTORY_TWO")
        old_messages = self.wait_for_assistants(old, session_id, 2)
        old_assistants = [message for message in old_messages if message.get("type") == "assistant"]
        self.assertEqual([message.get("type") for message in old_messages], ["assistant", "assistant"],
                         "historical fixture is not missing its displayed users")
        self.assertEqual([self.visible_text(message) for message in old_assistants], [REPLY, REPLY])
        self.assertNotEqual(old_assistants[0]["id"], old_assistants[1]["id"])
        native_before = self.native_history(old, session_id)
        old_assistant_values = [(message["id"], self.visible_text(message), message["time"]["created"])
                                for message in old_assistants]
        old.stop()

        current = self.server(os.environ["OPENCODE_RUST_BIN"])
        path = f"/api/session/{session_id}/message?limit=20&order=asc"
        status, asc_page = current.api("GET", path)
        self.assertEqual(status, 200)
        asc = asc_page["data"]
        self.assertEqual([message.get("type") for message in asc], ["user", "assistant", "user", "assistant"])
        self.assertEqual([message["text"] for message in (asc[0], asc[2])], ["HISTORY_ONE", "HISTORY_TWO"])
        repaired_assistants = [asc[1], asc[3]]
        self.assertEqual([(message["id"], self.visible_text(message), message["time"]["created"])
                          for message in repaired_assistants], old_assistant_values)
        self.assertEqual([asc[0]["time"]["created"], asc[2]["time"]["created"]],
                         [first_admission["time"]["created"], second_admission["time"]["created"]])
        desc = current.api("GET", f"/api/session/{session_id}/message?limit=20&order=desc")[1]["data"]
        default = current.api("GET", f"/api/session/{session_id}/message?limit=20")[1]["data"]
        self.assertEqual([message["id"] for message in desc], [message["id"] for message in reversed(asc)])
        self.assertEqual([message["id"] for message in default], [message["id"] for message in desc])
        self.assertEqual(current.api("GET", path), (200, asc_page))
        self.assertEqual(self.native_history(current, session_id, command_id=2)["messages"], native_before["messages"])
        self.assertEqual(len(self.provider.requests), 2)

        current.stop()
        restarted = self.server(os.environ["OPENCODE_RUST_BIN"])
        self.assertEqual(restarted.api("GET", path), (200, asc_page))
        self.assertEqual(self.native_history(restarted, session_id, command_id=3)["messages"], native_before["messages"])
        self.assertEqual(len(self.provider.requests), 2)

    def test_experimental_admission_uses_stable_assistant_time_fallback(self):
        old = self.server(os.environ["OPENCODE_RUST_OLD_BIN"])
        session_id = "repair_fallback"
        self.api_create(old, session_id)
        self.api_prompt(old, session_id, "fallback_ui", "FALLBACK_UI")
        self.wait_for_assistants(old, session_id, 1)
        admission = old.command({"id": 10, "op": "session.prompt", "sessionID": session_id,
                                "itemID": "fallback_native", "text": "FALLBACK_NATIVE"})
        self.assertEqual(admission.get("id"), 10)
        self.assertIs(admission.get("ok"), True)
        self.assertNotIn("time", admission.get("result", {}))
        deadline = time.monotonic() + 20
        native = None
        command_id = 11
        while time.monotonic() < deadline:
            native = self.native_history(old, session_id, command_id=command_id)
            command_id += 1
            last_execution = native.get("lastExecution") or {}
            if last_execution.get("itemID") == "fallback_native" and last_execution.get("status") == "completed":
                break
            time.sleep(0.05)
        self.assertEqual((native.get("lastExecution") or {}).get("itemID"), "fallback_native")
        self.assertEqual((native.get("lastExecution") or {}).get("status"), "completed")
        old_messages = self.wait_for_assistants(old, session_id, 2)
        old_assistants = [message for message in old_messages if message.get("type") == "assistant"]
        fallback_assistant = old_assistants[1]
        native_before = self.native_history(old, session_id, command_id=command_id)
        old.stop()

        current = self.server(os.environ["OPENCODE_RUST_BIN"])
        path = f"/api/session/{session_id}/message?limit=20&order=asc"
        status, page = current.api("GET", path)
        self.assertEqual(status, 200)
        messages = page["data"]
        fallback_index = next(index for index, message in enumerate(messages)
                              if message.get("type") == "user" and message.get("text") == "FALLBACK_NATIVE")
        self.assertEqual(messages[fallback_index + 1]["type"], "assistant")
        self.assertEqual(messages[fallback_index + 1]["id"], fallback_assistant["id"])
        self.assertEqual(messages[fallback_index]["time"]["created"], fallback_assistant["time"]["created"])
        self.assertEqual(current.api("GET", path), (200, page))
        self.assertEqual(self.native_history(current, session_id, command_id=13)["messages"], native_before["messages"])
        self.assertEqual(len(self.provider.requests), 2)

        current.stop()
        restarted = self.server(os.environ["OPENCODE_RUST_BIN"])
        reopened_status, reopened_page = restarted.api("GET", path)
        self.assertEqual(reopened_status, 200)
        self.assertEqual(reopened_page, page)
        self.assertEqual(restarted.api("GET", path), (200, page))
        self.assertEqual(self.native_history(restarted, session_id, command_id=15)["messages"], native_before["messages"])
        self.assertEqual(len(self.provider.requests), 2)

    def test_unrepresentable_history_returns_sanitized_503_without_native_change(self):
        old = self.server(os.environ["OPENCODE_RUST_OLD_BIN"])
        session_id = "repair_failure"
        self.api_create(old, session_id)
        self.api_prompt(old, session_id, "failure_seed", "FAILURE_SEED")
        self.wait_for_assistants(old, session_id, 1)
        old.stop()

        agent = JsonlAgent(os.environ["OPENCODE_RUST_OLD_BIN"], self.db, self.directory, self.provider)
        self.agents.append(agent)
        agent.send({"id": 1, "op": "session.prompt", "sessionID": session_id,
                    "itemID": "native_only", "text": "NATIVE_ONLY"})
        admission = None
        execution = None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and (admission is None or execution is None):
            frame = agent.read(max(0.1, deadline - time.monotonic()))
            if frame.get("id") == 1 and frame.get("ok") is True:
                admission = frame.get("result")
            if frame.get("event") == "execution.completed" and frame.get("sessionID") == session_id and frame.get("itemID") == "native_only":
                execution = frame
        self.assertEqual(admission, {"sessionID": session_id, "itemID": "native_only"})
        self.assertIsNotNone(execution)
        agent.send({"id": 2, "op": "session.history", "sessionID": session_id})
        history_reply = agent.read_reply(2, timeout=5)
        self.assertEqual(history_reply.get("id"), 2)
        self.assertIs(history_reply.get("ok"), True)
        native_before = history_reply["result"]
        self.assertEqual(native_before.get("sessionID"), session_id)
        self.assertEqual([message.get("role") for message in native_before.get("messages", [])],
                         ["user", "assistant", "user", "assistant"])
        agent.close()

        current = self.server(os.environ["OPENCODE_RUST_BIN"])
        provider_count = len(self.provider.requests)
        self.assertEqual(provider_count, 2)
        path = f"/api/session/{session_id}/message?limit=20&order=asc"
        first_status, first_error = current.api("GET", path)
        second_status, second_error = current.api("GET", path)
        self.assertEqual(first_status, 503)
        self.assertEqual(second_status, 503)
        self.assertEqual(first_error, second_error)
        error_text = json.dumps(first_error)
        self.assertNotIn(TOKEN, error_text)
        self.assertNotIn("NATIVE_ONLY", error_text)
        self.assertLess(len(error_text), 1200)
        native_after = self.native_history(current, session_id, command_id=14)
        self.assertEqual(native_after.get("messages"), native_before.get("messages"))
        self.assertEqual(len(self.provider.requests), provider_count)


if __name__ == "__main__":
    unittest.main()
