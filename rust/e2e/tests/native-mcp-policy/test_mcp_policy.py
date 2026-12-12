"""Public JSONL coverage for native MCP policy admission."""

from __future__ import annotations

import hashlib
import http.server
import importlib.util
import json
import os
import subprocess
import threading
import time
import unittest
import uuid
from pathlib import Path


MCP_INSTRUCTIONS = "Use echo_echo to return MCP_ALLOWED."
MCP_SESSION_ID = "mcp-session-policy-fixture"
MCP_CALL_ID = "call-mcp-policy-echo"
ASSISTANT_ALLOWED = "MCP_DONE"
ASSISTANT_DISABLED = "MCP_UNAVAILABLE"


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_mcp_policy_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class _Listener(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, handler):
        self.lock = threading.Lock()
        self.accepts = 0
        self.requests = []
        self.active_handlers = 0
        super().__init__(("127.0.0.1", 0), handler)

    def get_request(self):
        connection, address = super().get_request()
        with self.lock:
            self.accepts += 1
        return connection, address


class _MCPHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def _record(self, method, params=None, request_id=None):
        session_id = self.headers.get("Mcp-Session-Id")
        with self.server.lock:
            self.server.requests.append({
                "method": method,
                "requestID": request_id,
                "params": params,
                "path": self.path,
                "sessionMatches": session_id == MCP_SESSION_ID if method == "DELETE" else session_id in (None, MCP_SESSION_ID),
            })

    def _json(self, payload, status=200, session=True):
        wire = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(wire)))
        if session:
            self.send_header("Mcp-Session-Id", MCP_SESSION_ID)
        self.end_headers()
        self.wfile.write(wire)

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            method = body.get("method")
            params = body.get("params")
            request_id = body.get("id")
            self._record(method, params, request_id)
            if method == "initialize":
                result = {
                    "protocolVersion": params.get("protocolVersion"),
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "echo", "version": "1"},
                    "instructions": MCP_INSTRUCTIONS,
                }
                self._json({"jsonrpc": "2.0", "id": request_id, "result": result})
                return
            if method == "notifications/initialized":
                self.send_response(202)
                self.send_header("Mcp-Session-Id", MCP_SESSION_ID)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if method == "tools/list":
                result = {"tools": [{
                    "name": "echo",
                    "description": "Echo the supplied message.",
                    "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]},
                }]}
                self._json({"jsonrpc": "2.0", "id": request_id, "result": result})
                return
            if method == "tools/call":
                message = params.get("arguments", {}).get("message")
                self._json({"jsonrpc": "2.0", "id": request_id, "result": {"content": [{"type": "text", "text": "Echo: " + str(message)}], "isError": False}})
                return
            self._json({"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found"}}, status=404)
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1

    def do_DELETE(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            self._record("DELETE", None, None)
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


class _ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            tools = body.get("tools", [])
            tool_names = [tool.get("function", {}).get("name") for tool in tools]
            messages = body.get("messages", [])
            with self.server.lock:
                self.server.requests.append({"path": self.path, "model": body.get("model"), "toolNames": tool_names, "tools": tools, "instructions": body.get("instructions"), "messages": messages})
            if any(message.get("role") == "tool" and message.get("content") == "Echo: MCP_ALLOWED" for message in messages):
                delta = {"role": "assistant", "content": ASSISTANT_ALLOWED}
                finish = "stop"
            elif "echo_echo" in tool_names:
                delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": MCP_CALL_ID, "type": "function", "function": {"name": "echo_echo", "arguments": json.dumps({"message": "MCP_ALLOWED"})}}]}
                finish = "tool_calls"
            else:
                delta = {"role": "assistant", "content": ASSISTANT_DISABLED}
                finish = "stop"
            chunk = {"id": "mcp-policy-provider", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "policy-model"), "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
            terminal = {"id": "mcp-policy-provider", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "policy-model"), "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]}
            chunks = [chunk, terminal]
            wire = b"".join(b"data: " + json.dumps(item, ensure_ascii=False).encode() + b"\n\n" for item in chunks) + b"data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(wire)))
            self.end_headers()
            self.wfile.write(wire)
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


class NativeMCPPolicyTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_MCP_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_MCP_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_MCP_RUST_BIN"]
        self.bun = os.environ["ROOT_MCP_BUN"]
        self.host = os.environ["ROOT_MCP_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("native-mcp-policy-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "mcp-policy-evidence.json"
        self.observed = {"fixtureBefore": None, "cases": {}, "listeners": {}, "cleanup": []}
        self.addCleanup(self._save)
        self._save()
        self.mcp = _Listener(_MCPHandler)
        self.mcp_state = {"started": False}
        self.addCleanup(self._close_listener, "mcp", self.mcp, self.mcp_state)
        self.mcp_thread = threading.Thread(target=self.mcp.serve_forever, daemon=True)
        self.addCleanup(self._join_listener, "mcp", self.mcp, self.mcp_thread)
        self.addCleanup(self._shutdown_listener, "mcp", self.mcp, self.mcp_state)
        self.mcp_thread.start()
        self.mcp_state["started"] = True

        self.provider = _Listener(_ProviderHandler)
        self.provider_state = {"started": False}
        self.addCleanup(self._close_listener, "provider", self.provider, self.provider_state)
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.addCleanup(self._join_listener, "provider", self.provider, self.provider_thread)
        self.addCleanup(self._shutdown_listener, "provider", self.provider, self.provider_state)
        self.provider_thread.start()
        self.provider_state["started"] = True

        self.permission_path = self.artifacts / ("mcp-permissions-" + self.token + ".json")
        self.permission_path.write_text(json.dumps({"projectID": "p", "agentRules": [{"action": "echo_echo", "resource": "*", "effect": "allow"}]}), encoding="utf-8")
        self.enabled_policy = self.artifacts / ("mcp-enabled-" + self.token + ".json")
        self.enabled_policy.write_text(json.dumps({"enabled": True, "allow": ["echo"]}), encoding="utf-8")
        self.disabled_policy = self.artifacts / ("mcp-disabled-" + self.token + ".json")
        self.disabled_policy.write_text(json.dumps({"enabled": True, "allow": []}), encoding="utf-8")
        self.invalid_policy = self.artifacts / ("mcp-invalid-" + self.token + ".json")
        self.invalid_policy.write_text("{", encoding="utf-8")
        (self.root / "opencode.json").write_text(json.dumps({"mcp": {"servers": {"echo": {"type": "remote", "url": f"http://127.0.0.1:{self.mcp.server_address[1]}/mcp", "oauth": False, "codemode": False, "protocol": "legacy"}}}}), encoding="utf-8")
        self.observed["fixtureBefore"] = self._fixture_state()
        self.observed["policyBefore"] = self._policy_snapshot()
        self.observed["listeners"] = {"mcpPort": self.mcp.server_address[1], "providerPort": self.provider.server_address[1]}
        self._save()

    def _save(self):
        temporary = self.evidence_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.observed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.evidence_path)

    def _fixture_state(self):
        state = []
        for path in sorted([self.root, *self.root.rglob("*")]):
            relative = "." if path == self.root else path.relative_to(self.root).as_posix()
            if path.is_symlink():
                state.append({"path": relative, "type": "symlink", "target": os.readlink(path)})
            elif path.is_dir():
                state.append({"path": relative, "type": "directory"})
            else:
                content = path.read_bytes()
                state.append({"path": relative, "type": "file", "bytesLength": len(content), "sha256": hashlib.sha256(content).hexdigest(), "mode": oct(path.stat().st_mode & 0o777)})
        return state

    def _policy_snapshot(self):
        return {
            path.name: {"bytesLength": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in (self.permission_path, self.enabled_policy, self.disabled_policy, self.invalid_policy)
        }

    def _argv(self, policy, name, database=None):
        return [
            self.binary, "agent", "--db", str(database or (self.database_root / f"{name}.db")), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1", "--model", "policy-model",
            "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--instructions", "v2",
            "--tool-policy", "auto", "--permission-config", str(self.permission_path), "--mcp-policy", str(policy),
        ]

    def _listener_snapshot(self, listener):
        with listener.lock:
            return {"accepts": listener.accepts, "requests": list(listener.requests), "activeHandlers": listener.active_handlers}

    def _cleanup_part(self, label, action):
        outcome = {"part": label, "ok": True}
        try:
            action()
        except BaseException as error:
            outcome.update({"ok": False, "error": type(error).__name__})
        self.observed["cleanup"].append(outcome)
        failures = [] if outcome["ok"] else [f"{label} failed: {outcome['error']}"]
        try:
            self._save()
        except BaseException as error:
            failures.append(f"{label} evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _shutdown_listener(self, label, listener, state):
        if state["started"]:
            self._cleanup_part(f"{label}.shutdown", listener.shutdown)

    def _join_listener(self, label, listener, thread):
        def join():
            thread.join(timeout=10)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                with listener.lock:
                    if listener.active_handlers == 0:
                        break
                time.sleep(0.02)
            with listener.lock:
                if thread.is_alive() or listener.active_handlers != 0:
                    raise RuntimeError(f"{label} listener or handler remains active")
        self._cleanup_part(f"{label}.join", join)

    def _close_listener(self, label, listener, _state):
        self._cleanup_part(f"{label}.socket-close", listener.server_close)

    def _register_agent(self, policy, name, database=None):
        Agent = _load_agent()
        agent = Agent(self._argv(policy, name, database), self.artifacts, name + "-" + self.token)
        state = {"receipt": None, "name": name}
        self.addCleanup(self._cleanup_agent, agent, state)
        return agent, state

    def _agent_receipt_failures(self, receipt):
        failures = []
        if not receipt.get("reply", {}).get("ok"):
            failures.append("public Agent close failed")
        if receipt.get("exit") != 0:
            failures.append("Agent did not exit naturally")
        if receipt.get("fallback") is not None or receipt.get("errors"):
            failures.append("Agent cleanup reported fallback/errors")
        for field in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"):
            if not receipt.get(field):
                failures.append(f"Agent cleanup did not confirm {field}")
        return failures

    def _sanitized_receipt(self, receipt):
        return {
            "replyOk": bool(receipt.get("reply", {}).get("ok")),
            "exit": receipt.get("exit"),
            "elapsed": receipt.get("elapsed"),
            "fallback": receipt.get("fallback") is not None,
            "errorCount": len(receipt.get("errors", [])),
            "reaped": bool(receipt.get("reaped")),
            "readerStopped": bool(receipt.get("readerStopped")),
            "stdinClosed": bool(receipt.get("stdinClosed")),
            "stdoutClosed": bool(receipt.get("stdoutClosed")),
        }

    def _close_agent(self, agent, state):
        if state["receipt"] is not None:
            return
        failures = []
        try:
            receipt = agent.close()
        except BaseException as error:
            receipt = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__}")
        state["receipt"] = receipt
        self.observed["cleanup"].append({"agent": state["name"], "receipt": self._sanitized_receipt(receipt)})
        failures.extend(self._agent_receipt_failures(receipt))
        try:
            self._save()
        except BaseException as error:
            failures.append(f"Agent cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _cleanup_agent(self, agent, state):
        self._close_agent(agent, state)

    def _send(self, agent, case, operation, fields=None, deadline=None):
        request_fields = fields or {}
        try:
            reply = agent.send(operation, _deadline=deadline, **request_fields)
        except BaseException as error:
            reply = {"transportError": type(error).__name__}
            case.setdefault("operations", []).append({"operation": operation, "fields": request_fields, "reply": reply})
            try:
                self._save()
            except BaseException as capture_error:
                case.setdefault("captureErrors", []).append(type(capture_error).__name__)
            raise
        case.setdefault("operations", []).append({"operation": operation, "fields": request_fields, "reply": reply})
        self._save()
        return reply

    def _history(self, agent, case, session):
        reply = self._send(agent, case, "session.history", {"sessionID": session})
        history = reply.get("result") if reply.get("ok") else None
        case.setdefault("historyReplies", []).append(reply)
        case["history"] = history
        self._save()
        return reply, history

    def _enabled_case(self):
        case = {"operations": [], "historyReplies": []}
        self.observed["cases"]["enabled"] = case
        mcp_before = self._listener_snapshot(self.mcp)
        provider_before = self._listener_snapshot(self.provider)
        agent, state = self._register_agent(self.enabled_policy, "mcp-enabled")
        agent.start()
        session = "mcp-enabled-" + self.token
        created = self._send(agent, case, "session.create", {"sessionID": session})
        prompted = self._send(agent, case, "session.prompt", {"sessionID": session, "itemID": "mcp-enabled-item-" + self.token, "text": "Use MCP echo.", "resume": False})
        resumed = self._send(agent, case, "session.resume", {"sessionID": session})
        deadline = time.monotonic() + 20
        history_reply = None
        history = None
        while time.monotonic() < deadline:
            history_reply, history = self._history(agent, case, session)
            if history is not None and any(message.get("role") == "assistant" and message.get("content") == ASSISTANT_ALLOWED for message in history.get("messages", [])):
                break
            time.sleep(0.05)
        mcp_after = self._listener_snapshot(self.mcp)
        provider_after = self._listener_snapshot(self.provider)
        case.update({"sessionID": session, "created": created, "prompted": prompted, "resumed": resumed, "historyReply": history_reply, "history": history, "mcpBefore": mcp_before, "mcpAfter": mcp_after, "providerBefore": provider_before, "providerAfter": provider_after})
        self._save()
        self._close_agent(agent, state)
        case["mcpAfterClose"] = self._listener_snapshot(self.mcp)
        case["providerAfterClose"] = self._listener_snapshot(self.provider)
        self._save()
        return case

    def _disabled_case(self):
        case = {"operations": [], "historyReplies": []}
        self.observed["cases"]["disabled"] = case
        mcp_before = self._listener_snapshot(self.mcp)
        provider_before = self._listener_snapshot(self.provider)
        agent, state = self._register_agent(self.disabled_policy, "mcp-disabled")
        agent.start()
        session = "mcp-disabled-" + self.token
        created = self._send(agent, case, "session.create", {"sessionID": session})
        prompted = self._send(agent, case, "session.prompt", {"sessionID": session, "itemID": "mcp-disabled-item-" + self.token, "text": "Use MCP echo.", "resume": False})
        resumed = self._send(agent, case, "session.resume", {"sessionID": session})
        deadline = time.monotonic() + 20
        history_reply = None
        history = None
        while time.monotonic() < deadline:
            history_reply, history = self._history(agent, case, session)
            if history is not None and any(message.get("role") == "assistant" and message.get("content") == ASSISTANT_DISABLED for message in history.get("messages", [])):
                break
            time.sleep(0.05)
        case.update({"sessionID": session, "created": created, "prompted": prompted, "resumed": resumed, "historyReply": history_reply, "history": history, "mcpBefore": mcp_before, "mcpAfter": self._listener_snapshot(self.mcp), "providerBefore": provider_before, "providerAfter": self._listener_snapshot(self.provider)})
        self._save()
        self._close_agent(agent, state)
        case["mcpAfterClose"] = self._listener_snapshot(self.mcp)
        case["providerAfterClose"] = self._listener_snapshot(self.provider)
        self._save()
        return case

    def _invalid_policy_case(self):
        case = {"variants": {}}
        self.observed["cases"]["invalidPolicy"] = case
        missing_policy = self.artifacts / ("mcp-missing-" + self.token + ".json")
        for label, policy_path in (("malformed", self.invalid_policy), ("unreadable", missing_policy)):
            variant = {"mcpBefore": self._listener_snapshot(self.mcp), "providerBefore": self._listener_snapshot(self.provider)}
            case["variants"][label] = variant
            try:
                completed = subprocess.run(self._argv(policy_path, "mcp-invalid-" + label), capture_output=True, text=True, timeout=10, check=False)
                ready = False
                for line in completed.stdout.splitlines():
                    if not line.startswith("{"):
                        continue
                    try:
                        ready = ready or json.loads(line).get("event") == "ready"
                    except json.JSONDecodeError:
                        continue
                variant["startup"] = {"exitCode": completed.returncode, "stderrInvalidArguments": "error: INVALID_ARGUMENTS" in completed.stderr, "readyEvent": ready}
            except BaseException as error:
                variant["startup"] = {"operationError": type(error).__name__}
            variant["mcpAfter"] = self._listener_snapshot(self.mcp)
            variant["providerAfter"] = self._listener_snapshot(self.provider)
            self._save()
        self._save()
        return case

    def test_mcp_policy_allow_deny_and_invalid_config(self):
        enabled = self._enabled_case()
        disabled = self._disabled_case()
        invalid = self._invalid_policy_case()
        fixture_after = self._fixture_state()
        policy_after = self._policy_snapshot()
        self.observed["fixtureAfter"] = fixture_after
        self.observed["policyAfter"] = policy_after
        self.observed["listenersFinal"] = {"mcp": self._listener_snapshot(self.mcp), "provider": self._listener_snapshot(self.provider)}
        self._save()

        self.assertTrue(enabled["created"].get("ok"))
        self.assertTrue(enabled["prompted"].get("ok"))
        self.assertTrue(enabled["resumed"].get("ok"))
        self.assertIn("result", enabled["resumed"])
        self.assertIsNone(enabled["resumed"]["result"])
        enabled_history = enabled["history"]
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == ASSISTANT_ALLOWED for message in enabled_history.get("messages", [])))
        enabled_mcp_requests = enabled["mcpAfter"]["requests"][len(enabled["mcpBefore"]["requests"]):]
        enabled_methods = [request["method"] for request in enabled_mcp_requests]
        for method in ("initialize", "notifications/initialized", "tools/list", "tools/call"):
            self.assertEqual(enabled_methods.count(method), 1)
        calls = [request for request in enabled_mcp_requests if request["method"] == "tools/call"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["params"].get("name"), "echo")
        self.assertEqual(calls[0]["params"].get("arguments"), {"message": "MCP_ALLOWED"})
        self.assertTrue(enabled_mcp_requests)
        self.assertGreater(enabled["mcpAfter"]["accepts"], enabled["mcpBefore"]["accepts"])
        self.assertTrue(all(request["path"] == "/mcp" for request in enabled_mcp_requests))
        self.assertEqual(sum(request["method"] == "DELETE" for request in enabled["mcpAfterClose"]["requests"]), 1)
        enabled_delete = [request for request in enabled["mcpAfterClose"]["requests"] if request["method"] == "DELETE"]
        self.assertEqual(len(enabled_delete), 1)
        self.assertTrue(enabled_delete[0]["sessionMatches"])
        enabled_provider_requests = enabled["providerAfter"]["requests"][len(enabled["providerBefore"]["requests"]):]
        self.assertEqual(len(enabled_provider_requests), 2)
        self.assertTrue(all(request["path"] == "/v1/chat/completions" for request in enabled_provider_requests))
        self.assertIn("echo_echo", enabled_provider_requests[0]["toolNames"])
        self.assertTrue(any(tool.get("function", {}).get("name") == "echo_echo" for tool in enabled_provider_requests[0]["tools"]))
        self.assertIn(MCP_INSTRUCTIONS, json.dumps({"messages": enabled_provider_requests[0]["messages"], "instructions": enabled_provider_requests[0]["instructions"]}, ensure_ascii=False))
        continuation_messages = enabled_provider_requests[1]["messages"]
        continuation_call = next(call for message in continuation_messages for call in message.get("tool_calls", []) if call.get("id") == MCP_CALL_ID)
        continuation_tool_result = next(message for message in continuation_messages if message.get("role") == "tool" and message.get("tool_call_id") == MCP_CALL_ID)
        self.assertEqual(continuation_call.get("function", {}).get("name"), "echo_echo")
        self.assertEqual(json.loads(continuation_call.get("function", {}).get("arguments", "{}")), {"message": "MCP_ALLOWED"})
        self.assertEqual(continuation_tool_result.get("content"), "Echo: MCP_ALLOWED")
        history_messages = enabled_history.get("messages", [])
        history_call = next(call for message in history_messages for call in message.get("tool_calls", []) if call.get("id") == MCP_CALL_ID)
        history_tool_result = next(message for message in history_messages if message.get("role") == "tool" and message.get("tool_call_id") == MCP_CALL_ID)
        self.assertEqual(history_call.get("function", {}).get("name"), "echo_echo")
        self.assertEqual(json.loads(history_call.get("function", {}).get("arguments", "{}")), {"message": "MCP_ALLOWED"})
        self.assertEqual(history_tool_result.get("content"), "Echo: MCP_ALLOWED")
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == ASSISTANT_ALLOWED for message in enabled_history.get("messages", [])))
        self.assertEqual(enabled["mcpAfterClose"]["requests"][-1]["method"], "DELETE")
        close_mcp_requests = enabled["mcpAfterClose"]["requests"][len(enabled["mcpAfter"]["requests"]):]
        self.assertLessEqual(len(close_mcp_requests), 1)
        self.assertTrue(all(request["method"] == "DELETE" for request in close_mcp_requests))

        self.assertTrue(disabled["created"].get("ok"))
        self.assertTrue(disabled["prompted"].get("ok"))
        self.assertTrue(disabled["resumed"].get("ok"))
        disabled_history = disabled["history"]
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == ASSISTANT_DISABLED for message in disabled_history.get("messages", [])))
        self.assertEqual(len(disabled["mcpAfter"]["requests"]) - len(disabled["mcpBefore"]["requests"]), 0)
        self.assertEqual(disabled["mcpAfter"]["accepts"], disabled["mcpBefore"]["accepts"])
        self.assertEqual(disabled["mcpAfter"]["requests"], disabled["mcpBefore"]["requests"])
        self.assertEqual(disabled["mcpAfterClose"]["accepts"], disabled["mcpBefore"]["accepts"])
        self.assertEqual(disabled["mcpAfterClose"]["requests"], disabled["mcpBefore"]["requests"])
        disabled_provider_requests = disabled["providerAfter"]["requests"][len(disabled["providerBefore"]["requests"]):]
        self.assertEqual(len(disabled_provider_requests), 1)
        self.assertEqual(disabled_provider_requests[0]["path"], "/v1/chat/completions")
        self.assertNotIn("echo_echo", disabled_provider_requests[0]["toolNames"])
        self.assertFalse(any(tool.get("function", {}).get("name") == "echo_echo" for tool in disabled_provider_requests[0].get("tools", [])))
        self.assertNotIn(MCP_INSTRUCTIONS, json.dumps({"messages": disabled_provider_requests[0]["messages"], "instructions": disabled_provider_requests[0]["instructions"]}, ensure_ascii=False))
        self.assertFalse(any(message.get("role") == "tool" for message in disabled_provider_requests[0]["messages"]))
        self.assertFalse(any(message.get("role") == "tool" for message in disabled_history.get("messages", [])))

        for variant in invalid["variants"].values():
            self.assertEqual(variant["startup"].get("exitCode"), 2)
            self.assertTrue(variant["startup"].get("stderrInvalidArguments"))
            self.assertFalse(variant["startup"].get("readyEvent"))
            self.assertEqual(variant["mcpAfter"]["accepts"], variant["mcpBefore"]["accepts"])
            self.assertEqual(variant["mcpAfter"]["requests"], variant["mcpBefore"]["requests"])
            self.assertEqual(variant["providerAfter"]["accepts"], variant["providerBefore"]["accepts"])
            self.assertEqual(variant["providerAfter"]["requests"], variant["providerBefore"]["requests"])
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])
        self.assertEqual(policy_after, self.observed["policyBefore"])

    def tearDown(self):
        self._save()


if __name__ == "__main__":
    unittest.main()
