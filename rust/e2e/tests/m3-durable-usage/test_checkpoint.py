"""Public crash/reopen checks for durable assistant usage and physical attempts."""

import json
import os
import queue
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from test_m3d_recovery import JsonlAgent, Provider


BIN = os.environ.get("OPENCODE_RUST_BIN")
BUN = os.environ.get("OPENCODE_BUN")
BRIDGE = os.environ.get("OPENCODE_BRIDGE_HOST")
TOKEN = "m3-durable-usage-test-token-12345678901234567890"


def assistant_receipts(history):
    return [message for message in history["messages"] if message.get("role") == "assistant"]


def usage_vector(message):
    usage = message["usage"]
    return [usage["inputTokens"], usage["outputTokens"], usage["cacheReadInputTokens"],
            usage["reasoningTokens"], usage["totalTokens"], usage["nonCachedInputTokens"]]


def assert_usage(test, messages):
    test.assertEqual(2, len(messages))
    test.assertEqual([15, 6, 3, 2, 21, 12], usage_vector(messages[0]))
    test.assertEqual([20, 8, 4, 3, 28, 16], usage_vector(messages[1]))
    test.assertNotEqual(messages[0]["id"], messages[1]["id"])


def http_success(content, prompt_tokens, completion_tokens, cached_tokens, reasoning_tokens, total_tokens):
    payload = {
        "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": "stop"}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "prompt_tokens_details": {"cached_tokens": cached_tokens},
            "completion_tokens_details": {"reasoning_tokens": reasoning_tokens},
        },
    }
    return (200, {"Content-Type": "text/event-stream"},
            f"data: {json.dumps(payload)}\n\ndata: [DONE]\n\n".encode())


def descendants(pid):
    result = []
    pending = [pid]
    while pending:
        parent = pending.pop()
        observed = subprocess.run(["ps", "-o", "pid=", "--ppid", str(parent)],
                                  capture_output=True, text=True)
        if observed.returncode not in (0, 1):
            raise AssertionError("could not observe owned server child processes")
        children = observed.stdout.split()
        result.extend(int(child) for child in children)
        pending.extend(int(child) for child in children)
    return result


def wait_descendants_stopped(pids, timeout=5):
    if not pids:
        return
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        observed = subprocess.run(["ps", "-o", "pid=,stat=", "-p", ",".join(map(str, pids))],
                                  capture_output=True, text=True)
        if observed.returncode == 1:
            return
        if observed.returncode != 0:
            raise AssertionError("could not observe exited server child processes")
        running = observed.stdout.splitlines()
        if all(line.split()[-1].startswith("Z") for line in running):
            return
        time.sleep(0.02)
    raise AssertionError("owned server child processes did not exit after restart")


class WebSocketProvider:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-durable-ws-provider-")
        self.log = Path(self.temp.name) / "wire.jsonl"
        self.log.touch()
        env = os.environ.copy()
        env["OPENCODE_USAGE_WS_LOG"] = str(self.log)
        fixture = Path(__file__).parent / "fixtures" / "provider.ts"
        self.process = subprocess.Popen([BUN, "run", str(fixture)], stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, env=env)
        try:
            self.url = json.loads(self.process.stdout.readline())["url"] + "/v1/responses"
        except BaseException:
            self.close()
            raise

    def rows(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def wait_for(self, predicate, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rows = self.rows()
            if predicate(rows):
                return rows
            time.sleep(0.02)
        raise AssertionError("timed out waiting for a public local provider observation")

    def close(self):
        try:
            if getattr(self, "process", None) and self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
        finally:
            try:
                if getattr(self, "process", None) and self.process.stdout:
                    self.process.stdout.close()
            finally:
                self.temp.cleanup()


class WebSocketServe:
    def __init__(self, root, endpoint, db):
        root = Path(root)
        project = root / "project"
        home = root / "home"
        home.mkdir(exist_ok=True)
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home),
               "OPENCODE_RUST_HTTP_TOKEN": TOKEN, "OPENCODE_BUN": BUN,
               "OPENCODE_BRIDGE_HOST": BRIDGE}
        command = [BIN, "serve", "--db", str(db), "--directory", str(project),
                   "--base-url", endpoint, "--model", "fixture", "--model-transport", "openai-responses-ws",
                   "--step-accounting", "logical", "--restart-recovery", "managed", "--max-steps", "1",
                   "--tool-policy", "none", "--bun", BUN, "--host", BRIDGE, "--port", "0"]
        self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=True, env=env, start_new_session=True)
        try:
            self.base = json.loads(self.process.stdout.readline())["url"]
        except BaseException:
            self.kill()
            raise

    def call(self, operation, **fields):
        body = json.dumps({"id": operation, "op": operation, **fields}).encode()
        request = Request(self.base + "/experimental/m2/command", body,
                          {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read())
        if not result.get("ok"):
            raise AssertionError(f"public command {operation} failed")
        return result.get("result")

    def create(self, session):
        self.call("session.create", sessionID=session)

    def prompt(self, session, item, text):
        self.call("session.prompt", sessionID=session, itemID=item, text=text)

    def idle(self, session):
        self.call("session.awaitIdle", sessionID=session)

    def history(self, session):
        return self.call("session.history", sessionID=session)

    def kill(self):
        try:
            if self.process.poll() is None:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait(timeout=10)
        finally:
            if self.process.stdout:
                self.process.stdout.close()

    def close(self):
        try:
            if self.process.poll() is None:
                try:
                    self.call("close")
                except Exception:
                    self.process.terminate()
                try:
                    self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=10)
        finally:
            if self.process.stdout:
                self.process.stdout.close()


class DurableUsageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (BIN and BUN and BRIDGE):
            raise RuntimeError("coordinator must supply OPENCODE_RUST_BIN, OPENCODE_BUN and OPENCODE_BRIDGE_HOST")

    def test_http_retry_restart_preserves_usage_and_attempts(self):
        provider = Provider([
            http_success("First answer", 15, 6, 3, 2, 21),
            (503, {"Content-Type": "application/json", "Retry-After-Ms": "15000"},
             b'{"error":{"message":"busy"}}'),
            http_success("Recovered answer", 20, 8, 4, 3, 28),
        ]).start()
        first = second = third = None
        temp = tempfile.TemporaryDirectory(prefix="m3-durable-http-")
        db = Path(temp.name) / "state.sqlite"
        session = "durable-http"
        try:
            first = JsonlAgent(Path.cwd(), provider, db=db, accounting="logical", recovery="managed")
            first.command("create", "session.create", sessionID=session)
            first.command("prompt-1", "session.prompt", sessionID=session, itemID="first", text="First prompt")
            provider.wait_request()
            first.event("execution.completed", session)
            first.event("execution.period.settled", session)
            initial = first.command("history-1", "session.history", sessionID=session)["result"]
            initial_receipts = assistant_receipts(initial)
            self.assertEqual(1, len(initial_receipts))
            self.assertEqual([15, 6, 3, 2, 21, 12], usage_vector(initial_receipts[0]))
            first_identity = initial_receipts[0]["id"]

            first.command("prompt-2", "session.prompt", sessionID=session, itemID="second", text="Second prompt")
            provider.wait_request()
            scheduled = first.event("retry.scheduled", session)
            self.assertGreaterEqual(scheduled["delay"], 15000)
            server_children = descendants(first.proc.pid)
            first.kill()
            wait_descendants_stopped(server_children)
            first.proc.stdin.close()
            first.proc.stdout.close()
            first = None

            second = JsonlAgent(Path.cwd(), provider, db=db, accounting="logical", recovery="managed")
            reopened_history = second.command("history-waiting", "session.history", sessionID=session)["result"]
            waiting_receipts = assistant_receipts(reopened_history)
            self.assertEqual(1, len(waiting_receipts))
            self.assertEqual(first_identity, waiting_receipts[0]["id"])
            deadline_ms = scheduled["at"]
            remaining = deadline_ms / 1000 - time.time()
            self.assertGreater(remaining, 0.5, "managed reopen should be responsive before the saved deadline")
            with self.assertRaises(queue.Empty):
                provider.arrived.get(timeout=remaining - 0.25)
            provider.wait_request(timeout=20)
            self.assertGreaterEqual(provider.request_times[2], deadline_ms)
            second.event("execution.completed", session)
            second.event("execution.period.settled", session)
            history = second.command("history-2", "session.history", sessionID=session)["result"]
            receipts = assistant_receipts(history)
            assert_usage(self, receipts)
            self.assertEqual(first_identity, receipts[0]["id"])
            self.assertEqual("First answer", receipts[0]["content"])
            self.assertEqual("Recovered answer", receipts[1]["content"])
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(2, history["lastExecution"]["physicalAttempts"])
            self.assertEqual([], [event for event in second.events if event.get("event") == "retry.scheduled"])
            before = [(item["id"], item["usage"]) for item in receipts]
            self.assertEqual(before, [(item["id"], item["usage"]) for item in
                                      assistant_receipts(second.command("history-repeat", "session.history", sessionID=session)["result"])])
            second.close()
            for pipe in (second.proc.stdin, second.proc.stdout):
                if pipe and not pipe.closed:
                    pipe.close()
            second = None
            requests = len(provider.requests)
            third = JsonlAgent(Path.cwd(), provider, db=db, accounting="logical", recovery="managed")
            third.command("idle-reopen", "session.awaitIdle", sessionID=session)
            reopened = third.command("history-reopen", "session.history", sessionID=session)["result"]
            self.assertEqual(before, [(item["id"], item["usage"]) for item in assistant_receipts(reopened)])
            self.assertEqual(requests, len(provider.requests))
        finally:
            try:
                for agent in (first, second, third):
                    if agent:
                        try:
                            agent.close()
                        finally:
                            for pipe in (agent.proc.stdin, agent.proc.stdout):
                                if pipe and not pipe.closed:
                                    pipe.close()
            finally:
                try:
                    provider.close()
                finally:
                    temp.cleanup()

    def test_ws_restart_preserves_usage_and_attempts(self):
        provider = WebSocketProvider()
        first = second = third = None
        temp = tempfile.TemporaryDirectory(prefix="m3-durable-ws-")
        root = Path(temp.name)
        (root / "project").mkdir()
        db = root / "profile" / "state.sqlite"
        db.parent.mkdir()
        session = "durable-ws"
        try:
            first = WebSocketServe(root, provider.url, db)
            first.create(session)
            first.prompt(session, "first", "First prompt")
            first.idle(session)
            initial = first.history(session)
            initial_receipts = assistant_receipts(initial)
            self.assertEqual(1, len(initial_receipts))
            self.assertEqual([15, 6, 3, 2, 21, 12], usage_vector(initial_receipts[0]))
            first_identity = initial_receipts[0]["id"]

            first.prompt(session, "second", "Second prompt")
            held_rows = provider.wait_for(lambda rows: any(row.get("kind") == "held" for row in rows))
            self.assertTrue(any(row.get("kind") == "frame" and
                                row.get("frame", {}).get("type") == "response.output_text.delta" and
                                row.get("frame", {}).get("delta") == "uncommitted" for row in held_rows))
            server_children = descendants(first.process.pid)
            first.kill()
            wait_descendants_stopped(server_children)
            first = None
            provider.wait_for(lambda rows: any(row.get("kind") == "close" for row in rows))

            second = WebSocketServe(root, provider.url, db)
            provider.wait_for(lambda rows: len([row for row in rows if row.get("kind") == "request"]) == 3)
            second.idle(session)
            history = second.history(session)
            receipts = assistant_receipts(history)
            assert_usage(self, receipts)
            interrupted_frames = [row["frame"] for row in provider.rows()
                                  if row.get("kind") == "frame" and
                                  row.get("frame", {}).get("response", {}).get("id") == "resp_interrupted"]
            self.assertFalse(any(frame.get("type") == "response.completed" for frame in interrupted_frames))
            self.assertEqual(first_identity, receipts[0]["id"])
            self.assertEqual("First answer", receipts[0]["content"])
            self.assertEqual("Recovered answer", receipts[1]["content"])
            self.assertNotIn("uncommitted", json.dumps(receipts))
            self.assertEqual(1, history["lastExecution"]["steps"])
            self.assertEqual(2, history["lastExecution"]["physicalAttempts"])
            before = [(item["id"], item["usage"]) for item in receipts]
            self.assertEqual(before, [(item["id"], item["usage"]) for item in
                                      assistant_receipts(second.history(session))])
            second.close()
            second = None

            request_count = len([row for row in provider.rows() if row.get("kind") == "request"])
            third = WebSocketServe(root, provider.url, db)
            third.idle(session)
            reopened = third.history(session)
            self.assertEqual(before, [(item["id"], item["usage"]) for item in assistant_receipts(reopened)])
            self.assertEqual(request_count, len([row for row in provider.rows() if row.get("kind") == "request"]))
        finally:
            try:
                for server in (first, second, third):
                    if server:
                        server.close()
            finally:
                try:
                    provider.close()
                finally:
                    temp.cleanup()


if __name__ == "__main__":
    unittest.main()
