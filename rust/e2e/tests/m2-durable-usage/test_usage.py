"""Black-box checks for durable usage in public M2 history responses."""

import http.client
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import unittest
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


BIN = Path(os.environ["OPENCODE_RUST_BIN"])
BUN = Path(os.environ["OPENCODE_BUN"])
HOST = Path(os.environ["OPENCODE_BRIDGE_HOST"])
TOKEN = "usage_test_token_0123456789_ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def frame(payload):
    return b"data: " + json.dumps(payload, separators=(",", ":")).encode() + b"\n\n"


class Provider:
    def __init__(self, scripts):
        self.requests = queue.Queue()
        self.all_requests = []
        self.scripts = queue.Queue()
        for script in scripts:
            self.scripts.put(script)
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                owner.requests.put(payload)
                owner.all_requests.append(payload)
                script = owner.scripts.get(timeout=5)
                status = 200
                done = True
                events = script
                tail = []
                hold = None
                if isinstance(script, dict):
                    status = script.get("status", 200)
                    done = script.get("done", True)
                    events = script.get("events", [])
                    tail = script.get("tail_events", [])
                    hold = script.get("hold")
                body = b"".join(frame(event) for event in events)
                tail_body = b"".join(frame(event) for event in tail)
                if done:
                    tail_body += b"data: [DONE]\n\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body) + len(tail_body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                    self.wfile.flush()
                    if hold:
                        hold[0].set()
                        hold[1].wait(timeout=8)
                    self.wfile.write(tail_body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


def text_script(text, usage=None, usage_frames=()):
    events = [{"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]}]
    events.extend(usage_frames)
    events.append({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    if usage is not None:
        events.append({"usage": usage, "choices": []})
    return events


class PublicProcess:
    def __init__(self, root, provider, mode="agent", binary=BIN, extra=(), env=None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "state.sqlite"
        self.directory = self.root / "project"
        self.directory.mkdir(exist_ok=True)
        self.provider = provider
        self.mode = mode
        self.env = {**os.environ, **(env or {})}
        if mode == "serve":
            self.env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
            command = [str(binary), "serve", "--db", str(self.db), "--directory", str(self.directory),
                       "--base-url", provider.url, "--model", "usage-test", "--bun", str(BUN),
                       "--host", str(HOST), "--port", "0", *extra]
        else:
            command = [str(binary), "agent", "--db", str(self.db), "--directory", str(self.directory),
                       "--base-url", provider.url, "--model", "usage-test", "--bun", str(BUN),
                       "--host", str(HOST), *extra]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True, bufsize=1, env=self.env)
        self.lines = queue.Queue()
        self.pending = deque()
        self.observed = []
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self.ready = self.read(70)
        if mode == "agent":
            if self.ready.get("event") != "ready" or self.ready.get("protocol") != "m2a/2":
                raise AssertionError("Unexpected public agent readiness record")
        else:
            self.port = int(self.ready["url"].rsplit(":", 1)[1])

    def _read(self):
        for line in self.process.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def read(self, timeout=8):
        if self.pending:
            return self.pending.popleft()
        line = self.lines.get(timeout=timeout)
        if line is None:
            raise AssertionError("Public process closed stdout before a response")
        row = json.loads(line)
        self.observed.append(row)
        return row

    def command(self, value):
        self.process.stdin.write(json.dumps(value) + "\n")
        self.process.stdin.flush()
        unmatched = []
        while True:
            row = self.read()
            if row.get("id") == value.get("id"):
                self.pending.extendleft(reversed(unmatched))
                return row
            unmatched.append(row)

    def history(self, session="usage"):
        return self.command({"id": "history", "op": "session.history", "sessionID": session})["result"]

    def create(self, session="usage"):
        return self.command({"id": "create", "op": "session.create", "sessionID": session})

    def prompt(self, item, text="usage prompt", session="usage", resume=True):
        return self.command({"id": item, "op": "session.prompt", "sessionID": session,
                             "itemID": item, "text": text, "resume": resume})

    def wait_terminal(self):
        while True:
            event = self.read()
            if event.get("event") in {"execution.completed", "execution.failed", "execution.interrupted"}:
                return event

    def http(self, payload):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=8)
        conn.request("POST", "/experimental/m2/command", json.dumps(payload),
                     {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
        response = conn.getresponse()
        body = json.loads(response.read())
        conn.close()
        return response.status, body

    def close(self):
        if self.process.poll() is None:
            try:
                if self.mode == "agent":
                    self.command({"id": "close", "op": "close"})
                else:
                    self.http({"id": "close", "op": "close"})
                self.process.wait(timeout=10)
            except Exception:
                self.process.kill()
                self.process.wait(timeout=3)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream and not stream.closed:
                stream.close()


class DurableUsageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m2-usage-")
        self.root = Path(self.temp.name)
        self.provider = None
        self.child = None

    def tearDown(self):
        if self.child:
            self.child.close()
        if self.provider:
            self.provider.close()
        self.temp.cleanup()

    def start_agent(self, scripts, root=None, binary=BIN, extra=(), env=None):
        self.provider = Provider(scripts)
        self.child = PublicProcess(root or self.root, self.provider, binary=binary, extra=extra, env=env)
        return self.child

    def test_usage_mapping_raw_metadata_and_history_round_trip(self):
        usage = {
            "prompt_tokens": 10,
            "completion_tokens": 4,
            "total_tokens": 0,
            "prompt_tokens_details": {"cached_tokens": 3, "cache_write_tokens": 1},
            "completion_tokens_details": {"reasoning_tokens": 2},
            "openai": {"opaque": [1, {"tag": "retained"}]},
        }
        child = self.start_agent([text_script("answer", usage)])
        child.create()
        child.prompt("first")
        self.assertEqual(child.wait_terminal()["event"], "execution.completed")
        row = child.history()["messages"][-1]
        self.assertEqual(row["usage"], {
            "inputTokens": 10, "outputTokens": 4, "nonCachedInputTokens": 6,
            "cacheReadInputTokens": 3, "cacheWriteInputTokens": 1,
            "reasoningTokens": 2, "totalTokens": 0,
            "providerMetadata": {"openai": usage},
        })

    def test_last_valid_snapshot_replaces_and_empty_snapshot_clears(self):
        scripts = [
            [
                {"choices": [{"index": 0, "delta": {"content": "one"}, "finish_reason": None,
                              "usage": {"prompt_tokens": 88}}],
                 "usage": {"prompt_tokens": 5}},
                {"choices": [], "usage": {"prompt_tokens": 5}},
                {"choices": [], "usage": None},
                {"choices": [], "usage": "not-an-object"},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                {"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": "stop"}],
                 "usage": {"prompt_tokens": 8}},
            ],
            [
                {"choices": [{"index": 0, "delta": {"content": "two"}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                {"choices": [], "usage": {}},
            ],
        ]
        child = self.start_agent(scripts)
        child.create()
        child.prompt("one")
        child.wait_terminal()
        child.prompt("two")
        child.wait_terminal()
        messages = child.history()["messages"]
        self.assertEqual(messages[1]["usage"]["inputTokens"], 8)
        self.assertEqual(messages[3]["usage"], {"providerMetadata": {"openai": {}}})

    def test_numeric_normalization_alias_precedence_and_nested_usage(self):
        scripts = [
            [{"choices": [{"index": 0, "delta": {"content": "alias"}, "finish_reason": None}],
              "usage": {"prompt_tokens": 2, "completion_tokens": 4,
                        "prompt_tokens_details": {"cached_tokens": "invalid", "cache_write_tokens": None},
                        "prompt_cache_hit_tokens": 5, "cached_tokens": 7,
                        "completion_tokens_details": {"reasoning_tokens": 0}}},
             {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}],
            [{"choices": [{"index": 0, "delta": {"content": "nested"}, "finish_reason": None,
                           "usage": {"prompt_tokens": 1, "completion_tokens": 2,
                                     "prompt_tokens_details": {"cached_tokens": 4},
                                     "total_tokens": "bad"}}]},
             {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}],
            [{"choices": [{"index": 0, "delta": {"content": "priority"}, "finish_reason": None,
                           "usage": {"prompt_tokens": 88}}],
              "usage": {"prompt_tokens": 2, "completion_tokens": 1, "cached_tokens": 1}},
             {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}],
        ]
        child = self.start_agent(scripts)
        child.create()
        child.prompt("alias")
        child.wait_terminal()
        child.prompt("nested")
        child.wait_terminal()
        child.prompt("priority")
        child.wait_terminal()
        assistant = [message for message in child.history()["messages"] if message["role"] == "assistant"]
        self.assertEqual(assistant[0]["usage"], {
            "inputTokens": 2, "outputTokens": 4, "nonCachedInputTokens": 0,
            "cacheReadInputTokens": 5, "reasoningTokens": 0,
            "totalTokens": 6, "providerMetadata": {"openai": scripts[0][0]["usage"]},
        })
        self.assertEqual(assistant[1]["usage"], {
            "inputTokens": 1, "outputTokens": 2, "nonCachedInputTokens": 0,
            "cacheReadInputTokens": 4, "totalTokens": 3,
            "providerMetadata": {"openai": scripts[1][0]["choices"][0]["usage"]},
        })
        self.assertEqual(assistant[2]["usage"], {
            "inputTokens": 2, "outputTokens": 1, "nonCachedInputTokens": 1,
            "cacheReadInputTokens": 1, "totalTokens": 3,
            "providerMetadata": {"openai": scripts[2][0]["usage"]},
        })

    def test_absent_snapshot_omits_usage(self):
        child = self.start_agent([text_script("answer")])
        child.create()
        child.prompt("no-usage")
        self.assertEqual(child.wait_terminal()["event"], "execution.completed")
        assistant = [message for message in child.history()["messages"] if message["role"] == "assistant"]
        self.assertEqual(len(assistant), 1)
        self.assertNotIn("usage", assistant[0])

    def test_usage_is_span_local_persisted_and_excluded_from_following_request(self):
        tool = {"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "id": "call-usage", "type": "function", "function": {
                "name": "echo", "arguments": "{\"text\":\"USAGE_TOOL\"}"}}]}, "finish_reason": None}]}
        scripts = [
            [tool, {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
                    "usage": {"prompt_tokens": 7, "completion_tokens": 3}}],
            [{"choices": [{"index": 0, "delta": {"content": "done"}, "finish_reason": None}]},
             {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
              "usage": {"prompt_tokens": 11, "completion_tokens": 4}}],
        ]
        child = self.start_agent(scripts)
        child.create()
        child.prompt("tool", "Please echo USAGE_TOOL, then say done")
        self.assertEqual(child.wait_terminal()["event"], "execution.completed")
        messages = child.history()["messages"]
        assistant = [message for message in messages if message["role"] == "assistant"]
        self.assertEqual(len(assistant), 2)
        self.assertEqual(assistant[0]["usage"]["inputTokens"], 7)
        self.assertEqual(assistant[1]["usage"]["inputTokens"], 11)
        self.assertFalse(any("usage" in message for message in messages if message["role"] in {"user", "tool"}))
        tool_message = next(message for message in messages if message["role"] == "tool")
        self.assertEqual(tool_message["content"], "JS:USAGE_TOOL")
        self.assertEqual(tool_message["tool_call_id"], assistant[0]["tool_calls"][0]["id"])
        self.assertNotIn("usage", self.provider.requests.get(timeout=3)["messages"][0])
        second_request = self.provider.requests.get(timeout=3)
        self.assertFalse(any("usage" in message for message in second_request["messages"]))

        db = child.db
        child.close()
        self.child = None
        self.provider.close()
        self.provider = None
        self.provider = Provider([])
        child = PublicProcess(self.root, self.provider)
        self.child = child
        self.assertEqual([m.get("usage") for m in child.history()["messages"] if m["role"] == "assistant"],
                         [a["usage"] for a in assistant])

    def test_incomplete_retry_usage_is_attempt_local(self):
        scripts = [
            {"done": False, "events": [{"choices": [], "usage": {"prompt_tokens": 99}}]},
            text_script("retried answer", {"prompt_tokens": 3, "completion_tokens": 2}),
        ]
        child = self.start_agent(scripts, extra=("--step-accounting", "logical"))
        child.create()
        child.prompt("retry")
        self.assertEqual(child.wait_terminal()["event"], "execution.completed")
        self.assertEqual(self.provider.requests.qsize(), 2)
        assistant = [message for message in child.history()["messages"] if message["role"] == "assistant"]
        self.assertEqual(len(assistant), 1)
        self.assertEqual(assistant[0]["usage"]["inputTokens"], 3)
        self.assertEqual(assistant[0]["usage"]["outputTokens"], 2)

    def test_logical_and_physical_profiles_keep_usage_and_requests_clean(self):
        usage = {"prompt_tokens": 6, "completion_tokens": 3,
                 "prompt_tokens_details": {"prompt_cache_hit_tokens": 2}}
        self.provider = Provider([text_script("physical", usage), text_script("logical", usage),
                                  text_script("follow-up", {"prompt_tokens": 9, "completion_tokens": 2})])
        physical = PublicProcess(self.root / "physical", self.provider)
        self.child = physical
        physical.create()
        physical.prompt("physical")
        physical.wait_terminal()
        physical_history = physical.history()
        physical_usage = physical_history["messages"][-1]["usage"]
        physical.close()
        self.child = None

        logical = PublicProcess(self.root / "logical", self.provider, extra=("--step-accounting", "logical"))
        self.child = logical
        logical.create()
        logical.prompt("logical")
        logical.wait_terminal()
        logical_history = logical.history()
        logical_usage = logical_history["messages"][-1]["usage"]
        self.assertEqual(logical_usage, physical_usage)
        self.assertEqual(logical_history["messages"][-1]["content"], "logical")
        logical.prompt("logical-followup", "follow-up prompt")
        logical.wait_terminal()
        logical_requests = self.provider.all_requests[1:]
        self.assertEqual(len(logical_requests), 2)
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "logical"
                            for message in logical_requests[1]["messages"]))
        self.assertFalse(any("usage" in message for message in logical_requests[1]["messages"]))
        self.assertFalse(any("usage" in message for request in self.provider.all_requests
                             for message in request["messages"]))

    def test_cancelled_partial_span_does_not_gain_usage(self):
        started = threading.Event()
        release = threading.Event()
        script = {
            "events": [{"choices": [{"index": 0, "delta": {"content": "partial"}, "finish_reason": None}]}],
            "hold": (started, release),
            "tail_events": [{"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                             "usage": {"prompt_tokens": 99}}],
        }
        child = self.start_agent([script], extra=("--step-accounting", "physical"))
        child.create()
        child.prompt("cancel")
        self.assertTrue(started.wait(timeout=8), "local provider did not start the public request")
        reply = child.command({"id": "interrupt", "op": "session.interrupt", "sessionID": "usage",
                               "awaitSettlement": True})
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["result"], {"interrupted": True})
        def interrupted_seen():
            return any(row.get("event") == "execution.interrupted"
                       and row.get("sessionID") == "usage" and row.get("itemID") == "cancel"
                       for row in child.observed)

        try:
            while not interrupted_seen():
                child.read(timeout=8)
            child.command({"id": "idle", "op": "session.awaitIdle", "sessionID": "usage"})
        finally:
            release.set()
        correlated = [row for row in child.observed
                      if row.get("event") in {"execution.completed", "execution.failed", "execution.interrupted"}
                      and row.get("sessionID") == "usage" and row.get("itemID") == "cancel"]
        self.assertEqual(len(correlated), 1)
        self.assertEqual(correlated[0]["event"], "execution.interrupted")
        self.assertEqual(correlated[0]["sessionID"], "usage")
        self.assertEqual(correlated[0]["itemID"], "cancel")
        self.assertEqual(correlated[0]["reason"], "user")
        messages = child.history()["messages"]
        self.assertFalse(any(message["role"] == "assistant" and "usage" in message for message in messages))

    def test_failed_partial_span_does_not_gain_usage(self):
        script = [
            {"choices": [{"index": 0, "delta": {"content": "partial"}, "finish_reason": None}]},
            {"error": {"message": "synthetic failure", "code": 400}},
        ]
        child = self.start_agent([script], extra=("--step-accounting", "physical"))
        child.create()
        child.prompt("failed")
        self.assertEqual(child.wait_terminal()["event"], "execution.failed")
        messages = child.history()["messages"]
        self.assertFalse(any(message["role"] == "assistant" for message in messages))
        self.assertFalse(any("usage" in message for message in messages))

    def test_http_and_jsonl_history_expose_same_usage_contract(self):
        usage = {"prompt_tokens": 10, "completion_tokens": 4,
                 "prompt_tokens_details": {"cached_tokens": 3, "cache_write_tokens": 1},
                 "completion_tokens_details": {"reasoning_tokens": 2}}
        child = self.start_agent([text_script("answer", usage)])
        child.create()
        child.prompt("http")
        child.wait_terminal()
        expected = child.history()
        child.close()
        self.child = None

        serve_root = self.root / "http"
        serve_root.mkdir()
        child = PublicProcess(serve_root, self.provider, mode="serve", extra=("--step-accounting", "logical"))
        self.child = child
        status, response = child.http({"id": "create", "op": "session.create", "sessionID": "usage"})
        self.assertEqual(status, 200)
        # A separate public session is admitted with the same deterministic transcript.
        self.provider.scripts.put(text_script("answer", usage))
        status, response = child.http({"id": "prompt", "op": "session.prompt", "sessionID": "usage",
                                       "itemID": "http", "text": "usage prompt"})
        self.assertEqual(status, 200)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            status, response = child.http({"id": "history", "op": "session.history", "sessionID": "usage"})
            if response["result"]["lastExecution"]["status"] == "completed":
                break
            time.sleep(0.05)
        self.assertEqual(status, 200)
        http_history = response["result"]
        self.assertEqual(http_history["messages"][-1]["usage"], expected["messages"][-1]["usage"])
        self.assertEqual([m["role"] for m in http_history["messages"]], [m["role"] for m in expected["messages"]])
        child.close()
        self.child = None
        self.provider.close()
        self.provider = Provider([])
        child = PublicProcess(serve_root, self.provider, mode="serve", extra=("--step-accounting", "logical"))
        self.child = child
        status, response = child.http({"id": "history-after-reopen", "op": "session.history", "sessionID": "usage"})
        self.assertEqual(status, 200)
        self.assertEqual(response["result"]["messages"][-1]["usage"], expected["messages"][-1]["usage"])

    def test_legacy_profile_has_no_usage_field(self):
        old = Path(os.environ["OPENCODE_OLD_RUST_BIN"])
        self.start_agent([text_script("legacy")], root=self.root / "legacy", binary=old)
        child = self.child
        child.create()
        child.prompt("legacy")
        self.assertEqual(child.wait_terminal()["event"], "execution.completed")
        legacy_history = child.history()
        child.close()
        self.child = None

        self.provider.close()
        self.provider = Provider([])
        candidate = PublicProcess(self.root / "legacy", self.provider)
        self.child = candidate
        self.assertEqual(candidate.history(), legacy_history)
        self.assertTrue(all("usage" not in message for message in legacy_history["messages"]))


if __name__ == "__main__":
    unittest.main()
