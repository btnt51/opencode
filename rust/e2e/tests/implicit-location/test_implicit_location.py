"""Public HTTP checks for implicit-local session placement and file access."""

import http.server
import json
import os
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


TOOL_CONTENT = "Read file marker.txt, lines 1-1\n1: IMPLICIT_LOCAL_MARKER"
TOOL_RESPONSE = (
    'data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"read-local-1",'
    '"type":"function","function":{"name":"read","arguments":"{\\"path\\":\\"marker.txt\\"}"}}]},'
    '"finish_reason":null}]}\n\n'
    'data: {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}\n\n'
    'data: [DONE]\n\n'
)
FINAL_RESPONSE = (
    'data: {"choices":[{"index":0,"delta":{"content":"LOCAL_OK"},"finish_reason":null}]}\n\n'
    'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
    'data: [DONE]\n\n'
)


class ProviderState:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.errors = []


def provider_handler(state):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                if self.path != "/chat/completions":
                    raise AssertionError("unexpected provider path")
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                with state.lock:
                    state.requests.append(body)
                    request_number = len(state.requests)
                if request_number == 1:
                    response_body = TOOL_RESPONSE.encode("utf-8")
                elif request_number == 2:
                    messages = body.get("messages", [])
                    tool_messages = [message for message in messages if message.get("role") == "tool"]
                    if len(tool_messages) != 1:
                        raise AssertionError("second provider request must contain one tool message")
                    tool = tool_messages[0]
                    if tool.get("tool_call_id") != "read-local-1" or tool.get("content") != TOOL_CONTENT:
                        raise AssertionError("second provider request had unexpected tool result")
                    response_body = FINAL_RESPONSE.encode("utf-8")
                else:
                    raise AssertionError("unexpected additional provider request")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)
            except Exception as error:
                with state.lock:
                    state.errors.append(str(error))
                try:
                    self.send_error(500)
                except OSError:
                    pass

        def log_message(self, format, *args):
            return

    return Handler


class ImplicitLocationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-implicit-location-")
        self.root = Path(self.temp.name).resolve()
        self.profile = self.root / "profile"
        self.home = self.profile / "home"
        self.tmp = self.profile / "tmp"
        self.project = self.root / "ROOT"
        self.cwd = self.root / "empty-cwd"
        self.db = self.profile / "sessions.sqlite"
        self.permission_file = self.profile / "permissions.json"
        self.profile.mkdir()
        self.home.mkdir()
        self.tmp.mkdir()
        self.project.mkdir()
        self.cwd.mkdir()
        (self.project / "marker.txt").write_bytes(b"IMPLICIT_LOCAL_MARKER\n")
        self.permission_file.write_text(json.dumps({
            "projectID": "owned-local",
            "agentRules": [{"action": "read", "resource": "marker.txt", "effect": "allow"}],
        }), encoding="utf-8")
        self.state = ProviderState()
        self.provider = http.server.ThreadingHTTPServer(("127.0.0.1", 0), provider_handler(self.state))
        self.provider.daemon_threads = True
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.process = None
        self.stdout_selector = None
        self.stdout_buffer = bytearray()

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
        if self.stdout_selector is not None:
            self.stdout_selector.close()
        if self.process is not None and self.process.stdout is not None:
            self.process.stdout.close()
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        self.temp.cleanup()

    def ready(self, timeout=70):
        self.stdout_selector = selectors.DefaultSelector()
        self.stdout_selector.register(self.process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self.stdout_selector.select(max(0, deadline - time.monotonic())):
                break
            self.stdout_buffer.extend(os.read(self.process.stdout.fileno(), 4096))
            newline = self.stdout_buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.stdout_buffer[:newline])
                try:
                    value = json.loads(line)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.fail("serve emitted a non-JSON ready line")
                self.assertEqual(value.get("event"), "ready")
                self.assertTrue(value.get("url"))
                return value["url"].rstrip("/")
        self.fail("serve ready event not received within 70 seconds")

    def command(self, base, token, body, timeout=10):
        request = Request(
            base + "/experimental/m2/command",
            data=json.dumps(body).encode("utf-8"),
            method="POST",
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                self.assertEqual(response.status, 200)
                value = json.loads(response.read())
        except HTTPError as error:
            self.fail("command returned HTTP " + str(error.code))
        self.assertEqual(value.get("id"), body["id"])
        self.assertIs(value.get("ok"), True)
        self.assertIn("result", value)
        return value["result"]

    def descendants(self, root_pid):
        parents = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                parents[int(entry.name)] = int(fields[1])
            except (OSError, ValueError, IndexError):
                continue
        result = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in result}
            result.update(children)
            frontier = children
        return result

    def assert_no_children(self, child_pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in child_pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        active.add(pid)
                except FileNotFoundError:
                    pass
                except (OSError, ValueError, IndexError):
                    try:
                        os.kill(pid, 0)
                        active.add(pid)
                    except ProcessLookupError:
                        pass
                    except PermissionError:
                        active.add(pid)
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("child process remained after close")

    def start_server(self):
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        bridge_host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", bridge_host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        token = uuid.uuid4().hex
        self.assertGreaterEqual(len(token), 32)
        self.assertLessEqual(len(token), 128)
        provider_url = "http://127.0.0.1:" + str(self.provider.server_address[1])
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "TMPDIR": str(self.tmp),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        self.process = subprocess.Popen(
            [binary, "serve", "--db", str(self.db), "--directory", str(self.project), "--base-url", provider_url,
             "--model", "fixture-local", "--bun", bun, "--host", bridge_host, "--port", "0",
             "--step-accounting", "logical", "--max-steps", "2", "--tool-policy", "read",
             "--permission-config", str(self.permission_file)],
            cwd=self.cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        return self.ready(), token

    def test_workspace_omitted_uses_implicit_local_location(self):
        base, token = self.start_server()
        try:
            create = self.command(base, token, {"id": "create", "op": "session.create", "sessionID": "s_local"})
            self.assertEqual(create["sessionID"], "s_local")
            prompt = self.command(base, token, {
                "id": "prompt", "op": "session.prompt", "sessionID": "s_local",
                "itemID": "i_local", "text": "read marker.txt",
            })
            self.assertEqual(prompt["sessionID"], "s_local")
            self.assertEqual(prompt["itemID"], "i_local")

            idle = self.command(base, token, {"id": "idle", "op": "session.awaitIdle", "sessionID": "s_local"}, timeout=30)
            self.assertIsNone(idle)
            history = self.command(base, token, {"id": "history", "op": "session.history", "sessionID": "s_local"})
            self.assertEqual(history["sessionID"], "s_local")
            self.assertEqual(history["location"]["directory"], str(self.project))
            self.assertNotIn("workspaceID", history["location"])
            self.assertEqual(history["inbox"], [])
            user_messages = [message for message in history["messages"]
                             if message.get("role") == "user" and message.get("itemID") == "i_local"]
            self.assertEqual(len(user_messages), 1)
            read_results = [message for message in history["messages"]
                            if message.get("role") == "tool" and message.get("name") == "read"]
            self.assertEqual(len(read_results), 1)
            read_result = read_results[0]
            self.assertEqual(read_result["tool_call_id"], "read-local-1")
            self.assertEqual(read_result["name"], "read")
            self.assertIs(read_result["isError"], False)
            self.assertEqual(read_result["content"], TOOL_CONTENT)
            output = read_result["output"]
            self.assertEqual(output["type"], "file")
            self.assertEqual(output["name"], "marker.txt")
            self.assertEqual(output["content"], "IMPLICIT_LOCAL_MARKER\n")
            self.assertEqual(output["encoding"], "utf8")
            self.assertEqual(output["mime"], "text/plain")
            self.assertEqual(output["uri"], (self.project / "marker.txt").as_uri())
            self.assertTrue(history["messages"])
            self.assertEqual(history["messages"][-1].get("role"), "assistant")
            self.assertEqual(history["messages"][-1].get("content"), "LOCAL_OK")
            execution = history["lastExecution"]
            self.assertEqual(execution["itemID"], "i_local")
            self.assertEqual(execution["status"], "completed")
            self.assertIsNone(execution["reason"])
            self.assertEqual(execution["steps"], 2)
            with self.state.lock:
                self.assertEqual(len(self.state.requests), 2)
            self.assertEqual((self.project / "marker.txt").read_bytes(), b"IMPLICIT_LOCAL_MARKER\n")
            with self.state.lock:
                self.assertEqual(self.state.errors, [])
            self.assertIsNone(self.process.poll(), "server exited before the required close command")
            child_pids = self.descendants(self.process.pid)
            deadline = time.monotonic() + 10
            result = self.command(base, token, {"id": "close", "op": "close"}, timeout=10)
            self.assertIsNone(result)
            self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
            self.assert_no_children(child_pids, deadline)
        finally:
            if self.process is not None and self.process.poll() is None:
                try:
                    self.command(base, token, {"id": "close", "op": "close"}, timeout=10)
                finally:
                    self.process.wait(timeout=10)
            with self.state.lock:
                self.assertEqual(self.state.errors, [])


if __name__ == "__main__":
    unittest.main()
