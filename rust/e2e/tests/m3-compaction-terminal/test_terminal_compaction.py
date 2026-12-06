"""Public terminal/retry/cancellation checks (4-070)."""

import base64
import json
import os
from pathlib import Path
import select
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PLUGIN = Path(__file__).with_name("retry-effect.ts")


class Provider:
    def __init__(self):
        self.requests = []
        self.mode = "success"
        self.compaction_mode = "success"
        self.marker = None
        self.primary_attempts = 0
        self.compaction_attempts = 0
        self.compaction_mode_attempts = {}
        self.hold_compaction = False
        self.hold_after_headers = False
        self.entered = threading.Event()
        self.headers_sent = threading.Event()
        self.transport_closed = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                with owner.lock:
                    row = {"path": self.path, "body": body, "headers": dict(self.headers.items())}
                    owner.requests.append(row)
                trigger = any(item.get("type") == "compaction_trigger" for item in body.get("input", []) if isinstance(item, dict))
                compact = trigger or self.path.endswith("/responses/compact")
                if compact:
                    owner.compaction_attempts += 1
                    owner.compaction_mode_attempts[owner.compaction_mode] = owner.compaction_mode_attempts.get(owner.compaction_mode, 0) + 1
                    if owner.hold_compaction:
                        owner.entered.set()
                        owner.release.wait(15)
                    if owner.compaction_mode == "rate-once" and owner.compaction_mode_attempts[owner.compaction_mode] == 1:
                        self.send_error_json(429, "rate_limit_exceeded")
                        return
                    if owner.compaction_mode == "rate-deny":
                        self.send_error_json(429, "rate_limit_exceeded", denied=True)
                        return
                    if owner.compaction_mode == "rate-always":
                        self.send_error_json(429, "rate_limit_exceeded")
                        return
                    if owner.compaction_mode == "compact-payload-once" and owner.compaction_mode_attempts[owner.compaction_mode] == 1:
                        self.send_error_json(413, "payload_too_large")
                        return
                    if owner.compaction_mode == "compact-payload-then-reject":
                        self.send_error_json(413, "payload_too_large")
                        return
                    if owner.compaction_mode == "terminal":
                        self.send_error_json(503, "server_error", denied=True)
                        return
                    if owner.compaction_mode == "payload-once" and owner.compaction_mode_attempts[owner.compaction_mode] == 1:
                        self.send_error_json(413, "payload_too_large")
                        return
                    if owner.compaction_mode == "payload-always":
                        self.send_error_json(413, "payload_too_large")
                        return
                    if owner.compaction_mode == "compact-context-once" and owner.compaction_mode_attempts[owner.compaction_mode] == 1:
                        self.send_error_json(400, "context_length_exceeded")
                        return
                    if owner.compaction_mode == "compact-context-always":
                        self.send_error_json(400, "context_length_exceeded")
                        return
                    if owner.hold_after_headers:
                        data = b"data: {\"type\":\"response.completed\",\"response\":{\"status\":\"completed\",\"output\":[]}}\n\n"
                        self.send_response(200)
                        self.send_header("Content-Type", "text/event-stream")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.flush()
                        row["status"] = 200
                        row["headers_sent"] = True
                        row["body_sent"] = False
                        owner.headers_sent.set()
                        deadline = time.monotonic() + 15
                        while not owner.release.is_set() and time.monotonic() < deadline:
                            readable, _, _ = select.select([self.connection], [], [], 0.05)
                            if not readable:
                                continue
                            try:
                                peer_data = self.connection.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
                            except OSError:
                                peer_data = b""
                            if not peer_data:
                                owner.transport_closed.set()
                                return
                        return
                    if owner.compaction_mode == "invalid-checkpoint" and self.path.endswith("/responses/compact"):
                        self.send_json({"object": "response.compaction", "output": []})
                    elif owner.compaction_mode == "invalid-checkpoint":
                        self.send_events([{"type": "response.completed", "response": {"id": "invalid-compaction", "status": "completed", "output": []}}])
                    elif self.path.endswith("/responses/compact"):
                        self.send_json({"object": "response.compaction", "output": [{"type": "compaction", "id": "terminal-checkpoint", "encrypted_content": "terminal-cipher"}]})
                    else:
                        self.send_events([{"type": "response.completed", "response": {"id": "terminal-compaction", "status": "completed", "output": [{"type": "compaction", "id": "terminal-checkpoint", "encrypted_content": "terminal-cipher"}]}}])
                    return

                wire = json.dumps(body)
                if owner.marker and owner.marker in wire:
                    owner.primary_attempts += 1
                    if owner.mode == "context-once" and owner.primary_attempts == 1:
                        self.send_error_json(400, "context_length_exceeded")
                        return
                message = {"id": "terminal-message", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "TERMINAL_ANSWER", "annotations": []}]}
                response = {"id": "terminal-response", "status": "completed", "output": [message]}
                events = [
                    {"type": "response.created", "response": {"id": response["id"], "status": "in_progress"}},
                    {"type": "response.output_item.added", "output_index": 0, "item": {"id": message["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                    {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": message["id"], "part": {"type": "output_text", "text": ""}},
                    {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": message["id"], "delta": "TERMINAL_ANSWER"},
                    {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "item_id": message["id"], "text": "TERMINAL_ANSWER"},
                    {"type": "response.content_part.done", "output_index": 0, "content_index": 0, "item_id": message["id"], "part": message["content"][0]},
                    {"type": "response.output_item.done", "output_index": 0, "item": message},
                    {"type": "response.completed", "response": response},
                ]
                self.send_events(events)

            def send_error_json(self, status, code, denied=False):
                data = json.dumps({"error": {"code": code, "type": code, "message": "fixture rejection"}}).encode()
                self.send_response(status)
                if denied:
                    self.send_header("x-should-retry", "false")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def send_json(self, value):
                data = json.dumps(value).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def send_events(self, events):
                data = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()


class Server:
    def __init__(self, root, provider, route, *, plugin=False, retry_policy="retry"):
        self.root = Path(root)
        self.profile = self.root / "profile"
        self.directory = self.root / "location"
        for path in (self.profile, self.directory):
            path.mkdir(parents=True, exist_ok=True)
        for name in ("home", "config", "data", "state"):
            (self.profile / name).mkdir(exist_ok=True)
        self.token = "terminal-" + uuid.uuid4().hex
        (self.directory / "retry-mode.txt").write_text(retry_policy)
        env = os.environ.copy()
        env.update({"OPENCODE_RUST_HTTP_TOKEN": self.token, "OPENCODE_TEST_HOME": str(self.profile / "home"), "XDG_CONFIG_HOME": str(self.profile / "config"), "XDG_DATA_HOME": str(self.profile / "data"), "XDG_STATE_HOME": str(self.profile / "state")})
        env.pop("OPENROUTER_API_KEY", None)
        args = [os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.profile / "state.sqlite"), "--directory", str(self.directory), "--base-url", provider.url, "--model", "fixture-model", "--bun", os.environ["OPENCODE_BUN"], "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--step-accounting", "logical", "--model-route", route, "--instructions", "v2", "--tool-policy", "read", "--tui-compat", "on"]
        if plugin:
            node_modules = self.root / "node_modules"
            (node_modules / "@opencode").mkdir(parents=True)
            os.symlink(os.environ["OPENCODE_TEST_PLUGIN_ROOT"], node_modules / "@opencode" / "plugin", target_is_directory=True)
            os.symlink(os.environ["OPENCODE_TEST_EFFECT_ROOT"], node_modules / "effect", target_is_directory=True)
            plugin = self.root / "retry-effect.ts"
            plugin.write_text(PLUGIN.read_text().replace("__M3_TERMINAL_DIRECTORY__", str(self.directory)))
            args.extend(["--plugin-mode", "effect", "--plugin", str(plugin)])
            env.update({"OPENCODE_TEST_PLUGIN_ROOT": os.environ["OPENCODE_TEST_PLUGIN_ROOT"], "OPENCODE_TEST_EFFECT_ROOT": os.environ["OPENCODE_TEST_EFFECT_ROOT"]})
        self.process = subprocess.Popen(args, cwd=self.root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError("server exited before public ready response")
            if not select.select([self.process.stdout], [], [], 0.2)[0]:
                continue
            ready = json.loads(self.process.stdout.readline())
            if ready.get("event") == "ready" and ready.get("url"):
                self.base = ready["url"].rstrip("/")
                return
        raise AssertionError("server did not emit public ready response")

    def command(self, op, **fields):
        request_id = "terminal-command-" + uuid.uuid4().hex
        data = json.dumps({"id": request_id, "op": op, **fields}).encode()
        request = urllib.request.Request(self.base + "/experimental/m2/command", data=data, method="POST", headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                value = json.loads(response.read())
        except urllib.error.HTTPError as error:
            raise AssertionError("public command failed") from None
        if value.get("id") != request_id or value.get("ok") is not True:
            raise AssertionError("public command failed")
        return value["result"]

    def log(self, sid):
        auth = base64.b64encode(("opencode:" + self.token).encode()).decode()
        request = urllib.request.Request(self.base + f"/api/experimental/session/{sid}/log?follow=false", headers={"Authorization": "Basic " + auth})
        with urllib.request.urlopen(request, timeout=15) as response:
            body = response.read().decode()
        return [json.loads(line[5:].strip()) for line in body.splitlines() if line.startswith("data:")]

    def retry_events(self):
        path = self.directory / "retry-events.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def close(self):
        if self.process.poll() is None:
            try:
                self.command("close")
                self.process.wait(timeout=10)
            except Exception:
                self.process.send_signal(signal.SIGTERM)
                self.process.wait(timeout=5)
        if self.process.stdout:
            self.process.stdout.close()


class TerminalCompactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-terminal-compaction-")
        self.root = Path(self.temp.name)
        self.provider = Provider()
        self.server = None

    def tearDown(self):
        self.provider.release.set()
        if self.server:
            self.server.close()
        self.provider.close()
        self.temp.cleanup()

    def start(self, route="openai-responses", *, plugin=False, retry_policy="retry"):
        self.server = Server(self.root, self.provider, route, plugin=plugin, retry_policy=retry_policy)

    def create(self):
        sid = "terminal-" + uuid.uuid4().hex
        self.server.command("session.create", sessionID=sid)
        return sid

    def prompt(self, sid, text):
        item = "user-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=sid, itemID=item, text=text)
        self.server.command("session.awaitIdle", sessionID=sid)
        return item

    def compact(self, sid, item=None):
        item = item or "manual-" + uuid.uuid4().hex
        self.server.command("session.compact", sessionID=sid, itemID=item, delivery="steer")
        self.server.command("session.awaitIdle", sessionID=sid)
        return item

    def history(self, sid):
        return self.server.command("session.history", sessionID=sid)

    def checkpoint(self, sid):
        return [message for message in self.history(sid)["messages"] if message.get("type") == "compaction" and message.get("status") == "completed"]

    @staticmethod
    def is_compaction_request(row):
        return row["path"].endswith("/responses/compact") or any(
            item.get("type") == "compaction_trigger"
            for item in row["body"].get("input", [])
            if isinstance(item, dict)
        )

    def latest_event_seq(self, sid):
        return max((event.get("durable", {}).get("seq", 0) for event in self.server.log(sid)), default=0)

    def compaction_lifecycle(self, sid, *, item=None, reason=None, after_seq=0):
        events = self.server.log(sid)
        starts = [
            (index, event)
            for index, event in enumerate(events)
            if event.get("type") == "session.compaction.started"
            and event.get("durable", {}).get("seq", 0) > after_seq
            and (item is None or event.get("data", {}).get("inputID") == item)
            and (reason is None or event.get("data", {}).get("reason") == reason)
        ]
        self.assertEqual(len(starts), 1)
        start_index, start = starts[0]
        start_seq = start.get("durable", {}).get("seq", 0)
        next_start = next(
            (
                event.get("durable", {}).get("seq", 0)
                for event in events[start_index + 1:]
                if event.get("type") == "session.compaction.started"
                and event.get("durable", {}).get("seq", 0) > start_seq
            ),
            None,
        )
        terminals = [
            event
            for event in events[start_index + 1:]
            if event.get("type") in ("session.compaction.ended", "session.compaction.failed")
            and event.get("durable", {}).get("seq", 0) > start_seq
            and (next_start is None or event.get("durable", {}).get("seq", 0) < next_start)
        ]
        self.assertEqual(len(terminals), 1)
        self.assertEqual(terminals[0].get("data", {}).get("sessionID"), sid)
        return start, terminals[0]

    def exchange_history(self, sid, label):
        for index in range(8):
            self.prompt(sid, f"{label}_OLDER_EXCHANGE_{index}_" + chr(97 + index) * 1800)

    def assert_compaction_preserves_checkpoint_and_latest(self, rows, marker):
        self.assertTrue(rows)
        self.assertTrue(all(row["path"] == rows[0]["path"] for row in rows))
        triggers = [any(item.get("type") == "compaction_trigger" for item in row["body"].get("input", []) if isinstance(item, dict)) for row in rows]
        self.assertTrue(all(trigger == triggers[0] for trigger in triggers))
        self.assertTrue(all(marker in json.dumps(row["body"]) for row in rows))
        self.assertTrue(all("terminal-cipher" in json.dumps(row["body"]) for row in rows))

    def test_rt_r01_payload_rejection_flattens_without_counted_shrink(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R01 established history " + "a" * 1200)
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R01_PAYLOAD_REJECT_" + uuid.uuid4().hex
        self.prompt(sid, marker + " " + "b" * 600)
        self.provider.compaction_mode = "payload-once"
        start = len(self.provider.requests)
        item = self.compact(sid)
        rows = self.provider.requests[start:]
        compactions = [row for row in rows if self.is_compaction_request(row)]
        self.assertEqual(len(compactions), 2)
        self.assertEqual(len(rows), len(compactions))
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        self.assertNotEqual(compactions[0]["body"].get("input"), compactions[1]["body"].get("input"))
        self.assertIn("[User]:", json.dumps(compactions[1]["body"]))
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.ended")
        self.assertEqual(len(self.checkpoint(sid)), len(prior) + 1)
        self.assertNotEqual(self.checkpoint(sid), prior)

    def test_rt_r01_context_rejection_enters_shrink_path_and_keeps_checkpoint(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R01 context baseline " + "c" * 1200)
        self.compact(sid)
        prior = self.checkpoint(sid)
        self.exchange_history(sid, "R01_CONTEXT")
        marker = "R01_CONTEXT_REJECT_" + uuid.uuid4().hex
        self.prompt(sid, marker + " " + "d" * 600)
        self.provider.compaction_mode = "compact-context-once"
        start = len(self.provider.requests)
        item = self.compact(sid)
        rows = self.provider.requests[start:]
        compactions = [row for row in rows if self.is_compaction_request(row)]
        self.assertGreater(len(compactions), 1)
        self.assertLessEqual(len(compactions), 5)
        self.assertEqual(len(rows), len(compactions))
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.ended")
        self.assertEqual(len(self.checkpoint(sid)), len(prior) + 1)

    def test_rt_r01_small_auto_context_compaction_uses_checkpoint_and_latest_exchange(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R01 small-history checkpoint baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R01_TINY_CONTEXT_EXCHANGE_" + uuid.uuid4().hex
        self.provider.mode = "context-once"
        self.provider.marker = marker
        start = len(self.provider.requests)
        event_start = self.latest_event_seq(sid)
        self.prompt(sid, marker)
        compactions = [row for row in self.provider.requests[start:] if self.is_compaction_request(row)]
        self.assertEqual(len(compactions), 1)
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        _, terminal = self.compaction_lifecycle(sid, reason="auto", after_seq=event_start)
        self.assertEqual(terminal.get("type"), "session.compaction.ended")
        self.assertEqual(len(self.checkpoint(sid)), len(prior) + 1)

    def test_rt_r01_small_auto_payload_rejection_flattens_full_transcript(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R01 small-history flatten checkpoint baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R01_TINY_FLATTEN_EXCHANGE_" + uuid.uuid4().hex
        self.provider.mode = "context-once"
        self.provider.marker = marker
        self.provider.compaction_mode = "compact-payload-once"
        start = len(self.provider.requests)
        event_start = self.latest_event_seq(sid)
        self.prompt(sid, marker)
        compactions = [row for row in self.provider.requests[start:] if self.is_compaction_request(row)]
        self.assertEqual(len(compactions), 2)
        self.assertNotEqual(compactions[0]["body"].get("input"), compactions[1]["body"].get("input"))
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        self.assertIn("[User]:", json.dumps(compactions[1]["body"]))
        _, terminal = self.compaction_lifecycle(sid, reason="auto", after_seq=event_start)
        self.assertEqual(terminal.get("type"), "session.compaction.ended")
        self.assertEqual(len(self.checkpoint(sid)), len(prior) + 1)

    def test_rt_r01_small_auto_flattened_size_rejection_does_not_restore_original(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R01 small-history exhaustion checkpoint baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R01_TINY_PROTECTED_EXCHANGE_" + uuid.uuid4().hex
        self.provider.mode = "context-once"
        self.provider.marker = marker
        self.provider.compaction_mode = "compact-payload-then-reject"
        start = len(self.provider.requests)
        event_start = self.latest_event_seq(sid)
        self.prompt(sid, marker)
        requests = self.provider.requests[start:]
        compactions = [row for row in requests if self.is_compaction_request(row)]
        primary = [row for row in requests if not self.is_compaction_request(row)]
        self.assertGreaterEqual(len(compactions), 3)
        self.assertLessEqual(len(compactions), 6)
        self.assertEqual(len(primary), 1)
        self.assertNotEqual(compactions[0]["body"].get("input"), compactions[1]["body"].get("input"))
        self.assertNotEqual(compactions[1]["body"].get("input"), compactions[2]["body"].get("input"))
        self.assertTrue(all(row["body"].get("input") != compactions[0]["body"].get("input") for row in compactions[1:]))
        self.assertIn("[User]:", json.dumps(compactions[1]["body"]))
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        _, terminal = self.compaction_lifecycle(sid, reason="auto", after_seq=event_start)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        self.assertEqual(self.checkpoint(sid), prior)

    def test_rt_r01_repeated_payload_rejections_are_bounded_and_keep_protected_window(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R01 protected baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R01_PROTECTED_" + uuid.uuid4().hex
        self.prompt(sid, marker + " " + "z" * 800)
        self.provider.compaction_mode = "payload-always"
        start = len(self.provider.requests)
        item = self.compact(sid)
        attempts = self.provider.requests[start:]
        compactions = [row for row in attempts if self.is_compaction_request(row)]
        self.assertGreaterEqual(len(compactions), 2)
        self.assertLessEqual(len(compactions), 6)
        self.assertEqual(len(attempts), len(compactions))
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        self.assertEqual(self.checkpoint(sid), prior)

    def test_rt_r02_retry_hook_observes_normalized_rate_limit_and_controls_retry(self):
        self.start(plugin=True)
        sid = self.create()
        self.prompt(sid, "R02 rate limit baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R02_RATE_LIMIT_" + uuid.uuid4().hex
        self.prompt(sid, marker)
        self.provider.compaction_mode = "rate-once"
        start = len(self.provider.requests)
        item = self.compact(sid)
        rows = self.provider.requests[start:]
        compactions = [row for row in rows if self.is_compaction_request(row)]
        self.assertEqual(len(compactions), 2)
        self.assertEqual(len(rows), len(compactions))
        self.assertEqual(compactions[0]["body"], compactions[1]["body"])
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        self.assertEqual(len(self.checkpoint(sid)), len(prior) + 1)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.ended")
        observations = [event for event in self.server.retry_events() if event.get("sessionID") == sid]
        observed = next(event for event in observations if event.get("kind") is None)
        changed = next(event for event in observations if event.get("kind") == "mutated")
        self.assertEqual(observed.get("sessionID"), sid)
        self.assertTrue(observed.get("agent"))
        self.assertTrue(observed.get("model"))
        self.assertEqual(observed.get("attempt"), 2)
        self.assertEqual(observed.get("error", {}).get("type"), "provider.rate-limit")
        self.assertTrue(changed.get("decision", {}).get("retry"))
        self.assertEqual(changed.get("decision", {}).get("delay"), 0)

    def test_rt_r02_retry_hook_can_deny_proposed_retry(self):
        self.start(plugin=True, retry_policy="deny")
        sid = self.create()
        self.prompt(sid, "R02 denied retry baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R02_DENIED_RATE_LIMIT_" + uuid.uuid4().hex
        self.prompt(sid, marker)
        self.provider.compaction_mode = "rate-once"
        start = len(self.provider.requests)
        item = self.compact(sid)
        compactions = [row for row in self.provider.requests[start:] if self.is_compaction_request(row)]
        self.assertEqual(len(compactions), 1)
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        self.assertEqual(self.checkpoint(sid), prior)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        observations = [event for event in self.server.retry_events() if event.get("sessionID") == sid]
        proposed = next(event for event in observations if event.get("kind") is None)
        denied = next(event for event in observations if event.get("kind") == "mutated")
        self.assertEqual(proposed.get("attempt"), 2)
        self.assertTrue(proposed.get("decision", {}).get("retry"))
        self.assertFalse(denied.get("decision", {}).get("retry"))

    def test_rt_r02_hook_preserves_header_denied_retry_decision(self):
        self.start(plugin=True)
        sid = self.create()
        self.prompt(sid, "R02 header denied baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R02_HEADER_DENIED_RATE_LIMIT_" + uuid.uuid4().hex
        self.prompt(sid, marker)
        self.provider.compaction_mode = "rate-deny"
        start = len(self.provider.requests)
        item = self.compact(sid)
        compactions = [row for row in self.provider.requests[start:] if self.is_compaction_request(row)]
        self.assertEqual(len(compactions), 1)
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        self.assertEqual(self.checkpoint(sid), prior)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        event = next(event for event in self.server.retry_events() if event.get("sessionID") == sid and event.get("kind") is None)
        self.assertEqual(event.get("attempt"), 2)
        self.assertFalse(event.get("decision", {}).get("retry"))

    def test_rt_r02_terminal_rate_limit_decision_is_bounded_and_settles_once(self):
        self.start(plugin=True)
        sid = self.create()
        self.prompt(sid, "R02 persistent rate baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R02_PERSISTENT_RATE_" + uuid.uuid4().hex
        self.prompt(sid, marker)
        self.provider.compaction_mode = "rate-always"
        start = len(self.provider.requests)
        item = self.compact(sid)
        compactions = [row for row in self.provider.requests[start:] if self.is_compaction_request(row)]
        self.assertLessEqual(len(compactions), 11)
        self.assertEqual(len(self.provider.requests[start:]), len(compactions))
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        self.assertEqual(self.checkpoint(sid), prior)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")

    def test_rt_r04_interrupt_during_retry_wait_prevents_another_request(self):
        self.start(plugin=True, retry_policy="wait")
        sid = self.create()
        self.prompt(sid, "R04 retry wait baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        marker = "R04_RETRY_WAIT_" + uuid.uuid4().hex
        self.prompt(sid, marker)
        self.provider.compaction_mode = "rate-always"
        item = "manual-retry-wait-" + uuid.uuid4().hex
        start = len(self.provider.requests)
        worker = threading.Thread(target=lambda: self.compact(sid, item), daemon=True)
        worker.start()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not any(event.get("kind") == "mutated" and event.get("sessionID") == sid for event in self.server.retry_events()):
            time.sleep(0.02)
        self.assertTrue(any(event.get("kind") == "mutated" and event.get("sessionID") == sid for event in self.server.retry_events()))
        self.server.command("session.interrupt", sessionID=sid, awaitSettlement=True)
        worker.join(10)
        self.assertFalse(worker.is_alive())
        compactions = [row for row in self.provider.requests[start:] if self.is_compaction_request(row)]
        self.assertEqual(len(compactions), 1)
        self.assert_compaction_preserves_checkpoint_and_latest(compactions, marker)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        self.assertEqual(self.checkpoint(sid), prior)

    def test_rt_r03_terminal_failure_preserves_completed_checkpoint(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R03 prior window")
        self.compact(sid)
        prior = self.checkpoint(sid)
        self.prompt(sid, "R03 exchange before terminal compaction rejection")
        self.provider.compaction_mode = "terminal"
        start = len(self.provider.requests)
        item = self.compact(sid)
        self.assertEqual(len(self.provider.requests) - start, 1)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        self.assertEqual(self.checkpoint(sid), prior)
        self.provider.mode = "success"
        self.provider.compaction_mode = "success"
        before_continue = len(self.provider.requests)
        self.prompt(sid, "R03 continue after provider failure")
        self.assertIn("terminal-cipher", json.dumps(self.provider.requests[before_continue:]))

    def test_rt_r03_unusable_checkpoint_is_terminal_and_preserves_prior_window(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R03 invalid checkpoint baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        self.prompt(sid, "R03 exchange before unusable checkpoint request")
        self.provider.compaction_mode = "invalid-checkpoint"
        start = len(self.provider.requests)
        item = self.compact(sid)
        self.assertEqual(len(self.provider.requests) - start, 1)
        self.assertEqual(self.checkpoint(sid), prior)
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")

    def test_rt_r04_manual_interrupt_settles_once_and_keeps_checkpoint(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R04 retained window")
        self.compact(sid)
        prior = self.checkpoint(sid)
        self.prompt(sid, "R04 exchange before active manual compaction")
        self.provider.hold_compaction = True
        item = "manual-held-" + uuid.uuid4().hex
        worker = threading.Thread(target=lambda: self.server.command("session.compact", sessionID=sid, itemID=item, delivery="steer"), daemon=True)
        worker.start()
        self.assertTrue(self.provider.entered.wait(10))
        held_requests = len(self.provider.requests)
        self.server.command("session.interrupt", sessionID=sid, awaitSettlement=True)
        self.server.command("session.awaitIdle", sessionID=sid)
        self.provider.release.set()
        worker.join(10)
        self.assertFalse(worker.is_alive())
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        self.assertEqual(terminal.get("data", {}).get("error", {}).get("type"), "aborted")
        self.assertEqual(self.checkpoint(sid), prior)
        self.assertEqual(len(self.provider.requests), held_requests)

    def test_rt_r04_interrupt_after_headers_closes_transport_before_body_release(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R04 headers baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        self.prompt(sid, "R04 exchange before headers-held compaction")
        self.provider.hold_after_headers = True
        item = "manual-headers-held-" + uuid.uuid4().hex
        start = len(self.provider.requests)
        worker = threading.Thread(target=lambda: self.compact(sid, item), daemon=True)
        worker.start()
        self.assertTrue(self.provider.headers_sent.wait(10))
        held_requests = [row for row in self.provider.requests[start:] if self.is_compaction_request(row)]
        self.assertEqual(len(held_requests), 1)
        self.assertTrue(held_requests[0].get("headers_sent"))
        self.assertFalse(held_requests[0].get("body_sent"))
        self.server.command("session.interrupt", sessionID=sid, awaitSettlement=True)
        self.assertTrue(self.provider.transport_closed.wait(5))
        self.assertFalse(self.provider.release.is_set())
        worker.join(10)
        self.assertFalse(worker.is_alive())
        _, terminal = self.compaction_lifecycle(sid, item=item)
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        self.assertEqual(terminal.get("data", {}).get("error", {}).get("type"), "aborted")
        self.assertEqual(self.checkpoint(sid), prior)
        self.assertEqual(len([row for row in self.provider.requests[start:] if self.is_compaction_request(row)]), 1)

    def test_rt_r04_automatic_overflow_interrupt_keeps_checkpoint_and_reports_auto_reason(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "R04 automatic baseline")
        self.compact(sid)
        prior = self.checkpoint(sid)
        self.exchange_history(sid, "R04_AUTO")
        self.provider.mode = "context-once"
        self.provider.marker = "R04_AUTO_CANCEL_" + uuid.uuid4().hex
        self.provider.hold_compaction = True
        event_start = self.latest_event_seq(sid)
        worker = threading.Thread(target=lambda: self.prompt(sid, self.provider.marker), daemon=True)
        worker.start()
        self.assertTrue(self.provider.entered.wait(10))
        held_requests = len(self.provider.requests)
        self.server.command("session.interrupt", sessionID=sid, awaitSettlement=True)
        self.server.command("session.awaitIdle", sessionID=sid)
        self.provider.release.set()
        worker.join(10)
        self.assertFalse(worker.is_alive())
        started, terminal = self.compaction_lifecycle(sid, reason="auto", after_seq=event_start)
        self.assertNotIn("inputID", started.get("data", {}))
        self.assertEqual(terminal.get("type"), "session.compaction.failed")
        self.assertEqual(terminal.get("data", {}).get("error", {}).get("type"), "compaction.interrupted")
        self.assertEqual(self.checkpoint(sid), prior)
        self.assertEqual(len(self.provider.requests), held_requests)

    def test_rt_r05_route_shapes_and_reason_attribution(self):
        for route, endpoint in (("openai-responses", "trigger"), ("xai-responses", "compact")):
            with self.subTest(route=route):
                if self.server:
                    self.server.close()
                self.provider.close()
                self.provider = Provider()
                self.server = None
                self.start(route)
                sid = self.create()
                self.prompt(sid, "R05 route history " + "h" * 1200)
                before = len(self.provider.requests)
                manual = self.compact(sid)
                rows = self.provider.requests[before:]
                if endpoint == "trigger":
                    self.assertTrue(any(any(item.get("type") == "compaction_trigger" for item in row["body"].get("input", []) if isinstance(item, dict)) for row in rows))
                else:
                    self.assertTrue(any(row["path"].endswith("/responses/compact") for row in rows))
                manual_started, manual_terminal = self.compaction_lifecycle(sid, item=manual)
                self.assertEqual(manual_started.get("data", {}).get("reason"), "manual")
                self.assertEqual(manual_started.get("data", {}).get("inputID"), manual)
                self.assertEqual(manual_terminal.get("type"), "session.compaction.ended")
                prior = self.checkpoint(sid)
                self.exchange_history(sid, "R05_ROUTE_AUTO")
                self.provider.mode = "context-once"
                self.provider.marker = "R05_AUTO_" + uuid.uuid4().hex
                auto_start = len(self.provider.requests)
                auto_event_start = self.latest_event_seq(sid)
                self.prompt(sid, self.provider.marker)
                auto_started, auto_terminal = self.compaction_lifecycle(sid, reason="auto", after_seq=auto_event_start)
                self.assertNotIn("inputID", auto_started.get("data", {}))
                self.assertEqual(auto_terminal.get("type"), "session.compaction.ended")
                if endpoint == "trigger":
                    self.assertTrue(any(any(item.get("type") == "compaction_trigger" for item in row["body"].get("input", []) if isinstance(item, dict)) for row in self.provider.requests[auto_start:]))
                else:
                    self.assertTrue(any(row["path"].endswith("/responses/compact") for row in self.provider.requests[auto_start:]))
                self.assertEqual(self.checkpoint(sid)[:-1], prior)
                before_continue = len(self.provider.requests)
                self.prompt(sid, "R05 continue after automatic compaction")
                continued = json.dumps(self.provider.requests[before_continue:])
                self.assertIn("terminal-cipher", continued)

    def test_rt_r05_manual_and_automatic_cancellation_continue_from_checkpoint_on_both_routes(self):
        for route in ("openai-responses", "xai-responses"):
            for reason in ("manual", "auto"):
                with self.subTest(route=route, reason=reason):
                    if self.server:
                        self.server.close()
                    self.provider.close()
                    self.provider = Provider()
                    self.server = None
                    self.start(route)
                    sid = self.create()
                    self.prompt(sid, "R05 cancellation baseline")
                    self.compact(sid)
                    prior = self.checkpoint(sid)
                    self.exchange_history(sid, f"R05_{reason.upper()}_CANCEL")
                    self.provider.hold_compaction = True
                    event_start = self.latest_event_seq(sid)
                    if reason == "manual":
                        item = "R05_MANUAL_CANCEL_" + uuid.uuid4().hex
                        worker = threading.Thread(target=lambda: self.server.command("session.compact", sessionID=sid, itemID=item, delivery="steer"), daemon=True)
                        worker.start()
                    else:
                        item = "R05_AUTO_CANCEL_" + uuid.uuid4().hex
                        self.provider.mode = "context-once"
                        self.provider.marker = item
                        worker = threading.Thread(target=lambda: self.prompt(sid, item), daemon=True)
                        worker.start()
                    self.assertTrue(self.provider.entered.wait(10))
                    held_requests = len(self.provider.requests)
                    self.server.command("session.interrupt", sessionID=sid, awaitSettlement=True)
                    self.server.command("session.awaitIdle", sessionID=sid)
                    self.provider.release.set()
                    worker.join(10)
                    self.assertFalse(worker.is_alive())
                    started, terminal = self.compaction_lifecycle(sid, item=item if reason == "manual" else None, reason=reason, after_seq=event_start)
                    self.assertEqual(terminal.get("type"), "session.compaction.failed")
                    self.assertEqual(terminal.get("data", {}).get("error", {}).get("type"), "aborted" if reason == "manual" else "compaction.interrupted")
                    self.assertEqual(len(self.provider.requests), held_requests)
                    self.assertEqual(started.get("data", {}).get("reason"), reason)
                    if reason == "manual":
                        self.assertEqual(started.get("data", {}).get("inputID"), item)
                    else:
                        self.assertNotIn("inputID", started.get("data", {}))
                    self.assertEqual(self.checkpoint(sid), prior)
                    self.provider.hold_compaction = False
                    self.provider.mode = "success"
                    self.provider.marker = None
                    before_continue = len(self.provider.requests)
                    self.prompt(sid, "R05 continue after cancelled compaction")
                    self.assertIn("terminal-cipher", json.dumps(self.provider.requests[before_continue:]))



if __name__ == "__main__":
    unittest.main()
