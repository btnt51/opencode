"""Public contract tests for M2F automatic FIFO drain."""

import http.server
import concurrent.futures
import json
import os
import queue
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from collections import deque


BIN = os.environ.get("OPENCODE_RUST_BIN", "/home/btnt51/ai/opencode/rust/target/release/opencode-rust")
BUN = os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun")
HOST = os.environ.get("OPENCODE_BRIDGE_HOST", "/home/btnt51/ai/opencode/rust/bridge-host/main.ts")
TOKEN = "m2f-test-token-0123456789-abcdefghijklmnopqrstuvwxyz"
OMIT = object()


class Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.requests = queue.Queue()
        self.responses = queue.Queue()
        super().__init__(("127.0.0.1", 0), ProviderHandler)
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.shutdown()
        self.server_close()
        self.thread.join(timeout=2)

    def next_request(self, timeout=4):
        return self.requests.get(timeout=timeout)

    def respond(self, content="ok", status=200, hold=None):
        self.responses.put((content, status, hold))


class ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.put(json.loads(body))
        try:
            content, status, hold = self.server.responses.get(timeout=8)
        except queue.Empty:
            content, status, hold = ("ok", 200, None)
        if hold is not None:
            hold.wait(timeout=10)
        if status != 200:
            payload = b"provider failure"
            self.send_response(status)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            try:
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        data = {
            "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": "stop"}],
        }
        payload = ("data: " + json.dumps(data) + "\n\ndata: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *_):
        pass


class Agent:
    def __init__(self, db, directory, provider, extra=()):
        cmd = [BIN, "agent", "--db", db, "--directory", directory,
               "--base-url", f"http://127.0.0.1:{provider.server_port}/v1",
               "--model", "m2f-test", "--bun", BUN, "--host", HOST, *extra]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, bufsize=1)
        self.lines = queue.Queue()
        self.backlog = deque()
        self.records = []
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        ready = self._line(70)
        if ready != {"event": "ready", "protocol": "m2a/2"}:
            raise AssertionError(f"agent did not become ready: {ready!r}")
        self.counter = 0

    def _read(self):
        for line in self.proc.stdout:
            try:
                message = json.loads(line)
                self.records.append(message)
                self.lines.put(message)
            except json.JSONDecodeError:
                self.lines.put({"_invalid_json": True})

    def _line(self, timeout=4):
        if self.backlog:
            return self.backlog.popleft()
        try:
            return self.lines.get(timeout=timeout)
        except queue.Empty as exc:
            raise AssertionError("timed out waiting for public JSONL output") from exc

    def command(self, op, **fields):
        self.counter += 1
        request_id = fields.get("id", f"c{self.counter}")
        self.proc.stdin.write(json.dumps({"id": request_id, "op": op, **fields}) + "\n")
        self.proc.stdin.flush()
        while True:
            try:
                msg = self.lines.get(timeout=4)
            except queue.Empty as exc:
                raise AssertionError("timed out waiting for public JSONL output") from exc
            if msg.get("id") == request_id:
                return msg
            self.backlog.append(msg)

    def events_through_stop(self, timeout=12):
        events = []
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = self._line(max(0.01, deadline - time.monotonic()))
            if msg.get("event") in ("drain.started", "drain.stopped", "execution.started",
                                      "execution.completed", "execution.failed",
                                      "execution.interrupted", "text.delta", "tool.completed"):
                events.append(msg)
                if msg.get("event") == "drain.stopped":
                    drain_id = msg.get("drainID")
                    time.sleep(0.15)
                    matching = [record for record in self.records
                                if record.get("drainID") == drain_id
                                and record.get("event") in ("drain.started", "drain.stopped")]
                    if [record["event"] for record in matching].count("drain.started") != 1:
                        raise AssertionError("drain did not have exactly one public start event")
                    if [record["event"] for record in matching].count("drain.stopped") != 1:
                        raise AssertionError("drain did not have exactly one public stop event")
                    return events
        raise AssertionError("drain did not emit drain.stopped")

    def terminate(self, sig=signal.SIGTERM, timeout=10):
        if self.proc.poll() is None:
            self.proc.send_signal(sig)
        self.proc.wait(timeout=timeout)
        if self.proc.stdin:
            self.proc.stdin.close()
        if self.proc.stdout:
            self.proc.stdout.close()
        return self.proc.returncode


def ok(reply, expected):
    if reply.get("ok") is not True or reply.get("result") != expected:
        raise AssertionError(f"unexpected public command reply: {reply!r}")


def pending_items(agent, session):
    reply = agent.command("session.history", sessionID=session)
    if reply.get("ok") is not True:
        raise AssertionError(f"history failed: {reply!r}")
    return reply["result"]


class DrainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="m2f-")
        self.directory = os.path.join(self.tmp.name, "project")
        os.mkdir(self.directory)
        self.db = os.path.join(self.tmp.name, "state.db")
        self.provider = Provider()
        self.agent = Agent(self.db, self.directory, self.provider)

    def tearDown(self):
        if getattr(self, "agent", None) and self.agent.proc.poll() is None:
            self.agent.terminate()
        self.provider.close()
        self.tmp.cleanup()

    def create(self, session):
        ok(self.agent.command("session.create", sessionID=session), {"sessionID": session})

    def assertDrainReplyPrecedesEvents(self, request_id, session):
        reply_index = next(index for index, record in enumerate(self.agent.records)
                           if record.get("id") == request_id)
        events = [(index, record) for index, record in enumerate(self.agent.records)
                  if record.get("drainID") == request_id
                  and record.get("event") in ("drain.started", "drain.stopped")]
        self.assertEqual([record["event"] for _, record in events], ["drain.started", "drain.stopped"])
        self.assertTrue(all(record.get("sessionID") == session for _, record in events))
        self.assertLess(reply_index, min(index for index, _ in events))

    def enqueue(self, session, item, content="hello"):
        ok(self.agent.command("session.enqueue", sessionID=session, itemID=item, text=content),
           {"sessionID": session, "itemID": item})

    def drain(self, session, drain_id, max_items=OMIT):
        fields = {"sessionID": session}
        if max_items is not OMIT:
            fields["maxItems"] = max_items
        return self.agent.command("session.drain", id=drain_id, **fields)

    def test_fifo_budget_and_event_order(self):
        self.create("fifo")
        for item in ("one", "two", "three"):
            self.enqueue("fifo", item, "fifo-" + item)
            self.provider.respond("answer-" + item)
        reply = self.drain("fifo", "drain-budget", 2)
        ok(reply, None)
        events = self.agent.events_through_stop()
        self.assertDrainReplyPrecedesEvents("drain-budget", "fifo")
        self.assertEqual(events[0], {"event": "drain.started", "sessionID": "fifo", "drainID": "drain-budget"})
        stop = events[-1]
        self.assertEqual(stop, {"event": "drain.stopped", "sessionID": "fifo", "drainID": "drain-budget",
                                "reason": "limit", "delivered": 2, "code": None})
        self.assertEqual(events[-2]["event"], "execution.completed")
        execution = [e for e in events if e.get("event") == "execution.started"]
        self.assertEqual([e["itemID"] for e in execution], ["one", "two"])
        hist = pending_items(self.agent, "fifo")
        self.assertEqual([x["itemID"] for x in hist["inbox"]], ["three"])
        self.assertEqual([m["itemID"] for m in hist["messages"] if m["role"] == "user"], ["one", "two"])

    def test_empty_drain_stops_without_future_arming(self):
        self.create("empty")
        ok(self.drain("empty", "empty-drain", 32), None)
        events = self.agent.events_through_stop()
        self.assertEqual([e["event"] for e in events], ["drain.started", "drain.stopped"])
        self.assertEqual(events[-1]["reason"], "empty")
        self.assertEqual(events[-1]["delivered"], 0)
        self.enqueue("empty", "later")
        self.provider.respond("later")
        time.sleep(0.15)
        self.assertTrue(self.provider.requests.empty())
        self.assertEqual(len(pending_items(self.agent, "empty")["inbox"]), 1)

    def test_active_responsiveness_cancel_and_other_session_parking(self):
        self.create("active")
        self.create("other")
        self.enqueue("active", "held")
        self.enqueue("other", "parked-session")
        release = threading.Event()
        self.provider.respond("held-answer", hold=release)
        ok(self.drain("active", "active-drain", 4), None)
        self.provider.next_request()
        ok(self.agent.command("session.interrupt", sessionID="other"), {"interrupted": False})
        # New admissions and cancellation remain available while the provider is held.
        self.enqueue("active", "queued-during-run")
        self.enqueue("active", "cancel-me")
        ok(self.agent.command("session.inbox.cancel", sessionID="active", itemID="cancel-me"), None)
        release.set()
        events = self.agent.events_through_stop()
        self.assertEqual(events[-1]["reason"], "empty")
        self.assertEqual(events[-1]["delivered"], 2)
        self.assertEqual([e["itemID"] for e in events if e.get("event") == "execution.started"],
                         ["held", "queued-during-run"])
        self.assertNotIn("cancel-me", [item["itemID"] for item in pending_items(self.agent, "active")["inbox"]])
        self.assertEqual([x["itemID"] for x in pending_items(self.agent, "other")["inbox"]],
                         ["parked-session"])

    def test_idle_interrupt_is_noop_and_active_interrupt_stops_drain(self):
        self.create("interrupt")
        self.create("idle")
        ok(self.agent.command("session.interrupt", sessionID="idle"), {"interrupted": False})
        self.enqueue("interrupt", "first")
        self.enqueue("interrupt", "second")
        release = threading.Event()
        self.provider.respond("held", hold=release)
        ok(self.drain("interrupt", "interrupt-drain", 8), None)
        self.provider.next_request()
        ok(self.agent.command("session.interrupt", sessionID="interrupt"), {"interrupted": True})
        release.set()
        events = self.agent.events_through_stop()
        self.assertEqual(events[-1]["reason"], "interrupted")
        self.assertEqual(events[-1]["delivered"], 1)
        self.assertEqual(events[-2]["event"], "execution.interrupted")
        self.assertEqual([x["itemID"] for x in pending_items(self.agent, "interrupt")["inbox"]],
                         ["second"])

    def test_restart_does_not_resume_drain(self):
        self.create("restart")
        self.enqueue("restart", "running")
        self.enqueue("restart", "pending")
        release = threading.Event()
        self.provider.respond("held", hold=release)
        ok(self.drain("restart", "restart-drain", 8), None)
        self.provider.next_request()
        self.agent.proc.kill()
        self.agent.proc.wait(timeout=3)
        self.agent = Agent(self.db, self.directory, self.provider)
        time.sleep(0.25)
        self.assertTrue(self.provider.requests.empty())
        history = pending_items(self.agent, "restart")
        self.assertEqual([x["itemID"] for x in history["inbox"]], ["pending"])
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertEqual(history["lastExecution"]["reason"], "restart")
        release.set()

    def test_close_does_not_deliver_next_item(self):
        self.create("shutdown")
        self.enqueue("shutdown", "active")
        self.enqueue("shutdown", "pending")
        release = threading.Event()
        self.provider.respond("held", hold=release)
        ok(self.drain("shutdown", "shutdown-drain", 8), None)
        self.provider.next_request()
        close = self.agent.command("close")
        ok(close, None)
        self.agent.proc.wait(timeout=10)
        self.assertTrue(self.provider.requests.empty())
        release.set()

    def test_drain_observer_attaches_to_active_execution(self):
        self.create("busy")
        release = threading.Event()
        self.provider.respond("held", hold=release)
        self.agent.command("session.prompt", sessionID="busy", itemID="first", text="first root")
        self.provider.next_request()
        reply = self.drain("busy", "busy-drain", 1)
        ok(reply, None)
        events = self.agent.events_through_stop()
        observer = [event for event in events if event.get("drainID") == "busy-drain"]
        self.assertEqual([event["event"] for event in observer], ["drain.started", "drain.stopped"])
        self.assertEqual(observer[-1]["delivered"], 0)
        self.assertEqual(observer[-1]["reason"], "empty")
        starts = [event["itemID"] for event in events if event.get("event") == "execution.started"]
        self.assertEqual(starts, ["first"])
        release.set()
        ok(self.agent.command("session.awaitIdle", sessionID="busy"), None)
        completed = [event for event in self.agent.records
                     if event.get("event") == "execution.completed" and event.get("sessionID") == "busy"
                     and event.get("itemID") == "first"]
        self.assertEqual(len(completed), 1)
        self.assertTrue(self.provider.requests.empty())

    def test_failure_of_watched_active_period_stops_observer_at_zero(self):
        self.create("watched-failure")
        release = threading.Event()
        self.provider.respond(status=503, hold=release)
        self.agent.command("session.prompt", sessionID="watched-failure", itemID="root", text="watched root")
        self.provider.next_request()
        self.enqueue("watched-failure", "eligible", "queued while root runs")

        ok(self.drain("watched-failure", "zero-failure-drain", 2), None)
        release.set()
        events = self.agent.events_through_stop()
        observer = [event for event in events if event.get("drainID") == "zero-failure-drain"]
        self.assertEqual([event["event"] for event in observer], ["drain.started", "drain.stopped"])
        self.assertEqual(observer[-1]["reason"], "failed")
        self.assertEqual(observer[-1]["delivered"], 0)
        self.assertEqual(observer[-1]["code"], "PROVIDER_FAILED")
        self.assertTrue(any(event["event"] == "execution.failed" for event in events))
        self.assertEqual([item["itemID"] for item in pending_items(self.agent, "watched-failure")["inbox"]], ["eligible"])

    def test_resume_continues_through_queued_items_until_idle(self):
        self.create("resume-one")
        self.enqueue("resume-one", "first", "first")
        self.enqueue("resume-one", "second", "second")
        self.provider.respond("first-answer")
        self.provider.respond("second-answer")
        ok(self.agent.command("session.resume", sessionID="resume-one"), None)
        first_request = self.provider.next_request()
        second_request = self.provider.next_request()
        self.assertTrue(any(message.get("content") == "first" for message in first_request["messages"]))
        self.assertTrue(any(message.get("content") == "second" for message in second_request["messages"]))
        completed = 0
        while completed < 2:
            if self.agent._line().get("event") == "execution.completed":
                completed += 1
        history = pending_items(self.agent, "resume-one")
        self.assertEqual(history["inbox"], [])
        self.assertEqual([m["itemID"] for m in history["messages"] if m["role"] == "user"], ["first", "second"])
        self.assertTrue(self.provider.requests.empty())

    def test_duplicate_admissions_do_not_extend_drain_budget(self):
        self.create("duplicate-during-drain")
        self.agent.command("session.prompt", sessionID="duplicate-during-drain", itemID="prompt", text="original",
                          resume=False)
        self.enqueue("duplicate-during-drain", "enqueued")
        release = threading.Event()
        self.provider.respond("answer", hold=release)
        ok(self.drain("duplicate-during-drain", "duplicate-drain", 1), None)
        self.provider.next_request()
        ok(self.agent.command("session.prompt", sessionID="duplicate-during-drain", itemID="prompt",
                              text="replacement", resume=True),
           {"sessionID": "duplicate-during-drain", "itemID": "prompt"})
        ok(self.agent.command("session.enqueue", sessionID="duplicate-during-drain", itemID="enqueued",
                              text="replacement"),
           {"sessionID": "duplicate-during-drain", "itemID": "enqueued"})
        release.set()
        events = self.agent.events_through_stop()
        self.assertEqual(events[-1]["reason"], "limit")
        self.assertEqual(events[-1]["delivered"], 1)
        self.assertEqual([e["itemID"] for e in events if e.get("event") == "execution.started"], ["prompt"])
        self.assertEqual([item["itemID"] for item in pending_items(self.agent, "duplicate-during-drain")["inbox"]],
                         ["enqueued"])

    def test_eof_and_sigterm_do_not_deliver_next_item(self):
        for session, mode in (("eof-stop", "eof"), ("signal-stop", "signal")):
            self.create(session)
            self.enqueue(session, session + "-active")
            self.enqueue(session, session + "-pending")
            release = threading.Event()
            self.provider.respond("held", hold=release)
            ok(self.drain(session, session + "-drain", 8), None)
            self.provider.next_request()
            if mode == "eof":
                self.agent.proc.stdin.close()
                self.agent.proc.wait(timeout=10)
            else:
                self.agent.terminate(signal.SIGTERM)
            self.assertTrue(self.provider.requests.empty())
            release.set()
            self.agent = Agent(self.db, self.directory, self.provider)
            self.assertEqual([item["itemID"] for item in pending_items(self.agent, session)["inbox"]],
                             [session + "-pending"])


    def test_later_history_limit_preserves_pending_and_last_execution(self):
        self.create("history-limit")
        payload = "x" * 65536
        stopped = None
        batch = 0
        while stopped is None and batch < 6:
            batch += 1
            items = [f"large-{batch}-a", f"large-{batch}-b"]
            for item in items:
                self.enqueue("history-limit", item, payload)
                self.provider.respond("ok")
            ok(self.drain("history-limit", f"large-drain-{batch}", 2), None)
            stopped = self.agent.events_through_stop()[-1]
            if stopped["reason"] == "history_limit":
                break
            self.assertEqual(stopped["reason"], "limit", stopped)
            stopped = None
        self.assertIsNotNone(stopped)
        if stopped["reason"] != "history_limit":
            public_history = pending_items(self.agent, "history-limit")
            self.fail(f"expected history_limit after repeated public admissions; got {stopped!r}, visibleBytes="
                      f"{sum(len(m.get('content', '').encode()) for m in public_history['messages'])}, "
                      f"messageCount={len(public_history['messages'])}")
        self.assertEqual(stopped["code"], "LIMIT_EXCEEDED")
        self.assertGreaterEqual(stopped["delivered"], 1)
        idle = self.agent.command("session.awaitIdle", sessionID="history-limit")
        ok(idle, None)
        history = pending_items(self.agent, "history-limit")
        self.assertGreaterEqual(len(history["inbox"]), 1)
        last_execution = history["lastExecution"]
        before_messages = history["messages"]
        before_events = len([record for record in self.agent.records if "event" in record])
        before_provider_requests = self.provider.requests.qsize()
        rejection = self.drain("history-limit", "initial-cap-reject", 1)
        self.assertFalse(rejection["ok"])
        self.assertEqual(rejection["error"]["code"], "LIMIT_EXCEEDED")
        after = pending_items(self.agent, "history-limit")
        self.assertEqual(after["messages"], before_messages)
        self.assertEqual(after["inbox"], history["inbox"])
        self.assertEqual(after["lastExecution"], last_execution)
        after_events = len([record for record in self.agent.records if "event" in record])
        self.assertEqual(after_events, before_events)
        self.assertEqual(self.provider.requests.qsize(), before_provider_requests)

    def test_validation_unknown_and_execution_failure(self):
        self.create("validation")
        for value in (True, None, 1.5, 0, 33):
            reply = self.drain("validation", "bad-" + str(value), value)
            self.assertFalse(reply["ok"])
            self.assertEqual(reply["error"]["code"], "INVALID_REQUEST", (value, reply))
        reply = self.drain("missing", "unknown-drain")
        self.assertEqual(reply["error"]["code"], "NOT_FOUND")
        self.enqueue("validation", "fails")
        self.enqueue("validation", "parked")
        self.provider.respond(status=503)
        ok(self.drain("validation", "failure-drain", 10), None)
        events = self.agent.events_through_stop()
        self.assertEqual(events[-1]["reason"], "failed")
        self.assertEqual(events[-1]["delivered"], 1)
        self.assertEqual(events[-1]["code"], "PROVIDER_FAILED")
        self.assertEqual(events[-2]["event"], "execution.failed")
        history = pending_items(self.agent, "validation")
        self.assertEqual([x["itemID"] for x in history["inbox"]], ["parked"])

    def test_http_auth_and_event_forwarding(self):
        # HTTP transport is tested against its public ready record and routes.
        server = HttpAgent(self.db + ".http", self.directory, self.provider)
        try:
            connected = server.events()
            self.assertEqual(connected[0], ("connected", {"protocol": "m2b/2"}))
            self.assertEqual(server.command("session.create", sessionID="http"),
                             {"sessionID": "http"})
            server.command("session.enqueue", sessionID="http", itemID="http-item", text="hello")
            self.provider.respond("http-answer")
            self.assertEqual(server.command("session.drain", id="http-drain", sessionID="http", maxItems=1), None)
            forwarded = server.read_events_until("drain.stopped")
            self.assertEqual(forwarded[-1][1]["reason"], "limit")
            self.assertEqual(forwarded[-1][1]["drainID"], "http-drain")
        finally:
            server.close()

    def test_http_drain_correlation_budget_validation_and_observer_conflict(self):
        server = HttpAgent(self.db + ".http-contract", self.directory, self.provider)
        try:
            server.events()
            server.command("session.create", sessionID="http-drain")
            server.command("session.enqueue", sessionID="http-drain", itemID="held", text="hello")
            server.command("session.enqueue", sessionID="http-drain", itemID="pending", text="hello")
            release = threading.Event()
            self.provider.respond("answer", hold=release)
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(server.command_reply, "session.drain", id="string-drain",
                                    sessionID="http-drain", maxItems=1)
                self.provider.next_request()
                self.assertEqual(server.command("session.history", sessionID="http-drain")["inbox"][0]["itemID"],
                                 "pending")
                second = server.command_reply("session.drain", id=73, sessionID="http-drain", maxItems=1)
                self.assertFalse(second["ok"])
                self.assertEqual(second["error"]["code"], "CONFLICT")
                self.assertTrue(first.done())
                self.assertTrue(first.result()["ok"])
                release.set()
                events = server.read_events_until("drain.stopped", lambda data: data.get("sessionID") == "http-drain"
                                                  and data.get("drainID") == "string-drain")
                matching = [(name, data) for name, data in events if data.get("sessionID") == "http-drain"
                            and data.get("drainID") == "string-drain"]
                self.assertEqual([name for name, _ in matching], ["drain.started", "drain.stopped"])
                self.assertEqual(matching[-1][1]["reason"], "limit")

            server.command("session.enqueue", sessionID="http-drain", itemID="next", text="hello")
            self.provider.respond("answer")
            self.assertIsNone(server.command("session.drain", id=73, sessionID="http-drain", maxItems=1))
            events = server.read_events_until("drain.stopped", lambda data: data.get("sessionID") == "http-drain"
                                              and data.get("drainID") == 73)
            matching = [(name, data) for name, data in events
                        if data.get("sessionID") == "http-drain" and data.get("drainID") == 73]
            self.assertEqual([name for name, _ in matching], ["drain.started", "drain.stopped"])
            self.assertEqual(matching[-1][1]["reason"], "limit")

            for value in (True, None, 1.5, 0, 33):
                reply = server.command_reply("session.drain", id="invalid-" + str(value),
                                             sessionID="http-drain", maxItems=value)
                self.assertFalse(reply["ok"])
                self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")
        finally:
            server.close()


    def test_input_wake_delivers_one_queue_item_then_rechecks_cancelled_successor(self):
        session = "input-wake-fifo"
        self.create(session)
        for item in ("q1", "q2", "q3"):
            self.enqueue(session, item, "content-" + item)

        release = threading.Event()
        self.provider.respond("answer-q1", hold=release)
        ok(self.agent.command("session.wake", sessionID=session, scope="input"), None)
        first_request = self.provider.next_request()
        first_users = [message["content"] for message in first_request["messages"] if message.get("role") == "user"]
        self.assertEqual(first_users, ["content-q1"])

        first_history = pending_items(self.agent, session)
        self.assertEqual(first_history["lastExecution"]["itemID"], "q1")
        self.assertEqual(first_history["lastExecution"]["status"], "running")
        self.assertEqual([message["itemID"] for message in first_history["messages"]
                          if message["role"] == "user"], ["q1"])
        self.assertEqual([item["itemID"] for item in first_history["inbox"]], ["q2", "q3"])

        first_records = list(self.agent.records)
        q1_started = [record for record in first_records
                      if record.get("event") == "execution.started" and record.get("sessionID") == session
                      and record.get("itemID") == "q1"]
        self.assertEqual(len(q1_started), 1)
        q1_period = q1_started[0]["periodID"]

        ok(self.agent.command("session.inbox.cancel", sessionID=session, itemID="q2"), None)
        cancelled_history = pending_items(self.agent, session)
        self.assertEqual([item["itemID"] for item in cancelled_history["inbox"]], ["q3"])

        release_q3 = threading.Event()
        self.provider.respond("answer-q3", hold=release_q3)
        release.set()
        second_request = self.provider.next_request()
        second_context = [(message.get("role"), message.get("content"))
                          for message in second_request["messages"]
                          if message.get("role") in ("user", "assistant")]
        self.assertEqual(second_context, [("user", "content-q1"), ("assistant", "answer-q1"),
                                         ("user", "content-q3")])
        self.assertNotIn("content-q2", [content for _, content in second_context])

        second_history = pending_items(self.agent, session)
        self.assertEqual(second_history["lastExecution"]["itemID"], "q3")
        self.assertEqual(second_history["lastExecution"]["status"], "running")
        self.assertEqual([message["itemID"] for message in second_history["messages"]
                          if message["role"] == "user"], ["q1", "q3"])
        self.assertEqual(second_history["inbox"], [])

        second_records = list(self.agent.records)
        q1_completed = [index for index, record in enumerate(second_records)
                        if record.get("event") == "execution.completed" and record.get("sessionID") == session
                        and record.get("itemID") == "q1" and record.get("periodID") == q1_period]
        q3_started = [index for index, record in enumerate(second_records)
                      if record.get("event") == "execution.started" and record.get("sessionID") == session
                      and record.get("itemID") == "q3"]
        self.assertEqual(len(q1_completed), 1)
        self.assertEqual(len(q3_started), 1)
        self.assertLess(q1_completed[0], q3_started[0])

        release_q3.set()
        ok(self.agent.command("session.awaitIdle", sessionID=session), None)
        history = pending_items(self.agent, session)
        self.assertEqual([message["itemID"] for message in history["messages"]
                          if message["role"] == "user"], ["q1", "q3"])
        self.assertEqual(history["inbox"], [])


class HttpAgent:
    def __init__(self, db, directory, provider):
        self.proc = subprocess.Popen(
            [BIN, "serve", "--db", db, "--directory", directory,
             "--base-url", f"http://127.0.0.1:{provider.server_port}/v1", "--model", "m2f-test",
             "--bun", BUN, "--host", HOST], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, env={**os.environ, "OPENCODE_RUST_HTTP_TOKEN": TOKEN})
        ready = json.loads(self.proc.stdout.readline())
        self.base = ready["url"]

    def _request(self, path, method="GET", data=None, auth=True):
        headers = {}
        if auth:
            headers["Authorization"] = "Bearer " + TOKEN
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=None if data is None else json.dumps(data).encode(),
                                     headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, response.read()

    def command(self, op, **fields):
        request = {"id": fields.pop("id", str(uuid.uuid4())), "op": op, **fields}
        _, body = self._request("/experimental/m2/command", "POST", request)
        result = json.loads(body)
        if not result["ok"]:
            raise AssertionError(f"HTTP command failed: {result!r}")
        return result["result"]

    def command_reply(self, op, **fields):
        request = {"id": fields.pop("id", str(uuid.uuid4())), "op": op, **fields}
        try:
            _, body = self._request("/experimental/m2/command", "POST", request)
        except urllib.error.HTTPError as error:
            body = error.read()
        return json.loads(body)

    def events(self):
        req = urllib.request.Request(self.base + "/experimental/m2/events",
                                     headers={"Authorization": "Bearer " + TOKEN})
        response = urllib.request.urlopen(req, timeout=5)
        self.events_response = response
        self.event_queue = queue.Queue()
        self.event_reader = threading.Thread(target=self._read_event_stream, daemon=True)
        self.event_reader.start()
        return self._read_frames(1)

    def _read_event_stream(self):
        event = None
        data = None
        try:
            while True:
                line = self.events_response.readline().decode().rstrip("\r\n")
                if not line:
                    if event is not None:
                        self.event_queue.put((event, json.loads(data or "null")))
                        event = None
                        data = None
                    continue
                if line.startswith("event: "):
                    event = line[7:]
                if line.startswith("data: "):
                    data = line[6:]
        except (OSError, ValueError):
            return

    def _read_frames(self, count):
        frames = []
        for _ in range(count):
            try:
                frames.append(self.event_queue.get(timeout=5))
            except queue.Empty as exc:
                raise AssertionError("timed out waiting for public HTTP event") from exc
        return frames

    def read_events_until(self, final, predicate=lambda _: True):
        events = []
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            events.extend(self._read_frames(1))
            if events[-1][0] == final and predicate(events[-1][1]):
                return events
        raise AssertionError(f"HTTP event {final} not observed")

    def close(self):
        try:
            self.command("close")
        except Exception:
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=2)
        if hasattr(self, "events_response"):
            self.events_response.close()


if __name__ == "__main__":
    unittest.main()
