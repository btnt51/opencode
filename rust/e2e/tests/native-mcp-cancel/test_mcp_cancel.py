"""Public JSONL coverage for cancelling an in-flight MCP tool call."""

from __future__ import annotations

import errno
import hashlib
import http.server
import importlib.util
import json
import os
import select
import socket
import threading
import time
import unittest
import uuid
from pathlib import Path


MCP_INSTRUCTIONS = "Use echo_echo to call echo with MCANCEL_ALLOWED."
PROVIDER_TOOL_CALL_ID = "call-mcp-cancel-echo"
NEXT_TEXT = "MCP_NEXT_DONE"
ECHO_INPUT = "MCANCEL_ALLOWED"


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_mcp_cancel_transport", transport)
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


class _MCPListener(_Listener):
    def __init__(self):
        self.pending_call_started = threading.Event()
        self.pending_call_closed = threading.Event()
        self.cancellation_received = threading.Event()
        self.worker_stopped = threading.Event()
        self.release_gate = threading.Event()
        self.session_ordinals = {}
        self.next_session_ordinal = 0
        self.active_call = None
        self.pending_witness = None
        self.cancellation = None
        self.worker_state = None
        super().__init__(_MCPHandler)

    def new_session(self):
        with self.lock:
            self.next_session_ordinal += 1
            ordinal = self.next_session_ordinal
            session_id = f"mcp-cancel-synthetic-{ordinal}"
            self.session_ordinals[session_id] = ordinal
        return session_id, ordinal

    def record_call_received(self, request_id, params, session_id, session_ordinal):
        with self.lock:
            self.active_call = {
                "requestID": request_id,
                "requestIDType": type(request_id).__name__,
                "params": params,
                "sessionID": session_id,
                "sessionOrdinal": session_ordinal,
                "receivedAtMonotonic": time.monotonic(),
            }
            self.worker_state = {"startedAtMonotonic": self.active_call["receivedAtMonotonic"], "cancelled": False, "stopped": False, "successSent": False}

    def record_cancellation(self, body, session_matches):
        params = body.get("params")
        actual = params.get("requestId") if isinstance(params, dict) else None
        with self.lock:
            active = self.active_call
            value_matches = active is not None and actual == active["requestID"]
            type_matches = active is not None and type(actual) is type(active["requestID"])
            observed = {
                "jsonrpcValid": body.get("jsonrpc") == "2.0",
                "methodValid": body.get("method") == "notifications/cancelled",
                "noOwnID": "id" not in body,
                "requestIdValueMatches": value_matches,
                "requestIdTypeMatches": type_matches,
                "requestIdType": type(actual).__name__,
                "sessionMatches": session_matches,
                "sessionOrdinal": active.get("sessionOrdinal") if active else None,
                "receivedAtMonotonic": time.monotonic(),
                "workerStopped": False,
                "successSent": False,
            }
            if value_matches and type_matches and session_matches and observed["noOwnID"] and observed["jsonrpcValid"]:
                observed["workerStopRequestedAtMonotonic"] = time.monotonic()
                self.worker_state.update({"cancelled": True, "stopped": True, "stoppedAtMonotonic": observed["workerStopRequestedAtMonotonic"], "successSent": False})
                observed["workerStopped"] = True
                self.worker_stopped.set()
            self.cancellation = observed
        self.cancellation_received.set()
        return observed

    def record_pending_close(self, kind, request_id, params):
        with self.lock:
            if self.pending_witness is None:
                self.pending_witness = {
                    "kind": kind,
                    "method": "tools/call",
                    "requestIDType": type(request_id).__name__,
                    "toolName": params.get("name"),
                    "arguments": params.get("arguments"),
                    "sessionOrdinal": self.active_call.get("sessionOrdinal") if self.active_call else None,
                    "callReceivedAtMonotonic": self.active_call["receivedAtMonotonic"] if self.active_call else None,
                    "atMonotonic": time.monotonic(),
                    "requestCount": len(self.requests),
                    "toolCallCount": sum(item.get("method") == "tools/call" for item in self.requests),
                    "cancellationCount": sum(item.get("method") == "notifications/cancelled" for item in self.requests),
                    "gateOpen": self.release_gate.is_set(),
                }
        self.pending_call_closed.set()


class _MCPHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def _record(self, method, params=None, request_id=None):
        session_id = self.headers.get("Mcp-Session-Id")
        with self.server.lock:
            session_ordinal = self.server.session_ordinals.get(session_id)
            record = {
                "method": method,
                "requestID": request_id,
                "params": params,
                "path": self.path,
                "sessionMatches": session_id is None if method == "initialize" else session_ordinal is not None,
                "sessionOrdinal": session_ordinal,
            }
            self.server.requests.append(record)
        return record

    def _json(self, payload, status=200, session_id=None):
        wire = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(wire)))
        if session_id is not None:
            self.send_header("Mcp-Session-Id", session_id)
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
            request_record = self._record(method, None if method == "notifications/cancelled" else params, request_id)
            if method == "initialize":
                session_id, ordinal = self.server.new_session()
                with self.server.lock:
                    request_record.update({"sessionMatches": True, "sessionOrdinal": ordinal})
                self._json({"jsonrpc": "2.0", "id": request_id, "result": {
                    "protocolVersion": params.get("protocolVersion"),
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "echo", "version": "1"},
                    "instructions": MCP_INSTRUCTIONS,
                }}, session_id=session_id)
                return
            if method == "notifications/initialized":
                self.send_response(202)
                self.send_header("Mcp-Session-Id", self.headers.get("Mcp-Session-Id", ""))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if method == "notifications/cancelled":
                cancellation = self.server.record_cancellation(body, self.headers.get("Mcp-Session-Id") == (self.server.active_call or {}).get("sessionID"))
                self.send_response(202)
                self.send_header("Mcp-Session-Id", self.headers.get("Mcp-Session-Id", ""))
                self.send_header("Content-Length", "0")
                self.end_headers()
                self.wfile.flush()
                with self.server.lock:
                    cancellation["responseStatus"] = 202
                    cancellation["responseBodyBytes"] = 0
                    if self.server.cancellation is not None:
                        self.server.cancellation["responseFlushedAtMonotonic"] = time.monotonic()
                        self.server.cancellation.update(cancellation)
                    request_record.update({key: value for key, value in cancellation.items() if key != "receivedAtMonotonic"})
                return
            if method == "tools/list":
                self._json({"jsonrpc": "2.0", "id": request_id, "result": {"tools": [{
                    "name": "echo",
                    "description": "Echo the supplied message.",
                    "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]},
                }] }}, session_id=self.headers.get("Mcp-Session-Id"))
                return
            if method == "tools/call":
                session_id = self.headers.get("Mcp-Session-Id")
                self.server.record_call_received(request_id, params, session_id, self.server.session_ordinals.get(session_id))
                self._hold_tool_call(request_id, params, session_id)
                return
            self._json({"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "Method not found"}}, status=404)
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1

    def _hold_tool_call(self, request_id, params, session_id):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Mcp-Session-Id", session_id or "")
        self.end_headers()
        comment = b": pending\n\n"
        self.wfile.write(f"{len(comment):X}\r\n".encode() + comment + b"\r\n")
        self.wfile.flush()
        with self.server.lock:
            self.server.worker_state["headersFlushedAtMonotonic"] = time.monotonic()
        self.server.pending_call_started.set()
        self._wait_for_post_close_or_cleanup(request_id, params)

    def _wait_for_post_close_or_cleanup(self, request_id, params):
        while not self.server.release_gate.is_set():
            try:
                readable, _, exceptional = select.select([self.connection], [], [self.connection], 0.02)
            except OSError as error:
                self.server.record_pending_close("reset" if error.errno == errno.ECONNRESET else "unexpected-error", request_id, params)
                return
            if exceptional:
                error = self.connection.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                self.server.record_pending_close("reset" if error == errno.ECONNRESET else "unexpected-error", request_id, params)
                return
            if not readable:
                continue
            try:
                pending = self.connection.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
            except BlockingIOError:
                continue
            except OSError as error:
                self.server.record_pending_close("reset" if error.errno == errno.ECONNRESET else "unexpected-error", request_id, params)
                return
            if not pending:
                self.server.record_pending_close("eof", request_id, params)
                return
        result = {"content": [{"type": "text", "text": "Echo: " + str(params.get("arguments", {}).get("message"))}], "isError": False}
        wire = b"data: " + json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}).encode() + b"\n\n"
        try:
            self.wfile.write(f"{len(wire):X}\r\n".encode() + wire + b"\r\n0\r\n\r\n")
            self.wfile.flush()
        except OSError:
            return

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
            latest_user = next((message.get("content", "") for message in reversed(messages) if message.get("role") == "user"), "")
            with self.server.lock:
                self.server.requests.append({"path": self.path, "model": body.get("model"), "toolNames": tool_names, "messages": messages, "latestUser": latest_user})
            if "NEXT" in str(latest_user):
                delta = {"role": "assistant", "content": NEXT_TEXT}
                finish = "stop"
            else:
                delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": PROVIDER_TOOL_CALL_ID, "type": "function", "function": {"name": "echo_echo", "arguments": json.dumps({"message": ECHO_INPUT})}}]}
                finish = "tool_calls"
            chunk = {"id": "mcp-cancel-provider", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "policy-model"), "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
            terminal = {"id": "mcp-cancel-provider", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "policy-model"), "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]}
            wire = b"data: " + json.dumps(chunk).encode() + b"\n\n" + b"data: " + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(wire)))
            self.end_headers()
            self.wfile.write(wire)
            self.wfile.flush()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


class MCPProviderCancelTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_MCP_CANCEL_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_MCP_CANCEL_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_MCP_CANCEL_RUST_BIN"]
        self.bun = os.environ["ROOT_MCP_CANCEL_BUN"]
        self.host = os.environ["ROOT_MCP_CANCEL_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("mcp-cancel-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "mcp-cancel-evidence.json"
        self.enabled_policy = self.artifacts / ("mcp-cancel-policy-" + self.token + ".json")
        self.enabled_policy.write_text(json.dumps({"enabled": True, "allow": ["echo"]}), encoding="utf-8")
        self.permission_path = self.artifacts / ("mcp-cancel-permissions-" + self.token + ".json")
        self.permission_path.write_text(json.dumps({"projectID": "p", "agentRules": [{"action": "echo_echo", "resource": "*", "effect": "allow"}]}), encoding="utf-8")
        self.observed = {"fixtureBefore": None, "profileBefore": self._profile_state(), "case": {"operations": [], "provider": {}, "mcp": {}, "cleanup": []}}
        self.addCleanup(self._save)
        self._save()

        self.provider = _Listener(_ProviderHandler)
        self.provider_state = {"started": False}
        self.addCleanup(self._close_listener, "provider", self.provider)
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.addCleanup(self._join_listener, "provider", self.provider, self.provider_thread)
        self.addCleanup(self._shutdown_listener, "provider", self.provider, self.provider_state)
        self.provider_thread.start()
        self.provider_state["started"] = True

        self.mcp = _MCPListener()
        self.mcp_state = {"started": False}
        self.addCleanup(self._close_listener, "mcp", self.mcp)
        self.mcp_thread = threading.Thread(target=self.mcp.serve_forever, daemon=True)
        self.addCleanup(self._join_listener, "mcp", self.mcp, self.mcp_thread)
        self.addCleanup(self._shutdown_listener, "mcp", self.mcp, self.mcp_state)
        self.mcp_thread.start()
        self.mcp_state["started"] = True
        self.addCleanup(self._release_mcp_gate)

        config = {"mcp": {"servers": {"echo": {"type": "remote", "url": f"http://127.0.0.1:{self.mcp.server_address[1]}/mcp", "oauth": False, "codemode": False, "protocol": "legacy", "timeout": {"execution": 2000}}}}}
        (self.root / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
        self.observed["fixtureBefore"] = self._fixture_state()
        self.observed["profileBefore"] = self._profile_state()
        self.observed["case"]["listeners"] = {"providerPort": self.provider.server_address[1], "mcpPort": self.mcp.server_address[1]}
        self._save()
        Agent = _load_agent()
        self.agent = Agent(self._argv(), self.artifacts, "mcp-cancel-" + self.token)
        self.agent_state = {"receipt": None}
        self.addCleanup(self._cleanup_agent)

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

    def _profile_state(self):
        return {path.name: {"bytesLength": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in (self.enabled_policy, self.permission_path) if path.exists()}

    def _argv(self):
        return [
            self.binary, "agent", "--db", str(self.database_root / "mcp-cancel.db"), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1", "--model", "policy-model",
            "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--instructions", "v2",
            "--tool-policy", "auto", "--permission-config", str(self.permission_path), "--mcp-policy", str(self.enabled_policy),
        ]

    def _listener_snapshot(self, listener):
        with listener.lock:
            result = {"accepts": listener.accepts, "requests": list(listener.requests), "activeHandlers": listener.active_handlers}
            if hasattr(listener, "pending_witness"):
                result["pendingWitness"] = listener.pending_witness
                result["cancellation"] = dict(listener.cancellation) if listener.cancellation else None
                result["workerState"] = dict(listener.worker_state) if listener.worker_state else None
                result["activeCall"] = {"requestIDType": listener.active_call["requestIDType"], "sessionOrdinal": listener.active_call["sessionOrdinal"], "receivedAtMonotonic": listener.active_call["receivedAtMonotonic"]} if listener.active_call else None
            return result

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

    def _close_agent(self):
        if self.agent_state["receipt"] is not None:
            return
        failures = []
        try:
            receipt = self.agent.close()
        except BaseException as error:
            receipt = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__}")
        self.agent_state["receipt"] = receipt
        self.observed["case"]["cleanup"].append({"agent": {"replyOk": bool(receipt.get("reply", {}).get("ok")), "exit": receipt.get("exit"), "fallback": receipt.get("fallback") is not None, "errorCount": len(receipt.get("errors", [])), "reaped": bool(receipt.get("reaped")), "readerStopped": bool(receipt.get("readerStopped")), "stdinClosed": bool(receipt.get("stdinClosed")), "stdoutClosed": bool(receipt.get("stdoutClosed"))}})
        failures.extend(self._agent_receipt_failures(receipt))
        try:
            self._save()
        except BaseException as error:
            failures.append(f"Agent cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _cleanup_agent(self):
        self._close_agent()

    def _cleanup_part(self, label, action):
        outcome = {"part": label, "ok": True}
        try:
            action()
        except BaseException as error:
            outcome.update({"ok": False, "error": type(error).__name__})
        self.observed["case"]["cleanup"].append(outcome)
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

    def _close_listener(self, label, listener):
        self._cleanup_part(f"{label}.socket-close", listener.server_close)

    def _release_mcp_gate(self):
        self.mcp.release_gate.set()
        self.observed["case"]["cleanup"].append({"mcpGateReleased": True})
        self._save()

    def _send(self, operation, fields=None, deadline=None):
        request_fields = fields or {}
        try:
            reply = self.agent.send(operation, _deadline=deadline, **request_fields)
        except BaseException as error:
            self.observed["case"]["operations"].append({"operation": operation, "fields": request_fields, "reply": {"transportError": type(error).__name__}})
            try:
                self._save()
            except BaseException as capture_error:
                self.observed["case"].setdefault("captureErrors", []).append(type(capture_error).__name__)
            raise
        self.observed["case"]["operations"].append({"operation": operation, "fields": request_fields, "reply": reply})
        self._save()
        return reply

    def _history(self, session):
        reply = self._send("session.history", {"sessionID": session})
        history = reply.get("result") if reply.get("ok") else None
        case = self.observed["case"]
        case.setdefault("historyReplies", []).append(reply)
        case["history"] = history
        self._save()
        return reply, history

    def _wait_public_event(self, event_name, session, item, start, timeout=2):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = next((entry["frame"] for entry in self.agent.frames[start:] if entry["frame"].get("event") == event_name and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == item), None)
            if result is not None:
                return result
            time.sleep(0.02)
        return next((entry["frame"] for entry in self.agent.frames[start:] if entry["frame"].get("event") == event_name and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == item), None)

    def _wait_history_text(self, session, text, timeout=15):
        deadline = time.monotonic() + timeout
        latest_reply = None
        latest = None
        while time.monotonic() < deadline:
            latest_reply, latest = self._history(session)
            if latest is not None and any(message.get("role") == "assistant" and message.get("content") == text for message in latest.get("messages", [])):
                break
            time.sleep(0.05)
        return latest_reply, latest

    def _provider_snapshot(self):
        return self._listener_snapshot(self.provider)

    def test_cancel_pending_mcp_call_and_continue_next_item(self):
        self.agent.start()
        session = "mcp-cancel-" + self.token
        first_item = "mcp-cancel-first-" + self.token
        next_item = "mcp-cancel-next-" + self.token
        case = self.observed["case"]
        case.update({"sessionID": session, "firstItemID": first_item, "nextItemID": next_item})
        created = self._send("session.create", {"sessionID": session})
        frame_start = len(self.agent.frames)
        prompted = self._send("session.prompt", {"sessionID": session, "itemID": first_item, "text": "FIRST", "resume": True})
        pending_call_started = self.mcp.pending_call_started.wait(10)
        with self.mcp.lock:
            pending_call = next((request for request in self.mcp.requests if request.get("method") == "tools/call"), None)
        provider_before_interrupt = self._provider_snapshot()
        mcp_before_interrupt = self._listener_snapshot(self.mcp)
        case.update({"created": created, "prompted": prompted, "pendingCallStarted": pending_call_started, "pendingCall": pending_call, "providerBeforeInterrupt": provider_before_interrupt, "mcpBeforeInterrupt": mcp_before_interrupt})
        self._save()

        interrupt_started = time.monotonic()
        interrupted = self._send("session.interrupt", {"sessionID": session, "awaitSettlement": True}, interrupt_started + 1.5)
        interrupt_completed = time.monotonic()
        witness_ready = self.mcp.pending_call_closed.wait(max(0, interrupt_started + 1.5 - time.monotonic()))
        notification_ready = self.mcp.cancellation_received.wait(max(0, interrupt_started + 1.5 - time.monotonic()))
        worker_stopped = self.mcp.worker_stopped.wait(max(0, interrupt_started + 1.5 - time.monotonic()))
        with self.mcp.lock:
            pending_witness = self.mcp.pending_witness
            request_count_at_witness = pending_witness.get("requestCount") if pending_witness else len(self.mcp.requests)
            tool_call_count_at_witness = pending_witness.get("toolCallCount") if pending_witness else 0
            cancellation_count_before_next = sum(item.get("method") == "notifications/cancelled" for item in self.mcp.requests)
        interrupted_event = self._wait_public_event("execution.interrupted", session, first_item, frame_start)
        first_history_reply, first_history = self._history(session)
        first_last_execution = first_history.get("lastExecution") if first_history else None
        provider_at_witness = self._provider_snapshot()
        mcp_at_witness = self._listener_snapshot(self.mcp)
        cancellation = mcp_at_witness.get("cancellation")
        worker_state = mcp_at_witness.get("workerState")
        case.update({"interruptStartedMonotonic": interrupt_started, "interruptCompletedMonotonic": interrupt_completed, "interruptReply": interrupted, "interruptEvent": interrupted_event, "firstHistoryReply": first_history_reply, "firstHistory": first_history, "firstLastExecution": first_last_execution, "pendingPostWitness": pending_witness, "pendingPostWitnessReady": witness_ready, "notificationReady": notification_ready, "workerStopped": worker_stopped, "notification": cancellation, "workerStateAtWitness": worker_state, "mcpRequestCountAtWitness": request_count_at_witness, "mcpToolCallCountAtWitness": tool_call_count_at_witness, "mcpCancellationCountBeforeNext": cancellation_count_before_next, "providerAtWitness": provider_at_witness, "mcpAtWitness": mcp_at_witness})
        self._save()

        result = interrupted.get("result") or {}
        preflight = {
            "pendingCallStarted": pending_call_started,
            "exactMcpCall": pending_call is not None and pending_call.get("params", {}).get("name") == "echo" and pending_call.get("params", {}).get("arguments") == {"message": ECHO_INPUT},
            "interruptSettled": interrupted.get("ok") is True and result.get("interrupted") is True,
            "actualPostCloseWitness": witness_ready and pending_witness is not None and pending_witness.get("kind") in ("eof", "reset"),
            "gateClosed": pending_witness is not None and not pending_witness.get("gateOpen") and not self.mcp.release_gate.is_set(),
            "afterInterruptStart": pending_witness is not None and pending_witness.get("atMonotonic", 0) >= interrupt_started,
            "withinCallDeadline": pending_witness is not None and 0 <= pending_witness.get("atMonotonic", 99) - pending_witness.get("callReceivedAtMonotonic", 0) < 1.5,
            "oneMatchingNotification": notification_ready and cancellation is not None and cancellation.get("jsonrpcValid") and cancellation.get("methodValid") and cancellation.get("noOwnID") and cancellation.get("requestIdValueMatches") and cancellation.get("requestIdTypeMatches") and cancellation.get("sessionMatches") and cancellation.get("responseStatus") == 202 and cancellation.get("responseBodyBytes") == 0 and cancellation.get("responseFlushedAtMonotonic") is not None and cancellation_count_before_next == 1,
            "notificationAfterInterrupt": cancellation is not None and cancellation.get("receivedAtMonotonic", 0) >= interrupt_started,
            "notificationFlushCaptured": cancellation is not None and cancellation.get("responseFlushedAtMonotonic", 0) >= cancellation.get("receivedAtMonotonic", 1),
            "workerStoppedWithoutSuccess": worker_stopped and worker_state is not None and worker_state.get("cancelled") and worker_state.get("stopped") and not worker_state.get("successSent") and cancellation is not None and not cancellation.get("successSent"),
            "workerStopTimeCaptured": worker_state is not None and worker_state.get("stoppedAtMonotonic", 0) >= interrupt_started,
            "oneProviderRequest": len(provider_at_witness["requests"]) == 1,
            "oneMcpCall": tool_call_count_at_witness == 1,
            "userInterruption": interrupted_event is not None and interrupted_event.get("reason") == "user" and first_last_execution is not None and first_last_execution.get("itemID") == first_item and first_last_execution.get("status") == "interrupted" and first_last_execution.get("reason") == "user",
        }
        case["preflight"] = preflight
        self._save()
        if not all(preflight.values()):
            self.fail("pending MCP POST did not pass the interrupt close-witness checks; NEXT was not issued")

        next_prompt = self._send("session.prompt", {"sessionID": session, "itemID": next_item, "text": "NEXT", "resume": True})
        next_history_reply, next_history = self._wait_history_text(session, NEXT_TEXT)
        next_completed = self._wait_public_event("execution.completed", session, next_item, frame_start)
        terminal_history_reply, terminal_history = (self._history(session)
                                                    if next_completed is not None else (None, None))
        first_completed = [entry["frame"] for entry in self.agent.frames[frame_start:] if entry["frame"].get("event") == "execution.completed" and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == first_item]
        retry_scheduled = [entry["frame"] for entry in self.agent.frames[frame_start:] if entry["frame"].get("event") == "retry.scheduled" and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == first_item]
        aborted_first_rows = [message for message in first_history.get("messages", []) if message.get("role") == "tool" and message.get("name") == "echo_echo" and message.get("tool_call_id") == PROVIDER_TOOL_CALL_ID]
        aborted_next_rows = [message for message in next_history.get("messages", []) if message.get("role") == "tool" and message.get("name") == "echo_echo" and message.get("tool_call_id") == PROVIDER_TOOL_CALL_ID]
        terminal_messages = terminal_history.get("messages", []) if terminal_history else []
        aborted_terminal_rows = [message for message in terminal_messages if message.get("role") == "tool" and message.get("name") == "echo_echo" and message.get("tool_call_id") == PROVIDER_TOOL_CALL_ID]
        next_last_execution = terminal_history.get("lastExecution") if terminal_history else None
        provider_after_next = self._provider_snapshot()
        mcp_after_next = self._listener_snapshot(self.mcp)
        case.update({"nextPrompt": next_prompt, "nextHistoryReply": next_history_reply, "nextHistory": next_history, "nextCompletedEvent": next_completed, "terminalHistoryReply": terminal_history_reply, "terminalHistory": terminal_history, "firstCompletedEvents": first_completed, "retryScheduledForFirstItem": retry_scheduled, "abortedFirstRows": aborted_first_rows, "abortedNextRows": aborted_next_rows, "abortedTerminalRows": aborted_terminal_rows, "nextLastExecution": next_last_execution, "providerAfterNext": provider_after_next, "mcpAfterNext": mcp_after_next})
        self._save()

        self._close_agent()
        provider_after_close = self._provider_snapshot()
        mcp_after_close = self._listener_snapshot(self.mcp)
        fixture_after = self._fixture_state()
        profile_after = self._profile_state()
        case.update({"providerAfterClose": provider_after_close, "mcpAfterClose": mcp_after_close})
        self.observed["fixtureAfter"] = fixture_after
        self.observed["profileAfter"] = profile_after
        self._save()

        self.assertTrue(created.get("ok"))
        self.assertTrue(prompted.get("ok"))
        self.assertTrue(pending_call_started)
        self.assertIsNotNone(pending_call)
        self.assertEqual(pending_call["params"].get("name"), "echo")
        self.assertEqual(pending_call["params"].get("arguments"), {"message": ECHO_INPUT})
        self.assertTrue(interrupted.get("ok"))
        self.assertTrue(result.get("interrupted"))
        self.assertTrue(witness_ready)
        self.assertIn(pending_witness.get("kind"), ("eof", "reset"))
        self.assertFalse(pending_witness.get("gateOpen"))
        self.assertGreaterEqual(pending_witness["atMonotonic"], interrupt_started)
        self.assertLess(pending_witness["atMonotonic"] - pending_witness["callReceivedAtMonotonic"], 1.5)
        self.assertEqual(len(provider_at_witness["requests"]), 1)
        self.assertEqual(tool_call_count_at_witness, 1)
        self.assertIsNotNone(interrupted_event)
        self.assertEqual(interrupted_event.get("reason"), "user")
        self.assertEqual(first_last_execution.get("itemID"), first_item)
        self.assertEqual(first_last_execution.get("status"), "interrupted")
        self.assertEqual(first_last_execution.get("reason"), "user")
        self.assertLessEqual(len(aborted_first_rows), 1)
        self.assertLessEqual(len(aborted_next_rows), 1)
        self.assertEqual(len(aborted_terminal_rows), 1)
        for row in (*aborted_first_rows, *aborted_next_rows, *aborted_terminal_rows):
            self.assertEqual(row.get("status"), "aborted")
            self.assertEqual(row.get("error", {}).get("type"), "aborted")
            self.assertNotIn("Echo: " + ECHO_INPUT, json.dumps(row, ensure_ascii=False))
        for terminal_row in aborted_terminal_rows:
            self.assertEqual(terminal_row.get("tool_call_id"), PROVIDER_TOOL_CALL_ID)
            for previous_row in (*aborted_first_rows, *aborted_next_rows):
                for key in ("id", "tool_call_id", "call_id", "callID"):
                    if key in previous_row:
                        self.assertEqual(terminal_row.get(key), previous_row.get(key))
        self.assertTrue(next_prompt.get("ok"))
        self.assertTrue(next_history_reply.get("ok"))
        self.assertIsNotNone(next_completed)
        self.assertTrue(terminal_history_reply.get("ok"))
        self.assertIsNotNone(terminal_history)
        self.assertEqual(next_completed.get("sessionID"), session)
        self.assertEqual(next_completed.get("itemID"), next_item)
        self.assertEqual(first_completed, [])
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == NEXT_TEXT for message in next_history.get("messages", [])))
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == NEXT_TEXT for message in terminal_history.get("messages", [])))
        self.assertIn("echo_echo", provider_after_next["requests"][0]["toolNames"])
        self.assertEqual(next_last_execution.get("itemID"), next_item)
        self.assertEqual(next_last_execution.get("status"), "completed")
        next_users = [message.get("content") for message in next_history.get("messages", []) if message.get("role") == "user"]
        self.assertIn("FIRST", next_users)
        self.assertIn("NEXT", next_users)
        terminal_users = [message.get("content") for message in terminal_history.get("messages", []) if message.get("role") == "user"]
        self.assertIn("FIRST", terminal_users)
        self.assertIn("NEXT", terminal_users)
        self.assertEqual(len(provider_after_next["requests"]), 2)
        self.assertIn("NEXT", str(provider_after_next["requests"][1]["latestUser"]))
        self.assertEqual(retry_scheduled, [])
        mcp_requests = mcp_after_close["requests"]
        calls = [request for request in mcp_requests if request.get("method") == "tools/call"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].get("sessionOrdinal"), 1)
        self.assertTrue(calls[0].get("sessionMatches"))
        self.assertEqual(pending_call.get("sessionOrdinal"), 1)
        self.assertEqual(pending_witness.get("sessionOrdinal"), 1)
        notifications = [request for request in mcp_after_close["requests"] if request.get("method") == "notifications/cancelled"]
        self.assertEqual(len(notifications), 1)
        self.assertTrue(notifications[0].get("jsonrpcValid"))
        self.assertTrue(notifications[0].get("methodValid"))
        self.assertTrue(notifications[0].get("noOwnID"))
        self.assertTrue(notifications[0].get("requestIdValueMatches"))
        self.assertTrue(notifications[0].get("requestIdTypeMatches"))
        self.assertTrue(notifications[0].get("sessionMatches"))
        self.assertEqual(notifications[0].get("responseStatus"), 202)
        self.assertEqual(notifications[0].get("responseBodyBytes"), 0)
        self.assertEqual(notifications[0].get("sessionOrdinal"), 1)
        initialize = [request for request in mcp_requests if request.get("method") == "initialize"]
        lists = [request for request in mcp_requests if request.get("method") == "tools/list"]
        self.assertEqual(len(initialize), 2)
        self.assertEqual({request.get("sessionOrdinal") for request in initialize}, {1, 2})
        self.assertEqual(len([request for request in lists if request.get("sessionOrdinal") == 1]), 1)
        self.assertEqual(len([request for request in lists if request.get("sessionOrdinal") == 2]), 1)
        deletes = [request for request in mcp_after_close["requests"] if request.get("method") == "DELETE"]
        self.assertEqual(len(deletes), 2)
        self.assertEqual({request.get("sessionOrdinal") for request in deletes}, {1, 2})
        self.assertTrue(all(request.get("sessionMatches") for request in deletes))
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])
        self.assertEqual(profile_after, self.observed["profileBefore"])
        self.assertFalse(self._agent_receipt_failures(self.agent_state["receipt"]))


if __name__ == "__main__":
    unittest.main()
