"""Public MCP HTTP cancellation checks for Agent shutdown."""

import errno
import http.server
import importlib.util
import json
import os
import select
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path


TOOL_INPUT = {"message": "MCP_HTTP_CANCEL_PENDING"}
PROVIDER_TOOL_CALL_ID = "call-http-cancel-echo"


class LoopbackServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class PendingMCPServer(LoopbackServer):
    def __init__(self):
        self.lock = threading.Lock()
        self.next_session = 0
        self.sessions = set()
        self.requests = []
        self.call_started = threading.Event()
        self.delete_received = threading.Event()
        self.post_closed = threading.Event()
        self.delete_closed = threading.Event()
        self.cleanup_requested = threading.Event()
        self.call = None
        self.deletion = None
        self.tool_result_sent = False
        self.delete_response_sent = False
        super().__init__(("127.0.0.1", 0), PendingMCPHandler)

    def new_session(self):
        with self.lock:
            self.next_session += 1
            session_id = "m5-http-cancel-" + str(self.next_session)
            self.sessions.add(session_id)
            return session_id

    def record_request(self, method, request_id=None, params=None, session_id=None):
        with self.lock:
            self.requests.append({"method": method, "requestID": request_id, "params": params,
                                  "sessionID": session_id, "at": time.monotonic()})

    def wait_for_disconnect(self, connection, kind):
        disconnected_as = None
        while not self.cleanup_requested.is_set():
            try:
                readable, _, exceptional = select.select([connection], [], [connection], 0.02)
            except OSError as error:
                disconnected_as = "reset" if error.errno == errno.ECONNRESET else "unexpected"
                break
            if exceptional:
                try:
                    error_code = connection.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                except OSError:
                    error_code = errno.ECONNRESET
                disconnected_as = "reset" if error_code == errno.ECONNRESET else "unexpected"
                break
            if not readable:
                continue
            try:
                pending = connection.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
            except BlockingIOError:
                continue
            except OSError as error:
                disconnected_as = "reset" if error.errno == errno.ECONNRESET else "unexpected"
                break
            if not pending:
                disconnected_as = "eof"
                break
        if self.cleanup_requested.is_set():
            disconnected_as = "cleanup"
        with self.lock:
            record = self.call if kind == "post" else self.deletion
            if record is not None:
                record["disconnect"] = disconnected_as
                record["disconnectedAt"] = time.monotonic()
        (self.post_closed if kind == "post" else self.delete_closed).set()


class PendingMCPHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def read_body(self):
        return self.rfile.read(int(self.headers.get("Content-Length", "0")))

    def send_json(self, payload, session_id=None):
        wire = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(wire)))
        if session_id is not None:
            self.send_header("Mcp-Session-Id", session_id)
        self.end_headers()
        self.wfile.write(wire)
        self.wfile.flush()

    def do_POST(self):
        if self.path != "/mcp":
            self.send_error(404)
            return
        body = json.loads(self.read_body())
        method = body.get("method")
        params = body.get("params")
        request_id = body.get("id")
        session_id = self.headers.get("Mcp-Session-Id")
        self.server.record_request(method, request_id, params, session_id)
        if method == "initialize":
            session_id = self.server.new_session()
            self.send_json({"jsonrpc": "2.0", "id": request_id, "result": {
                "protocolVersion": params.get("protocolVersion"),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "echo", "version": "1"},
            }}, session_id)
            return
        if method == "notifications/initialized":
            self.send_response(202)
            self.send_header("Mcp-Session-Id", session_id or "")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if method == "tools/list":
            self.send_json({"jsonrpc": "2.0", "id": request_id, "result": {"tools": [{
                "name": "echo",
                "description": "Echo the supplied message.",
                "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}},
                                "required": ["message"]},
            }]}}, session_id)
            return
        if method == "tools/call":
            with self.server.lock:
                self.server.call = {
                    "requestID": request_id,
                    "params": params,
                    "sessionID": session_id,
                    "receivedAt": time.monotonic(),
                }
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Mcp-Session-Id", session_id or "")
            self.end_headers()
            comment = b": pending\n\n"
            self.wfile.write(f"{len(comment):X}\r\n".encode("ascii") + comment + b"\r\n")
            self.wfile.flush()
            with self.server.lock:
                self.server.call["headersFlushedAt"] = time.monotonic()
            self.server.call_started.set()
            self.server.wait_for_disconnect(self.connection, "post")
            return
        self.send_json({"jsonrpc": "2.0", "id": request_id,
                        "error": {"code": -32601, "message": "Method not found"}}, session_id=session_id)

    def do_DELETE(self):
        if self.path != "/mcp":
            self.send_error(404)
            return
        self.read_body()
        session_id = self.headers.get("Mcp-Session-Id")
        self.server.record_request("DELETE", session_id=session_id)
        with self.server.lock:
            self.server.deletion = {"sessionID": session_id, "receivedAt": time.monotonic()}
        self.server.delete_received.set()
        self.server.wait_for_disconnect(self.connection, "delete")


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        with self.server.lock:
            self.server.requests.append({"path": self.path, "toolNames": [
                tool.get("function", {}).get("name") for tool in body.get("tools", [])
            ]})
        delta = {"role": "assistant", "tool_calls": [{
            "index": 0,
            "id": PROVIDER_TOOL_CALL_ID,
            "type": "function",
            "function": {"name": "echo_echo", "arguments": json.dumps(TOOL_INPUT)},
        }]}
        model = body.get("model", "mcp-http-cancel-model")
        chunk = {"id": "mcp-http-cancel-provider", "object": "chat.completion.chunk", "created": 1,
                 "model": model, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
        terminal = {"id": "mcp-http-cancel-provider", "object": "chat.completion.chunk", "created": 1,
                    "model": model, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}
        payload = (b"data: " + json.dumps(chunk).encode() + b"\n\n" + b"data: "
                   + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()


class MCPHttpCancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-http-cancel-")
        self.root = Path(self.temp.name).resolve()
        self.agent = None
        self.owned_children = set()
        self.successful = False
        self.mcp = PendingMCPServer()
        self.mcp_thread = threading.Thread(target=self.mcp.serve_forever, daemon=True)
        self.mcp_thread.start()
        self.provider = LoopbackServer(("127.0.0.1", 0), ModelHandler)
        self.provider.lock = threading.Lock()
        self.provider.requests = []
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()

    def tearDown(self):
        if self.agent is not None and not self.successful and self.agent.process is not None:
            if self.agent.process.poll() is None:
                self.owned_children.update(self.descendants(self.agent.process.pid))
            try:
                if self.agent.process.poll() is None:
                    self.agent.process.terminate()
                    self.agent.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    self.agent.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.agent.process.kill()
                    self.agent.process.wait(timeout=3)
            for pid in self.owned_children:
                try:
                    os.kill(pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            alive = list(self.owned_children)
            child_deadline = time.monotonic() + 1
            while time.monotonic() < child_deadline:
                alive = []
                for pid in self.owned_children:
                    try:
                        state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                        if state != "Z":
                            alive.append(pid)
                    except FileNotFoundError:
                        pass
                if not alive:
                    break
                time.sleep(0.02)
            for pid in alive:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.mcp.cleanup_requested.set()
        for server, thread in ((self.mcp, self.mcp_thread), (self.provider, self.provider_thread)):
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
        if self.agent is not None and self.agent.process is not None:
            for stream in (self.agent.process.stdin, self.agent.process.stdout):
                if stream is not None and not stream.closed:
                    stream.close()
            if hasattr(self.agent, "reader"):
                self.agent.reader.join(timeout=2)
            for stream in (self.agent.stdout_file, self.agent.stderr_file):
                if not stream.closed:
                    stream.close()
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return value

    def public_agent_class(self):
        wrapper = Path(__file__).parents[1] / "native-mcp-cancel" / "test_mcp_cancel.py"
        spec = importlib.util.spec_from_file_location("approved_public_mcp_cancel_wrapper", wrapper)
        if spec is None or spec.loader is None:
            raise RuntimeError("approved public Agent wrapper is unavailable")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module._load_agent()

    def wait_server_event(self, event, deadline):
        if not event.wait(max(0, deadline - time.monotonic())):
            self.fail("expected loopback MCP event did not arrive before deadline")

    def wait_agent_frame(self, predicate, deadline):
        while time.monotonic() < deadline:
            for entry in list(self.agent.frames):
                frame = entry.get("frame", {})
                if predicate(frame):
                    return frame
            time.sleep(0.01)
        self.fail("expected public Agent JSONL frame did not arrive before deadline")

    def bridge_profiles(self, tmp):
        profiles = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                profiles.append(path)
        return profiles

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
        found = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in found}
            found.update(children)
            frontier = children
        return found

    def children_gone(self, pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        active.add(pid)
                except FileNotFoundError:
                    pass
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("Agent child processes remained after close")

    def test_close_cancels_pending_remote_mcp_http_call(self):
        workspace, artifacts, tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state = [
            self.root / name for name in
            ("workspace", "artifacts", "tmp", "home", "xdg-config", "xdg-data", "xdg-cache", "xdg-state")
        ]
        for path in (workspace, artifacts, tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state):
            path.mkdir(parents=True, exist_ok=True)
        config = {"mcp": {"servers": {"echo": {
            "type": "remote",
            "url": "http://127.0.0.1:" + str(self.mcp.server_address[1]) + "/mcp",
            "oauth": False,
            "codemode": False,
            "protocol": "legacy",
            "timeout": {"execution": 30000},
        }}}}
        (workspace / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
        permission_file = artifacts / "permissions.json"
        permission_file.write_text(json.dumps({
            "projectID": "mcp-http-cancel",
            "agentRules": [{"action": "echo_echo", "resource": "*", "effect": "allow"}],
        }), encoding="utf-8")
        mcp_policy = artifacts / "mcp-policy.json"
        mcp_policy.write_text(json.dumps({"enabled": True, "allow": ["echo"]}), encoding="utf-8")

        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            binary, "agent", "--db", str(artifacts / "session.sqlite"), "--directory", str(workspace),
            "--base-url", "http://127.0.0.1:" + str(self.provider.server_address[1]) + "/v1",
            "--model", "mcp-http-cancel-model", "--bun", bun, "--host", host,
            "--step-accounting", "logical", "--instructions", "v2", "--tool-policy", "auto",
            "--permission-config", str(permission_file), "--mcp-policy", str(mcp_policy),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_STATE_HOME": str(xdg_state),
            "TMPDIR": str(tmp),
        }
        Agent = self.public_agent_class()
        self.agent = Agent(command, artifacts, "mcp-http-cancel")
        saved_env = os.environ.copy()
        try:
            os.environ.clear()
            os.environ.update(env)
            self.agent.start()
        finally:
            os.environ.clear()
            os.environ.update(saved_env)

        session_id = "mcp-http-cancel-" + uuid.uuid4().hex
        item_id = session_id + "-item"
        created = self.agent.send("session.create", sessionID=session_id)
        self.assertIs(created.get("ok"), True, "Session creation failed")
        prompted = self.agent.send("session.prompt", sessionID=session_id, itemID=item_id,
                                   text="Use echo_echo to call echo with MCP_HTTP_CANCEL_PENDING.", resume=True)
        self.assertIs(prompted.get("ok"), True, "Session prompt was not accepted")
        self.wait_server_event(self.mcp.call_started, time.monotonic() + 10)
        self.assertFalse(self.mcp.post_closed.is_set(), "MCP POST closed before Agent close")
        with self.mcp.lock:
            call = dict(self.mcp.call)
            known_sessions = set(self.mcp.sessions)
        self.assertIsNotNone(call, "MCP tools/call was not recorded")
        self.assertTrue(call["params"].get("name") == "echo", "MCP tools/call target mismatch")
        self.assertTrue(call["params"].get("arguments") == TOOL_INPUT, "MCP tools/call input mismatch")
        self.assertIn(call["sessionID"], known_sessions)
        self.assertFalse(self.mcp.tool_result_sent, "MCP server unexpectedly sent a successful tool result")
        with self.provider.lock:
            self.assertEqual(len(self.provider.requests), 1, "synthetic model call count mismatch")
            self.assertIn("echo_echo", self.provider.requests[0]["toolNames"])

        children = self.descendants(self.agent.process.pid)
        self.owned_children.update(children)
        profiles = self.bridge_profiles(tmp)
        self.assertTrue(profiles, "no bridge profile was observed before close")
        close_started = time.monotonic()
        close_deadline = close_started + 10
        self.agent.process.stdin.write(json.dumps({"id": "close-held", "op": "close"}) + "\n")
        self.agent.process.stdin.flush()
        close_frame = self.wait_agent_frame(lambda frame: frame.get("id") == "close-held", close_deadline)
        self.assertEqual(close_frame, {"id": "close-held", "ok": True, "result": None},
                         "Agent close response mismatch")

        self.wait_server_event(self.mcp.delete_received, close_deadline)
        self.wait_server_event(self.mcp.post_closed, close_deadline)
        self.wait_server_event(self.mcp.delete_closed, close_deadline)
        self.wait_agent_frame(
            lambda frame: frame.get("event") == "execution.interrupted"
            and frame.get("sessionID") == session_id and frame.get("itemID") == item_id
            and frame.get("reason") == "shutdown",
            close_deadline,
        )
        self.assertEqual(self.agent.process.wait(timeout=max(0, close_deadline - time.monotonic())), 0)
        self.agent.reader.join(timeout=max(0, close_deadline - time.monotonic()))
        self.assertFalse(self.agent.reader.is_alive(), "Agent stdout reader did not reach EOF")
        self.assertFalse(self.agent.reader_errors, "Agent stdout reader reported an error")

        with self.mcp.lock:
            call = dict(self.mcp.call)
            deletion = dict(self.mcp.deletion)
            requests = list(self.mcp.requests)
        self.assertIn(call["disconnect"], {"eof", "reset"}, "active MCP POST did not end by EOF/reset")
        self.assertIn(deletion["disconnect"], {"eof", "reset"}, "MCP DELETE did not end by EOF/reset")
        self.assertEqual(deletion["sessionID"], call["sessionID"], "DELETE used a different MCP session ID")
        self.assertGreaterEqual(call["disconnectedAt"], close_started,
                                "active MCP POST closed before close was sent")
        self.assertGreaterEqual(deletion["receivedAt"], close_started,
                                "MCP DELETE arrived before close was sent")
        self.assertGreaterEqual(deletion["disconnectedAt"], close_started,
                                "MCP DELETE closed before close was sent")
        self.assertLessEqual(deletion["disconnectedAt"] - deletion["receivedAt"], 1.5,
                             "MCP DELETE connection remained open beyond 1500 ms")
        self.assertFalse(self.mcp.cleanup_requested.is_set(), "server cleanup occurred before disconnect evidence")
        self.assertFalse(self.mcp.tool_result_sent, "MCP POST yielded a successful tool result")
        self.assertFalse(self.mcp.delete_response_sent, "synthetic server sent a DELETE response")
        methods = [request["method"] for request in requests]
        self.assertEqual(methods.count("tools/call"), 1)
        self.assertEqual(methods.count("DELETE"), 1)

        frames = [entry.get("frame", {}) for entry in self.agent.frames]
        matching_close = [frame for frame in frames if frame.get("id") == "close-held"]
        self.assertEqual(len(matching_close), 1, "Agent emitted duplicate close replies")
        self.assertFalse(any(frame.get("event") == "execution.completed" and frame.get("sessionID") == session_id
                             and frame.get("itemID") == item_id for frame in frames),
                         "held tool execution completed successfully")
        tool_completions = [
            frame for frame in frames
            if frame.get("event") == "tool.completed"
            and frame.get("sessionID") == session_id
            and frame.get("itemID") == item_id
            and frame.get("callID") == PROVIDER_TOOL_CALL_ID
        ]
        self.assertFalse(tool_completions, "held tool call emitted tool.completed")
        with self.provider.lock:
            self.assertEqual(len(self.provider.requests), 1,
                             "held tool execution produced a follow-up model request")
        interruptions = [frame for frame in frames if frame.get("event") == "execution.interrupted"
                         and frame.get("sessionID") == session_id and frame.get("itemID") == item_id
                         and frame.get("reason") == "shutdown"]
        self.assertEqual(len(interruptions), 1, "shutdown interruption was not reported exactly once")

        while time.monotonic() < close_deadline:
            if not self.bridge_profiles(tmp) and all(not profile.exists() for profile in profiles):
                break
            time.sleep(min(0.05, max(0, close_deadline - time.monotonic())))
        self.assertTrue(not self.bridge_profiles(tmp) and all(not profile.exists() for profile in profiles),
                        "bridge profile remained after Agent close")
        self.assertLessEqual(time.monotonic() - close_started, 10, "Agent close cleanup exceeded ten seconds")
        self.children_gone(children, close_deadline)
        total_close_ms = (time.monotonic() - close_started) * 1000
        delete_close_ms = (deletion["disconnectedAt"] - deletion["receivedAt"]) * 1000
        print("MCP close evidence: POST=" + call["disconnect"] + "; DELETE=" + deletion["disconnect"]
              + "; DELETE-close=" + format(delete_close_ms, ".1f") + "ms; close-total="
              + format(total_close_ms, ".1f") + "ms")
        self.successful = True


if __name__ == "__main__":
    unittest.main()
