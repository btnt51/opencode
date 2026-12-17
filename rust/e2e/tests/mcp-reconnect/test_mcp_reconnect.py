"""Public MCP session recovery and permission denial over HTTP."""

import base64
import hashlib
import hmac
import http.server
import json
import os
import secrets
import subprocess
import threading
import time
import unittest
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import test_mcp_auth
import test_mcp_refresh
import test_mcp_ws_call


CASES_SHA256 = "e4a9b5d38941b305137a68f4aad9851d51bd5888f3e6789e106f72697c12f5ef"
TOOL_NAME = "echo_echo"
MCP_TOOL_NAME = "echo"


class ReconnectProviderHandler(test_mcp_refresh.RefreshHandler):
    def session_label(self, value):
        if not value:
            return "absent"
        return self.server.session_labels.get(value, "unknown")

    def do_DELETE(self):
        path = urllib.parse.urlsplit(self.path).path
        if path != "/mcp":
            self.send_empty(404)
            self.record({"method": "DELETE", "path": path, "status": 404})
            return
        session_id = self.headers.get("Mcp-Session-Id", "")
        access = self.bearer()
        session = (session_id == self.server.current_session_id
                   and self.server.current_session_id is not None
                   and self.server.current_session_owner is not None
                   and hmac.compare_digest(access, self.server.current_session_owner))
        authorized = bool(access and self.server.accepted_access_token
                          and hmac.compare_digest(access, self.server.accepted_access_token))
        status = 200 if authorized and session else 401
        self.record({"method": "DELETE", "path": path, "status": status,
                     "session": self.session_label(session_id)})
        with self.server.lock:
            self.server.delete_observations.append({
                "method": "DELETE",
                "path": path,
                "session": self.session_label(session_id),
                "status": status,
                "access_matches": bool(access and self.server.accepted_access_token
                                        and hmac.compare_digest(access, self.server.accepted_access_token)),
                "at": time.monotonic(),
            })
        if status == 200:
            self.server.current_session_id = None
            self.server.current_session_owner = None
        self.send_empty(status)

    def mcp_request(self, body):
        try:
            request = json.loads(body) if body else {}
        except json.JSONDecodeError:
            request = {}
        method = request.get("method")
        params = request.get("params") if isinstance(request.get("params"), dict) else {}
        access = self.bearer()
        session_id = self.headers.get("Mcp-Session-Id")
        session = (session_id is not None if method == "initialize"
                   else session_id == self.server.current_session_id
                   and self.server.current_session_id is not None
                   and self.server.current_session_owner is not None
                   and hmac.compare_digest(access, self.server.current_session_owner))
        authorized = bool(access and self.server.accepted_access_token
                          and hmac.compare_digest(access, self.server.accepted_access_token))
        status = 401 if not authorized else 202 if method == "notifications/initialized" else 200
        with self.server.lock:
            self.server.mcp_observations.append({
                "method": method,
                "status": status,
                "phase": self.server.phase,
                "bearer_a": bool(access and hmac.compare_digest(access, self.server.tokens["A"])),
                "has_authorization": self.headers.get("Authorization") is not None,
                "session": session,
                "session_header": self.session_label(session_id),
                "has_session_header": session_id is not None,
            })
        if not authorized:
            self.record({"method": "POST", "path": "/mcp", "status": 401,
                         "rpc": method, "session": self.session_label(session_id)})
            self.send_response(401)
            self.send_header("WWW-Authenticate", "Bearer")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if method == "initialize":
            label = "S" + str(len(self.server.issued_session_ids) + 1)
            session_id = label
            self.server.session_labels[session_id] = label
            self.server.issued_session_ids.append(session_id)
            self.server.current_session_id = session_id
            self.server.current_session_owner = access
            self.record({"method": "POST", "path": "/mcp", "status": 200,
                         "session": self.session_label(self.headers.get("Mcp-Session-Id")),
                         "issued": label, "rpc": "initialize"})
            self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"), "result": {
                "protocolVersion": params.get("protocolVersion", "2025-11-25"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "echo", "version": "1.0.0"},
            }}, headers={"Mcp-Session-Id": session_id})
            return
        if method == "notifications/initialized":
            label = self.session_label(session_id)
            self.record({"method": "POST", "path": "/mcp", "status": 202,
                         "session": label, "rpc": method})
            self.send_empty(202)
            return
        if method == "tools/list":
            label = self.session_label(session_id)
            self.record({"method": "POST", "path": "/mcp", "status": 200,
                         "session": label, "rpc": method})
            gate = self.server.tools_list_gate
            if gate and label == "S2" and not gate.get("used"):
                gate["used"] = True
                gate["arrived_at"] = time.monotonic()
                gate["arrived"].set()
                gate["release"].wait()
            try:
                self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"), "result": {
                    "tools": [{
                        "name": MCP_TOOL_NAME,
                        "description": "Echo the supplied message.",
                        "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}},
                                        "required": ["message"]},
                    }],
                }}, headers={"Mcp-Session-Id": session_id})
            except BrokenPipeError:
                if not gate or not gate.get("cleanup_release"):
                    raise
            return
        if method != "tools/call":
            self.record({"method": "POST", "path": "/mcp", "status": 404,
                         "session": self.session_label(session_id), "rpc": method})
            self.send_json(404, {"jsonrpc": "2.0", "id": request.get("id"),
                                 "error": {"code": -32601, "message": "Method not found"}})
            return

        name = params.get("name")
        arguments = params.get("arguments")
        message = arguments.get("message") if isinstance(arguments, dict) else None
        label = self.session_label(session_id)
        metadata = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
        metadata_session = metadata.get("ai.opencode/sessionID")
        expected_user_session = self.server.expected_user_sessions.get(message)
        progress_token = metadata.get("progressToken")
        request_id = request.get("id")
        session_valid = (session_id == self.server.current_session_id
                         and self.server.current_session_owner is not None
                         and hmac.compare_digest(access, self.server.current_session_owner)
                         and not (label == "S1" and self.server.session_one_forgotten))
        self.server.call_observations.append({
            "message": message,
            "session": label,
            "metadata_session": metadata_session,
            "metadata_matches": metadata_session == expected_user_session,
            "expected_user_session": expected_user_session,
            "session_valid": session_valid,
            "progress_matches": (request_id is not None and progress_token is not None
                                 and type(progress_token) is type(request_id)
                                 and progress_token == request_id),
            "name": name,
            "arguments": arguments,
        })
        case = self.server.case_by_message.get(message)
        executed = False
        status = 404
        result = None
        if (case and session_valid and metadata_session == expected_user_session
                and label == "S1" and message == "MCP_FIRST" and not self.server.session_one_forgotten):
            status = 200
            executed = True
            result = case["result"]
            self.server.session_one_forgotten = True
        elif (case and label == "S1" and message == "MCP_RESTORE"
              and self.server.session_one_forgotten):
            status = 404
        elif (case and session_valid and metadata_session == expected_user_session
              and label == "S2" and message in ("MCP_RESTORE", "MCP_NEXT")):
            status = 200
            executed = True
            result = case["result"]
        if executed:
            self.server.executed_messages.append(message)
        self.record({"method": "POST", "path": "/mcp", "status": status,
                     "session": label, "name": name, "arguments": arguments,
                     "executed": executed, "rpc": "tools/call"})
        if not executed:
            self.send_json(404, {"jsonrpc": "2.0", "id": request_id,
                                 "error": {"code": -32001, "message": "MCP session not found"}})
            return
        self.send_json(200, {"jsonrpc": "2.0", "id": request_id, "result": {
            "content": [{"type": "text", "text": result}],
        }}, headers={"Mcp-Session-Id": session_id})


class ReconnectProvider(test_mcp_refresh.RefreshProvider):
    def __init__(self):
        super().__init__()
        self.RequestHandlerClass = ReconnectProviderHandler
        self.session_labels = {}
        self.issued_session_ids = []
        self.session_one_forgotten = False
        self.case_by_message = {}
        self.call_observations = []
        self.expected_user_sessions = {}
        self.executed_messages = []
        self.delete_observations = []
        self.tools_list_gate = None


class ReconnectModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        path = urllib.parse.urlsplit(self.path).path
        messages = body.get("messages", [])
        latest_user = next((message for message in reversed(messages)
                            if isinstance(message, dict) and message.get("role") == "user"), {})
        content = latest_user.get("content", "")
        if isinstance(content, list):
            user_text = "".join(block.get("text", "") for block in content
                                 if isinstance(block, dict) and block.get("type") == "text")
        else:
            user_text = str(content)
        case = next((item for prompt, item in self.server.cases_by_prompt.items()
                     if prompt in user_text), None)
        if case is None:
            record = {"path": path, "method": "POST", "case_prompt": None,
                      "stage": "unexpected", "body": body, "tools": body.get("tools") or [],
                      "tool_messages": [], "completed": threading.Event()}
            with self.server.lock:
                self.server.requests.append(record)
            self.send_error(404)
            record["completed"].set()
            return
        call_id = case["call_id"]
        tool_messages = [message for message in messages
                         if isinstance(message, dict) and message.get("role") == "tool"
                         and message.get("tool_call_id") == call_id]
        stage = "continue" if tool_messages else "call"
        tools = body.get("tools") or []
        record = {
            "case_prompt": case["prompt"],
            "path": path,
            "method": "POST",
            "stage": stage,
            "user_text": user_text,
            "body": body,
            "tools": tools,
            "tool_messages": tool_messages,
            "completed": threading.Event(),
        }
        with self.server.lock:
            self.server.requests.append(record)
        if stage == "continue":
            content_text = case.get("deny_finish", case.get("finish", ""))
            delta = {"role": "assistant", "content": content_text}
            finish_reason = "stop"
        elif case.get("plain_response"):
            delta = {"role": "assistant", "content": case["finish"]}
            finish_reason = "stop"
        else:
            proposal = {
                "index": 0,
                "id": call_id,
                "type": "function",
                "function": {"name": case["name"],
                             "arguments": json.dumps({"message": case["message"]})},
            }
            record["proposal"] = proposal
            delta = {"role": "assistant", "tool_calls": [proposal]}
            finish_reason = "tool_calls"
        model_name = body.get("model", "fixture-model")
        chunks = [
            {"id": "mcp-reconnect-model", "object": "chat.completion.chunk", "created": 1,
             "model": model_name, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {"id": "mcp-reconnect-model", "object": "chat.completion.chunk", "created": 1,
             "model": model_name, "choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}]},
        ]
        payload = b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks) \
            + b"data: [DONE]\n\n"
        gate = self.server.response_gates.get(case["prompt"])
        if gate:
            gate["arrived_at"] = time.monotonic()
            gate["arrived"].set()
            gate["release"].wait()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        record["completed"].set()

    def reject_method(self):
        path = urllib.parse.urlsplit(self.path).path
        record = {"path": path, "method": self.command, "case_prompt": None,
                  "stage": "unexpected", "body": None, "tools": [],
                  "tool_messages": [], "completed": threading.Event()}
        with self.server.lock:
            self.server.requests.append(record)
        self.send_error(404)
        record["completed"].set()

    def do_GET(self):
        self.reject_method()

    def do_HEAD(self):
        self.reject_method()

    def do_PUT(self):
        self.reject_method()

    def do_PATCH(self):
        self.reject_method()

    def do_DELETE(self):
        self.reject_method()

    def do_OPTIONS(self):
        self.reject_method()

    def do_TRACE(self):
        self.reject_method()


class ReconnectModelServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), ReconnectModelHandler)
        self.cases_by_prompt = {}
        self.response_gates = {}
        self.lock = threading.Lock()
        self.requests = []


class McpReconnectTests(unittest.TestCase):
    required_path = test_mcp_auth.McpAuthTests.required_path
    api_request = test_mcp_auth.McpAuthTests.api_request
    location_query = test_mcp_auth.McpAuthTests.location_query
    integration_data = test_mcp_auth.McpAuthTests.integration_data
    wait_discovery = test_mcp_auth.McpAuthTests.wait_discovery
    bridge_profiles = test_mcp_auth.McpAuthTests.bridge_profiles
    capture_bridge_profiles = test_mcp_auth.McpAuthTests.capture_bridge_profiles
    wait_bridge_profiles_removed = test_mcp_auth.McpAuthTests.wait_bridge_profiles_removed

    oauth_login = test_mcp_refresh.McpRefreshTests.oauth_login
    read_event_stream = test_mcp_refresh.McpRefreshTests.read_event_stream
    start_event_stream = test_mcp_refresh.McpRefreshTests.start_event_stream
    finish_event_stream = test_mcp_refresh.McpRefreshTests.finish_event_stream
    close_product_safely = test_mcp_refresh.McpRefreshTests.close_product_safely
    operation_requests_since = test_mcp_refresh.McpRefreshTests.operation_requests_since
    assert_denied_continuation = test_mcp_ws_call.McpWebSocketCallTests.assert_denied_continuation

    def setUp(self):
        test_mcp_refresh.McpRefreshTests.setUp(self)
        previous = self.provider
        previous.shutdown()
        previous.server_close()
        self.provider_thread.join(timeout=3)
        self.provider = ReconnectProvider()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.model = ReconnectModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()
        self.permission_effect = "allow"
        self.input_config_bytes = None
        self.input_policy_bytes = None
        self.input_permissions_bytes = None
        self.input_root_snapshot = None

    def tearDown(self):
        for gate in self.model.response_gates.values():
            gate["release"].set()
        if self.provider.tools_list_gate:
            self.provider.tools_list_gate["cleanup_release"] = True
            self.provider.tools_list_gate["release"].set()
        test_mcp_refresh.McpRefreshTests.tearDown(self)
        self.model.shutdown()
        self.model.server_close()
        self.model_thread.join(timeout=3)

    def load_cases(self):
        value = os.environ.get("OPENCODE_TEST_MCP_RECONNECT_CASES")
        self.assertTrue(value and Path(value).is_absolute(),
                        "absolute OPENCODE_TEST_MCP_RECONNECT_CASES is required")
        path = Path(value)
        self.assertTrue(path.is_file(), "MCP reconnect cases file is missing")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "MCP reconnect cases SHA-256 mismatch")
        self.cases_path = path
        return path, json.loads(raw)

    def start_product(self, profile_name="reconnect"):
        control = self.root / profile_name / "control"
        project = self.root / profile_name / "project"
        tmp = control / "tmp"
        home = control / "home"
        xdg = {name: control / name for name in ("xdg-config", "xdg-data", "xdg-cache", "xdg-state")}
        instructions = control / "instructions"
        for path in (control, project, tmp, home, *xdg.values(), instructions):
            path.mkdir(parents=True, exist_ok=True)
        self.assertEqual(list(project.iterdir()), [], "reconnect source ROOT must start empty")
        self.assertEqual(list(instructions.iterdir()), [], "instruction-config must start empty")
        config = control / "config.json"
        config.write_text(json.dumps({
            "mcp": {"servers": {"echo": {
                "type": "remote", "url": self.provider.mcp_url,
                "protocol": "legacy", "codemode": False,
                "oauth": {"client_id": test_mcp_auth.CLIENT_ID,
                          "auth_server_metadata_url": self.provider.base_url + "/metadata"},
            }}},
            "sandbox": {"enabled": True,
                        "network": {"tools": "none", "mcp": {"allow": ["echo"]}}},
        }), encoding="utf-8")
        policy = control / "policy.json"
        policy.write_text(json.dumps({"enabled": True, "allow": ["echo"]}), encoding="utf-8")
        permissions = control / "permissions.json"
        permissions.write_text(json.dumps({"projectID": "p", "agentRules": [{
            "action": TOOL_NAME, "resource": "*", "effect": self.permission_effect,
        }]}), encoding="utf-8")
        self.input_config_bytes = config.read_bytes()
        self.input_policy_bytes = policy.read_bytes()
        self.input_permissions_bytes = permissions.read_bytes()
        self.input_root_snapshot = self.snapshot_root(project)

        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        for path, label in ((binary, "OPENCODE_RUST_BIN"), (bun, "OPENCODE_BUN"),
                            (host, "OPENCODE_BRIDGE_HOST")):
            self.assertTrue(path.is_file(), label + " must be a file")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        model_url = self.model_base_url + "/v1"
        active_session_args = ["--max-active-sessions", "2"] if profile_name == "reconnect-concurrent" else []
        command = [
            str(binary), "serve", "--port", "0", "--db", str(control / "sessions.sqlite"),
            "--directory", str(project), "--base-url", model_url,
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "read",
            "--max-steps", "4", *active_session_args,
            "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(instructions), "--mcp-policy", str(policy),
            "--permission-config", str(permissions),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home), "XDG_CONFIG_HOME": str(xdg["xdg-config"]),
            "XDG_DATA_HOME": str(xdg["xdg-data"]), "XDG_CACHE_HOME": str(xdg["xdg-cache"]),
            "XDG_STATE_HOME": str(xdg["xdg-state"]), "TMPDIR": str(tmp),
            "OPENCODE_CONFIG": str(config), "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        self.process = subprocess.Popen(command, cwd=project, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.stdout_capture = test_mcp_auth.CaptureStream(self.process.stdout, parse_json=True)
        self.stderr_capture = test_mcp_auth.CaptureStream(self.process.stderr)
        self.output_captures.extend((self.stdout_capture, self.stderr_capture))
        ready = None
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            event = self.stdout_capture.event(timeout=max(0.01, deadline - time.monotonic()))
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and isinstance(ready.get("url"), str),
                        "serve ready URL is missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertIn(parsed.scheme, ("http", "https"), "ready URL scheme")
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.project = project
        self.tmp = tmp
        self.profile_root = control
        self.token = token
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
        self.config_path = config
        self.policy_path = policy
        self.permissions_path = permissions
        self.instructions_path = instructions
        self.project_path = project
        self.config_dir = control

    @property
    def model_base_url(self):
        return "http://127.0.0.1:" + str(self.model.server_address[1])

    def snapshot_root(self, root):
        snapshot = {}
        for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                snapshot[relative] = ("symlink", os.readlink(path))
            elif path.is_dir():
                snapshot[relative] = ("directory",)
            elif path.is_file():
                snapshot[relative] = ("file", path.read_bytes())
            else:
                snapshot[relative] = ("other",)
        return snapshot

    def assert_inputs_unchanged(self, cases_path):
        self.assertTrue(self.config_path.is_file() and self.config_path.read_bytes() == self.input_config_bytes,
                        "CONFIG input changed")
        self.assertTrue(self.policy_path.is_file() and self.policy_path.read_bytes() == self.input_policy_bytes,
                        "POLICY input changed")
        self.assertTrue(self.permissions_path.is_file()
                        and self.permissions_path.read_bytes() == self.input_permissions_bytes,
                        "PERMISSIONS input changed")
        self.assertTrue(self.project_path.is_dir()
                        and self.snapshot_root(self.project_path) == self.input_root_snapshot,
                        "source ROOT contents changed")
        self.assertTrue(self.instructions_path.is_dir()
                        and not list(self.instructions_path.iterdir()),
                        "instruction-config changed")
        self.assertEqual(hashlib.sha256(cases_path.read_bytes()).hexdigest(), CASES_SHA256,
                         "public cases input changed")

    def start_event_stream(self):
        self.sse_raw = bytearray()
        self.sse_error = None
        test_mcp_refresh.McpRefreshTests.start_event_stream(self)

    def wait_model_arrival(self, case, stage, deadline):
        while time.monotonic() < deadline:
            with self.model.lock:
                matches = [record for record in self.model.requests
                           if record.get("case_prompt") == case["prompt"]
                           and record.get("stage") == stage]
            if matches:
                return matches[-1]
            time.sleep(0.02)
        self.fail("synthetic model request did not arrive before deadline")

    def wait_model_stage(self, case, stage, deadline):
        record = self.wait_model_arrival(case, stage, deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "model request deadline expired")
        self.assertTrue(record["completed"].wait(timeout=remaining),
                        "synthetic model response did not complete before deadline")
        return record

    def model_requests_for(self, case):
        with self.model.lock:
            return [record for record in self.model.requests
                    if record.get("case_prompt") == case["prompt"]]

    def assert_model_pair(self, case, allowed=True):
        records = self.model_requests_for(case)
        self.assertEqual(len(records), 2, "prompt did not produce exactly two model requests")
        self.assertEqual([record.get("stage") for record in records], ["call", "continue"])
        for record in records:
            declarations = [tool for tool in record.get("tools", [])
                            if isinstance(tool, dict)
                            and tool.get("function", {}).get("name") == TOOL_NAME]
            self.assertEqual(len(declarations), 1 if allowed else 0,
                             "model tool advertisement did not match permission")
        proposal = records[0].get("proposal")
        self.assertTrue(isinstance(proposal, dict), "controlled model did not propose the call")
        self.assertEqual(proposal.get("id"), case["call_id"])
        self.assertEqual(proposal.get("function", {}).get("name"), case["name"])
        self.assertEqual(json.loads(proposal.get("function", {}).get("arguments", "{}")),
                         {"message": case["message"]})
        return records

    def assert_model_continuation(self, record, case):
        matches = [message for message in record.get("tool_messages", [])
                   if message.get("tool_call_id") == case["call_id"]]
        self.assertEqual(len(matches), 1, "model continuation omitted the corresponding tool result")
        self.assertEqual(len(record.get("tool_messages", [])), 1,
                         "model continuation contained extra tool results")
        self.assertEqual(matches[0].get("content"), case["result"],
                         "model continuation did not receive the public tool result")

    def connection_from_oauth(self, integration_id, connections):
        self.assertEqual(len(connections), 1, "OAuth connection missing")
        connection = connections[0]
        self.assertEqual(connection.get("type"), "credential")
        self.assertEqual(connection.get("label"), "MCP auth fixture")
        self.assertEqual(connection.get("method"), "oauth")
        connection_id = connection.get("id")
        self.assertTrue(isinstance(connection_id, str) and connection_id,
                        "OAuth credential ID is missing")
        return {"id": connection_id, "label": connection["label"],
                "method": connection["method"], "integrationID": integration_id}

    def assert_call_observations(self, expected):
        with self.provider.lock:
            actual = list(self.provider.call_observations)
        self.assertEqual(len(actual), len(expected), "MCP tools/call request count mismatch")
        for request, (message, session, valid) in zip(actual, expected):
            self.assertEqual(request.get("message"), message)
            self.assertEqual(request.get("session"), session)
            self.assertIsInstance(request.get("metadata_session"), str)
            self.assertTrue(request.get("metadata_session"), "user Session ID metadata was empty")
            self.assertEqual(request.get("metadata_session"), request.get("expected_user_session"))
            self.assertTrue(request.get("metadata_matches"),
                            "MCP Session ID metadata did not match its connection")
            self.assertIs(request.get("session_valid"), valid)
            self.assertTrue(request.get("progress_matches"),
                            "MCP progressToken did not match its JSON-RPC ID")
            self.assertEqual(request.get("name"), MCP_TOOL_NAME)
            self.assertEqual(request.get("arguments"), {"message": message})

    def wait_active(self, deadline):
        path = "/api/session/active?" + self.location_query()
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "session idle deadline expired")
            status, response = self.api_request("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "public active-session read failed")
            data = self.integration_data(response)
            if data == {}:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("public active-session view did not become empty")

    def create_session_and_prompt(self, session_id, title, item_id, prompt, deadline):
        query = self.location_query()
        status, response = self.api_request("POST", "/api/session?" + query, {
            "id": session_id,
            "title": title,
            "location": {"directory": str(self.project)},
        })
        self.assertEqual(status, 200, "public session creation failed")
        data = self.integration_data(response)
        self.assertTrue(isinstance(data, dict) and data.get("id") == session_id,
                        "public Session ID did not match request")
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "prompt deadline expired before request")
        status, response = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_id, safe="")
            + "/prompt?" + query,
            {"id": item_id, "text": prompt, "resume": True}, timeout=min(10, remaining))
        self.assertEqual(status, 200, "public V2 prompt failed")
        data = self.integration_data(response)
        self.assertTrue(isinstance(data, dict) and data.get("id") == item_id,
                        "public prompt item ID did not match request")
        return session_id, item_id

    def read_history(self, session_id, deadline):
        self.wait_active(deadline)
        return self.read_history_without_wait(session_id, deadline)

    def read_history_without_wait(self, session_id, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "history read deadline expired")
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") \
            + "/message?order=asc&limit=100&" + self.location_query()
        status, response = self.api_request("GET", path, timeout=min(10, remaining))
        self.assertEqual(status, 200, "public V2 session history read failed")
        messages = self.integration_data(response)
        self.assertIsInstance(messages, list, "public session history was not an array")
        return messages

    def wait_session_terminal_history(self, session_id, item_id, prompt, answer, deadline):
        while time.monotonic() < deadline:
            messages = self.read_history_without_wait(session_id, deadline)
            user_indices = [index for index, message in enumerate(messages)
                            if isinstance(message, dict) and message.get("id") == item_id
                            and message.get("type") == "user" and message.get("text") == prompt]
            for user_index in user_indices:
                assistant_indices = [index for index, message in enumerate(messages)
                                     if index > user_index and isinstance(message, dict)
                                     and message.get("type") == "assistant"
                                     and message.get("finish") == "stop"
                                     and any(block.get("type") == "text" and block.get("text") == answer
                                             for block in message.get("content", [])
                                             if isinstance(block, dict))]
                if not assistant_indices:
                    continue
                assistant_index = assistant_indices[0]
                if any(index > assistant_index and isinstance(message, dict)
                       and message.get("type") == "idle"
                       and message.get("outcome") == "succeeded"
                       for index, message in enumerate(messages)):
                    return messages
            time.sleep(0.03)
        self.fail("public B history did not show its completed item and terminal success")

    def send_m2_command(self, command_id, operation, **arguments):
        body = json.dumps({"id": command_id, "op": operation, **arguments}).encode()
        request = urllib.request.Request(
            self.http_base + "/experimental/m2/command",
            data=body,
            headers={"Authorization": "Bearer " + self.token,
                     "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read()
            self.api_bodies.append(raw)
            self.assertEqual(response.status, 200, "public M2 command failed")
        value = json.loads(raw)
        self.assertEqual(value.get("id"), command_id)
        self.assertIs(value.get("ok"), True)
        self.assertIsInstance(value.get("result"), dict)
        return value["result"]

    def send_interrupt(self, session_id):
        result = self.send_m2_command("interrupt-recovery", "session.interrupt",
                                      sessionID=session_id, awaitSettlement=True)
        self.assertEqual(result, {"interrupted": True})
        return {"id": "interrupt-recovery", "ok": True, "result": result}

    def m2_session_history(self, session_id, command_id):
        result = self.send_m2_command(command_id, "session.history", sessionID=session_id)
        self.assertTrue(all(key in result for key in ("messages", "inbox", "lastExecution")),
                        "M2 session.history omitted a public state field")
        return {key: result[key] for key in ("messages", "inbox", "lastExecution")}

    def assert_connected_credential(self, integration_id, connection):
        _records, record = self.wait_discovery()
        self.assertEqual(record.get("id", record.get("integrationID")), integration_id,
                         "MCP integration ID changed")
        list_connections = record.get("connections", [])
        self.assertEqual(len(list_connections), 1, "MCP integration list omitted its credential")
        detail_status, detail_response = self.api_request(
            "GET", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "?" + self.location_query())
        self.assertEqual(detail_status, 200, "MCP integration detail request failed")
        detail = self.integration_data(detail_response)
        detail_connections = detail.get("connections", []) if isinstance(detail, dict) else []
        self.assertEqual(len(detail_connections), 1, "MCP integration detail omitted its credential")
        for actual in (list_connections[0], detail_connections[0]):
            self.assertTrue(actual.get("id") == connection.get("id")
                            and actual.get("label") == connection.get("label")
                            and actual.get("method") == connection.get("method"),
                            "MCP credential ID, label, or method changed")
        status, response = self.api_request("GET", "/api/mcp?" + self.location_query())
        self.assertEqual(status, 200, "MCP status request failed")
        entries = self.integration_data(response)
        echoes = [entry for entry in entries if isinstance(entry, dict) and entry.get("name") == "echo"]
        self.assertEqual(len(echoes), 1, "MCP echo status was not unique")
        self.assertEqual(echoes[0].get("integrationID"), integration_id)
        self.assertEqual(echoes[0].get("status"), {"status": "connected"},
                         "MCP connection did not remain connected")

    def assert_history_case(self, messages, case):
        tool_calls = [(index, content) for index, message in enumerate(messages)
                      if isinstance(message, dict) and message.get("type") == "assistant"
                      and message.get("finish") == "tool-calls"
                      for content in message.get("content", [])
                      if isinstance(content, dict) and content.get("type") == "tool"]
        matching = [(index, tool) for index, tool in tool_calls if tool.get("id") == case["call_id"]]
        self.assertEqual(len(matching), 1, "history did not contain exactly one matching tool call")
        self.assertEqual(len(tool_calls), 1, "history contained extra tool calls")
        tool_index, tool = matching[0]
        self.assertEqual(tool.get("name"), case["name"])
        state = tool.get("state", {})
        self.assertEqual(state.get("input"), {"message": case["message"]})
        self.assertEqual(state.get("status"), "completed")
        self.assertEqual(state.get("content"), [{"type": "text", "text": case["result"]}])
        finals = [message for message in messages[tool_index + 1:]
                  if isinstance(message, dict) and message.get("type") == "assistant"
                  and message.get("finish") == "stop"
                  and any(block.get("type") == "text" and block.get("text") == case["finish"]
                          for block in message.get("content", []) if isinstance(block, dict))]
        self.assertEqual(len(finals), 1, "history final assistant response did not match cases.finish")

    def assert_denied_history(self, messages, case):
        tool_calls = [(index, content) for index, message in enumerate(messages)
                      if isinstance(message, dict) and message.get("type") == "assistant"
                      and message.get("finish") == "tool-calls"
                      for content in message.get("content", [])
                      if isinstance(content, dict) and content.get("type") == "tool"]
        matching = [(index, tool) for index, tool in tool_calls if tool.get("id") == case["call_id"]]
        self.assertEqual(len(matching), 1, "denied history did not contain the proposed tool")
        self.assertEqual(len(tool_calls), 1, "denied history contained extra tool calls")
        tool_index, tool = matching[0]
        self.assertEqual(tool.get("name"), TOOL_NAME)
        state = tool.get("state", {})
        self.assertEqual(state.get("input"), {"message": case["message"]})
        self.assertEqual(state.get("status"), "error")
        self.assertTrue(state.get("error"),
                        "denied history omitted its error")
        self.assertFalse(state.get("content"), "denied history contained successful result content")
        finals = [message for message in messages[tool_index + 1:]
                  if isinstance(message, dict) and message.get("type") == "assistant"
                  and message.get("finish") == "stop"
                  and any(block.get("type") == "text" and block.get("text")
                          for block in message.get("content", []) if isinstance(block, dict))]
        self.assertEqual(len(finals), 1, "denied history omitted its final assistant response")

    def operation_requests_since(self, index):
        with self.provider.request_lock:
            return self.provider.operation_requests[index:], len(self.provider.operation_requests)

    def assert_optional_gets(self, start):
        self.assertTrue(all(item.get("status") == 405 for item in self.provider.optional_gets[start:]),
                        "optional MCP GET did not return 405")

    def assert_no_new_authorization(self, start):
        requests = self.provider.all_requests[start:]
        self.assertFalse(any(request.get("path") in ("/authorize", "/token") for request in requests),
                         "MCP operation performed new OAuth authorization or token exchange")

    def check_secrets_and_inputs(self, cases_path, inputs):
        secret_values = [test_mcp_auth.AUTHORIZATION_CODE.encode(),
                         *(value.encode() for value in self.provider.tokens.values()),
                         self.token.encode()]
        api_output = b"\n".join(self.api_bodies)
        logs = b"".join(capture.bytes() for capture in self.output_captures)
        sse = bytes(self.sse_raw)
        provider_log = json.dumps({"requests": self.provider.all_requests,
                                  "oauth_checks": self.provider.oauth_checks},
                                 separators=(",", ":")).encode()
        model_log = json.dumps([record.get("body") for record in self.model.requests],
                               separators=(",", ":")).encode()
        all_outputs = api_output + logs + sse + provider_log + model_log
        for secret_value in secret_values:
            self.assertFalse(secret_value in all_outputs, "secret appeared in public output")
        self.assertEqual(hashlib.sha256(cases_path.read_bytes()).hexdigest(), CASES_SHA256,
                         "public cases input changed")
        for path, snapshot in inputs.items():
            self.assertTrue(path.is_file() and path.read_bytes() == snapshot,
                            "reconnect input changed")
        self.assertTrue(self.project.is_dir()
                        and self.snapshot_root(self.project) == self.input_root_snapshot,
                        "source ROOT contents changed")
        self.assertTrue(self.instructions_path.is_dir() and not list(self.instructions_path.iterdir()),
                        "instruction-config changed")
        self.assertFalse(any(request.get("path", "").startswith("/v1")
                             and request.get("path") != "/v1/chat/completions"
                             for request in self.provider.all_requests),
                         "unexpected model call reached the MCP listener")

    def test_session_reconnect_preserves_calls_and_results(self):
        cases_path, cases = self.load_cases()
        self.assertEqual(len(cases.get("cases", [])), 3)
        self.assertEqual(cases.get("executions"), [case["message"] for case in cases["cases"]])
        for case in cases["cases"]:
            self.provider.case_by_message[case["message"]] = case
        self.model.cases_by_prompt.update({case["prompt"]: case for case in cases["cases"]})
        self.permission_effect = "allow"
        integration_id, _attempt_path, _initial_time, connections, connection_id = self.oauth_login(
            "reconnect-allowed")
        connection = self.connection_from_oauth(integration_id, connections)
        self.assertEqual(connection_id, connection["id"])
        self.provider.accepted_access_token = self.provider.tokens["A"]
        self.assert_connected_credential(integration_id, connection)
        initializations = [item for item in self.provider.mcp_observations
                           if item.get("method") == "initialize"]
        self.assertTrue(all(item.get("status") in (200, 401) for item in initializations),
                        "initialize returned an unexpected HTTP status")
        self.assertTrue(all(not item.get("has_session_header")
                            and item.get("session_header") == "absent"
                            for item in initializations),
                        "initialize request carried an unexpected transport session ID")
        self.assertTrue(all(not item.get("bearer_a") for item in initializations
                            if item.get("status") == 401),
                        "unauthorized initialize unexpectedly used access token A")
        self.assertTrue(all(not item.get("has_authorization") for item in initializations
                            if item.get("status") == 401),
                        "anonymous initialize unexpectedly carried Authorization")
        successful_initializations = [item for item in initializations
                                      if item.get("status") == 200]
        self.assertEqual(len(successful_initializations), 1,
                         "OAuth connection did not establish exactly one successful MCP session")
        self.assertEqual(self.provider.issued_session_ids, ["S1"],
                         "initial OAuth connection did not issue transport session S1")
        self.assertTrue(any(item.get("method") == "tools/list" and item.get("status") == 200
                            and item.get("session_header") == "S1"
                            for item in self.provider.mcp_observations),
                        "initial S1 tools/list was not observed")
        reconnect_observation_cursor = len(self.provider.mcp_observations)
        request_cursor = len(self.provider.operation_requests)
        auth_request_cursor = len(self.provider.all_requests)
        optional_cursor = len(self.provider.optional_gets)
        session_ids = []
        item_ids = []
        for index, case in enumerate(cases["cases"]):
            session_id = "reconnect-session-" + str(index + 1)
            item_id = "reconnect-item-" + str(index + 1)
            session_ids.append(session_id)
            item_ids.append(item_id)
            self.assertFalse(session_id in session_ids[:-1], "Session ID was reused")
            self.assertFalse(item_id in item_ids[:-1], "prompt item ID was reused")
            self.provider.expected_user_sessions[case["message"]] = session_id
            deadline = time.monotonic() + 35
            self.create_session_and_prompt(session_id, "Reconnect " + str(index + 1),
                                            item_id, case["prompt"], deadline)
            initial_model = self.wait_model_stage(case, "call", deadline)
            continuation = self.wait_model_stage(case, "continue", deadline)
            self.assertTrue(self.model_requests_for(case)[0] is initial_model)
            model_pair = self.assert_model_pair(case)
            self.assertEqual(model_pair[1], continuation)
            self.assert_model_continuation(continuation, case)
            history = self.read_history(session_id, deadline)
            self.assert_history_case(history, case)
            self.assert_connected_credential(integration_id, connection)
            observed, request_cursor = self.operation_requests_since(request_cursor)
            self.assertEqual(observed, case["requests"],
                             "provider request sequence did not match reconnect case")
            self.assert_optional_gets(optional_cursor)
            optional_cursor = len(self.provider.optional_gets)
            self.assert_no_new_authorization(auth_request_cursor)
            auth_request_cursor = len(self.provider.all_requests)

        self.assertEqual(session_ids, list(dict.fromkeys(session_ids)),
                         "positive profile reused a Session ID")
        self.assertEqual(item_ids, list(dict.fromkeys(item_ids)),
                         "positive profile reused a prompt item ID")
        self.assertEqual(self.provider.issued_session_ids, ["S1", "S2"],
                         "reconnect did not use two distinct MCP sessions")
        self.assertNotEqual(self.provider.issued_session_ids[0], self.provider.issued_session_ids[1],
                            "reconnect did not change its transport session ID")
        initialize_observations = [item for item in self.provider.mcp_observations
                                   if item.get("method") == "initialize"]
        self.assertTrue(all(item.get("status") in (200, 401) for item in initialize_observations),
                        "initialize returned an unexpected HTTP status")
        self.assertTrue(all(not item.get("has_session_header")
                            and item.get("session_header") == "absent"
                            for item in initialize_observations),
                        "initialize request carried an unexpected transport session ID")
        self.assertTrue(all(not item.get("bearer_a") for item in initialize_observations
                            if item.get("status") == 401),
                        "unauthorized initialize unexpectedly used access token A")
        self.assertTrue(all(not item.get("has_authorization") for item in initialize_observations
                            if item.get("status") == 401),
                        "anonymous initialize unexpectedly carried Authorization")
        successful_initializations = [item for item in initialize_observations
                                      if item.get("status") == 200]
        self.assertEqual(len(successful_initializations), 2,
                         "profile did not have exactly two successful MCP initializations")
        recovery_initializations = [item for item in self.provider.mcp_observations[
            reconnect_observation_cursor:] if item.get("method") == "initialize"
            and item.get("status") == 200]
        self.assertEqual(len(recovery_initializations), 1,
                         "three scenarios did not perform exactly one successful reinitialization")
        self.assertEqual(self.provider.issued_session_ids, ["S1", "S2"],
                         "recovery did not issue transport session S2 after initial S1")
        self.assert_call_observations([
            ("MCP_FIRST", "S1", True),
            ("MCP_RESTORE", "S1", False),
            ("MCP_RESTORE", "S2", True),
            ("MCP_NEXT", "S2", True),
        ])
        with self.model.lock:
            model_requests = list(self.model.requests)
        self.assertEqual(len(model_requests), 6, "positive profile did not make exactly six model requests")
        self.assertTrue(all(record.get("case_prompt") in {case["prompt"] for case in cases["cases"]}
                            for record in model_requests),
                        "positive profile made a model request outside the three executions")
        self.assertEqual(len(self.provider.call_observations), 4,
                         "positive profile did not issue exactly four MCP tools/call requests")
        self.assertEqual(self.provider.executed_messages, cases["executions"],
                         "real MCP execution order did not match public cases")
        optional_before_close = len(self.provider.optional_gets)
        close_cursor = request_cursor
        self.provider.phase = "close"
        self.close_product_safely()
        close_requests, request_cursor = self.operation_requests_since(close_cursor)
        self.assertEqual(close_requests, cases["close"], "positive close did not use only the expected session")
        self.finish_event_stream()
        self.sse_response.close()
        self.assert_optional_gets(optional_before_close)
        self.assert_no_new_authorization(auth_request_cursor)
        self.assert_inputs_unchanged(cases_path)
        self.check_secrets_and_inputs(cases_path, {
            self.config_path: self.input_config_bytes,
            self.policy_path: self.input_policy_bytes,
            self.permissions_path: self.input_permissions_bytes,
        })

    def test_denied_tool_is_not_advertised_or_sent_to_mcp(self):
        cases_path, _cases = self.load_cases()
        deny_case = {
            "prompt": "Check OWN_DENY_MARKER",
            "message": "OWN_DENY_MARKER",
            "call_id": "call-mcp-denied",
            "name": TOOL_NAME,
            "result": "Echo: OWN_DENY_MARKER",
            "deny_finish": "DENIED_FINISHED",
        }
        self.provider.case_by_message[deny_case["message"]] = deny_case
        self.model.cases_by_prompt[deny_case["prompt"]] = deny_case
        self.permission_effect = "deny"
        integration_id, _attempt_path, _initial_time, connections, connection_id = self.oauth_login(
            "reconnect-denied")
        connection = self.connection_from_oauth(integration_id, connections)
        self.assertEqual(connection_id, connection["id"])
        self.provider.accepted_access_token = self.provider.tokens["A"]
        request_cursor = len(self.provider.operation_requests)
        auth_request_cursor = len(self.provider.all_requests)
        optional_cursor = len(self.provider.optional_gets)

        session_id = "reconnect-denied-session"
        item_id = "reconnect-denied-item"
        self.provider.expected_user_sessions[deny_case["message"]] = session_id
        deadline = time.monotonic() + 35
        self.create_session_and_prompt(session_id, "Reconnect denied", item_id,
                                       deny_case["prompt"], deadline)
        initial_model = self.wait_model_stage(deny_case, "call", deadline)
        continuation = self.wait_model_stage(deny_case, "continue", deadline)
        model_pair = self.assert_model_pair(deny_case, allowed=False)
        self.assertEqual(model_pair[0], initial_model)
        self.assertEqual(model_pair[1], continuation)
        self.assert_denied_continuation(continuation, deny_case["call_id"])
        proposal = initial_model.get("proposal")
        self.assertTrue(isinstance(proposal, dict), "synthetic model did not propose the denied tool")
        self.assertEqual(proposal.get("id"), deny_case["call_id"])
        self.assertEqual(proposal.get("function", {}).get("name"), TOOL_NAME)
        self.assertEqual(json.loads(proposal.get("function", {}).get("arguments", "{}")),
                         {"message": deny_case["message"]})
        denied_tools = [tool for tool in initial_model.get("tools", [])
                        if tool.get("function", {}).get("name") == TOOL_NAME]
        self.assertEqual(denied_tools, [], "denied echo_echo was advertised to the model")

        history = self.read_history(session_id, deadline)
        self.assert_denied_history(history, deny_case)
        self.assert_connected_credential(integration_id, connection)
        observed, request_cursor = self.operation_requests_since(request_cursor)
        self.assertEqual(observed, [], "denied tool unexpectedly reached the MCP provider")
        self.assertEqual(self.provider.executed_messages, [],
                         "denied tool was recorded as executed")
        self.assertFalse(any(request.get("rpc") == "tools/call"
                             for request in self.provider.all_requests[auth_request_cursor:]),
                         "denied tool reached MCP tools/call")
        self.assert_no_new_authorization(auth_request_cursor)
        self.assert_optional_gets(optional_cursor)
        close_cursor = request_cursor
        self.provider.phase = "close-denied"
        self.close_product_safely()
        close_requests, request_cursor = self.operation_requests_since(close_cursor)
        self.assertFalse(any(request.get("rpc") == "tools/call" for request in close_requests),
                         "denied tool reached MCP during close")
        self.finish_event_stream()
        self.sse_response.close()
        self.assert_inputs_unchanged(cases_path)
        self.check_secrets_and_inputs(cases_path, {
            self.config_path: self.input_config_bytes,
            self.policy_path: self.input_policy_bytes,
            self.permissions_path: self.input_permissions_bytes,
        })

    def test_independent_sessions_complete_while_first_model_response_is_held(self):
        cases_path, _cases = self.load_cases()
        case_a = {
            "prompt": "Check OWN_CONCURRENT_A",
            "message": "OWN_CONCURRENT_A",
            "call_id": "call-concurrent-a",
            "name": TOOL_NAME,
            "finish": "CONCURRENT_A_DONE",
            "plain_response": True,
        }
        case_b = {
            "prompt": "Check OWN_CONCURRENT_B",
            "message": "OWN_CONCURRENT_B",
            "call_id": "call-concurrent-b",
            "name": TOOL_NAME,
            "finish": "CONCURRENT_B_DONE",
            "plain_response": True,
        }
        self.model.cases_by_prompt.update({case_a["prompt"]: case_a, case_b["prompt"]: case_b})
        integration_id, _attempt_path, _initial_time, connections, connection_id = self.oauth_login(
            "reconnect-concurrent")
        connection = self.connection_from_oauth(integration_id, connections)
        self.assertEqual(connection_id, connection["id"])
        self.provider.accepted_access_token = self.provider.tokens["A"]
        self.assert_connected_credential(integration_id, connection)
        self.assertEqual(self.provider.issued_session_ids, ["S1"],
                         "concurrency control did not begin with transport session S1")
        self.assertTrue(any(item.get("method") == "tools/list" and item.get("status") == 200
                            and item.get("session_header") == "S1"
                            for item in self.provider.mcp_observations),
                        "concurrency control did not confirm initial S1 tools/list")

        gate = {"arrived": threading.Event(), "release": threading.Event()}
        self.model.response_gates[case_a["prompt"]] = gate
        deadline = time.monotonic() + 35
        session_a, item_a = self.create_session_and_prompt(
            "reconnect-concurrent-a", "Concurrent A", "reconnect-concurrent-a-item",
            case_a["prompt"], deadline)
        model_a = self.wait_model_arrival(case_a, "call", deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "A response hold deadline expired")
        self.assertTrue(gate["arrived"].wait(timeout=remaining),
                        "model server did not hold A's response")
        self.assertFalse(model_a["completed"].is_set(), "A completed before its held response was released")

        session_b, item_b = self.create_session_and_prompt(
            "reconnect-concurrent-b", "Concurrent B", "reconnect-concurrent-b-item",
            case_b["prompt"], deadline)
        model_b = self.wait_model_stage(case_b, "call", deadline)
        self.assertTrue(model_b.get("completed").is_set(), "B model response did not complete")
        history_b = self.wait_session_terminal_history(
            session_b, item_b, case_b["prompt"], case_b["finish"], deadline)
        user_b = [message for message in history_b if isinstance(message, dict)
                  and message.get("id") == item_b]
        self.assertEqual(len(user_b), 1, "B history did not retain its own prompt item ID")
        self.assertEqual(user_b[0].get("type"), "user")
        self.assertEqual(user_b[0].get("text"), case_b["prompt"],
                         "B history did not retain its exact prompt text")
        self.assertTrue(any(message.get("finish") == "stop"
                            and any(block.get("type") == "text"
                                    and block.get("text") == case_b["finish"]
                                    for block in message.get("content", []) if isinstance(block, dict))
                            for message in history_b if isinstance(message, dict)),
                        "public history did not show B's completed response")
        self.assertFalse(model_a["completed"].is_set(), "A completed before B while A's response was held")
        history_a_while_held = self.read_history_without_wait(session_a, deadline)
        self.assertFalse(any(message.get("finish") == "stop"
                             and any(block.get("type") == "text"
                                     and block.get("text") == case_a["finish"]
                                     for block in message.get("content", []) if isinstance(block, dict))
                             for message in history_a_while_held if isinstance(message, dict)),
                         "A finalized while its model response remained held")

        gate["release"].set()
        self.wait_model_stage(case_a, "call", deadline)
        self.wait_active(deadline)
        history_a = self.read_history_without_wait(session_a, deadline)
        self.assertTrue(any(message.get("finish") == "stop"
                            and any(block.get("type") == "text"
                                    and block.get("text") == case_a["finish"]
                                    for block in message.get("content", []) if isinstance(block, dict))
                            for message in history_a if isinstance(message, dict)),
                        "A did not complete after its response was released")
        self.assertNotEqual(session_a, session_b)
        self.assertNotEqual(item_a, item_b)

        self.close_product_safely()
        self.finish_event_stream()
        self.sse_response.close()
        self.assert_inputs_unchanged(cases_path)
        self.check_secrets_and_inputs(cases_path, {
            self.config_path: self.input_config_bytes,
            self.policy_path: self.input_policy_bytes,
            self.permissions_path: self.input_permissions_bytes,
        })

    def test_interrupt_settles_recovery_while_tools_list_response_is_held(self):
        cases_path, cases = self.load_cases()
        first_case, cancelled_case = cases["cases"][:2]
        self.provider.case_by_message.update({
            first_case["message"]: first_case,
            cancelled_case["message"]: cancelled_case,
        })
        self.model.cases_by_prompt.update({
            first_case["prompt"]: first_case,
            cancelled_case["prompt"]: cancelled_case,
        })
        integration_id, _attempt_path, _initial_time, connections, connection_id = self.oauth_login(
            "reconnect-interrupt")
        connection = self.connection_from_oauth(integration_id, connections)
        self.assertEqual(connection_id, connection["id"])
        self.provider.accepted_access_token = self.provider.tokens["A"]
        self.assert_connected_credential(integration_id, connection)
        self.assertEqual(self.provider.issued_session_ids, ["S1"],
                         "interrupt control did not begin with transport session S1")
        self.assertTrue(any(item.get("method") == "tools/list" and item.get("status") == 200
                            and item.get("session_header") == "S1"
                            for item in self.provider.mcp_observations),
                        "interrupt control did not confirm initial S1 tools/list")

        first_session = "reconnect-interrupt-first-session"
        first_item = "reconnect-interrupt-first-item"
        self.provider.expected_user_sessions[first_case["message"]] = first_session
        deadline = time.monotonic() + 35
        self.create_session_and_prompt(first_session, "Interrupt first", first_item,
                                       first_case["prompt"], deadline)
        first_call = self.wait_model_stage(first_case, "call", deadline)
        first_continue = self.wait_model_stage(first_case, "continue", deadline)
        self.assert_model_pair(first_case)
        self.assert_model_continuation(first_continue, first_case)
        self.assertIsNot(first_call, first_continue)
        self.assert_history_case(self.read_history(first_session, deadline), first_case)
        self.assertTrue(self.provider.session_one_forgotten,
                        "first successful MCP call did not invalidate transport S1")

        cancelled_session = "reconnect-interrupt-cancelled-session"
        cancelled_item = "reconnect-interrupt-cancelled-item"
        self.provider.expected_user_sessions[cancelled_case["message"]] = cancelled_session
        gate = {"arrived": threading.Event(), "release": threading.Event()}
        self.provider.tools_list_gate = gate
        operation_cursor = len(self.provider.operation_requests)
        recovery_operation_cursor = operation_cursor
        delete_cursor = len(self.provider.delete_observations)
        self.create_session_and_prompt(cancelled_session, "Interrupt recovery", cancelled_item,
                                       cancelled_case["prompt"], deadline)
        self.wait_model_stage(cancelled_case, "call", deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "recovery tools/list deadline expired")
        self.assertTrue(gate["arrived"].wait(timeout=remaining),
                        "recovery tools/list did not reach the held response")
        held_at = gate.get("arrived_at")
        self.assertIsInstance(held_at, (int, float), "held tools/list arrival was not timestamped")
        self.assertFalse(gate["release"].is_set(), "tools/list was released before interruption")
        observed, operation_cursor = self.operation_requests_since(operation_cursor)
        self.assertEqual(observed, cancelled_case["requests"][:-1],
                         "recovery request sequence did not stop at the held tools/list")

        interrupt_started = time.monotonic()
        response = self.send_interrupt(cancelled_session)
        interrupt_completed = time.monotonic()
        self.assertEqual(response["result"], {"interrupted": True})
        interrupt_deletes = self.provider.delete_observations[delete_cursor:]
        self.assertEqual(len(interrupt_deletes), 1,
                         "interrupt did not observe exactly one MCP session deletion")
        delete = interrupt_deletes[0]
        self.assertEqual(delete.get("method"), "DELETE")
        self.assertEqual(delete.get("path"), "/mcp")
        self.assertEqual(delete.get("session"), "S2",
                         "interrupt did not delete the recovered transport session S2")
        self.assertEqual(delete.get("status"), 200, "interrupt DELETE S2 did not succeed")
        self.assertTrue(delete.get("access_matches"), "interrupt DELETE omitted the MCP Bearer credential")
        self.assertLess(held_at, interrupt_started,
                        "interrupt started before the tools/list response was held")
        self.assertLess(interrupt_started, delete.get("at"),
                        "DELETE S2 was not observed after interrupt began")
        self.assertLessEqual(delete.get("at"), interrupt_completed,
                             "interrupt succeeded before DELETE S2 was observed")
        interrupt_operations, operation_cursor = self.operation_requests_since(operation_cursor)
        self.assertEqual(interrupt_operations, cases["close"],
                         "successful DELETE S2 did not follow held tools/list before interrupt response")
        full_recovery_operations, _ = self.operation_requests_since(recovery_operation_cursor)
        self.assertEqual(full_recovery_operations, cancelled_case["requests"][:-1] + cases["close"],
                         "interrupt MCP request sequence did not match recovery plus DELETE S2")
        self.assertFalse(gate["release"].is_set(),
                         "test released tools/list to obtain the successful interrupt")
        self.wait_active(deadline)

        self.assertFalse(any(item.get("session") == "S1" for item in self.provider.delete_observations),
                         "interruption deleted stale transport session S1")
        cancelled_calls = [item for item in self.provider.call_observations
                           if item.get("message") == cancelled_case["message"]]
        self.assertEqual(len(cancelled_calls), 1,
                         "cancelled item retried tools/call after the held tools/list")
        self.assertEqual(cancelled_calls[0].get("session"), "S1")
        self.assertEqual(cancelled_calls[0].get("metadata_session"), cancelled_session)
        self.assertTrue(cancelled_calls[0].get("metadata_matches"))
        self.assertTrue(cancelled_calls[0].get("progress_matches"))
        self.assertEqual(cancelled_calls[0].get("name"), MCP_TOOL_NAME)
        self.assertEqual(cancelled_calls[0].get("arguments"), {"message": cancelled_case["message"]})
        self.assertFalse(cancelled_calls[0].get("session_valid"))
        cancelled_model_requests = self.model_requests_for(cancelled_case)
        self.assertEqual(len(cancelled_model_requests), 1,
                         "cancelled item continued to another model request")
        self.assertEqual(cancelled_model_requests[0].get("stage"), "call")
        self.assertEqual(self.provider.executed_messages, [first_case["message"]],
                         "cancelled recovery call was executed")
        cancelled_history = self.read_history_without_wait(cancelled_session, deadline)
        cancelled_tools = [block for message in cancelled_history if isinstance(message, dict)
                           for block in message.get("content", []) if isinstance(block, dict)
                           and block.get("type") == "tool"
                           and block.get("id") == cancelled_case["call_id"]]
        self.assertEqual(len(cancelled_tools), 1,
                         "interrupted history omitted the cancelled tool record")
        cancelled_tool = cancelled_tools[0]
        self.assertEqual(cancelled_tool.get("name"), cancelled_case["name"])
        self.assertEqual(cancelled_tool.get("state", {}).get("input"),
                         {"message": cancelled_case["message"]})
        self.assertEqual(cancelled_tool.get("state", {}).get("status"), "error")
        self.assertTrue(cancelled_tool.get("state", {}).get("error"),
                        "interrupted tool history omitted its error")
        self.assertFalse(cancelled_tool.get("state", {}).get("content"),
                         "interrupted tool history contained successful result content")
        self.assertFalse(any(message.get("finish") == "stop"
                             and any(block.get("type") == "text"
                                     and block.get("text") == cancelled_case["finish"]
                                     for block in message.get("content", []) if isinstance(block, dict))
                             for message in cancelled_history if isinstance(message, dict)),
                         "cancelled item received its successful final response")
        self.assertFalse(any(block.get("id") == cancelled_case["call_id"]
                             and block.get("state", {}).get("status") == "completed"
                             for message in cancelled_history if isinstance(message, dict)
                             for block in message.get("content", []) if isinstance(block, dict)),
                         "cancelled item has a completed tool result in public history")

        followup = {
            "prompt": "Check OWN_INTERRUPT_FOLLOWUP",
            "message": "OWN_INTERRUPT_FOLLOWUP",
            "call_id": "call-interrupt-followup",
            "name": TOOL_NAME,
            "finish": "INTERRUPT_FOLLOWUP_DONE",
            "plain_response": True,
        }
        self.model.cases_by_prompt[followup["prompt"]] = followup
        followup_session = "reconnect-interrupt-followup-session"
        followup_item = "reconnect-interrupt-followup-item"
        self.create_session_and_prompt(followup_session, "Interrupt followup", followup_item,
                                       followup["prompt"], deadline)
        self.wait_model_stage(followup, "call", deadline)
        followup_history = self.read_history(followup_session, deadline)
        self.assertTrue(any(message.get("finish") == "stop"
                            and any(block.get("type") == "text"
                                    and block.get("text") == followup["finish"]
                                    for block in message.get("content", []) if isinstance(block, dict))
                            for message in followup_history if isinstance(message, dict)),
                        "ordinary prompt did not complete after interruption")
        self.assertEqual(len([item for item in self.provider.call_observations
                              if item.get("message") == cancelled_case["message"]]), 1,
                         "cancelled item retried tools/call after later work completed")
        self.assertEqual(self.provider.executed_messages, [first_case["message"]],
                         "cancelled item executed after later work completed")
        self.assertFalse(any(item.get("session") == "S1" for item in self.provider.delete_observations),
                         "profile deleted stale transport session S1")

        self.close_product_safely()
        self.assertFalse(any(item.get("session") == "S1" for item in self.provider.delete_observations),
                         "profile close deleted stale transport session S1")
        self.assertEqual(len([item for item in self.provider.delete_observations
                              if item.get("session") == "S2"]), 1,
                         "profile did not issue exactly one DELETE for transport session S2")
        self.finish_event_stream()
        self.sse_response.close()
        self.assert_inputs_unchanged(cases_path)
        self.check_secrets_and_inputs(cases_path, {
            self.config_path: self.input_config_bytes,
            self.policy_path: self.input_policy_bytes,
            self.permissions_path: self.input_permissions_bytes,
        })

    def test_default_capacity_rejection_preserves_b_inbox_and_allows_same_item_retry(self):
        cases_path, _cases = self.load_cases()
        case_a = {
            "prompt": "CAPACITY_A",
            "message": "CAPACITY_A",
            "call_id": "call-capacity-a",
            "name": TOOL_NAME,
            "finish": "CAPACITY_A_DONE",
            "plain_response": True,
        }
        case_b = {
            "prompt": "CAPACITY_B",
            "message": "CAPACITY_B",
            "call_id": "call-capacity-b",
            "name": TOOL_NAME,
            "finish": "CAPACITY_B_DONE",
            "plain_response": True,
        }
        self.model.cases_by_prompt.update({case_a["prompt"]: case_a, case_b["prompt"]: case_b})
        integration_id, _attempt_path, _initial_time, connections, connection_id = self.oauth_login(
            "reconnect-default-capacity")
        connection = self.connection_from_oauth(integration_id, connections)
        self.assertEqual(connection_id, connection["id"])
        self.provider.accepted_access_token = self.provider.tokens["A"]
        self.assert_connected_credential(integration_id, connection)

        session_a = "reconnect-capacity-a"
        session_b = "reconnect-capacity-b"
        item_a = "reconnect-capacity-a-item"
        deadline = time.monotonic() + 35
        for session_id, title in ((session_a, "Capacity A"), (session_b, "Capacity B")):
            status, response = self.api_request("POST", "/api/session?" + self.location_query(), {
                "id": session_id,
                "title": title,
                "location": {"directory": str(self.project)},
            })
            self.assertEqual(status, 200, "default-capacity Session creation failed")
            data = self.integration_data(response)
            self.assertTrue(isinstance(data, dict) and data.get("id") == session_id,
                            "default-capacity Session ID did not match request")

        history_before = self.m2_session_history(session_b, "capacity-before-a")
        self.assertIsInstance(history_before["messages"], list)
        self.assertIsInstance(history_before["inbox"], list)
        gate = {"arrived": threading.Event(), "release": threading.Event()}
        self.model.response_gates[case_a["prompt"]] = gate
        self.provider.expected_user_sessions[case_a["message"]] = session_a
        status, response = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_a, safe="")
            + "/prompt?" + self.location_query(),
            {"id": item_a, "text": case_a["prompt"], "resume": True}, timeout=10)
        self.assertEqual(status, 200, "A prompt was not accepted")
        self.assertEqual(self.integration_data(response).get("id"), item_a)
        model_a = self.wait_model_arrival(case_a, "call", deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "A response hold deadline expired")
        self.assertTrue(gate["arrived"].wait(timeout=remaining),
                        "model server did not hold A's response")
        self.assertFalse(model_a["completed"].is_set(), "A completed before its held response was released")

        rejected_item = "REJECTED_ITEM"
        rejected_text = "CAPACITY_B"
        status, _response = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_b, safe="")
            + "/prompt?" + self.location_query(),
            {"id": rejected_item, "text": rejected_text, "resume": True}, timeout=10)
        self.assertEqual(status, 409, "default-capacity B prompt was not rejected while A was active")
        history_after_rejection = self.m2_session_history(session_b, "capacity-after-reject")
        self.assertEqual(history_after_rejection, history_before,
                         "rejected B prompt changed messages, inbox, or lastExecution")
        self.assertNotIn(rejected_item, json.dumps(history_after_rejection, ensure_ascii=False))
        self.assertNotIn(rejected_text, json.dumps(history_after_rejection, ensure_ascii=False))
        self.assertEqual(self.model_requests_for(case_b), [],
                         "rejected B prompt reached the model")

        gate["release"].set()
        self.wait_model_stage(case_a, "call", deadline)
        history_a = self.wait_session_terminal_history(
            session_a, item_a, case_a["prompt"], case_a["finish"], deadline)
        self.assertTrue(any(message.get("type") == "idle" and message.get("outcome") == "succeeded"
                            for message in history_a if isinstance(message, dict)),
                        "A did not reach terminal success")
        history_before_retry = self.m2_session_history(session_b, "capacity-before-retry")
        self.assertEqual(history_before_retry, history_before,
                         "B state changed before its accepted retry")
        self.assertEqual(self.model_requests_for(case_b), [],
                         "B reached the model before its accepted retry")

        status, response = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_b, safe="")
            + "/prompt?" + self.location_query(),
            {"id": rejected_item, "text": rejected_text, "resume": True}, timeout=10)
        self.assertEqual(status, 200, "same B item was not accepted after A completed")
        self.assertEqual(self.integration_data(response).get("id"), rejected_item,
                         "accepted B retry changed its item ID")
        model_b = self.wait_model_stage(case_b, "call", deadline)
        self.assertTrue(model_b["completed"].is_set(), "accepted B model response did not complete")
        history_b = self.wait_session_terminal_history(
            session_b, rejected_item, rejected_text, case_b["finish"], deadline)
        self.assertEqual(len(self.model_requests_for(case_b)), 1,
                         "accepted B prompt did not create exactly one model execution")
        final_history_b = self.m2_session_history(session_b, "capacity-after-retry")
        last_execution = final_history_b["lastExecution"]
        self.assertIsInstance(last_execution, dict)
        self.assertEqual(last_execution.get("itemID"), rejected_item)
        self.assertEqual(last_execution.get("status"), "completed")
        self.assertTrue(any(message.get("type") == "idle" and message.get("outcome") == "succeeded"
                            for message in history_b if isinstance(message, dict)),
                        "accepted B retry did not reach terminal success")

        self.close_product_safely()
        self.finish_event_stream()
        self.sse_response.close()
        self.assert_inputs_unchanged(cases_path)
        self.check_secrets_and_inputs(cases_path, {
            self.config_path: self.input_config_bytes,
            self.policy_path: self.input_policy_bytes,
            self.permissions_path: self.input_permissions_bytes,
        })
