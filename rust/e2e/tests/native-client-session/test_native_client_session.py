"""Black-box coverage for the native Rust session API and preview client."""

import base64
import http.client
import json
import os
import queue
import random
import select
import selectors
import socket
import string
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


DEADLINE = 90
EVENT_DEADLINE = 15


def required_env(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"required test environment variable is missing: {name}")
    return value


class ChatFixture:
    def __init__(self):
        self.responses = queue.Queue()
        self.entered = queue.Queue()
        self.release = threading.Event()
        self.failed = threading.Event()
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                request = json.loads(self.rfile.read(size))
                fixture.entered.put(request)
                response = fixture.responses.get(timeout=DEADLINE)
                if response == "hold":
                    fixture.release.wait(DEADLINE)
                    response = fixture.responses.get(timeout=DEADLINE)
                if callable(response):
                    response = response(request)
                if response == "error":
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(b'{"error":"fixture failure"}')
                    fixture.failed.set()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                if isinstance(response, bytes):
                    self.wfile.write(response)
                else:
                    for chunk in response:
                        self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
                    self.wfile.write(b"data: [DONE]\n\n")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def close(self):
        self.release.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def complete(self, text):
        self.responses.put([
            {"id": "fixture", "object": "chat.completion.chunk", "model": "fixture", "created": 1, "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}]},
            {"id": "fixture", "object": "chat.completion.chunk", "model": "fixture", "created": 1, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ])

    def tool_call(self, name, arguments, call_id="call_fixture"):
        self.responses.put([
            {"id": "fixture", "object": "chat.completion.chunk", "model": "fixture", "created": 1, "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [{"index": 0, "id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}]}, "finish_reason": None}]},
            {"id": "fixture", "object": "chat.completion.chunk", "model": "fixture", "created": 1, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        ])


class NativeServer:
    def __init__(self, mode="text", max_steps=1, tui_compat="on"):
        self.temp = tempfile.TemporaryDirectory(prefix="ocn01-")
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.project = self.root / "project"
        self.instructions = self.root / "instructions"
        self.wait_connections = []
        self.home.mkdir()
        self.project.mkdir()
        self.instructions.mkdir()
        self.permissions = self.root / "permissions.json"
        self.permissions.write_text(json.dumps({"projectID": "p", "agentRules": [{"action": "read", "resource": "*", "effect": "ask"}]}))
        self.token = "".join(random.SystemRandom().choices(string.ascii_letters + string.digits, k=40))
        self.chat = ChatFixture()
        self.database = self.root / "state.sqlite"
        binary = required_env("OPENCODE_RUST_BIN")
        command = [binary, "serve", "--port", "0", "--timeout-ms", "60000", "--db", str(self.database), "--directory", str(self.project), "--base-url", self.chat.url, "--model", "fixture", "--bun", required_env("OPENCODE_BUN"), "--host", required_env("OPENCODE_BRIDGE_HOST")]
        if tui_compat is not None:
            command += ["--tui-compat", tui_compat]
        if mode == "tool":
            command += ["--model-route", "openai-chat", "--step-accounting", "logical", "--instructions", "v2", "--instruction-config", str(self.instructions), "--permission-config", str(self.permissions), "--tool-policy", "read", "--max-steps", str(max_steps)]
        else:
            command += ["--tool-policy", "none", "--max-steps", str(max_steps)]
        self.env = os.environ.copy()
        self.env["HOME"] = str(self.home)
        self.env["XDG_CONFIG_HOME"] = str(self.home / "config")
        self.env["XDG_DATA_HOME"] = str(self.home / "data")
        self.env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        self.env["OPENCODE_PASSWORD"] = self.token
        self.process = subprocess.Popen(command, cwd=self.root, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            self.base = self._ready()
        except BaseException:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            if self.process.stdout is not None:
                self.process.stdout.close()
            self.chat.close()
            self.temp.cleanup()
            raise

    def _ready(self):
        deadline = time.monotonic() + DEADLINE
        selector = selectors.DefaultSelector()
        selector.register(self.process.stdout, selectors.EVENT_READ)
        try:
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise RuntimeError("Rust server exited before announcing readiness")
                if not selector.select(timeout=min(0.25, deadline - time.monotonic())):
                    continue
                line = self.process.stdout.readline()
                if not line:
                    raise RuntimeError("Rust server closed readiness output before announcing readiness")
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if event.get("event") == "ready" and isinstance(event.get("url"), str):
                    return event["url"].rstrip("/")
            raise RuntimeError("Rust server did not announce readiness before deadline")
        finally:
            selector.close()

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if self.process.stdout is not None:
            self.process.stdout.close()
        for connection in self.wait_connections:
            connection.close()
        self.chat.close()
        self.temp.cleanup()

    def request(self, method, path, body=None, token="default", timeout=DEADLINE):
        headers = {}
        if token == "default":
            encoded = base64.b64encode(f"opencode:{self.token}".encode()).decode()
            headers["Authorization"] = f"Basic {encoded}"
        elif token == "bearer":
            headers["Authorization"] = f"Bearer {self.token}"
        elif token:
            headers["Authorization"] = f"Basic {token}"
        if body is not None:
            headers["Content-Type"] = "application/json"
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                content = response.read()
                return response.status, content, response.headers
        except urllib.error.HTTPError as error:
            return error.code, error.read(), error.headers

    def create_session(self):
        status, content, _ = self.request("POST", "/api/session", {"location": {"directory": str(self.project)}})
        self.assert_status(status, 200)
        return json.loads(content)["data"]["id"]

    @staticmethod
    def assert_status(status, expected):
        if status != expected:
            raise AssertionError(f"expected HTTP {expected}, received HTTP {status}")

    def wait_connection(self, session_id):
        parts = urllib.parse.urlsplit(self.base)
        conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=DEADLINE)
        encoded = base64.b64encode(f"opencode:{self.token}".encode()).decode()
        conn.putrequest("POST", f"/api/experimental/session/{session_id}/wait")
        conn.putheader("Authorization", f"Basic {encoded}")
        conn.putheader("Content-Length", "0")
        conn.endheaders()
        self.wait_connections.append(conn)
        return conn

    @staticmethod
    def wait_has_response(conn, timeout=0.2):
        return bool(select.select([conn.sock], [], [], timeout)[0])

    @staticmethod
    def read_wait(conn):
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response.status, body

    @staticmethod
    def disconnect_wait(conn):
        if conn.sock is not None:
            conn.sock.shutdown(socket.SHUT_RDWR)
        conn.close()

    def permission_event(self, session_id, event_type="permission.asked"):
        result = queue.Queue()

        def listen():
            req = urllib.request.Request(self.base + "/api/event", headers={"Authorization": "Basic " + base64.b64encode(f"opencode:{self.token}".encode()).decode()})
            with urllib.request.urlopen(req, timeout=EVENT_DEADLINE) as response:
                if response.headers.get_content_type() != "text/event-stream":
                    raise AssertionError("event endpoint should return an SSE stream")
                block = []
                while True:
                    line = response.readline()
                    if not line:
                        break
                    if line.strip():
                        block.append(line)
                        continue
                    fields = {item.split(b":", 1)[0].decode(): item.split(b":", 1)[1].strip() for item in block if b":" in item}
                    block = []
                    if "data" not in fields:
                        continue
                    event = json.loads(fields["data"])
                    if event.get("type") == "server.connected":
                        self.event_connected.set()
                        continue
                    data = event.get("data", {})
                    if event.get("type") == event_type and data.get("sessionID") == session_id:
                        result.put(event)
                        return

        thread = threading.Thread(target=listen, daemon=True)
        self.event_connected = threading.Event()
        thread.start()
        if not self.event_connected.wait(EVENT_DEADLINE):
            raise AssertionError("event stream did not connect before deadline")
        return thread, result


class NativeClientSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for name in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST", "OPENCODE_NATIVE_BIN"):
            required_env(name)

    def server(self, mode="text", max_steps=1):
        server = NativeServer(mode, max_steps)
        self.addCleanup(server.close)
        return server

    def job_list(self, server, session_id, query=None, token="default"):
        params = {"sessionID": session_id}
        if query:
            params.update(query)
        path = "/api/experimental/job?" + urllib.parse.urlencode(params, doseq=True)
        return server.request("GET", path, token=token)

    def wait_gate(self, path, process):
        deadline = time.monotonic() + DEADLINE
        while time.monotonic() < deadline:
            if path.exists():
                return
            if process.poll() is not None:
                self.fail("job owner exited before the expected public gate")
            threading.Event().wait(0.02)
        self.fail("job owner did not reach the expected gate before deadline")

    def test_descendant_jobs_remain_visible_until_acknowledged(self):
        server = self.server()
        session_id = server.create_session()
        foreign_session = server.create_session()
        status, body, _ = self.job_list(server, session_id, {"descendants": "true"})
        server.assert_status(status, 200)
        self.assertEqual(json.loads(body), {"data": []})

        gate = server.root / "job-gates"
        gate.mkdir()
        job_id = "job-" + uuid.uuid4().hex
        shell_id = "shell-" + uuid.uuid4().hex
        env = server.env.copy()
        env["OPENCODE_M3_PROFILE"] = str(server.database.resolve())
        env["OPENCODE_M3_SESSION_ID"] = session_id
        env["OPENCODE_M3_JOB_ID"] = job_id
        env["OPENCODE_M3_SHELL_ID"] = shell_id
        env["OPENCODE_M3_GATE_DIR"] = str(gate.resolve())
        owner = subprocess.Popen([required_env("OPENCODE_M3_JOB_OWNER"), "--ignored", "--exact", "background_job_remains_visible_until_explicit_acknowledgment", "--nocapture"], cwd=server.root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def cleanup_owner():
            for name in ("allow-background", "release-work", "acknowledge"):
                (gate / name).touch(exist_ok=True)
            if owner.poll() is None:
                try:
                    owner.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    owner.terminate()
                    try:
                        owner.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        owner.kill()
                        owner.wait(timeout=5)

        self.addCleanup(cleanup_owner)
        self.wait_gate(gate / "before-background.ready", owner)
        (gate / "allow-background").touch()
        self.wait_gate(gate / "owner.ready", owner)

        status, body, _ = self.job_list(server, session_id, {"descendants": "true"})
        server.assert_status(status, 200)
        running = json.loads(body)["data"]
        self.assertEqual([job.get("id") for job in running], [job_id])
        self.assertEqual(running[0].get("status"), "running")
        status, body, _ = self.job_list(server, foreign_session, {"descendants": "true"})
        server.assert_status(status, 200)
        self.assertEqual(json.loads(body)["data"], [])

        (gate / "release-work").touch()
        self.wait_gate(gate / "owner.completed", owner)
        status, body, _ = self.job_list(server, session_id, {"descendants": "true"})
        server.assert_status(status, 200)
        completed = json.loads(body)["data"]
        self.assertEqual([job.get("id") for job in completed], [job_id])
        self.assertEqual(completed[0].get("status"), "completed")

        ordinary_status, ordinary_body, _ = self.job_list(server, session_id)
        false_status, false_body, _ = self.job_list(server, session_id, {"descendants": "false"})
        server.assert_status(ordinary_status, 200)
        server.assert_status(false_status, 200)
        self.assertEqual(json.loads(ordinary_body)["data"], json.loads(false_body)["data"])

        (gate / "acknowledge").touch()
        self.wait_gate(gate / "owner.acknowledged", owner)
        self.assertEqual(owner.wait(timeout=DEADLINE), 0)
        status, body, _ = self.job_list(server, session_id, {"descendants": "true"})
        server.assert_status(status, 200)
        self.assertEqual(json.loads(body)["data"], [])

        for query in ({"kind": "shell", "status": "running", "descendants": "true"}, {"status": "running", "descendants": "true"}, {"kind": "shell", "descendants": "true"}):
            params = {"sessionID": session_id, **query}
            path = "/api/experimental/job?" + urllib.parse.urlencode(params)
            status, body, _ = server.request("GET", path)
            server.assert_status(status, 200)
            self.assertEqual(json.loads(body)["data"], [])
        status, body, _ = server.request("GET", "/api/experimental/job?descendants=true")
        server.assert_status(status, 200)
        self.assertEqual(json.loads(body)["data"], [])
        status, body, _ = self.job_list(server, session_id, {"descendants": "true"}, token="")
        server.assert_status(status, 401)
        status, body, _ = self.job_list(server, session_id, {"descendants": "true"}, token="not-valid")
        server.assert_status(status, 401)
        status, _, _ = self.job_list(server, "unknown-session", {"descendants": "true"})
        server.assert_status(status, 404)
        status, _, _ = self.job_list(server, session_id, {"descendants": "true", "unexpected": "x"})
        server.assert_status(status, 400)
        repeated = "/api/experimental/job?" + urllib.parse.urlencode([("sessionID", session_id), ("sessionID", session_id), ("descendants", "true")])
        status, _, _ = server.request("GET", repeated)
        server.assert_status(status, 400)

        no_tui = NativeServer(tui_compat=None)
        self.addCleanup(no_tui.close)
        no_tui_session = "session-" + uuid.uuid4().hex
        status, _, _ = self.job_list(no_tui, no_tui_session, {"descendants": "true"}, token="bearer")
        no_tui.assert_status(status, 501)

    def queue_read(self, server, target, call_id):
        def response(request):
            tool = next(item for item in request["tools"] if item.get("function", {}).get("name") == "read")
            properties = tool["function"].get("parameters", {}).get("properties", {})
            path_key = next((key for key in properties if "path" in key.lower()), None)
            if path_key is None:
                raise AssertionError("published read schema should expose a path argument")
            return [
                {"id": call_id, "object": "chat.completion.chunk", "model": "fixture", "created": 1, "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [{"index": 0, "id": call_id, "type": "function", "function": {"name": "read", "arguments": json.dumps({path_key: str(target.relative_to(server.project))})}}]}, "finish_reason": None}]},
                {"id": call_id, "object": "chat.completion.chunk", "model": "fixture", "created": 1, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            ]

        server.chat.responses.put(response)

    def start_read(self, server, session_id, target, call_id):
        events = server.permission_event(session_id)
        self.queue_read(server, target, call_id)
        status, _, _ = server.request("POST", f"/api/session/{session_id}/prompt", {"text": "Read the fixture file and report its contents.", "resume": True})
        server.assert_status(status, 200)
        model_request = server.chat.entered.get(timeout=DEADLINE)
        event_thread, event_result = events
        event_thread.join(EVENT_DEADLINE)
        self.assertFalse(event_thread.is_alive(), "permission event should arrive before deadline")
        event = event_result.get_nowait()
        self.assertEqual(event["type"], "permission.asked")
        self.assertEqual(event["data"].get("sessionID"), session_id)
        permission = event["data"]
        status, body, _ = server.request("GET", f"/api/session/{session_id}/permission")
        server.assert_status(status, 200)
        self.assertIn(permission, json.loads(body)["data"])
        self.assertTrue(any(item.get("function", {}).get("name") == "read" for item in model_request.get("tools", [])))
        return permission

    def test_wait_idle_admit_only_auth_and_unknown_session(self):
        server = self.server()
        session_id = server.create_session()
        status, _, _ = server.request("POST", f"/api/session/{session_id}/prompt", {"text": "admit only", "resume": False})
        server.assert_status(status, 200)
        status, content, _ = server.request("POST", f"/api/experimental/session/{session_id}/wait")
        server.assert_status(status, 204)
        self.assertTrue(server.chat.entered.empty(), "admit-only input should not reach the model provider")
        status, content, _ = server.request("POST", "/api/experimental/session/unknown-session/wait")
        server.assert_status(status, 404)
        self.assertEqual(json.loads(content), {"_tag": "SessionNotFoundError", "sessionID": "unknown-session", "message": "Session not found: unknown-session"})
        status, _, _ = server.request("POST", f"/api/experimental/session/{session_id}/wait", token="")
        server.assert_status(status, 401)
        status, _, _ = server.request("POST", f"/api/experimental/session/{session_id}/wait", token="not-valid")
        server.assert_status(status, 401)

    def test_waits_share_session_and_idle_wait_is_independent(self):
        server = self.server()
        active = server.create_session()
        idle = server.create_session()
        server.chat.responses.put("hold")
        status, _, _ = server.request("POST", f"/api/session/{active}/prompt", {"text": "hold execution", "resume": True})
        server.assert_status(status, 200)
        server.chat.entered.get(timeout=DEADLINE)
        first = server.wait_connection(active)
        second = server.wait_connection(active)
        self.assertFalse(server.wait_has_response(first), "first wait should remain pending during held model execution")
        self.assertFalse(server.wait_has_response(second), "second wait should remain pending during held model execution")
        status, _, _ = server.request("POST", f"/api/experimental/session/{idle}/wait")
        server.assert_status(status, 204)
        server.chat.complete("released completion")
        server.chat.release.set()
        for connection in (first, second):
            status, body = server.read_wait(connection)
            server.assert_status(status, 204)
            self.assertEqual(body, b"")

    def test_disconnect_waiter_does_not_cancel_execution_or_other_wait(self):
        server = self.server()
        session_id = server.create_session()
        server.chat.responses.put("hold")
        status, _, _ = server.request("POST", f"/api/session/{session_id}/prompt", {"text": "hold then finish", "resume": True})
        server.assert_status(status, 200)
        server.chat.entered.get(timeout=DEADLINE)
        disconnected = server.wait_connection(session_id)
        remaining = server.wait_connection(session_id)
        self.assertFalse(server.wait_has_response(disconnected), "disconnected wait should still be pending before socket close")
        self.assertFalse(server.wait_has_response(remaining), "remaining wait should still be pending during held model execution")
        server.disconnect_wait(disconnected)
        server.chat.complete("still finished")
        server.chat.release.set()
        status, wait_body = server.read_wait(remaining)
        server.assert_status(status, 204)
        self.assertEqual(wait_body, b"")
        status, body, _ = server.request("GET", f"/api/session/{session_id}/message?order=asc&limit=200")
        server.assert_status(status, 200)
        self.assertIn("still finished", json.dumps(json.loads(body)))

    def test_provider_failure_releases_wait(self):
        server = self.server()
        session_id = server.create_session()
        server.chat.responses.put("hold")
        status, _, _ = server.request("POST", f"/api/session/{session_id}/prompt", {"text": "provider fails", "resume": True})
        server.assert_status(status, 200)
        server.chat.entered.get(timeout=DEADLINE)
        waiting = server.wait_connection(session_id)
        self.assertFalse(server.wait_has_response(waiting), "wait should remain pending before provider failure")
        server.chat.responses.put("error")
        server.chat.release.set()
        self.assertTrue(server.chat.failed.wait(DEADLINE), "provider fixture should send its error before wait completes")
        status, wait_body = server.read_wait(waiting)
        server.assert_status(status, 204)
        self.assertEqual(wait_body, b"")
        status, body, _ = server.request("GET", f"/api/session/{session_id}/message?order=asc&limit=200")
        server.assert_status(status, 200)
        self.assertFalse(any(message.get("type") == "assistant" and message.get("finish") == "stop" for message in json.loads(body)["data"]))

    def test_wait_capacity_rejects_excess_connections(self):
        server = self.server()
        session_id = server.create_session()
        server.chat.responses.put("hold")
        status, _, _ = server.request("POST", f"/api/session/{session_id}/prompt", {"text": "hold execution for bounded wait capacity", "resume": True})
        server.assert_status(status, 200)
        server.chat.entered.get(timeout=DEADLINE)
        pending = []
        outcomes = []
        for _ in range(128):
            connection = server.wait_connection(session_id)
            if not server.wait_has_response(connection, timeout=0.05):
                pending.append(connection)
                continue
            status, body = server.read_wait(connection)
            self.assertNotEqual(status, 204, "wait must not complete while the model is held")
            self.assertEqual(status, 503, f"unexpected wait response while the model was held: HTTP {status}")
            outcomes.append((status, body))
        server.chat.complete("capacity released")
        server.chat.release.set()
        for connection in pending:
            status, body = server.read_wait(connection)
            outcomes.append((status, body))
        successful = 0
        rejected = 0
        for status, body in outcomes:
            if status == 503:
                rejected += 1
                continue
            server.assert_status(status, 204)
            self.assertEqual(body, b"")
            successful += 1
        self.assertGreater(rejected, 0, "bounded concurrent wait load should receive HTTP 503")
        self.assertGreater(successful, 0, "at least one accepted wait should finish with empty HTTP 204")

    def test_history_keeps_completed_text_on_repeated_reads(self):
        server = self.server()
        session_id = server.create_session()
        marker = "ocn01-history-" + "".join(random.SystemRandom().choices(string.ascii_lowercase, k=12))
        server.chat.complete(marker)
        status, _, _ = server.request("POST", f"/api/session/{session_id}/prompt", {"text": "return the supplied fixture marker", "resume": True})
        server.assert_status(status, 200)
        status, _, _ = server.request("POST", f"/api/experimental/session/{session_id}/wait")
        server.assert_status(status, 204)
        histories = []
        for _ in range(2):
            status, body, _ = server.request("GET", f"/api/session/{session_id}/message?order=asc&limit=200")
            server.assert_status(status, 200)
            result = json.loads(body)
            self.assertIn("data", result)
            self.assertIn("cursor", result)
            histories.append(json.dumps(result["data"]))
        self.assertEqual(histories[0], histories[1])
        self.assertIn(marker, histories[0])

    def test_permission_once_read_and_following_ask(self):
        server = self.server("tool", max_steps=4)
        session_id = server.create_session()
        marker = "ocn01-file-" + "".join(random.SystemRandom().choices(string.ascii_lowercase, k=12))
        target = server.project / "cases" / "read.txt"
        target.parent.mkdir()
        target.write_text(marker)
        events = server.permission_event(session_id)
        self.queue_read(server, target, "call_read_1")
        status, _, _ = server.request("POST", f"/api/session/{session_id}/prompt", {"text": "Read the fixture file and report its contents.", "resume": True})
        server.assert_status(status, 200)
        prompt = server.chat.entered.get(timeout=DEADLINE)
        self.assertTrue(prompt.get("tools"), "the published model request should include tools")
        self.assertTrue(any(item.get("function", {}).get("name") == "read" for item in prompt.get("tools", [])))
        event_thread, event_result = events
        event_thread.join(EVENT_DEADLINE)
        self.assertFalse(event_thread.is_alive(), "permission event should arrive before deadline")
        asked = event_result.get_nowait()
        self.assertEqual(asked["type"], "permission.asked")
        self.assertNotIn("durable", asked)
        self.assertEqual(asked["data"].get("sessionID"), session_id)
        self.assertEqual(asked["data"].get("action"), "read")
        status, body, _ = server.request("GET", f"/api/session/{session_id}/permission")
        server.assert_status(status, 200)
        permissions = json.loads(body)["data"]
        self.assertTrue(permissions, "read should wait for a permission reply")
        request = permissions[0]
        self.assertEqual(request, asked["data"])
        self.assertEqual(request.get("sessionID"), session_id)
        self.assertEqual(request.get("action"), "read")
        self.assertTrue(request.get("resources"))
        self.assertTrue(request.get("id"))
        self.assertNotIn("durable", request)
        self.assertTrue(server.chat.entered.empty(), "model execution should remain held while permission is pending")
        pending_wait = server.wait_connection(session_id)
        self.assertFalse(server.wait_has_response(pending_wait), "wait should remain pending while permission is open")
        replied_events = server.permission_event(session_id, "permission.replied")
        status, body, _ = server.request("POST", f"/api/session/{session_id}/permission/{request['id']}/reply", {"decision": "once"})
        server.assert_status(status, 204)
        reply_thread, reply_result = replied_events
        reply_thread.join(EVENT_DEADLINE)
        self.assertFalse(reply_thread.is_alive(), "permission reply event should arrive before deadline")
        reply_event = reply_result.get_nowait()
        self.assertEqual(reply_event["type"], "permission.replied")
        self.assertNotIn("durable", reply_event)
        self.assertEqual(reply_event["data"].get("sessionID"), session_id)
        self.assertEqual(reply_event["data"].get("requestID"), request["id"])
        self.assertEqual(reply_event["data"].get("reply"), "once")
        status, body, _ = server.request("GET", f"/api/session/{session_id}/permission")
        server.assert_status(status, 200)
        self.assertEqual(json.loads(body)["data"], [])
        tool_result = server.chat.entered.get(timeout=DEADLINE)
        self.assertTrue(any(message.get("role") == "tool" and marker in json.dumps(message) for message in tool_result.get("messages", [])), "next model request should contain the read result")
        server.chat.complete("READ_CONFIRMED")
        status, wait_body = server.read_wait(pending_wait)
        server.assert_status(status, 204)
        self.assertEqual(wait_body, b"")
        status, body, _ = server.request("GET", f"/api/session/{session_id}/message?order=asc&limit=200")
        server.assert_status(status, 200)
        history = json.loads(body)["data"]
        tool_messages = [message for message in history if message.get("type") == "assistant" and message.get("finish") == "tool-calls"]
        self.assertEqual(len(tool_messages), 1)
        tools = [part for part in tool_messages[0].get("content", []) if part.get("type") == "tool" and part.get("name") == "read"]
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0].get("state", {}).get("status"), "completed")
        self.assertIn(marker, json.dumps(tools[0].get("state", {}).get("content", [])))
        final_messages = [message for message in history if message.get("type") == "assistant" and message.get("finish") == "stop"]
        self.assertEqual(len(final_messages), 1)
        final_text = json.dumps(final_messages[0].get("content", []))
        self.assertIn("READ_CONFIRMED", final_text)
        self.assertNotIn(marker, final_text)

    def test_native_preview_plain_and_json_runs(self):
        native = required_env("OPENCODE_NATIVE_BIN")
        server = self.server()
        for output_format in ("default", "json"):
            server.chat.complete("native probe result")
            session_id = server.create_session()
            env = server.env.copy()
            command = [native, "run", "--server", server.base, "--session", session_id, "--format", output_format, "native probe"]
            completed = subprocess.run(command, cwd=server.project, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=DEADLINE)
            self.assertEqual(completed.returncode, 0, "native preview run should succeed")
            if output_format == "json":
                records = [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]
                self.assertTrue(records)
                self.assertFalse(any(record.get("type") == "error" for record in records))
                text_records = [record for record in records if record.get("type") == "text" and record.get("part", {}).get("type") == "text"]
                self.assertEqual(len(text_records), 1)
                self.assertIn("native probe result", text_records[0]["part"].get("text", ""))
                finishes = [record for record in records if record.get("type") == "step_finish" and record.get("part", {}).get("reason") == "stop"]
                self.assertEqual(len(finishes), 1)
            else:
                self.assertIn("native probe result", completed.stdout)
            status, body, _ = server.request("GET", f"/api/session/{session_id}/message?order=asc&limit=200")
            server.assert_status(status, 200)
            messages = json.loads(body)["data"]
            final = [message for message in messages if message.get("type") == "assistant" and message.get("finish") == "stop"]
            self.assertEqual(len(final), 1)
            self.assertIn("native probe result", json.dumps(final[0].get("content", [])))

    def test_permission_reject_and_interrupt_do_not_read(self):
        for action in ("reject", "interrupt"):
            server = self.server("tool", max_steps=4)
            session_id = server.create_session()
            target = server.project / "cases" / "blocked.txt"
            target.parent.mkdir()
            marker = "ocn01-blocked-" + action
            target.write_text(marker)
            permission = self.start_read(server, session_id, target, "call_" + action)
            waiting = server.wait_connection(session_id)
            self.assertFalse(server.wait_has_response(waiting), "wait should remain pending while permission is open")
            if action == "reject":
                server.chat.complete("The read was rejected.")
                status, _, _ = server.request("POST", f"/api/session/{session_id}/permission/{permission['id']}/reply", {"decision": "reject"})
                server.assert_status(status, 204)
            else:
                status, body, _ = server.request("POST", f"/api/session/{session_id}/interrupt?resume=false")
                server.assert_status(status, 200)
                self.assertTrue(json.loads(body).get("interrupted"))
            status, wait_body = server.read_wait(waiting)
            server.assert_status(status, 204)
            self.assertEqual(wait_body, b"")
            status, body, _ = server.request("GET", f"/api/session/{session_id}/message?order=asc&limit=200")
            server.assert_status(status, 200)
            self.assertNotIn(marker, json.dumps(json.loads(body)["data"]))

    def test_once_does_not_authorize_next_read(self):
        server = self.server("tool", max_steps=4)
        session_id = server.create_session()
        first = server.project / "cases" / "first.txt"
        second = server.project / "cases" / "second.txt"
        first.parent.mkdir()
        first.write_text("first-read-marker")
        second.write_text("second-read-marker")
        first_permission = self.start_read(server, session_id, first, "call_first")
        second_events = server.permission_event(session_id)
        self.queue_read(server, second, "call_second")
        status, _, _ = server.request("POST", f"/api/session/{session_id}/permission/{first_permission['id']}/reply", {"decision": "once"})
        server.assert_status(status, 204)
        next_request = server.chat.entered.get(timeout=DEADLINE)
        self.assertTrue(any(message.get("role") == "tool" and "first-read-marker" in json.dumps(message) for message in next_request.get("messages", [])))
        event_thread, event_result = second_events
        event_thread.join(EVENT_DEADLINE)
        self.assertFalse(event_thread.is_alive(), "next permission should be asked after one-time approval")
        second_event = event_result.get_nowait()
        self.assertEqual(second_event["type"], "permission.asked")
        status, body, _ = server.request("GET", f"/api/session/{session_id}/permission")
        server.assert_status(status, 200)
        self.assertIn(second_event["data"], json.loads(body)["data"])


if __name__ == "__main__":
    unittest.main()
