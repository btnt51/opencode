"""Public, loopback-only acceptance tests for shared logical-Step recovery.

Runtime execution is intentionally owned by the coordinator; this module only
defines deterministic public CLI/JSONL and HTTP cases.
"""

import json
import os
import queue
import select
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen


BIN = os.environ.get("OPENCODE_RUST_BIN")
BUN = os.environ.get("OPENCODE_BUN")
BRIDGE = os.environ.get("OPENCODE_BRIDGE_HOST")
TOKEN = "m3d-synthetic-token-12345678901234567890"
CONTINUE = "The previous response was interrupted. Continue from where you left off without repeating completed content."


def private_env(home, **values):
    home = Path(home)
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home)}
    for name in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        target = home / name.lower()
        target.mkdir(parents=True, exist_ok=True)
        env[name] = str(target)
    env.update(values)
    return env


class Provider:
    """Scripted local OpenAI-compatible endpoint with request capture/gates."""

    class Server(ThreadingHTTPServer):
        allow_reuse_address = True

    def __init__(self, replies, port=0):
        self.replies = queue.Queue()
        for reply in replies:
            self.replies.put(reply)
        self.requests = []
        self.request_times = []
        self.arrived = queue.Queue()
        self.server = None
        self.thread = None
        self.port = port

    def start(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                request = json.loads(body)
                owner.requests.append(request)
                owner.request_times.append(int(time.time() * 1000))
                owner.arrived.put(request)
                reply = owner.replies.get(timeout=30)
                status, headers, payload = reply[:3]
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                if payload is not None:
                    self.wfile.write(payload)
                    self.wfile.flush()
                if len(reply) == 4:
                    reply[3].wait(timeout=60)

        self.server = self.Server(("127.0.0.1", self.port), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_port}/v1"

    def wait_request(self, timeout=10):
        return self.arrived.get(timeout=timeout)

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=2)


class JsonlAgent:
    def __init__(self, directory, provider, extra=(), db=None, model="m3d-test", accounting="logical", recovery="managed",
                 max_steps=None, tool_policy=None):
        self.temp = tempfile.TemporaryDirectory(prefix="m3d-")
        self.profile = Path(self.temp.name) / "profile"
        self.profile.mkdir()
        self.db = db or self.profile / "db.sqlite"
        self.env = private_env(self.temp.name, OPENROUTER_API_KEY=TOKEN)
        command = [BIN, "agent", "--directory", str(directory), "--db", str(self.db),
                   "--base-url", provider.url, "--model", model, "--allow-provider-env", "OPENROUTER_API_KEY",
                   "--bun", BUN, "--host", BRIDGE, "--restart-recovery", recovery,
                   "--step-accounting", accounting, *extra]
        if max_steps is not None:
            command.extend(["--max-steps", str(max_steps)])
        if tool_policy is not None:
            command.extend(["--tool-policy", tool_policy])
        self.proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, bufsize=1, env=self.env,
        )
        try:
            self.lines = queue.Queue()
            self.reader = threading.Thread(target=self._read, daemon=True)
            self.reader.start()
            self.events = []
            self.claimed = set()
            self._wait(lambda x: x.get("event") == "ready", timeout=75)
        except BaseException:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=10)
            self.temp.cleanup()
            raise

    def _read(self):
        for line in self.proc.stdout:
            try:
                self.lines.put(json.loads(line))
            except json.JSONDecodeError:
                continue

    def _wait(self, predicate, timeout=10):
        for index, item in enumerate(self.events):
            if index not in self.claimed and predicate(item):
                self.claimed.add(index)
                return item
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            item = self.lines.get(timeout=max(.01, deadline - time.monotonic()))
            if predicate(item):
                return item
            self.events.append(item)
        raise AssertionError("timed out waiting for public JSONL response/event")

    def command(self, ident, op, **fields):
        self.proc.stdin.write(json.dumps({"id": ident, "op": op, **fields}) + "\n")
        self.proc.stdin.flush()
        return self._wait(lambda x: x.get("id") == ident and ("result" in x or "error" in x))

    def event(self, name, session, timeout=30):
        return self._wait(lambda x: x.get("event") == name and x.get("sessionID") == session, timeout)

    def kill(self):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=10)
        self.reader.join(timeout=2)
        self.temp.cleanup()

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        self.temp.cleanup()


class HttpAgent:
    def __init__(self, directory, provider, db=None, model="m3d-http", accounting="logical", recovery="managed",
                 max_steps=None, tool_policy=None):
        self.temp = tempfile.TemporaryDirectory(prefix="m3d-http-")
        self.db = Path(db) if db else Path(self.temp.name) / "db.sqlite"
        self.env = private_env(self.temp.name, OPENROUTER_API_KEY=TOKEN, OPENCODE_RUST_HTTP_TOKEN=TOKEN)
        command = [BIN, "serve", "--db", str(self.db), "--directory", str(directory),
                   "--base-url", provider.url, "--model", model, "--allow-provider-env", "OPENROUTER_API_KEY",
                   "--bun", BUN, "--host", BRIDGE, "--port", "0", "--restart-recovery", recovery,
                   "--step-accounting", accounting]
        if max_steps is not None:
            command.extend(["--max-steps", str(max_steps)])
        if tool_policy is not None:
            command.extend(["--tool-policy", tool_policy])
        self.proc = subprocess.Popen(
            command,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=self.env,
        )
        try:
            readable, _, _ = select.select([self.proc.stdout], [], [], 70)
            if not readable:
                raise TimeoutError("HTTP service readiness exceeded the public startup bound")
            ready = json.loads(self.proc.stdout.readline())
            if ready.get("protocol") != "m2b/2":
                raise AssertionError("HTTP readiness must advertise m2b/2")
            self.base = ready["url"]
            self.events = queue.Queue()
            self.seen = []
            self.claimed = set()
            self.sse = None
            self.reader = threading.Thread(target=self._read_events, daemon=True)
            self.reader.start()
            self.wait_event("connected", None)
        except BaseException:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=10)
            self.temp.cleanup()
            raise

    def _read_events(self):
        request = Request(self.base + "/experimental/m2/events", headers={"Authorization": f"Bearer {TOKEN}"})
        with urlopen(request, timeout=10) as response:
            event = None
            data = []
            while True:
                raw = response.readline()
                if not raw:
                    return
                line = raw.decode("utf-8").rstrip("\r\n")
                if not line:
                    if event is not None and data:
                        self.events.put((event, json.loads("\n".join(data))))
                    event, data = None, []
                    continue
                if line.startswith("event: "):
                    event = line[7:]
                if line.startswith("data: "):
                    data.append(line[6:])

    def command(self, ident, op, **fields):
        body = json.dumps({"id": ident, "op": op, **fields}).encode()
        request = Request(self.base + "/experimental/m2/command", body,
                          {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read())

    def wait_event(self, name, session, timeout=30):
        predicate = lambda event, payload: event == name and (session is None or payload.get("sessionID") == session)
        for index, (event, payload) in enumerate(self.seen):
            if index not in self.claimed and predicate(event, payload):
                self.claimed.add(index)
                return payload
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            event, payload = self.events.get(timeout=max(.01, end - time.monotonic()))
            self.seen.append((event, payload))
            if predicate(event, payload):
                self.claimed.add(len(self.seen) - 1)
                return payload
        raise AssertionError("timed out waiting for public SSE event")

    def close(self):
        try:
            self.command("close", "close")
        finally:
            self.proc.wait(timeout=10)
            self.reader.join(timeout=2)
            self.temp.cleanup()


class BridgeHost:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3d-bridge-")
        self.proc = subprocess.Popen([BIN, "bridge", "--bun", BUN, "--host", BRIDGE],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, bufsize=1,
                                     env=private_env(self.temp.name))
        self.next_id = 1
        self.responses = queue.Queue()
        self.write_lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.proc.stdout:
            try:
                self.responses.put(json.loads(line))
            except json.JSONDecodeError:
                continue

    def send(self, ident, op, **fields):
        with self.write_lock:
            self.proc.stdin.write(json.dumps({"id": ident, "op": op, **fields}) + "\n")
            self.proc.stdin.flush()

    def receive(self, ident, timeout=15):
        deferred = []
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            response = self.responses.get(timeout=max(.01, deadline - time.monotonic()))
            if response.get("id") == ident:
                for item in deferred:
                    self.responses.put(item)
                return response
            deferred.append(response)
        for item in deferred:
            self.responses.put(item)
        raise AssertionError("timed out waiting for public bridge response")

    def call(self, op, **fields):
        ident = self.next_id
        self.next_id += 1
        self.send(ident, op, **fields)
        return self.receive(ident)

    def call_with_timeout(self, op, timeout, **fields):
        ident = self.next_id
        self.next_id += 1
        self.send(ident, op, **fields)
        return self.receive(ident, timeout=timeout)

    def close(self):
        if self.proc.poll() is None:
            self.call("close")
            self.proc.wait(timeout=10)
        self.reader.join(timeout=2)
        self.temp.cleanup()


class M3DRecoveryTests(unittest.TestCase):
    """Every provider and database is temporary and local to this test."""

    @classmethod
    def setUpClass(cls):
        if not (BIN and BUN and BRIDGE):
            raise RuntimeError("root must supply OPENCODE_RUST_BIN, OPENCODE_BUN and OPENCODE_BRIDGE_HOST")

    def plugin_fixture(self, mode, directory, suffix="", assignment=None):
        modules = Path(directory) / "node_modules"
        package_scope = modules / "@opencode"
        package_scope.mkdir(parents=True, exist_ok=True)
        workspace = Path(__file__).resolve().parents[2]
        if not (package_scope / "plugin").exists():
            (package_scope / "plugin").symlink_to(workspace / "packages" / "plugin", target_is_directory=True)
        if not (modules / "effect").exists():
            (modules / "effect").symlink_to(
                workspace / "packages" / "sdk" / "node_modules" / "effect", target_is_directory=True
            )
        source = Path(__file__).parent / "fixtures" / "m3d" / f"retry_{mode}.ts"
        text = source.read_text(encoding="utf-8").replace("__M3D_TEMP_DIRECTORY__", str(directory))
        text = text.replace(f"fixture.retry.{mode}", f"fixture.retry.{mode}{suffix}")
        if assignment:
            text = text.replace("event.decision = { retry: true, delay: Number.NaN }", assignment)
        target = Path(directory) / f"retry_{mode}{suffix}.ts"
        target.write_text(text, encoding="utf-8")
        return target

    def wait_plugin_events(self, path, count, timeout=15):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if path.exists():
                rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
                if len(rows) >= count:
                    return rows
            time.sleep(.01)
        raise AssertionError("timed out waiting for public plugin fixture observation")

    def test_http503_then_partial_eof_then_success_is_one_logical_step(self):
        provider = Provider([
            (503, {"Content-Type": "application/json"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"Partial\"},\"finish_reason\":null}]}\n\n"),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\" remainder\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        agent = None
        try:
            agent = JsonlAgent(Path.cwd(), provider)
            agent.command("c", "session.create", sessionID="m3d-retry")
            agent.command("p", "session.prompt", sessionID="m3d-retry", itemID="root", text="Say hello")
            [provider.wait_request() for _ in range(3)]
            terminal = agent.event("execution.completed", "m3d-retry")
            settled = agent.event("execution.period.settled", "m3d-retry")
            self.assertEqual("execution.completed", terminal["event"])
            self.assertEqual("execution.period.settled", settled["event"])
            history = agent.command("h", "session.history", sessionID="m3d-retry")
            self.assertTrue(history["ok"])
            messages = history["result"]["messages"]
            self.assertEqual(["user", "assistant", "user", "assistant"], [x["role"] for x in messages])
            self.assertEqual(messages[0]["content"], "Say hello")
            self.assertEqual("Partial", messages[1]["content"])
            self.assertEqual("error", messages[1]["finish"])
            self.assertEqual({"code": "PROVIDER_PROTOCOL"}, messages[1]["error"])
            self.assertEqual(CONTINUE, messages[2]["content"])
            self.assertEqual("synthetic", messages[2]["type"])
            self.assertNotIn("itemID", messages[2])
            self.assertEqual(" remainder", messages[3]["content"])
            self.assertNotEqual(messages[1]["id"], messages[3]["id"])
            self.assertEqual(1, history["result"]["lastExecution"]["steps"])
            self.assertEqual(3, history["result"]["lastExecution"]["physicalAttempts"])
            self.assertEqual(3, len(provider.requests))
            retry_events = [x for x in agent.events if x.get("event") == "retry.scheduled"]
            self.assertEqual(2, len(retry_events))
            self.assertEqual([1, 1], [x["step"] for x in retry_events])
            self.assertEqual([2, 3], [x["attempt"] for x in retry_events])
            self.assertEqual([2, 3], [x["retryAttempt"] for x in retry_events])
            self.assertEqual(["retry", "continue"], [x["mode"] for x in retry_events])
            self.assertEqual(["PROVIDER_FAILED", "PROVIDER_PROTOCOL"], [x["code"] for x in retry_events])
            request_messages = provider.requests[2]["messages"]
            self.assertEqual(["user", "assistant", "user"], [x["role"] for x in request_messages[-3:]])
            self.assertEqual(["Say hello", "Partial", CONTINUE], [x["content"] for x in request_messages[-3:]])
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_completed_echo_is_not_replayed_across_second_step_continuation(self):
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call-once","type":"function","function":{"name":"echo","arguments":"{\\"text\\":\\"hello\\"}"}}]},"finish_reason":"tool_calls"}]}\n\ndata: [DONE]\n\n'),
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"content":"Part"},"finish_reason":null}]}\n\n'),
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"content":" done"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        agent = None
        try:
            agent = JsonlAgent(Path.cwd(), provider)
            agent.command("c", "session.create", sessionID="m3d-echo")
            agent.command("p", "session.prompt", sessionID="m3d-echo", itemID="root", text="Use echo once, then answer")
            [provider.wait_request() for _ in range(3)]
            agent.event("execution.completed", "m3d-echo")
            agent.event("execution.period.settled", "m3d-echo")
            history = agent.command("h", "session.history", sessionID="m3d-echo")["result"]
            messages = history["messages"]
            self.assertEqual(2, history["lastExecution"]["steps"])
            self.assertEqual(3, history["lastExecution"]["physicalAttempts"])
            self.assertEqual("Use echo once, then answer", messages[0]["content"])
            tool_calls = [call for message in messages if message.get("role") == "assistant"
                          for call in message.get("tool_calls", [])]
            tool_messages = [message for message in messages if message.get("role") == "tool"]
            self.assertEqual(1, len(tool_calls))
            self.assertEqual("call-once", tool_calls[0]["id"])
            self.assertEqual(1, len(tool_messages))
            self.assertEqual("JS:hello", tool_messages[0]["content"])
            self.assertEqual("call-once", tool_messages[0]["tool_call_id"])
            partial = next(message for message in messages
                           if message.get("role") == "assistant" and message.get("finish") == "error")
            self.assertEqual("Part", partial["content"])
            self.assertEqual({"code": "PROVIDER_PROTOCOL"}, partial["error"])
            synthetic = [message for message in messages if message.get("type") == "synthetic"]
            self.assertEqual(1, len(synthetic))
            self.assertEqual(CONTINUE, synthetic[0]["content"])
            self.assertNotIn("itemID", synthetic[0])
            successful = next(message for message in messages
                              if message.get("role") == "assistant" and message.get("finish") != "error"
                              and message.get("content") == " done")
            self.assertNotEqual(partial["id"], successful["id"])
            call_message = next(message for message in messages
                                if message.get("role") == "assistant" and message.get("tool_calls"))
            self.assertLess(messages.index(call_message), messages.index(tool_messages[0]))
            self.assertLess(messages.index(tool_messages[0]), messages.index(partial))
            self.assertLess(messages.index(partial), messages.index(synthetic[0]))
            self.assertLess(messages.index(synthetic[0]), messages.index(successful))
            last_request = provider.requests[2]["messages"]
            call_request_index = next(index for index, message in enumerate(last_request)
                                      if message.get("role") == "assistant" and message.get("tool_calls"))
            tool_request_index = next(index for index, message in enumerate(last_request)
                                      if message.get("role") == "tool" and message.get("tool_call_id") == "call-once")
            partial_request_index = next(index for index, message in enumerate(last_request)
                                         if message.get("role") == "assistant" and message.get("content") == "Part")
            synthetic_request_index = next(index for index, message in enumerate(last_request)
                                           if message.get("role") == "user" and message.get("content") == CONTINUE)
            self.assertLess(call_request_index, tool_request_index)
            self.assertLess(tool_request_index, partial_request_index)
            self.assertLess(partial_request_index, synthetic_request_index)
            retry_events = [event for event in agent.events
                            if event.get("event") == "retry.scheduled" and event.get("sessionID") == "m3d-echo"]
            self.assertEqual(1, len(retry_events))
            self.assertEqual((2, "PROVIDER_PROTOCOL", "continue", 2, 2),
                             (retry_events[0]["step"], retry_events[0]["code"], retry_events[0]["mode"], retry_events[0]["attempt"], retry_events[0]["retryAttempt"]))
            self.assertEqual(1, len([event for event in agent.events
                                    if event.get("event") == "tool.completed" and event.get("sessionID") == "m3d-echo"]))
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_native_mixed_recovery_exhaustion_is_ten_decisions_and_eleven_attempts(self):
        partial = (200, {"Content-Type": "text/event-stream"},
                   b'data: {"choices":[{"index":0,"delta":{"content":"partial"}}]}\n\n')
        provider = Provider([
            (503, {"Content-Type": "application/json", "x-should-retry": "false"}, b'{"error":{"message":"busy"}}'),
            *([partial] * 10),
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"must not run"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-mixed-exhaustion-")
        agent = None
        try:
            plugin = self.plugin_fixture("promise", Path(temp.name), assignment="event.decision = { retry: true, delay: 0 }")
            agent = JsonlAgent(Path.cwd(), provider, extra=("--plugin", str(plugin), "--plugin-mode", "promise"))
            created = agent.command("c", "session.create", sessionID="m3d-mixed-exhaustion")
            self.assertTrue(created["ok"], f"public session.create failed: {created}")
            prompted = agent.command("p", "session.prompt", sessionID="m3d-mixed-exhaustion", itemID="root", text="Exhaust recovery")
            self.assertTrue(prompted["ok"], f"public session.prompt failed: {prompted}")
            [provider.wait_request(timeout=15) for _ in range(11)]
            terminal = agent.event("execution.failed", "m3d-mixed-exhaustion", timeout=20)
            self.assertEqual("PROVIDER_PROTOCOL", terminal["code"])
            agent.event("execution.period.settled", "m3d-mixed-exhaustion")
            self.assertEqual(11, len(provider.requests))
            with self.assertRaises(queue.Empty):
                provider.arrived.get(timeout=.2)
            schedules = [x for x in agent.events if x.get("event") == "retry.scheduled"]
            self.assertEqual(10, len(schedules))
            self.assertEqual(list(range(2, 12)), [x["retryAttempt"] for x in schedules])
            self.assertEqual([1] * 10, [x["step"] for x in schedules])
            rows = [json.loads(line) for line in (Path(temp.name) / "events.jsonl").read_text().splitlines()]
            self.assertEqual(list(range(2, 12)), [x["event"]["attempt"] for x in rows if x["kind"] == "entered"])
            history = agent.command("h", "session.history", sessionID="m3d-mixed-exhaustion")["result"]
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(11, history["lastExecution"]["physicalAttempts"])
            self.assertEqual(9, len([x for x in history["messages"] if x.get("type") == "synthetic"]))
        finally:
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_final_permitted_step_sends_no_tools_even_for_recovery(self):
        provider = Provider([
            (503, {"Content-Type": "application/json", "x-should-retry": "false"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"forbidden-call","type":"function","function":{"name":"echo","arguments":"{\\"text\\":\\"no\\"}"}}]},"finish_reason":"tool_calls"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-final-step-tools-")
        agent = None
        try:
            plugin = self.plugin_fixture("promise", Path(temp.name), assignment="event.decision = { retry: true, delay: 0 }")
            agent = JsonlAgent(Path.cwd(), provider,
                               extra=("--max-steps", "1", "--plugin", str(plugin), "--plugin-mode", "promise"))
            created = agent.command("c", "session.create", sessionID="m3d-final-tools")
            self.assertTrue(created["ok"], f"public session.create failed: {created}")
            prompted = agent.command("p", "session.prompt", sessionID="m3d-final-tools", itemID="root", text="No tool on final step")
            self.assertTrue(prompted["ok"], f"public session.prompt failed: {prompted}")
            [provider.wait_request(timeout=15) for _ in range(2)]
            agent.event("execution.failed", "m3d-final-tools")
            agent.event("execution.period.settled", "m3d-final-tools")
            self.assertEqual(2, len(provider.requests))
            with self.assertRaises(queue.Empty):
                provider.arrived.get(timeout=.2)
            self.assertTrue(all(request.get("tool_choice") == "none" for request in provider.requests))
            history = agent.command("h", "session.history", sessionID="m3d-final-tools")["result"]
            self.assertFalse(any(x.get("role") == "tool" or x.get("tool_call_id") == "forbidden-call"
                                 for x in history["messages"]))
            self.assertFalse(any(x.get("event") == "tool.completed" for x in agent.events))
        finally:
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_incomplete_echo_arguments_fail_linked_without_tool_execution(self):
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call-incomplete","type":"function","function":{"name":"echo","arguments":"{\\"text\\":"}}]},"finish_reason":"tool_calls"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        agent = None
        try:
            agent = JsonlAgent(Path.cwd(), provider)
            agent.command("c", "session.create", sessionID="m3d-tool-failure")
            agent.command("p", "session.prompt", sessionID="m3d-tool-failure", itemID="root", text="Do not execute incomplete echo")
            provider.wait_request()
            terminal = agent.event("execution.failed", "m3d-tool-failure")
            settled = agent.event("execution.period.settled", "m3d-tool-failure")
            self.assertEqual("TOOL_FAILED", terminal["code"])
            self.assertEqual("execution.period.settled", settled["event"])
            self.assertEqual("failed", settled["outcome"])
            self.assertEqual("TOOL_FAILED", settled["code"])
            history = agent.command("h", "session.history", sessionID="m3d-tool-failure")["result"]
            results = [x for x in history["messages"] if x["role"] == "tool"]
            self.assertEqual(["user", "assistant", "tool"], [x["role"] for x in history["messages"]])
            self.assertEqual(1, len(results))
            self.assertEqual("echo", results[0]["name"])
            self.assertEqual("TOOL_FAILED", results[0]["content"])
            self.assertEqual("call-incomplete", results[0]["tool_call_id"])
            self.assertEqual("TOOL_FAILED", history["messages"][1]["error"]["code"])
            self.assertEqual("error", history["messages"][1]["finish"])
            self.assertEqual("call-incomplete", history["messages"][1]["tool_calls"][0]["id"])
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(1, history["lastExecution"]["physicalAttempts"])
            self.assertEqual(1, len(provider.requests))
            self.assertFalse(any(x.get("type") == "synthetic" for x in history["messages"]))
            observed = [*agent.events, terminal, settled]
            self.assertFalse(any(x.get("event") in {"execution.completed", "retry.scheduled", "tool.completed"}
                                 for x in observed))
            self.assertFalse(any(x.get("event") == "tool.completed" and x.get("callID") == "call-incomplete"
                                 for x in observed))
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_incomplete_echo_arguments_at_eof_continue_with_synthetic_history(self):
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call-incomplete","type":"function","function":{"name":"echo","arguments":"{\\"text\\":"}}]},"finish_reason":null}]}\n\n'),
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"content":"continued"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        agent = None
        try:
            agent = JsonlAgent(Path.cwd(), provider)
            agent.command("c", "session.create", sessionID="m3d-tool-eof")
            agent.command("p", "session.prompt", sessionID="m3d-tool-eof", itemID="root", text="Continue the response")
            [provider.wait_request() for _ in range(2)]
            terminal = agent.event("execution.completed", "m3d-tool-eof")
            settled = agent.event("execution.period.settled", "m3d-tool-eof")
            self.assertEqual("execution.completed", terminal["event"])
            self.assertEqual("execution.period.settled", settled["event"])
            self.assertEqual("succeeded", settled["outcome"])
            self.assertIsNone(settled["code"])
            history = agent.command("h", "session.history", sessionID="m3d-tool-eof")["result"]
            messages = history["messages"]
            self.assertEqual(["user", "assistant", "tool", "user", "assistant"], [x["role"] for x in messages])
            self.assertEqual("PROVIDER_PROTOCOL", messages[1]["error"]["code"])
            self.assertEqual("error", messages[1]["finish"])
            self.assertEqual("call-incomplete", messages[1]["tool_calls"][0]["id"])
            self.assertEqual("TOOL_FAILED", messages[2]["content"])
            self.assertEqual("call-incomplete", messages[2]["tool_call_id"])
            self.assertEqual(CONTINUE, messages[3]["content"])
            self.assertEqual("synthetic", messages[3]["type"])
            self.assertEqual("continued", messages[4]["content"])
            self.assertNotEqual(messages[1]["id"], messages[4]["id"])
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(2, history["lastExecution"]["physicalAttempts"])
            self.assertEqual(2, len(provider.requests))
            retry_events = [x for x in agent.events if x.get("event") == "retry.scheduled"]
            self.assertEqual(1, len(retry_events))
            self.assertEqual(1, retry_events[0]["step"])
            self.assertEqual(2, retry_events[0]["attempt"])
            self.assertEqual(2, retry_events[0]["retryAttempt"])
            self.assertEqual("continue", retry_events[0]["mode"])
            self.assertEqual("PROVIDER_PROTOCOL", retry_events[0]["code"])
            request_messages = provider.requests[1]["messages"]
            self.assertEqual("assistant", request_messages[-3]["role"])
            self.assertEqual("tool", request_messages[-2]["role"])
            self.assertEqual("call-incomplete", request_messages[-2]["tool_call_id"])
            self.assertEqual(CONTINUE, request_messages[-1]["content"])
            observed = [*agent.events, terminal, settled]
            self.assertFalse(any(x.get("event") == "tool.completed" and x.get("callID") == "call-incomplete"
                                 for x in observed))
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_provider_requests_are_loopback_only(self):
        provider = Provider([]).start()
        try:
            self.assertEqual("127.0.0.1", provider.server.server_address[0])
            self.assertTrue(provider.url.startswith("http://127.0.0.1:"))
        finally:
            provider.close()

    def test_http_retry_preserves_logical_step_and_additive_attempt_events(self):
        provider = Provider([
            (503, {"Content-Type": "application/json"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"done\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        agent = None
        try:
            agent = HttpAgent(Path.cwd(), provider)
            self.assertEqual({"id": "c", "ok": True, "result": {"sessionID": "m3d-http"}},
                             agent.command("c", "session.create", sessionID="m3d-http"))
            agent.command("p", "session.prompt", sessionID="m3d-http", itemID="root", text="HTTP retry")
            provider.wait_request()
            provider.wait_request()
            agent.wait_event("execution.completed", "m3d-http")
            attempts = [agent.wait_event("attempt.started", "m3d-http") for _ in range(2)]
            agent.wait_event("execution.period.settled", "m3d-http")
            self.assertEqual(len(provider.requests), len(attempts))
            self.assertEqual(2, len(provider.requests))
            self.assertEqual([1, 2], [x["attempt"] for x in attempts])
            self.assertEqual([1, 2], [x["physicalAttempt"] for x in attempts])
            self.assertEqual([1, 1], [x["step"] for x in attempts])
            history = agent.command("h", "session.history", sessionID="m3d-http")
            self.assertEqual(1, history["result"]["lastExecution"]["steps"])
            self.assertEqual(2, history["result"]["lastExecution"]["physicalAttempts"])
            self.assertEqual("done", history["result"]["messages"][-1]["content"])
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_http_partial_eof_continuation_persists_synthetic_history(self):
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"HTTP partial"}}]}\n\n'),
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"HTTP done"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        agent = None
        try:
            agent = HttpAgent(Path.cwd(), provider)
            agent.command("c", "session.create", sessionID="m3d-http-continue")
            agent.command("p", "session.prompt", sessionID="m3d-http-continue", itemID="root", text="HTTP continuation")
            [provider.wait_request() for _ in range(2)]
            agent.wait_event("execution.completed", "m3d-http-continue")
            agent.wait_event("execution.period.settled", "m3d-http-continue")
            scheduled = agent.wait_event("retry.scheduled", "m3d-http-continue")
            self.assertEqual("continue", scheduled["mode"])
            self.assertEqual(2, scheduled["attempt"])
            self.assertEqual(2, scheduled["retryAttempt"])
            self.assertEqual(1, scheduled["step"])
            history = agent.command("h", "session.history", sessionID="m3d-http-continue")["result"]
            messages = history["messages"]
            self.assertEqual(["user", "assistant", "user", "assistant"], [x["role"] for x in messages])
            self.assertEqual("HTTP partial", messages[1]["content"])
            self.assertEqual("error", messages[1]["finish"])
            self.assertEqual(CONTINUE, messages[2]["content"])
            self.assertEqual("synthetic", messages[2]["type"])
            self.assertNotEqual(messages[1]["id"], messages[3]["id"])
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(2, history["lastExecution"]["physicalAttempts"])
            lowered = provider.requests[1]["messages"][-1]
            self.assertEqual({"role": "user", "content": CONTINUE}, lowered)
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_cli_plugin_mode_validation_precedes_readiness_and_provider_access(self):
        provider = Provider([]).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-invalid-")
        try:
            proc = subprocess.run(
                [BIN, "agent", "--directory", temp.name, "--db", str(Path(temp.name) / "db.sqlite"),
                 "--base-url", provider.url, "--model", "m3d-test", "--allow-provider-env", "OPENROUTER_API_KEY",
                 "--bun", BUN, "--host", BRIDGE, "--plugin-mode", "promise"],
                env=private_env(temp.name, OPENROUTER_API_KEY=TOKEN), capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(2, proc.returncode)
            self.assertEqual("", proc.stdout)
            self.assertEqual(0, len(provider.requests))
        finally:
            provider.close()
            temp.cleanup()

    def test_invalid_session_plugin_override_is_rejected_without_provider_access(self):
        provider = Provider([]).start()
        agent = None
        try:
            agent = JsonlAgent(Path.cwd(), provider)
            response = agent.command("invalid", "session.create", sessionID="m3d-invalid-plugin",
                                     plugins={"mode": "promise", "paths": ["relative-plugin.ts"]})
            self.assertFalse(response["ok"])
            self.assertEqual("INVALID_REQUEST", response["error"]["code"])
            self.assertEqual(0, len(provider.requests))
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_attempt_deadline_is_terminal_even_when_plugin_would_enable_retry(self):
        gate = threading.Event()
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"}, None, gate),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"must not run\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-deadline-")
        agent = None
        try:
            plugin = self.plugin_fixture("promise", Path(temp.name))
            agent = JsonlAgent(Path.cwd(), provider, extra=("--timeout-ms", "1000", "--plugin", str(plugin), "--plugin-mode", "promise"))
            agent.command("c", "session.create", sessionID="m3d-deadline")
            agent.command("p", "session.prompt", sessionID="m3d-deadline", itemID="root", text="deadline")
            provider.wait_request()
            terminal = agent.event("execution.failed", "m3d-deadline", timeout=5)
            self.assertEqual("PROVIDER_FAILED", terminal["code"])
            self.assertEqual(1, len(provider.requests))
            self.assertFalse((Path(temp.name) / "events.jsonl").exists())
        finally:
            gate.set()
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_native_effect_retry_interruption_settles_cleanup_without_next_request(self):
        provider = Provider([
            (503, {"Content-Type": "application/json", "x-should-retry": "false"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"must not run"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-native-effect-interrupt-")
        agent = None
        try:
            directory = Path(temp.name)
            plugin = self.plugin_fixture("effect", directory)
            (directory / "hold").touch()
            agent = JsonlAgent(Path.cwd(), provider,
                               extra=("--plugin", str(plugin), "--plugin-mode", "effect"))
            created = agent.command("c", "session.create", sessionID="m3d-effect-interrupt")
            self.assertTrue(created["ok"], f"public session.create failed: {created}")
            prompted = agent.command("p", "session.prompt", sessionID="m3d-effect-interrupt", itemID="root", text="Interrupt retry")
            self.assertTrue(prompted["ok"], f"public session.prompt failed: {prompted}")
            provider.wait_request()
            entered = self.wait_plugin_events(directory / "events.jsonl", 1)
            self.assertEqual("entered", entered[0]["kind"])
            interrupted = agent.command("i", "session.interrupt", sessionID="m3d-effect-interrupt")
            self.assertTrue(interrupted["ok"])
            rows = self.wait_plugin_events(directory / "events.jsonl", 2)
            self.assertIn("hook-exit", [x["kind"] for x in rows])
            terminal = agent.event("execution.interrupted", "m3d-effect-interrupt")
            self.assertEqual("user", terminal["reason"])
            self.assertEqual(1, len(provider.requests))
        finally:
            (Path(temp.name) / "release").touch()
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_unsupported_provider_protocol_cannot_be_enabled_by_plugin(self):
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"}, b"data: {broken\n\n"),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"must not retry\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-protocol-protection-")
        agent = None
        try:
            plugin = self.plugin_fixture("promise", Path(temp.name))
            agent = JsonlAgent(Path.cwd(), provider, extra=("--plugin", str(plugin), "--plugin-mode", "promise"))
            agent.command("c", "session.create", sessionID="m3d-protocol-protection")
            agent.command("p", "session.prompt", sessionID="m3d-protocol-protection", itemID="root", text="Unsupported protocol")
            provider.wait_request()
            terminal = agent.event("execution.failed", "m3d-protocol-protection")
            self.assertEqual("PROVIDER_PROTOCOL", terminal["code"])
            self.assertEqual(1, len(provider.requests))
            self.assertFalse((Path(temp.name) / "events.jsonl").exists())
        finally:
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_promise_cli_default_and_effect_session_override_dispatch_public_retry_hooks(self):
        provider = Provider([
            (503, {"Content-Type": "application/json", "x-should-retry": "false"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"promise\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
            (503, {"Content-Type": "application/json", "x-should-retry": "false"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"effect\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-plugins-")
        agent = None
        try:
            directory = Path(temp.name)
            promise = self.plugin_fixture("promise", directory)
            promise_second = self.plugin_fixture("promise", directory, ".second")
            effect = self.plugin_fixture("effect", directory)
            agent = JsonlAgent(Path.cwd(), provider,
                               extra=("--plugin", str(promise), "--plugin", str(promise_second), "--plugin-mode", "promise"))
            agent.command("c1", "session.create", sessionID="m3d-promise")
            agent.command("p1", "session.prompt", sessionID="m3d-promise", itemID="root1", text="Promise hook")
            [provider.wait_request() for _ in range(2)]
            agent.event("execution.completed", "m3d-promise")
            agent.command("c2", "session.create", sessionID="m3d-effect",
                          plugins={"mode": "effect", "paths": [str(effect)]})
            agent.command("c2-retry", "session.create", sessionID="m3d-effect",
                          plugins={"mode": "promise", "paths": [str(promise)]})
            agent.command("p2", "session.prompt", sessionID="m3d-effect", itemID="root2", text="Effect hook")
            [provider.wait_request() for _ in range(2)]
            agent.event("execution.completed", "m3d-effect")
            history1 = agent.command("h1", "session.history", sessionID="m3d-promise")["result"]
            history2 = agent.command("h2", "session.history", sessionID="m3d-effect")["result"]
            self.assertEqual("promise", history1["messages"][-1]["content"])
            self.assertEqual("effect", history2["messages"][-1]["content"])
            self.assertEqual({"mode": "promise", "paths": [str(promise), str(promise_second)]}, history1["pluginSelection"])
            self.assertEqual({"mode": "effect", "paths": [str(effect)]}, history2["pluginSelection"])
            self.assertNotIn("instance", history2["pluginSelection"])
            agent.close()
            agent = None
            events = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
            entered = [x["event"] for x in events if x["kind"] == "entered"]
            self.assertEqual(["m3d-promise", "m3d-promise", "m3d-effect"], [x["sessionID"] for x in entered])
            self.assertTrue(all(x["model"]["providerID"] == "native" for x in entered))
            self.assertEqual({"retry": False}, entered[0]["decision"])
            self.assertEqual({"retry": True, "delay": None}, entered[1]["decision"])
            self.assertEqual({"retry": False}, entered[2]["decision"])
            self.assertEqual(3, len([x for x in events if x["kind"] == "cleanup"]))
            self.assertEqual(1, len([x for x in events if x["kind"] == "hook-exit"]))
        finally:
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_host_retry_invalid_delay_is_null_and_provider_filter_is_honored(self):
        temp = tempfile.TemporaryDirectory(prefix="m3d-host-")
        host = None
        try:
            directory = Path(temp.name)
            plugin = self.plugin_fixture("promise", directory)
            host = BridgeHost()
            invalid = host.call("session.retry", instance="invalid-handle", event={})
            self.assertFalse(invalid["ok"])
            self.assertEqual("INVALID_REQUEST", invalid["error"]["code"])
            # The public host permits 60s of instance construction; leave 15s for transport and bounded cleanup.
            opened = host.call_with_timeout("instance.open", 75, mode="promise", directory=str(directory), plugins=[str(plugin)])
            self.assertTrue(opened["ok"])
            instance = opened["result"]["instance"]
            retry_event = {
                "sessionID": "m3d-host", "agent": "m2a",
                "model": {"id": "m3d-model", "providerID": "native"},
                "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"},
                "attempt": 2, "decision": {"retry": False},
            }
            bad_handle = host.call("session.retry", instance="invalid-handle", event=retry_event)
            self.assertFalse(bad_handle["ok"])
            self.assertEqual("INVALID_HANDLE", bad_handle["error"]["code"])
            native = host.call("session.retry", instance=instance, event=retry_event)
            self.assertEqual({"decision": {"retry": True, "delay": None}}, native["result"])
            other = json.loads(json.dumps(retry_event))
            other["sessionID"] = "m3d-other-provider"
            other["model"]["providerID"] = "other"
            filtered = host.call("session.retry", instance=instance, event=other)
            self.assertEqual({"decision": {"retry": False}}, filtered["result"])
            self.assertEqual(["m3d-host"], [json.loads(line)["event"]["sessionID"]
                                               for line in (directory / "events.jsonl").read_text().splitlines()
                                               if json.loads(line)["kind"] == "entered"])
            self.assertTrue(host.call("instance.dispose", instance=instance)["ok"])
            stale = host.call("session.retry", instance=instance, event=retry_event)
            self.assertFalse(stale["ok"])
            self.assertEqual("INVALID_HANDLE", stale["error"]["code"])
        finally:
            if host:
                host.close()
            temp.cleanup()

    def test_session_retry_cancel_waits_for_effect_finalizer_and_preserves_handle(self):
        temp = tempfile.TemporaryDirectory(prefix="m3d-retry-cancel-host-")
        host = None
        try:
            directory = Path(temp.name)
            plugin = self.plugin_fixture("effect", directory)
            (directory / "hold").touch()
            host = BridgeHost()
            opened = host.call("instance.open", mode="effect", directory=str(directory), plugins=[str(plugin)])
            self.assertTrue(opened["ok"])
            handle = opened["result"]["instance"]
            host.send("same-id", "session.retry.cancel", requestID="same-id")
            equal_ids = host.receive("same-id")
            self.assertFalse(equal_ids["ok"])
            self.assertEqual("INVALID_REQUEST", equal_ids["error"]["code"])
            host.send("17", "session.retry.cancel", requestID=17)
            typed_ids = host.receive("17")
            self.assertEqual({"cancelled": False}, typed_ids["result"])
            host.send("", "session.retry.cancel", requestID=0)
            empty_control = host.receive("")
            self.assertEqual({"cancelled": False}, empty_control["result"])
            event = {
                "sessionID": "m3d-cancel-host", "agent": "m2a",
                "model": {"id": "m3d-model", "providerID": "native"},
                "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"},
                "attempt": 2, "decision": {"retry": False},
            }
            host.send(17, "session.retry", instance=handle, event=event)
            entered = self.wait_plugin_events(directory / "events.jsonl", 1)
            self.assertEqual("entered", entered[0]["kind"])
            host.send("cancel-18", "session.retry.cancel", requestID=17)
            replies = [host.responses.get(timeout=10), host.responses.get(timeout=10)]
            self.assertEqual([17, "cancel-18"], [x["id"] for x in replies])
            self.assertFalse(replies[0]["ok"])
            self.assertEqual({"code": "CALL_FAILED", "message": "RPC call failed"}, replies[0]["error"])
            self.assertEqual({"cancelled": True}, replies[1]["result"])
            rows = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
            self.assertIn("hook-exit", [x["kind"] for x in rows])
            (directory / "release").touch()
            retried = host.call("session.retry", instance=handle, event=event)
            self.assertTrue(retried["ok"])
            self.assertTrue(host.call("instance.dispose", instance=handle)["ok"])
        finally:
            if host:
                host.close()
            temp.cleanup()

    def test_host_preserves_valid_delays_and_normalizes_invalid_plugin_delays_to_null(self):
        temp = tempfile.TemporaryDirectory(prefix="m3d-delay-host-")
        host = None
        try:
            directory = Path(temp.name)
            host = BridgeHost()
            cases = [
                ("promise", ".positive-infinity", "event.decision = { retry: true, delay: Number.POSITIVE_INFINITY }", None),
                ("effect", ".negative-infinity", "event.decision = { retry: true, delay: Number.NEGATIVE_INFINITY }", None),
                ("promise", ".negative", "event.decision = { retry: true, delay: -1 }", None),
                ("effect", ".missing", "event.decision = { retry: true }", None),
                ("promise", ".zero", "event.decision = { retry: true, delay: 0 }", 0),
                ("effect", ".fraction", "event.decision = { retry: true, delay: 1.5 }", 1.5),
            ]
            for index, (mode, suffix, assignment, expected) in enumerate(cases):
                plugin = self.plugin_fixture(mode, directory, suffix, assignment)
                opened = host.call("instance.open", mode=mode, directory=str(directory), plugins=[str(plugin)])
                self.assertTrue(opened["ok"])
                instance = opened["result"]["instance"]
                event = {
                    "sessionID": f"m3d-delay-{index}", "agent": "m2a",
                    "model": {"id": "m3d-model", "providerID": "native"},
                    "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"},
                    "attempt": 2, "decision": {"retry": False},
                }
                result = host.call("session.retry", instance=instance, event=event)
                self.assertTrue(result["ok"])
                self.assertIn("delay", result["result"]["decision"])
                self.assertEqual(expected, result["result"]["decision"].get("delay"))
                self.assertTrue(result["result"]["decision"]["retry"])
                self.assertTrue(host.call("instance.dispose", instance=instance)["ok"])
        finally:
            if host:
                host.close()
            temp.cleanup()

    def test_distinct_host_instances_keep_retry_registrations_and_cleanup_scoped(self):
        temp = tempfile.TemporaryDirectory(prefix="m3d-instance-isolation-")
        host = None
        try:
            root = Path(temp.name)
            directories = [root / "a", root / "b"]
            for directory in directories:
                directory.mkdir()
            plugins = [self.plugin_fixture("promise", directory, f".{name}")
                       for name, directory in zip(("a", "b"), directories)]
            host = BridgeHost()
            handles = []
            for directory, plugin in zip(directories, plugins):
                opened = host.call("instance.open", mode="promise", directory=str(directory), plugins=[str(plugin)])
                self.assertTrue(opened["ok"])
                handles.append(opened["result"]["instance"])
            for index, handle in enumerate(handles):
                event = {
                    "sessionID": f"m3d-instance-{index}", "agent": "m2a",
                    "model": {"id": "m3d-model", "providerID": "native"},
                    "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"},
                    "attempt": 2, "decision": {"retry": False},
                }
                self.assertTrue(host.call("session.retry", instance=handle, event=event)["ok"])
            for index, directory in enumerate(directories):
                rows = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
                self.assertEqual([f"m3d-instance-{index}"], [x["event"]["sessionID"] for x in rows if x["kind"] == "entered"])
            for handle, directory in zip(handles, directories):
                self.assertTrue(host.call("instance.dispose", instance=handle)["ok"])
                rows = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
                self.assertEqual(1, len([x for x in rows if x["kind"] == "cleanup"]))
        finally:
            if host:
                host.close()
            temp.cleanup()

    def test_reload_replaces_retry_registration_and_invalidates_old_handle(self):
        temp = tempfile.TemporaryDirectory(prefix="m3d-reload-")
        host = None
        try:
            directory = Path(temp.name)
            plugin = self.plugin_fixture("promise", directory)
            host = BridgeHost()
            # The public host permits 60s of instance construction; leave 15s for transport and bounded cleanup.
            opened = host.call_with_timeout("instance.open", 75, mode="promise", directory=str(directory), plugins=[str(plugin)])
            old = opened["result"]["instance"]
            event = {
                "sessionID": "m3d-reload", "agent": "m2a",
                "model": {"id": "m3d-model", "providerID": "native"},
                "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"},
                "attempt": 2, "decision": {"retry": False},
            }
            self.assertTrue(host.call("session.retry", instance=old, event=event)["ok"])
            reloaded = host.call("instance.reload", instance=old)
            self.assertTrue(reloaded["ok"])
            new = reloaded["result"]["instance"]
            self.assertNotEqual(old, new)
            stale = host.call("session.retry", instance=old, event=event)
            self.assertFalse(stale["ok"])
            self.assertEqual("INVALID_HANDLE", stale["error"]["code"])
            self.assertTrue(host.call("session.retry", instance=new, event=event)["ok"])
            self.assertTrue(host.call("instance.dispose", instance=new)["ok"])
            rows = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
            self.assertEqual(2, len([x for x in rows if x["kind"] == "entered"]))
            self.assertEqual(2, len([x for x in rows if x["kind"] == "cleanup"]))
        finally:
            if host:
                host.close()
            temp.cleanup()

    def test_legacy_logical_profile_recovers_original_step_and_counters(self):
        source = Path(__file__).parent / "fixtures" / "m3d" / "m3c-m3b-logical.sqlite"
        self.assertTrue(source.is_file(), "approved opaque M3C logical fixture is required")
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"recovered\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ], port=18083).start()
        agent = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-old-profile-")
        try:
            db = Path(temp.name) / "copy.sqlite"
            shutil.copyfile(source, db)
            agent = JsonlAgent(Path("/tmp"), provider, db=db, model="m3c-legacy-logical",
                               extra=("--max-steps", "4", "--tool-policy", "none"))
            provider.wait_request()
            agent.event("execution.completed", "m3c_legacy_logical")
            history = agent.command("h", "session.history", sessionID="m3c_legacy_logical")
            self.assertTrue(history["ok"])
            self.assertEqual(1, history["result"]["lastExecution"]["steps"])
            self.assertEqual(2, history["result"]["lastExecution"]["physicalAttempts"])
            self.assertEqual("root", history["result"]["lastExecution"]["itemID"])
        finally:
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_legacy_physical_profile_recovers_with_original_physical_accounting(self):
        source = Path(__file__).parent / "fixtures" / "m3d" / "m3c-m3b-physical.sqlite"
        self.assertTrue(source.is_file(), "approved opaque M3C physical fixture is required")
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"recovered\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ], port=18082).start()
        agent = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-old-physical-")
        try:
            db = Path(temp.name) / "copy.sqlite"
            shutil.copyfile(source, db)
            agent = JsonlAgent(Path("/tmp"), provider, db=db, model="m3c-legacy-physical", accounting="physical",
                               extra=("--max-steps", "4", "--tool-policy", "none"))
            provider.wait_request()
            agent.event("execution.completed", "m3c_legacy_physical")
            agent.event("execution.period.settled", "m3c_legacy_physical")
            history = agent.command("h", "session.history", sessionID="m3c_legacy_physical")["result"]
            self.assertEqual("root", history["lastExecution"]["itemID"])
            self.assertEqual(2, history["lastExecution"]["steps"])
            self.assertNotIn("physicalAttempts", history["lastExecution"])
            self.assertEqual(1, len(provider.requests))
        finally:
            if agent:
                agent.close()
            provider.close()
            temp.cleanup()

    def test_changed_model_rejects_managed_recovery_before_provider_or_ready(self):
        source = Path(__file__).parent / "fixtures" / "m3d" / "m3c-m3b-logical.sqlite"
        self.assertTrue(source.is_file(), "approved opaque M3C logical fixture is required")
        provider = Provider([], port=18083).start()
        temp = tempfile.TemporaryDirectory(prefix="m3d-config-mismatch-")
        try:
            db = Path(temp.name) / "copy.sqlite"
            shutil.copyfile(source, db)
            result = subprocess.run(
                [BIN, "agent", "--directory", "/tmp", "--db", str(db), "--base-url", provider.url,
                 "--model", "changed-model", "--allow-provider-env", "OPENROUTER_API_KEY", "--bun", BUN,
                 "--host", BRIDGE, "--max-steps", "4", "--tool-policy", "none",
                 "--restart-recovery", "managed", "--step-accounting", "logical"],
                env=private_env(temp.name, OPENROUTER_API_KEY=TOKEN), capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(1, result.returncode)
            self.assertEqual("", result.stdout)
            self.assertEqual(0, len(provider.requests))
        finally:
            provider.close()
            temp.cleanup()

    def test_opaque_old_frontier_profiles_continue_the_same_bounded_drain(self):
        for accounting, port in (("physical", 18085), ("logical", 18085)):
            with self.subTest(accounting=accounting):
                source = Path(__file__).parent / "fixtures" / "m3d" / f"m3c-m3b-frontier-{accounting}.sqlite"
                self.assertTrue(source.is_file(), f"approved opaque {accounting} frontier fixture is required")
                provider = Provider([
                    (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"continued\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
                ], port=port).start()
                agent = None
                temp = tempfile.TemporaryDirectory(prefix=f"m3d-frontier-{accounting}-")
                try:
                    db = Path(temp.name) / "copy.sqlite"
                    shutil.copyfile(source, db)
                    agent = JsonlAgent(Path("/tmp"), provider, db=db, model="m3c-old-frontier",
                                       accounting=accounting,
                                       extra=("--max-steps", "4", "--tool-policy", "none", "--max-active-sessions", "1"))
                    provider.wait_request()
                    agent.event("execution.completed", "m3c_frontier")
                    recovered = [x for x in agent.events if x.get("event") == "recovery.started"
                                 and x.get("sessionID") == "m3c_frontier"]
                    self.assertEqual(1, len(recovered))
                    self.assertIsNone(recovered[0]["itemID"])
                    self.assertEqual(2, recovered[0]["attempt"])
                    roots = [x for x in agent.events if x.get("event") == "execution.started"
                             and x.get("sessionID") == "m3c_frontier"]
                    self.assertEqual("b", roots[-1]["itemID"])
                    stopped = agent.event("drain.stopped", "m3c_frontier")
                    self.assertEqual("limit", stopped["reason"])
                    self.assertEqual(2, stopped["delivered"])
                    self.assertEqual("D" * 131072, stopped["drainID"])
                    history = agent.command("h", "session.history", sessionID="m3c_frontier")["result"]
                    self.assertEqual(["c"], [x["itemID"] for x in history["inbox"]])
                    self.assertEqual(1, len(provider.requests))
                finally:
                    if agent:
                        agent.close()
                    provider.close()
                    temp.cleanup()

    def test_restart_discards_uncommitted_partial_text_and_charges_admitted_attempt(self):
        gate = threading.Event()
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"},
             b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"uncommitted\"},\"finish_reason\":null}]}\n\n", gate),
            (200, {"Content-Type": "text/event-stream"},
             b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"recovered\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        first = None
        second = None
        third = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-crash-")
        db = Path(temp.name) / "db.sqlite"
        try:
            first = JsonlAgent(Path.cwd(), provider, db=db)
            first.command("c", "session.create", sessionID="m3d-crash")
            first.command("p", "session.prompt", sessionID="m3d-crash", itemID="root", text="Crash while streaming")
            provider.wait_request()
            first.event("text.delta", "m3d-crash")
            first.kill()
            self.assertFalse(first.proc.stdin.closed)
            first = None
            second = JsonlAgent(Path.cwd(), provider, db=db)
            provider.wait_request()
            second.event("execution.completed", "m3d-crash")
            second.event("execution.period.settled", "m3d-crash")
            history = second.command("h", "session.history", sessionID="m3d-crash")
            self.assertTrue(history["ok"])
            messages = history["result"]["messages"]
            self.assertNotIn("uncommitted", json.dumps(messages))
            self.assertEqual("recovered", messages[-1]["content"])
            self.assertEqual(1, history["result"]["lastExecution"]["steps"])
            self.assertEqual(2, history["result"]["lastExecution"]["physicalAttempts"])
            second.close()
            second = None
            third = JsonlAgent(Path.cwd(), provider, db=db)
            self.assertEqual("completed", third.command("h-again", "session.history", sessionID="m3d-crash")
                             ["result"]["lastExecution"]["status"])
            self.assertEqual(2, len(provider.requests))
        finally:
            gate.set()
            if first:
                first.close()
            if second:
                second.close()
            if third:
                third.close()
            provider.close()
            temp.cleanup()

    def test_attempt_eleven_startup_http_and_jsonl_copies_preserve_durable_failure(self):
        session = "m3d-attempt-eleven-startup"
        model = "m3d-attempt-eleven"
        gate = threading.Event()
        failure = (503, {"Content-Type": "application/json", "x-should-retry": "true"},
                   b'{"error":{"message":"temporary outage"}}')
        partial = (200, {"Content-Type": "text/event-stream"},
                   b'data: {"choices":[{"index":0,"delta":{"content":"held attempt eleven"},"finish_reason":null}]}\n\n', gate)
        provider = Provider([*([failure] * 10), partial]).start()
        original = None
        http = None
        jsonl = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-attempt-eleven-copies-")
        root = Path(temp.name)
        original_db = root / "original" / "db.sqlite"
        http_db = root / "http" / "db.sqlite"
        jsonl_db = root / "jsonl" / "db.sqlite"
        try:
            original_db.parent.mkdir()
            http_db.parent.mkdir()
            jsonl_db.parent.mkdir()
            original = JsonlAgent(Path.cwd(), provider, db=original_db, model=model,
                                  accounting="logical", recovery="managed", max_steps=4, tool_policy="none")
            original.command("c", "session.create", sessionID=session)
            original.command("p", "session.prompt", sessionID=session, itemID="root", text="Exhaust startup recovery budget")
            for ordinal in range(10):
                request = provider.wait_request(timeout=20)
                self.assertEqual(request["model"], model)
                scheduled = original.event("retry.scheduled", session, timeout=20)
                self.assertEqual((scheduled["step"], scheduled["attempt"], scheduled["retryAttempt"],
                                  scheduled["mode"], scheduled["code"]),
                                 (1, ordinal + 2, ordinal + 2, "retry", "PROVIDER_FAILED"))
            request = provider.wait_request(timeout=20)
            self.assertEqual(request["model"], model)
            original.event("text.delta", session)
            running = original.command("h-running", "session.history", sessionID=session)["result"]["lastExecution"]
            self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 1, 11))
            self.assertEqual(len(provider.requests), 11)

            original.kill()
            self.assertFalse(original.proc.stdin.closed)
            original = None
            gate.set()
            for target in (http_db, jsonl_db):
                for suffix in ("", "-wal", "-shm"):
                    source = Path(str(original_db) + suffix)
                    if source.is_file():
                        shutil.copyfile(source, Path(str(target) + suffix))

            http = HttpAgent(Path.cwd(), provider, db=http_db, model=model,
                             accounting="logical", recovery="managed", max_steps=4, tool_policy="none")
            deadline = time.monotonic() + 30
            history_ids = iter(range(1000))

            def http_history():
                ident = f"http-history-{next(history_ids)}"
                reply = http.command(ident, "session.history", sessionID=session)
                if reply.get("id") != ident or reply.get("ok") is not True:
                    raise AssertionError("HTTP history command did not return its correlated success reply")
                return reply["result"]

            http_history_result = http_history()
            while http_history_result["lastExecution"]["status"] == "running" and time.monotonic() < deadline:
                time.sleep(0.05)
                http_history_result = http_history()
            self.assertEqual((http_history_result["lastExecution"]["status"], http_history_result["lastExecution"]["reason"],
                              http_history_result["lastExecution"]["steps"], http_history_result["lastExecution"]["physicalAttempts"]),
                             ("failed", "LIMIT_EXCEEDED", 1, 11))
            idle = http.command("await-idle-http", "session.awaitIdle", sessionID=session)
            self.assertEqual(idle.get("id"), "await-idle-http")
            self.assertIs(idle.get("ok"), True)
            self.assertIsNone(idle.get("result"))
            http_history_result = http_history()
            self.assertEqual((http_history_result["lastExecution"]["status"], http_history_result["lastExecution"]["reason"],
                              http_history_result["lastExecution"]["steps"], http_history_result["lastExecution"]["physicalAttempts"]),
                             ("failed", "LIMIT_EXCEEDED", 1, 11))
            self.assertEqual(len(provider.requests), 11)
            http.close()
            http = None

            jsonl = JsonlAgent(Path.cwd(), provider, db=jsonl_db, model=model,
                               accounting="logical", recovery="managed", max_steps=4, tool_policy="none")
            terminal = jsonl.event("execution.failed", session, timeout=30)
            self.assertEqual(terminal["code"], "LIMIT_EXCEEDED")
            settled = jsonl.event("execution.period.settled", session, timeout=30)
            self.assertEqual(settled["periodID"], terminal["periodID"])
            self.assertEqual((settled["outcome"], settled["code"], settled["reason"]),
                             ("failed", "LIMIT_EXCEEDED", None))
            history = jsonl.command("h-final", "session.history", sessionID=session)
            self.assertEqual(history.get("id"), "h-final")
            self.assertIs(history.get("ok"), True)
            jsonl_history = history["result"]
            self.assertEqual((jsonl_history["lastExecution"]["status"], jsonl_history["lastExecution"]["reason"],
                              jsonl_history["lastExecution"]["steps"], jsonl_history["lastExecution"]["physicalAttempts"]),
                             ("failed", "LIMIT_EXCEEDED", 1, 11))
            idle = jsonl.command("await-idle", "session.awaitIdle", sessionID=session)
            self.assertEqual(idle.get("id"), "await-idle")
            self.assertIs(idle.get("ok"), True)
            self.assertIsNone(idle.get("result"))
            self.assertEqual(len(provider.requests), 11)
            self.assertTrue(provider.arrived.empty())
        finally:
            gate.set()
            if original:
                original.close()
            if http:
                http.close()
            if jsonl:
                jsonl.close()
            provider.close()
            temp.cleanup()

    def test_sigkill_with_open_stdin_records_restart_and_managed_reopen_is_inert(self):
        gate = threading.Event()
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"},
             b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"held partial\"},\"finish_reason\":null}]}\n\n", gate),
        ]).start()
        first = None
        second = None
        third = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-open-stdin-kill-")
        db = Path(temp.name) / "db.sqlite"
        try:
            first = JsonlAgent(Path.cwd(), provider, db=db, accounting="logical", recovery="managed")
            first.command("c", "session.create", sessionID="m3d-open-stdin-kill")
            first.command("p", "session.prompt", sessionID="m3d-open-stdin-kill", itemID="root", text="Crash while held")
            provider.wait_request()
            first.event("text.delta", "m3d-open-stdin-kill")
            running = first.command("h-running", "session.history", sessionID="m3d-open-stdin-kill")["result"]["lastExecution"]
            self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 1, 1))
            first.kill()
            self.assertFalse(first.proc.stdin.closed)
            first = None

            second = JsonlAgent(Path.cwd(), provider, db=db, accounting="physical", recovery="off")
            history = second.command("h", "session.history", sessionID="m3d-open-stdin-kill")["result"]
            self.assertEqual((history["lastExecution"]["status"], history["lastExecution"]["reason"]),
                             ("interrupted", "restart"))
            self.assertEqual(history["lastExecution"]["steps"], 1)
            self.assertEqual(history["lastExecution"]["physicalAttempts"], 1)
            self.assertEqual(len(provider.requests), 1)
            self.assertTrue(provider.arrived.empty())
            second.close()
            second = None

            third = JsonlAgent(Path.cwd(), provider, db=db, accounting="physical", recovery="managed")
            reopened = third.command("h-again", "session.history", sessionID="m3d-open-stdin-kill")["result"]
            self.assertEqual((reopened["lastExecution"]["status"], reopened["lastExecution"]["reason"]),
                             ("interrupted", "restart"))
            self.assertEqual((reopened["lastExecution"]["steps"], reopened["lastExecution"]["physicalAttempts"]), (1, 1))
            self.assertEqual((reopened["lastExecution"]["status"], reopened["lastExecution"]["reason"],
                              reopened["lastExecution"]["steps"], reopened["lastExecution"]["physicalAttempts"]),
                             (history["lastExecution"]["status"], history["lastExecution"]["reason"],
                              history["lastExecution"]["steps"], history["lastExecution"]["physicalAttempts"]))
            self.assertEqual(len(provider.requests), 1)
            self.assertTrue(provider.arrived.empty())
        finally:
            gate.set()
            if first:
                first.close()
            if second:
                second.close()
            if third:
                third.close()
            provider.close()
            temp.cleanup()

    def test_graceful_shutdown_claim_consumption_is_inert_after_off_reopen(self):
        for shutdown in ("close", "eof"):
            with self.subTest(shutdown=shutdown):
                gate = threading.Event()
                provider = Provider([
                    (200, {"Content-Type": "text/event-stream"},
                     b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"held partial\"},\"finish_reason\":null}]}\n\n", gate),
                ]).start()
                first = None
                off = None
                managed = None
                temp = tempfile.TemporaryDirectory(prefix=f"m3d-shutdown-{shutdown}-")
                db = Path(temp.name) / "db.sqlite"
                session = f"m3d-shutdown-{shutdown}"
                try:
                    first = JsonlAgent(Path.cwd(), provider, db=db, accounting="physical", recovery="managed")
                    first.command("c", "session.create", sessionID=session)
                    first.command("p", "session.prompt", sessionID=session, itemID="root", text="Graceful shutdown")
                    provider.wait_request()
                    first.event("text.delta", session)
                    if shutdown == "close":
                        closed = first.command("close-control", "close")
                        self.assertEqual(closed["id"], "close-control")
                        self.assertTrue(closed["ok"])
                        first.proc.wait(timeout=10)
                        first.reader.join(timeout=2)
                        first.temp.cleanup()
                    else:
                        first.proc.stdin.close()
                        first.proc.wait(timeout=10)
                        first.reader.join(timeout=2)
                        first.temp.cleanup()
                    first = None

                    off = JsonlAgent(Path.cwd(), provider, db=db, accounting="physical", recovery="off")
                    history = off.command("h-off", "session.history", sessionID=session)["result"]
                    self.assertEqual((history["lastExecution"]["status"], history["lastExecution"]["reason"]),
                                     ("interrupted", "shutdown"))
                    self.assertEqual(history["lastExecution"]["steps"], 1)
                    self.assertEqual(len(provider.requests), 1)
                    self.assertTrue(provider.arrived.empty())
                    off.close()
                    off = None

                    managed = JsonlAgent(Path.cwd(), provider, db=db, accounting="physical", recovery="managed")
                    reopened = managed.command("h-managed", "session.history", sessionID=session)["result"]
                    self.assertEqual((reopened["lastExecution"]["status"], reopened["lastExecution"]["reason"]),
                                     ("interrupted", "shutdown"))
                    self.assertEqual(len(provider.requests), 1)
                    self.assertTrue(provider.arrived.empty())
                finally:
                    gate.set()
                    if first:
                        first.close()
                    if off:
                        off.close()
                    if managed:
                        managed.close()
                    provider.close()
                    temp.cleanup()


    def test_restart_during_saved_retry_deadline_does_not_replay_hook_or_schedule(self):
        provider = Provider([
            (503, {"Content-Type": "application/json", "Retry-After-Ms": "5000"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"after wait\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        first = None
        second = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-wait-recovery-")
        db = Path(temp.name) / "db.sqlite"
        try:
            plugin = self.plugin_fixture("promise", Path(temp.name))
            extra = ("--plugin", str(plugin), "--plugin-mode", "promise")
            first = JsonlAgent(Path.cwd(), provider, db=db, extra=extra)
            first.command("c", "session.create", sessionID="m3d-wait")
            first.command("p", "session.prompt", sessionID="m3d-wait", itemID="root", text="Retry after restart")
            provider.wait_request()
            scheduled = first.event("retry.scheduled", "m3d-wait")
            self.assertGreaterEqual(scheduled["delay"], 5000)
            first.kill()
            first = None
            second = JsonlAgent(Path.cwd(), provider, db=db, extra=extra)
            provider.wait_request(timeout=20)
            self.assertGreaterEqual(provider.request_times[1], scheduled["at"])
            second.event("execution.completed", "m3d-wait")
            second.event("execution.period.settled", "m3d-wait")
            attempts = [x for x in second.events if x.get("event") == "attempt.started" and x.get("sessionID") == "m3d-wait"]
            self.assertEqual(1, len(attempts))
            self.assertEqual(2, attempts[0]["attempt"])
            self.assertEqual(2, attempts[0]["physicalAttempt"])
            self.assertEqual([], [x for x in second.events if x.get("event") == "retry.scheduled"])
            entered = [json.loads(line) for line in (Path(temp.name) / "events.jsonl").read_text().splitlines()
                       if json.loads(line)["kind"] == "entered"]
            self.assertEqual(1, len(entered))
        finally:
            if first:
                first.close()
            if second:
                second.close()
            provider.close()
            temp.cleanup()

    def test_interrupt_during_backoff_prevents_another_physical_attempt(self):
        provider = Provider([
            (503, {"Content-Type": "application/json", "Retry-After-Ms": "15000"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"must not be requested\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        agent = None
        try:
            agent = JsonlAgent(Path.cwd(), provider)
            agent.command("c", "session.create", sessionID="m3d-backoff-interrupt")
            agent.command("p", "session.prompt", sessionID="m3d-backoff-interrupt", itemID="root", text="Interrupt wait")
            provider.wait_request()
            agent.event("retry.scheduled", "m3d-backoff-interrupt")
            interrupted = agent.command("i", "session.interrupt", sessionID="m3d-backoff-interrupt")
            self.assertTrue(interrupted["ok"])
            terminal = agent.event("execution.interrupted", "m3d-backoff-interrupt")
            self.assertEqual("user", terminal["reason"])
            agent.event("execution.period.settled", "m3d-backoff-interrupt")
            history = agent.command("h", "session.history", sessionID="m3d-backoff-interrupt")["result"]
            self.assertEqual("interrupted", history["lastExecution"]["status"])
            self.assertEqual(1, history["lastExecution"]["physicalAttempts"])
            self.assertEqual(1, len(provider.requests))
        finally:
            if agent:
                agent.close()
            provider.close()

    def test_crash_during_admitted_retry_hook_replays_same_opportunity_without_attempt(self):
        provider = Provider([
            (503, {"Content-Type": "application/json", "Retry-After-Ms": "7000"}, b'{"error":{"message":"busy"}}'),
            (200, {"Content-Type": "text/event-stream"}, b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"replayed hook\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"),
        ]).start()
        first = None
        second = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-deciding-recovery-")
        directory = Path(temp.name)
        db = directory / "db.sqlite"
        try:
            plugin = self.plugin_fixture("promise", directory)
            (directory / "hold").touch()
            extra = ("--plugin", str(plugin), "--plugin-mode", "promise")
            first = JsonlAgent(Path.cwd(), provider, db=db, extra=extra)
            first.command("c", "session.create", sessionID="m3d-deciding")
            first.command("p", "session.prompt", sessionID="m3d-deciding", itemID="root", text="Crash inside retry hook")
            provider.wait_request()
            first_events = self.wait_plugin_events(directory / "events.jsonl", 1)
            self.assertEqual("entered", first_events[0]["kind"])
            event = first_events[0]["event"]
            self.assertEqual("m3d-deciding", event["sessionID"])
            self.assertEqual(2, event["attempt"])
            first.kill()
            first = None
            second = JsonlAgent(Path.cwd(), provider, db=db, extra=extra)
            second_events = self.wait_plugin_events(directory / "events.jsonl", 2)
            replay = [x for x in second_events if x["kind"] == "entered"]
            self.assertGreaterEqual(len(replay), 2)
            self.assertEqual(event, replay[1]["event"])
            self.assertEqual(1, len(provider.requests))
            (directory / "release").touch()
            provider.wait_request(timeout=20)
            scheduled = second.event("retry.scheduled", "m3d-deciding")
            self.assertGreaterEqual(scheduled["delay"], 7000)
            second.event("execution.completed", "m3d-deciding")
            second.event("execution.period.settled", "m3d-deciding")
            history = second.command("h", "session.history", sessionID="m3d-deciding")["result"]
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(2, history["lastExecution"]["physicalAttempts"])
            self.assertEqual(1, len([x for x in history["messages"] if x["role"] == "assistant"]))
        finally:
            (directory / "release").touch()
            if first:
                first.close()
            if second:
                second.close()
            provider.close()
            temp.cleanup()

    def test_post_output_deciding_crash_replays_saved_hook_without_duplicate_echo(self):
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"},
             b'data: {"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"echo-once","type":"function","function":{"name":"echo","arguments":"{\\"text\\":\\"once\\"}"}}]},"finish_reason":"tool_calls"}]}\n\ndata: [DONE]\n\n'),
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"partial span"}}]}\n\n'),
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"recovered"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        first = None
        second = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-post-output-deciding-")
        directory = Path(temp.name)
        db = directory / "db.sqlite"
        try:
            plugin = self.plugin_fixture("promise", directory)
            (directory / "hold").touch()
            extra = ("--plugin", str(plugin), "--plugin-mode", "promise")
            first = JsonlAgent(Path.cwd(), provider, db=db, extra=extra)
            created = first.command("c", "session.create", sessionID="m3d-post-output")
            self.assertTrue(created["ok"], f"public session.create failed: {created}")
            prompted = first.command("p", "session.prompt", sessionID="m3d-post-output", itemID="root", text="Echo then continue")
            self.assertTrue(prompted["ok"], f"public session.prompt failed: {prompted}")
            provider.wait_request()
            provider.wait_request()
            first.event("tool.completed", "m3d-post-output")
            initial = self.wait_plugin_events(directory / "events.jsonl", 1)
            event = initial[0]["event"]
            self.assertEqual(2, event["attempt"])
            self.assertEqual("m3d-post-output", event["sessionID"])
            first.kill()
            first = None
            second = JsonlAgent(Path.cwd(), provider, db=db, extra=extra)
            replayed = self.wait_plugin_events(directory / "events.jsonl", 2)
            self.assertEqual(event, [x for x in replayed if x["kind"] == "entered"][1]["event"])
            self.assertEqual(2, len(provider.requests))
            before_acceptance = second.command("h-before", "session.history", sessionID="m3d-post-output")["result"]
            self.assertEqual(1, len([x for x in before_acceptance["messages"] if x.get("tool_call_id") == "echo-once"]))
            self.assertEqual(1, len([x for x in before_acceptance["messages"]
                                     if x.get("role") == "assistant" and x.get("finish") == "error"]))
            self.assertFalse(any(x.get("type") == "synthetic" for x in before_acceptance["messages"]))
            (directory / "release").touch()
            provider.wait_request(timeout=20)
            second.event("execution.completed", "m3d-post-output")
            second.event("execution.period.settled", "m3d-post-output")
            history = second.command("h", "session.history", sessionID="m3d-post-output")["result"]
            self.assertEqual(1, len([x for x in history["messages"] if x.get("tool_call_id") == "echo-once"]))
            self.assertEqual(1, len([x for x in history["messages"] if x.get("type") == "synthetic"]))
            self.assertEqual("partial span", next(x["content"] for x in history["messages"]
                                                    if x.get("role") == "assistant" and x.get("finish") == "error"))
            self.assertEqual(3, len(provider.requests))
        finally:
            (directory / "release").touch()
            if first:
                first.close()
            if second:
                second.close()
            provider.close()
            temp.cleanup()

    def test_restart_after_synthetic_admission_does_not_duplicate_continuation(self):
        gate = threading.Event()
        provider = Provider([
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"partial"}}]}\n\n'),
            (200, {"Content-Type": "text/event-stream"}, None, gate),
            (200, {"Content-Type": "text/event-stream"}, b'data: {"choices":[{"index":0,"delta":{"content":"final"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'),
        ]).start()
        first = None
        second = None
        temp = tempfile.TemporaryDirectory(prefix="m3d-synthetic-recovery-")
        db = Path(temp.name) / "db.sqlite"
        try:
            first = JsonlAgent(Path.cwd(), provider, db=db)
            first.command("c", "session.create", sessionID="m3d-synthetic")
            first.command("p", "session.prompt", sessionID="m3d-synthetic", itemID="root", text="Continue once")
            provider.wait_request()
            first.event("retry.scheduled", "m3d-synthetic")
            provider.wait_request()
            first.kill()
            first = None
            second = JsonlAgent(Path.cwd(), provider, db=db)
            provider.wait_request()
            second.event("execution.completed", "m3d-synthetic")
            second.event("execution.period.settled", "m3d-synthetic")
            history = second.command("h", "session.history", sessionID="m3d-synthetic")["result"]
            synthetics = [x for x in history["messages"] if x.get("type") == "synthetic"]
            self.assertEqual(1, len(synthetics))
            self.assertEqual(CONTINUE, synthetics[0]["content"])
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(3, history["lastExecution"]["physicalAttempts"])
            self.assertEqual(3, len(provider.requests))
        finally:
            gate.set()
            if first:
                first.close()
            if second:
                second.close()
            provider.close()
            temp.cleanup()


if __name__ == "__main__":
    unittest.main()
