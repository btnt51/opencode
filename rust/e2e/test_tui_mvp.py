"""Public black-box checks for the Rust TUI MVP contract."""

import base64
import codecs
import http.client
import json
import os
import pty
import queue
import re
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import pyte
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit


HERE = Path(__file__).resolve()
RUST_DIR = HERE.parents[1]
WORKTREE = RUST_DIR.parent
TOKEN = "test_token_0123456789_abcdefghijklmnopqrstuvwxyz"
MODEL = "fixture"


class Provider:
    def __init__(self):
        self.requests = []
        self.mode = "hello"
        self.hold_timeout = 8
        self.release = threading.Event()
        self.partial = threading.Event()
        self.completed = threading.Event()
        self.server = self
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                payload = json.loads(body)
                owner.requests.append(payload)
                if owner.mode == "failure":
                    raw = b"SYNTHETIC_PROVIDER_SECRET"
                    self.send_response(502)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                chunks = ["Rust TUI demo: ", payload["messages"][-1]["content"]] if owner.mode == "demo" else ["Hello", " world"]
                try:
                    for chunk in chunks:
                        event = {"id": "fixture-completion", "object": "chat.completion.chunk", "model": MODEL,
                                 "choices": [{"index": 0, "delta": {"content": chunk}, "finish_reason": None}]}
                        self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
                        self.wfile.flush()
                        owner.partial.set()
                        if owner.mode == "hold":
                            owner.release.wait(owner.hold_timeout)
                    final = {"id": "fixture-completion", "object": "chat.completion.chunk", "model": MODEL,
                             "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
                    owner.completed.set()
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
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)


class App:
    def __init__(self, case, provider=None, root=None):
        self.temp = tempfile.TemporaryDirectory(prefix="rust-tui-mvp-") if root is None else None
        self.root = Path(self.temp.name) if root is None else Path(root)
        self.directory = self.root / "project"
        self.directory.mkdir(exist_ok=True)
        self.db = self.root / "state.db"
        self.provider = provider or Provider()
        self.owns_provider = provider is None
        env = os.environ.copy()
        env.update({
            "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
            "OPENCODE_TEST_HOME": str(self.root / "home"),
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
            "XDG_STATE_HOME": str(self.root / "state"),
        })
        env.pop("OPENROUTER_API_KEY", None)
        binary = os.environ["OPENCODE_RUST_BIN"]
        command = [binary, "serve", "--db", str(self.db), "--directory", str(self.directory),
                   "--base-url", self.provider.url, "--model", MODEL, "--bun", os.environ["OPENCODE_BUN"],
                   "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--timeout-ms", "15000",
                   "--max-steps", "1", "--tool-policy", "none", "--tui-compat", "on"]
        self.process = subprocess.Popen(command, cwd=RUST_DIR, env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        self.base = self._ready()

    def _ready(self):
        import selectors as _selectors
        selector = _selectors.DefaultSelector()
        selector.register(self.process.stdout, _selectors.EVENT_READ)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError("server exited before public ready response")
            if selector.select(0.2):
                line = self.process.stdout.readline()
                if line:
                    ready = json.loads(line)
                    if ready.get("event") == "ready" and ready.get("url", "").startswith("http://127.0.0.1:"):
                        return ready["url"].rstrip("/")
        raise AssertionError("server did not become ready within 30 seconds")

    def close(self):
        self.stop()
        if self.owns_provider:
            self.provider.close()
        if self.temp is not None:
            self.temp.cleanup()

    def stop(self):
        if self.process.poll() is None:
            try:
                request = Request(self.base + "/experimental/m2/command", data=json.dumps({"id": "close", "op": "close"}).encode(),
                                  headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
                with urlopen(request, timeout=2):
                    pass
                self.process.wait(timeout=3)
            except Exception:
                self.process.send_signal(signal.SIGTERM)
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=2)
        if self.process.stdout is not None:
            self.process.stdout.close()

    def call(self, method, path, data=None, token=TOKEN):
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
                decoded = json.loads(body)
            except (ValueError, UnicodeDecodeError):
                decoded = body.decode("utf-8", "replace")
            return error.code, decoded

    def create(self, **extra):
        status, result = self.call("POST", "/api/session", {"location": {"directory": str(self.directory)}, **extra})
        self.assert_status(status, 200)
        return result["data"]

    @staticmethod
    def assert_status(actual, expected):
        if actual != expected:
            raise AssertionError(f"expected HTTP {expected}, got {actual}")

    def watch(self):
        return EventWatch(self.base)


class EventWatch:
    def __init__(self, base):
        self.items = queue.Queue()
        self.response = None
        headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode(),
                   "Accept": "text/event-stream"}
        self.request = Request(base + "/api/event", headers=headers)
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        try:
            with urlopen(self.request, timeout=20) as response:
                self.response = response
                for line in response:
                    if line.startswith(b"data:"):
                        try:
                            self.items.put(json.loads(line[5:].strip()))
                        except ValueError:
                            pass
        except Exception as error:
            self.items.put(error)

    def collect(self, predicate, timeout=8):
        result = []
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                value = self.items.get(timeout=max(0.05, deadline - time.monotonic()))
            except queue.Empty:
                break
            if isinstance(value, Exception):
                raise AssertionError("public event stream ended unexpectedly")
            result.append(value)
            if predicate(value):
                break
        return result

    def close(self):
        if self.response is not None:
            self.response.close()
        self.thread.join(timeout=1)


class StartupGateProxy:
    def __init__(self, backend):
        self.backend = urlsplit(backend)
        self.release = threading.Event()
        self.blocked = {"/api/agent": threading.Event(), "/api/model": threading.Event()}
        self.completed = set()
        self.connections = set()
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):
                return

            def do_GET(self):
                self.forward()

            def do_POST(self):
                self.forward()

            def forward(self):
                route = urlsplit(self.path).path
                if self.command == "GET" and route in owner.blocked:
                    owner.blocked[route].set()
                    if not owner.release.wait(25):
                        self.send_error(504)
                        return
                connection = http.client.HTTPConnection(owner.backend.hostname, owner.backend.port, timeout=15)
                with owner.lock:
                    owner.connections.add(connection)
                try:
                    body = self.rfile.read(int(self.headers.get("Content-Length", "0"))) if self.headers.get("Content-Length") else None
                    headers = {key: value for key, value in self.headers.items()
                               if key.lower() not in ("host", "connection", "transfer-encoding")}
                    path = self.path
                    connection.request(self.command, path, body=body, headers=headers)
                    response = connection.getresponse()
                    is_stream = route == "/api/event"
                    self.send_response(response.status, response.reason)
                    for key, value in response.getheaders():
                        if key.lower() in ("connection", "transfer-encoding", "content-length", "date", "server"):
                            continue
                        self.send_header(key, value)
                    if is_stream:
                        self.send_header("Connection", "close")
                        self.close_connection = True
                        self.end_headers()
                        while True:
                            chunk = response.read1(4096)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            self.wfile.flush()
                    else:
                        payload = response.read()
                        self.send_header("Content-Length", str(len(payload)))
                        self.send_header("Connection", "close")
                        self.close_connection = True
                        self.end_headers()
                        if payload:
                            self.wfile.write(payload)
                            self.wfile.flush()
                        if self.command == "GET" and route in ("/api/info", "/api/location", "/api/fs/list"):
                            owner.completed.add(route)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    with owner.lock:
                        owner.connections.discard(connection)
                    connection.close()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()
        with self.lock:
            connections = tuple(self.connections)
        for connection in connections:
            connection.close()
        self.thread.join(timeout=2)


def answer_terminal_queries(master, data, answered):
    replies = bytearray()
    for code, color in ((10, b"rgb:ffff/ffff/ffff"), (11, b"rgb:0000/0000/0000")):
        query = re.compile(rb"\x1b\]" + str(code).encode() + rb";\?(?:\x07|\x1b\\)")
        if query.search(data) and code not in answered:
            replies.extend(b"\x1b]" + str(code).encode() + b";" + color + b"\x1b\\")
            answered.add(code)
    if re.search(rb"\x1b\[6n", data) and "cursor" not in answered:
        replies.extend(b"\x1b[1;1R")
        answered.add("cursor")
    if re.search(rb"\x1b\[\??c", data) and "device" not in answered:
        replies.extend(b"\x1b[?1;2c")
        answered.add("device")
    if re.search(rb"\x1b\[>c", data) and "device2" not in answered:
        replies.extend(b"\x1b[>0;276;0c")
        answered.add("device2")
    if re.search(rb"\x1b\[5n", data) and "status" not in answered:
        replies.extend(b"\x1b[0n")
        answered.add("status")
    for match in re.finditer(rb"\x1bP\+q([0-9A-Fa-f;]+)\x1b\\", data):
        names = match.group(1).split(b";")
        replies.extend(b"\x1bP" + b"".join(b"0+r" + name for name in names) + b"\x1b\\")
    if replies:
        try:
            os.write(master, replies)
        except OSError:
            pass

class TuiMvpTests(unittest.TestCase):
    def setUp(self):
        self.apps = []

    def tearDown(self):
        for app in reversed(self.apps):
            app.close()

    def app(self, provider=None):
        result = App(self, provider)
        self.apps.append(result)
        return result

    def test_auth_and_startup_contract(self):
        app = self.app()
        for path in ("/api/info", "/api/experimental/migration/v1"):
            for token in (None, "wrong"):
                headers = {} if token is None else {"Authorization": "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()}
                try:
                    with urlopen(Request(app.base + path, headers=headers), timeout=3):
                        self.fail(f"unauthorized request succeeded: {path}")
                except HTTPError as error:
                    self.assertEqual(error.code, 401)
        for path in ("/api/info", "/api/location", "/api/fs/list", "/api/project", "/api/vcs", "/api/config",
                     "/api/agent", "/api/model", "/api/model/default", "/api/provider", "/api/plugin",
                     "/api/command", "/api/integration", "/api/mcp", "/api/reference", "/api/skill", "/api/shell",
                     "/api/websearch/provider", "/api/mcp/resource", "/api/form", "/api/permission/request",
                     "/api/experimental/migration/v1"):
            status, body = app.call("GET", path)
            self.assertEqual(status, 200, path)
            self.assertIsInstance(body, (dict, list))
        migration_status, migration = app.call("GET", "/api/experimental/migration/v1")
        self.assertEqual(migration_status, 200)
        self.assertEqual(migration, {"status": "completed"})
        self.assertEqual(app.call("GET", "/api/experimental/migration/v1"), (200, migration))
        agents = app.call("GET", "/api/agent")[1]["data"]
        models = app.call("GET", "/api/model")[1]["data"]
        self.assertEqual([item["name"] for item in agents], ["rust"])
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0]["id"], MODEL)
        self.assertEqual(app.provider.requests, [])

    def test_create_and_fixed_selection(self):
        app = self.app()
        session = app.create()
        self.assertEqual(session["location"]["directory"], str(app.directory))
        self.assertEqual(session["model"]["id"], MODEL)
        listed = app.call("GET", "/api/session?directory=" + str(app.directory))[1]["data"]
        self.assertTrue(any(item["id"] == session["id"] for item in listed))
        self.assertEqual(app.call("GET", "/api/session/" + session["id"])[1]["data"]["id"], session["id"])
        self.assertEqual(app.call("POST", f"/api/session/{session['id']}/agent", {"agent": "rust"})[0], 204)
        self.assertEqual(app.call("POST", f"/api/session/{session['id']}/model", {"model": {"id": MODEL, "providerID": "rust"}})[0], 204)
        self.assertIn(app.call("POST", f"/api/session/{session['id']}/agent", {"agent": "unsupported"})[0], (400, 404, 409, 501))
        permission_path = f"/api/session/{session['id']}/permission"
        permission_status, permission = app.call("GET", permission_path)
        self.assertEqual(permission_status, 200)
        self.assertEqual(permission, {"data": []})
        self.assertEqual(app.call("GET", permission_path), (200, permission))
        self.assertEqual(app.call("GET", "/api/session/unknown/permission")[0], 404)
        self.assertEqual(app.call("GET", permission_path, token="wrong")[0], 401)
        try:
            with urlopen(Request(app.base + permission_path), timeout=3):
                self.fail("unauthenticated permission read succeeded")
        except HTTPError as error:
            self.assertEqual(error.code, 401)
        self.assertNotIn(app.call("POST", permission_path, {})[0], (200, 204))
        self.assertEqual(app.provider.requests, [])

    def test_prompt_stream_and_history(self):
        app = self.app()
        app.provider.mode = "hold"
        session = app.create()
        watch = app.watch()
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        app.call("POST", f"/api/session/{session['id']}/prompt", {"text": "hello"})
        events = watch.collect(lambda event: event.get("type") == "session.text.delta", timeout=5)
        first_delta = next(event for event in events if event.get("type") == "session.text.delta")
        self.assertFalse(app.provider.release.is_set())
        self.assertFalse(app.provider.completed.is_set())
        self.assertFalse(any(event.get("type") in (
            "session.execution.succeeded", "session.execution.failed", "session.execution.interrupted")
            for event in events))
        app.provider.release.set()
        events.extend(watch.collect(lambda event: event.get("type") == "session.execution.succeeded", timeout=8))
        self.assertTrue(app.provider.completed.is_set())
        deltas = [event for event in events if event.get("type") == "session.text.delta"]
        self.assertGreaterEqual(len(deltas), 2)
        self.assertEqual("".join(event["data"]["delta"] for event in deltas), "Hello world")
        terminal = [event for event in events if event.get("type") in (
            "session.execution.succeeded", "session.execution.failed", "session.execution.interrupted")]
        self.assertEqual([event.get("type") for event in terminal], ["session.execution.succeeded"])
        assistant_id = first_delta["data"]["assistantMessageID"]
        self.assertEqual({event["data"]["assistantMessageID"] for event in deltas}, {assistant_id})
        self.assertTrue(any(event.get("type") == "session.step.started" and
                            event["data"].get("assistantMessageID") == assistant_id for event in events))
        status, page = app.call("GET", f"/api/session/{session['id']}/message?limit=20&order=asc")
        self.assertEqual(status, 200)
        assistant = next(item for item in page["data"] if item.get("type") == "assistant")
        self.assertEqual(assistant["id"], assistant_id)
        self.assertEqual("".join(part.get("text", "") for part in assistant["content"]), "Hello world")
        self.assertEqual(app.call("GET", "/api/session/active")[1]["data"], {})
        watch.close()

    def test_interruption_discards_partial(self):
        provider = Provider()
        provider.mode = "hold"
        app = self.app(provider)
        session = app.create()
        watch = app.watch()
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        app.call("POST", f"/api/session/{session['id']}/prompt", {"text": "please hold"})
        self.assertTrue(provider.partial.wait(4), "fixture did not receive prompt")
        app.call("POST", f"/api/session/{session['id']}/interrupt")
        provider.release.set()
        events = watch.collect(lambda event: event.get("type") == "session.execution.interrupted", timeout=5)
        self.assertTrue(any(event.get("type") == "session.execution.interrupted" for event in events))
        messages = app.call("GET", f"/api/session/{session['id']}/message")[1]["data"]
        self.assertFalse(any(item.get("type") == "assistant" for item in messages))
        self.assertEqual(app.call("GET", "/api/session/active")[1]["data"], {})
        watch.close()

    def test_provider_error_is_sanitized(self):
        provider = Provider()
        provider.mode = "failure"
        app = self.app(provider)
        session = app.create()
        watch = app.watch()
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        app.call("POST", f"/api/session/{session['id']}/prompt", {"text": "fail"})
        events = watch.collect(lambda event: event.get("type") == "session.execution.failed", timeout=5)
        failure = next(event for event in events if event.get("type") == "session.execution.failed")
        self.assertNotIn("SYNTHETIC_PROVIDER_SECRET", json.dumps(failure))
        self.assertNotIn(TOKEN, json.dumps(failure))
        self.assertEqual(app.call("GET", "/api/session/active")[1]["data"], {})
        watch.close()

    def test_validation_and_duplicate_admission(self):
        app = self.app()
        first = app.create()
        second = app.create()
        self.assertEqual(app.call("POST", f"/api/session/{first['id']}/prompt", {"text": ""})[0], 400)
        self.assertEqual(app.call("POST", f"/api/session/{first['id']}/prompt", {"text": "x" * 65537})[0], 400)
        self.assertIn(app.call("POST", f"/api/session/{first['id']}/prompt", {"text": "ok", "attachments": [{"type": "file"}]})[0], (400, 501))
        admitted_id = "pending-A"
        code, admitted = app.call("POST", f"/api/session/{first['id']}/prompt", {
            "id": admitted_id, "text": "first", "metadata": {"source": "first"},
            "delivery": "steer", "resume": False,
        })
        self.assertEqual(code, 200)
        duplicate_status, duplicate = app.call("POST", f"/api/session/{first['id']}/prompt", {
            "id": admitted_id, "text": "replacement", "metadata": {"source": "retry"},
            "delivery": "queue", "resume": True,
        })
        self.assertEqual(duplicate_status, 200)
        self.assertEqual(admitted["data"]["payload"]["metadata"], {"source": "first"})
        self.assertEqual(duplicate["data"], admitted["data"])
        self.assertEqual(duplicate["data"]["payload"]["text"], "first")

        inbox_status, inbox = app.call("GET", f"/api/session/{first['id']}/inbox")
        self.assertEqual(inbox_status, 200)
        self.assertEqual(len(inbox["data"]), 1)
        self.assertEqual(len([item for item in inbox["data"] if item["id"] == admitted_id]), 1)
        item = next(item for item in inbox["data"] if item["id"] == admitted_id)
        self.assertEqual(item["payload"]["text"], "first")
        self.assertEqual(item["payload"]["metadata"], {"source": "first"})
        self.assertEqual(item["delivery"], "steer")

        message_status, messages = app.call("GET", f"/api/session/{first['id']}/message")
        self.assertEqual(message_status, 200)
        self.assertFalse(any(message["id"] == admitted_id for message in messages["data"]))
        self.assertEqual(app.provider.requests, [])

        def native_command(ident, operation):
            request = Request(
                app.base + "/experimental/m2/command",
                data=json.dumps({"id": ident, "op": operation, "sessionID": first["id"]}).encode(),
                headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
            )
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())

        active_status, active = native_command("active-before-resume", "session.execution.isActive")
        self.assertEqual(active_status, 200)
        self.assertEqual(active, {"id": "active-before-resume", "ok": True, "result": False})

        watch = app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            resume_status, resumed = native_command("resume-pending", "session.resume")
            self.assertEqual(resume_status, 200)
            self.assertEqual(resumed, {"id": "resume-pending", "ok": True, "result": None})
            watch.collect(lambda event: event.get("type") == "session.execution.succeeded", timeout=8)
            user_texts = [message["content"] for message in app.provider.requests[0]["messages"] if message.get("role") == "user"]
            self.assertEqual(user_texts, ["first"])
            self.assertEqual(len(app.provider.requests), 1)
            active_status, active = native_command("active-after-resume", "session.execution.isActive")
            self.assertEqual(active_status, 200)
            self.assertEqual(active, {"id": "active-after-resume", "ok": True, "result": False})
        finally:
            watch.close()

        self.assertEqual(app.call("POST", f"/api/session/{second['id']}/prompt", {"id": admitted_id, "text": "cross"})[0], 409)

    def test_restart_reopen_and_continuation(self):
        app = self.app()
        session = app.create()
        watch = app.watch()
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        app.call("POST", f"/api/session/{session['id']}/prompt", {"text": "hello"})
        watch.collect(lambda event: event.get("type") == "session.execution.succeeded", timeout=8)
        before = app.call("GET", f"/api/session/{session['id']}/message?limit=20&order=asc")[1]["data"]
        app.stop()
        restarted = App(self, app.provider, root=app.root)
        self.apps.append(restarted)
        after = restarted.call("GET", f"/api/session/{session['id']}/message?limit=20&order=asc")[1]["data"]
        self.assertEqual([item["id"] for item in before], [item["id"] for item in after])
        self.assertEqual(restarted.call("GET", f"/api/session/{session['id']}")[1]["data"]["id"], session["id"])
        previous = len(restarted.provider.requests)
        watch = restarted.watch()
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        restarted.call("POST", f"/api/session/{session['id']}/prompt", {"text": "again"})
        watch.collect(lambda event: event.get("type") == "session.execution.succeeded", timeout=8)
        self.assertGreater(len(restarted.provider.requests), previous)
        conversation = restarted.provider.requests[-1]["messages"]
        texts = [message.get("content") for message in conversation]
        self.assertLess(texts.index("hello"), texts.index("Hello world"))
        self.assertLess(texts.index("Hello world"), texts.index("again"))
        watch.close()

    def test_launcher_help_and_demo_with_real_pty(self):
        bun = os.environ["OPENCODE_BUN"]
        launcher = RUST_DIR / "tools" / "tui-mvp.ts"
        help_scratch = tempfile.TemporaryDirectory(prefix="rust-tui-help-")
        help_root = Path(help_scratch.name)
        help_env = os.environ.copy()
        help_env.update({"OPENCODE_TEST_HOME": str(help_root / "home"),
                         "XDG_CONFIG_HOME": str(help_root / "config"),
                         "XDG_DATA_HOME": str(help_root / "data"),
                         "XDG_STATE_HOME": str(help_root / "state"),
                         "XDG_CACHE_HOME": str(help_root / "cache")})
        help_env.pop("OPENROUTER_API_KEY", None)
        help_result = subprocess.run([bun, "--no-env-file", str(launcher), "--help"], cwd=RUST_DIR,
                                     env=help_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
        self.assertEqual(help_result.returncode, 0)
        self.assertNotIn(TOKEN, help_result.stdout + help_result.stderr)
        help_scratch.cleanup()

        with tempfile.TemporaryDirectory(prefix="rust-tui-invalid-launcher-") as failed_root:
            invalid_binary = Path(failed_root) / "not-executable"
            invalid_binary.write_text("synthetic executable placeholder")
            invalid_binary.chmod(0o600)
            failed_env = help_env.copy()
            failed_env["OPENCODE_RUST_BIN"] = str(invalid_binary)
            failed = subprocess.run([bun, "--no-env-file", str(launcher), "--demo", "--db",
                                     str(Path(failed_root) / "state.db"), "--directory", failed_root],
                                    cwd=RUST_DIR, env=failed_env, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, timeout=10)
            self.assertNotEqual(failed.returncode, 0)
            self.assertNotIn(TOKEN, failed.stdout + failed.stderr)

        scratch = tempfile.TemporaryDirectory(prefix="rust-tui-demo-")
        scratch_root = Path(scratch.name)
        master, slave = pty.openpty()
        env = os.environ.copy()
        env.update({"OPENCODE_TEST_HOME": str(scratch_root / "home"),
                    "XDG_CONFIG_HOME": str(scratch_root / "config"),
                    "XDG_DATA_HOME": str(scratch_root / "data"),
                    "XDG_STATE_HOME": str(scratch_root / "state"),
                    "XDG_CACHE_HOME": str(scratch_root / "cache"), "TERM": "xterm-256color"})
        env.pop("OPENROUTER_API_KEY", None)
        import fcntl
        import struct
        import termios
        fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        command = [bun, "--no-env-file", str(launcher), "--demo", "--db", str(scratch_root / "state.db"),
                   "--directory", str(scratch_root),
                   "--prompt", "PTY demo"]
        process = subprocess.Popen(command, cwd=RUST_DIR, env=env, stdin=slave, stdout=slave,
                                   stderr=slave, start_new_session=True, close_fds=True)
        os.close(slave)
        output = bytearray()
        answered = set()
        screen = pyte.Screen(80, 24)
        terminal_stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        enter_enabled = os.environ.get("OPENCODE_TUI_TEST_ENTER") == "1"
        enter_sent = False
        answer_seen = False
        timeout = min(120, max(1, int(os.environ.get("OPENCODE_TUI_TEST_TIMEOUT", "60"))))
        deadline = time.monotonic() + timeout
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(master, selectors.EVENT_READ)
                quiet_after_exit = None
                while time.monotonic() < deadline:
                    if process.poll() is not None and quiet_after_exit is None:
                        quiet_after_exit = time.monotonic() + 0.5
                    if quiet_after_exit is not None and time.monotonic() >= quiet_after_exit:
                        break
                    if selector.select(0.2):
                        try:
                            data = os.read(master, 4096)
                            output.extend(data)
                            answer_terminal_queries(master, data, answered)
                            terminal_stream.feed(decoder.decode(data))
                            visible = "\n".join(screen.display).lower()
                            if enter_enabled and not enter_sent and all(
                                marker in visible for marker in ("experimental text-only", "rust", "pty demo")
                            ):
                                os.write(master, b"\r")
                                enter_sent = True
                            if "Rust TUI demo: PTY demo" in "\n".join(screen.display):
                                answer_seen = True
                                break
                        except OSError:
                            break
            self.assertTrue(answer_seen, "production TUI viewport never displayed the demo answer")
        finally:
            capture_path = os.environ.get("OPENCODE_TUI_CAPTURE_FILE")
            if capture_path:
                Path(capture_path).write_bytes(output)
            viewport_path = os.environ.get("OPENCODE_TUI_VIEWPORT_FILE")
            if viewport_path:
                Path(viewport_path).write_text("\n".join(screen.display))
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            os.close(master)
            scratch.cleanup()

    def test_tui_prompt_waits_for_agent_and_model_bootstrap(self):
        provider = Provider()
        provider.mode = "demo"
        app = self.app(provider)
        watch = app.watch()
        self.assertTrue(any(event.get("type") == "server.connected" for event in watch.collect(
            lambda event: event.get("type") == "server.connected", timeout=3)))
        proxy = StartupGateProxy(app.base)
        scratch = tempfile.TemporaryDirectory(prefix="rust-tui-bootstrap-")
        scratch_root = Path(scratch.name)
        master, slave = pty.openpty()
        env = os.environ.copy()
        env.update({"OPENCODE_PASSWORD": TOKEN, "OPENCODE_TUI_ENTRY": os.environ["OPENCODE_TUI_ENTRY"],
                    "OPENCODE_TUI_CWD": os.environ["OPENCODE_TUI_CWD"],
                    "OPENCODE_TEST_HOME": str(scratch_root / "home"),
                    "XDG_CONFIG_HOME": str(scratch_root / "config"),
                    "XDG_DATA_HOME": str(scratch_root / "data"),
                    "XDG_STATE_HOME": str(scratch_root / "state"),
                    "XDG_CACHE_HOME": str(scratch_root / "cache"), "TERM": "xterm-256color"})
        env.pop("OPENROUTER_API_KEY", None)
        import fcntl
        import struct
        import termios
        fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        command = [os.environ["OPENCODE_BUN"], "--no-env-file"]
        preload = os.environ.get("OPENCODE_TUI_PRELOAD")
        if preload:
            command.extend(["--preload", preload])
        command.extend([env["OPENCODE_TUI_ENTRY"], "--server", proxy.url, "--prompt", "bootstrap race"])
        process = subprocess.Popen(command, cwd=env["OPENCODE_TUI_CWD"], env=env, stdin=slave, stdout=slave,
                                   stderr=slave, start_new_session=True, close_fds=True)
        os.close(slave)
        screen = pyte.Screen(80, 24)
        terminal_stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        output = bytearray()
        answered = set()
        events = []
        event_deadline = time.monotonic() + 30
        try:
            while time.monotonic() < event_deadline and not all(gate.is_set() for gate in proxy.blocked.values()):
                if process.poll() is not None:
                    self.fail("production TUI exited while startup responses were held")
                time.sleep(0.05)
            self.assertTrue(all(gate.is_set() for gate in proxy.blocked.values()), "TUI did not request agent and model startup data")
            self.assertTrue(all(route in proxy.completed for route in ("/api/info", "/api/location", "/api/fs/list")),
                            "other startup reads did not complete while agent/model reads were held")
            time.sleep(0.5)
            while True:
                try:
                    event = watch.items.get_nowait()
                except queue.Empty:
                    break
                if isinstance(event, Exception):
                    self.fail("public event stream ended during blocked startup")
                events.append(event)
            self.assertFalse(any(event.get("type") == "session.inbox.enqueued" for event in events),
                             "prompt was admitted before agent/model bootstrap completed")
            self.assertEqual(provider.requests, [], "provider ran before agent/model bootstrap completed")

            proxy.release.set()
            selector = selectors.DefaultSelector()
            selector.register(master, selectors.EVENT_READ)
            deadline = time.monotonic() + min(120, max(1, int(os.environ.get("OPENCODE_TUI_TEST_TIMEOUT", "60"))))
            answer = "Rust TUI demo: bootstrap race"
            succeeded = False
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                if selector.select(0.1):
                    try:
                        data = os.read(master, 4096)
                    except OSError:
                        break
                    output.extend(data)
                    answer_terminal_queries(master, data, answered)
                    terminal_stream.feed(decoder.decode(data))
                visible = "\n".join(screen.display)
                if answer in visible:
                    succeeded = True
                while True:
                    try:
                        event = watch.items.get_nowait()
                    except queue.Empty:
                        break
                    if isinstance(event, Exception):
                        continue
                    events.append(event)
                if succeeded and any(event.get("type") == "session.execution.succeeded" for event in events):
                    break
            self.assertTrue(succeeded, "production TUI viewport did not display the bootstrapped prompt answer")
            created = [event for event in events if event.get("type") == "session.created"]
            admitted = [event for event in events if event.get("type") == "session.inbox.enqueued" and
                        event.get("data", {}).get("item", {}).get("payload", {}).get("text") == "bootstrap race"]
            terminal = [event for event in events if event.get("type") in (
                "session.execution.succeeded", "session.execution.failed", "session.execution.interrupted")]
            self.assertEqual(len(created), 1)
            self.assertEqual(len(admitted), 1)
            self.assertEqual([event.get("type") for event in terminal], ["session.execution.succeeded"])
            self.assertEqual(len(provider.requests), 1)
        finally:
            proxy.release.set()
            watch.close()
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=2)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=2)
            os.close(master)
            proxy.close()
            scratch.cleanup()

    def test_tui_restart_reopens_history_and_continues(self):
        provider = Provider()
        provider.mode = "demo"
        app = self.app(provider)
        scratch = tempfile.TemporaryDirectory(prefix="rust-tui-reopen-")
        self.addCleanup(scratch.cleanup)
        scratch_root = Path(scratch.name)
        answer_first = "Rust TUI demo: REOPEN_FIRST"
        answer_second = "Rust TUI demo: REOPEN_SECOND"

        def launch(server_url=None, session_id=None, prompt=None):
            master, slave = pty.openpty()
            import fcntl
            import struct
            import termios
            fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
            env = os.environ.copy()
            env.update({"OPENCODE_PASSWORD": TOKEN, "OPENCODE_TUI_ENTRY": os.environ["OPENCODE_TUI_ENTRY"],
                        "OPENCODE_TUI_CWD": os.environ["OPENCODE_TUI_CWD"],
                        "OPENCODE_TEST_HOME": str(scratch_root / "home"),
                        "XDG_CONFIG_HOME": str(scratch_root / "config"),
                        "XDG_DATA_HOME": str(scratch_root / "data"),
                        "XDG_STATE_HOME": str(scratch_root / "state"),
                        "XDG_CACHE_HOME": str(scratch_root / "cache"), "TERM": "xterm-256color"})
            env.pop("OPENROUTER_API_KEY", None)
            command = [os.environ["OPENCODE_BUN"], "--no-env-file"]
            preload = os.environ.get("OPENCODE_TUI_PRELOAD")
            if preload:
                command.extend(["--preload", preload])
            command.extend([env["OPENCODE_TUI_ENTRY"], "--server", server_url or app.base])
            if session_id:
                command.extend(["--session", session_id])
            if prompt:
                command.extend(["--prompt", prompt])
            process = subprocess.Popen(command, cwd=env["OPENCODE_TUI_CWD"], env=env, stdin=slave, stdout=slave,
                                       stderr=slave, start_new_session=True, close_fds=True)
            os.close(slave)
            screen = pyte.Screen(80, 24)
            stream = pyte.Stream(screen)
            decoder = codecs.getincrementaldecoder("utf-8")("replace")
            selector = selectors.DefaultSelector()
            selector.register(master, selectors.EVENT_READ)
            return process, master, screen, stream, decoder, selector

        def read_terminal(master, screen, stream, decoder, selector, answered):
            if not selector.select(0.1):
                return
            try:
                data = os.read(master, 4096)
            except OSError:
                return
            answer_terminal_queries(master, data, answered)
            stream.feed(decoder.decode(data))

        def stop_tui(process, master):
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=2)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=2)
            os.close(master)

        first_watch = app.watch()
        self.addCleanup(first_watch.close)
        first_watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        first_session = app.create(title="reopen history")
        first = launch(session_id=first_session["id"], prompt="REOPEN_FIRST")
        first_process, first_master, first_screen, first_stream, first_decoder, first_selector = first
        first_answered = set()
        first_events = []
        first_succeeded = False
        first_deadline = time.monotonic() + min(120, max(1, int(os.environ.get("OPENCODE_TUI_TEST_TIMEOUT", "60"))))
        try:
            while time.monotonic() < first_deadline:
                read_terminal(first_master, first_screen, first_stream, first_decoder, first_selector, first_answered)
                visible = "\n".join(first_screen.display)
                while True:
                    try:
                        event = first_watch.items.get_nowait()
                    except queue.Empty:
                        break
                    if not isinstance(event, Exception):
                        first_events.append(event)
                first_succeeded = any(event.get("type") == "session.execution.succeeded" for event in first_events)
                if answer_first in visible and first_succeeded:
                    break
            self.assertIn(answer_first, "\n".join(first_screen.display), "first real TUI prompt did not render its answer")
            self.assertTrue(first_succeeded, "first real TUI prompt had no successful execution event")
            first_admissions = [event for event in first_events if event.get("type") == "session.inbox.enqueued" and
                                event.get("data", {}).get("item", {}).get("payload", {}).get("text") == "REOPEN_FIRST"]
            self.assertEqual(len(first_admissions), 1)
            self.assertEqual(len(provider.requests), 1)
            session_id = first_admissions[0]["data"]["sessionID"]
            self.assertEqual(session_id, first_session["id"])
            self.assertEqual(len([event for event in first_events if event.get("type") == "session.created"]), 1)
        finally:
            stop_tui(first_process, first_master)
            first_watch.close()

        def read_messages(order=None):
            query = "limit=20" if order is None else "limit=20&order=" + order
            status, page = app.call("GET", f"/api/session/{session_id}/message?{query}")
            self.assertEqual(status, 200)
            self.assertIn("data", page)
            self.assertIn("cursor", page)
            return page

        asc = read_messages("asc")["data"]
        desc = read_messages("desc")["data"]
        default = read_messages()["data"]
        self.assertEqual([item["id"] for item in desc], [item["id"] for item in reversed(asc)])
        self.assertEqual([item["id"] for item in default], [item["id"] for item in desc])
        self.assertEqual(app.call("GET", f"/api/session/{session_id}/message?order=invalid")[0], 400)
        self.assertEqual(app.call("GET", f"/api/session/{session_id}/message", token="wrong")[0], 401)
        self.assertEqual(app.call("GET", "/api/session/unknown/message")[0], 404)
        original_ids = [item["id"] for item in asc]
        original_values = [(item.get("type"), item.get("text") if item.get("type") == "user" else
                            "".join(part.get("text", "") for part in item.get("content", []))) for item in asc]
        self.assertEqual([item.get("type") for item in asc], ["user", "assistant"])
        self.assertEqual(asc[0]["text"], "REOPEN_FIRST")
        self.assertEqual("".join(part.get("text", "") for part in asc[1]["content"]), answer_first)

        app.stop()
        restarted = App(self, app.provider, root=app.root)
        self.apps.append(restarted)
        reopened = restarted.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")[1]["data"]
        self.assertEqual([item["id"] for item in reopened], original_ids)
        reopened_values = [(item.get("type"), item.get("text") if item.get("type") == "user" else
                            "".join(part.get("text", "") for part in item.get("content", []))) for item in reopened]
        self.assertEqual(reopened_values, original_values)

        second_watch = restarted.watch()
        self.addCleanup(second_watch.close)
        second_watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        second = launch(server_url=restarted.base, session_id=session_id)
        second_process, second_master, second_screen, second_stream, second_decoder, second_selector = second
        second_answered = set()
        second_events = []
        answer = False
        second_deadline = time.monotonic() + min(120, max(1, int(os.environ.get("OPENCODE_TUI_TEST_TIMEOUT", "60"))))
        try:
            while time.monotonic() < second_deadline:
                read_terminal(second_master, second_screen, second_stream, second_decoder, second_selector, second_answered)
                rows = second_screen.display
                visible = "\n".join(rows)
                user_position = visible.find("REOPEN_FIRST")
                assistant_position = visible.find(answer_first)
                if user_position >= 0 and assistant_position > user_position:
                    break
                if second_process.poll() is not None:
                    self.fail("reopened TUI exited before showing committed history")
            self.assertGreaterEqual(user_position, 0, "reopened transcript did not render the original user message")
            self.assertGreater(assistant_position, user_position, "reopened transcript did not render user before assistant")
            os.write(second_master, b"REOPEN_SECOND\r")
            terminal_success = False
            while time.monotonic() < second_deadline:
                read_terminal(second_master, second_screen, second_stream, second_decoder, second_selector, second_answered)
                if answer_second in "\n".join(second_screen.display):
                    answer = True
                while True:
                    try:
                        event = second_watch.items.get_nowait()
                    except queue.Empty:
                        break
                    if not isinstance(event, Exception):
                        second_events.append(event)
                terminal_success = any(event.get("type") == "session.execution.succeeded" for event in second_events)
                if answer and terminal_success:
                    break
            self.assertTrue(answer, "reopened TUI did not render the continuation answer")
            self.assertTrue(terminal_success, "continuation had no successful execution event")
            admissions = [event for event in second_events if event.get("type") == "session.inbox.enqueued" and
                          event.get("data", {}).get("sessionID") == session_id and
                          event.get("data", {}).get("item", {}).get("payload", {}).get("text") == "REOPEN_SECOND"]
            executions = [event for event in second_events if event.get("type") == "session.execution.started" and
                          event.get("data", {}).get("sessionID") == session_id]
            terminals = [event for event in second_events if event.get("type") in (
                "session.execution.succeeded", "session.execution.failed", "session.execution.interrupted") and
                event.get("data", {}).get("sessionID") == session_id]
            self.assertEqual(len(admissions), 1)
            self.assertEqual(len(executions), 1)
            self.assertEqual([event.get("type") for event in terminals], ["session.execution.succeeded"])
            self.assertEqual(len(provider.requests), 2)
            after = restarted.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")[1]["data"]
            self.assertEqual([item["id"] for item in after[:len(original_ids)]], original_ids)
            after_values = [(item.get("type"), item.get("text") if item.get("type") == "user" else
                             "".join(part.get("text", "") for part in item.get("content", [])))
                            for item in after[:len(original_ids)]]
            self.assertEqual(after_values, original_values)
            self.assertEqual(after[len(original_ids)]["text"], "REOPEN_SECOND")
            self.assertEqual("".join(part.get("text", "") for part in after[len(original_ids) + 1]["content"]), answer_second)
        finally:
            stop_tui(second_process, second_master)
            second_watch.close()
            scratch.cleanup()


if __name__ == "__main__":
    unittest.main()
