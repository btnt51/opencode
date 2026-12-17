"""Public black-box coverage for opt-in parallel M2 sessions."""

import http.client
from concurrent.futures import ThreadPoolExecutor
import json
import os
import queue
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


TOKEN = "m2h-test-token-0123456789-abcdefghijklmnop"


class Provider:
    """Loopback SSE provider keyed by the user marker in each request."""

    def __init__(self):
        self.requests = queue.Queue()
        self.lock = threading.Lock()
        self.release = {}
        self.counts = {}
        self.histories = {}
        self.observed_requests = []
        self.claimed_requests = set()
        self.children = []
        self.reject = set()

        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):
                pass

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(size))
                marker = owner.marker(body["messages"])
                with owner.lock:
                    owner.counts[marker] = owner.counts.get(marker, 0) + 1
                    step = owner.counts[marker]
                    owner.histories.setdefault(marker, []).append(body["messages"])
                    gate = owner.release.setdefault(marker, threading.Event())
                owner.requests.put((marker, step, body))
                with owner.lock:
                    owner.observed_requests.append((marker, step, body))
                gate.wait(15)
                if marker in owner.reject:
                    self.send_response(503)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                response = owner.response(marker, step, body)
                payload = b"".join(
                    b"data: " + json.dumps(frame).encode() + b"\n\n"
                    for frame in response
                ) + b"data: [DONE]\n\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                try:
                    self.wfile.write(payload)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    @staticmethod
    def marker(messages):
        for message in messages:
            content = message.get("content") or ""
            if isinstance(content, str) and content.startswith("M2H-"):
                return content.split()[0]
            if message.get("role") == "tool" and isinstance(content, str):
                for word in content.split():
                    if word.startswith("M2H-"):
                        return word
        return "M2H-unknown"

    @staticmethod
    def response(marker, step, body):
        if marker.endswith("-TOOL") and step == 1:
            call = {
                "index": 0,
                "id": "call-" + marker,
                "type": "function",
                "function": {"name": "echo", "arguments": json.dumps({"text": marker})},
            }
            return [{"choices": [{"index": 0, "delta": {"tool_calls": [call]}, "finish_reason": "tool_calls"}]}]
        if marker.endswith("-TOOL") and step == 2:
            tool_messages = [m for m in body["messages"] if m.get("role") == "tool"]
            assert tool_messages and tool_messages[-1].get("tool_call_id") == "call-" + marker
            assert tool_messages[-1].get("content") == "JS:" + marker
        text = "done-" + marker
        return [{"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": "stop"}]}]

    def wait_request(self, marker, step=1, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for observed in self.request_log():
                key = (observed[0], observed[1])
                if key == (marker, step) and key not in self.claimed_requests:
                    self.claimed_requests.add(key)
                    return observed
            time.sleep(0.01)
        raise AssertionError(f"provider request not observed for {marker} step {step}")

    def wait_request_containing(self, content, role="user", timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for observed in self.request_log():
                marker, step, body = observed
                key = (marker, step)
                if key in self.claimed_requests:
                    continue
                if any(message.get("role") == role and message.get("content") == content
                       for message in body.get("messages", [])):
                    self.claimed_requests.add(key)
                    return observed
            time.sleep(0.01)
        raise AssertionError(f"provider request containing the public message was not observed: {content}")

    def open(self, marker):
        with self.lock:
            self.release.setdefault(marker, threading.Event()).set()

    def pending(self, marker):
        with self.lock:
            return self.counts.get(marker, 0)

    def count(self, marker):
        with self.lock:
            return self.counts.get(marker, 0)

    def request_log(self):
        with self.lock:
            return list(self.observed_requests)

    def close(self):
        for process in self.children:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream and not stream.closed:
                    stream.close()
        with self.lock:
            for gate in self.release.values():
                gate.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class JsonlProcess:
    def __init__(self, env, db, directory, *options):
        command = [
            os.environ["OPENCODE_RUST_BIN"], "agent", "--db", str(db),
            "--directory", str(directory), "--base-url", env.base_url,
            "--model", "m2h-test", "--bun", os.environ["OPENCODE_BUN"],
            "--host", os.environ["OPENCODE_BRIDGE_HOST"], *options,
        ]
        self.process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1,
        )
        env.children.append(self.process)
        self.lines = queue.Queue()
        self.records = []
        self.record_lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        ready = self.next_line(timeout=70)
        if ready != {"event": "ready", "protocol": "m2a/2"}:
            raise AssertionError(f"unexpected readiness record: {ready!r}")
        self.next_id = 0

    def _read(self):
        for line in self.process.stdout:
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                value = line
            with self.record_lock:
                self.records.append(value)
            self.lines.put(value)
        self.lines.put(None)

    def next_line(self, timeout=5):
        try:
            value = self.lines.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError("timed out waiting for public JSONL output")
        if value is None:
            raise AssertionError("process closed its JSONL output")
        return value

    def send(self, op, **fields):
        self.next_id += 1
        request_id = self.next_id
        self.process.stdin.write(json.dumps({"id": request_id, "op": op, **fields}) + "\n")
        self.process.stdin.flush()
        return request_id

    def reply(self, request_id, timeout=5):
        seen = []
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            item = self.next_line(max(0.01, deadline - time.monotonic()))
            seen.append(item)
            if isinstance(item, dict) and item.get("id") == request_id:
                return item, seen
        raise AssertionError(f"reply {request_id} was not observed")

    def command(self, op, **fields):
        request_id = self.send(op, **fields)
        return self.reply(request_id)[0]

    def close_stdin(self):
        self.process.stdin.close()

    def wait(self, timeout=10):
        status = self.process.wait(timeout=timeout)
        self.reader.join(timeout=2)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream and not stream.closed:
                stream.close()
        return status

    def observed(self):
        with self.record_lock:
            return list(self.records)


class HttpProcess:
    def __init__(self, provider, db, directory, *options):
        self.token = TOKEN
        self.temp_env = os.environ.copy()
        self.temp_env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
        command = [
            os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(db),
            "--directory", str(directory), "--base-url", provider.base_url,
            "--model", "m2h-test", "--bun", os.environ["OPENCODE_BUN"],
            "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", *options,
        ]
        self.process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, env=self.temp_env,
        )
        self.provider = provider
        self.provider.children.append(self.process)
        line = self.process.stdout.readline()
        record = json.loads(line)
        if record.get("event") != "ready" or record.get("protocol") != "m2b/2":
            raise AssertionError(f"unexpected HTTP readiness record: {record!r}")
        self.base = record["url"]
        self.port = int(self.base.rsplit(":", 1)[1])

    def command(self, value):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request(
            "POST", "/experimental/m2/command", body=json.dumps(value),
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
        )
        response = connection.getresponse()
        payload = json.loads(response.read())
        connection.close()
        return response.status, payload

    def wait(self, timeout=10):
        status = self.process.wait(timeout=timeout)
        for stream in (self.process.stdout, self.process.stderr):
            if stream and not stream.closed:
                stream.close()
        return status

    def events(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request("GET", "/experimental/m2/events", headers={"Authorization": "Bearer " + self.token})
        response = connection.getresponse()
        if response.status != 200:
            raise AssertionError(f"SSE subscription failed with HTTP {response.status}")
        return connection, response


def read_sse_frame(stream):
    fields = {}
    while True:
        line = stream.readline().decode("utf-8").rstrip("\r\n")
        if not line:
            if fields:
                return fields
            continue
        if line.startswith("event: "):
            fields["event"] = line[7:]
        if line.startswith("data: "):
            fields["data"] = json.loads(line[6:])


class ParallelSessions(unittest.TestCase):
    def setUp(self):
        for name in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST"):
            self.assertTrue(Path(os.environ[name]).is_absolute(), name + " must be absolute")
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-m2h-")
        self.root = Path(self.temp.name)
        self.directory = self.root / "project"
        self.directory.mkdir()
        self.db = self.root / "sessions.sqlite"
        self.provider = Provider()

    def tearDown(self):
        self.provider.close()
        self.temp.cleanup()

    def wait_terminal(self, client, session, item, status, timeout=5):
        terminal_name = {
            "completed": "execution.completed",
            "failed": "execution.failed",
            "interrupted": "execution.interrupted",
        }[status]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            history = client.command("session.history", sessionID=session)["result"]
            execution = history["lastExecution"]
            events = [
                record for record in client.observed()
                if isinstance(record, dict)
                and record.get("sessionID") == session
                and record.get("itemID") == item
            ]
            terminals = [event for event in events if event.get("event") in (
                "execution.completed", "execution.failed", "execution.interrupted",
            )]
            if execution and execution["status"] == status and any(event.get("event") == terminal_name for event in terminals):
                time.sleep(0.05)
                events = [
                    record for record in client.observed()
                    if isinstance(record, dict)
                    and record.get("sessionID") == session
                    and record.get("itemID") == item
                ]
                terminals = [event for event in events if event.get("event") in (
                    "execution.completed", "execution.failed", "execution.interrupted",
                )]
                self.assertEqual(len(terminals), 1)
                self.assertEqual(terminals[0]["event"], terminal_name)
                return history, events
            time.sleep(0.03)
        self.fail(f"{session}/{item} did not reach matching {status} history and terminal event")

    def collect_sse_until(self, stream, observed, predicate, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = read_sse_frame(stream)["data"]
            observed.append(frame)
            if predicate(frame):
                return
        self.fail("timed out waiting for the expected public SSE event")

    def wait_record(self, client, predicate, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for record in client.observed():
                if predicate(record):
                    return record
            time.sleep(0.01)
        self.fail("timed out waiting for the expected public JSONL event")

    def test_distinct_session_prompt_queues_when_period_capacity_is_full(self):
        client = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        for session in ("a", "b", "c"):
            self.assertTrue(client.command("session.create", sessionID=session)["ok"])
        prompt_a = client.send("session.prompt", sessionID="a", itemID="a1", text="M2H-A")
        self.assertTrue(client.reply(prompt_a)[0]["ok"])
        self.provider.wait_request("M2H-A")
        prompt_b = client.send("session.prompt", sessionID="b", itemID="b1", text="M2H-B")
        self.assertTrue(client.reply(prompt_b)[0]["ok"])
        self.provider.wait_request("M2H-B")
        self.assertTrue(client.command("session.prompt", sessionID="c", itemID="c1", text="M2H-C")["ok"])
        self.assertTrue(client.command("session.prompt", sessionID="a", itemID="a2", text="M2H-A-SECOND", resume=False)["ok"])
        self.assertEqual(client.command("session.execution.active")["result"], ["a", "b", "c"])
        self.assertTrue(client.command("session.enqueue", sessionID="c", itemID="parked", text="M2H-C-PARK")["ok"])
        self.assertEqual(client.command("session.inbox.list", sessionID="c")["result"], [
            {"itemID": "c1", "text": "M2H-C", "delivery": "steer"},
            {"itemID": "parked", "text": "M2H-C-PARK", "delivery": "queue"},
        ])
        self.assertTrue(client.command("session.enqueue", sessionID="c", itemID="parked", text="replacement ignored")["ok"])
        self.assertEqual(self.provider.count("M2H-C"), 0)
        self.provider.open("M2H-B")
        self.wait_terminal(client, "b", "b1", "completed")
        self.provider.wait_request("M2H-C")
        self.assertEqual(self.provider.count("M2H-C-PARK"), 0)
        a = client.command("session.history", sessionID="a")["result"]["lastExecution"]
        self.assertEqual(a["status"], "running")
        a_terminals = [
            record for record in client.observed()
            if isinstance(record, dict)
            and record.get("sessionID") == "a"
            and record.get("itemID") == "a1"
            and record.get("event") in ("execution.completed", "execution.failed", "execution.interrupted")
        ]
        self.assertEqual(a_terminals, [])
        self.provider.open("M2H-C")
        self.wait_terminal(client, "c", "c1", "completed")
        parked_request = self.provider.wait_request_containing("M2H-C-PARK")
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "M2H-C-PARK"
                            for message in parked_request[2]["messages"]))
        self.provider.open("M2H-C-PARK")
        self.wait_terminal(client, "c", "parked", "completed")
        held_a = client.command("session.history", sessionID="a")["result"]["lastExecution"]
        self.assertEqual(held_a["status"], "running")
        self.provider.open("M2H-A")
        self.wait_terminal(client, "a", "a1", "completed")
        records = client.observed()
        for session, item, request_id in (("a", "a1", prompt_a), ("b", "b1", prompt_b)):
            root = [r for r in records if isinstance(r, dict) and r.get("sessionID") == session and r.get("itemID") == item]
            reply_position = next(i for i, r in enumerate(records) if isinstance(r, dict) and r.get("id") == request_id)
            started_position = next(i for i, r in enumerate(records) if isinstance(r, dict) and r.get("event") == "execution.started" and r.get("sessionID") == session and r.get("itemID") == item)
            self.assertLess(reply_position, started_position)
            self.assertEqual(sum(r.get("event") in ("execution.completed", "execution.failed", "execution.interrupted") for r in root), 1)
        for marker in ("M2H-A", "M2H-B"):
            first = self.provider.histories[marker][0]
            self.assertTrue(any(message.get("content") == marker for message in first))
        client.command("close")
        self.assertEqual(client.wait(timeout=10), 0)

    def test_default_limit_one_and_invalid_capacity_options(self):
        invalid_options = (
            ["--max-active-sessions", "0"],
            ["--max-active-sessions", "9"],
            ["--max-active-sessions", "2x"],
            ["--max-active-sessions", "2", "--max-active-sessions", "2"],
            ["--max-active-sessions"],
        )
        for command in ("agent", "serve"):
            for option in invalid_options:
                args = [
                    os.environ["OPENCODE_RUST_BIN"], command, "--db", str(self.db),
                    "--directory", str(self.directory), "--base-url", self.provider.base_url,
                    "--model", "m2h-test", "--bun", os.environ["OPENCODE_BUN"],
                    "--host", os.environ["OPENCODE_BRIDGE_HOST"], *option,
                ]
                env = os.environ.copy()
                env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
                if command == "serve":
                    args.extend(["--port", "0"])
                process = subprocess.run(args, capture_output=True, text=True, timeout=5, env=env)
                self.assertEqual(process.returncode, 2)
                self.assertEqual(process.stdout, "")
                self.assertEqual(self.provider.counts, {})
        client = JsonlProcess(self.provider, self.db, self.directory)
        for session in ("d1", "d2"):
            client.command("session.create", sessionID=session)
        client.command("session.prompt", sessionID="d1", itemID="one", text="M2H-DEFAULT")
        self.provider.wait_request("M2H-DEFAULT")
        self.assertTrue(client.command("session.prompt", sessionID="d2", itemID="two", text="M2H-BLOCKED")["ok"])
        history = client.command("session.history", sessionID="d2")["result"]
        self.assertTrue(any(item.get("itemID") == "two" and item.get("text") == "M2H-BLOCKED" for item in history["inbox"]))
        self.assertFalse(any(message.get("content") == "M2H-BLOCKED" for message in history["messages"]))
        self.assertEqual(client.command("session.execution.active")["result"], ["d1", "d2"])
        self.assertEqual(self.provider.count("M2H-BLOCKED"), 0)
        self.provider.open("M2H-DEFAULT")
        self.wait_terminal(client, "d1", "one", "completed")
        self.provider.wait_request("M2H-BLOCKED", timeout=10)
        self.assertTrue(client.command("session.prompt", sessionID="d2", itemID="two", text="M2H-AFTERDEFAULT")["ok"])
        self.provider.open("M2H-BLOCKED")
        self.wait_terminal(client, "d2", "two", "completed")
        client.command("close")
        self.assertEqual(client.wait(timeout=10), 0)

    def test_eight_selected_periods_queue_ninth_distinct_session(self):
        client = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "8")
        for i in range(9):
            self.assertTrue(client.command("session.create", sessionID=f"s{i}")["ok"])
        for i in range(8):
            result = client.command("session.prompt", sessionID=f"s{i}", itemID=f"i{i}", text=f"M2H-S{i}")
            self.assertTrue(result["ok"])
        for i in range(8):
            self.provider.wait_request(f"M2H-S{i}")
        ninth = client.command("session.prompt", sessionID="s8", itemID="i8", text="M2H-S8")
        self.assertTrue(ninth["ok"])
        self.assertEqual(client.command("session.execution.active")["result"], [f"s{i}" for i in range(9)])
        duplicate = client.command("session.prompt", sessionID="s0", itemID="i0", text="ignored")
        self.assertTrue(duplicate["ok"])
        self.assertEqual(self.provider.count("M2H-S0"), 1)
        self.assertTrue(client.command("session.create", sessionID="s9")["ok"])
        self.assertTrue(client.command("session.enqueue", sessionID="s9", itemID="queued", text="M2H-AT-CAPACITY")["ok"])
        self.assertTrue(client.command("session.inbox.update", sessionID="s9", itemID="queued", delivery="queue")["ok"])
        self.assertEqual(client.command("session.inbox.list", sessionID="s9")["result"][0]["delivery"], "queue")
        self.assertTrue(client.command("session.inbox.cancel", sessionID="s9", itemID="queued")["ok"])
        self.assertEqual(self.provider.count("M2H-AT-CAPACITY"), 0)
        for i in range(8):
            self.provider.open(f"M2H-S{i}")
        for i in range(8):
            self.wait_terminal(client, f"s{i}", f"i{i}", "completed")
        self.provider.wait_request("M2H-S8")
        self.provider.open("M2H-S8")
        self.wait_terminal(client, "s8", "i8", "completed")
        client.command("close")
        self.assertEqual(client.wait(timeout=10), 0)

    def test_failure_and_interrupt_release_only_their_slots(self):
        client = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        for session in ("fa", "fb", "fc", "fd"):
            self.assertTrue(client.command("session.create", sessionID=session)["ok"])
        self.provider.reject.add("M2H-FAIL")
        client.command("session.prompt", sessionID="fa", itemID="fa1", text="M2H-FAIL")
        self.provider.wait_request("M2H-FAIL")
        client.command("session.prompt", sessionID="fb", itemID="fb1", text="M2H-INTERRUPT")
        self.provider.wait_request("M2H-INTERRUPT")
        queued = client.command("session.prompt", sessionID="fc", itemID="fc1", text="M2H-FULL")
        self.assertTrue(queued["ok"])
        self.assertEqual(client.command("session.execution.active")["result"], ["fa", "fb", "fc"])
        self.provider.open("M2H-FAIL")
        self.wait_terminal(client, "fa", "fa1", "failed")
        self.provider.wait_request("M2H-FULL")
        interrupted = client.command("session.interrupt", sessionID="fb")
        self.assertTrue(interrupted["ok"])
        self.assertEqual(interrupted["result"], {"interrupted": True})
        _, interrupted_events = self.wait_terminal(client, "fb", "fb1", "interrupted")
        interrupted_event = next(event for event in interrupted_events if event.get("event") == "execution.interrupted")
        self.assertEqual(interrupted_event["reason"], "user")
        self.assertTrue(client.command("session.prompt", sessionID="fd", itemID="fd1", text="M2H-AFTERINTERRUPT")["ok"])
        self.provider.wait_request("M2H-AFTERINTERRUPT")
        self.provider.open("M2H-FULL")
        self.provider.open("M2H-AFTERINTERRUPT")
        self.wait_terminal(client, "fc", "fc1", "completed")
        self.wait_terminal(client, "fd", "fd1", "completed")
        client.command("close")
        self.assertEqual(client.wait(timeout=10), 0)

    def test_limited_observer_does_not_claim_queued_session_intent(self):
        server = HttpProcess(self.provider, self.db, self.directory, "--max-active-sessions", "1")
        connection, events = server.events()
        self.assertEqual(read_sse_frame(events)["event"], "connected")
        observed = []
        try:
            def cmd(request_id, op, **fields):
                return server.command({"id": request_id, "op": op, **fields})

            status, reply = cmd("create", "session.create", sessionID="one")
            self.assertEqual((status, reply["ok"]), (200, True))
            status, queued_a = cmd("enqueue-a", "session.enqueue", sessionID="one", itemID="A", text="root A")
            self.assertEqual((status, queued_a["result"]), (200, {"sessionID": "one", "itemID": "A"}))
            status, queued_b = cmd("enqueue-b", "session.enqueue", sessionID="one", itemID="B", text="M2H-ROOT-B")
            self.assertEqual((status, queued_b["result"]), (200, {"sessionID": "one", "itemID": "B"}))
            status, drain = cmd("observer-drain", "session.drain", sessionID="one", maxItems=1)
            self.assertEqual((status, drain["ok"], drain["result"]), (200, True, None))
            request_a = self.provider.wait_request_containing("root A")
            self.assertTrue(any(message.get("role") == "user" and message.get("content") == "root A"
                                for message in request_a[2]["messages"]))
            self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "execution.started"
                                   and frame.get("sessionID") == "one" and frame.get("itemID") == "A")
            status, wake = cmd("input-wake", "session.wake", sessionID="one", scope="input")
            self.assertEqual((status, wake["id"], wake["ok"]), (200, "input-wake", True))

            self.provider.open("M2H-unknown")
            self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "execution.completed"
                                   and frame.get("sessionID") == "one" and frame.get("itemID") == "A")
            self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "drain.stopped"
                                   and frame.get("sessionID") == "one" and frame.get("drainID") == "observer-drain")
            stop = next(frame for frame in observed if frame.get("event") == "drain.stopped"
                        and frame.get("sessionID") == "one" and frame.get("drainID") == "observer-drain")
            self.assertEqual((stop["delivered"], stop["reason"]), (1, "limit"))
            self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "execution.started"
                                   and frame.get("sessionID") == "one" and frame.get("itemID") == "B")
            period = next(frame for frame in observed if frame.get("event") == "execution.period.started"
                          and frame.get("sessionID") == "one")
            b_started = next(frame for frame in observed if frame.get("event") == "execution.started"
                             and frame.get("sessionID") == "one" and frame.get("itemID") == "B")
            self.assertEqual(b_started["periodID"], period["periodID"])
            self.assertEqual(sum(frame.get("event") == "execution.period.started" and frame.get("sessionID") == "one"
                                 for frame in observed), 1)
            self.assertLess(
                next(i for i, frame in enumerate(observed) if frame.get("event") == "drain.stopped"
                     and frame.get("drainID") == "observer-drain"),
                next(i for i, frame in enumerate(observed) if frame.get("event") == "execution.started"
                     and frame.get("sessionID") == "one" and frame.get("itemID") == "B"),
            )
            request_b = self.provider.wait_request_containing("M2H-ROOT-B")
            self.assertTrue(any(message.get("role") == "user" and message.get("content") == "M2H-ROOT-B"
                                for message in request_b[2]["messages"]))
            self.assertEqual(request_b[0], "M2H-ROOT-B")
            self.assertEqual(request_b[1], 1)
            running_status, running = cmd("history-b", "session.history", sessionID="one")
            self.assertEqual((running_status, running["result"]["lastExecution"]["itemID"],
                              running["result"]["lastExecution"]["status"]), (200, "B", "running"))

            self.provider.open("M2H-ROOT-B")
            self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "execution.completed"
                                   and frame.get("sessionID") == "one" and frame.get("itemID") == "B")
            self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "execution.period.settled"
                                   and frame.get("sessionID") == "one")
            idle_status, idle = cmd("idle-b", "session.awaitIdle", sessionID="one")
            self.assertEqual((idle_status, idle["ok"], idle["result"]), (200, True, None))
            self.assertEqual(sum(frame.get("event") == "execution.period.settled" and frame.get("sessionID") == "one"
                                 for frame in observed), 1)
            self.assertEqual(sum(frame.get("event") == "execution.started" and frame.get("sessionID") == "one"
                                 and frame.get("itemID") == "A" for frame in observed), 1)
            self.assertEqual(sum(frame.get("event") == "execution.started" and frame.get("sessionID") == "one"
                                 and frame.get("itemID") == "B" for frame in observed), 1)
            self.assertEqual(sum(frame.get("event") == "execution.completed" and frame.get("sessionID") == "one"
                                 and frame.get("itemID") == "A" for frame in observed), 1)
            self.assertEqual(sum(frame.get("event") == "execution.completed" and frame.get("sessionID") == "one"
                                 and frame.get("itemID") == "B" for frame in observed), 1)
            history_status, history = cmd("final-history", "session.history", sessionID="one")
            self.assertEqual(history_status, 200)
            self.assertEqual([message["content"] for message in history["result"]["messages"]
                              if message.get("role") == "user"], ["root A", "M2H-ROOT-B"])
            self.assertEqual(self.provider.count("M2H-unknown"), 1)
            self.assertEqual(self.provider.count("M2H-ROOT-B"), 1)
            self.assertEqual(cmd("close", "close")[0], 200)
            self.assertEqual(server.wait(timeout=10), 0)
        finally:
            self.provider.open("M2H-unknown")
            self.provider.open("M2H-ROOT-B")
            if server.process.poll() is None:
                server.process.kill()
                server.wait(timeout=5)
            connection.close()

    def test_queued_reservation_interrupt_preserves_pending_input(self):
        client = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        for session in ("qa", "qb", "qc"):
            self.assertTrue(client.command("session.create", sessionID=session)["ok"])
        client.command("session.prompt", sessionID="qa", itemID="qa1", text="M2H-QUEUE-A")
        self.provider.wait_request("M2H-QUEUE-A")
        client.command("session.prompt", sessionID="qb", itemID="qb1", text="M2H-QUEUE-B")
        self.provider.wait_request("M2H-QUEUE-B")

        queued = client.command("session.prompt", sessionID="qc", itemID="qc1", text="M2H-QUEUE-C")
        self.assertTrue(queued["ok"])
        self.assertEqual(client.command("session.execution.active")["result"], ["qa", "qb", "qc"])
        before = client.command("session.history", sessionID="qc")["result"]

        interrupted = client.command("session.interrupt", sessionID="qc")
        self.assertTrue(interrupted["ok"])
        self.assertEqual(interrupted["result"], {"interrupted": True})
        after = client.command("session.history", sessionID="qc")["result"]
        self.assertEqual(after["inbox"], before["inbox"])
        self.assertEqual(after["messages"], before["messages"])
        self.assertEqual(after["lastExecution"], before["lastExecution"])
        self.assertEqual(client.command("session.execution.active")["result"], ["qa", "qb"])
        self.assertFalse(any(
            row.get("sessionID") == "qc" and row.get("event") in (
                "execution.period.started", "execution.period.settled", "execution.started",
                "execution.completed", "execution.failed", "execution.interrupted",
            )
            for row in client.observed()
        ))

        self.provider.open("M2H-QUEUE-A")
        self.provider.open("M2H-QUEUE-B")
        self.wait_terminal(client, "qa", "qa1", "completed")
        self.wait_terminal(client, "qb", "qb1", "completed")
        client.command("close")
        self.assertEqual(client.wait(timeout=10), 0)

    def test_same_session_steer_joins_full_capacity_and_resets_allowance(self):
        client = JsonlProcess(
            self.provider, self.db, self.directory,
            "--max-active-sessions", "2", "--max-steps", "1", "--tool-policy", "echo-once",
        )
        for session in ("root", "other", "queued"):
            self.assertTrue(client.command("session.create", sessionID=session)["ok"])
        prompt_id = client.send("session.prompt", sessionID="root", itemID="root-item", text="M2H-ROOT-TOOL")
        prompt_reply, _ = client.reply(prompt_id)
        self.assertTrue(prompt_reply["ok"])
        self.provider.wait_request("M2H-ROOT-TOOL")
        self.assertEqual(client.command("session.prompt", sessionID="other", itemID="other-item", text="M2H-OTHER-TOOL")["ok"], True)
        self.provider.wait_request("M2H-OTHER-TOOL")
        self.assertTrue(client.command("session.prompt", sessionID="queued", itemID="q", text="M2H-QUEUE", resume=False)["ok"])
        self.assertTrue(client.command("session.enqueue", sessionID="queued", itemID="q", text="M2H-QUEUE")["ok"])
        self.assertTrue(client.command("session.enqueue", sessionID="queued", itemID="q2", text="M2H-NO-WAKE")["ok"])
        self.assertTrue(client.command("session.steer", sessionID="root", itemID="steer1", text="M2H-STEERED")["ok"])
        self.assertTrue(client.command("session.steer", sessionID="root", itemID="steer1", text="replacement ignored")["ok"])
        self.assertEqual(client.command("session.inbox.update", sessionID="root", itemID="steer1", delivery="queue")["ok"], True)
        self.assertTrue(client.command("session.inbox.update", sessionID="root", itemID="steer1", delivery="steer")["ok"])
        self.provider.open("M2H-OTHER-TOOL")
        self.wait_terminal(client, "other", "other-item", "failed")
        self.assertEqual(client.command("session.history", sessionID="root")["result"]["lastExecution"]["status"], "running")
        self.provider.open("M2H-ROOT-TOOL")
        self.provider.wait_request("M2H-ROOT-TOOL", step=2)
        second = self.provider.histories["M2H-ROOT-TOOL"][1]
        self.assertTrue(any(m.get("content") == "M2H-STEERED" for m in second if m.get("role") == "user"))
        self.assertTrue(any(m.get("role") == "tool" and m.get("content") == "JS:M2H-ROOT-TOOL" for m in second))
        second_request = [body for marker, step, body in self.provider.request_log() if marker == "M2H-ROOT-TOOL" and step == 2]
        if second_request:
            self.assertEqual(second_request[0]["tool_choice"], "none")
        self.wait_terminal(client, "root", "root-item", "completed")
        records = client.observed()
        root_events = [r for r in records if isinstance(r, dict) and r.get("sessionID") == "root" and r.get("itemID") == "root-item"]
        self.assertEqual(sum(r.get("event") == "execution.completed" for r in root_events), 1)
        self.assertEqual(sum(r.get("event") == "execution.failed" for r in root_events), 0)
        promotions = [event for event in root_events if event.get("event") == "inbox.promoted"]
        initial_root = next(event for event in promotions if event.get("itemIDs") == ["root-item"])
        self.assertEqual(initial_root["afterStep"], 0)
        steered = next(event for event in promotions if event.get("itemIDs") == ["steer1"])
        self.assertEqual(steered["afterStep"], 1)
        self.assertTrue(any(event.get("event") == "tool.completed" and event.get("step") == 1 for event in root_events))
        self.assertTrue(any(event.get("event") == "text.delta" and event.get("step") == 2 for event in root_events))
        history = client.command("session.history", sessionID="root")["result"]
        self.assertEqual(history["lastExecution"]["steps"], 2)
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertEqual(len(self.provider.histories["M2H-ROOT-TOOL"]), 2)
        interrupted = client.command("session.interrupt", sessionID="root")
        self.assertEqual(interrupted["result"], {"interrupted": False})
        self.assertTrue(client.command("session.inbox.cancel", sessionID="queued", itemID="q")["ok"])
        self.assertTrue(client.command("session.prompt", sessionID="queued", itemID="q2", text="M2H-FREED")["ok"])
        queued_history = client.command("session.history", sessionID="queued")["result"]
        self.assertEqual([item for item in queued_history["inbox"] if item["itemID"] == "q2"],
                         [{"itemID": "q2", "text": "M2H-NO-WAKE"}])
        self.assertEqual(self.provider.count("M2H-NO-WAKE"), 0)
        resume_id = client.send("session.resume", sessionID="queued")
        queued_request = self.provider.wait_request("M2H-NO-WAKE")
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "M2H-NO-WAKE"
                            for message in queued_request[2]["messages"]))
        self.provider.open("M2H-NO-WAKE")
        resume_reply, _ = client.reply(resume_id)
        resume_public = {
            "id": resume_reply.get("id"),
            "ok": resume_reply.get("ok"),
            "error": {
                "code": resume_reply.get("error", {}).get("code"),
                "message": resume_reply.get("error", {}).get("message"),
            },
            "result": resume_reply.get("result"),
        }
        self.assertEqual(resume_reply.get("id"), resume_id, resume_public)
        self.assertFalse(resume_reply.get("ok"), resume_public)
        self.assertEqual(resume_reply.get("error", {}).get("code"), "PROVIDER_PROTOCOL", resume_public)
        self.wait_terminal(client, "queued", "q2", "failed")
        queued_events = [event for event in client.observed()
                         if isinstance(event, dict) and event.get("sessionID") == "queued"
                         and event.get("itemID") == "q2"]
        self.assertEqual(sum(event.get("event") == "execution.started" for event in queued_events), 1)
        failures = [event for event in queued_events if event.get("event") == "execution.failed"]
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["code"], "PROVIDER_PROTOCOL")
        queued_history = client.command("session.history", sessionID="queued")["result"]
        self.assertEqual((queued_history["lastExecution"]["itemID"], queued_history["lastExecution"]["status"]),
                         ("q2", "failed"))
        user_contents = [message.get("content") for message in queued_history["messages"]
                         if message.get("role") == "user"]
        self.assertEqual(user_contents.count("M2H-NO-WAKE"), 1)
        self.assertNotIn("M2H-FREED", user_contents)
        self.assertEqual(self.provider.count("M2H-NO-WAKE"), 1)
        client.command("close")
        self.assertEqual(client.wait(timeout=10), 0)

    def test_parallel_http_drains_keep_per_session_ids(self):
        server = HttpProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        connection, events = server.events()
        self.assertEqual(read_sse_frame(events)["event"], "connected")
        self.addCleanup(connection.close)
        def cmd(request_id, op, **fields):
            return server.command({"id": request_id, "op": op, **fields})

        for request_id, session in ((1, "ha"), (2, "hb"), (3, "hc")):
            self.assertTrue(cmd(request_id, "session.create", sessionID=session)[1]["ok"])
        for request_id, session, marker, items in (
            (4, "ha", "M2H-HA", ("A1", "A2", "A3")),
            (7, "hb", "M2H-HB", ("B1", "B2")),
            (9, "hc", "M2H-HC", ("C1",)),
        ):
            for offset, label in enumerate(items):
                self.assertEqual(cmd(request_id + offset, "session.enqueue", sessionID=session, itemID=session + label, text=marker + " " + label)[0], 200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            drain_a = pool.submit(cmd, "shared", "session.drain", sessionID="ha", maxItems=2)
            drain_b = pool.submit(cmd, "shared", "session.drain", sessionID="hb", maxItems=1)
            self.assertEqual(drain_a.result(timeout=5), (200, {"id": "shared", "ok": True, "result": None}))
            self.assertEqual(drain_b.result(timeout=5), (200, {"id": "shared", "ok": True, "result": None}))
        self.provider.wait_request("M2H-HA", step=1)
        self.provider.wait_request("M2H-HB", step=1)
        self.assertEqual(cmd(44, "session.drain", sessionID="hc", maxItems=1),
                         (200, {"id": 44, "ok": True, "result": None}))
        status, conflict = cmd("probe", "session.drain", sessionID="hc", maxItems=1)
        self.assertEqual(status, 409)
        self.assertEqual(conflict["error"]["code"], "CONFLICT")
        self.assertEqual(cmd("rejected", "session.drain", sessionID="ha", maxItems=1)[0], 409)
        self.assertEqual(cmd(10, "session.history", sessionID="hb")[0], 200)
        self.assertEqual(cmd(11, "session.inbox.list", sessionID="hc")[1]["result"], [
            {"itemID": "hcC1", "text": "M2H-HC C1", "delivery": "queue"},
        ])
        self.assertEqual(self.provider.count("M2H-HC"), 0)
        self.provider.open("M2H-HB")
        observed = []
        self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "drain.stopped"
                               and frame.get("sessionID") == "hb" and frame.get("drainID") == "shared")
        b_events = [event for event in observed if event.get("sessionID") == "hb"]
        self.assertEqual(sum(event.get("event") == "drain.started" for event in b_events), 1)
        self.assertEqual(sum(event.get("event") == "drain.stopped" for event in b_events), 1)
        b_stop = next(event for event in b_events if event.get("event") == "drain.stopped")
        self.assertEqual(b_stop["drainID"], "shared")
        self.assertEqual(b_stop["delivered"], 1)
        self.assertEqual(b_stop["reason"], "limit")
        self.assertLess(b_events.index(next(event for event in b_events if event.get("event") == "execution.completed")), b_events.index(b_stop))
        self.provider.wait_request("M2H-HC", step=1)
        self.assertEqual(self.provider.count("M2H-HC"), 1)
        self.assertEqual(cmd(14, "session.inbox.list", sessionID="hc")[1]["result"], [])
        self.assertEqual(cmd(12, "session.inbox.list", sessionID="hb")[1]["result"], [
            {"itemID": "hbB2", "text": "M2H-HB B2", "delivery": "queue"},
        ])
        b_history = cmd(13, "session.history", sessionID="hb")[1]["result"]
        self.assertEqual(b_history["lastExecution"]["itemID"], "hbB1")
        self.assertEqual(b_history["lastExecution"]["steps"], 1)
        self.assertEqual(b_history["lastExecution"]["status"], "completed")
        self.assertEqual(self.provider.count("M2H-HB"), 1)
        self.provider.open("M2H-HA")
        a_second = self.provider.wait_request("M2H-HA", step=2)
        self.assertTrue(any(message.get("content") == "M2H-HA A2" for message in a_second[2]["messages"]))
        self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "drain.stopped"
                               and frame.get("sessionID") == "ha" and frame.get("drainID") == "shared")
        a_events = [event for event in observed if event.get("sessionID") == "ha"]
        self.assertEqual(sum(event.get("event") == "drain.started" for event in a_events), 1)
        a_stop = next(event for event in a_events if event.get("event") == "drain.stopped")
        self.assertEqual(a_stop["drainID"], "shared")
        self.assertEqual(a_stop["delivered"], 2)
        self.assertEqual(a_stop["reason"], "limit")
        self.assertLess(a_events.index(next(event for event in a_events if event.get("event") == "execution.completed" and event.get("itemID") == "haA1")), a_events.index(next(event for event in a_events if event.get("event") == "execution.started" and event.get("itemID") == "haA2")))
        self.assertEqual(sum(event.get("event") == "execution.completed" for event in a_events), 2)
        for item in ("haA1", "haA2"):
            self.assertEqual(sum(event.get("event") in ("execution.completed", "execution.failed", "execution.interrupted") and event.get("itemID") == item for event in a_events), 1)
        self.assertFalse(any(event.get("drainID") in ("probe", "rejected") for event in observed))
        a_history = cmd(15, "session.history", sessionID="ha")[1]["result"]
        self.assertEqual(a_history["lastExecution"]["itemID"], "haA2")
        self.assertEqual(a_history["lastExecution"]["steps"], 1)
        self.assertEqual(a_history["lastExecution"]["status"], "completed")
        self.assertEqual(cmd(16, "session.inbox.list", sessionID="ha")[1]["result"], [
            {"itemID": "haA3", "text": "M2H-HA A3", "delivery": "queue"},
        ])
        self.assertEqual(self.provider.count("M2H-HA"), 2)
        self.assertFalse(any("M2H-HB" in json.dumps(body) for _, _, body in self.provider.request_log() if body["messages"] and any(message.get("content") == "M2H-HA A2" for message in body["messages"])))
        self.provider.open("M2H-HC")
        self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "drain.stopped"
                               and frame.get("sessionID") == "hc" and frame.get("drainID") == 44)
        c_events = [event for event in observed if event.get("sessionID") == "hc"]
        self.assertEqual(sum(event.get("event") == "drain.started" for event in c_events), 1)
        self.assertEqual(sum(event.get("event") == "drain.stopped" for event in c_events), 1)
        c_start = next(event for event in c_events if event.get("event") == "drain.started")
        c_stop = next(event for event in c_events if event.get("event") == "drain.stopped")
        self.assertEqual(c_start["drainID"], 44)
        self.assertEqual(c_stop["delivered"], 1)
        self.assertEqual(c_stop["reason"], "limit")
        self.assertEqual(sum(event.get("event") == "execution.completed" for event in c_events), 1)
        self.assertEqual(cmd(18, "session.history", sessionID="hc")[1]["result"]["lastExecution"]["status"], "completed")
        self.assertEqual(cmd(19, "close")[0], 200)
        self.assertEqual(server.wait(timeout=10), 0)
        connection.close()

    def test_interrupt_stops_only_the_named_owned_drain(self):
        server = HttpProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        connection, events = server.events()
        self.assertEqual(read_sse_frame(events)["event"], "connected")
        self.addCleanup(connection.close)

        def cmd(request_id, op, **fields):
            return server.command({"id": request_id, "op": op, **fields})

        self.assertTrue(cmd(1, "session.create", sessionID="ia")[1]["ok"])
        self.assertTrue(cmd(2, "session.create", sessionID="ib")[1]["ok"])
        for session, marker, items, first_id in (("ia", "M2H-IA", ("A1", "A2"), 3), ("ib", "M2H-IB", ("B1", "B2"), 5)):
            for offset, label in enumerate(items):
                self.assertEqual(cmd(first_id + offset, "session.enqueue", sessionID=session, itemID=session + label, text=marker + " " + label)[0], 200)
        self.assertEqual(cmd("interrupt-A", "session.drain", sessionID="ia", maxItems=2)[0], 200)
        self.provider.wait_request("M2H-IA", step=1)
        self.assertEqual(cmd(22, "session.drain", sessionID="ib", maxItems=2)[0], 200)
        self.provider.wait_request("M2H-IB", step=1)
        self.assertEqual(cmd(23, "session.interrupt", sessionID="ia")[0], 200)
        observed = []
        self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "drain.stopped" and frame.get("sessionID") == "ia")
        a_events = [event for event in observed if event.get("sessionID") == "ia"]
        self.assertEqual(sum(event.get("event") == "drain.started" for event in a_events), 1)
        self.assertEqual(sum(event.get("event") == "drain.stopped" for event in a_events), 1)
        a_stopped = next(event for event in a_events if event.get("event") == "drain.stopped")
        self.assertEqual(a_stopped["drainID"], "interrupt-A")
        self.assertEqual(a_stopped["reason"], "interrupted")
        self.assertEqual(a_stopped["delivered"], 1)
        self.assertIsNone(a_stopped["code"])
        interrupted = next(event for event in a_events if event.get("event") == "execution.interrupted")
        self.assertEqual(interrupted["itemID"], "iaA1")
        self.assertEqual(interrupted["reason"], "user")
        self.assertLess(a_events.index(interrupted), a_events.index(a_stopped))
        a_history = cmd(24, "session.history", sessionID="ia")[1]["result"]
        self.assertEqual(a_history["lastExecution"]["status"], "interrupted")
        self.assertEqual(a_history["lastExecution"]["reason"], "user")
        self.assertEqual(cmd(25, "session.inbox.list", sessionID="ia")[1]["result"], [
            {"itemID": "iaA2", "text": "M2H-IA A2", "delivery": "queue"},
        ])
        self.assertEqual(self.provider.count("M2H-IA"), 1)
        b_before = [event for event in observed if event.get("sessionID") == "ib"]
        self.assertTrue(any(event.get("event") == "drain.started" for event in b_before))
        self.assertFalse(any(event.get("event") == "drain.stopped" for event in b_before))
        self.assertEqual(cmd(26, "session.history", sessionID="ib")[1]["result"]["lastExecution"]["status"], "running")
        self.provider.open("M2H-IB")
        second = self.provider.wait_request("M2H-IB", step=2)
        self.assertTrue(any(message.get("content") == "M2H-IB B2" for message in second[2]["messages"]))
        self.collect_sse_until(events, observed, lambda frame: frame.get("event") == "drain.stopped" and frame.get("sessionID") == "ib")
        b_events = [event for event in observed if event.get("sessionID") == "ib"]
        self.assertEqual(sum(event.get("event") == "drain.stopped" for event in b_events), 1)
        b_stopped = next(event for event in b_events if event.get("event") == "drain.stopped")
        self.assertEqual(b_stopped["drainID"], 22)
        self.assertEqual(b_stopped["reason"], "limit")
        self.assertEqual(b_stopped["delivered"], 2)
        self.assertEqual(sum(event.get("event") == "drain.started" for event in b_events), 1)
        self.assertLess(b_events.index(next(event for event in b_events if event.get("event") == "execution.completed" and event.get("itemID") == "ibB1")), b_events.index(next(event for event in b_events if event.get("event") == "execution.started" and event.get("itemID") == "ibB2")))
        self.assertLess(b_events.index(next(event for event in b_events if event.get("event") == "execution.completed" and event.get("itemID") == "ibB2")), b_events.index(b_stopped))
        self.assertEqual(sum(event.get("event") == "execution.completed" for event in b_events), 2)
        b_history = cmd(27, "session.history", sessionID="ib")[1]["result"]
        self.assertEqual(b_history["lastExecution"]["itemID"], "ibB2")
        self.assertEqual(b_history["lastExecution"]["steps"], 1)
        self.assertEqual(b_history["lastExecution"]["status"], "completed")
        self.assertEqual(self.provider.count("M2H-IB"), 2)
        self.assertEqual(cmd(28, "close")[0], 200)
        self.assertEqual(server.wait(timeout=10), 0)

    def test_echo_tool_linkage_is_session_specific(self):
        client = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        for session in ("ta", "tb"):
            self.assertTrue(client.command("session.create", sessionID=session)["ok"])
            marker = "M2H-" + session.upper() + "-TOOL"
            self.assertTrue(client.command("session.prompt", sessionID=session, itemID=session + "1", text=marker)["ok"])
        self.provider.wait_request("M2H-TA-TOOL")
        self.provider.wait_request("M2H-TB-TOOL")
        self.provider.open("M2H-TB-TOOL")
        self.provider.open("M2H-TA-TOOL")
        for session in ("ta", "tb"):
            marker = "M2H-" + session.upper() + "-TOOL"
            self.provider.wait_request(marker, step=2)
        histories = []
        for session in ("ta", "tb"):
            history, _ = self.wait_terminal(client, session, session + "1", "completed")
            histories.append(history)
        for history in histories:
            messages = history["messages"]
            assistant = next(m for m in messages if m["role"] == "assistant" and m["tool_calls"])
            tool = next(m for m in messages if m["role"] == "tool")
            self.assertEqual(assistant["tool_calls"][0]["id"], tool["tool_call_id"])
            self.assertEqual(tool["content"], "JS:" + history["messages"][0]["content"].upper())
        self.assertNotIn("M2H-TA-TOOL", json.dumps(self.provider.histories["M2H-TB-TOOL"]))
        self.assertNotIn("M2H-TB-TOOL", json.dumps(self.provider.histories["M2H-TA-TOOL"]))
        client.command("close")
        self.assertEqual(client.wait(timeout=10), 0)

    def stage_owned_drains(self, client, sessions):
        drain_ids = {}
        held_requests = {}
        held_deadlines = {}
        for session in sessions:
            marker = "M2H-" + session.upper()
            self.assertTrue(client.command("session.create", sessionID=session)["ok"])
            self.assertTrue(client.command("session.enqueue", sessionID=session, itemID=session + "1", text=marker + " ACTIVE")["ok"])
            self.assertTrue(client.command("session.enqueue", sessionID=session, itemID=session + "q", text=marker + " QUEUE")["ok"])
            drain_id = client.send("session.drain", sessionID=session, maxItems=2)
            drain_reply = client.reply(drain_id)[0]
            self.assertTrue(drain_reply["ok"])
            drain_ids[session] = drain_id
            request = self.provider.wait_request_containing(marker + " ACTIVE")
            held_requests[session] = request
            held_deadlines[session] = time.monotonic() + 14
            self.assertEqual(request[0], marker)
            self.assertEqual(request[1], 1)
            self.assertTrue(any(message.get("role") == "user" and message.get("content") == marker + " ACTIVE"
                                for message in request[2]["messages"]))
            self.assertFalse(self.provider.release[marker].is_set(),
                             "ACTIVE provider response was released before the steer")
            drain_started = self.wait_record(client, lambda record: isinstance(record, dict)
                and record.get("event") == "drain.started"
                and record.get("sessionID") == session
                and record.get("drainID") == drain_ids[session])
            records = client.observed()
            reply_position = next(i for i, record in enumerate(records) if isinstance(record, dict) and record.get("id") == drain_ids[session])
            started_position = records.index(drain_started)
            self.assertLess(reply_position, started_position)
            history = client.command("session.history", sessionID=session)["result"]
            self.assertEqual(history["lastExecution"]["itemID"], session + "1")
            self.assertEqual(history["lastExecution"]["status"], "running")
            self.assertTrue(client.command("session.steer", sessionID=session, itemID=session + "s", text=marker + " STEER")["ok"])

        for session in sessions:
            marker = "M2H-" + session.upper()
            self.assertLess(time.monotonic(), held_deadlines[session],
                            "ACTIVE provider response exceeded its 15-second hold window")
            self.assertFalse(self.provider.release[marker].is_set(),
                             "ACTIVE provider response was released before shutdown")
            self.assertEqual(self.provider.count(marker), 1)
            request = held_requests[session]
            self.assertTrue(any(message.get("role") == "user" and message.get("content") == marker + " ACTIVE"
                                for message in request[2]["messages"]))
            history = client.command("session.history", sessionID=session)["result"]
            self.assertEqual(history["lastExecution"]["itemID"], session + "1")
            self.assertEqual(history["lastExecution"]["status"], "running")
            terminals = [record for record in client.observed() if isinstance(record, dict)
                         and record.get("sessionID") == session
                         and record.get("itemID") == session + "1"
                         and record.get("event") in ("execution.completed", "execution.failed",
                                                      "execution.interrupted")]
            self.assertEqual(terminals, [])
        return drain_ids

    def shutdown_fixture(self, mode):
        client = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        self.stage_owned_drains(client, ("sa", "sb"))
        before = dict(self.provider.counts)
        started = time.monotonic()
        if mode == "close":
            reply = client.command("close")
            self.assertTrue(reply["ok"])
        elif mode == "eof":
            client.close_stdin()
        else:
            client.process.send_signal(signal.SIGTERM)
        status = client.wait(timeout=10)
        elapsed = time.monotonic() - started
        self.assertLessEqual(elapsed, 10)
        if mode == "close" or mode == "eof":
            self.assertEqual(status, 0)
        else:
            self.assertNotEqual(status, 0)
        reopened = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        for session in ("sa", "sb"):
            history = reopened.command("session.history", sessionID=session)["result"]
            self.assertEqual(history["lastExecution"]["itemID"], session + "1")
            self.assertEqual(history["lastExecution"]["status"], "interrupted")
            self.assertEqual(history["lastExecution"]["reason"], "shutdown")
            self.assertEqual(reopened.command("session.inbox.list", sessionID=session)["result"], [
                {"itemID": session + "q", "text": "M2H-" + session.upper() + " QUEUE", "delivery": "queue"},
                {"itemID": session + "s", "text": "M2H-" + session.upper() + " STEER", "delivery": "steer"},
            ])
        time.sleep(0.1)
        self.assertEqual(before, self.provider.counts)
        reopened.command("close")
        self.assertEqual(reopened.wait(timeout=10), 0)

    def test_close_stops_all_active_sessions(self):
        self.shutdown_fixture("close")

    def test_eof_stops_all_active_sessions(self):
        self.shutdown_fixture("eof")

    def test_sigterm_stops_all_active_sessions(self):
        self.shutdown_fixture("sigterm")

    def test_sigkill_reopen_marks_both_sessions_restart_without_auto_run(self):
        client = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        self.stage_owned_drains(client, ("ka", "kb"))
        before = dict(self.provider.counts)
        client.process.kill()
        self.assertEqual(client.wait(timeout=10), -signal.SIGKILL)
        reopened = JsonlProcess(self.provider, self.db, self.directory, "--max-active-sessions", "2")
        for session in ("ka", "kb"):
            history = reopened.command("session.history", sessionID=session)["result"]
            self.assertEqual(history["lastExecution"]["itemID"], session + "1")
            self.assertEqual(history["lastExecution"]["status"], "interrupted")
            self.assertEqual(history["lastExecution"]["reason"], "restart")
            inbox = reopened.command("session.inbox.list", sessionID=session)["result"]
            self.assertEqual(inbox, [
                {"itemID": session + "q", "text": "M2H-" + session.upper() + " QUEUE", "delivery": "queue"},
                {"itemID": session + "s", "text": "M2H-" + session.upper() + " STEER", "delivery": "steer"},
            ])
        time.sleep(0.1)
        self.assertEqual(before, self.provider.counts)
        reopened.command("close")
        self.assertEqual(reopened.wait(timeout=10), 0)


if __name__ == "__main__":
    unittest.main()
