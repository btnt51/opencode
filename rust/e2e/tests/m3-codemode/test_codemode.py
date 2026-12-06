"""Public JSONL/HTTP tests for M3 code mode."""

import json
import os
import queue
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


GUIDANCE = 'Use tools from this server through `execute` under `tools["echo"]`.'
CALL_ID = "call_codemode_013"
os.environ.setdefault("OPENCODE_TEST_MCP_NODE_MODULES", "/tmp/epic4-echo-jY0l6r/node_modules")
os.environ.setdefault("OPENCODE_TEST_NODE24", "/home/btnt51/.nvm/versions/node/v24.21.0/bin/node")
CODE = (
    'const a=await tools.echo.echo({message:"CODE-MODE-A"}); '
    'const b=await tools.echo.echo({message:"CODE-MODE-B"}); return [a,b];'
)
CATALOG = '''# Code Mode

The tools listed below cannot be called directly: they only work as JavaScript inside the `execute` tool. Every other tool you have is a normal tool call: call it directly, never inside `execute`.

The catalog is complete. Do not guess tool names.

## Code Mode tools (call only inside `execute`)

- echo (1 tool)
  - tools.echo.echo({
  /** Message to echo */
  message: string,
}): Promise<unknown> // Return the message unchanged'''
FIXTURE_DIR = Path(__file__).resolve().parents[1] / "m3-mcp-guidance"
sys.path.insert(0, str(FIXTURE_DIR))
from test_mcp_guidance import McpFixture, free_port


def permissions(echo="allow", execute="allow"):
    return {"projectID": "p", "agentRules": [
        {"action": "*", "resource": "*", "effect": "deny"},
        {"action": "execute", "resource": "*", "effect": execute},
        {"action": "echo_echo", "resource": "*", "effect": echo},
    ]}


class CodeModeBridge:
    def __init__(self, fixture, code=CODE, permission_config=None, model_tool="execute", tool_arguments=None):
        self.fixture = fixture
        self.code = code
        self.model_tool = model_tool
        self.tool_arguments = tool_arguments if tool_arguments is not None else {"code": code}
        self.port = free_port()
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                owner.requests.append(body)
                if len(owner.requests) == 1:
                    frames = [
                        {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0,
                         "id": CALL_ID, "type": "function", "function": {"name": owner.model_tool,
                         "arguments": json.dumps(owner.tool_arguments)}}]}, "finish_reason": None}]},
                        {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
                    ]
                else:
                    frames = [
                        {"choices": [{"index": 0, "delta": {"content": "done"}, "finish_reason": None}]},
                        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                    ]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for frame in frames:
                    self.wfile.write(("data: " + json.dumps(frame) + "\n\n").encode())
                self.wfile.write(b"data: [DONE]\n\n")

        self.tmp = tempfile.TemporaryDirectory(prefix="m3-codemode-")
        self.project = Path(self.tmp.name) / "project"
        self.project.mkdir()
        (self.project / ".git").mkdir()
        self.profile = self.project / "opencode.json"
        self.profile.write_text(json.dumps({"mcp": {"servers": {"echo": {
            "type": "remote", "url": f"http://127.0.0.1:{fixture.port}/mcp", "oauth": False,
            "codemode": True, "protocol": "legacy", "timeout": {"startup": 2000,
            "catalog": 2000, "execution": 2000}}}}}), encoding="utf-8")
        self.instruction_config = Path(self.tmp.name) / "instruction-config"
        self.instruction_config.mkdir()
        self.permissions = Path(self.tmp.name) / "permissions.json"
        self.permissions.write_text(json.dumps(permission_config or permissions()), encoding="utf-8")
        self.db = Path(self.tmp.name) / "db.sqlite"
        self.http = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()

    def run(self, sid, item_id, create_permissions=None, permission_decision=None, interrupt_barrier=None):
        binary = os.environ.get("OPENCODE_TEST_BIN")
        bun = os.environ.get("OPENCODE_TEST_BUN", shutil.which("bun"))
        bridge_host = os.environ.get("OPENCODE_TEST_BRIDGE_HOST")
        if not binary or not bun or not bridge_host:
            raise unittest.SkipTest("Coordinator must supply BIN, BUN and OPENCODE_TEST_BRIDGE_HOST")
        args = [binary, "agent", "--db", str(self.db), "--directory", str(self.project), "--base-url",
                f"http://127.0.0.1:{self.port}/v1", "--model", "fixture-model", "--bun", bun,
                "--host", bridge_host, "--timeout-ms", "10000", "--tool-policy", "auto",
                "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
                "--instruction-config", str(self.instruction_config), "--permission-config", str(self.permissions)]
        env = {"PATH": f"{Path(bun).parent}:/usr/bin:/bin", "HOME": self.tmp.name,
               "TMPDIR": self.tmp.name, "XDG_CONFIG_HOME": str(Path(self.tmp.name) / "config"),
               "XDG_DATA_HOME": str(Path(self.tmp.name) / "data"),
               "XDG_CACHE_HOME": str(Path(self.tmp.name) / "cache"),
               "XDG_STATE_HOME": str(Path(self.tmp.name) / "state")}
        process = subprocess.Popen(args, cwd=self.project, env=env, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        output = queue.Queue()
        messages = []

        def read_output():
            for line in process.stdout:
                try:
                    output.put(json.loads(line))
                except json.JSONDecodeError:
                    continue

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()

        def send_and_wait(operation, timeout=15):
            process.stdin.write(json.dumps(operation) + "\n")
            process.stdin.flush()
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                message = output.get(timeout=max(.01, deadline - time.monotonic()))
                messages.append(message)
                if message.get("id") == operation["id"]:
                    return message
            raise TimeoutError(f"No correlated JSONL reply for {operation['id']}")

        try:
            replies = []
            create = {"id": "req-create-013", "op": "session.create", "sessionID": sid}
            if create_permissions is not None:
                create["permissions"] = create_permissions
            replies.append(send_and_wait(create, timeout=60))
            replies.append(send_and_wait({"id": "req-prompt-013", "op": "session.prompt", "sessionID": sid,
                                          "itemID": item_id, "text": "Use tools from echo through execute."}))
            if interrupt_barrier is not None:
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline:
                    rows = self.fixture.snapshot()
                    if interrupt_barrier(rows):
                        break
                    time.sleep(.02)
                else:
                    raise TimeoutError("Public MCP barrier was not observed before interrupt")
                replies.append(send_and_wait({"id": "req-interrupt-013", "op": "session.interrupt",
                                              "sessionID": sid}))
            if permission_decision is not None:
                request = None
                for index in range(80):
                    reply = send_and_wait({"id": f"req-permission-list-{index}",
                                           "op": "session.permission.list", "sessionID": sid})
                    replies.append(reply)
                    if reply.get("result"):
                        request = reply["result"][0]
                        break
                    time.sleep(.05)
                if request is None:
                    raise AssertionError("permission request did not appear in session.permission.list")
                replies.append(send_and_wait({"id": "req-permission-reply-013", "op": "session.permission.reply",
                                              "sessionID": sid, "requestID": request["id"],
                                              "decision": permission_decision}))
            replies.append(send_and_wait({"id": "req-await-013", "op": "session.awaitIdle", "sessionID": sid}))
            if permission_decision is not None or interrupt_barrier is not None:
                replies.append(send_and_wait({"id": "req-permission-final-013", "op": "session.permission.list",
                                              "sessionID": sid}))
            history_reply = send_and_wait({"id": "req-history-013", "op": "session.history", "sessionID": sid})
            replies.append(history_reply)
            replies.append(send_and_wait({"id": "req-close-013", "op": "close"}))
            process.wait(timeout=5)
            reader.join(timeout=2)
            return {"replies": replies, "history": history_reply.get("result", {}), "messages": messages,
                    "events": [message for message in messages if message.get("event")],
                    "sessionID": sid, "itemID": item_id}
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=2)
            if process.stdin and not process.stdin.closed:
                process.stdin.close()
            reader.join(timeout=2)
            if process.stdout and not process.stdout.closed:
                process.stdout.close()

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()


class CodeModeTests(unittest.TestCase):
    def scenario(self, mode="normal", code=CODE, echo="allow", execute="allow", create_permissions=None,
                 permission_decision=None, model_tool="execute", tool_arguments=None, interrupt_barrier=None):
        fixture = McpFixture(mode)
        bridge = None
        try:
            bridge = CodeModeBridge(fixture, code, permissions(echo, execute), model_tool, tool_arguments)
            result = bridge.run(f"codemode-session-{time.monotonic_ns()}",
                                f"codemode-item-{time.monotonic_ns()}", create_permissions, permission_decision,
                                interrupt_barrier)
            return fixture, bridge, result
        except BaseException:
            if bridge:
                bridge.close()
            fixture.stop()
            raise

    def teardown_scenario(self, fixture, bridge):
        bridge.close()
        fixture.stop()

    def assert_replies_and_terminal(self, result, status=None):
        replies = result["replies"]
        ids = [reply.get("id") for reply in replies]
        required = ["req-create-013", "req-prompt-013", "req-await-013", "req-history-013", "req-close-013"]
        if any(reply.get("id") == "req-interrupt-013" for reply in replies):
            required.insert(required.index("req-await-013"), "req-interrupt-013")
        self.assertTrue(all(item in ids for item in required))
        self.assertEqual([ids.index(item) for item in required], sorted(ids.index(item) for item in required))
        self.assertTrue(all(reply.get("ok") is True for reply in replies))
        execution = result["history"].get("lastExecution", {})
        self.assertEqual(execution.get("itemID"), result["itemID"])
        self.assertIn(execution.get("status"), {"completed", "interrupted", "failed"})
        if status:
            self.assertEqual(execution.get("status"), status)
        self.assertTrue(any(event.get("sessionID") == result["sessionID"] for event in result["events"]))

    def assert_deleted_session(self, fixture):
        fixture.snapshot()
        self.assertTrue(fixture.session_starts)
        sid = fixture.session_starts[0].get("sessionID")
        self.assertTrue(sid)
        self.assertTrue(any(row.get("method") == "DELETE" and row.get("sessionID") == sid
                            for row in fixture.http_requests))
        self.assertTrue(any(row.get("sessionID") == sid for row in fixture.session_closures))
        self.assertEqual(fixture.assert_session_disposed(sid), 404)

    def call_barrier(self, message, require_response=False):
        def reached(rows):
            requested = any(row.get("kind") == "http" and row.get("rpcMethod") == "tools/call"
                            for row in rows)
            called = any(row.get("kind") == "tool_call" and
                         row.get("args", {}).get("message") == message for row in rows)
            if not (requested and called):
                return False
            if not require_response:
                return True
            return any(row.get("kind") == "http_response" and row.get("rpcMethod") == "tools/call"
                       and row.get("status") == 200 for row in rows)
        return reached

    def assert_execute_wire(self, bridge, code):
        self.assertTrue(bridge.requests)
        first = bridge.requests[0]
        tools = first.get("tools", [])
        execute = next((tool for tool in tools if tool.get("function", {}).get("name") == "execute"), None)
        self.assertIsNotNone(execute)
        schema = execute["function"]["parameters"]
        self.assertEqual(schema.get("type"), "object")
        self.assertEqual(schema.get("properties", {}).get("code", {}).get("type"), "string")
        self.assertEqual(schema.get("required"), ["code"])
        self.assertIs(schema.get("additionalProperties"), False)
        self.assertFalse(any(tool.get("function", {}).get("name") == "echo_echo" for tool in tools))
        execute_call = next(call for request in bridge.requests for call in request.get("messages", [])
                            if call.get("tool_calls"))
        self.assertEqual(execute_call["tool_calls"][0].get("id"), CALL_ID)
        self.assertEqual(execute_call["tool_calls"][0].get("function", {}).get("name"), "execute")
        self.assertEqual(json.loads(execute_call["tool_calls"][0]["function"]["arguments"]), bridge.tool_arguments)
        return first

    def assert_successful_two_calls(self, fixture, bridge, result):
        fixture.snapshot()
        first = self.assert_execute_wire(bridge, CODE)
        tools = first.get("tools", [])
        self.assertEqual([tool.get("function", {}).get("name") for tool in tools], ["execute"])
        execute_guidance = "\n".join(str(message.get("content", "")) for message in first.get("messages", []))
        guidance = execute_guidance.index("<mcp_instructions>")
        instructions_end = execute_guidance.index("</mcp_instructions>", guidance) + len("</mcp_instructions>")
        catalog = execute_guidance[:guidance]
        self.assertIn(CATALOG, catalog)
        self.assertIn(GUIDANCE, execute_guidance[guidance:instructions_end])
        self.assertLess(execute_guidance.index("<mcp_instructions>"), execute_guidance.index(GUIDANCE))
        calls = [call for call in fixture.calls if call.get("kind") == "tool_call"]
        self.assertEqual([call.get("args", {}).get("message") for call in calls], ["CODE-MODE-A", "CODE-MODE-B"])
        requests = [request for request in fixture.http_requests if request.get("rpcMethod") == "tools/call"]
        self.assertEqual([request.get("sessionID") for request in requests], [fixture.session_starts[0]["sessionID"]] * 2)
        self.assertEqual(len(bridge.requests), 2)
        continuation = bridge.requests[1]
        result_message = next(message for message in continuation.get("messages", [])
                              if message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID)
        self.assertEqual(result_message.get("content"), '["Echo: CODE-MODE-A","Echo: CODE-MODE-B"]')
        history_results = [message for message in result["history"].get("messages", [])
                           if message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID]
        self.assertEqual(len(history_results), 1)
        self.assertEqual(history_results[0].get("content"), result_message.get("content"))
        self.assert_replies_and_terminal(result, "completed")

    def test_execute_catalog_guidance_ordered_calls_and_history(self):
        fixture, bridge, result = self.scenario()
        try:
            self.assert_successful_two_calls(fixture, bridge, result)
            self.assert_deleted_session(fixture)
        finally:
            self.teardown_scenario(fixture, bridge)

    def test_agent_and_session_echo_denial_filter_catalog_and_guidance(self):
        cases = [("deny", "allow", None), ("allow", "allow", [{"action": "echo_echo",
                  "resource": "*", "effect": "deny"}])]
        for index, (echo, execute, session_rules) in enumerate(cases):
            with self.subTest(case=index):
                fixture, bridge, result = self.scenario(code='return await tools.echo.echo({message:"CODE-MODE-A"});',
                                                        echo=echo, execute=execute,
                                                        create_permissions=session_rules)
                try:
                    fixture.snapshot()
                    first = bridge.requests[0]
                    self.assertFalse(any(tool.get("function", {}).get("name") == "echo_echo"
                                         for tool in first.get("tools", [])))
                    prompt = "\n".join(str(message.get("content", "")) for message in first.get("messages", []))
                    self.assertNotIn('<server name="echo">', prompt)
                    self.assertNotIn(GUIDANCE, prompt)
                    self.assertEqual(fixture.calls, [])
                    self.assertFalse(any(row.get("rpcMethod") == "tools/call" for row in fixture.http_requests))
                    self.assert_replies_and_terminal(result)
                    self.assertNotIn("Echo: CODE-MODE-A", json.dumps(result["history"].get("messages", [])))
                finally:
                    self.teardown_scenario(fixture, bridge)

    def test_execute_denial_hides_execute_but_direct_echo_remains_available(self):
        fixture, bridge, result = self.scenario(code='return await tools.echo.echo({message:"CODE-MODE-A"});',
                                                echo="allow", execute="deny", model_tool="echo_echo",
                                                tool_arguments={"message": "CODE-MODE-A"})
        try:
            first = bridge.requests[0]
            names = [tool.get("function", {}).get("name") for tool in first.get("tools", [])]
            self.assertNotIn("execute", names)
            self.assertIn("echo_echo", names)
            prompt = "\n".join(str(message.get("content", "")) for message in first.get("messages", []))
            self.assertNotIn(GUIDANCE, prompt)
            self.assertIn("echo_echo", names)
            fixture.snapshot()
            self.assertEqual(len(fixture.calls), 1)
            self.assertEqual(fixture.calls[0].get("args", {}).get("message"), "CODE-MODE-A")
            provider_result = self.assert_correlated_tool_result(bridge, result)
            self.assertEqual(provider_result.get("content"), "Echo: CODE-MODE-A")
            self.assert_replies_and_terminal(result, "completed")
        finally:
            self.teardown_scenario(fixture, bridge)

    def test_forced_execute_denial_does_not_call_mcp(self):
        fixture, bridge, result = self.scenario(execute="deny")
        try:
            self.assertNotIn("execute", [tool.get("function", {}).get("name")
                                         for tool in bridge.requests[0].get("tools", [])])
            prompt = "\n".join(str(message.get("content", "")) for message in bridge.requests[0].get("messages", []))
            self.assertNotIn(GUIDANCE, prompt)
            fixture.snapshot()
            self.assertEqual(fixture.calls, [])
            self.assertFalse(any(row.get("rpcMethod") == "tools/call" for row in fixture.http_requests))
            self.assert_replies_and_terminal(result)
        finally:
            self.teardown_scenario(fixture, bridge)

    def test_plain_ask_reject_interrupts_without_mcp_or_model_retry(self):
        fixture, bridge, result = self.scenario(echo="ask", execute="allow", permission_decision="reject")
        try:
            fixture.snapshot()
            asked = [event for event in result["events"] if event.get("event") == "permission.asked"]
            self.assertTrue(asked)
            self.assertEqual(fixture.calls, [])
            self.assertFalse(any(row.get("rpcMethod") == "tools/call" for row in fixture.http_requests))
            self.assertEqual(len(bridge.requests), 1)
            final = next(reply for reply in result["replies"] if reply.get("id") == "req-permission-final-013")
            self.assertEqual(final.get("result"), [])
            self.assert_replies_and_terminal(result, "interrupted")
            self.assert_deleted_session(fixture)
        finally:
            self.teardown_scenario(fixture, bridge)

    def assert_interrupted(self, fixture, bridge, result, forbidden_result):
        self.assert_replies_and_terminal(result, "interrupted")
        self.assertEqual(len(bridge.requests), 1)
        pending = next(reply for reply in result["replies"] if reply.get("id") == "req-permission-final-013")
        self.assertEqual(pending.get("result"), [])
        results = [message for message in result["history"].get("messages", [])
                   if message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID]
        self.assertLessEqual(len(results), 1)
        self.assertFalse(any(forbidden_result in str(message.get("content", "")) for message in results))
        self.assert_deleted_session(fixture)

    def test_interrupt_during_slow_echo_after_public_call_barrier(self):
        fixture, bridge, result = self.scenario(mode="delay",
                                                code='return await tools.echo.echo({message:"INTERRUPT-SLOW"});',
                                                interrupt_barrier=self.call_barrier("INTERRUPT-SLOW"))
        try:
            rows = fixture.snapshot()
            self.assertTrue(any(row.get("kind") == "http" and row.get("rpcMethod") == "tools/call"
                                for row in rows))
            self.assert_interrupted(fixture, bridge, result, "Echo: INTERRUPT-SLOW")
        finally:
            self.teardown_scenario(fixture, bridge)

    def test_interrupt_during_computation_after_marker_response_barrier(self):
        code = 'await tools.echo.echo({message:"COMPUTE-MARKER"}); while (true) {}'
        fixture, bridge, result = self.scenario(code=code,
                                                interrupt_barrier=self.call_barrier("COMPUTE-MARKER",
                                                                                    require_response=True))
        try:
            rows = fixture.snapshot()
            self.assertTrue(any(row.get("kind") == "http_response" and row.get("rpcMethod") == "tools/call"
                                and row.get("status") == 200 for row in rows))
            self.assert_interrupted(fixture, bridge, result, "Echo: COMPUTE-MARKER")
        finally:
            self.teardown_scenario(fixture, bridge)

    def test_failures_do_not_fabricate_success_or_repeat_mcp_calls(self):
        cases = [
            ("normal", "const = ;", 0),
            ("normal", 'return await tools.echo.unknown({message:"CODE-MODE-A"});', 0),
            ("iserror", 'return await tools.echo.echo({message:"CODE-MODE-A"});', 1),
            ("protocol-error", 'return await tools.echo.echo({message:"CODE-MODE-A"});', 0),
            ("delay", 'return await tools.echo.echo({message:"CODE-MODE-A"});', 1),
        ]
        for index, (mode, code, expected_calls) in enumerate(cases):
            with self.subTest(mode=mode, case=index):
                fixture, bridge, result = self.scenario(mode=mode, code=code)
                try:
                    fixture.snapshot()
                    self.assertEqual(len(fixture.calls), expected_calls)
                    self.assertNotIn("Echo: CODE-MODE-A", json.dumps(result["history"].get("messages", [])))
                    if mode in {"normal", "iserror", "protocol-error", "delay"}:
                        self.assert_execute_wire(bridge, code)
                    if mode in {"iserror", "protocol-error", "delay"}:
                        requests = [row for row in fixture.http_requests if row.get("rpcMethod") == "tools/call"]
                        self.assertEqual(len(requests), 1)
                    self.assert_error_tool_result(bridge, result)
                    self.assertLessEqual(len(bridge.requests), 2)
                    self.assert_replies_and_terminal(result)
                    if mode == "delay":
                        fixture.snapshot()
                        self.assertTrue(any(row.get("method") == "DELETE" for row in fixture.http_requests))
                        self.assertTrue(fixture.session_closures)
                finally:
                    self.teardown_scenario(fixture, bridge)

        fixture, bridge, result = self.scenario(code=CODE, tool_arguments={"unexpected": "value"})
        try:
            fixture.snapshot()
            self.assertEqual(fixture.calls, [])
            self.assertNotIn("Echo: CODE-MODE-A", json.dumps(result["history"].get("messages", [])))
            self.assert_execute_wire(bridge, CODE)
            self.assert_error_tool_result(bridge, result)
            self.assert_replies_and_terminal(result)
        finally:
            self.teardown_scenario(fixture, bridge)

    def test_interpreter_budget_and_harmless_global_probe_terminate(self):
        for code in ("while (true) {}", "return typeof process;"):
            with self.subTest(code=code):
                fixture, bridge, result = self.scenario(code=code)
                try:
                    self.assertLessEqual(len(bridge.requests), 2)
                    fixture.snapshot()
                    self.assertEqual(fixture.calls, [])
                    if code == "return typeof process;":
                        provider_result = self.assert_correlated_tool_result(bridge, result)
                        if provider_result.get("isError") is True:
                            pass
                        else:
                            self.assertEqual(provider_result.get("content"), "undefined")
                    else:
                        self.assert_error_tool_result(bridge, result)
                    self.assert_replies_and_terminal(result)
                finally:
                    self.teardown_scenario(fixture, bridge)

    def assert_limited_result(self, bridge, result):
        provider_result = self.assert_correlated_tool_result(bridge, result)
        content = str(provider_result.get("content", ""))
        marked = any(word in content.lower() for word in ("limit", "truncat", "65536", "16 tool"))
        self.assertTrue(provider_result.get("isError") is True or marked)
        self.assertLessEqual(len(content.encode("utf-8")), 65536)

    def test_execution_limits_are_observable(self):
        code = ('const values=[]; for (let i=0;i<17;i++) '
                'values.push(await tools.echo.echo({message:`LIMIT-${i}`})); return values;')
        fixture, bridge, result = self.scenario(code=code)
        try:
            fixture.snapshot()
            requests = [row for row in fixture.http_requests if row.get("rpcMethod") == "tools/call"]
            self.assertLessEqual(len(requests), 16)
            self.assertLessEqual(len(fixture.calls), 16)
            self.assert_execute_wire(bridge, code)
            self.assert_limited_result(bridge, result)
            self.assert_replies_and_terminal(result)
        finally:
            self.teardown_scenario(fixture, bridge)

        output_code = 'return "é".repeat(32769);'
        fixture, bridge, result = self.scenario(code=output_code)
        try:
            fixture.snapshot()
            self.assertEqual(fixture.calls, [])
            self.assert_execute_wire(bridge, output_code)
            self.assert_limited_result(bridge, result)
            self.assert_replies_and_terminal(result)
        finally:
            self.teardown_scenario(fixture, bridge)

    def test_success_repeats_in_fresh_session(self):
        fixture = McpFixture()
        bridge = None
        try:
            bridge = CodeModeBridge(fixture)
            result = bridge.run(f"codemode-fresh-session-{time.monotonic_ns()}",
                                f"codemode-fresh-item-{time.monotonic_ns()}")
            self.assert_successful_two_calls(fixture, bridge, result)
            self.assert_deleted_session(fixture)
        finally:
            if bridge:
                bridge.close()
            fixture.stop()

    def assert_correlated_tool_result(self, bridge, result):
        continuation = [message for request in bridge.requests[1:] for message in request.get("messages", [])
                        if message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID]
        self.assertEqual(len(continuation), 1)
        history = [message for message in result["history"].get("messages", [])
                   if message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].get("content"), continuation[0].get("content"))
        return history[0]

    def assert_error_tool_result(self, bridge, result):
        message = self.assert_correlated_tool_result(bridge, result)
        self.assertIs(message.get("isError"), True)

    @unittest.skipUnless(os.environ.get("OPENCODE_TEST_EVERYTHING_BIN") and os.environ.get("OPENCODE_TEST_NODE24"),
                         "operator Everything server paths were not supplied")
    def test_operator_everything_server(self):
        node = Path(os.environ["OPENCODE_TEST_NODE24"]).resolve()
        binary = Path(os.environ["OPENCODE_TEST_EVERYTHING_BIN"]).resolve()
        self.assertTrue(node.is_file())
        self.assertTrue(binary.is_file())
        tmp = tempfile.TemporaryDirectory(prefix="codemode-everything-")
        port = free_port()
        env = {"PATH": f"{node.parent}:/usr/bin:/bin", "HOME": tmp.name, "TMPDIR": tmp.name,
               "XDG_CONFIG_HOME": str(Path(tmp.name) / "config"), "XDG_DATA_HOME": str(Path(tmp.name) / "data"),
               "XDG_CACHE_HOME": str(Path(tmp.name) / "cache"), "XDG_STATE_HOME": str(Path(tmp.name) / "state"),
               "HOST": "127.0.0.1", "PORT": str(port)}
        process = subprocess.Popen([str(node), str(binary), "streamableHttp"], env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        fixture = type("OperatorFixture", (), {"port": port})()
        bridge = None
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and process.poll() is None:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=.1):
                        break
                except OSError:
                    time.sleep(.05)
            else:
                self.fail("Everything MCP server did not start")
            bridge = CodeModeBridge(fixture)
            profile = json.loads(bridge.profile.read_text())
            profile["mcp"]["servers"]["echo"]["url"] = f"http://127.0.0.1:{port}/mcp"
            profile["mcp"]["servers"]["echo"]["timeout"] = {"startup": 5000, "catalog": 5000, "execution": 5000}
            bridge.profile.write_text(json.dumps(profile), encoding="utf-8")
            result = bridge.run(f"codemode-everything-session-{time.monotonic_ns()}",
                                f"codemode-everything-item-{time.monotonic_ns()}")
            first = bridge.requests[0]
            execute = next(tool for tool in first.get("tools", [])
                           if tool.get("function", {}).get("name") == "execute")
            self.assertEqual(execute.get("function", {}).get("parameters", {}).get("required"), ["code"])
            self.assertTrue(any(tool.get("function", {}).get("name") == "execute" for tool in first.get("tools", [])))
            prompt = "\n".join(str(message.get("content", "")) for message in first.get("messages", []))
            catalog = prompt[:prompt.index("<mcp_instructions>")]
            everything_catalog = CATALOG.replace("Return the message unchanged", "Echoes back the input string")
            self.assertIn(everything_catalog, catalog)
            self.assert_replies_and_terminal(result, "completed")
            provider_result = self.assert_correlated_tool_result(bridge, result)
            self.assertEqual(provider_result.get("content"), '["Echo: CODE-MODE-A","Echo: CODE-MODE-B"]')
        finally:
            if bridge:
                bridge.close()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
