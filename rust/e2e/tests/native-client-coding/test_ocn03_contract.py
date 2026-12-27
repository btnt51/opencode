"""Black-box contract checks for OCN-03 native client coding mode."""

import base64
import hashlib
import json
import os
import queue
import secrets
import select
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BIN_KEYS = ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST", "OPENCODE_NATIVE_BIN")
READY_LIMIT = 90
REQUEST_LIMIT = 15
CLOSE_LIMIT = 10
TOKEN = "".join(secrets.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(40))


def required_env():
    result = {}
    for key in BIN_KEYS:
        value = os.environ.get(key)
        if not value or not os.path.isabs(value):
            raise unittest.SkipTest(f"{key} must be an absolute path")
        result[key] = value
    return result


def tool_call(name, arguments, call_id):
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


class FixtureProvider:
    def __init__(self, scripts):
        self.scripts = queue.Queue()
        for item in scripts:
            self.scripts.put(item)
        self.requests = []
        self.errors = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(size))
                owner.requests.append(payload)
                try:
                    response = owner.scripts.get(timeout=REQUEST_LIMIT)
                except queue.Empty:
                    owner.errors.append("provider response script exhausted")
                    self.send_error(500)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                for call in response.get("tool_calls", []):
                    delta = {"tool_calls": [{"index": 0, **call}]}
                    chunk = {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
                    self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
                    self.wfile.flush()
                if response.get("content") is not None:
                    chunk = {"choices": [{"index": 0, "delta": {"content": response["content"]}, "finish_reason": None}]}
                    self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
                    self.wfile.flush()
                finish = {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if response.get("tool_calls") else "stop"}]}
                self.wfile.write(("data: " + json.dumps(finish) + "\n\n").encode())
                self.wfile.flush()
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.server.server_port}/v1"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class HTTPMCPFixture:
    def __init__(self):
        self.journal = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def respond(self, status, payload=None):
                raw = b"" if payload is None else json.dumps(payload).encode()
                self.send_response(status)
                if payload is not None:
                    self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Mcp-Session-Id", "ocn3-owned")
                self.end_headers()
                if raw:
                    self.wfile.write(raw)
                    self.wfile.flush()

            def do_POST(self):
                if self.path != "/mcp":
                    self.respond(404)
                    return
                request = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                method = request.get("method")
                params = request.get("params", {})
                owner.journal.append({"method": method, "params": params})
                if method == "notifications/initialized":
                    self.respond(202)
                    return
                if method == "initialize":
                    result = {"protocolVersion": params.get("protocolVersion"), "capabilities": {"tools": {"listChanged": False}}, "serverInfo": {"name": "echo", "version": "1"}, "instructions": "OCN3_MCP_INSTRUCTION_MARKER"}
                elif method == "tools/list":
                    result = {"tools": [{"name": "echo", "description": "Echo the supplied message", "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]}}]}
                elif method == "tools/call":
                    result = {"content": [{"type": "text", "text": "Echo: " + str(params.get("arguments", {}).get("message", ""))}], "isError": False}
                else:
                    result = {}
                self.respond(200, {"jsonrpc": "2.0", "id": request.get("id"), "result": result})

            def do_DELETE(self):
                self.respond(200)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_port}/mcp"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class NativeServer:
    def __init__(self, scripts, extra_args=(), snapshots=True, permission_payload=None, compatibility="coding", tool_policy="coding", mcp_fixture=False, file_mode=None, process_umask=None):
        paths = required_env()
        self.temp = tempfile.TemporaryDirectory(prefix="ocn03-")
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.empty = self.root / "empty"
        self.empty.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.config = self.root / "config"
        self.config.mkdir()
        self.data = self.root / "data"
        self.data.mkdir()
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.value = self.project / "value.txt"
        self.value.write_bytes(b"old\n")
        if file_mode is not None:
            self.value.chmod(file_mode)
        self.external = self.project / "external.txt"
        self.external.write_bytes(b"baseline\n")
        if file_mode is not None:
            self.external.chmod(file_mode)
        self.git("init")
        self.git("config", "user.name", "OCN Contract")
        self.git("config", "user.email", "ocn-contract@example.invalid")
        self.git("add", "value.txt", "external.txt")
        self.git("commit", "-m", "initial")
        for item in scripts:
            for call in item.get("tool_calls", []):
                arguments = call["function"].get("arguments", "")
                call["function"]["arguments"] = arguments.replace("PROJECT", str(self.project))
        self.env = os.environ.copy()
        self.env.update(paths)
        self.env.update({
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.config),
            "XDG_DATA_HOME": str(self.data),
            "XDG_CACHE_HOME": str(self.cache),
            "OPENCODE_DISABLE_FREE_MODELS": "1",
            "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
        })
        self.permission_file = self.root / "permissions.json"
        self.set_permissions(permission_payload or {"projectID": "ocn3-flow", "agentRules": [{"action": "*", "resource": "*", "effect": "allow"}]})
        self.control = self.root / "control"
        self.control.mkdir()
        self.mcp_provider = HTTPMCPFixture() if mcp_fixture else None
        mcp_args = []
        try:
            if mcp_fixture:
                config_file = self.project / "opencode.json"
                config_file.write_text(json.dumps({"mcp": {"servers": {"echo": {"type": "remote", "url": self.mcp_provider.url, "oauth": False, "codemode": False, "protocol": "legacy", "timeout": {"execution": 2000}}}}}), encoding="utf-8")
                self.mcp_policy = self.control / "mcp-policy.json"
                self.mcp_policy.write_text(json.dumps({"enabled": True, "allow": ["echo"]}), encoding="utf-8")
                mcp_args = ["--mcp-policy", str(self.mcp_policy)]
            self.provider = FixtureProvider(scripts)
        except BaseException:
            if self.mcp_provider:
                self.mcp_provider.close()
            self.temp.cleanup()
            raise
        self.port = 0
        self.url = ""
        args = [
            paths["OPENCODE_RUST_BIN"], "serve", "--port", "0", "--db", str(self.root / "state.sqlite"),
            "--directory", str(self.project), "--base-url", self.provider.base_url, "--model", "fixture",
            "--bun", paths["OPENCODE_BUN"], "--host", paths["OPENCODE_BRIDGE_HOST"], "--tui-compat", compatibility,
            "--model-route", "openai-chat", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(self.empty), "--tool-policy", tool_policy, "--permission-config", str(self.permission_file),
            "--max-steps", "4", "--snapshots", "true" if snapshots else "false",
        ] + mcp_args + list(extra_args)
        self.args = args
        self.process_umask = process_umask
        self.process = None
        self.events = []
        self.event_stop = threading.Event()
        self.event_thread = threading.Thread(target=self._read_events, daemon=True)
        try:
            self.process = self._spawn()
            self._wait_ready()
            self.event_thread.start()
        except BaseException:
            if self.process and self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=CLOSE_LIMIT)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=CLOSE_LIMIT)
            if self.process and self.process.stdout:
                self.process.stdout.close()
            self.provider.close()
            if self.mcp_provider:
                self.mcp_provider.close()
            self.temp.cleanup()
            raise

    def _spawn(self):
        return subprocess.Popen(self.args, cwd=str(self.root), env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0, umask=-1 if self.process_umask is None else self.process_umask)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.project, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=REQUEST_LIMIT)

    def git_output(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.project, timeout=REQUEST_LIMIT, text=True).strip()

    def git_index_hash(self):
        index = Path(self.git_output("rev-parse", "--git-path", "index"))
        if not index.is_absolute():
            index = self.project / index
        return hashlib.sha256(index.read_bytes()).hexdigest()

    def set_permissions(self, payload):
        self.permission_file.write_text(json.dumps(payload), encoding="utf-8")

    def _wait_ready(self):
        deadline = time.monotonic() + READY_LIMIT
        buffered = b""
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError("server exited before ready")
            readable, _, _ = select.select([self.process.stdout], [], [], min(0.1, deadline - time.monotonic()))
            if not readable:
                continue
            chunk = os.read(self.process.stdout.fileno(), 4096)
            if not chunk:
                continue
            buffered += chunk
            while b"\n" in buffered:
                line, buffered = buffered.split(b"\n", 1)
                try:
                    payload = json.loads(line)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
                if payload.get("event") == "ready":
                    self.url = payload["url"]
                    return
        raise AssertionError("server did not report ready within 90 seconds")

    def _read_events(self):
        request = Request(self.url + "/api/event", headers={"Accept": "text/event-stream", "Authorization": "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode()})
        try:
            with urlopen(request, timeout=REQUEST_LIMIT) as response:
                while not self.event_stop.is_set():
                    line = response.readline()
                    if not line:
                        return
                    if line.startswith(b"data:"):
                        try:
                            self.events.append(json.loads(line[5:].strip()))
                        except json.JSONDecodeError:
                            continue
        except (OSError, URLError, ValueError):
            return

    def request(self, method, path, body=None, auth=True):
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = "Bearer " + TOKEN if auth == "bearer" else "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode()
        data = None if body is None else json.dumps(body).encode()
        req = Request(self.url + path, data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=REQUEST_LIMIT) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except HTTPError as error:
            raw = error.read()
            try:
                parsed = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                parsed = None
            return error.code, parsed

    def ready_event(self, kind):
        deadline = time.monotonic() + REQUEST_LIMIT
        while time.monotonic() < deadline:
            match = next((event for event in self.events if event.get("type") == kind), None)
            if match is not None:
                return match
            time.sleep(0.05)
        raise AssertionError(f"missing SSE event {kind}")

    def session(self):
        status, response = self.request("POST", "/api/session", {"location": {"directory": str(self.project)}})
        self.assert_status(status, 200)
        return response["data"]["id"]

    def prompt(self, session_id, text):
        return self.request("POST", f"/api/session/{session_id}/prompt", {"text": text, "resume": True})

    def wait(self, session_id):
        result = self.request("POST", f"/api/experimental/session/{session_id}/wait")
        self.assert_status(result[0], 204)
        if result[1] is not None:
            raise AssertionError("wait should return an empty response")
        return result

    def messages(self, session_id):
        status, response = self.request("GET", f"/api/session/{session_id}/message?order=asc&limit=200")
        self.assert_status(status, 200)
        return response["data"]

    def assert_status(self, actual, expected):
        if actual != expected:
            raise AssertionError(f"expected HTTP {expected}, received {actual}")

    def close(self):
        self.event_stop.set()
        try:
            if self.process.poll() is None:
                try:
                    self.request("POST", "/experimental/m2/command", {"id": "close", "op": "close"}, auth="bearer")
                except (OSError, URLError):
                    pass
                try:
                    self.process.wait(timeout=CLOSE_LIMIT)
                except subprocess.TimeoutExpired:
                    self.process.terminate()
                    try:
                        self.process.wait(timeout=CLOSE_LIMIT)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait(timeout=CLOSE_LIMIT)
        finally:
            self.event_thread.join(timeout=CLOSE_LIMIT)
            thread_stopped = not self.event_thread.is_alive()
            if self.process.stdout:
                self.process.stdout.close()
            self.provider.close()
            if self.mcp_provider:
                self.mcp_provider.close()
            self.temp.cleanup()
        if not thread_stopped:
            raise AssertionError("SSE reader did not stop after server shutdown")

    def restart(self):
        self.event_stop.set()
        if self.process.poll() is None:
            try:
                self.request("POST", "/experimental/m2/command", {"id": "close", "op": "close"}, auth="bearer")
            except (OSError, URLError):
                pass
            try:
                self.process.wait(timeout=CLOSE_LIMIT)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=CLOSE_LIMIT)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=CLOSE_LIMIT)
        self.event_thread.join(timeout=CLOSE_LIMIT)
        if self.event_thread.is_alive():
            raise AssertionError("SSE reader did not stop after server restart shutdown")
        if self.process.stdout:
            self.process.stdout.close()
        remaining = []
        while not self.provider.scripts.empty():
            remaining.append(self.provider.scripts.get_nowait())
        self.provider.close()
        self.provider = FixtureProvider(remaining)
        self.args[self.args.index("--base-url") + 1] = self.provider.base_url
        self.events = []
        self.event_stop = threading.Event()
        self.process = self._spawn()
        self._wait_ready()
        self.event_thread = threading.Thread(target=self._read_events, daemon=True)
        self.event_thread.start()
        self.ready_event("server.connected")


class ContractCase(unittest.TestCase):
    def server(self, scripts, extra_args=(), snapshots=True, permission_payload=None, compatibility="coding", tool_policy="coding", mcp_fixture=False, file_mode=None, process_umask=None):
        instance = NativeServer(scripts, extra_args, snapshots, permission_payload, compatibility, tool_policy, mcp_fixture, file_mode, process_umask)
        self.addCleanup(instance.close)
        return instance

    def start_ready(self, scripts, args=(), snapshots=True, permission_payload=None, compatibility="coding", tool_policy="coding", mcp_fixture=False, file_mode=None, process_umask=None):
        server = self.server(scripts, args, snapshots, permission_payload, compatibility, tool_policy, mcp_fixture, file_mode, process_umask)
        server.ready_event("server.connected")
        return server

    def wait_permission(self, server, session_id):
        deadline = time.monotonic() + REQUEST_LIMIT
        while time.monotonic() < deadline:
            status, response = server.request("GET", f"/api/session/{session_id}/permission")
            if status == 200 and response.get("data"):
                return response["data"][0]["id"]
            time.sleep(0.05)
        self.fail("permission request did not appear")

    def assert_aborted_tool(self, server, session_id, call_id, expected_input):
        deadline = time.monotonic() + REQUEST_LIMIT
        while time.monotonic() < deadline and not any(event.get("type") == "session.tool.failed" and event.get("data", {}).get("sessionID") == session_id and event.get("data", {}).get("id") == call_id for event in server.events):
            time.sleep(0.05)
        failures = [event for event in server.events if event.get("type") == "session.tool.failed" and event.get("data", {}).get("sessionID") == session_id and event.get("data", {}).get("id") == call_id]
        self.assertEqual(len(failures), 1)
        failure = failures[0]
        self.assertEqual(failure["durable"]["aggregateID"], session_id)
        self.assertEqual(failure["durable"]["version"], 2)
        data = failure["data"]
        self.assertTrue(data.get("assistantMessageID"))
        self.assertFalse(data["executed"])
        self.assertEqual(data["error"]["type"], "aborted")
        self.assertTrue(data["error"]["message"])
        self.assertFalse(any(event.get("type") == "session.tool.success" and event.get("data", {}).get("sessionID") == session_id and event.get("data", {}).get("id") == call_id for event in server.events))
        block = next(block for message in server.messages(session_id) if message.get("type") == "assistant" and isinstance(message.get("content"), list) for block in message["content"] if block.get("type") == "tool" and block.get("id") == call_id)
        self.assertEqual(block["state"]["status"], "error")
        self.assertEqual(block["state"]["input"], expected_input)
        self.assertEqual(block["state"]["error"], data["error"])
        return failure


class ProfileContract(ContractCase):
    def test_coding_profile_offers_read_write_edit_and_shell(self):
        server = self.start_ready([{"content": "TOOLS_SEEN"}])
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "LIST_TOOLS")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        tools = server.provider.requests[0]["tools"]
        names = {item["function"]["name"] for item in tools}
        self.assertEqual(names, {"read", "write", "edit", "shell"})


class MCPProfileContract(ContractCase):
    def test_on_read_profile_calls_local_echo_mcp_tool(self):
        server = self.start_ready([
            {"tool_calls": [tool_call("echo_echo", {"message": "MCP_ALLOWED"}, "mcp-allowed")]},
            {"content": "MCP_ALLOWED_DONE"},
        ], compatibility="on", tool_policy="read", mcp_fixture=True)
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "CALL_ALLOWED_MCP")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        names = {item["function"]["name"] for item in server.provider.requests[0]["tools"]}
        self.assertIn("echo_echo", names)
        self.assertIn("OCN3_MCP_INSTRUCTION_MARKER", json.dumps(server.provider.requests[0]["messages"]))
        results = {message.get("tool_call_id"): message.get("content") for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "tool"}
        self.assertEqual(results["mcp-allowed"], "Echo: MCP_ALLOWED")
        calls = [item for item in server.mcp_provider.journal if item["method"] == "tools/call"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["params"]["name"], "echo")
        self.assertEqual(calls[0]["params"]["arguments"], {"message": "MCP_ALLOWED"})

    def test_coding_profile_rejects_mcp_calls_without_exposing_instructions(self):
        server = self.start_ready([
            {"tool_calls": [tool_call("echo_echo", {"message": "OCN3_MCP_CALL_MARKER"}, "mcp-hidden")]},
            {"tool_calls": [tool_call("execute", {}, "execute-hidden")]},
            {"content": "MCP_CALLS_BLOCKED"},
        ], mcp_fixture=True)
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "TRY_HIDDEN_MCP")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(len(server.provider.requests), 3)
        self.assertTrue(all({item["function"]["name"] for item in request.get("tools", [])} == {"read", "write", "edit", "shell"} for request in server.provider.requests))
        self.assertNotIn("OCN3_MCP_INSTRUCTION_MARKER", json.dumps(server.provider.requests))
        results = {message.get("tool_call_id"): json.loads(message.get("content", "{}")) for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "tool"}
        self.assertEqual(set(results), {"mcp-hidden", "execute-hidden"})
        for call_id, unavailable_name in (("mcp-hidden", "echo_echo"), ("execute-hidden", "execute")):
            self.assertEqual(results[call_id]["error"]["type"], "tool.execution")
            self.assertIn(unavailable_name, results[call_id]["error"]["message"])
            self.assertIn("available", results[call_id]["error"]["message"].lower())
        self.assertFalse(any(item["method"] == "tools/call" for item in server.mcp_provider.journal))
        self.assertNotIn("Echo: OCN3_MCP_CALL_MARKER", json.dumps(server.provider.requests))
        server.provider.scripts.put({"content": "MCP_NEXT_DONE"})
        server.assert_status(server.prompt(session_id, "NEXT_MCP_INPUT")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(len(server.provider.requests), 4)
        self.assertTrue(all({item["function"]["name"] for item in request.get("tools", [])} == {"read", "write", "edit", "shell"} for request in server.provider.requests))
        self.assertIn("NEXT_MCP_INPUT", json.dumps(server.provider.requests[-1].get("messages", [])))
        self.assertTrue(any("MCP_NEXT_DONE" in json.dumps(message) for message in server.messages(session_id) if message.get("type") == "assistant"))

    def test_global_shell_deny_hides_tool_and_rejects_injected_call(self):
        marker = "shell-deny-ran"
        server = self.start_ready([
            {"tool_calls": [tool_call("shell", {"command": f"printf ran > {marker}", "workdir": "PROJECT", "timeout": 5000}, "denied-shell")]},
            {"content": "AFTER_DENY"},
            {"content": "NEXT_PROMPT"},
        ], permission_payload={"projectID": "ocn3-deny", "agentRules": [{"action": "shell", "resource": "*", "effect": "deny"}]})
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "CALL_SHELL")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertFalse((server.project / marker).exists())
        self.assertEqual({item["function"]["name"] for item in server.provider.requests[0].get("tools", [])}, {"read", "write", "edit"})
        unavailable = 'No tool named "shell" is currently available. Please use a tool from the available tool list.'
        expected = {"session.tool.called", "session.tool.failed"}
        deadline = time.monotonic() + REQUEST_LIMIT
        while time.monotonic() < deadline and not expected.issubset({event.get("type") for event in server.events}):
            time.sleep(0.05)
        denied_events = [event for event in server.events if event.get("type") in expected]
        self.assertEqual([event["type"] for event in denied_events], ["session.tool.called", "session.tool.failed"])
        self.assertTrue(all(event.get("durable", {}).get("version") == 2 for event in denied_events if event["type"] == "session.tool.failed"))
        self.assertEqual(denied_events[1]["durable"]["aggregateID"], session_id)
        self.assertIsInstance(denied_events[1]["durable"]["seq"], int)
        self.assertTrue(all(event["data"].get("sessionID") == session_id and event["data"].get("assistantMessageID") and event["data"].get("id") == "denied-shell" for event in denied_events))
        self.assertEqual(denied_events[0]["data"]["assistantMessageID"], denied_events[1]["data"]["assistantMessageID"])
        self.assertFalse(denied_events[0]["data"]["executed"])
        self.assertEqual(denied_events[1]["data"]["error"]["message"], unavailable)
        failed_tool = next(block for message in server.messages(session_id) if message.get("type") == "assistant" and isinstance(message.get("content"), list) for block in message["content"] if block.get("type") == "tool" and block.get("id") == "denied-shell")
        self.assertEqual(failed_tool["state"]["status"], "error")
        self.assertEqual(failed_tool["state"]["error"]["message"], unavailable)
        model_tool_result = next(message["content"] for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "denied-shell")
        model_error = json.loads(model_tool_result)
        self.assertEqual(model_error, {"error": {"type": "tool.execution", "message": unavailable}, "content": []})
        server.assert_status(server.prompt(session_id, "NEXT")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertTrue(any("NEXT_PROMPT" in json.dumps(message) for message in server.messages(session_id) if message.get("type") == "assistant"))

    def test_incompatible_coding_options_fail_before_ready(self):
        paths = required_env()
        temporary = tempfile.TemporaryDirectory(prefix="ocn03-invalid-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        provider = FixtureProvider([])
        self.addCleanup(provider.close)
        project = root / "project"
        project.mkdir()
        home = root / "home"
        home.mkdir()
        for item in ("config", "data", "cache", "empty"):
            (root / item).mkdir()
        permission = root / "permissions.json"
        permission.write_text(json.dumps({"projectID": "ocn3", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}]}), encoding="utf-8")
        marker = root / "formatter-ran"
        formatter_script = root / "formatter.py"
        formatter_script.write_text("import os\nfrom pathlib import Path\nPath(os.environ['FMT_LOG']).write_text('ran')\n", encoding="utf-8")
        filesystem = root / "filesystem.json"
        filesystem.write_text(json.dumps({"enabled": True}), encoding="utf-8")
        network = root / "network.json"
        network.write_text(json.dumps({"allow": [{"host": "10.77.0.1", "ports": [provider.server.server_port], "private": True}]}), encoding="utf-8")
        formatter = root / "formatter.json"
        formatter.write_text(json.dumps({"formatter": {".fmt": {"command": ["/usr/bin/python3", str(formatter_script), "upper", "$FILE"], "extensions": [".fmt"], "environment": {"FMT_LOG": str(marker)}, "disabled": False}}}), encoding="utf-8")
        env = os.environ.copy()
        env.update(paths)
        env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data"), "XDG_CACHE_HOME": str(root / "cache"), "OPENCODE_DISABLE_FREE_MODELS": "1", "OPENCODE_RUST_HTTP_TOKEN": TOKEN})
        variants = [
            ("old-mode", "on", (), True),
            ("without-permission", "coding", (), False),
            ("filesystem-policy", "coding", ("--filesystem-policy", str(filesystem)), True),
            ("shell-network-policy", "coding", ("--shell-network-policy", str(network)), True),
            ("formatter-config", "coding", ("--formatter-config", str(formatter)), True),
        ]
        try:
            for name, compatibility, options, include_permission in variants:
                with self.subTest(option=name):
                    args = [paths["OPENCODE_RUST_BIN"], "serve", "--port", "0", "--db", str(root / f"{name}.sqlite"), "--directory", str(project), "--base-url", provider.base_url, "--model", "fixture", "--bun", paths["OPENCODE_BUN"], "--host", paths["OPENCODE_BRIDGE_HOST"], "--tui-compat", compatibility, "--model-route", "openai-chat", "--step-accounting", "logical", "--instructions", "v2", "--instruction-config", str(root / "empty"), "--tool-policy", "coding", "--max-steps", "4", "--snapshots", "true"]
                    if include_permission:
                        args += ["--permission-config", str(permission)]
                    args += list(options)
                    process = subprocess.Popen(args, cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                    try:
                        output, _ = process.communicate(timeout=REQUEST_LIMIT)
                        self.assertEqual(process.returncode, 2)
                        self.assertIn("INVALID_ARGUMENTS", output)
                        self.assertNotIn('"event":"ready"', output)
                        self.assertEqual(provider.requests, [])
                        self.assertFalse(marker.exists())
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.wait(timeout=CLOSE_LIMIT)
                        if process.stdout:
                            process.stdout.close()
        finally:
            temporary.cleanup()


class FlowContract(ContractCase):
    def test_two_prompts_execute_search_then_read_edit_and_shell(self):
        scripts = [
            {"tool_calls": [tool_call("shell", {"command": "grep -n '^old$' value.txt", "workdir": "PROJECT", "timeout": 5000}, "search-1")]},
            {"content": "SEARCH_DONE"},
            {"tool_calls": [tool_call("read", {"path": "value.txt"}, "read-1")]},
            {"tool_calls": [tool_call("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}, "edit-1")]},
            {"tool_calls": [tool_call("shell", {"command": "grep -q '^new$' value.txt && printf 'CHECK_OK\\n'", "workdir": "PROJECT", "timeout": 5000}, "check-1")]},
            {"content": "CODING_DONE"},
        ]
        server = self.start_ready(scripts)
        session_id = server.session()
        server.ready_event("server.connected")
        server.assert_status(server.prompt(session_id, "SEARCH")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(len(server.provider.requests), 2)
        server.assert_status(server.prompt(session_id, "CHANGE")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(len(server.provider.requests) - 2, 4)
        self.assertEqual(server.value.read_bytes(), b"new\n")
        calls = [call for message in server.provider.requests[-1].get("messages", []) for call in message.get("tool_calls", [])]
        self.assertEqual([call["id"] for call in calls], ["search-1", "read-1", "edit-1", "check-1"])
        self.assertEqual(len(server.provider.requests), 6)
        results = {message.get("tool_call_id"): message.get("content") for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "tool"}
        self.assertEqual(json.loads(results["search-1"]), {"stdout": "1:old\n", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        self.assertEqual(results["read-1"], "Read file value.txt, lines 1-1\n1: old")
        self.assertEqual(results["edit-1"], "Edited value.txt (1 replacement)")
        self.assertEqual(json.loads(results["check-1"]), {"stdout": "CHECK_OK\n", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        self.assertTrue(all(len(request.get("messages", [])) for request in server.provider.requests))
        assistant_text = " ".join(str(message.get("content", "")) for message in server.messages(session_id) if message.get("type") == "assistant")
        self.assertIn("SEARCH_DONE", assistant_text)
        self.assertIn("CODING_DONE", assistant_text)


class PermissionContract(ContractCase):
    def test_reject_keeps_old_bytes_and_permission_reply_is_explicit(self):
        server = self.start_ready([{"tool_calls": [tool_call("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}, "edit-denied")]}, {"content": "DONE"}], permission_payload={"projectID": "ocn3", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}]})
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "CHANGE")[0], 200)
        deadline = time.monotonic() + REQUEST_LIMIT
        permission_id = None
        while time.monotonic() < deadline:
            status, response = server.request("GET", f"/api/session/{session_id}/permission")
            if status == 200 and response.get("data"):
                permission_id = response["data"][0]["id"]
                break
            time.sleep(0.05)
        self.assertIsNotNone(permission_id)
        self.assertEqual(server.value.read_bytes(), b"old\n")
        self.assertEqual(len(server.provider.requests), 1)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/permission/{permission_id}/reply", {"decision": "reject"})[0], 204)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(server.value.read_bytes(), b"old\n")

    def test_once_allows_pending_effect(self):
        server = self.start_ready([{"tool_calls": [tool_call("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}, "edit-allowed")]}, {"content": "DONE"}], permission_payload={"projectID": "ocn3", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}]})
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "CHANGE")[0], 200)
        permission_id = self.wait_permission(server, session_id)
        self.assertEqual(server.value.read_bytes(), b"old\n")
        self.assertEqual(len(server.provider.requests), 1)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/permission/{permission_id}/reply", {"decision": "once"})[0], 204)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(server.value.read_bytes(), b"new\n")

    def test_interrupting_pending_permission_clears_request_and_rejects_late_reply(self):
        tool_input = {"path": "value.txt", "oldString": "old", "newString": "new"}
        server = self.start_ready([{"tool_calls": [tool_call("edit", tool_input, "edit-interrupt")]}], permission_payload={"projectID": "ocn3", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}]})
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "CHANGE")[0], 200)
        permission_id = self.wait_permission(server, session_id)
        self.assertEqual(server.value.read_bytes(), b"old\n")
        status, response = server.request("POST", f"/api/session/{session_id}/interrupt")
        server.assert_status(status, 200)
        self.assertEqual(response, {"interrupted": True})
        server.assert_status(server.wait(session_id)[0], 204)
        status, response = server.request("GET", f"/api/session/{session_id}/permission")
        server.assert_status(status, 200)
        self.assertEqual(response["data"], [])
        self.assertNotEqual(server.request("POST", f"/api/session/{session_id}/permission/{permission_id}/reply", {"decision": "once"})[0], 204)
        self.assertEqual(server.value.read_bytes(), b"old\n")
        self.assertEqual(len(server.provider.requests), 1)
        self.assert_aborted_tool(server, session_id, "edit-interrupt", tool_input)
        server.provider.scripts.put({"content": "PENDING_NEXT_DONE"})
        server.assert_status(server.prompt(session_id, "NEW_INPUT")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(len(server.provider.requests), 2)
        new_prompt = [message["content"] for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "user"]
        self.assertTrue(any("NEW_INPUT" in str(message) for message in new_prompt))
        self.assertTrue(any("PENDING_NEXT_DONE" in json.dumps(message) for message in server.messages(session_id) if message.get("type") == "assistant"))

    def test_interrupt_active_shell_leaves_no_delayed_effect_and_next_prompt_runs(self):
        marker = "interrupted-shell-ran"
        started = "interrupted-shell-started"
        tool_input = {"command": f"printf started > {started}; sleep 1; printf ran > {marker}", "workdir": "PROJECT", "timeout": 5000}
        server = self.start_ready([
            {"tool_calls": [tool_call("shell", tool_input, "slow-shell")]},
        ], permission_payload={"projectID": "ocn3", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}]})
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "RUN_SHELL")[0], 200)
        permission_id = self.wait_permission(server, session_id)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/permission/{permission_id}/reply", {"decision": "once"})[0], 204)
        deadline = time.monotonic() + REQUEST_LIMIT
        while time.monotonic() < deadline and not (server.project / started).exists():
            time.sleep(0.02)
        self.assertTrue((server.project / started).exists())
        status, response = server.request("POST", f"/api/session/{session_id}/interrupt")
        server.assert_status(status, 200)
        self.assertEqual(response, {"interrupted": True})
        server.assert_status(server.wait(session_id)[0], 204)
        time.sleep(1.25)
        self.assertFalse((server.project / marker).exists())
        self.assertEqual(len(server.provider.requests), 1)
        tool_input["workdir"] = str(server.project)
        self.assert_aborted_tool(server, session_id, "slow-shell", tool_input)
        status, response = server.request("GET", f"/api/session/{session_id}/permission")
        server.assert_status(status, 200)
        self.assertEqual(response["data"], [])
        server.provider.scripts.put({"content": "ACTIVE_NEXT_DONE"})
        server.assert_status(server.prompt(session_id, "NEW_INPUT")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        time.sleep(0.25)
        self.assertFalse((server.project / marker).exists())
        self.assertEqual(len(server.provider.requests), 2)
        new_prompt = [message["content"] for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "user"]
        self.assertTrue(any("NEW_INPUT" in str(message) for message in new_prompt))
        self.assertTrue(any("ACTIVE_NEXT_DONE" in json.dumps(message) for message in server.messages(session_id) if message.get("type") == "assistant"))

    def wait_permission(self, server, session_id):
        deadline = time.monotonic() + REQUEST_LIMIT
        while time.monotonic() < deadline:
            status, response = server.request("GET", f"/api/session/{session_id}/permission")
            if status == 200 and response.get("data"):
                return response["data"][0]["id"]
            time.sleep(0.05)
        self.fail("permission request did not appear")


class ClientContract(ContractCase):
    def test_shell_events_history_and_restart_keep_tool_state(self):
        server = self.start_ready([
            {"tool_calls": [tool_call("shell", {"command": "printf CLIENT_OK", "workdir": "PROJECT", "timeout": 5000}, "client-shell")]},
            {"content": "CLIENT_DONE"},
        ], permission_payload={"projectID": "ocn3", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}]})
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "RUN_CLIENT_TOOL")[0], 200)
        permission_id = self.wait_permission(server, session_id)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/permission/{permission_id}/reply", {"decision": "once"})[0], 204)
        server.assert_status(server.wait(session_id)[0], 204)
        expected = ["session.tool.input.started", "session.tool.input.ended", "session.tool.called", "session.tool.success"]
        deadline = time.monotonic() + REQUEST_LIMIT
        while time.monotonic() < deadline and any(not any(event.get("type") == kind and event.get("data", {}).get("sessionID") == session_id for event in server.events) for kind in expected):
            time.sleep(0.05)
        relevant = [event for event in server.events if event.get("type") in expected]
        self.assertTrue(all(event.get("data", {}).get("sessionID") == session_id for event in relevant))
        grouped = {kind: [event for event in relevant if event.get("type") == kind] for kind in expected}
        self.assertTrue(all(len(grouped[kind]) == 1 for kind in expected))
        events = {kind: grouped[kind][0] for kind in expected}
        pair = None
        for event in events.values():
            data = event["data"]
            self.assertTrue(data.get("assistantMessageID"))
            self.assertTrue(data.get("id"))
            self.assertEqual(data["id"], "client-shell")
            current_pair = (data["assistantMessageID"], data["id"])
            if pair is None:
                pair = current_pair
            self.assertEqual(current_pair, pair)
        self.assertEqual(events["session.tool.input.started"]["data"]["name"], "shell")
        self.assertEqual(json.loads(events["session.tool.input.ended"]["data"]["text"]), {"command": "printf CLIENT_OK", "workdir": str(server.project), "timeout": 5000})
        self.assertIn("input", events["session.tool.called"]["data"])
        self.assertFalse(events["session.tool.called"]["data"]["executed"])
        result_text = events["session.tool.success"]["data"]["content"][0]["text"]
        self.assertEqual(json.loads(result_text), {"stdout": "CLIENT_OK", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        self.assertEqual(events["session.tool.success"]["data"]["metadata"], {"exit": 0, "truncated": False, "status": "completed"})
        self.assertEqual(events["session.tool.success"]["durable"]["aggregateID"], session_id)
        self.assertEqual(events["session.tool.success"]["durable"]["version"], 2)
        self.assertIsInstance(events["session.tool.success"]["durable"]["seq"], int)
        model_results = {message.get("tool_call_id"): message.get("content") for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "tool"}
        self.assertEqual(model_results["client-shell"], result_text)
        message = next(item for item in server.messages(session_id) if item.get("type") == "assistant" and isinstance(item.get("content"), list) and any(block.get("type") == "tool" for block in item["content"]))
        tool = next(block for block in message["content"] if block.get("type") == "tool")
        self.assertEqual({key: tool[key] for key in ("id", "name")}, {"id": "client-shell", "name": "shell"})
        self.assertTrue(tool.get("time"))
        self.assertEqual(tool["state"]["status"], "completed")
        self.assertEqual(tool["state"]["input"], events["session.tool.called"]["data"]["input"])
        self.assertEqual(tool["state"]["content"], events["session.tool.success"]["data"]["content"])
        self.assertEqual(tool["state"]["metadata"], {"exit": 0, "truncated": False, "status": "completed"})
        server.restart()
        restarted = next(item for item in server.messages(session_id) if item.get("id") == message.get("id"))
        restarted_tool = next(block for block in restarted["content"] if block.get("type") == "tool")
        self.assertEqual(restarted_tool, tool)
        server.provider.scripts.put({"content": "AFTER_RESTART"})
        prior_calls = len(server.provider.requests)
        server.assert_status(server.prompt(session_id, "AFTER_RESTART")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertEqual(len(server.provider.requests), prior_calls + 1)


class RevertContract(ContractCase):
    def completed_change(self):
        server = self.start_ready([
            {"tool_calls": [tool_call("shell", {"command": "grep -n '^old$' value.txt", "workdir": "PROJECT", "timeout": 5000}, "search-revert")]},
            {"content": "SEARCH_DONE"},
            {"tool_calls": [tool_call("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}, "edit-revert")]},
            {"content": "CHANGE_DONE"},
        ])
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "SEARCH")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        server.assert_status(server.prompt(session_id, "CHANGE")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        messages = server.messages(session_id)
        user = next(message for message in messages if message.get("type") == "user" and message.get("text") == "CHANGE")
        return server, session_id, user["id"]

    def test_stage_clear_commit_and_automatic_boundary(self):
        server, session_id, user_id = self.completed_change()
        self.assertEqual(server.value.read_bytes(), b"new\n")
        status, staged = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": user_id, "files": False})
        server.assert_status(status, 200)
        self.assertEqual(server.value.read_bytes(), b"new\n")
        self.assertEqual(staged["data"]["messageID"], user_id)
        self.assertEqual(staged["data"]["files"], [])
        status, detail = server.request("GET", f"/api/session/{session_id}")
        server.assert_status(status, 200)
        self.assertEqual(detail["data"]["revert"], staged["data"])
        event = server.ready_event("session.revert.staged")
        self.assertEqual(event["data"], {"sessionID": session_id, "revert": staged["data"]})
        server.restart()
        status, detail = server.request("GET", f"/api/session/{session_id}")
        server.assert_status(status, 200)
        self.assertEqual(detail["data"]["revert"], staged["data"])
        server.assert_status(server.request("DELETE", f"/api/session/{session_id}/revert")[0], 204)
        server.assert_status(server.request("DELETE", f"/api/session/{session_id}/revert")[0], 204)
        self.assertEqual(server.value.read_bytes(), b"new\n")
        users_after_clear = [message.get("text", "") for message in server.messages(session_id) if message.get("type") == "user"]
        self.assertIn("SEARCH", users_after_clear)
        self.assertIn("CHANGE", users_after_clear)
        status, staged = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": user_id, "files": False})
        server.assert_status(status, 200)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/revert/commit")[0], 204)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/revert/commit")[0], 204)
        self.assertEqual(server.value.read_bytes(), b"new\n")
        self.assertIsNone(server.request("GET", f"/api/session/{session_id}")[1]["data"].get("revert"))
        users_after_commit = [message.get("text", "") for message in server.messages(session_id) if message.get("type") == "user"]
        self.assertIn("SEARCH", users_after_commit)
        self.assertNotIn("CHANGE", users_after_commit)
        cleared = server.ready_event("session.revert.cleared")
        committed = server.ready_event("session.revert.committed")
        self.assertEqual(cleared["data"], {"sessionID": session_id})
        self.assertEqual(committed["data"], {"sessionID": session_id, "to": user_id})

    def test_invalid_prompt_does_not_change_stage_and_valid_prompt_commits_boundary(self):
        server, session_id, user_id = self.completed_change()
        status, staged = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": user_id, "files": False})
        server.assert_status(status, 200)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/prompt", {"text": 123, "resume": True})[0], 400)
        self.assertEqual(server.value.read_bytes(), b"new\n")
        detail = server.request("GET", f"/api/session/{session_id}")[1]["data"]
        self.assertEqual(detail["revert"], staged["data"])
        server.provider.scripts.put({"content": "NEW_INPUT_DONE"})
        server.assert_status(server.prompt(session_id, "NEW_INPUT")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        detail = server.request("GET", f"/api/session/{session_id}")[1]["data"]
        self.assertIsNone(detail.get("revert"))
        self.assertEqual(server.value.read_bytes(), b"new\n")
        users = [message.get("text", "") for message in server.messages(session_id) if message.get("type") == "user"]
        self.assertEqual(users, ["SEARCH", "NEW_INPUT"])
        request_users = [message.get("content", "") for message in server.provider.requests[-1].get("messages", []) if message.get("role") == "user"]
        self.assertEqual(request_users, ["SEARCH", "NEW_INPUT"])

    def test_bad_revert_and_auth_statuses(self):
        server, session_id, user_id = self.completed_change()
        status, response = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": "msg_ocn_missing", "files": False})
        server.assert_status(status, 404)
        self.assertEqual(response.get("_tag"), "MessageNotFoundError")
        status, _ = server.request("POST", f"/api/session/{session_id}/revert/stage", {"files": False})
        server.assert_status(status, 400)
        status, _ = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": user_id, "files": False}, auth=False)
        server.assert_status(status, 401)
        status, _ = server.request("GET", "/api/session/ses_ocn_missing")
        server.assert_status(status, 404)
        status, response = server.request("POST", "/api/session/ses_ocn_missing/revert/stage", {"messageID": user_id, "files": False})
        server.assert_status(status, 404)
        self.assertEqual(response.get("_tag"), "SessionNotFoundError")
        status, response = server.request("GET", "/api/session/ses_ocn_missing/message?order=asc&limit=200")
        server.assert_status(status, 404)
        self.assertEqual(response.get("_tag"), "SessionNotFoundError")
        status, response = server.request("GET", "/api/session/ses_ocn_missing/permission")
        server.assert_status(status, 404)
        self.assertEqual(response.get("_tag"), "SessionNotFoundError")

    def test_stage_while_session_busy_returns_conflict(self):
        server = self.start_ready([{"tool_calls": [tool_call("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}, "busy-edit")]}, {"content": "DONE"}], permission_payload={"projectID": "ocn3", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}]})
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "CHANGE")[0], 200)
        permission_id = self.wait_permission(server, session_id)
        user = next(message for message in server.messages(session_id) if message.get("type") == "user")
        status, response = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": user["id"], "files": False})
        server.assert_status(status, 409)
        self.assertEqual(response.get("_tag"), "SessionBusyError")
        status, response = server.request("POST", f"/api/session/{session_id}/interrupt")
        server.assert_status(status, 200)
        self.assertEqual(response, {"interrupted": True})
        server.assert_status(server.wait(session_id)[0], 204)
        self.assertNotEqual(server.request("POST", f"/api/session/{session_id}/permission/{permission_id}/reply", {"decision": "once"})[0], 204)


class FilesRevertContract(ContractCase):
    def completed_change(self, snapshots=True, file_mode=None, process_umask=None):
        server = self.start_ready([
            {"tool_calls": [tool_call("shell", {"command": "grep -n '^old$' value.txt", "workdir": "PROJECT", "timeout": 5000}, "search-files")]},
            {"content": "SEARCH_DONE"},
            {"tool_calls": [tool_call("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}, "edit-files")]},
            {"content": "DONE"},
        ], snapshots=snapshots, file_mode=file_mode, process_umask=process_umask)
        session_id = server.session()
        server.assert_status(server.prompt(session_id, "SEARCH")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        server.assert_status(server.prompt(session_id, "CHANGE")[0], 200)
        server.assert_status(server.wait(session_id)[0], 204)
        user = next(message for message in server.messages(session_id) if message.get("type") == "user" and message.get("text") == "CHANGE")
        return server, session_id, user["id"]

    def test_files_stage_clear_and_commit(self):
        server, session_id, user_id = self.completed_change(file_mode=0o644, process_umask=0o077)
        external = server.project / "external.txt"
        external.write_bytes(b"third-party change\n")
        external.chmod(0o644)
        head = server.git_output("rev-parse", "HEAD")
        index = server.git_output("diff", "--cached", "--", "value.txt")
        index_hash = server.git_index_hash()
        self.assertEqual(server.value.stat().st_mode & 0o777, 0o644)
        self.assertEqual(external.stat().st_mode & 0o777, 0o644)
        for omitted in (False, True):
            body = {"messageID": user_id} if omitted else {"messageID": user_id, "files": True}
            status, response = server.request("POST", f"/api/session/{session_id}/revert/stage", body)
            server.assert_status(status, 200)
            self.assertEqual(server.value.read_bytes(), b"old\n")
            self.assertEqual(external.read_bytes(), b"third-party change\n")
            self.assertEqual(server.value.stat().st_mode & 0o777, 0o644)
            self.assertEqual(external.stat().st_mode & 0o777, 0o644)
            entry = next(item for item in response["data"]["files"] if item["file"] == "value.txt")
            self.assertEqual({key: entry[key] for key in ("file", "status", "additions", "deletions")}, {"file": "value.txt", "status": "modified", "additions": 1, "deletions": 1})
            self.assertIn("-new", entry["patch"])
            self.assertIn("+old", entry["patch"])
            self.assertEqual(server.git_output("rev-parse", "HEAD"), head)
            self.assertEqual(server.git_output("diff", "--cached", "--", "value.txt"), index)
            self.assertEqual(server.git_index_hash(), index_hash)
            if not omitted:
                server.restart()
                detail = server.request("GET", f"/api/session/{session_id}")[1]["data"]
                self.assertEqual(detail["revert"], response["data"])
                self.assertEqual(server.value.stat().st_mode & 0o777, 0o644)
                self.assertEqual(external.stat().st_mode & 0o777, 0o644)
            server.assert_status(server.request("DELETE", f"/api/session/{session_id}/revert")[0], 204)
            self.assertEqual(server.value.read_bytes(), b"new\n")
            self.assertEqual(external.read_bytes(), b"third-party change\n")
            self.assertEqual(server.value.stat().st_mode & 0o777, 0o644)
            self.assertEqual(external.stat().st_mode & 0o777, 0o644)
        status, _ = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": user_id, "files": True})
        server.assert_status(status, 200)
        server.assert_status(server.request("POST", f"/api/session/{session_id}/revert/commit")[0], 204)
        self.assertEqual(server.value.read_bytes(), b"old\n")
        self.assertEqual(external.read_bytes(), b"third-party change\n")
        self.assertEqual(server.value.stat().st_mode & 0o777, 0o644)
        self.assertEqual(external.stat().st_mode & 0o777, 0o644)
        self.assertEqual(server.git_output("rev-parse", "HEAD"), head)
        self.assertEqual(server.git_output("diff", "--cached", "--", "value.txt"), index)
        self.assertEqual(server.git_index_hash(), index_hash)

    def test_files_revert_without_snapshots_is_unsupported_without_effect(self):
        server, session_id, user_id = self.completed_change(snapshots=False)
        for body in ({"messageID": user_id, "files": True}, {"messageID": user_id}):
            status, response = server.request("POST", f"/api/session/{session_id}/revert/stage", body)
            server.assert_status(status, 501)
            self.assertEqual(response.get("_tag"), "UnsupportedFilesError")
            self.assertEqual(response.get("code"), "UNSUPPORTED_FILES")
            self.assertTrue(response.get("message"))
            self.assertEqual(server.value.read_bytes(), b"new\n")
            detail = server.request("GET", f"/api/session/{session_id}")[1]["data"]
            self.assertIsNone(detail.get("revert"))
        status, response = server.request("POST", f"/api/session/{session_id}/revert/stage", {"messageID": user_id, "files": False})
        server.assert_status(status, 200)
        self.assertEqual(response["data"]["files"], [])


if __name__ == "__main__":
    unittest.main()
