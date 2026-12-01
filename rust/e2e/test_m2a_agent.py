"""Public black-box coverage for the experimental M2A agent CLI."""

import json
import os
import queue
import socket
import signal
import sqlite3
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


class Provider:
    """Small deterministic OpenAI-compatible streaming endpoint."""

    def __init__(self, responses=None, status=200, delay=0, redirect_to=None, hold_after_response=0):
        self.requests = []
        self.responses = list(responses or [])
        self.status = status
        self.delay = delay
        self.redirect_to = redirect_to
        self.hold_after_response = hold_after_response
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                owner.requests.append((self.path, self.headers.get("Authorization"), json.loads(body)))
                if owner.redirect_to:
                    self.send_response(302)
                    self.send_header("Location", owner.redirect_to)
                    self.end_headers()
                    return
                if owner.delay:
                    time.sleep(owner.delay)
                if owner.status != 200:
                    self.send_response(owner.status)
                    self.end_headers()
                    self.wfile.write(b"synthetic private provider body")
                    return
                chunks = owner.responses.pop(0) if owner.responses else [
                    b'data: {"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}\n\n',
                    b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n',
                    b"data: [DONE]\n\n",
                ]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for chunk in chunks:
                    try:
                        self.wfile.write(chunk)
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError):
                        return
                if owner.hold_after_response:
                    time.sleep(owner.hold_after_response)

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class Agent:
    def __init__(self, root, provider, extra=(), env=None, timeout_ms=5000):
        self.root = Path(root)
        self.db = self.root / "agent.sqlite"
        self.directory = self.root / "project"
        self.directory.mkdir(exist_ok=True)
        self.provider = provider
        self.proc = subprocess.Popen(
            [str(BIN), "agent", "--db", str(self.db), "--directory", str(self.directory),
             "--base-url", provider.url, "--model", "test-model", "--bun", str(BUN),
             "--host", str(HOST), "--timeout-ms", str(timeout_ms), *extra],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1, env={**os.environ, **(env or {})},
        )
        self.lines = queue.Queue()
        self.pending = deque()
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()

    def _read_stdout(self):
        for line in self.proc.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def read(self, timeout=8):
        if self.pending:
            return self.pending.popleft()
        return self._read_wire(timeout)

    def _read_wire(self, timeout=8):
        try:
            line = self.lines.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError("Timed out waiting for public JSONL response")
        if line is None:
            raise AssertionError("Agent closed stdout before a public response")
        return json.loads(line)

    def send(self, value):
        self.proc.stdin.write(json.dumps(value, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def request(self, value):
        self.send(value)
        records = []
        while True:
            row = self._read_wire()
            if row.get("id") == value.get("id"):
                self.pending.extend(records)
                return row
            records.append(row)

    def event(self, name, match=None, timeout=8):
        records = []
        while True:
            row = self.read(timeout)
            if row.get("event") == name and (match is None or match(row)):
                self.pending.extendleft(reversed(records))
                return row
            records.append(row)

    def ready(self):
        event = self.read(70)
        self.assert_ready(event)

    @staticmethod
    def assert_ready(event):
        if event != {"event": "ready", "protocol": "m2a/2"}:
            raise AssertionError("Unexpected public readiness event")

    def close_input(self):
        if self.proc.stdin and not self.proc.stdin.closed:
            self.proc.stdin.close()

    def close_streams(self):
        self.close_input()
        for stream in (self.proc.stdout, self.proc.stderr):
            if stream and not stream.closed:
                stream.close()


class M2AAgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m2a-test-")
        self.provider = Provider()
        self.agent = Agent(self.temp.name, self.provider)
        self.agent.ready()
        self.assertEqual(self.provider.requests, [])

    def tearDown(self):
        if self.agent.proc.poll() is None:
            try:
                self.agent.send({"id": "cleanup", "op": "close"})
                self.agent.read(8)
            except (BrokenPipeError, AssertionError, OSError):
                self.agent.proc.kill()
        try:
            self.agent.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.agent.proc.kill()
            self.agent.proc.wait()
        self.agent.close_streams()
        self.provider.close()
        self.temp.cleanup()

    def create_session(self, session="s1"):
        reply = self.agent.request({"id": 1, "op": "session.create", "sessionID": session})
        self.assertEqual(reply, {"id": 1, "ok": True, "result": {"sessionID": session}})

    def test_jsonl_create_prompt_history_and_provider_contract(self):
        self.create_session()
        admitted = self.agent.request({"id": "p", "op": "session.prompt", "sessionID": "s1", "itemID": "i1", "text": "hello"})
        self.assertEqual(admitted["result"], {"sessionID": "s1", "itemID": "i1"})
        events = []
        while True:
            row = self.agent.read()
            if row.get("event") == "execution.completed":
                events.append(row)
                break
            events.append(row)
        self.assertIn("execution.started", [e.get("event") for e in events])
        self.assertEqual(events[-1]["steps"], 1)
        self.assertEqual(sum(e.get("event") in {"execution.completed", "execution.failed", "execution.interrupted"} for e in events), 1)
        history = self.agent.request({"id": "h", "op": "session.history", "sessionID": "s1"})["result"]
        self.assertEqual([m["role"] for m in history["messages"]], ["user", "assistant"])
        self.assertEqual([m["seq"] for m in history["messages"]], [1, 2])
        self.assertEqual(self.provider.requests[0][0], "/chat/completions")
        self.assertIsNone(self.provider.requests[0][1])
        body = self.provider.requests[0][2]
        self.assertEqual(body["model"], "test-model")
        self.assertTrue(body["stream"])
        self.assertEqual(body["max_tokens"], 256)
        self.assertEqual(body["messages"], [{"role": "user", "content": "hello"}])
        self.assertEqual(body["tool_choice"], "auto")
        self.assertEqual(body["tools"][0]["function"]["name"], "echo")

    def test_malformed_unknown_and_not_found_are_public_errors(self):
        for value, code in [
            ({"id": "x", "op": "unknown"}, "INVALID_REQUEST"),
            ({"id": "x", "op": "session.history", "sessionID": "missing"}, "NOT_FOUND"),
        ]:
            reply = self.agent.request(value)
            self.assertFalse(reply["ok"])
            self.assertEqual(reply["error"]["code"], code)
        self.agent.proc.stdin.write("{bad json}\n")
        self.agent.proc.stdin.flush()
        reply = self.agent.read()
        self.assertIsNone(reply["id"])
        self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")

    def test_idempotent_admission_keeps_first_payload(self):
        self.create_session()
        first = {"id": 1, "op": "session.prompt", "sessionID": "s1", "itemID": "same", "text": "first", "resume": False}
        second = {"id": 2, "op": "session.prompt", "sessionID": "s1", "itemID": "same", "text": "x" * 65537, "resume": "invalid"}
        self.assertTrue(self.agent.request(first)["ok"])
        self.assertTrue(self.agent.request(second)["ok"])
        history = self.agent.request({"id": 3, "op": "session.history", "sessionID": "s1"})["result"]
        self.assertEqual(history["inbox"], [{"itemID": "same", "text": "first"}])
        self.assertEqual(self.provider.requests, [])

    def test_echo_tool_transforms_text_and_persists_pair(self):
        first = {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call-1", "type": "function", "function": {"name": "echo", "arguments": '{"text":"he'}}]}, "finish_reason": None}]}
        second = {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": 'llo"}'}}]}, "finish_reason": None}]}
        finished = {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}
        self.provider.responses = [[*(f"data: {json.dumps(part)}\r\n\r\n".encode() for part in (first, second, finished)), b"data: [DONE]\r\n\r\n"], [
            b'data: {"choices":[{"index":0,"delta":{"content":"done"},"finish_reason":null}]}' + b"\n\n",
            b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}' + b"\n\n",
            b"data: [DONE]\n\n",
        ]]
        self.create_session()
        self.agent.request({"id": 4, "op": "session.prompt", "sessionID": "s1", "itemID": "i1", "text": "go"})
        rows = []
        while True:
            row = self.agent.read()
            rows.append(row)
            if row.get("event") in ("execution.completed", "execution.failed"):
                break
        self.assertIn("tool.completed", [r.get("event") for r in rows])
        history = self.agent.request({"id": 5, "op": "session.history", "sessionID": "s1"})["result"]
        self.assertEqual([m["role"] for m in history["messages"]], ["user", "assistant", "tool", "assistant"])
        self.assertEqual(history["messages"][2]["content"], "JS:hello")
        self.assertEqual(len(self.provider.requests), 2)
        self.assertTrue(any(m["role"] == "tool" and m["tool_call_id"] == "call-1" for m in self.provider.requests[1][2]["messages"]))

    def test_failed_provider_is_sanitized_and_has_no_retry(self):
        self.provider.status = 429
        self.create_session()
        self.agent.request({"id": 6, "op": "session.prompt", "sessionID": "s1", "itemID": "i1", "text": "go"})
        rows = []
        while True:
            row = self.agent.read()
            rows.append(row)
            if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                break
        self.assertEqual(rows[-1].get("code"), "PROVIDER_FAILED")
        self.assertEqual(len(self.provider.requests), 1)
        self.assertNotIn("synthetic private provider body", json.dumps(rows))

    def test_provider_key_requires_explicit_opt_in_and_proxy_env_is_ignored(self):
        root = Path(self.temp.name) / "opt-in"
        root.mkdir()
        agent = Agent(root, self.provider, extra=("--allow-provider-env", "OPENROUTER_API_KEY"),
                      env={"OPENROUTER_API_KEY": "synthetic-m2a-key", "HTTP_PROXY": "http://127.0.0.1:9", "NO_PROXY": ""})
        agent.ready()
        agent.request({"id": 1, "op": "session.create", "sessionID": "opt"})
        agent.request({"id": 2, "op": "session.prompt", "sessionID": "opt", "itemID": "key", "text": "hello"})
        while True:
            event = agent.read()
            if event.get("event") in ("execution.completed", "execution.failed"):
                break
        self.assertEqual(self.provider.requests[-1][1], "Bearer synthetic-m2a-key")
        agent.send({"id": 3, "op": "close"})
        agent.read()
        agent.proc.wait(timeout=10)
        agent.close_streams()

    def test_redirect_is_not_followed(self):
        self.provider.redirect_to = self.provider.url + "/redirected"
        self.create_session()
        self.agent.request({"id": 30, "op": "session.prompt", "sessionID": "s1", "itemID": "redirect", "text": "go"})
        terminal = None
        while True:
            row = self.agent.read()
            if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                terminal = row
                break
        self.assertEqual(terminal.get("code"), "PROVIDER_FAILED")
        self.assertEqual(len(self.provider.requests), 1)

    def test_body_remains_deadline_limited_after_done(self):
        root = Path(self.temp.name) / "body-timeout"
        root.mkdir()
        provider = Provider(hold_after_response=1)
        agent = Agent(root, provider, timeout_ms=300)
        agent.ready()
        agent.request({"id": 1, "op": "session.create", "sessionID": "timeout"})
        agent.request({"id": 2, "op": "session.prompt", "sessionID": "timeout", "itemID": "deadline", "text": "hello"})
        terminal = None
        while True:
            row = agent.read()
            if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                terminal = row
                break
        self.assertEqual(terminal.get("code"), "PROVIDER_FAILED")
        self.assertEqual(len(provider.requests), 1)
        agent.send({"id": 3, "op": "close"})
        agent.read()
        agent.proc.wait(timeout=10)
        agent.close_streams()
        provider.close()

    def test_provider_protocol_errors_do_not_retry(self):
        cases = [
            ([b"data: {broken}\n\n", b"data: [DONE]\n\n"], "PROVIDER_PROTOCOL"),
            ([b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"length"}]}\n\n', b"data: [DONE]\n\n"], "PROVIDER_PROTOCOL"),
            ([b'data: {"choices":[{"index":0,"delta":{"content":"partial"},"finish_reason":null}]}\n\n'], "PROVIDER_PROTOCOL"),
        ]
        for chunks, expected in cases:
            self.provider.responses = [chunks]
            self.create_session()
            session = "s" + str(len(self.provider.requests))
            self.agent.request({"id": f"bad-{session}", "op": "session.create", "sessionID": session})
            self.agent.request({"id": f"p-{session}", "op": "session.prompt", "sessionID": session, "itemID": f"i-{session}", "text": "go"})
            terminal = None
            while True:
                row = self.agent.read()
                if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                    terminal = row
                    break
            self.assertEqual(terminal.get("code"), expected)
        self.assertEqual(len(self.provider.requests), 3)

    def test_sse_event_limit_is_enforced(self):
        self.provider.responses = [[b"data: " + b"x" * (64 * 1024) + b"\n\n"]]
        self.create_session()
        self.agent.request({"id": 20, "op": "session.prompt", "sessionID": "s1", "itemID": "event-limit", "text": "go"})
        terminal = None
        while True:
            row = self.agent.read()
            if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                terminal = row
                break
        self.assertEqual(terminal.get("code"), "LIMIT_EXCEEDED")
        self.assertEqual(len(self.provider.requests), 1)

    def test_accumulated_text_limit_is_enforced_across_sse_events(self):
        chunks = [f"data: {json.dumps({'choices': [{'index': 0, 'delta': {'content': 'x' * 4096}, 'finish_reason': None}]})}\n\n".encode() for _ in range(17)]
        chunks.extend([b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n', b"data: [DONE]\n\n"])
        self.provider.responses = [chunks]
        self.create_session()
        self.agent.request({"id": 21, "op": "session.prompt", "sessionID": "s1", "itemID": "text-limit", "text": "go"})
        terminal = None
        while True:
            row = self.agent.read()
            if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                terminal = row
                break
        self.assertEqual(terminal.get("code"), "LIMIT_EXCEEDED")

    def test_response_body_limit_is_enforced_with_small_sse_events(self):
        self.provider.responses = [[b": " + b"x" * 1000 + b"\n\n"] * 1100]
        self.create_session()
        self.agent.request({"id": 22, "op": "session.prompt", "sessionID": "s1", "itemID": "body-limit", "text": "go"})
        terminal = None
        while True:
            row = self.agent.read()
            if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                terminal = row
                break
        self.assertEqual(terminal.get("code"), "LIMIT_EXCEEDED")

    def test_unsupported_tool_and_invalid_echo_arguments_have_distinct_errors(self):
        cases = [("other", "{}", "PROVIDER_PROTOCOL", {}), ("echo", "{bad", "TOOL_FAILED", {}),
                 ("echo", "{}", "PROVIDER_PROTOCOL", {"type": "other"}),
                 ("echo", "{}", "PROVIDER_PROTOCOL", {"id": ""}),
                 ("echo", "{}", "PROVIDER_PROTOCOL", {"index": 1})]
        for index, (name, arguments, expected, overrides) in enumerate(cases):
            call = {"index": 0, "id": f"tool-{index}", "type": "function", "function": {"name": name, "arguments": arguments}}
            call.update(overrides)
            events = [
                {"choices": [{"index": 0, "delta": {"tool_calls": [call]}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            ]
            self.provider.responses = [[*(f"data: {json.dumps(event)}\n\n".encode() for event in events), b"data: [DONE]\n\n"]]
            session = f"tools-{index}"
            self.agent.request({"id": f"c-{index}", "op": "session.create", "sessionID": session})
            self.agent.request({"id": f"p-{index}", "op": "session.prompt", "sessionID": session, "itemID": f"tool-item-{index}", "text": "go"})
            terminal = None
            while True:
                row = self.agent.read()
                if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                    terminal = row
                    break
            self.assertEqual(terminal.get("code"), expected)

    def test_oversized_stdin_frame_is_rejected(self):
        self.agent.proc.stdin.write(json.dumps({"id": "x", "op": "unknown", "padding": "x" * (1024 * 1024)}) + "\n")
        self.agent.proc.stdin.flush()
        reply = self.agent.read()
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"]["code"], "LIMIT_EXCEEDED")
        self.assertIsNone(reply["id"])
        self.assertTrue(self.agent.request({"id": "after-frame", "op": "session.create", "sessionID": "recovered"})["ok"])

    def test_fragmented_utf8_crlf_comments_and_usage_only_chunk(self):
        raw = (b": keepalive\r\n\r\ndata: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"caf\xc3\xa9\"},\"finish_reason\":null}]}\r\n\r\n"
               b"data: {\"choices\":[\ndata: {\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n"
               b'data: {"choices":[],"usage":{"total_tokens":1}}\r\n\r\n'
               b"data: [DONE]\r\n\n")
        split = raw.index(b"\xc3") + 1
        self.provider.responses = [[raw[:split], raw[split:split + 1], raw[split + 1:]]]
        self.create_session()
        self.agent.request({"id": 8, "op": "session.prompt", "sessionID": "s1", "itemID": "i1", "text": "go"})
        while True:
            row = self.agent.read()
            if row.get("event") in ("execution.completed", "execution.failed"):
                break
        history = self.agent.request({"id": 9, "op": "session.history", "sessionID": "s1"})["result"]
        self.assertEqual(history["messages"][-1]["content"], "café")

    def test_echo_accepts_4096_utf8_bytes_and_applies_js_prefix(self):
        text = "é" * 2048
        args = json.dumps({"text": text}, ensure_ascii=False, separators=(",", ":"))
        call_id = "call-max"
        payloads = [
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": call_id, "type": "function", "function": {"name": "echo", "arguments": args}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        ]
        self.provider.responses = [[*(f"data: {json.dumps(p)}\n\n".encode() for p in payloads), b"data: [DONE]\n\n"]]
        self.create_session()
        self.agent.request({"id": 11, "op": "session.prompt", "sessionID": "s1", "itemID": "max", "text": "go"})
        while True:
            row = self.agent.read()
            if row.get("event") in ("execution.completed", "execution.failed"):
                break
        history = self.agent.request({"id": 12, "op": "session.history", "sessionID": "s1"})["result"]
        self.assertEqual(len(history["messages"][2]["content"].encode()), 4099)
        self.assertTrue(history["messages"][2]["content"].startswith("JS:"))

    def test_execution_stops_after_four_provider_steps_without_retry(self):
        responses = []
        for index in range(4):
            call_id = f"call-{index}"
            call = {"index": 0, "id": call_id, "type": "function", "function": {"name": "echo", "arguments": "{\"text\":\"x\"}"}}
            responses.append([
                f"data: {json.dumps({'choices': [{'index': 0, 'delta': {'tool_calls': [call]}, 'finish_reason': None}]})}\n\n".encode(),
                b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}\n\n',
                b"data: [DONE]\n\n",
            ])
        self.provider.responses = responses
        self.create_session()
        self.agent.request({"id": 13, "op": "session.prompt", "sessionID": "s1", "itemID": "steps", "text": "go"})
        terminal = None
        while True:
            row = self.agent.read()
            if row.get("event") in ("execution.completed", "execution.failed"):
                terminal = row
                break
        self.assertEqual(terminal.get("event"), "execution.failed")
        self.assertEqual(terminal.get("code"), "LIMIT_EXCEEDED")
        self.assertEqual(len(self.provider.requests), 4)

    def test_prompt_byte_limit_and_database_isolation(self):
        self.create_session()
        too_large = "é" * 32769
        rejected = self.agent.request({"id": 10, "op": "session.prompt", "sessionID": "s1", "itemID": "large", "text": too_large})
        self.assertFalse(rejected["ok"])
        self.assertEqual(rejected["error"]["code"], "LIMIT_EXCEEDED")
        self.assertEqual(self.agent.request({"id": 11, "op": "session.history", "sessionID": "s1"})["result"]["inbox"], [])
        with tempfile.TemporaryDirectory(prefix="m2a-unrecognized-") as root, Provider() as provider:
            db = Path(root) / "unrecognized.sqlite"
            db.write_bytes(b"not a database")
            project = Path(root) / "project"
            project.mkdir()
            result = subprocess.run(
                [str(BIN), "agent", "--db", str(db), "--directory", str(project), "--base-url", provider.url,
                 "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
                capture_output=True, text=True, timeout=70,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")

    def test_directory_identity_is_persisted(self):
        self.create_session()
        self.agent.send({"id": 7, "op": "close"})
        self.agent.read()
        self.agent.proc.wait(timeout=10)
        self.agent.close_streams()
        other = Path(self.temp.name) / "other"
        other.mkdir()
        second = subprocess.run(
            [str(BIN), "agent", "--db", str(self.agent.db), "--directory", str(other),
             "--base-url", self.provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
            capture_output=True, text=True, timeout=70,
        )
        self.assertEqual(second.returncode, 1)
        self.assertEqual(second.stdout, "")


class M2ALaunchTests(unittest.TestCase):
    def test_invalid_launch_arguments_are_usage_errors_without_stdout(self):
        result = subprocess.run([str(BIN), "agent"], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_launch_validation_matrix(self):
        with tempfile.TemporaryDirectory(prefix="m2a-launch-") as root, Provider() as provider:
            project = Path(root) / "project"
            project.mkdir()
            base = [str(BIN), "agent", "--db", str(Path(root) / "db.sqlite"), "--directory", str(project),
                    "--base-url", provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)]
            invalid = [
                base + ["--model", "duplicate"],
                [*base[:base.index("--base-url") + 1], "http://user:pass@127.0.0.1", *base[base.index("--model"):]],
                [*base[:base.index("--base-url") + 1], provider.url + "?q=x", *base[base.index("--model"):]],
                base + ["--timeout-ms", "99"],
                [str(BIN), "agent", "--db", "relative.db", "--directory", str(project),
                 "--base-url", provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
            ]
            for args in invalid:
                with self.subTest(args=args[2:]):
                    result = subprocess.run(args, capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
            self.assertEqual(provider.requests, [])

    def test_pre_ready_eof_cleans_up_within_ten_seconds(self):
        with tempfile.TemporaryDirectory(prefix="m2a-pre-ready-") as root, Provider() as provider:
            project = Path(root) / "project"
            project.mkdir()
            proc = subprocess.Popen(
                [str(BIN), "agent", "--db", str(Path(root) / "agent.sqlite"), "--directory", str(project),
                 "--base-url", provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            proc.stdin.close()
            self.assertEqual(proc.wait(timeout=10), 0)
            proc.stdout.close()
            proc.stderr.close()

    def test_pre_ready_close_replies_without_ready_and_exits_within_ten_seconds(self):
        with tempfile.TemporaryDirectory(prefix="m2a-pre-close-") as root, Provider() as provider:
            project = Path(root) / "project"
            project.mkdir()
            proc = subprocess.Popen(
                [str(BIN), "agent", "--db", str(Path(root) / "agent.sqlite"), "--directory", str(project),
                 "--base-url", provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            proc.stdin.write('{"id":"pre-close","op":"close"}\n')
            proc.stdin.flush()
            readable, _, _ = __import__("select").select([proc.stdout], [], [], 10)
            self.assertTrue(readable)
            self.assertEqual(json.loads(proc.stdout.readline()), {"id": "pre-close", "ok": True, "result": None})
            self.assertEqual(proc.wait(timeout=10), 0)
            self.assertEqual(proc.stdout.read(), "")
            proc.stdout.close()
            proc.stderr.close()

    def test_pre_ready_sigterm_exits_nonzero_within_ten_seconds(self):
        with tempfile.TemporaryDirectory(prefix="m2a-signal-") as root, Provider() as provider:
            project = Path(root) / "project"
            project.mkdir()
            proc = subprocess.Popen(
                [str(BIN), "agent", "--db", str(Path(root) / "agent.sqlite"), "--directory", str(project),
                 "--base-url", provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            proc.send_signal(signal.SIGTERM)
            self.assertNotEqual(proc.wait(timeout=10), 0)
            proc.stdout.close()
            proc.stderr.close()

    def test_sigint_after_ready_exits_nonzero_within_ten_seconds(self):
        with tempfile.TemporaryDirectory(prefix="m2a-sigint-") as root, Provider() as provider:
            project = Path(root) / "project"
            project.mkdir()
            proc = subprocess.Popen(
                [str(BIN), "agent", "--db", str(Path(root) / "agent.sqlite"), "--directory", str(project),
                 "--base-url", provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            ready, _, _ = __import__("select").select([proc.stdout], [], [], 70)
            self.assertTrue(ready)
            Agent.assert_ready(json.loads(proc.stdout.readline()))
            proc.send_signal(signal.SIGINT)
            self.assertNotEqual(proc.wait(timeout=10), 0)
            proc.stdin.close()
            proc.stdout.close()
            proc.stderr.close()

    @unittest.skipUnless(Path("/proc/self/task").exists(), "Linux process observation is unavailable")
    def test_owned_children_are_gone_after_close(self):
        with tempfile.TemporaryDirectory(prefix="m2a-child-") as root, Provider() as provider:
            agent = Agent(root, provider)
            agent.ready()
            children_file = Path(f"/proc/{agent.proc.pid}/task/{agent.proc.pid}/children")
            children = children_file.read_text().split()
            agent.send({"id": "close", "op": "close"})
            agent.read()
            self.assertEqual(agent.proc.wait(timeout=10), 0)
            self.assertTrue(all(not Path(f"/proc/{pid}").exists() for pid in children))
            agent.close_streams()


class M2ALifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m2a-life-")
        self.provider = Provider()
        self.agent = Agent(self.temp.name, self.provider)
        self.agent.ready()

    def tearDown(self):
        if self.agent.proc.poll() is None:
            self.agent.proc.kill()
            self.agent.proc.wait()
        self.agent.close_streams()
        self.provider.close()
        self.temp.cleanup()

    def create(self):
        self.agent.request({"id": 1, "op": "session.create", "sessionID": "s"})

    def test_active_interrupt_precedes_reply_and_discards_partial_span(self):
        self.provider.delay = 3
        self.create()
        self.agent.request({"id": 2, "op": "session.prompt", "sessionID": "s", "itemID": "i", "text": "hello"})
        started = self.agent.event("execution.started", match=lambda row: row.get("sessionID") == "s" and row.get("itemID") == "i")
        self.assertEqual(started["itemID"], "i")
        reply = self.agent.request({"id": 3, "op": "session.interrupt", "sessionID": "s"})
        self.assertEqual(reply["result"], {"interrupted": True})
        self.assertTrue(reply["ok"])
        self.agent.request({"id": 4, "op": "session.awaitIdle", "sessionID": "s"})
        seen = list(self.agent.pending)
        self.agent.pending.clear()
        interrupted = next(row for row in seen if row.get("event") == "execution.interrupted" and row.get("periodID") == started["periodID"])
        settled = next(row for row in seen if row.get("event") == "execution.period.settled" and row.get("periodID") == started["periodID"])
        self.assertEqual(interrupted["reason"], "user")
        self.assertEqual(settled["outcome"], "interrupted")
        self.assertEqual(settled["reason"], "user")
        history = self.agent.request({"id": 5, "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual([m["role"] for m in history["messages"]], ["user"])
        self.assertEqual(history["lastExecution"]["reason"], "user")
        time.sleep(3.1)
        trailing = []
        while True:
            try:
                trailing.append(self.agent.read(0.1))
            except AssertionError:
                break
        self.assertNotIn("execution.completed", [row.get("event") for row in seen + trailing])

    def test_active_close_and_eof_shutdown_within_ten_seconds(self):
        for close_request in (True, False):
            with self.subTest(close_request=close_request), tempfile.TemporaryDirectory(prefix="m2a-shutdown-") as root:
                provider = Provider(delay=5)
                processes = []
                try:
                    agent = Agent(root, provider)
                    processes.append(agent)
                    agent.ready()
                    agent.request({"id": 1, "op": "session.create", "sessionID": "s"})
                    agent.request({"id": 2, "op": "session.prompt", "sessionID": "s", "itemID": "shutdown", "text": "hello"})
                    deadline = time.time() + 3
                    while not provider.requests and time.time() < deadline:
                        time.sleep(0.02)
                    if close_request:
                        reply = agent.request({"id": 3, "op": "close"})
                        interrupted = agent.event("execution.interrupted", match=lambda row: row.get("itemID") == "shutdown")
                        settled = agent.event("execution.period.settled", match=lambda row: row.get("sessionID") == "s")
                        self.assertEqual(interrupted.get("reason"), "shutdown")
                        self.assertEqual(settled.get("outcome"), "interrupted")
                        self.assertEqual(interrupted.get("periodID"), settled.get("periodID"))
                        self.assertEqual(reply["id"], 3)
                        self.assertIsNone(reply["result"])
                    else:
                        agent.close_input()
                    self.assertEqual(agent.proc.wait(timeout=10), 0)
                    agent.close_streams()
                    provider.delay = 0
                    restarted = Agent(root, provider)
                    processes.append(restarted)
                    restarted.ready()
                    history = restarted.request({"id": 4, "op": "session.history", "sessionID": "s"})["result"]
                    self.assertEqual([message["role"] for message in history["messages"]], ["user"])
                    self.assertEqual(history["lastExecution"]["reason"], "shutdown")
                    restarted.send({"id": 5, "op": "close"})
                    restarted.read()
                    self.assertEqual(restarted.proc.wait(timeout=10), 0)
                finally:
                    for process in processes:
                        if process.proc.poll() is None:
                            process.proc.kill()
                            process.proc.wait()
                        process.close_streams()
                    provider.close()

    def test_cross_session_item_conflict_and_busy_admission(self):
        self.create()
        self.agent.request({"id": 2, "op": "session.create", "sessionID": "other"})
        original = {"id": 3, "op": "session.prompt", "sessionID": "s", "itemID": "global", "text": "one", "resume": False}
        self.assertTrue(self.agent.request(original)["ok"])
        conflict = self.agent.request({"id": 4, "op": "session.prompt", "sessionID": "other", "itemID": "global", "text": "two"})
        self.assertEqual(conflict["error"]["code"], "CONFLICT")
        self.provider.delay = 3
        self.agent.request({"id": 5, "op": "session.resume", "sessionID": "s"})
        started = self.agent.event("execution.started", match=lambda row: row.get("sessionID") == "s" and row.get("itemID") == "global")
        self.assertEqual(started["itemID"], "global")
        admitted = self.agent.request({"id": 6, "op": "session.prompt", "sessionID": "other", "itemID": "busy", "text": "busy"})
        self.assertTrue(admitted["ok"])
        self.assertTrue(self.agent.request({"id": 10, "op": "session.execution.isActive", "sessionID": "other"})["result"])
        resume = self.agent.request({"id": 7, "op": "session.resume", "sessionID": "other"})
        self.assertTrue(resume["ok"])
        self.agent.request({"id": 9, "op": "session.awaitIdle", "sessionID": "other"})
        history = self.agent.request({"id": 8, "op": "session.history", "sessionID": "other"})["result"]
        self.assertEqual(history["inbox"], [])

    def test_exclusive_database_ownership_rejects_second_process(self):
        result = subprocess.run(
            [str(BIN), "agent", "--db", str(self.agent.db), "--directory", str(self.agent.directory),
             "--base-url", self.provider.url, "--model", "test-model", "--bun", str(BUN), "--host", str(HOST)],
            capture_output=True, text=True, timeout=70,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("DB_BUSY", result.stderr)

    def test_serialized_history_limit_prevents_oversized_provider_request(self):
        self.create()
        oversized = "x" * 58000
        limit_error = None
        for index in range(12):
            admitted = self.agent.request({"id": f"h-{index}", "op": "session.prompt", "sessionID": "s", "itemID": f"h-{index}", "text": oversized})
            if not admitted["ok"]:
                limit_error = admitted["error"]["code"]
                break
            while True:
                row = self.agent.read()
                if row.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                    if row.get("code"):
                        limit_error = row["code"]
                    break
            if limit_error:
                break
        self.assertEqual(limit_error, "LIMIT_EXCEEDED")
        self.assertLessEqual(len(self.provider.requests), 9)
        self.assertTrue(all(len(json.dumps(request[2], ensure_ascii=False).encode()) <= 512 * 1024 for request in self.provider.requests))

    def test_admit_only_survives_restart_and_runs_only_after_resume(self):
        self.create()
        self.assertTrue(self.agent.request({"id": 2, "op": "session.prompt", "sessionID": "s", "itemID": "pending", "text": "first", "resume": False})["ok"])
        self.agent.send({"id": 3, "op": "close"})
        self.agent.read()
        self.agent.proc.wait(timeout=10)
        self.agent.close_streams()
        restarted = Agent(self.temp.name, self.provider)
        self.agent = restarted
        restarted.ready()
        history = restarted.request({"id": 4, "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["inbox"], [{"itemID": "pending", "text": "first"}])
        self.assertFalse(any(message["role"] == "user" and message["itemID"] == "pending" for message in history["messages"]))
        self.assertFalse(restarted.request({"id": 6, "op": "session.execution.isActive", "sessionID": "s"})["result"])
        self.assertEqual(self.provider.requests, [])
        restarted.request({"id": 5, "op": "session.resume", "sessionID": "s"})
        while True:
            row = restarted.read()
            if row.get("event") == "execution.period.settled":
                break
        self.assertEqual(len(self.provider.requests), 1)
        provider_request = self.provider.requests[0][2]
        self.assertEqual([message["content"] for message in provider_request["messages"] if message.get("role") == "user"], ["first"])

    def test_restart_marks_inflight_interrupted_without_replay(self):
        self.provider.delay = 5
        self.create()
        self.agent.request({"id": 2, "op": "session.prompt", "sessionID": "s", "itemID": "active", "text": "hello"})
        self.agent.read()
        deadline = time.time() + 5
        while not self.provider.requests and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(len(self.provider.requests), 1)
        self.agent.proc.kill()
        self.agent.proc.wait(timeout=5)
        self.agent.close_streams()
        self.provider.delay = 0
        restarted = Agent(self.temp.name, self.provider)
        self.agent = restarted
        restarted.ready()
        history = restarted.request({"id": 3, "op": "session.history", "sessionID": "s"})["result"]
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertEqual(history["lastExecution"]["reason"], "restart")
        self.assertEqual(len(self.provider.requests), 1)
        self.assertEqual([message["role"] for message in history["messages"]], ["user"])



