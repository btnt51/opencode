"""Black-box tests for the public M2E durable inbox contract."""

import http.client
import json
import os
import queue
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


BIN = os.environ["OPENCODE_RUST_BIN"]
BUN = os.environ["OPENCODE_BUN"]
HOST = os.environ["OPENCODE_BRIDGE_HOST"]
TOKEN = "m2e-test-token-01234567890123456789012345"


class ProviderHandler(BaseHTTPRequestHandler):
    requests = queue.Queue()
    gate = None
    response = "done"
    failure = False

    def log_message(self, *_args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).requests.put(body)
        gate = type(self).gate
        if gate is not None:
            gate.wait(5)
        if type(self).failure:
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"provider error")
            return
        payload = b"data: " + json.dumps({"choices": [{"index": 0, "delta": {"content": type(self).response}, "finish_reason": "stop"}]}).encode() + b"\n\ndata: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except OSError:
            pass


class Provider(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class Jsonl:
    def __init__(self, case):
        self.case = case
        self.tmp = tempfile.TemporaryDirectory()
        self.directory = Path(self.tmp.name) / "project"
        self.directory.mkdir()
        self.db = Path(self.tmp.name) / "state.db"
        self.provider = Provider(("127.0.0.1", 0), ProviderHandler)
        self.thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.thread.start()
        ProviderHandler.requests = queue.Queue()
        ProviderHandler.gate = None
        ProviderHandler.failure = False
        self.start()

    def start(self):
        self.proc = subprocess.Popen(
            [BIN, "agent", "--db", str(self.db), "--directory", str(self.directory),
             "--base-url", f"http://127.0.0.1:{self.provider.server_port}",
             "--model", "m2e-test", "--bun", BUN, "--host", HOST],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            bufsize=1, env=os.environ.copy())
        self.lines = queue.Queue()
        self.pending = deque()
        def read():
            for line in self.proc.stdout:
                self.lines.put(line)
        threading.Thread(target=read, daemon=True).start()
        ready = self.lines.get(timeout=70)
        self.case.assertEqual(json.loads(ready), {"event": "ready", "protocol": "m2a/2"})

    def call(self, op, **fields):
        request = {"id": f"r{time.monotonic_ns()}", "op": op, **fields}
        self.proc.stdin.write(json.dumps(request) + "\n")
        self.proc.stdin.flush()
        records = []
        while True:
            reply = json.loads(self.lines.get(timeout=10))
            if reply.get("id") == request["id"]:
                self.pending.extend(records)
                return reply
            records.append(reply)

    def await_idle(self, sid):
        return self.call("session.awaitIdle", sessionID=sid)

    def close(self):
        if getattr(self, "proc", None) is not None and self.proc.poll() is None:
            self.call("close")
            self.proc.wait(timeout=10)
        if getattr(self, "provider", None) is not None:
            self.provider.shutdown()
            self.provider.server_close()
        if getattr(self, "tmp", None) is not None:
            self.tmp.cleanup()

    def stop_process(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)


class M2EInbox(unittest.TestCase):
    maxDiff = 200
    def setUp(self):
        self.agent = Jsonl(self)

    def tearDown(self):
        self.agent.close()
        if getattr(self, "http_server", None) is not None:
            self.http_server.terminate()
            self.http_server.wait(timeout=10)

    def ok(self, reply):
        self.assertTrue(reply["ok"], reply)
        return reply["result"]

    def error(self, reply, code):
        self.assertFalse(reply["ok"], reply)
        self.assertEqual(reply["error"]["code"], code)

    def create(self, sid):
        self.ok(self.agent.call("session.create", sessionID=sid))

    def history(self, sid):
        return self.ok(self.agent.call("session.history", sessionID=sid))

    def enqueue(self, sid, iid, text):
        return self.agent.call("session.enqueue", sessionID=sid, itemID=iid, text=text)

    def test_enqueue_validation_identity_and_tombstones(self):
        self.create("a")
        self.create("b")
        for text in ("", 4, None):
            self.error(self.enqueue("a", "bad" + str(type(text)), text), "INVALID_REQUEST")
        self.error(self.agent.call("session.enqueue", sessionID="a", itemID="resume", text="x", resume=True), "INVALID_REQUEST")
        self.error(self.enqueue("missing", "x", "x"), "NOT_FOUND")
        self.ok(self.enqueue("a", "same", "first"))
        self.ok(self.enqueue("a", "same", "replacement"))
        self.assertEqual(self.history("a")["inbox"], [{"itemID": "same", "text": "first"}])
        self.error(self.enqueue("b", "same", "other"), "CONFLICT")
        self.ok(self.agent.call("session.inbox.cancel", sessionID="a", itemID="same"))
        self.ok(self.agent.call("session.inbox.cancel", sessionID="a", itemID="same"))
        self.assertEqual(self.history("a")["inbox"], [])
        self.ok(self.enqueue("a", "same", "must not reactivate"))
        self.assertEqual(self.history("a")["inbox"], [])
        self.error(self.agent.call("session.inbox.cancel", sessionID="missing", itemID="same"), "NOT_FOUND")
        self.error(self.agent.call("session.inbox.cancel", sessionID="b", itemID="same"), "CONFLICT")
        self.error(self.agent.call("session.inbox.cancel", sessionID="a", itemID="unknown"), "NOT_FOUND")

    def test_pending_item_count_capacity_and_cancel_release(self):
        self.create("a")
        for i in range(32):
            self.ok(self.enqueue("a", f"i{i}", "x"))
        before = self.history("a")
        self.error(self.enqueue("a", "overflow", "x"), "LIMIT_EXCEEDED")
        self.assertTrue(self.history("a") == before, "rejected admission must leave public history unchanged")
        self.ok(self.agent.call("session.inbox.cancel", sessionID="a", itemID="i0"))
        self.ok(self.enqueue("a", "replacement", "x"))
        self.assertEqual(len(self.history("a")["inbox"]), 32)

    def test_delivery_frees_one_slot_at_pending_item_limit(self):
        self.create("a")
        for i in range(32):
            self.ok(self.enqueue("a", f"i{i}", "x"))
        self.ok(self.agent.call("session.drain", sessionID="a", maxItems=1))
        self.agent.await_idle("a")
        self.wait_execution("a", "i0")
        self.assertEqual(len(self.history("a")["inbox"]), 31)
        self.ok(self.enqueue("a", "replacement", "x"))
        self.assertEqual([item["itemID"] for item in self.history("a")["inbox"]],
                         [*(f"i{i}" for i in range(1, 32)), "replacement"])

    def test_utf8_pending_byte_capacity_and_rejection_is_atomic(self):
        self.create("a")
        for i in range(4):
            self.ok(self.enqueue("a", f"full{i}", "é" * 32768))
        before = self.history("a")
        self.error(self.enqueue("a", "too-many", "x"), "LIMIT_EXCEEDED")
        self.assertTrue(self.history("a") == before, "rejected resume must leave public history unchanged")
        self.ok(self.agent.call("session.inbox.cancel", sessionID="a", itemID="full0"))
        self.ok(self.enqueue("a", "small", "x"))
        self.assertEqual([item["itemID"] for item in self.history("a")["inbox"]], ["full1", "full2", "full3", "small"])
        self.error(self.enqueue("a", "too-long", "é" * 32769), "LIMIT_EXCEEDED")

    def test_prompt_and_enqueue_share_item_identity(self):
        self.create("a")
        self.ok(self.agent.call("session.prompt", sessionID="a", itemID="prompt", text="original", resume=False))
        self.ok(self.enqueue("a", "queue", "next"))
        self.ok(self.agent.call("session.prompt", sessionID="a", itemID="prompt", text="ignored", resume=True))
        self.ok(self.enqueue("a", "prompt", "same-session retry"))
        self.assertEqual([x["itemID"] for x in self.history("a")["inbox"]], ["prompt", "queue"])

    def test_fifo_explicit_one_at_a_time_and_restart(self):
        self.create("a")
        self.ok(self.enqueue("a", "one", "first"))
        self.ok(self.enqueue("a", "two", "second"))
        self.restart()
        self.assertEqual([x["itemID"] for x in self.history("a")["inbox"]], ["one", "two"])
        self.ok(self.agent.call("session.drain", sessionID="a", maxItems=1))
        self.agent.await_idle("a")
        self.wait_execution("a", "one")
        h = self.history("a")
        self.assertEqual([x["itemID"] for x in h["inbox"]], ["two"])
        self.assertEqual(h["messages"][0]["itemID"], "one")
        self.ok(self.agent.call("session.drain", sessionID="a", maxItems=1))
        self.agent.await_idle("a")
        self.wait_execution("a", "two")
        self.assertEqual(self.history("a")["inbox"], [])

    def test_cancelled_item_retry_stays_inert_after_restart(self):
        self.create("a")
        self.ok(self.enqueue("a", "cancelled", "first payload"))
        self.ok(self.agent.call("session.inbox.cancel", sessionID="a", itemID="cancelled"))
        self.ok(self.agent.call("session.inbox.cancel", sessionID="a", itemID="cancelled"))
        self.restart()
        self.ok(self.enqueue("a", "cancelled", "replacement payload"))
        self.assertEqual(self.history("a")["inbox"], [])

    def test_delivered_item_retries_ignore_replacement_payload_and_stay_inert(self):
        self.create("a")
        self.ok(self.agent.call("session.prompt", sessionID="a", itemID="delivered", text="original"))
        self.wait_execution("a", "delivered")
        before = self.history("a")
        self.assertEqual(ProviderHandler.requests.get_nowait()["messages"][-1]["content"], "original")
        self.ok(self.agent.call("session.enqueue", sessionID="a", itemID="delivered"))
        self.ok(self.agent.call("session.prompt", sessionID="a", itemID="delivered", text="", resume="invalid"))
        self.assertTrue(self.history("a") == before, "delivered ID retries must not change public history")
        with self.assertRaises(queue.Empty):
            ProviderHandler.requests.get_nowait()

    def test_interrupt_leaves_later_pending_item_queued(self):
        self.create("a")
        gate = threading.Event()
        ProviderHandler.gate = gate
        self.ok(self.agent.call("session.prompt", sessionID="a", itemID="active", text="go"))
        ProviderHandler.requests.get(timeout=10)
        self.ok(self.enqueue("a", "later", "stay queued"))
        self.ok(self.agent.call("session.interrupt", sessionID="a"))
        gate.set()
        self.agent.await_idle("a")
        history = self.history("a")
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertEqual([item["itemID"] for item in history["inbox"]], ["later"])
        self.assertEqual([message["itemID"] for message in history["messages"]], ["active"])
        ProviderHandler.gate = None

    def test_execution_failure_leaves_later_items_pending(self):
        self.create("a")
        self.ok(self.enqueue("a", "one", "first"))
        self.ok(self.enqueue("a", "two", "second"))
        ProviderHandler.failure = True
        failed = self.agent.call("session.resume", sessionID="a")
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "PROVIDER_FAILED")
        self.wait_execution("a", "one")
        h = self.history("a")
        self.assertEqual(h["lastExecution"]["status"], "failed")
        self.assertEqual([x["itemID"] for x in h["inbox"]], ["two"])
        ProviderHandler.failure = False

    def test_cancel_and_history_remain_responsive_during_execution(self):
        self.create("a")
        gate = threading.Event()
        ProviderHandler.gate = gate
        self.ok(self.agent.call("session.prompt", sessionID="a", itemID="active", text="go"))
        ProviderHandler.requests.get(timeout=10)
        self.ok(self.enqueue("a", "pending", "later"))
        self.assertEqual([x["itemID"] for x in self.history("a")["inbox"]], ["pending"])
        self.error(self.agent.call("session.inbox.cancel", sessionID="a", itemID="active"), "CONFLICT")
        self.ok(self.agent.call("session.inbox.cancel", sessionID="a", itemID="pending"))
        self.assertEqual(self.history("a")["inbox"], [])
        gate.set()
        self.wait_execution("a", "active")
        ProviderHandler.gate = None

    def test_idle_resume_history_capacity_preflight(self):
        self.create("a")
        # Each prompt is admitted without execution; total serialized user history exceeds 512KiB.
        body = "z" * 65536
        for i in range(7):
            self.ok(self.enqueue("a", f"p{i}", body))
            self.ok(self.agent.call("session.drain", sessionID="a", maxItems=1))
            self.agent.await_idle("a")
            self.wait_execution("a", f"p{i}")
        self.ok(self.enqueue("a", "p7", body))
        before = self.history("a")
        self.agent.await_idle("a")
        self.error(self.agent.call("session.resume", sessionID="a"), "LIMIT_EXCEEDED")
        self.assertEqual(self.history("a"), before)

    def test_http_enqueue_cancel_forwarding(self):
        self.agent.stop_process()
        self.http_server = subprocess.Popen(
            [BIN, "serve", "--db", str(self.agent.db), "--directory", str(self.agent.directory),
             "--base-url", f"http://127.0.0.1:{self.agent.provider.server_port}", "--model", "m2e-test",
             "--bun", BUN, "--host", HOST],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env={**os.environ, "OPENCODE_RUST_HTTP_TOKEN": TOKEN})
        readiness = self.http_server.stdout.readline()
        self.assertTrue(readiness, f"HTTP service exited before readiness (exit={self.http_server.poll()})")
        ready = json.loads(readiness)
        port = int(ready["url"].rsplit(":", 1)[1])
        def post(command):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/experimental/m2/command", json.dumps(command),
                         {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
            response = conn.getresponse()
            data = json.loads(response.read())
            conn.close()
            return response.status, data
        self.assertEqual(post({"id": "c", "op": "session.create", "sessionID": "http"})[0], 200)
        status, data = post({"id": "e", "op": "session.enqueue", "sessionID": "http", "itemID": "queued", "text": "later"})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(post({"id": "x", "op": "session.inbox.cancel", "sessionID": "http", "itemID": "queued"})[0], 200)
        self.assertEqual(post({"id": "h", "op": "session.history", "sessionID": "http"})[1]["result"]["inbox"], [])
        post({"id": "close", "op": "close"})
        self.http_server.wait(timeout=10)
        self.http_server = None

    def restart(self):
        self.agent.proc.stdin.close()
        self.agent.proc.wait(timeout=10)
        self.agent.start()

    def wait_execution(self, sid, iid):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            h = self.history(sid)
            if h["lastExecution"] and h["lastExecution"]["itemID"] == iid and h["lastExecution"]["status"] != "running":
                return h
            time.sleep(0.02)
        self.fail(f"execution for {iid} did not reach a terminal public history status")


if __name__ == "__main__":
    unittest.main()
