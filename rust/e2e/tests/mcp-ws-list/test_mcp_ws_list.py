"""Public MCP WebSocket listing and client visibility checks."""

import base64
import hashlib
import http.server
import json
import os
import queue
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


CLIENT_SHA256 = "c6c2eb2f43e2f3c7e73c06e82adaf3459d20f44e38c4829e0b35959f751f270f"
EXPECTED_TOOL = {
    "name": "tui_open_terminal",
    "description": "Open a terminal",
    "parameters": {"type": "object"},
    "strict": False,
}
EXPECTED_MCP_TOOL = {
    "name": "open_terminal",
    "description": "Open a terminal",
    "inputSchema": {"type": "object"},
}
CLIENT_RUNNER = '''
const { connectClientMcp } = await import(process.env.OPENCODE_TEST_CLIENT_MCP!)
let calls = 0
const connection = connectClientMcp({
  url: process.env.MCP_WS_URL,
  name: "tui",
  directory: process.env.MCP_WS_ROOT,
  headers: { authorization: process.env.MCP_WS_AUTHORIZATION },
  tools: [{
    name: "open_terminal",
    description: "Open a terminal",
    inputSchema: { type: "object" },
    handler: () => { calls++; return { content: [] } },
  }],
})
console.log(JSON.stringify({ event: "ready" }))
await new Promise(resolve => process.stdin.once("data", resolve))
await connection.close()
console.log(JSON.stringify({ event: "closed", calls }))
'''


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
        completed = threading.Event()
        with self.server.lock:
            self.server.requests.append({"body": body, "at": time.monotonic(), "completed": completed})
        model = body.get("model", "fixture-model")
        chunk = {
            "id": "mcp-ws-list-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": "LIST_OK"},
                         "finish_reason": None}],
        }
        terminal = {
            "id": "mcp-ws-list-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        payload = (b"data: " + json.dumps(chunk).encode() + b"\n\n" + b"data: "
                   + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        completed.set()


class JsonLineReader:
    def __init__(self, stream):
        self.stream = stream
        self.lines = queue.Queue()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        try:
            for line in self.stream:
                try:
                    self.lines.put(json.loads(line))
                except json.JSONDecodeError:
                    self.lines.put({"_invalid_json": True})
        finally:
            self.lines.put(None)

    def get(self, timeout=10):
        try:
            item = self.lines.get(timeout=timeout)
        except queue.Empty as error:
            raise AssertionError("child process event timed out") from error
        if item is None:
            raise AssertionError("child process exited before expected event")
        self.assert_valid(item)
        return item

    @staticmethod
    def assert_valid(item):
        if item.get("_invalid_json"):
            raise AssertionError("child process emitted invalid JSON output")


class RawWebSocket:
    def __init__(self, host, port, path, authorization=None, origin=None):
        self.socket = socket.create_connection((host, port), timeout=5)
        self.socket.settimeout(5)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        headers = [
            f"GET {path} HTTP/1.1",
            f"Host: {host}:{port}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
        ]
        if authorization:
            headers.append("Authorization: " + authorization)
        if origin:
            headers.append("Origin: " + origin)
        self.buffer = b""
        self.socket.sendall(("\r\n".join(headers) + "\r\n\r\n").encode("ascii"))
        self.response = self._read_headers()
        self.status = int(self.response.split(b" ", 2)[1])

    def _read_headers(self):
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self.socket.recv(4096)
            if not chunk:
                break
            response += chunk
            if len(response) > 32768:
                raise AssertionError("WebSocket upgrade response headers exceeded limit")
        self.buffer = response.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in response else b""
        return response.split(b"\r\n\r\n", 1)[0]

    def send_frame(self, opcode, payload=b""):
        mask = os.urandom(4)
        length = len(payload)
        first = bytes([0x80 | opcode])
        if length < 126:
            header = first + bytes([0x80 | length])
        elif length < 65536:
            header = first + bytes([0x80 | 126]) + length.to_bytes(2, "big")
        else:
            header = first + bytes([0x80 | 127]) + length.to_bytes(8, "big")
        masked = bytes(value ^ mask[index % 4] for index, value in enumerate(payload))
        self.socket.sendall(header + mask + masked)

    def send_json(self, value):
        self.send_frame(1, json.dumps(value, separators=(",", ":")).encode())

    def recv_frame(self, timeout=10):
        self.socket.settimeout(timeout)
        self._fill_buffer(2)
        first, second = self.buffer[0], self.buffer[1]
        length = second & 0x7F
        offset = 2
        if length == 126:
            self._fill_buffer(4)
            length = int.from_bytes(self.buffer[2:4], "big")
            offset = 4
        elif length == 127:
            self._fill_buffer(10)
            length = int.from_bytes(self.buffer[2:10], "big")
            offset = 10
        mask = second & 0x80
        if mask:
            self._fill_buffer(offset + 4)
            masking_key = self.buffer[offset:offset + 4]
            offset += 4
        else:
            masking_key = b""
        self._fill_buffer(offset + length)
        payload = self.buffer[offset:offset + length]
        self.buffer = self.buffer[offset + length:]
        if mask:
            payload = bytes(value ^ masking_key[index % 4] for index, value in enumerate(payload))
        return first & 0x0F, payload

    def _fill_buffer(self, required):
        while len(self.buffer) < required:
            data = self.socket.recv(4096)
            if not data:
                raise AssertionError("WebSocket reached EOF before a complete frame")
            self.buffer += data

    def recv_json(self, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            opcode, payload = self.recv_frame(max(0.01, deadline - time.monotonic()))
            if opcode == 9:
                self.send_frame(10, payload)
                continue
            if opcode == 8:
                raise AssertionError("WebSocket closed before expected JSON-RPC message")
            if opcode == 1:
                return json.loads(payload.decode("utf-8"))
        raise AssertionError("WebSocket JSON-RPC message timed out")

    def close_normally(self):
        self.send_frame(8, (1000).to_bytes(2, "big"))
        opcode, payload = self.recv_frame(timeout=5)
        self.assert_close(opcode, payload)
        self.socket.close()

    @staticmethod
    def assert_close(opcode, payload):
        if opcode != 8 or len(payload) < 2 or int.from_bytes(payload[:2], "big") != 1000:
            raise AssertionError("WebSocket close response was not normal code 1000")


class McpWebSocketListTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-ws-list-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.client_process = None
        self.websockets = []
        self.server = ModelServer()
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        if self.client_process is not None and self.client_process.poll() is None:
            self.client_process.terminate()
            try:
                self.client_process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.client_process.kill()
                self.client_process.wait(timeout=3)
        if self.client_process is not None:
            for stream in (self.client_process.stdin, self.client_process.stdout, self.client_process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        for websocket in self.websockets:
            try:
                websocket.socket.close()
            except OSError:
                pass
        if getattr(self, "product_output", None) is not None:
            self.product_output.thread.join(timeout=2)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def start_product(self):
        control = self.root / "control"
        project = self.root / "project"
        tmp = control / "tmp"
        home = control / "home"
        xdg = {name: control / name for name in ("xdg-config", "xdg-data", "xdg-cache", "xdg-state")}
        instructions = control / "instructions"
        for path in (control, project, tmp, home, *xdg.values(), instructions):
            path.mkdir(parents=True, exist_ok=True)
        self.assertEqual(list(instructions.iterdir()), [], "instruction-config must be empty")
        (project / "opencode.json").write_text(json.dumps({"mcp": {"servers": {}}}), encoding="utf-8")
        policy = control / "policy.json"
        policy.write_text(json.dumps({"enabled": True, "allow": []}), encoding="utf-8")
        permissions = control / "permissions.json"
        permissions.write_text(json.dumps({"projectID": "p", "agentRules": [
            {"action": "execute", "resource": "*", "effect": "deny"},
            {"action": "tui_open_terminal", "resource": "*", "effect": "allow"},
        ]}), encoding="utf-8")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.assertTrue(32 <= len(token) <= 128)
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            str(binary), "serve", "--port", "0", "--db", str(control / "server.sqlite"),
            "--directory", str(project), "--base-url",
            "http://127.0.0.1:" + str(self.server.server_address[1]) + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "read",
            "--max-steps", "2", "--permission-config", str(permissions), "--mcp-policy", str(policy),
            "--step-accounting", "logical", "--instructions", "v2", "--instruction-config", str(instructions),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home), "XDG_CONFIG_HOME": str(xdg["xdg-config"]),
            "XDG_DATA_HOME": str(xdg["xdg-data"]), "XDG_CACHE_HOME": str(xdg["xdg-cache"]),
            "XDG_STATE_HOME": str(xdg["xdg-state"]), "TMPDIR": str(tmp),
            "OPENCODE_CONFIG": str(project / "opencode.json"),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        self.process = subprocess.Popen(command, cwd=project, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.product_output = JsonLineReader(self.process.stdout)
        ready = self.product_output.get(timeout=70)
        self.assertEqual(ready.get("event"), "ready", "serve did not emit ready")
        self.assertTrue(isinstance(ready.get("url"), str), "ready URL is missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertIn(parsed.scheme, ("http", "https"))
        host_name = parsed.hostname or "127.0.0.1"
        port = parsed.port
        self.assertIsNotNone(port)
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.ws_host = host_name
        self.ws_port = port
        self.project = project
        self.tmp = tmp
        self.token = token
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
        self.basic_header = {"Authorization": self.basic}
        self.ws_path = "/api/experimental/client-mcp?location%5Bdirectory%5D=" \
            + urllib.parse.quote(str(project), safe="") + "&name=tui"
        return {"control": control, "project": project, "token": token}

    def api_request(self, method, path, body=None, authorization=None, timeout=10):
        headers = {}
        if authorization:
            headers["Authorization"] = authorization
        payload = None
        if body is not None:
            payload = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.http_base + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def create_and_prompt(self, suffix, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "probe deadline expired before session creation")
        status, created = self.api_request("POST", "/api/session", {
            "location": {"directory": str(self.project)},
        }, self.basic, timeout=remaining)
        self.assertIn(status, (200, 201), "public session creation failed")
        if isinstance(created, dict) and isinstance(created.get("data"), dict):
            created = created["data"]
        returned_id = created.get("id", created.get("sessionID")) if isinstance(created, dict) else None
        self.assertTrue(isinstance(returned_id, str) and returned_id,
                        "public session response did not contain its session ID")
        session_id = returned_id
        text = "LIST_PROBE_" + suffix + "_" + uuid.uuid4().hex[:8]
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "probe deadline expired before prompt")
        status, _ = self.api_request("POST", "/api/session/" + urllib.parse.quote(session_id, safe="")
                                     + "/prompt", {"text": text, "resume": True}, self.basic,
                                     timeout=remaining)
        self.assertIn(status, (200, 202), "public session prompt failed")
        return session_id, text

    def wait_model_request(self, text, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self.server.lock:
                matches = [entry for entry in self.server.requests
                           if any(message.get("role") == "user" and text in str(message.get("content", ""))
                                  for message in entry["body"].get("messages", []))]
            if matches:
                entry = matches[0]
                if entry["completed"].wait(max(0, deadline - time.monotonic())):
                    return entry["body"]
                break
            time.sleep(0.02)
        self.fail("synthetic model request did not arrive before deadline")

    def wait_session_completion(self, session_id, deadline):
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, response = self.api_request("GET", "/api/session/active", authorization=self.basic,
                                                timeout=remaining)
            self.assertEqual(status, 200, "public active-session read failed")
            active = response.get("data") if isinstance(response, dict) else None
            self.assertTrue(isinstance(active, dict), "public active-session data is not an object")
            if active == {}:
                break
            time.sleep(0.03)
        else:
            self.fail("public active-session view did not become empty before deadline")

        message_path = "/api/session/" + urllib.parse.quote(session_id, safe="") \
            + "/message?order=asc&limit=100"
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "probe deadline expired before final message read")
        status, response = self.api_request("GET", message_path, authorization=self.basic,
                                            timeout=remaining)
        self.assertEqual(status, 200, "public session message read failed")
        messages = response.get("data") if isinstance(response, dict) else None
        self.assertTrue(isinstance(messages, list), "public session message data is not a list")
        completed = any(
            message.get("type") == "assistant" and message.get("finish") == "stop"
            and any(block.get("type") == "text" and block.get("text") == "LIST_OK"
                    for block in message.get("content", []) if isinstance(block, dict))
            for message in messages if isinstance(message, dict)
        )
        self.assertTrue(completed, "public session did not persist the completed model answer")

    def model_visibility_matches(self, body, expect_tool):
        tools = body.get("tools") or []
        self.assertTrue(isinstance(tools, list), "model tools field is not a list")
        visible = [tool for tool in tools if tool.get("function", {}).get("name") == EXPECTED_TOOL["name"]]
        if not expect_tool:
            return len(visible) == 0
        if not visible:
            return False
        self.assertEqual(len(visible), 1, "connected client tool was not uniquely visible to model")
        actual = visible[0].get("function", {})
        self.assertEqual(actual, EXPECTED_TOOL, "model received an unexpected client tool schema")
        return True

    def probe_model_visibility(self, suffix, expect_tool, timeout=10):
        deadline = time.monotonic() + timeout
        attempt = 0
        while time.monotonic() < deadline:
            session_id, text = self.create_and_prompt(suffix + "-" + str(attempt), deadline)
            attempt += 1
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "probe deadline expired before model response")
            body = self.wait_model_request(text, remaining)
            self.wait_session_completion(session_id, deadline)
            if self.model_visibility_matches(body, expect_tool):
                return
        self.fail("client tool visibility did not reach expected state before deadline")

    def check_empty_mcp_list(self):
        query = urllib.parse.urlencode({"location[directory]": str(self.project)})
        status, response = self.api_request("GET", "/api/mcp?" + query, authorization=self.basic)
        self.assertEqual(status, 200, "public MCP list request failed")
        self.assertIsInstance(response, dict, "public MCP list response must be an object")
        self.assertEqual(response.get("data"), [], "public MCP list data was not empty")

    def open_ws(self, authorization=None, origin=None):
        websocket = RawWebSocket(self.ws_host, self.ws_port, self.ws_path, authorization, origin)
        self.websockets.append(websocket)
        return websocket

    def initialize_ws(self, ws):
        self.assertEqual(ws.status, 101, "authorized WebSocket upgrade failed")
        initialize = ws.recv_json()
        self.assertEqual(initialize.get("jsonrpc"), "2.0")
        self.assertEqual(initialize.get("method"), "initialize")
        self.assertEqual(initialize.get("params", {}).get("protocolVersion"), "2025-11-25")
        initialize_id = initialize.get("id")
        self.assertIsNotNone(initialize_id)
        ws.send_json({"jsonrpc": "2.0", "id": initialize_id, "result": {
            "protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
            "serverInfo": {"name": "tui", "version": "1.0.0"},
        }})
        initialized = ws.recv_json()
        self.assertEqual(initialized.get("jsonrpc"), "2.0")
        self.assertEqual(initialized.get("method"), "notifications/initialized")
        self.assertNotIn("id", initialized)
        tools_request = ws.recv_json()
        self.assertEqual(tools_request.get("jsonrpc"), "2.0")
        self.assertEqual(tools_request.get("method"), "tools/list")
        tools_id = tools_request.get("id")
        self.assertIn(type(tools_id), (str, int, float), "tools/list request ID must be string or number")
        tools_reply = {"jsonrpc": "2.0", "id": tools_id, "result": {
            "tools": [EXPECTED_MCP_TOOL],
        }}
        self.assertIs(type(tools_reply["id"]), type(tools_id))
        self.assertEqual(tools_reply["id"], tools_id)
        ws.send_json(tools_reply)

    def close_product(self, deadline_seconds=10):
        started = time.monotonic()
        request = urllib.request.Request(self.http_base + "/experimental/m2/command",
                                         data=json.dumps({"id": "close", "op": "close"}).encode(),
                                         headers={"Authorization": "Bearer " + self.token,
                                                  "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=deadline_seconds) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
        self.assertEqual(payload, {"id": "close", "ok": True, "result": None})
        remaining = max(0.01, deadline_seconds - (time.monotonic() - started))
        self.assertEqual(self.process.wait(timeout=remaining), 0, "serve exit status mismatch")
        self.product_output.thread.join(timeout=max(0.01, deadline_seconds - (time.monotonic() - started)))
        self.assertFalse(self.product_output.thread.is_alive(), "serve output reader did not reach EOF")
        self.assertLessEqual(time.monotonic() - started, deadline_seconds, "serve cleanup exceeded ten seconds")

    def test_raw_websocket_auth_lifecycle_and_model_visibility(self):
        self.start_product()
        unauthenticated = self.open_ws()
        self.assertEqual(unauthenticated.status, 401, "unauthenticated WebSocket was not rejected")
        unauthenticated.socket.close()
        denied_origin = self.open_ws(self.basic, "https://untrusted.invalid")
        self.assertEqual(denied_origin.status, 403, "untrusted WebSocket Origin was not rejected")
        denied_origin.socket.close()

        self.check_empty_mcp_list()
        self.probe_model_visibility("raw-before", False)

        ws = self.open_ws(self.basic)
        self.initialize_ws(ws)
        self.probe_model_visibility("raw-attached", True)
        self.check_empty_mcp_list()
        ws.close_normally()

        self.check_empty_mcp_list()
        self.probe_model_visibility("raw-after", False)
        self.close_product()

    def test_public_client_module_visibility_and_unchanged_fixture(self):
        self.start_product()
        module = self.required_path("OPENCODE_TEST_CLIENT_MCP")
        original_hash = hashlib.sha256(module.read_bytes()).hexdigest()
        self.assertEqual(original_hash, CLIENT_SHA256,
                         "provided public client fixture SHA-256 mismatch")
        self.check_empty_mcp_list()
        self.probe_model_visibility("module-before", False)

        runner = self.root / "client-runner.ts"
        runner.write_text(CLIENT_RUNNER, encoding="utf-8")
        base = self.http_base
        env = dict(os.environ)
        env.update({"OPENCODE_TEST_CLIENT_MCP": str(module), "MCP_WS_URL": base,
                    "MCP_WS_ROOT": str(self.project), "MCP_WS_AUTHORIZATION": self.basic})
        bun = self.required_path("OPENCODE_BUN")
        self.client_process = subprocess.Popen([str(bun), "run", str(runner)], cwd=self.root, env=env,
                                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                               stderr=subprocess.DEVNULL, text=True, bufsize=1)
        client_reader = JsonLineReader(self.client_process.stdout)
        ready = client_reader.get(timeout=30)
        self.assertEqual(ready.get("event"), "ready", "public client module did not connect")
        self.probe_model_visibility("module-attached", True)
        self.check_empty_mcp_list()

        self.client_process.stdin.write("close\n")
        self.client_process.stdin.flush()
        client_close_deadline = time.monotonic() + 10
        self.client_process.stdin.close()
        closed = client_reader.get(timeout=max(0.1, client_close_deadline - time.monotonic()))
        self.assertEqual(closed, {"event": "closed", "calls": 0},
                         "public client handler ran or client close result mismatched")
        self.assertEqual(self.client_process.wait(timeout=max(0.1, client_close_deadline - time.monotonic())), 0,
                         "public client module runner did not exit cleanly")
        client_reader.thread.join(timeout=max(0.1, client_close_deadline - time.monotonic()))
        self.assertFalse(client_reader.thread.is_alive(), "client reader did not reach EOF")
        self.check_empty_mcp_list()
        self.probe_model_visibility("module-after", False)
        self.close_product()
        self.assertEqual(hashlib.sha256(module.read_bytes()).hexdigest(), original_hash,
                         "public client fixture hash changed")
        self.assertEqual(hashlib.sha256(module.read_bytes()).hexdigest(), CLIENT_SHA256,
                         "public client fixture SHA-256 changed")


if __name__ == "__main__":
    unittest.main()
