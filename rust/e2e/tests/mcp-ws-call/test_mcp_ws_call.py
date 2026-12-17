"""Public MCP WebSocket tool-call, result, history, and permission checks."""

import hashlib
import base64
import http.server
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
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


CLIENT_SHA256 = "c6c2eb2f43e2f3c7e73c06e82adaf3459d20f44e38c4829e0b35959f751f270f"
TOOL_NAME = "tui_open_terminal"
CLIENT_TOOL_NAME = "open_terminal"
EXPECTED_FUNCTION = {
    "name": TOOL_NAME,
    "description": "Open a terminal",
    "parameters": {
        "type": "object",
        "properties": {"message": {"type": "string"}},
        "required": ["message"],
    },
    "strict": False,
}
EXPECTED_CLIENT_TOOL = {
    "name": CLIENT_TOOL_NAME,
    "description": "Open a terminal",
    "inputSchema": {
        "type": "object",
        "properties": {"message": {"type": "string"}},
        "required": ["message"],
    },
}
ERROR_MESSAGES = {
    "WS_ISERROR": "fixture client failure",
    "WS_PROTOCOL_ERROR": 'MCP tool "open_terminal" on client "tui" failed: fixture protocol failure',
}
ERROR_CONTENT = {
    value: json.dumps({"error": {"type": "tool.execution", "message": message}, "content": []},
                      separators=(",", ":"))
    for value, message in ERROR_MESSAGES.items()
}

TESTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS_DIR / "mcp-ws-list"))
import test_mcp_ws_list as public_driver

CLIENT_RUNNER = '''
const { connectClientMcp } = await import(process.env.OPENCODE_TEST_CLIENT_MCP!)
const calls = []
const connection = connectClientMcp({
  url: process.env.MCP_WS_URL!,
  name: "tui",
  directory: process.env.MCP_WS_ROOT!,
  headers: { authorization: process.env.MCP_WS_AUTHORIZATION! },
  tools: [{
    name: "open_terminal",
    description: "Open a terminal",
    inputSchema: { type: "object", properties: { message: { type: "string" } }, required: ["message"] },
    handler: (args, ctx) => {
      calls.push({ args, sessionID: ctx.sessionID })
      console.log(JSON.stringify({ event: "handler", args, sessionID: ctx.sessionID }))
      if (args.message === "WS_ISERROR") return { content: [{ type: "text", text: "fixture client failure" }], isError: true }
      return { content: [{ type: "text", text: `Opened: ${args.message}` }] }
    },
  }],
})
console.log(JSON.stringify({ event: "ready" }))
await new Promise(resolve => process.stdin.once("data", resolve))
await connection.close()
console.log(JSON.stringify({ event: "closed", calls }))
'''
OBSERVED_CLIENT_RUNNER = '''
const { connectClientMcp } = await import(process.env.OPENCODE_TEST_CLIENT_MCP!)
let toolsListID
let ready = false
function emit(value) { process.stdout.write(JSON.stringify(value) + "\\n") }
function parseFrame(data) {
  if (typeof data !== "string") return null
  try { return JSON.parse(data) } catch { return null }
}
function observe(direction, frame) {
  const event = { event: "wire", direction }
  if (frame.jsonrpc) event.jsonrpc = frame.jsonrpc
  if (frame.id !== undefined) { event.id = frame.id; event.idType = typeof frame.id }
  if (frame.method) event.method = frame.method
  if (frame.params && frame.params.protocolVersion) event.protocolVersion = frame.params.protocolVersion
  if (frame.result && frame.result.protocolVersion) {
    event.protocolVersion = frame.result.protocolVersion
    event.initializeResult = frame.result
  }
  if (frame.result && Array.isArray(frame.result.tools)) event.tools = frame.result.tools
  if (frame.error) event.rpcError = true
  emit(event)
}
class ObservedWebSocket extends WebSocket {
  constructor(url, protocols) {
    super(url, protocols)
    this.addEventListener("open", () => emit({ event: "ws-open" }))
    this.addEventListener("message", (message) => {
      const frame = parseFrame(message.data)
      if (!frame) return
      observe("rx", frame)
      if (frame.method === "tools/list") toolsListID = frame.id
    })
    this.addEventListener("close", (event) => emit({ event: "ws-close", code: event.code, wasClean: event.wasClean }))
    this.addEventListener("error", () => emit({ event: "ws-error" }))
  }
  send(data) {
    super.send(data)
    const frame = parseFrame(data)
    if (!frame) return
    observe("tx", frame)
    if (!ready && toolsListID !== undefined && frame.id === toolsListID && frame.result && Array.isArray(frame.result.tools)) {
      ready = true
      emit({ event: "ready" })
    }
  }
}
let calls = []
const connection = connectClientMcp({
  url: process.env.MCP_WS_URL!,
  name: "tui",
  directory: process.env.MCP_WS_ROOT!,
  headers: { authorization: process.env.MCP_WS_AUTHORIZATION! },
  WebSocket: ObservedWebSocket,
  tools: [{
    name: "open_terminal",
    description: "Open a terminal",
    inputSchema: { type: "object", properties: { message: { type: "string" } }, required: ["message"] },
    handler: (args, ctx) => {
      calls.push({ args, sessionID: ctx.sessionID })
      emit({ event: "handler", args, sessionID: ctx.sessionID })
      if (args.message === "WS_ISERROR") return { content: [{ type: "text", text: "fixture client failure" }], isError: true }
      return { content: [{ type: "text", text: `Opened: ${args.message}` }] }
    },
  }],
})
await new Promise(resolve => process.stdin.once("data", resolve))
await connection.close()
console.log(JSON.stringify({ event: "closed", calls }))
'''


class JsonEventReader:
    def __init__(self, stream):
        self.stream = stream
        self.items = queue.Queue()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        try:
            for line in self.stream:
                try:
                    self.items.put(json.loads(line))
                except json.JSONDecodeError:
                    self.items.put({"event": "invalid-json"})
        finally:
            self.items.put(None)

    def get(self, timeout=10):
        try:
            event = self.items.get(timeout=timeout)
        except queue.Empty as error:
            raise AssertionError("client event did not arrive before deadline") from error
        if event is None:
            raise AssertionError("client process reached EOF before expected event")
        return event

    def drain(self):
        events = []
        while True:
            try:
                event = self.items.get_nowait()
            except queue.Empty:
                return events
            if event is None:
                self.items.put(None)
                return events
            events.append(event)


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.model_call_ids = {}
        self.request_counts = {}
        super().__init__(("127.0.0.1", 0), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        messages = body.get("messages", [])
        users = [message for message in messages if message.get("role") == "user"]
        user_text = str(users[-1].get("content", "")) if users else ""
        value = next((name for name in self.server.model_call_ids if name in user_text), None)
        is_probe = "WC_PROBE:" in user_text or "WC_CALL:WC_PROBE:" in user_text
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        with self.server.lock:
            count = self.server.request_counts.get(value, 0)
            self.server.request_counts[value] = count + 1
        stage = "probe" if is_probe else ("continue" if count else "call")
        model_call_id = self.server.model_call_ids.get(value)
        completed = threading.Event()
        record = {"body": body, "value": value, "user_text": user_text, "stage": stage,
                  "tool_messages": tool_messages, "completed": completed}
        with self.server.lock:
            self.server.requests.append(record)

        model = body.get("model", "fixture-model")
        if stage in ("continue", "probe"):
            delta = {"role": "assistant", "content": "PROBE_DONE" if stage == "probe"
                     else "FINISHED_" + str(value)}
            finish_reason = "stop"
        else:
            proposal = {
                "index": 0,
                "id": model_call_id,
                "type": "function",
                "function": {"name": TOOL_NAME, "arguments": json.dumps({"message": value})},
            }
            record["proposal"] = proposal
            delta = {"role": "assistant", "tool_calls": [proposal]}
            finish_reason = "tool_calls"
        initial = {
            "id": "mcp-ws-call-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
        }
        terminal = {
            "id": "mcp-ws-call-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}],
        }
        payload = (b"data: " + json.dumps(initial).encode() + b"\n\n" + b"data: "
                   + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        completed.set()


class WebSocketObserver:
    def __init__(self, websocket):
        self.websocket = websocket
        self.stop_event = threading.Event()
        self.frames = []
        self.errors = []
        self.closed = False
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        while not self.stop_event.is_set():
            try:
                opcode, payload = self.websocket.recv_frame(timeout=0.1)
            except socket.timeout:
                continue
            except AssertionError as error:
                self.errors.append(str(error))
                return
            except OSError:
                self.errors.append("WebSocket socket closed")
                return
            if opcode == 8:
                self.closed = True
                return
            if opcode == 9:
                self.websocket.send_frame(10, payload)
                continue
            if opcode == 1:
                try:
                    self.frames.append(json.loads(payload.decode("utf-8")))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.errors.append("invalid JSON-RPC frame")
                    return

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=1)
        return not self.thread.is_alive()


class McpWebSocketCallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-ws-call-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.client_process = None
        self.websockets = []
        self.observers = []
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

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
        for process in (self.process, self.client_process):
            if process is not None:
                for stream in (process.stdin, process.stdout, process.stderr):
                    if stream is not None and not stream.closed:
                        stream.close()
        for observer in self.observers:
            observer.stop()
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
            {"action": TOOL_NAME, "resource": "*", "effect": "deny" if deny_tool else "allow"},
        ]}), encoding="utf-8")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            str(binary), "serve", "--port", "0", "--db", str(control / "server.sqlite"),
            "--directory", str(project), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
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
        self.product_output = public_driver.JsonLineReader(self.process.stdout)
        ready = self.product_output.get(timeout=70)
        self.assertEqual(ready.get("event"), "ready", "serve did not emit ready")
        self.assertTrue(isinstance(ready.get("url"), str), "serve ready URL is missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertIn(parsed.scheme, ("http", "https"))
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.ws_host = parsed.hostname or "127.0.0.1"
        self.ws_port = parsed.port
        self.project = project
        self.tmp = tmp
        self.token = token
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
        self.ws_path = "/api/experimental/client-mcp?location%5Bdirectory%5D=" \
            + urllib.parse.quote(str(project), safe="") + "&name=tui"

    def api_request(self, method, path, body=None, timeout=10):
        headers = {"Authorization": self.basic}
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
                                     + "/prompt", {"itemID": item_id, "text": text, "resume": True})
        self.assertIn(status, (200, 202), "public session prompt failed")
        return session_id, item_id, text

    def attach_raw(self, tools=None):
        websocket = public_driver.RawWebSocket(self.ws_host, self.ws_port, self.ws_path, self.basic)
        self.websockets.append(websocket)
        self.assertEqual(websocket.status, 101, "authorized WebSocket upgrade failed")
        initialize = websocket.recv_json()
        self.assertEqual(initialize.get("method"), "initialize")
        self.assertEqual(initialize.get("params", {}).get("protocolVersion"), "2025-11-25")
        init_id = initialize.get("id")
        websocket.send_json({"jsonrpc": "2.0", "id": init_id, "result": {
            "protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
            "serverInfo": {"name": "tui", "version": "1.0.0"},
        }})
        initialized = websocket.recv_json()
        self.assertEqual(initialized.get("method"), "notifications/initialized")
        self.assertNotIn("id", initialized)
        tools_request = websocket.recv_json()
        self.assertEqual(tools_request.get("method"), "tools/list")
        tools_id = tools_request.get("id")
        self.assertIn(type(tools_id), (str, int, float), "tools/list ID must be string or number")
        if tools is None:
            tools = [EXPECTED_CLIENT_TOOL]
        reply = {"jsonrpc": "2.0", "id": tools_id, "result": {"tools": tools}}
        self.assertIs(type(reply["id"]), type(tools_id))
        self.assertEqual(reply["id"], tools_id)
        websocket.send_json(reply)
        return websocket

    def wait_model_request(self, text, stage, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self.model.lock:
                matches = [record for record in self.model.requests
                           if record["user_text"] == text and record["stage"] == stage]
            if matches:
                record = matches[0]
                if record["completed"].wait(max(0, deadline - time.monotonic())):
                    return record
                break
            time.sleep(0.02)
        self.fail("synthetic model request did not complete before deadline")

    def wait_idle(self, deadline):
        while time.monotonic() < deadline:
            status, response = self.api_request("GET", "/api/session/active",
                                                timeout=max(0.1, deadline - time.monotonic()))
            self.assertEqual(status, 200, "public active-session read failed")
            active = response.get("data") if isinstance(response, dict) else None
            self.assertTrue(isinstance(active, dict), "public active-session data is not an object")
            if active == {}:
                return
            time.sleep(0.03)
        self.fail("public active-session view did not become empty")

    def history(self, session_id, deadline):
        self.wait_idle(deadline)
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?order=asc&limit=100"
        status, response = self.api_request("GET", path, timeout=max(0.1, deadline - time.monotonic()))
        self.assertEqual(status, 200, "public session history read failed")
        messages = response.get("data") if isinstance(response, dict) else None
        self.assertTrue(isinstance(messages, list), "public session history data is not a list")
        return messages

    def wait_client_tool_visible(self, suffix, timeout=10):
        deadline = time.monotonic() + timeout
        attempt = 0
        while time.monotonic() < deadline:
            session_id, _, text = self.create_prompt("probe-" + suffix + "-" + str(attempt), "WC_PROBE")
            attempt += 1
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "client publication probe deadline expired")
            record = self.wait_model_request(text, "probe", remaining)
            messages = self.history(session_id, deadline)
            self.assertTrue(any(
                message.get("type") == "assistant" and message.get("finish") == "stop"
                and any(block.get("type") == "text" and block.get("text") == "PROBE_DONE"
                        for block in message.get("content", []) if isinstance(block, dict))
                for message in messages if isinstance(message, dict)
            ), "client publication probe did not finish normally")
            tools = record["body"].get("tools") or []
            self.assertTrue(isinstance(tools, list), "probe model tools field is not a list")
            matches = [tool.get("function", {}) for tool in tools
                       if tool.get("function", {}).get("name") == TOOL_NAME]
            if not matches:
                continue
            self.assertEqual(len(matches), 1, "client tool schema appeared more than once")
            self.assertEqual(matches[0], EXPECTED_FUNCTION, "published client tool schema mismatch")
            return
        self.fail("client tool schema was not published before deadline")

    def receive_tool_call(self, websocket, session_id, value, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = websocket.recv_json(timeout=max(0.1, deadline - time.monotonic()))
            if frame.get("method") != "tools/call":
                continue
            self.assertEqual(frame.get("jsonrpc"), "2.0")
            request_id = frame.get("id")
            self.assertIn(type(request_id), (str, int, float), "tools/call ID must be string or number")
            params = frame.get("params", {})
            self.assertEqual(params.get("name"), CLIENT_TOOL_NAME)
            self.assertEqual(params.get("arguments"), {"message": value})
            metadata = params.get("_meta", {})
            self.assertEqual(metadata.get("ai.opencode/sessionID"), session_id)
            progress_token = metadata.get("progressToken")
            self.assertIn(type(progress_token), (str, int, float), "progressToken must be string or number")
            return frame
        self.fail("client tools/call did not arrive before deadline")

    def send_tool_response(self, websocket, frame, value):
        response_id = frame["id"]
        if value == "WS_SUCCESS":
            response = {"jsonrpc": "2.0", "id": response_id, "result": {
                "content": [{"type": "text", "text": "Opened: WS_SUCCESS"}],
            }}
        elif value == "WS_ISERROR":
            response = {"jsonrpc": "2.0", "id": response_id, "result": {
                "content": [{"type": "text", "text": "fixture client failure"}], "isError": True,
            }}
        else:
            response = {"jsonrpc": "2.0", "id": response_id, "error": {
                "code": -32000, "message": "fixture protocol failure",
            }}
        self.assertIs(type(response["id"]), type(response_id))
        self.assertEqual(response["id"], response_id)
        websocket.send_json(response)

    def assert_model_continue(self, record, model_call_id, expected_content):
        matches = [message for message in record["tool_messages"]
                   if message.get("tool_call_id") == model_call_id]
        self.assertEqual(len(matches), 1, "model continuation did not contain exactly one matching tool result")
        self.assertEqual(matches[0].get("content"), expected_content,
                         "model continuation tool result content mismatch")
        self.assertEqual(sum(message.get("role") == "tool" for message in record["tool_messages"]), 1,
                         "model continuation contained extra tool results")

    def assert_history(self, messages, model_call_id, value, state_status, finish_value):
        assistant_tools = [
            (index, message, content)
            for index, message in enumerate(messages)
            if isinstance(message, dict) and message.get("type") == "assistant"
            and message.get("finish") == "tool-calls"
            for content in message.get("content", [])
            if isinstance(content, dict) and content.get("type") == "tool"
        ]
        self.assertEqual(len(assistant_tools), 1, "public history did not have one tool-call assistant message")
        tool_index, _assistant, tool = assistant_tools[0]
        self.assertEqual(tool.get("id"), model_call_id)
        self.assertEqual(tool.get("name"), TOOL_NAME)
        state = tool.get("state", {})
        self.assertEqual(state.get("input"), {"message": value})
        self.assertEqual(state.get("status"), state_status)
        if state_status == "completed":
            self.assertEqual(state.get("content"), [{"type": "text", "text": "Opened: WS_SUCCESS"}])
        else:
            self.assertEqual(state.get("error"), {"type": "tool.execution", "message": ERROR_MESSAGES[value]})
        final_messages = [
            message for message in messages[tool_index + 1:]
            if isinstance(message, dict) and message.get("type") == "assistant"
            and message.get("finish") == "stop"
            and any(block.get("type") == "text" and block.get("text") == finish_value
                    for block in message.get("content", []) if isinstance(block, dict))
        ]
        self.assertEqual(len(final_messages), 1, "public history final assistant message mismatch")

    def assert_denied_history(self, messages, model_call_id):
        tool_records = [(index, content) for index, message in enumerate(messages)
                        if isinstance(message, dict) and message.get("type") == "assistant"
                        and message.get("finish") == "tool-calls"
                        for content in message.get("content", [])
                        if isinstance(content, dict) and content.get("type") == "tool"]
        denied = [(index, tool) for index, tool in tool_records
                  if tool.get("id") == model_call_id and tool.get("name") == TOOL_NAME]
        self.assertEqual(len(denied), 1, "history did not record refusal for the original proposed tool")
        self.assertEqual(len(tool_records), 1, "history represented the denied call as another tool")
        tool_index, denied_tool = denied[0]
        state = denied_tool.get("state", {})
        self.assertEqual(state.get("input"), {"message": "WS_DENIED"})
        self.assertEqual(state.get("status"), "error", "denied call history did not record an error")
        self.assertTrue(state.get("error"), "denied call history omitted its error")
        self.assertNotIn("Opened: WS_DENIED", json.dumps(denied_tool, ensure_ascii=False),
                         "denied call history contains a successful result")
        final_messages = [message for message in messages[tool_index + 1:]
                          if isinstance(message, dict) and message.get("type") == "assistant"
                          and message.get("finish") == "stop"
                          and any(block.get("type") == "text" and block.get("text") == "FINISHED_WS_DENIED"
                                  for block in message.get("content", []) if isinstance(block, dict))]
        self.assertEqual(len(final_messages), 1, "denied history did not contain the final model answer")

    def assert_denied_continuation(self, continuation, model_call_id):
        matching = [message for message in continuation.get("tool_messages", [])
                    if message.get("tool_call_id") == model_call_id]
        self.assertEqual(len(matching), 1, "denied continuation omitted or duplicated the original tool result")
        self.assertEqual(len(continuation.get("tool_messages", [])), 1,
                         "denied continuation contained extra tool results")
        content = matching[0].get("content")
        self.assertTrue(isinstance(content, str), "denied continuation result was not an error JSON string")
        try:
            normalized = json.loads(content)
        except json.JSONDecodeError:
            self.fail("denied continuation result was not valid JSON")
        self.assertTrue(isinstance(normalized, dict) and normalized.get("error"),
                        "denied continuation did not contain a nonempty error")
        self.assertFalse(normalized.get("content"),
                         "denied continuation contained successful content blocks")
        self.assertNotIn("Opened: WS_DENIED", json.dumps(normalized, ensure_ascii=False),
                         "denied continuation contained successful content")

    def assert_denied_model_request(self, initial, value, model_call_id):
        self.assertEqual(initial.get("value"), value)
        tools = initial["body"].get("tools") or []
        self.assertTrue(isinstance(tools, list), "denied model tools field is not a list")
        advertised = [tool for tool in tools
                      if tool.get("function", {}).get("name") == TOOL_NAME]
        self.assertEqual(advertised, [], "denied tool was advertised to the model")
        proposal = initial.get("proposal")
        self.assertTrue(isinstance(proposal, dict), "controlled model did not propose the denied call")
        self.assertEqual(proposal.get("id"), model_call_id)
        self.assertEqual(proposal.get("function", {}).get("name"), TOOL_NAME)
        self.assertEqual(json.loads(proposal.get("function", {}).get("arguments", "{}")),
                         {"message": value})

    def close_product(self, timeout=10):
        started = time.monotonic()
        request = urllib.request.Request(self.http_base + "/experimental/m2/command",
                                         data=json.dumps({"id": "close", "op": "close"}).encode(),
                                         headers={"Authorization": "Bearer " + self.token,
                                                  "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
        self.assertEqual(payload, {"id": "close", "ok": True, "result": None})
        self.assertEqual(self.process.wait(timeout=max(0.1, timeout - (time.monotonic() - started))), 0)
        self.product_output.thread.join(timeout=max(0.1, timeout - (time.monotonic() - started)))
        self.assertFalse(self.product_output.thread.is_alive(), "serve output reader did not reach EOF")
        self.assertLessEqual(time.monotonic() - started, timeout, "serve cleanup exceeded ten seconds")

    def assert_client_handshake(self, events):
        self.assertEqual(sum(event.get("event") == "ws-open" for event in events), 1,
                         "observed client did not establish exactly one WebSocket")
        self.assertFalse(any(event.get("event") in ("ws-close", "ws-error") for event in events),
                         "client WebSocket closed or errored during registration")
        self.assertFalse(any(event.get("event") == "wire" and event.get("rpcError") for event in events),
                         "client WebSocket received a JSON-RPC error during registration")
        wire = [event for event in events if event.get("event") == "wire"]
        incoming_initialize = next((index, event) for index, event in enumerate(wire)
                                    if event.get("direction") == "rx" and event.get("method") == "initialize")
        init_index, init_request = incoming_initialize
        self.assertEqual(init_request.get("jsonrpc"), "2.0")
        self.assertEqual(init_request.get("protocolVersion"), "2025-11-25")
        init_response_index, init_response = next(
            (index, event) for index, event in enumerate(wire)
            if event.get("direction") == "tx" and event.get("protocolVersion") == "2025-11-25"
            and event.get("id") == init_request.get("id")
            and event.get("idType") == init_request.get("idType")
        )
        self.assertGreater(init_response_index, init_index)
        self.assertEqual(init_response.get("jsonrpc"), "2.0")
        self.assertEqual(init_response.get("initializeResult"), {
            "protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
            "serverInfo": {"name": "tui", "version": "1.0.0"},
        }, "client initialize response did not match the public handshake")
        initialized_index = next(
            index for index, event in enumerate(wire)
            if event.get("direction") == "rx" and event.get("method") == "notifications/initialized"
        )
        self.assertGreater(initialized_index, init_response_index)
        initialized_event = wire[initialized_index]
        self.assertEqual(initialized_event.get("jsonrpc"), "2.0")
        self.assertNotIn("id", initialized_event)
        self.assertFalse(any(event.get("direction") == "tx"
                             for event in wire[initialized_index + 1:
                                               next(index for index, event in enumerate(wire)
                                                    if event.get("direction") == "rx"
                                                    and event.get("method") == "tools/list")]),
                         "client sent a response to notifications/initialized")
        list_index, list_request = next(
            (index, event) for index, event in enumerate(wire)
            if event.get("direction") == "rx" and event.get("method") == "tools/list"
        )
        self.assertGreater(list_index, initialized_index)
        self.assertEqual(list_request.get("jsonrpc"), "2.0")
        self.assertIn(list_request.get("idType"), ("string", "number"))
        list_response_index, list_response = next(
            (index, event) for index, event in enumerate(wire)
            if event.get("direction") == "tx" and event.get("id") == list_request.get("id")
            and event.get("idType") == list_request.get("idType")
            and isinstance(event.get("tools"), list)
        )
        self.assertGreater(list_response_index, list_index)
        self.assertEqual(list_response.get("jsonrpc"), "2.0")
        self.assertEqual(list_response.get("tools"), [EXPECTED_CLIENT_TOOL],
                         "client tools/list response schema mismatch")

    def start_client_runner(self, module, observed=False):
        runner = self.root / "client-runner.ts"
        runner.write_text(OBSERVED_CLIENT_RUNNER if observed else CLIENT_RUNNER, encoding="utf-8")
        self.client_observed = observed
        env = dict(os.environ)
        env.update({"OPENCODE_TEST_CLIENT_MCP": str(module), "MCP_WS_URL": self.http_base,
                    "MCP_WS_ROOT": str(self.project), "MCP_WS_AUTHORIZATION": self.basic})
        bun = self.required_path("OPENCODE_BUN")
        self.client_process = subprocess.Popen([str(bun), "run", str(runner)], cwd=self.root, env=env,
                                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                               stderr=subprocess.DEVNULL, text=True, bufsize=1)
        registration_deadline = time.monotonic() + 10 if observed else None
        reader = JsonEventReader(self.client_process.stdout)
        startup_events = []
        while True:
            if registration_deadline is None:
                timeout = 30
            else:
                timeout = registration_deadline - time.monotonic()
                self.assertGreater(timeout, 0, "client registration exceeded its shared ten-second deadline")
            ready = reader.get(timeout=timeout)
            startup_events.append(ready)
            if ready.get("event") == "ready":
                break
        if observed:
            self.assert_client_handshake(startup_events)
        return reader, startup_events

    def close_client_runner(self, reader, expected_calls, timeout=10):
        self.client_process.stdin.write("close\n")
        self.client_process.stdin.flush()
        deadline = time.monotonic() + timeout
        self.client_process.stdin.close()
        received = []
        saw_closed = False
        saw_ws_close = False
        while time.monotonic() < deadline and (not saw_closed or self.client_observed and not saw_ws_close):
            event = reader.get(timeout=max(0.1, deadline - time.monotonic()))
            received.append(event)
            if event.get("event") == "closed":
                saw_closed = True
            if event.get("event") == "ws-close":
                saw_ws_close = True
        closed = next((event for event in received if event.get("event") == "closed"), None)
        self.assertIsNotNone(closed, "client did not report completed close")
        self.assertEqual(closed, {"event": "closed", "calls": expected_calls},
                         "client close or captured handler calls mismatch")
        if self.client_observed:
            close_events = [event for event in received if event.get("event") == "ws-close"]
            self.assertEqual(len(close_events), 1, "observed client WebSocket did not close exactly once")
            self.assertEqual(close_events[0].get("code"), 1000, "client WebSocket did not close normally")
            self.assertFalse(any(event.get("event") == "ws-error" for event in received),
                             "client WebSocket errored during close")
        self.assertEqual(self.client_process.wait(timeout=max(0.1, deadline - time.monotonic())), 0,
                         "public client module runner did not exit cleanly")
        reader.thread.join(timeout=max(0.1, deadline - time.monotonic()))
        self.assertFalse(reader.thread.is_alive(), "client reader did not reach EOF")
        return received

    def run_raw_case(self, websocket, value, item_suffix):
        model_call_id = "model-" + uuid.uuid4().hex[:12]
        with self.model.lock:
            self.model.model_call_ids[value] = model_call_id
        session_id, _, text = self.create_prompt(item_suffix, value)
        initial = self.wait_model_request(text, "call")
        self.assertEqual(initial["value"], value)
        functions = [tool.get("function", {}) for tool in initial["body"].get("tools", [])
                     if tool.get("function", {}).get("name") == TOOL_NAME]
        self.assertEqual(len(functions), 1, "model request did not contain one registered terminal tool")
        self.assertEqual(functions[0], EXPECTED_FUNCTION)
        rpc_call = self.receive_tool_call(websocket, session_id, value)
        self.send_tool_response(websocket, rpc_call, value)
        continuation = self.wait_model_request(text, "continue")
        expected_content = "Opened: WS_SUCCESS" if value == "WS_SUCCESS" else ERROR_CONTENT[value]
        self.assert_model_continue(continuation, model_call_id, expected_content)
        messages = self.history(session_id, time.monotonic() + 15)
        state_status = "completed" if value == "WS_SUCCESS" else "error"
        self.assert_history(messages, model_call_id, value, state_status, "FINISHED_" + value)

    def test_raw_websocket_three_results_and_history(self):
        self.start_product()
        websocket = self.attach_raw()
        self.wait_client_tool_visible("raw")
        for index, value in enumerate(("WS_SUCCESS", "WS_ISERROR", "WS_PROTOCOL_ERROR")):
            self.run_raw_case(websocket, value, "raw-" + str(index))
        websocket.close_normally()
        self.close_product()

    def test_bun_client_success_and_iserror(self):
        self.start_product()
        module = self.required_path("OPENCODE_TEST_CLIENT_MCP")
        original_hash = hashlib.sha256(module.read_bytes()).hexdigest()
        self.assertEqual(original_hash, CLIENT_SHA256, "client module SHA-256 mismatch")
        client_reader, _ = self.start_client_runner(module)
        self.wait_client_tool_visible("module")

        captured = []
        for index, value in enumerate(("WS_SUCCESS", "WS_ISERROR")):
            model_call_id = "model-client-" + uuid.uuid4().hex[:10]
            with self.model.lock:
                self.model.model_call_ids[value] = model_call_id
            session_id, _, text = self.create_prompt("client-" + str(index), value)
            initial = self.wait_model_request(text, "call")
            self.assertEqual(initial["value"], value)
            call_event = client_reader.get(timeout=15)
            self.assertEqual(call_event.get("event"), "handler")
            self.assertEqual(call_event.get("args"), {"message": value})
            self.assertEqual(call_event.get("sessionID"), session_id)
            captured.append({"args": call_event["args"], "sessionID": call_event["sessionID"]})
            continuation = self.wait_model_request(text, "continue")
            expected_content = "Opened: WS_SUCCESS" if value == "WS_SUCCESS" else ERROR_CONTENT[value]
            self.assert_model_continue(continuation, model_call_id, expected_content)
            messages = self.history(session_id, time.monotonic() + 15)
            self.assert_history(messages, model_call_id, value,
                                "completed" if value == "WS_SUCCESS" else "error", "FINISHED_" + value)
        self.close_client_runner(client_reader, captured)
        self.close_product()
        self.assertEqual(hashlib.sha256(module.read_bytes()).hexdigest(), original_hash,
                         "client module SHA-256 changed")

    def test_denied_raw_client_receives_no_tool_call(self):
        self.start_product(deny_tool=True)
        websocket = self.attach_raw()
        observer = WebSocketObserver(websocket)
        self.observers.append(observer)
        value = "WS_DENIED"
        model_call_id = "model-deny-" + uuid.uuid4().hex[:10]
        with self.model.lock:
            self.model.model_call_ids[value] = model_call_id
        session_id, _, text = self.create_prompt("denied", value)
        initial = self.wait_model_request(text, "call")
        self.assert_denied_model_request(initial, value, model_call_id)
        continuation = self.wait_model_request(text, "continue")
        self.assert_denied_continuation(continuation, model_call_id)
        deadline = time.monotonic() + 15
        denied_history = self.history(session_id, deadline)
        self.assert_denied_history(denied_history, model_call_id)
        with self.model.lock:
            continuations = [record for record in self.model.requests
                             if record.get("value") == value and record.get("stage") == "continue"]
        self.assertFalse(any(message.get("tool_call_id") == model_call_id
                             and message.get("content") == "Opened: WS_DENIED"
                             for record in continuations for message in record.get("tool_messages", [])),
                         "denied call produced a successful model-visible result")
        self.assertEqual(len(continuations), 1, "denied probe did not produce exactly one continuation")
        self.assertTrue(observer.stop(), "denied client WebSocket observer did not stop")
        self.assertFalse(observer.closed, "denied client WebSocket closed before normal cleanup")
        self.assertEqual(observer.errors, [], "denied client WebSocket emitted an error or reached EOF")
        self.assertFalse(any(frame.get("method") == "tools/call" for frame in observer.frames),
                         "denied tool produced a WebSocket tools/call")
        self.assertFalse(any("error" in frame for frame in observer.frames),
                         "denied client WebSocket emitted an error before completion")
        websocket.close_normally()
        self.close_product()

    def test_denied_bun_client_handler_is_not_called(self):
        self.start_product(deny_tool=True)
        module = self.required_path("OPENCODE_TEST_CLIENT_MCP")
        original_hash = hashlib.sha256(module.read_bytes()).hexdigest()
        self.assertEqual(original_hash, CLIENT_SHA256, "client module SHA-256 mismatch")
        client_reader, _ = self.start_client_runner(module, observed=True)
        value = "WS_DENIED"
        model_call_id = "model-deny-client-" + uuid.uuid4().hex[:8]
        with self.model.lock:
            self.model.model_call_ids[value] = model_call_id
        session_id, _, text = self.create_prompt("denied-client", value)
        initial = self.wait_model_request(text, "call")
        self.assert_denied_model_request(initial, value, model_call_id)
        continuation = self.wait_model_request(text, "continue")
        self.assert_denied_continuation(continuation, model_call_id)
        deadline = time.monotonic() + 15
        denied_history = self.history(session_id, deadline)
        self.assert_denied_history(denied_history, model_call_id)
        with self.model.lock:
            continuations = [record for record in self.model.requests
                             if record.get("value") == value and record.get("stage") == "continue"]
        self.assertFalse(any(message.get("tool_call_id") == model_call_id
                             and message.get("content") == "Opened: WS_DENIED"
                             for record in continuations for message in record.get("tool_messages", [])),
                         "denied call produced a successful model-visible result")
        self.assertEqual(len(continuations), 1, "denied probe did not produce exactly one continuation")
        pending_events = client_reader.drain()
        self.assertFalse(any(event.get("event") in ("ws-close", "ws-error")
                             or event.get("event") == "wire" and event.get("rpcError")
                             for event in pending_events),
                         "client WebSocket closed or errored before denied probe completion")
        self.assertFalse(any(event.get("event") == "ws-open" for event in pending_events),
                         "client opened an extra WebSocket during the denied probe")
        self.assertFalse(any(event.get("event") == "wire" and event.get("direction") == "rx"
                             and event.get("method") == "tools/call" for event in pending_events),
                         "denied WebSocket received tools/call")
        self.assertFalse(any(event.get("event") == "handler" for event in pending_events),
                         "denied client handler ran before probe completion")
        self.assertIsNone(self.client_process.poll(), "client connection closed before the denied probe completed")
        close_events = self.close_client_runner(client_reader, [])
        self.assertFalse(any(event.get("event") == "wire" and event.get("direction") == "rx"
                             and event.get("method") == "tools/call" for event in close_events),
                         "denied WebSocket received tools/call")
        self.close_product()
        self.assertEqual(hashlib.sha256(module.read_bytes()).hexdigest(), original_hash,
                         "client module SHA-256 changed")


if __name__ == "__main__":
    unittest.main()
