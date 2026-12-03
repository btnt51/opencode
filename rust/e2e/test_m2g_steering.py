"""Black-box acceptance tests for the public M2G steering contract."""

import json
import os
import queue
import http.client
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Provider:
    def __init__(self):
        self.requests = queue.Queue()
        self.responses = queue.Queue()
        self.consumed = queue.Queue()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self.handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def handler(self):
        owner = self

        class RequestHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length))
                owner.requests.put(body)
                response = owner.responses.get(timeout=20)
                owner.consumed.put(True)
                if isinstance(response, dict):
                    self.send_response(response["status"])
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                payload = response if isinstance(response, bytes) else response.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                try:
                    self.wfile.write(payload)
                except BrokenPipeError:
                    pass

            def log_message(self, *_):
                pass

        return RequestHandler

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_port}"

    def reply(self, content="ok", finish="stop", tool_calls=None):
        message = {"role": "assistant", "content": content}
        if tool_calls:
            message["tool_calls"] = tool_calls
        choice = {"index": 0, "delta": message, "finish_reason": finish}
        body = json.dumps({"choices": [choice]})
        self.responses.put(f"data: {body}\n\ndata: [DONE]\n\n")

    def echo(self, text="x", call_id="call-1"):
        call = {
            "index": 0,
            "id": call_id,
            "type": "function",
            "function": {"name": "echo", "arguments": json.dumps({"text": text})},
        }
        self.reply("", finish="tool_calls", tool_calls=[call])

    def fail(self, status=500):
        self.responses.put({"status": status})

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class Agent:
    def __init__(self, test, max_steps=4, tool_policy="auto", existing=None):
        self.test = test
        self.temp = tempfile.TemporaryDirectory(prefix="m2g-") if existing is None else existing.temp
        root = Path(self.temp.name)
        self.db = root / "state.db" if existing is None else existing.db
        self.directory = root / "project" if existing is None else existing.directory
        if existing is None:
            self.directory.mkdir()
            self.provider = Provider()
        else:
            self.provider = existing.provider
        self.max_steps = max_steps
        self.tool_policy = tool_policy
        self.wire = []
        self.start()

    def start(self):
        self.process = subprocess.Popen(
            [
                os.environ["OPENCODE_RUST_BIN"], "agent", "--db", str(self.db),
                "--directory", str(self.directory), "--base-url", self.provider.url,
                "--model", "test-model", "--bun", os.environ["OPENCODE_BUN"],
                "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--max-steps", str(self.max_steps),
                "--tool-policy", self.tool_policy,
            ],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1,
        )
        ready = self.line(70)
        self.test.assertEqual(ready, {"event": "ready", "protocol": "m2a/2"})
        self.next_id = 1
        self.pending = []

    def restart(self):
        self.process.kill()
        self.process.wait(timeout=5)
        self.process.stdin.close()
        self.process.stdout.close()
        self.process.stderr.close()
        self.start()

    def line(self, timeout=5):
        result = queue.Queue()

        def read():
            result.put(self.process.stdout.readline())

        threading.Thread(target=read, daemon=True).start()
        try:
            line = result.get(timeout=timeout)
        except queue.Empty:
            self.test.fail("timed out waiting for public JSONL output")
        self.test.assertTrue(line, "agent exited before public JSONL output")
        try:
            self.wire.append(("stdout", line))
            return json.loads(line)
        except json.JSONDecodeError:
            self.test.fail("agent emitted a non-JSONL public record")

    def command(self, op, **fields):
        request_id = self.next_id
        self.next_id += 1
        raw = json.dumps({"id": request_id, "op": op, **fields}) + "\n"
        self.wire.append(("stdin", raw))
        self.process.stdin.write(raw)
        self.process.stdin.flush()
        response = next((x for x in self.pending if x.get("id") == request_id), None)
        if response is not None:
            self.pending.remove(response)
        while response is None:
            value = self.line()
            if value.get("id") == request_id:
                response = value
            else:
                self.pending.append(value)
        self.test.assertEqual(response.get("id"), request_id)
        return response

    def result(self, op, **fields):
        response = self.command(op, **fields)
        self.test.assertTrue(response.get("ok"), response)
        return response["result"]

    def error(self, code, op, **fields):
        response = self.command(op, **fields)
        self.test.assertFalse(response.get("ok"), response)
        self.test.assertEqual(response["error"]["code"], code)
        return response

    def event(self, name, timeout=10, match=None):
        value = next((x for x in self.pending if x.get("event") == name and (match is None or match(x))), None)
        if value is not None:
            self.pending.remove(value)
        while value is None:
            record = self.line(timeout)
            if record.get("event") == name and (match is None or match(record)):
                value = record
            else:
                self.pending.append(record)
        self.test.assertEqual(value.get("event"), name, value)
        return value

    def close(self, kill=False):
        if self.process.poll() is None:
            if kill:
                self.process.kill()
            else:
                for _ in range(8):
                    self.provider.reply("cleanup")
                self.process.stdin.close()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        self.process.stdout.close()
        self.process.stderr.close()
        self.provider.close()
        self.temp.cleanup()


class HttpAgent:
    def __init__(self, test):
        self.test = test
        self.temp = tempfile.TemporaryDirectory(prefix="m2g-http-")
        root = Path(self.temp.name)
        self.db = root / "state.db"
        self.directory = root / "project"
        self.directory.mkdir()
        self.provider = Provider()
        self.token = "m2g-test-token-0123456789abcdef0"
        self.process = subprocess.Popen(
            [
                os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db),
                "--directory", str(self.directory), "--base-url", self.provider.url,
                "--model", "test-model", "--bun", os.environ["OPENCODE_BUN"],
                "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0",
                "--max-steps", "1", "--tool-policy", "none",
            ],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1, env={**os.environ, "OPENCODE_RUST_HTTP_TOKEN": self.token},
        )
        ready = self.stdout_line(70)
        test.assertEqual(ready["event"], "ready")
        test.assertEqual(ready["protocol"], "m2b/2")
        self.url = ready["url"]
        self.host, port = self.url.removeprefix("http://").split(":")
        self.port = int(port)
        self.sse_conn = http.client.HTTPConnection(self.host, self.port, timeout=15)
        self.sse_conn.request("GET", "/experimental/m2/events", headers={"Authorization": f"Bearer {self.token}"})
        self.sse = self.sse_conn.getresponse()
        test.assertEqual(self.sse.status, 200)
        test.assertIn("text/event-stream", self.sse.getheader("Content-Type"))
        self.connected = self.sse_event()
        test.assertEqual(self.connected[0], "connected")
        test.assertEqual(self.connected[1], {"protocol": "m2b/2"})

    def stdout_line(self, timeout):
        result = queue.Queue()
        threading.Thread(target=lambda: result.put(self.process.stdout.readline()), daemon=True).start()
        try:
            line = result.get(timeout=timeout)
        except queue.Empty:
            self.test.fail("timed out waiting for HTTP readiness")
        self.test.assertTrue(line, "HTTP server exited before readiness")
        return json.loads(line)

    def command(self, op, request_id, **fields):
        connection = http.client.HTTPConnection(self.host, self.port, timeout=15)
        payload = json.dumps({"id": request_id, "op": op, **fields})
        connection.request(
            "POST", "/experimental/m2/command", payload,
            {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        response = connection.getresponse()
        value = json.loads(response.read())
        connection.close()
        return response.status, value

    def sse_event(self):
        name = None
        data = None
        while True:
            line = self.sse.readline().decode("utf-8").rstrip("\r\n")
            self.test.assertTrue(line or not self.process.poll(), "SSE stream closed before expected event")
            if line.startswith("event: "):
                name = line[7:]
            if line.startswith("data: "):
                data = json.loads(line[6:])
            if line == "" and name is not None:
                return name, data

    def close(self):
        if self.process.poll() is None:
            try:
                self.command("close", "close-m2g")
                self.process.wait(timeout=10)
            finally:
                if self.process.poll() is None:
                    self.process.kill()
                    self.process.wait(timeout=3)
        self.sse_conn.close()
        self.process.stdout.close()
        self.process.stderr.close()
        self.provider.close()
        self.temp.cleanup()


class SteeringTests(unittest.TestCase):
    def setUp(self):
        self.agent = Agent(self)

    def tearDown(self):
        self.agent.close()

    def test_idle_input_wake_selects_steer_batch_before_older_queue(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.enqueue", sessionID="s", itemID="q", text="queued")
        a.result("session.prompt", sessionID="s", itemID="s1", text="first steer", resume=False)
        a.result("session.prompt", sessionID="s", itemID="s2", text="second steer", resume=False)
        self.assertEqual(
            a.result("session.inbox.list", sessionID="s"),
            [
                {"itemID": "q", "text": "queued", "delivery": "queue"},
                {"itemID": "s1", "text": "first steer", "delivery": "steer"},
                {"itemID": "s2", "text": "second steer", "delivery": "steer"},
            ],
        )
        with self.assertRaises(queue.Empty):
            a.provider.requests.get_nowait()

        a.result("session.wake", sessionID="s", scope="input")
        start = a.event("execution.started", match=lambda event: event.get("itemID") == "s1")
        promoted = a.event(
            "inbox.promoted",
            match=lambda event: event.get("itemID") == "s1" and event.get("afterStep") == 0,
        )
        self.assertEqual(promoted["periodID"], start["periodID"])
        self.assertEqual(promoted["itemID"], "s1")
        self.assertEqual(promoted["itemIDs"], ["s1", "s2"])
        self.assertEqual(promoted["afterStep"], 0)

        first_request = a.provider.requests.get(timeout=10)
        delivered = [message["content"] for message in first_request["messages"] if message["role"] == "user"]
        self.assertEqual(delivered.count("first steer"), 1)
        self.assertEqual(delivered.count("second steer"), 1)
        self.assertNotIn("queued", delivered)

        history = a.result("session.history", sessionID="s")
        visible = [message for message in history["messages"] if message["role"] == "user"]
        self.assertEqual(
            [(message["itemID"], message["content"]) for message in visible],
            [("s1", "first steer"), ("s2", "second steer")],
        )
        self.assertEqual(
            a.result("session.inbox.list", sessionID="s"),
            [{"itemID": "q", "text": "queued", "delivery": "queue"}],
        )

        a.provider.reply("done")
        a.provider.reply("queue cleanup")
        a.event("execution.completed", match=lambda event: event.get("periodID") == start["periodID"])
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == start["periodID"])

    def test_idle_steers_batch_before_queues_and_promote_event_precedes_request(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.create", sessionID="other")
        a.result("session.prompt", sessionID="s", itemID="root", text="held root")
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.result("session.enqueue", sessionID="s", itemID="q", text="queued")
        a.result("session.steer", sessionID="s", itemID="a", text="first steer")
        a.result("session.steer", sessionID="s", itemID="b", text="second steer")
        a.error("CONFLICT", "session.steer", sessionID="other", itemID="a", text="cross-session")
        self.assertEqual(a.result("session.interrupt", sessionID="s"), {"interrupted": True})
        a.provider.reply("interrupted request release")
        a.provider.consumed.get(timeout=10)
        a.event("execution.interrupted")
        a.result("session.awaitIdle", sessionID="s")
        a.result("session.wake", sessionID="s", scope="steer")
        start = a.event("execution.started", match=lambda event: event.get("itemID") == "a")
        self.assertEqual(start["itemID"], "a")
        promoted = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "a" and event.get("afterStep") == 0)
        self.assertEqual(promoted["periodID"], start["periodID"])
        self.assertEqual(promoted["itemID"], "a")
        self.assertEqual(promoted["itemIDs"], ["a", "b"])
        self.assertEqual(promoted["afterStep"], 0)
        first_request = a.provider.requests.get(timeout=10)
        delivered = [message["content"] for message in first_request["messages"] if message["role"] == "user"]
        self.assertEqual(delivered[-2:], ["first steer", "second steer"])
        self.assertNotIn("queued", delivered)
        a.provider.reply("done")
        a.event("text.delta")
        a.event("execution.completed", match=lambda event: event.get("periodID") == start["periodID"])
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == start["periodID"])
        a.result("session.awaitIdle", sessionID="s")
        history = a.result("session.history", sessionID="s")
        self.assertEqual([m["itemID"] for m in history["messages"] if m["role"] == "user"], ["root", "a", "b"])
        self.assertEqual([x["itemID"] for x in history["inbox"]], ["q"])
        a.result("session.wake", sessionID="s", scope="input")
        queued_start = a.event("execution.started", match=lambda event: event.get("itemID") == "q")
        self.assertEqual(queued_start["itemID"], "q")
        a.provider.requests.get(timeout=10)
        a.provider.reply("queue delivered")
        a.event("execution.completed", match=lambda event: event.get("periodID") == queued_start["periodID"])
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == queued_start["periodID"])
        a.result("session.awaitIdle", sessionID="s")

    def test_update_cancel_and_duplicate_do_not_change_first_admission(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.create", sessionID="other")
        a.result("session.prompt", sessionID="s", itemID="root", text="held root")
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="x", text="original")
        self.assertEqual(a.result("session.prompt", sessionID="s", itemID="x"), {"sessionID": "s", "itemID": "x"})
        a.error("CONFLICT", "session.inbox.update", sessionID="other", itemID="x", delivery="queue")
        a.error("NOT_FOUND", "session.inbox.update", sessionID="s", itemID="missing", delivery="queue")
        listed = a.result("session.inbox.list", sessionID="s")
        self.assertEqual(listed, [{"itemID": "x", "text": "original", "delivery": "steer"}])
        self.assertIsNone(a.result("session.inbox.update", sessionID="s", itemID="x", delivery="queue"))
        self.assertEqual(a.result("session.inbox.list", sessionID="s")[0]["delivery"], "queue")
        a.result("session.enqueue", sessionID="s", itemID="q", text="queued cancellation")
        self.assertIsNone(a.result("session.inbox.cancel", sessionID="s", itemID="q"))
        self.assertIsNone(a.result("session.inbox.cancel", sessionID="s", itemID="x"))
        a.error("CONFLICT", "session.inbox.update", sessionID="s", itemID="x", delivery="steer")
        self.assertEqual(a.result("session.inbox.list", sessionID="s"), [])
        a.provider.reply("done")
        a.event("execution.completed")

    def test_idle_update_to_queue_stays_idle_then_update_to_steer_wakes(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.enqueue", sessionID="s", itemID="x", text="wake on steer")
        a.result("session.inbox.update", sessionID="s", itemID="x", delivery="queue")
        a.result("session.awaitIdle", sessionID="s")
        self.assertTrue(a.provider.requests.empty())
        self.assertEqual(a.result("session.inbox.list", sessionID="s"), [{"itemID": "x", "text": "wake on steer", "delivery": "queue"}])
        a.result("session.inbox.update", sessionID="s", itemID="x", delivery="steer")
        started = a.event("execution.started")
        self.assertEqual(started["itemID"], "x")
        promoted = a.event("inbox.promoted")
        self.assertEqual(promoted["itemIDs"], ["x"])
        self.assertEqual(promoted["afterStep"], 0)
        a.provider.requests.get(timeout=10)
        a.provider.reply("done")
        a.event("execution.completed")
        a.result("session.steer", sessionID="s", itemID="x")
        self.assertTrue(a.provider.requests.empty())
        a.error("CONFLICT", "session.inbox.update", sessionID="s", itemID="x", delivery="queue")
        a.error("CONFLICT", "session.inbox.cancel", sessionID="s", itemID="x")

    def test_pending_text_byte_limit_applies_across_steer_and_queue_modes(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="held")
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        for n in range(2):
            a.result("session.steer", sessionID="s", itemID=f"s{n}", text="s" * 65536)
            a.result("session.enqueue", sessionID="s", itemID=f"q{n}", text="q" * 65536)
        a.error("LIMIT_EXCEEDED", "session.steer", sessionID="s", itemID="over", text="x")
        inbox = a.result("session.inbox.list", sessionID="s")
        self.assertEqual([x["itemID"] for x in inbox], ["s0", "q0", "s1", "q1"])
        self.assertEqual(sum(len(x["text"].encode("utf-8")) for x in inbox), 262144)

    def test_invalid_policy_flags_exit_before_ready_and_provider_access(self):
        for flag, value in (("--max-steps", "0"), ("--tool-policy", "unknown")):
            with self.subTest(flag=flag):
                with tempfile.TemporaryDirectory(prefix="m2g-invalid-") as directory:
                    root = Path(directory)
                    project = root / "project"
                    project.mkdir()
                    process = subprocess.Popen(
                        [
                            os.environ["OPENCODE_RUST_BIN"], "agent", "--db", str(root / "state.db"),
                            "--directory", str(project), "--base-url", self.agent.provider.url,
                            "--model", "test-model", "--bun", os.environ["OPENCODE_BUN"],
                            "--host", os.environ["OPENCODE_BRIDGE_HOST"], flag, value,
                        ],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                    )
                    stdout, _ = process.communicate(timeout=10)
                    self.assertEqual(process.returncode, 2)
                    self.assertEqual(stdout, "")
                    self.assertTrue(self.agent.provider.requests.empty())

    def test_distinct_session_steer_reserves_and_queued_interrupt_preserves_it(self):
        a = self.agent
        for sid in ("s", "other"):
            a.result("session.create", sessionID=sid)
        a.result("session.steer", sessionID="s", itemID="root", text="start")
        initial = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 0)
        started = a.event("execution.started", match=lambda event: event.get("itemID") == "root")
        self.assertEqual(initial["periodID"], started["periodID"])
        self.assertEqual(started["itemID"], "root")
        a.provider.requests.get(timeout=10)
        self.assertEqual(a.result("session.steer", sessionID="other", itemID="o", text="blocked"),
                         {"sessionID": "other", "itemID": "o"})
        self.assertTrue(a.result("session.execution.isActive", sessionID="other"))
        self.assertEqual(a.result("session.interrupt", sessionID="other"), {"interrupted": True})
        other_history = a.result("session.history", sessionID="other")
        self.assertEqual(other_history["inbox"], [{"itemID": "o", "text": "blocked"}])
        self.assertEqual(a.result("session.execution.isActive", sessionID="other"), False)
        records = [json.loads(raw) for direction, raw in a.wire if direction == "stdout"]
        other_events = [event for event in records if event.get("sessionID") == "other"]
        self.assertFalse(any(event.get("event") in ("execution.period.started", "execution.started")
                             for event in other_events))
        a.result("session.steer", sessionID="s", itemID="next", text="steer")
        a.result("session.inbox.update", sessionID="s", itemID="next", delivery="queue")
        a.provider.reply("stop")
        a.event("execution.completed", match=lambda event: event.get("periodID") == started["periodID"])
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == started["periodID"])
        a.result("session.awaitIdle", sessionID="s")
        self.assertTrue(a.provider.requests.empty())
        h = a.result("session.history", sessionID="s")
        self.assertEqual([x["itemID"] for x in h["inbox"]], ["next"])
        self.assertEqual([m["itemID"] for m in h["messages"] if m["role"] == "user"], ["root"])

    def test_initial_steer_resume_is_rejected_and_batch_limit_is_atomic(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="held root")
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.error("INVALID_REQUEST", "session.steer", sessionID="s", itemID="x", text="x", resume=True)
        for n in range(32):
            a.result("session.steer", sessionID="s", itemID=f"i{n}", text="x")
        a.error("LIMIT_EXCEEDED", "session.steer", sessionID="s", itemID="overflow", text="x")
        inbox = a.result("session.inbox.list", sessionID="s")
        self.assertEqual(len(inbox), 32)
        self.assertEqual(inbox[0]["itemID"], "i0")
        self.assertEqual(inbox[-1]["itemID"], "i31")

    def test_execution_user_promotion_budget_is_atomic(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="held root")
        initial = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 0)
        self.assertEqual(initial["itemIDs"], ["root"])
        original_start = a.event("execution.started", match=lambda event: event.get("itemID") == "root")
        self.assertEqual(original_start["periodID"], initial["periodID"])
        a.provider.requests.get(timeout=10)
        for n in range(32):
            a.result("session.steer", sessionID="s", itemID=f"s{n}", text="pending")
        a.provider.reply("stop")
        failed = a.event("execution.failed", match=lambda event: event.get("itemID") == "root")
        self.assertEqual(failed["itemID"], "root")
        self.assertEqual(failed["code"], "LIMIT_EXCEEDED")
        self.assertEqual(failed["periodID"], original_start["periodID"])
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == original_start["periodID"])
        original_events = [json.loads(raw) for direction, raw in a.wire if direction == "stdout" and json.loads(raw).get("periodID") == original_start["periodID"]]
        original_promotions = [event for event in original_events if event.get("event") == "inbox.promoted"]
        self.assertEqual([(event["itemID"], event["itemIDs"], event["afterStep"]) for event in original_promotions], [("root", ["root"], 0)])
        self.assertFalse(any(event.get("event") == "text.delta" and event.get("step") == 2 for event in original_events))
        successor_promotion = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "s0" and event.get("afterStep") == 0)
        self.assertEqual(successor_promotion["itemIDs"], [f"s{n}" for n in range(32)])
        successor = a.event("execution.started", match=lambda event: event.get("itemID") == "s0")
        self.assertEqual(successor_promotion["periodID"], successor["periodID"])
        self.assertNotEqual(successor["periodID"], original_start["periodID"])
        request = a.provider.requests.get(timeout=10)
        self.assertEqual([message["content"] for message in request["messages"] if message["role"] == "user"][-32:], ["pending"] * 32)
        a.provider.reply("successor completed")
        complete = a.event("execution.completed", match=lambda event: event.get("periodID") == successor["periodID"])
        self.assertEqual(complete["steps"], 1)
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == successor["periodID"])
        a.result("session.awaitIdle", sessionID="s")
        final = a.result("session.history", sessionID="s")
        self.assertEqual(len([message for message in final["messages"] if message["role"] == "user"]), 33)
        self.assertEqual(final["inbox"], [])
        self.assertTrue(a.provider.requests.empty())

    def test_exactly_32_total_user_promotions_are_accepted(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="initial user")
        initial = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 0)
        self.assertEqual(initial["itemIDs"], ["root"])
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        for n in range(31):
            a.result("session.steer", sessionID="s", itemID=f"s{n}", text=f"steer-{n}")
        a.provider.reply("stop")
        promotion = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 1)
        self.assertEqual(len(promotion["itemIDs"]), 31)
        self.assertEqual(promotion["itemIDs"], [f"s{n}" for n in range(31)])
        second = a.provider.requests.get(timeout=10)
        self.assertEqual([m["content"] for m in second["messages"] if m["role"] == "user"][-31:], [f"steer-{n}" for n in range(31)])
        history = a.result("session.history", sessionID="s")
        self.assertEqual(len([m for m in history["messages"] if m["role"] == "user"]), 32)
        self.assertEqual(history["inbox"], [])
        self.assertEqual(a.result("session.interrupt", sessionID="s"), {"interrupted": True})
        a.provider.reply("release interrupted continuation")
        a.provider.consumed.get(timeout=10)
        a.event("execution.interrupted")

    def test_same_session_drain_steer_joins_execution_without_extra_delivery(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.enqueue", sessionID="s", itemID="root", text="drain root")
        a.result("session.enqueue", sessionID="s", itemID="queued", text="remain queued")
        a.result("session.drain", sessionID="s", maxItems=1)
        drain_start = a.event("drain.started")
        self.assertEqual(drain_start["sessionID"], "s")
        started = a.event("execution.started")
        self.assertEqual(started["itemID"], "root")
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="steer", text="join same run")
        a.provider.reply("root done")
        a.event("text.delta")
        promoted = a.event("inbox.promoted")
        self.assertEqual(promoted["itemIDs"], ["steer"])
        second = a.provider.requests.get(timeout=10)
        self.assertEqual(second["messages"][-1]["content"], "join same run")
        a.provider.reply("steer done")
        a.event("text.delta")
        a.event("execution.completed")
        stopped = a.event("drain.stopped")
        self.assertEqual(stopped["delivered"], 1)
        self.assertEqual(stopped["reason"], "limit")
        self.assertEqual(sum(json.loads(raw).get("event") == "execution.started" for direction, raw in a.wire if direction == "stdout"), 1)
        self.assertEqual([x["itemID"] for x in a.result("session.history", sessionID="s")["inbox"]], ["queued"])

    def test_max_steps_reset_echo_once_and_tool_pair_precedes_steer_continuation(self):
        self.agent.close()
        self.agent = Agent(self, max_steps=1, tool_policy="echo-once")
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="call echo then continue")
        initial = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 0)
        self.assertEqual(initial["itemIDs"], ["root"])
        started = a.event("execution.started")
        self.assertEqual(started["itemID"], "root")
        first = a.provider.requests.get(timeout=10)
        self.assertEqual(first["tool_choice"], {"type": "function", "function": {"name": "echo"}})
        a.result("session.steer", sessionID="s", itemID="next", text="continuation steer")
        a.provider.echo("hello", "call-1")
        tool = a.event("tool.completed")
        self.assertEqual(tool["step"], 1)
        self.assertEqual(tool["content"], "JS:hello")
        self.assertEqual(tool["callID"], "call-1")
        self.assertEqual(tool["periodID"], started["periodID"])
        promotion = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 1)
        self.assertEqual(promotion["itemID"], "root")
        self.assertEqual(promotion["itemIDs"], ["next"])
        self.assertEqual(promotion["afterStep"], 1)
        second = a.provider.requests.get(timeout=10)
        self.assertEqual(second["tool_choice"], "none")
        messages = second["messages"]
        tool_index = next(i for i, message in enumerate(messages) if message.get("role") == "tool")
        steer_index = next(i for i, message in enumerate(messages) if message.get("role") == "user" and message.get("content") == "continuation steer")
        self.assertLess(tool_index, steer_index)
        self.assertEqual(messages[tool_index]["tool_call_id"], "call-1")
        self.assertEqual(messages[tool_index]["content"], "JS:hello")
        a.provider.reply("continued")
        text = a.event("text.delta", match=lambda event: event.get("itemID") == "root" and event.get("step") == 2)
        self.assertEqual(text["step"], 2)
        self.assertEqual(text["content"], "continued")
        complete = a.event("execution.completed", match=lambda event: event.get("periodID") == started["periodID"])
        self.assertEqual(complete["steps"], 2)
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == started["periodID"])
        a.result("session.awaitIdle", sessionID="s")
        history = a.result("session.history", sessionID="s")
        self.assertEqual(history["lastExecution"]["steps"], 2)
        self.assertEqual([message["tool_call_id"] for message in history["messages"] if message["role"] == "tool"], ["call-1"])
        tool_events = [json.loads(raw) for direction, raw in a.wire if direction == "stdout" and json.loads(raw).get("event") == "tool.completed"]
        self.assertEqual([(event["callID"], event["periodID"]) for event in tool_events], [("call-1", started["periodID"])])
        promotions = [json.loads(raw) for direction, raw in a.wire if direction == "stdout" and json.loads(raw).get("event") == "inbox.promoted"]
        self.assertEqual([(event["itemID"], event["itemIDs"], event["afterStep"], event["periodID"]) for event in promotions],
                         [("root", ["root"], 0, started["periodID"]), ("root", ["next"], 1, started["periodID"])])
        stdout = [json.loads(raw) for direction, raw in a.wire if direction == "stdout"]
        self.assertLess(next(i for i, record in enumerate(stdout) if record.get("event") == "tool.completed" and record.get("periodID") == started["periodID"]),
                        next(i for i, record in enumerate(stdout) if record.get("event") == "inbox.promoted" and record.get("periodID") == started["periodID"] and record.get("afterStep") == 1))

    def test_none_policy_rejects_tool_before_tool_execution_or_history_commit(self):
        self.agent.close()
        self.agent = Agent(self, max_steps=1, tool_policy="none")
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="do not run tools")
        a.event("execution.started")
        request = a.provider.requests.get(timeout=10)
        self.assertEqual(request["tool_choice"], "none")
        a.provider.echo("forbidden")
        failed = a.event("execution.failed")
        self.assertEqual(failed["code"], "PROVIDER_PROTOCOL")
        self.assertFalse(any(json.loads(raw).get("event") == "tool.completed" for direction, raw in a.wire if direction == "stdout"))
        history = a.result("session.history", sessionID="s")
        self.assertEqual([m["role"] for m in history["messages"]], ["user"])
        self.assertEqual(history["lastExecution"]["steps"], 1)

    def test_echo_once_rejects_later_physical_tool_call(self):
        self.agent.close()
        self.agent = Agent(self, max_steps=2, tool_policy="echo-once")
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="first call only")
        initial = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 0)
        self.assertEqual(initial["itemIDs"], ["root"])
        started = a.event("execution.started", match=lambda event: event.get("itemID") == "root")
        self.assertEqual(initial["periodID"], started["periodID"])
        first = a.provider.requests.get(timeout=10)
        self.assertEqual(first["tool_choice"], {"type": "function", "function": {"name": "echo"}})
        a.result("session.steer", sessionID="s", itemID="next", text="continue")
        a.provider.echo("first", "first-call")
        tool = a.event("tool.completed")
        self.assertEqual(tool["step"], 1)
        self.assertEqual((tool["periodID"], tool["callID"], tool["content"]), (started["periodID"], "first-call", "JS:first"))
        promotion = a.event("inbox.promoted", match=lambda event: event.get("periodID") == started["periodID"] and event.get("itemID") == "root" and event.get("afterStep") == 1)
        self.assertEqual(promotion["itemIDs"], ["next"])
        self.assertEqual(promotion["afterStep"], 1)
        second = a.provider.requests.get(timeout=10)
        self.assertEqual(second["tool_choice"], "none")
        a.provider.echo("second", "second-call")
        failed = a.event("execution.failed", match=lambda event: event.get("periodID") == started["periodID"] and event.get("itemID") == "root")
        self.assertEqual(failed["code"], "PROVIDER_PROTOCOL")
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == started["periodID"])
        a.result("session.awaitIdle", sessionID="s")
        tool_events = [json.loads(raw) for direction, raw in a.wire if direction == "stdout" and json.loads(raw).get("event") == "tool.completed"]
        self.assertEqual([(event["periodID"], event["callID"]) for event in tool_events], [(started["periodID"], "first-call")])
        history = a.result("session.history", sessionID="s")
        self.assertEqual(history["lastExecution"]["steps"], 2)
        self.assertEqual([message["role"] for message in history["messages"] if message["role"] in ("tool", "assistant")], ["assistant", "tool"])

    def test_interruption_retains_delivery_modes_and_restart_does_not_wake(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="held root")
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="steer", text="keep steering")
        a.result("session.enqueue", sessionID="s", itemID="queue", text="keep queued")
        self.assertEqual(a.result("session.interrupt", sessionID="s"), {"interrupted": True})
        a.provider.reply("release interrupted request")
        a.provider.consumed.get(timeout=10)
        a.event("execution.interrupted")
        a.restart()
        history = a.result("session.history", sessionID="s")
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertEqual(history["lastExecution"]["reason"], "user")
        self.assertEqual([(x["itemID"], x["delivery"]) for x in a.result("session.inbox.list", sessionID="s")], [("steer", "steer"), ("queue", "queue")])
        self.assertTrue(a.provider.requests.empty())
        time.sleep(0.1)
        self.assertTrue(a.provider.requests.empty())
        a.result("session.inbox.update", sessionID="s", itemID="steer", delivery="steer")
        a.event("execution.started")
        self.assertEqual(a.provider.requests.get(timeout=10)["messages"][-1]["content"], "keep steering")
        self.assertEqual(a.result("session.interrupt", sessionID="s"), {"interrupted": True})
        a.provider.reply("release resumed request")
        a.provider.consumed.get(timeout=10)
        a.event("execution.interrupted")

    def test_process_death_marks_active_execution_restart_and_keeps_modes(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="held root")
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="steer", text="keep steering")
        a.result("session.enqueue", sessionID="s", itemID="queue", text="keep queued")
        a.restart()
        history = a.result("session.history", sessionID="s")
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertEqual(history["lastExecution"]["reason"], "restart")
        self.assertEqual([(x["itemID"], x["delivery"]) for x in a.result("session.inbox.list", sessionID="s")], [("steer", "steer"), ("queue", "queue")])
        self.assertTrue(a.provider.requests.empty())
        time.sleep(0.1)
        self.assertTrue(a.provider.requests.empty())

    def test_failed_execution_leaves_steer_pending_without_promotion(self):
        a = self.agent
        a.result("session.create", sessionID="s")
        a.result("session.prompt", sessionID="s", itemID="root", text="held root")
        original_promotion = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "root" and event.get("afterStep") == 0)
        self.assertEqual(original_promotion["itemIDs"], ["root"])
        original_start = a.event("execution.started", match=lambda event: event.get("itemID") == "root")
        self.assertEqual(original_promotion["periodID"], original_start["periodID"])
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="pending", text="do not promote")
        a.provider.fail()
        failure = a.event("execution.failed")
        self.assertEqual(failure["code"], "PROVIDER_FAILED")
        self.assertEqual(failure["itemID"], "root")
        self.assertEqual(failure["periodID"], original_start["periodID"])
        original_settlement = a.event("execution.period.settled", match=lambda event: event.get("periodID") == original_start["periodID"])
        self.assertEqual((original_settlement["outcome"], original_settlement["code"], original_settlement["reason"]), ("failed", "PROVIDER_FAILED", None))
        started = a.event("execution.started", match=lambda event: event.get("itemID") == "pending")
        self.assertNotEqual(started["periodID"], original_start["periodID"])
        successor_promotion = a.event("inbox.promoted", match=lambda event: event.get("itemID") == "pending" and event.get("afterStep") == 0)
        self.assertEqual(successor_promotion["itemIDs"], ["pending"])
        self.assertEqual(successor_promotion["periodID"], started["periodID"])
        self.assertEqual(a.provider.requests.get(timeout=10)["messages"][-1]["content"], "do not promote")
        a.provider.reply("successor completed")
        complete = a.event("execution.completed", match=lambda event: event.get("periodID") == started["periodID"])
        self.assertEqual(complete["itemID"], "pending")
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == started["periodID"])
        a.result("session.awaitIdle", sessionID="s")
        history = a.result("session.history", sessionID="s")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertNotIn("pending", [x["itemID"] for x in history["inbox"]])
        promotions = [json.loads(raw) for direction, raw in a.wire if direction == "stdout" and json.loads(raw).get("event") == "inbox.promoted"]
        self.assertEqual([(event["periodID"], event["itemID"], event["itemIDs"], event["afterStep"]) for event in promotions],
                         [(original_start["periodID"], "root", ["root"], 0), (started["periodID"], "pending", ["pending"], 0)])
        self.assertTrue(a.provider.requests.empty())

    def test_initial_idle_and_later_frontier_history_limits_preserve_state(self):
        a = self.agent
        a.result("session.create", sessionID="s")

        def complete_prompt(item_id, text):
            a.result("session.prompt", sessionID="s", itemID=item_id, text=text)
            a.event("execution.started")
            a.provider.requests.get(timeout=10)
            a.provider.reply("")
            a.event("execution.completed")

        for n in range(7):
            complete_prompt(f"base{n}", "b" * 65536)
        before = a.result("session.history", sessionID="s")
        a.error("LIMIT_EXCEEDED", "session.steer", sessionID="s", itemID="too-large", text="i" * 65536)
        after = a.result("session.history", sessionID="s")
        self.assertEqual(after, before)
        self.assertTrue(a.provider.requests.empty())

        self.agent.close()
        self.agent = Agent(self, max_steps=4)
        a = self.agent
        a.result("session.create", sessionID="s")
        for n in range(6):
            complete_prompt(f"base{n}", "b" * 65536)
        a.result("session.prompt", sessionID="s", itemID="root", text="r" * 65536)
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="later-too-large-a", text="a" * 65536)
        a.result("session.steer", sessionID="s", itemID="later-too-large-b", text="b" * 65536)
        a.provider.reply("")
        failure = a.event("execution.failed")
        self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
        a.result("session.awaitIdle", sessionID="s")
        after = a.result("session.history", sessionID="s")
        self.assertEqual(after["lastExecution"]["status"], "failed")
        self.assertEqual(after["lastExecution"]["steps"], 1)
        self.assertEqual([x["itemID"] for x in after["inbox"]], ["later-too-large-a", "later-too-large-b"])
        self.assertEqual([m["itemID"] for m in after["messages"] if m["role"] == "user"][-1], "root")

    def test_whole_initial_steer_batches_preflight_without_partial_changes(self):
        a = self.agent
        a.result("session.create", sessionID="s")

        def complete_prompt(item_id, text):
            a.result("session.prompt", sessionID="s", itemID=item_id, text=text)
            a.event("execution.started")
            a.provider.requests.get(timeout=10)
            a.provider.reply("")
            a.event("execution.completed")

        for n in range(6):
            complete_prompt(f"base{n}", "b" * 65536)
        a.result("session.prompt", sessionID="s", itemID="root", text="r" * 32768)
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="big-a", text="a" * 65536)
        a.result("session.steer", sessionID="s", itemID="big-b", text="b" * 65536)
        self.assertEqual(a.result("session.interrupt", sessionID="s"), {"interrupted": True})
        a.provider.reply("release interrupted root")
        a.provider.consumed.get(timeout=10)
        a.event("execution.interrupted")
        a.result("session.awaitIdle", sessionID="s")

        before_history = a.result("session.history", sessionID="s")
        before_inbox = a.result("session.inbox.list", sessionID="s")
        before_wire = len(a.wire)
        a.error("LIMIT_EXCEEDED", "session.resume", sessionID="s")
        after_history = a.result("session.history", sessionID="s")
        self.assertEqual(after_history["messages"], before_history["messages"])
        self.assertEqual(after_history["lastExecution"], before_history["lastExecution"])
        self.assertEqual(a.result("session.inbox.list", sessionID="s"), before_inbox)
        emitted = [json.loads(raw) for direction, raw in a.wire[before_wire:] if direction == "stdout" and json.loads(raw).get("event")]
        self.assertTrue(all(row["event"] in ("execution.period.started", "execution.period.settled") for row in emitted))
        if emitted:
            started = next((row for row in emitted if row["event"] == "execution.period.started"), None)
            settled = next((row for row in emitted if row["event"] == "execution.period.settled"), None)
            self.assertIsNotNone(started)
            self.assertIsNotNone(settled)
            self.assertEqual(started["periodID"], settled["periodID"])
            self.assertEqual(settled["outcome"], "failed")
        self.assertTrue(a.provider.requests.empty())

        a.result("session.inbox.cancel", sessionID="s", itemID="big-b")
        a.result("session.wake", sessionID="s", scope="steer")
        start = a.event("execution.started", match=lambda event: event.get("itemID") == "big-a")
        self.assertEqual(start["itemID"], "big-a")
        promoted = a.event("inbox.promoted", match=lambda event: event.get("periodID") == start["periodID"] and event.get("itemID") == "big-a" and event.get("afterStep") == 0)
        self.assertEqual(promoted["itemIDs"], ["big-a"])
        a.provider.requests.get(timeout=10)
        a.provider.reply("single fits")
        a.event("execution.completed", match=lambda event: event.get("periodID") == start["periodID"])
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == start["periodID"])
        a.result("session.awaitIdle", sessionID="s")

        a.result("session.prompt", sessionID="s", itemID="root-two", text="r" * 100)
        a.event("execution.started")
        a.provider.requests.get(timeout=10)
        a.result("session.steer", sessionID="s", itemID="small-a", text="a" * 18000)
        a.result("session.steer", sessionID="s", itemID="small-b", text="b" * 18000)
        a.result("session.inbox.update", sessionID="s", itemID="small-b", delivery="queue")
        self.assertEqual(a.result("session.interrupt", sessionID="s"), {"interrupted": True})
        a.provider.reply("release second root")
        a.provider.consumed.get(timeout=10)
        a.event("execution.interrupted")
        a.result("session.awaitIdle", sessionID="s")

        before_history = a.result("session.history", sessionID="s")
        before_inbox = a.result("session.inbox.list", sessionID="s")
        before_events = sum("event" in json.loads(raw) for direction, raw in a.wire if direction == "stdout")
        self.assertEqual([(x["itemID"], x["delivery"]) for x in before_inbox], [("small-a", "steer"), ("small-b", "queue")])
        a.error("LIMIT_EXCEEDED", "session.inbox.update", sessionID="s", itemID="small-b", delivery="steer")
        self.assertEqual(a.result("session.history", sessionID="s"), before_history)
        self.assertEqual(a.result("session.inbox.list", sessionID="s"), before_inbox)
        self.assertEqual(sum("event" in json.loads(raw) for direction, raw in a.wire if direction == "stdout"), before_events)
        self.assertTrue(a.provider.requests.empty())

        a.result("session.inbox.update", sessionID="s", itemID="small-a", delivery="queue")
        a.result("session.inbox.update", sessionID="s", itemID="small-b", delivery="steer")
        single = a.event("execution.started", match=lambda event: event.get("itemID") == "small-b")
        self.assertEqual(single["itemID"], "small-b")
        promoted = a.event("inbox.promoted", match=lambda event: event.get("periodID") == single["periodID"] and event.get("itemID") == "small-b" and event.get("afterStep") == 0)
        self.assertEqual(promoted["itemIDs"], ["small-b"])
        a.provider.requests.get(timeout=10)
        a.provider.reply("small singleton fits")
        a.event("execution.completed", match=lambda event: event.get("periodID") == single["periodID"])
        a.event("execution.period.settled", match=lambda event: event.get("periodID") == single["periodID"])
        a.result("session.awaitIdle", sessionID="s")


class HttpForwardingTests(unittest.TestCase):
    def test_http_admission_update_and_promotion_events(self):
        http = HttpAgent(self)
        try:
            status, created = http.command("session.create", 1, sessionID="s")
            self.assertEqual(status, 200)
            self.assertEqual(created, {"id": 1, "ok": True, "result": {"sessionID": "s"}})
            status, prompted = http.command("session.prompt", 2, sessionID="s", itemID="root", text="held root")
            self.assertEqual(status, 200)
            self.assertEqual(prompted["result"], {"sessionID": "s", "itemID": "root"})
            event_name, period_started = http.sse_event()
            self.assertEqual(event_name, "execution.period.started")
            period_id = period_started["periodID"]
            self.assertTrue(period_id)
            self.assertEqual(period_started, {"event": "execution.period.started", "sessionID": "s", "periodID": period_id})
            observed = [(event_name, period_started)]
            while not any(name == "execution.started" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("periodID") == period_id for name, payload in observed) or not any(name == "inbox.promoted" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("itemIDs") == ["root"] and payload.get("afterStep") == 0 and payload.get("periodID") == period_id for name, payload in observed):
                observed.append(http.sse_event())
            initial = next(payload for name, payload in observed if name == "inbox.promoted" and payload.get("periodID") == period_id and payload.get("itemIDs") == ["root"])
            started = next(payload for name, payload in observed if name == "execution.started" and payload.get("periodID") == period_id and payload.get("itemID") == "root")
            self.assertEqual(initial, {"event": "inbox.promoted", "sessionID": "s", "itemID": "root", "itemIDs": ["root"], "afterStep": 0, "periodID": period_id})
            self.assertEqual(started, {"event": "execution.started", "sessionID": "s", "itemID": "root", "periodID": period_id})
            http.provider.requests.get(timeout=10)
            status, queued = http.command("session.enqueue", 3, sessionID="s", itemID="next", text="updated to steer")
            self.assertEqual(status, 200)
            self.assertEqual(queued["result"], {"sessionID": "s", "itemID": "next"})
            status, updated = http.command("session.inbox.update", 4, sessionID="s", itemID="next", delivery="steer")
            self.assertEqual(status, 200)
            self.assertEqual(updated, {"id": 4, "ok": True, "result": None})
            status, steered = http.command("session.steer", 5, sessionID="s", itemID="direct", text="direct HTTP steer")
            self.assertEqual(status, 200)
            self.assertEqual(steered["result"], {"sessionID": "s", "itemID": "direct"})
            status, listed = http.command("session.inbox.list", 6, sessionID="s")
            self.assertEqual(status, 200)
            self.assertEqual([(x["itemID"], x["delivery"]) for x in listed["result"]], [("next", "steer"), ("direct", "steer")])
            http.provider.reply("root completed")
            while not any(name == "text.delta" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("step") == 1 and payload.get("periodID") == period_id for name, payload in observed) or not any(name == "inbox.promoted" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("itemIDs") == ["next", "direct"] and payload.get("afterStep") == 1 and payload.get("periodID") == period_id for name, payload in observed):
                observed.append(http.sse_event())
            root_text = next(payload for name, payload in observed if name == "text.delta" and payload.get("periodID") == period_id and payload.get("itemID") == "root" and payload.get("step") == 1)
            promoted = next(payload for name, payload in observed if name == "inbox.promoted" and payload.get("periodID") == period_id and payload.get("afterStep") == 1)
            self.assertEqual(root_text, {"event": "text.delta", "sessionID": "s", "itemID": "root", "step": 1, "content": "root completed", "periodID": period_id})
            self.assertEqual((promoted["itemID"], promoted["itemIDs"], promoted["afterStep"], promoted["periodID"]),
                             ("root", ["next", "direct"], 1, period_id))
            self.assertEqual(promoted["sessionID"], "s")
            self.assertEqual(promoted["itemID"], "root")
            continued = http.provider.requests.get(timeout=10)
            self.assertEqual(continued["tool_choice"], "none")
            self.assertEqual([m["content"] for m in continued["messages"] if m["role"] == "user"][-2:], ["updated to steer", "direct HTTP steer"])
            http.provider.reply("steer continuation")
            while not any(name == "text.delta" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("step") == 2 and payload.get("periodID") == period_id for name, payload in observed) or not any(name == "execution.completed" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("periodID") == period_id for name, payload in observed) or not any(name == "execution.period.settled" and payload.get("sessionID") == "s" and payload.get("periodID") == period_id for name, payload in observed):
                observed.append(http.sse_event())
            text = next(payload for name, payload in observed if name == "text.delta" and payload.get("periodID") == period_id and payload.get("itemID") == "root" and payload.get("step") == 2)
            complete = next(payload for name, payload in observed if name == "execution.completed" and payload.get("periodID") == period_id and payload.get("itemID") == "root")
            settled = next(payload for name, payload in observed if name == "execution.period.settled" and payload.get("periodID") == period_id)
            self.assertEqual(text, {"event": "text.delta", "sessionID": "s", "itemID": "root", "step": 2, "content": "steer continuation", "periodID": period_id})
            self.assertEqual(complete, {"event": "execution.completed", "sessionID": "s", "itemID": "root", "steps": 2, "periodID": period_id})
            self.assertEqual(settled, {"event": "execution.period.settled", "sessionID": "s", "periodID": period_id, "outcome": "succeeded", "code": None, "reason": None})
            self.assertEqual({name: sum(event_name == name and payload.get("periodID") == period_id for event_name, payload in observed) for name in ("execution.period.started", "execution.started", "inbox.promoted", "text.delta", "execution.completed", "execution.period.settled")},
                             {"execution.period.started": 1, "execution.started": 1, "inbox.promoted": 2, "text.delta": 2, "execution.completed": 1, "execution.period.settled": 1})
            event_positions = {
                "period.started": next(index for index, (name, payload) in enumerate(observed) if name == "execution.period.started" and payload.get("sessionID") == "s" and payload.get("periodID") == period_id),
                "root.started": next(index for index, (name, payload) in enumerate(observed) if name == "execution.started" and payload.get("itemID") == "root" and payload.get("periodID") == period_id),
                "initial.promoted": next(index for index, (name, payload) in enumerate(observed) if name == "inbox.promoted" and payload.get("itemIDs") == ["root"] and payload.get("afterStep") == 0 and payload.get("periodID") == period_id),
                "step1.text": next(index for index, (name, payload) in enumerate(observed) if name == "text.delta" and payload.get("itemID") == "root" and payload.get("step") == 1 and payload.get("periodID") == period_id),
                "later.promoted": next(index for index, (name, payload) in enumerate(observed) if name == "inbox.promoted" and payload.get("itemIDs") == ["next", "direct"] and payload.get("afterStep") == 1 and payload.get("periodID") == period_id),
                "step2.text": next(index for index, (name, payload) in enumerate(observed) if name == "text.delta" and payload.get("itemID") == "root" and payload.get("step") == 2 and payload.get("periodID") == period_id),
                "root.complete": next(index for index, (name, payload) in enumerate(observed) if name == "execution.completed" and payload.get("itemID") == "root" and payload.get("periodID") == period_id),
                "settled": next(index for index, (name, payload) in enumerate(observed) if name == "execution.period.settled" and payload.get("periodID") == period_id),
            }
            self.assertLess(event_positions["period.started"], event_positions["root.started"])
            self.assertLess(event_positions["period.started"], event_positions["initial.promoted"])
            self.assertLess(event_positions["initial.promoted"], event_positions["step1.text"])
            self.assertLess(event_positions["root.started"], event_positions["step1.text"])
            self.assertLess(event_positions["step1.text"], event_positions["later.promoted"])
            self.assertLess(event_positions["later.promoted"], event_positions["step2.text"])
            self.assertLess(event_positions["step2.text"], event_positions["root.complete"])
            self.assertLess(event_positions["root.complete"], event_positions["settled"])
            self.assertTrue(http.provider.requests.empty())
        finally:
            http.close()

    def test_http_rejects_invalid_delivery_without_changing_queue_mode(self):
        http = HttpAgent(self)
        try:
            self.assertEqual(http.command("session.create", 1, sessionID="s")[0], 200)
            status, prompted = http.command("session.prompt", 2, sessionID="s", itemID="root", text="held root")
            self.assertEqual(status, 200)
            self.assertTrue(prompted["ok"])
            period_name, period = http.sse_event()
            self.assertEqual(period_name, "execution.period.started")
            period_id = period["periodID"]
            self.assertEqual(period, {"event": "execution.period.started", "sessionID": "s", "periodID": period_id})
            observed = [(period_name, period)]
            while not any(name == "execution.started" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("periodID") == period_id for name, payload in observed) or not any(name == "inbox.promoted" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("itemIDs") == ["root"] and payload.get("afterStep") == 0 and payload.get("periodID") == period_id for name, payload in observed):
                observed.append(http.sse_event())
            initial = next(payload for name, payload in observed if name == "inbox.promoted" and payload.get("periodID") == period_id and payload.get("itemIDs") == ["root"])
            root = next(payload for name, payload in observed if name == "execution.started" and payload.get("periodID") == period_id and payload.get("itemID") == "root")
            self.assertEqual(initial, {"event": "inbox.promoted", "sessionID": "s", "itemID": "root", "itemIDs": ["root"], "afterStep": 0, "periodID": period_id})
            self.assertEqual(root, {"event": "execution.started", "sessionID": "s", "itemID": "root", "periodID": period_id})
            root_request = http.provider.requests.get(timeout=10)
            self.assertEqual(root_request["messages"][-1]["content"], "held root")
            status, queued = http.command("session.enqueue", 3, sessionID="s", itemID="queued", text="remain queued")
            self.assertEqual(status, 200)
            self.assertTrue(queued["ok"])
            for request_id, delivery in ((4, "unsupported"), (5, None), (6, 17)):
                status, rejected = http.command("session.inbox.update", request_id, sessionID="s", itemID="queued", delivery=delivery)
                self.assertEqual(status, 400)
                self.assertFalse(rejected["ok"])
                self.assertEqual(rejected["error"]["code"], "INVALID_REQUEST")
            status, listed = http.command("session.inbox.list", 7, sessionID="s")
            self.assertEqual(status, 200)
            self.assertEqual(listed["result"], [{"itemID": "queued", "text": "remain queued", "delivery": "queue"}])
            self.assertTrue(http.provider.requests.empty())
            http.provider.reply("root completed")
            while not any(name == "text.delta" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("step") == 1 and payload.get("periodID") == period_id for name, payload in observed) or not any(name == "execution.completed" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("periodID") == period_id for name, payload in observed) or not any(name == "execution.started" and payload.get("sessionID") == "s" and payload.get("itemID") == "queued" and payload.get("periodID") == period_id for name, payload in observed):
                observed.append(http.sse_event())
            root_text = next(payload for name, payload in observed if name == "text.delta" and payload.get("periodID") == period_id and payload.get("itemID") == "root" and payload.get("step") == 1)
            root_complete = next(payload for name, payload in observed if name == "execution.completed" and payload.get("periodID") == period_id and payload.get("itemID") == "root")
            queued_start = next(payload for name, payload in observed if name == "execution.started" and payload.get("periodID") == period_id and payload.get("itemID") == "queued")
            self.assertEqual(root_text, {"event": "text.delta", "sessionID": "s", "itemID": "root", "step": 1, "content": "root completed", "periodID": period_id})
            self.assertEqual(root_complete, {"event": "execution.completed", "sessionID": "s", "itemID": "root", "steps": 1, "periodID": period_id})
            self.assertEqual(queued_start, {"event": "execution.started", "sessionID": "s", "itemID": "queued", "periodID": period_id})
            self.assertFalse(any(name == "inbox.promoted" and payload.get("periodID") == period_id and payload.get("itemID") == "root" and "queued" in payload.get("itemIDs", []) for name, payload in observed))
            queued_request = http.provider.requests.get(timeout=10)
            self.assertEqual(queued_request["messages"][-1]["content"], "remain queued")
            self.assertEqual(sum(message.get("role") == "user" and message.get("content") == "remain queued" for message in queued_request["messages"]), 1)
            self.assertTrue(http.provider.requests.empty())
            http.provider.reply("queued completed")
            while not any(name == "execution.period.settled" and payload.get("sessionID") == "s" and payload.get("periodID") == period_id for name, payload in observed):
                observed.append(http.sse_event())
            queued_text = next(payload for name, payload in observed if name == "text.delta" and payload.get("periodID") == period_id and payload.get("itemID") == "queued" and payload.get("step") == 1)
            queued_complete = next(payload for name, payload in observed if name == "execution.completed" and payload.get("periodID") == period_id and payload.get("itemID") == "queued")
            settled = next(payload for name, payload in observed if name == "execution.period.settled" and payload.get("periodID") == period_id)
            self.assertEqual(queued_text, {"event": "text.delta", "sessionID": "s", "itemID": "queued", "step": 1, "content": "queued completed", "periodID": period_id})
            self.assertEqual(queued_complete, {"event": "execution.completed", "sessionID": "s", "itemID": "queued", "steps": 1, "periodID": period_id})
            self.assertEqual(settled, {"event": "execution.period.settled", "sessionID": "s", "periodID": period_id, "outcome": "succeeded", "code": None, "reason": None})
            self.assertEqual(sum(name == "execution.period.started" and payload.get("periodID") == period_id for name, payload in observed), 1)
            self.assertEqual(sum(name == "execution.started" and payload.get("periodID") == period_id for name, payload in observed), 2)
            self.assertEqual(sum(name == "inbox.promoted" and payload.get("periodID") == period_id and payload.get("itemID") == "root" and payload.get("itemIDs") == ["root"] and payload.get("afterStep") == 0 for name, payload in observed), 1)
            self.assertEqual(sum(name == "text.delta" and payload.get("periodID") == period_id for name, payload in observed), 2)
            self.assertEqual(sum(name == "execution.completed" and payload.get("periodID") == period_id for name, payload in observed), 2)
            self.assertEqual(sum(name == "execution.period.settled" and payload.get("periodID") == period_id for name, payload in observed), 1)
            period_start_position = next(index for index, (name, payload) in enumerate(observed) if name == "execution.period.started" and payload.get("sessionID") == "s" and payload.get("periodID") == period_id)
            root_start_position = next(index for index, (name, payload) in enumerate(observed) if name == "execution.started" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("periodID") == period_id)
            queued_start_position = next(index for index, (name, payload) in enumerate(observed) if name == "execution.started" and payload.get("sessionID") == "s" and payload.get("itemID") == "queued" and payload.get("periodID") == period_id)
            initial_promotion_position = next(index for index, (name, payload) in enumerate(observed) if name == "inbox.promoted" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("itemIDs") == ["root"] and payload.get("afterStep") == 0 and payload.get("periodID") == period_id)
            root_text_position = next(index for index, (name, payload) in enumerate(observed) if name == "text.delta" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("step") == 1 and payload.get("periodID") == period_id)
            completion_position = next(index for index, (name, payload) in enumerate(observed) if name == "execution.completed" and payload.get("sessionID") == "s" and payload.get("itemID") == "root" and payload.get("periodID") == period_id)
            queued_text_position = next(index for index, (name, payload) in enumerate(observed) if name == "text.delta" and payload.get("sessionID") == "s" and payload.get("itemID") == "queued" and payload.get("step") == 1 and payload.get("periodID") == period_id)
            queued_completion_position = next(index for index, (name, payload) in enumerate(observed) if name == "execution.completed" and payload.get("sessionID") == "s" and payload.get("itemID") == "queued" and payload.get("periodID") == period_id)
            settlement_position = next(index for index, (name, payload) in enumerate(observed) if name == "execution.period.settled" and payload.get("sessionID") == "s" and payload.get("periodID") == period_id)
            self.assertLess(period_start_position, root_start_position)
            self.assertLess(period_start_position, initial_promotion_position)
            self.assertLess(period_start_position, root_text_position)
            self.assertLess(period_start_position, completion_position)
            self.assertLess(period_start_position, queued_start_position)
            self.assertLess(period_start_position, queued_text_position)
            self.assertLess(period_start_position, queued_completion_position)
            self.assertLess(period_start_position, settlement_position)
            self.assertLess(root_start_position, root_text_position)
            self.assertLess(root_text_position, completion_position)
            self.assertLess(completion_position, queued_start_position)
            self.assertLess(queued_start_position, queued_text_position)
            self.assertLess(queued_text_position, queued_completion_position)
            self.assertLess(queued_completion_position, settlement_position)
            self.assertLess(completion_position, settlement_position)
            self.assertTrue(http.provider.requests.empty())
            self.assertEqual(http.command("session.awaitIdle", 8, sessionID="s"), (200, {"id": 8, "ok": True, "result": None}))
            history = http.command("session.history", 9, sessionID="s")[1]["result"]
            self.assertEqual([message["itemID"] for message in history["messages"] if message["role"] == "user"], ["root", "queued"])
            self.assertEqual([message["content"] for message in history["messages"] if message["role"] == "assistant"], ["root completed", "queued completed"])
            self.assertEqual(history["inbox"], [])
            self.assertEqual(history["lastExecution"]["itemID"], "queued")
            self.assertEqual(history["lastExecution"]["status"], "completed")
            self.assertEqual(history["lastExecution"]["steps"], 1)
        finally:
            http.close()


if __name__ == "__main__":
    unittest.main()
