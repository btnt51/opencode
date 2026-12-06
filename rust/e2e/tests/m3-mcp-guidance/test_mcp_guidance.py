"""Public JSONL/HTTP tests for M3 MCP guidance (application execution is coordinator-owned)."""

import hashlib
import json
import os
import queue
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


EVERYTHING_GUIDANCE_LENGTH = 3771
EVERYTHING_GUIDANCE_SHA256 = "52577cc0e4c9a13bb437d0fb721bfab3acc065f2d981689c001e23418d6e7dd0"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class McpFixture:
    """Loopback MCP HTTP fixture built from the public Node v2 SDK."""

    def __init__(self, mode="normal"):
        modules = os.environ.get("OPENCODE_TEST_MCP_NODE_MODULES")
        node = os.environ.get("OPENCODE_TEST_NODE24")
        if not modules or not node:
            raise unittest.SkipTest("Coordinator must supply SDK node_modules and Node 24")
        self.modules = Path(modules).resolve()
        self.node = Path(node).resolve()
        self.mode = mode
        self.port = free_port()
        self.calls = []
        self.tmp = tempfile.TemporaryDirectory(prefix="mcp-guidance-")
        self.log = Path(self.tmp.name) / "calls.jsonl"
        self.script = Path(self.tmp.name) / "fixture.mjs"
        (Path(self.tmp.name) / "node_modules").symlink_to(self.modules, target_is_directory=True)
        self.script.write_text(self._source(), encoding="utf-8")
        env = self._env()
        env.update({"MCP_FIXTURE_PORT": str(self.port), "MCP_FIXTURE_MODE": mode,
                    "MCP_FIXTURE_LOG": str(self.log)})
        self.stderr_path = Path(self.tmp.name) / "fixture.stderr"
        self.stderr_stream = self.stderr_path.open("w")
        self.proc = subprocess.Popen([str(self.node), str(self.script)], env=env,
                                     stdout=subprocess.DEVNULL, stderr=self.stderr_stream)
        try:
            self._wait_ready()
        except BaseException:
            self.stop()
            raise

    def _env(self):
        return {"PATH": f"{self.node.parent}:/usr/bin:/bin", "HOME": self.tmp.name,
                "TMPDIR": self.tmp.name, "XDG_CONFIG_HOME": str(Path(self.tmp.name) / "config"),
                "XDG_DATA_HOME": str(Path(self.tmp.name) / "data"),
                "XDG_CACHE_HOME": str(Path(self.tmp.name) / "cache"),
                "XDG_STATE_HOME": str(Path(self.tmp.name) / "state")}

    def _source(self):
        return r'''import { createServer } from "node:http";
import { appendFileSync } from "node:fs";
import { Readable } from "node:stream";
import { randomUUID } from "node:crypto";
import { McpServer } from "@modelcontextprotocol/server";
import { NodeStreamableHTTPServerTransport } from "@modelcontextprotocol/node";
import { z } from "zod";

const sessions = new Map();
const record = entry => appendFileSync(process.env.MCP_FIXTURE_LOG, JSON.stringify(entry)+"\n");
const createFixtureServer = () => {
  const server = new McpServer({name:"echo-guidance-fixture",version:"1.0.0"},
    {instructions:"ECHO-GUIDANCE-013\n"});
  if (process.env.MCP_FIXTURE_MODE !== "empty") {
    server.registerTool("echo", {description:"Return the message unchanged",
      inputSchema:{message:z.string().describe("Message to echo")}}, async ({message}) => {
        record({kind:"tool_call",name:"echo",args:{message}});
        if (process.env.MCP_FIXTURE_MODE === "iserror")
          return {content:[{type:"text",text:"fixture isError failure"}],isError:true};
        if (process.env.MCP_FIXTURE_MODE === "delay")
          await new Promise(resolve=>setTimeout(resolve,5000));
        return {content:[{type:"text",text:"Echo: " + message}]};
      });
  }
  server.registerTool("harmless", {description:"A second harmless tool",
    inputSchema:{value:z.string()}}, async ({value}) => ({content:[{type:"text",text:value}]}));
  return server;
};
const readBody = async req => {
  const chunks=[];
  for await (const chunk of req) chunks.push(Buffer.from(chunk));
  return Buffer.concat(chunks);
};
const http = createServer(async (req,res) => {
  const sid=req.headers["mcp-session-id"];
  const body=req.method === "POST" ? await readBody(req) : Buffer.alloc(0);
  let message;
  if (body.length) { try { message=JSON.parse(body.toString("utf8")); } catch {} }
  const entry={kind:"http",method:req.method,sessionID:sid || null,rpcMethod:message?.method || null,
    assignedSessionID:null};
  record(entry);
  res.on("finish",()=>record({kind:"http_response",method:req.method,sessionID:sid || entry.assignedSessionID,
    rpcMethod:message?.method || null,status:res.statusCode}));
  if (process.env.MCP_FIXTURE_MODE === "protocol-error" && message?.method === "tools/call") {
    res.writeHead(200,{"content-type":"application/json"});
    res.end(JSON.stringify({jsonrpc:"2.0",id:message.id,error:{code:-32000,message:"fixture protocol failure"}}));
    return;
  }
  let server,transport;
  if (message?.method === "initialize" && !sid) {
    server=createFixtureServer();
    transport=new NodeStreamableHTTPServerTransport({sessionIdGenerator:randomUUID});
    transport.onclose=()=>{sessions.delete(transport.sessionId); record({kind:"session_closed",sessionID:transport.sessionId});};
    await server.connect(transport);
  } else {
    transport=sessions.get(sid);
    if (!transport) {
      res.writeHead(404,{"content-type":"application/json"});
      res.end(JSON.stringify({jsonrpc:"2.0",error:{code:-32001,message:"Session not found"},id:message?.id ?? null}));
      return;
    }
  }
  const replay=Readable.from(body.length ? [body] : []);
  Object.assign(replay,{method:req.method,headers:req.headers,url:req.url,socket:req.socket,
    httpVersion:req.httpVersion,rawHeaders:req.rawHeaders,complete:true});
  await transport.handleRequest(replay,res);
  if (server && transport.sessionId) {
    entry.assignedSessionID=transport.sessionId;
    sessions.set(transport.sessionId,transport);
    record({kind:"session_started",sessionID:transport.sessionId});
  }
});
http.listen(Number(process.env.MCP_FIXTURE_PORT),"127.0.0.1");
''' 

    def _wait_ready(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                error = self.stderr_path.read_text(encoding="utf-8", errors="replace").splitlines()
                detail = next((line for line in error if line.startswith(("Error:", "TypeError:", "SyntaxError:"))), "unknown public SDK fixture error")
                raise RuntimeError(f"MCP SDK fixture exited before becoming ready: {detail}")
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=.1):
                    return
            except OSError:
                time.sleep(.05)
        raise RuntimeError("MCP SDK fixture did not become ready")

    def preflight(self):
        script = r'''const base=`http://127.0.0.1:${process.env.MCP_FIXTURE_PORT}/mcp`;
const post=async(body,headers={})=>{
 const response=await fetch(base,{method:"POST",headers:{"content-type":"application/json",
  "accept":"application/json, text/event-stream",...headers},body:JSON.stringify(body)});
 const text=await response.text();
 if(!response.ok) throw new Error(`MCP preflight HTTP ${response.status}`);
 const message=text.split("\n").filter(line=>line.startsWith("data: "))
  .map(line=>JSON.parse(line.slice(6))).find(item=>item.id===body.id);
 return {response,message};
};
const init=await post({jsonrpc:"2.0",id:"init",method:"initialize",params:{protocolVersion:"2025-03-26",
 capabilities:{},clientInfo:{name:"fixture-preflight",version:"1"}}});
if(!init.message?.result?.instructions?.includes("ECHO-GUIDANCE-013")) throw new Error("missing initialization instructions");
const sid=init.response.headers.get("mcp-session-id");
if(!sid) throw new Error("missing stateful MCP session id");
const headers={"mcp-session-id":sid,"mcp-protocol-version":"2025-03-26"};
await post({jsonrpc:"2.0",method:"notifications/initialized",params:{}},headers);
const listed=await post({jsonrpc:"2.0",id:"list",method:"tools/list",params:{}},headers);
if(!listed.message?.result?.tools?.some(tool=>tool.name==="echo")) throw new Error("missing echo tool");
const called=await post({jsonrpc:"2.0",id:"call",method:"tools/call",params:{name:"echo",arguments:{message:"MCP-INITIAL-013"}}},headers);
if(!JSON.stringify(called.message).includes("Echo: MCP-INITIAL-013")) throw new Error("echo result mismatch");
const deleted=await fetch(base,{method:"DELETE",headers});
if(!deleted.ok) throw new Error("MCP DELETE did not succeed");
const stale=await fetch(base,{method:"GET",headers});
if(stale.status!==404) throw new Error("deleted MCP session still exists");
''' 
        env = self._env()
        env["MCP_FIXTURE_PORT"] = str(self.port)
        return subprocess.run([str(self.node), "--input-type=module", "-e", script], env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8).returncode

    def snapshot(self):
        rows = [json.loads(row) for row in self.log.read_text().splitlines() if row] if self.log.exists() else []
        self.calls = [row for row in rows if row.get("kind") == "tool_call"]
        self.http_requests = [row for row in rows if row.get("kind") == "http"]
        self.http_responses = [row for row in rows if row.get("kind") == "http_response"]
        self.session_closures = [row for row in rows if row.get("kind") == "session_closed"]
        self.session_starts = [row for row in rows if row.get("kind") == "session_started"]
        return rows

    def assert_session_disposed(self, sid):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}/mcp", method="GET",
                                         headers={"mcp-session-id": sid})
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                return response.status
        except urllib.error.HTTPError as error:
            return error.code

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=2)
        self.snapshot()
        self.stderr_stream.close()
        self.tmp.cleanup()


class JsonlBridge:
    def __init__(self, fixture, policy="allow", behavior="force", disabled=False, absent_profile=False):
        self.fixture = fixture
        self.policy = policy
        self.behavior = behavior
        self.port = free_port()
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                owner.requests.append(body)
                if owner.behavior == "normal" or len(owner.requests) > 1:
                    frames = [{"choices": [{"index": 0, "delta": {"content": "done"}, "finish_reason": None}]},
                              {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]
                else:
                    frames = [{"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0,
                               "id": "echo-call-013", "type": "function", "function": {"name": "echo_echo",
                               "arguments": json.dumps({"message": "MCP-INITIAL-013"})}}]}, "finish_reason": None}]},
                              {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for frame in frames:
                    self.wfile.write(("data: " + json.dumps(frame) + "\n\n").encode())
                self.wfile.write(b"data: [DONE]\n\n")

        self.tmp = tempfile.TemporaryDirectory(prefix="mcp-guidance-profile-")
        self.project = Path(self.tmp.name) / "project"
        self.project.mkdir()
        (self.project / ".git").mkdir()
        self.profile = self.project / "opencode.json"
        server = {"type": "remote", "url": f"http://127.0.0.1:{fixture.port}/mcp", "oauth": False,
                  "codemode": False, "protocol": "legacy", "timeout": {"startup": 2000,
                  "catalog": 2000, "execution": 2000}}
        if disabled:
            server["disabled"] = True
        if not absent_profile:
            self.profile.write_text(json.dumps({"mcp": {"servers": {"echo": server}}}), encoding="utf-8")
        self.instruction_config = Path(self.tmp.name) / "instruction-config"
        self.instruction_config.mkdir()
        self.permissions = Path(self.tmp.name) / "permissions.json"
        self.permissions.write_text(json.dumps({"projectID": "p", "agentRules": [
            {"action": "echo_echo", "resource": "*", "effect": policy}]}), encoding="utf-8")
        self.db = Path(self.tmp.name) / "db.sqlite"
        self.http = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()

    def run(self, sid, item_id, create_permissions=None, permission_decision=None):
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

        def send_and_wait(operation):
            process.stdin.write(json.dumps(operation) + "\n")
            process.stdin.flush()
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                message = output.get(timeout=max(.01, deadline - time.monotonic()))
                messages.append(message)
                if message.get("id") == operation["id"]:
                    return message
            raise TimeoutError(f"No correlated JSONL reply for {operation['id']}")

        try:
            create = {"id": "req-create-013", "op": "session.create", "sessionID": sid}
            if create_permissions is not None:
                create["permissions"] = create_permissions
            replies = [send_and_wait(create)]
            replies.append(send_and_wait({"id": "req-prompt-013", "op": "session.prompt", "sessionID": sid,
                                          "itemID": item_id, "text": "Use echo."}))
            if permission_decision is not None:
                permission_request = None
                for index in range(80):
                    listed = send_and_wait({"id": f"req-permission-list-{index}", "op": "session.permission.list",
                                            "sessionID": sid})
                    replies.append(listed)
                    if listed.get("result"):
                        permission_request = listed["result"][0]
                        break
                    time.sleep(.05)
                if permission_request is None:
                    raise AssertionError("permission request did not appear in session.permission.list")
                replies.append(send_and_wait({"id": "req-permission-reply-013", "op": "session.permission.reply",
                                              "sessionID": sid, "requestID": permission_request["id"],
                                              "decision": permission_decision}))
            replies.append(send_and_wait({"id": "req-await-013", "op": "session.awaitIdle", "sessionID": sid}))
            if permission_decision is not None:
                replies.append(send_and_wait({"id": "req-permission-final-013", "op": "session.permission.list",
                                              "sessionID": sid}))
            history_reply = send_and_wait({"id": "req-history-013", "op": "session.history", "sessionID": sid})
            replies.append(history_reply)
            replies.append(send_and_wait({"id": "req-close-013", "op": "close"}))
            process.wait(timeout=5)
            reader.join(timeout=2)
            return {"replies": replies, "history": history_reply.get("result", {}),
                    "messages": messages, "events": [m for m in messages if m.get("event")],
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


class McpGuidanceTests(unittest.TestCase):
    def scenario(self, mode="normal", policy="allow", behavior="force", disabled=False, absent_profile=False,
                 create_permissions=None, permission_decision=None):
        fixture = McpFixture(mode)
        bridge = None
        try:
            bridge = JsonlBridge(fixture, policy, behavior, disabled, absent_profile)
            result = bridge.run("mcp-guidance-session-013", "mcp-guidance-item-013", create_permissions,
                                permission_decision)
            return fixture, bridge, result
        except BaseException:
            if bridge:
                bridge.close()
            fixture.stop()
            raise

    def tear_down_scenario(self, fixture, bridge):
        bridge.close()
        fixture.stop()

    def assert_correlated_replies(self, result):
        replies = result["replies"]
        ids = [reply.get("id") for reply in replies]
        required = ["req-create-013", "req-prompt-013", "req-await-013", "req-history-013", "req-close-013"]
        self.assertTrue(all(item in ids for item in required))
        self.assertEqual([ids.index(item) for item in required], sorted(ids.index(item) for item in required))
        self.assertTrue(all(reply.get("ok") is True for reply in replies))
        history = result["history"]
        self.assertEqual(history.get("lastExecution", {}).get("itemID"), result["itemID"])
        self.assertIn(history.get("lastExecution", {}).get("status"), {"completed", "interrupted", "failed"})
        events = result["events"]
        self.assertTrue(any(event.get("sessionID") == result["sessionID"] for event in events))

    def assert_tool_roundtrip(self, fixture, bridge, result, successful, callback_count):
        fixture.snapshot()
        self.assert_correlated_replies(result)
        self.assertEqual(len(fixture.calls), callback_count)
        self.assertEqual(len([row for row in fixture.http_requests if row.get("rpcMethod") == "tools/call"]), 1)
        call_row = next(row for row in fixture.http_requests if row.get("rpcMethod") == "tools/call")
        self.assertTrue(call_row.get("sessionID"))
        self.assertEqual(call_row.get("sessionID"), fixture.session_starts[0].get("sessionID"))
        history = result["history"]
        tool_messages = [message for message in history.get("messages", [])
                         if message.get("role") == "tool" and message.get("tool_call_id") == "echo-call-013"]
        self.assertEqual(len(tool_messages), 1)
        event_results = [event for event in result["events"] if event.get("event") == "tool.completed"
                         and event.get("callID") == "echo-call-013"]
        self.assertEqual(len(event_results), 1)
        self.assertEqual(event_results[0].get("sessionID"), result["sessionID"])
        tool_result = tool_messages[0]
        self.assertIsInstance(tool_result.get("content"), str)
        continuation = [request for request in bridge.requests[1:]
                        if any(message.get("role") == "tool" and message.get("tool_call_id") == "echo-call-013"
                               for message in request.get("messages", []))]
        self.assertEqual(len(continuation), 1)
        provider_result = next(message for message in continuation[0]["messages"]
                               if message.get("role") == "tool" and message.get("tool_call_id") == "echo-call-013")
        self.assertEqual(provider_result.get("content"), tool_result.get("content"))
        if successful:
            self.assertEqual(tool_result.get("content"), "Echo: MCP-INITIAL-013")
            self.assertEqual(history.get("lastExecution", {}).get("status"), "completed")
            self.assertIsNot(tool_result.get("isError"), True)
        else:
            self.assertTrue(tool_result.get("content"))
            self.assertNotIn("Echo: MCP-INITIAL-013", tool_result.get("content", ""))
            self.assertIs(tool_result.get("isError"), True)
        return tool_result

    def assert_denied_tool_result(self, bridge, result):
        self.assert_correlated_replies(result)
        tool = next(message for message in result["history"].get("messages", [])
                    if message.get("role") == "tool" and message.get("tool_call_id") == "echo-call-013")
        self.assertNotIn("Echo: MCP-INITIAL-013", tool.get("content", ""))
        continuation = [message for request in bridge.requests[1:] for message in request.get("messages", [])
                        if message.get("role") == "tool" and message.get("tool_call_id") == "echo-call-013"]
        self.assertEqual(len(continuation), 1)
        self.assertEqual(continuation[0].get("content"), tool.get("content"))
        self.assertEqual(result["history"].get("lastExecution", {}).get("status"), "completed")

    def assert_deleted_session(self, fixture):
        fixture.snapshot()
        initialize = fixture.session_starts[0]
        sid = initialize.get("sessionID")
        self.assertTrue(sid)
        methods = [row.get("method") for row in fixture.http_requests]
        self.assertIn("POST", methods)
        self.assertIn("DELETE", methods)
        self.assertTrue(any(row.get("method") == "DELETE" and row.get("sessionID") == sid
                            for row in fixture.http_requests))
        self.assertTrue(any(row.get("sessionID") == sid for row in fixture.session_closures))
        self.assertEqual(fixture.assert_session_disposed(sid), 404)

    def test_standalone_sdk_fixture_preflight(self):
        fixture = McpFixture()
        try:
            self.assertEqual(fixture.preflight(), 0)
        finally:
            fixture.stop()
        self.assertEqual(fixture.calls, [{"kind": "tool_call", "name": "echo", "args": {"message": "MCP-INITIAL-013"}}])

    def test_positive_guidance_schema_call_result_and_history(self):
        fixture, bridge, result = self.scenario()
        try:
            self.assertTrue(bridge.requests)
            first = bridge.requests[0]
            tools = first.get("tools", [])
            echo = next((t for t in tools if t.get("function", {}).get("name") == "echo_echo"), None)
            self.assertIsNotNone(echo)
            schema = echo["function"]["parameters"]
            self.assertEqual(schema.get("properties", {}).get("message", {}).get("type"), "string")
            self.assertEqual(schema.get("required"), ["message"])
            self.assertFalse(any(t.get("function", {}).get("name") == "echo_harmless" for t in tools))
            prompt = "\n".join(str(m.get("content", "")) for m in first.get("messages", []))
            fragment = "<mcp_instructions>\n  <server name=\"echo\">\n    ECHO-GUIDANCE-013\n  </server>\n</mcp_instructions>"
            self.assertIn(fragment, prompt)
            self.assertNotIn("execute", fragment.lower())
            self.assertGreaterEqual(len(bridge.requests), 2)
            self.assertIn("Echo: MCP-INITIAL-013", json.dumps(bridge.requests[1]))
            self.assert_tool_roundtrip(fixture, bridge, result, successful=True, callback_count=1)
            self.assert_deleted_session(fixture)
        finally:
            self.tear_down_scenario(fixture, bridge)

    def test_permission_ask_with_approval_and_rejection(self):
        for decision in ("once", "reject"):
            with self.subTest(decision=decision):
                fixture, bridge, result = self.scenario(policy="ask", permission_decision=decision)
                try:
                    asked = [event for event in result["events"] if event.get("event") == "permission.asked"]
                    self.assertTrue(asked)
                    self.assertTrue(all(event.get("sessionID") == result["sessionID"] for event in asked))
                    self.assertTrue(any((event.get("request", event).get("source") or {}).get("id") == "echo-call-013"
                                        for event in asked))
                    self.assertTrue(any(reply.get("id") == "req-permission-reply-013" and reply.get("ok") is True
                                        for reply in result["replies"]))
                    if decision == "once":
                        self.assert_tool_roundtrip(fixture, bridge, result, successful=True, callback_count=1)
                    else:
                        fixture.snapshot()
                        self.assertEqual(fixture.calls, [])
                        self.assertEqual(len([row for row in fixture.http_requests if row.get("rpcMethod") == "tools/call"]), 0)
                        self.assertEqual(len(bridge.requests), 1)
                        self.assertIn(result["history"].get("lastExecution", {}).get("status"), {"interrupted"})
                        pending = next(reply for reply in result["replies"] if reply.get("id") == "req-permission-final-013")
                        self.assertEqual(pending.get("result"), [])
                        tool_messages = [message for message in result["history"].get("messages", [])
                                         if message.get("role") == "tool" and message.get("tool_call_id") == "echo-call-013"]
                        self.assertLessEqual(len(tool_messages), 1)
                        if tool_messages:
                            self.assertEqual(json.loads(tool_messages[0].get("content", "")), {
                                "error": {"type": "aborted", "message": "The user declined this tool call"},
                                "content": []})
                        self.assertFalse(any(event.get("event") == "tool.completed"
                                             and event.get("callID") == "echo-call-013"
                                             for event in result["events"]))
                        self.assert_correlated_replies(result)
                finally:
                    self.tear_down_scenario(fixture, bridge)

    def test_agent_permission_deny(self):
        fixture, bridge, result = self.scenario(policy="deny")
        try:
            fixture.snapshot()
            self.assert_no_echo_advertised(bridge)
            self.assertEqual(fixture.calls, [])
            self.assertEqual(len([row for row in fixture.http_requests if row.get("rpcMethod") == "tools/call"]), 0)
            self.assert_no_success(result)
            self.assert_denied_tool_result(bridge, result)
        finally:
            self.tear_down_scenario(fixture, bridge)

    def test_session_permission_overrides_agent_allow(self):
        fixture, bridge, result = self.scenario(create_permissions=[
            {"action": "echo_echo", "resource": "*", "effect": "deny"}])
        try:
            fixture.snapshot()
            self.assert_no_echo_advertised(bridge)
            self.assertEqual(fixture.calls, [])
            self.assertEqual(len([row for row in fixture.http_requests if row.get("rpcMethod") == "tools/call"]), 0)
            self.assert_no_success(result)
            self.assert_denied_tool_result(bridge, result)
        finally:
            self.tear_down_scenario(fixture, bridge)

    def test_disabled_server_and_absent_project_profile(self):
        fixture, bridge, result = self.scenario(disabled=True)
        try:
            fixture.snapshot()
            self.assertTrue(bridge.profile.is_file())
            self.assertTrue(json.loads(bridge.profile.read_text())["mcp"]["servers"]["echo"]["disabled"])
            self.assert_no_echo_advertised(bridge)
            self.assertEqual(fixture.http_requests, [])
            self.assert_no_success(result)
        finally:
            self.tear_down_scenario(fixture, bridge)
        fixture, bridge, result = self.scenario(absent_profile=True)
        try:
            fixture.snapshot()
            self.assertFalse(bridge.profile.exists())
            self.assertTrue(bridge.requests)
            self.assert_no_echo_advertised(bridge)
            self.assertEqual(fixture.http_requests, [])
            self.assert_no_success(result)
        finally:
            self.tear_down_scenario(fixture, bridge)

    def test_unreachable_and_empty_catalog(self):
        for mode, disabled in (("normal", False), ("empty", False)):
            fixture = McpFixture(mode)
            bridge = JsonlBridge(fixture)
            try:
                if mode == "normal":
                    profile = json.loads(bridge.profile.read_text())
                    profile["mcp"]["servers"]["echo"]["url"] = f"http://127.0.0.1:{free_port()}/mcp"
                    bridge.profile.write_text(json.dumps(profile), encoding="utf-8")
                result = bridge.run("mcp-unavailable-013", "mcp-unavailable-item-013")
                fixture.snapshot()
                self.assert_no_echo_advertised(bridge)
                self.assertEqual(fixture.calls, [])
                self.assert_no_success(result)
            finally:
                self.tear_down_scenario(fixture, bridge)

    def test_tool_iserror_protocol_error_and_timeout_are_correlated_failures(self):
        for mode, callback_count in (("iserror", 1), ("protocol-error", 0), ("delay", 1)):
            with self.subTest(mode=mode):
                fixture, bridge, result = self.scenario(mode=mode)
                try:
                    self.assertGreaterEqual(len(bridge.requests), 2)
                    self.assert_tool_roundtrip(fixture, bridge, result, successful=False, callback_count=callback_count)
                    self.assert_deleted_session(fixture)
                finally:
                    self.tear_down_scenario(fixture, bridge)

    def test_positive_path_repeats_with_fresh_fixture(self):
        fixture, bridge, result = self.scenario()
        try:
            fixture.snapshot()
            self.assertEqual(len(fixture.calls), 1)
            self.assert_tool_roundtrip(fixture, bridge, result, successful=True, callback_count=1)
            self.assert_deleted_session(fixture)
            self.assertIn("Echo: MCP-INITIAL-013", json.dumps(result["history"]))
        finally:
            self.tear_down_scenario(fixture, bridge)

    @unittest.skipUnless(os.environ.get("OPENCODE_TEST_EVERYTHING_BIN") and os.environ.get("OPENCODE_TEST_NODE24"),
                         "operator Everything server paths were not supplied")
    def test_operator_everything_real_server(self):
        node = Path(os.environ["OPENCODE_TEST_NODE24"]).resolve()
        binary = Path(os.environ["OPENCODE_TEST_EVERYTHING_BIN"]).resolve()
        self.assertTrue(node.is_file())
        self.assertTrue(binary.is_file())
        tmp = tempfile.TemporaryDirectory(prefix="everything-guidance-")
        port = free_port()
        env = {"PATH": f"{node.parent}:/usr/bin:/bin", "HOME": tmp.name, "TMPDIR": tmp.name,
               "XDG_CONFIG_HOME": str(Path(tmp.name) / "config"), "XDG_DATA_HOME": str(Path(tmp.name) / "data"),
               "XDG_CACHE_HOME": str(Path(tmp.name) / "cache"), "XDG_STATE_HOME": str(Path(tmp.name) / "state"),
               "HOST": "127.0.0.1", "PORT": str(port)}
        server = subprocess.Popen([str(node), str(binary), "streamableHttp"], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        fixture = type("OperatorFixture", (), {"port": port, "calls": [], "proc": server,
                                                  "stop": lambda self: _stop_operator(server, tmp)})()
        bridge = None
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and server.poll() is None:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=.1):
                        break
                except OSError:
                    time.sleep(.05)
            else:
                raise RuntimeError("Everything MCP server did not start")
            bridge = JsonlBridge(fixture)
            profile = json.loads(bridge.profile.read_text())
            profile["mcp"]["servers"]["echo"]["url"] = f"http://127.0.0.1:{port}/mcp"
            profile["mcp"]["servers"]["echo"]["timeout"] = {"startup": 5000, "catalog": 5000, "execution": 5000}
            bridge.profile.write_text(json.dumps(profile), encoding="utf-8")
            result = bridge.run("everything-guidance-013", "everything-item-013")
            first = bridge.requests[0]
            echo = next(t for t in first.get("tools", []) if t.get("function", {}).get("name") == "echo_echo")
            self.assertEqual(echo["function"]["parameters"], {
                "type": "object", "$schema": "https://json-schema.org/draft/2020-12/schema",
                "properties": {"message": {"type": "string", "description": "Message to echo"}},
                "required": ["message"]})
            content = "\n".join(str(m.get("content", "")) for m in first.get("messages", []))
            fragment_start = content.index("<mcp_instructions>")
            fragment_end = content.index("</mcp_instructions>", fragment_start) + len("</mcp_instructions>")
            fragment = content[fragment_start:fragment_end]
            rendered = "\n".join(line[4:] if line.startswith("    ") else line for line in
                                  fragment.splitlines()[2:-2])
            rendered = rendered.rstrip("\n")
            self.assertEqual(len(rendered.encode("utf-8")), EVERYTHING_GUIDANCE_LENGTH)
            self.assertEqual(hashlib.sha256(rendered.encode("utf-8")).hexdigest(), EVERYTHING_GUIDANCE_SHA256)
            self.assertNotIn("execute", fragment.lower())
            self.assertGreaterEqual(len(bridge.requests), 2)
            self.assertIn("Echo: MCP-INITIAL-013", json.dumps(bridge.requests[1]))
            self.assert_correlated_replies(result)
            self.assertIn("Echo: MCP-INITIAL-013", json.dumps(result["history"].get("messages", [])))
        finally:
            if bridge:
                bridge.close()
            _stop_operator(server, tmp)

    def assert_no_echo_advertised(self, bridge):
        self.assertTrue(bridge.requests)
        first = bridge.requests[0]
        self.assertFalse(any(t.get("function", {}).get("name") == "echo_echo"
                             for t in first.get("tools", [])))
        fragment = "\n".join(str(m.get("content", "")) for m in first.get("messages", []))
        self.assertNotIn('<server name="echo">', fragment)

    def assert_no_success(self, result):
        self.assertFalse(any("Echo: MCP-INITIAL-013" in json.dumps(x) for x in result["messages"]))
        self.assertFalse(any("Echo: MCP-INITIAL-013" in json.dumps(x) for x in result["history"].get("messages", [])))


def _stop_operator(process, tmp):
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
