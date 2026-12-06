"""Public durability checks for automatic overflow compaction (4-071)."""

import base64
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PLUGIN = Path(__file__).with_name("accounting-effect.ts")
COMPACTION_USAGE = {"input_tokens": 40, "output_tokens": 8, "total_tokens": 48,
                    "input_tokens_details": {"cached_tokens": 10, "cache_write_tokens": 2},
                    "output_tokens_details": {"reasoning_tokens": 3}, "cost": 0.0125}
PRIMARY_USAGE = {"input_tokens": 20, "output_tokens": 6, "total_tokens": 26,
                 "input_tokens_details": {"cached_tokens": 4},
                 "output_tokens_details": {"reasoning_tokens": 2}, "cost": 0.002}


class Provider:
    def __init__(self):
        self.requests = []
        self.marker = None
        self.fail_compaction = False
        self.hold_primary = False
        self.omit_usage = False
        self.entered = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                wire = json.dumps(body)
                trigger = any(x.get("type") == "compaction_trigger" for x in body.get("input", []) if isinstance(x, dict))
                resumed = any(x.get("type") == "compaction" for x in body.get("input", []) if isinstance(x, dict))
                compact = trigger or self.path.endswith("/responses/compact")
                with owner.lock:
                    owner.requests.append({"path": self.path, "body": body, "compact": compact, "resumed": resumed})
                if compact and owner.fail_compaction:
                    data = b'{"error":{"code":"server_error","message":"fixture failure"}}'
                    self.send_response(503)
                    self.send_header("x-should-retry", "false")
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if compact:
                    checkpoint = {"type": "compaction", "id": "durability-checkpoint", "encrypted_content": "durability-cipher"}
                    if self.path.endswith("/responses/compact"):
                        data = json.dumps({"object": "response.compaction", "output": [checkpoint], "usage": COMPACTION_USAGE}).encode()
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                        return
                    response = {"id": "durability-compact", "status": "completed", "output": [checkpoint], "usage": COMPACTION_USAGE}
                    self.events([{"type": "response.completed", "response": response}])
                    return
                if owner.marker and owner.marker in wire and not resumed:
                    data = b'{"error":{"code":"context_length_exceeded","message":"fixture overflow"}}'
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                answer = "DURABILITY_ANSWER_RECOVERED" if resumed else "DURABILITY_BASELINE_ANSWER"
                usage = None if owner.omit_usage else (PRIMARY_USAGE if resumed else {"input_tokens": 10, "output_tokens": 4, "total_tokens": 14, "cost": 0.001})
                item = {"id": "durability-answer", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": answer, "annotations": []}]}
                events = [
                    {"type": "response.created", "response": {"id": "durability-primary", "status": "in_progress"}},
                    {"type": "response.output_item.added", "output_index": 0, "item": {"id": item["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                    {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": ""}},
                    {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": item["id"], "delta": answer},
                    {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "text": answer},
                    {"type": "response.content_part.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": item["content"][0]},
                    {"type": "response.output_item.done", "output_index": 0, "item": item},
                    {"type": "response.completed", "response": {"id": "durability-primary", "status": "completed", "output": [item], **({"usage": usage} if usage else {})}},
                ]
                if resumed and owner.hold_primary:
                    initial = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events[:4])
                    trailing = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events[4:])
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(initial)
                    self.wfile.flush()
                    owner.entered.set()
                    owner.release.wait(20)
                    try:
                        self.wfile.write(trailing)
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                    return
                self.events(events)

            def events(self, events, close=True):
                data = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                self.wfile.flush()
                if not close:
                    self.close_connection = True

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()


class Server:
    def __init__(self, root, provider, *, route="openai-responses", plugin=True):
        self.root = Path(root)
        self.profile, self.directory = self.root / "profile", self.root / "location"
        self.profile.mkdir(parents=True, exist_ok=True)
        self.directory.mkdir(parents=True, exist_ok=True)
        for name in ("home", "config", "data", "state"):
            (self.profile / name).mkdir(parents=True, exist_ok=True)
        self.db = self.profile / "state.sqlite"
        self.token = "overflow_durability_" + uuid.uuid4().hex
        self.observations = self.directory / "observations.jsonl"
        (self.directory / ".durability-config.json").write_text(json.dumps({"observations": str(self.observations)}))
        env = os.environ.copy()
        env.update({"OPENCODE_RUST_HTTP_TOKEN": self.token, "OPENCODE_TEST_HOME": str(self.profile / "home"),
                    "XDG_CONFIG_HOME": str(self.profile / "config"), "XDG_DATA_HOME": str(self.profile / "data"),
                    "XDG_STATE_HOME": str(self.profile / "state")})
        env.pop("OPENROUTER_API_KEY", None)
        args = [os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db), "--directory", str(self.directory),
                "--base-url", provider.url, "--model", "durability-fixture", "--model-route", route,
                "--bun", os.environ["OPENCODE_BUN"], "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0",
                "--step-accounting", "logical", "--instructions", "v2", "--tool-policy", "none", "--tui-compat", "on",
                "--restart-recovery", "managed"]
        if plugin:
            modules = self.root / "node_modules"
            (modules / "@opencode").mkdir(parents=True, exist_ok=True)
            for name, key in (("@opencode/plugin", "OPENCODE_TEST_PLUGIN_ROOT"), ("effect", "OPENCODE_TEST_EFFECT_ROOT")):
                target = modules / name
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.symlink_to(os.environ[key], target_is_directory=True)
            fixture = self.root / "fixtures" / PLUGIN.name
            fixture.parent.mkdir(exist_ok=True)
            shutil.copyfile(PLUGIN, fixture)
            args.extend(["--plugin-mode", "effect", "--plugin", str(fixture)])
        self.process = subprocess.Popen(args, cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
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
        rid = "durability-" + uuid.uuid4().hex
        request = urllib.request.Request(self.base + "/experimental/m2/command",
            data=json.dumps({"id": rid, "op": op, **fields}).encode(), method="POST",
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read())
        if result.get("id") != rid or result.get("ok") is not True:
            raise AssertionError("public command did not succeed")
        return result["result"]

    def log(self, sid):
        auth = base64.b64encode(("opencode:" + self.token).encode()).decode()
        request = urllib.request.Request(self.base + f"/api/experimental/session/{sid}/log?follow=false",
                                         headers={"Authorization": "Basic " + auth})
        with urllib.request.urlopen(request, timeout=20) as response:
            return [json.loads(line[5:].strip()) for line in response.read().decode().splitlines() if line.startswith("data:")]

    def close(self):
        if self.process.poll() is None:
            try:
                self.command("close")
                self.process.wait(timeout=10)
            except Exception:
                self.process.send_signal(signal.SIGTERM)
                self.process.wait(timeout=5)
        if self.process.stdout and not self.process.stdout.closed:
            self.process.stdout.close()

    def kill(self):
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGKILL)
            self.process.wait(timeout=10)
        if self.process.stdout and not self.process.stdout.closed:
            self.process.stdout.close()


class OverflowDurabilityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="m3-overflow-durability-")
        self.root = Path(self.temporary.name)
        self.provider = Provider()
        self.server = None

    def tearDown(self):
        self.provider.release.set()
        if self.server:
            self.server.close()
        self.provider.close()
        self.temporary.cleanup()

    def start(self, *, plugin=True, route="openai-responses"):
        self.server = Server(self.root, self.provider, route=route, plugin=plugin)

    def observations(self, sid):
        path = self.root / "location" / "observations.jsonl"
        if not path.exists():
            return []
        return [row for line in path.read_text().splitlines() if line for row in [json.loads(line)] if row.get("sessionID") == sid]

    def create(self):
        sid = "durability-" + uuid.uuid4().hex
        self.server.command("session.create", sessionID=sid)
        return sid

    def prompt(self, sid, text):
        item = "user-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=sid, itemID=item, text=text)
        self.server.command("session.awaitIdle", sessionID=sid)
        return item

    @staticmethod
    def normalized(usage):
        details = usage.get("input_tokens_details", {})
        output = usage.get("output_tokens_details", {})
        input_count = usage.get("input_tokens", 0)
        output_count = usage.get("output_tokens", 0)
        return {"input": input_count - details.get("cached_tokens", 0) - details.get("cache_write_tokens", 0),
                "output": output_count - output.get("reasoning_tokens", 0),
                "reasoning": output.get("reasoning_tokens", 0),
                "cache": {"read": details.get("cached_tokens", 0), "write": details.get("cache_write_tokens", 0)}}

    def test_du_r01_r02_overflow_usage_checkpoint_and_resumed_answer(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_BASELINE_" + "b" * 500)
        marker = "DU_R_OVERFLOW_" + uuid.uuid4().hex
        self.provider.marker = marker
        item = self.prompt(sid, marker)
        history = self.server.command("session.history", sessionID=sid)
        messages = history["messages"]
        self.assertEqual("completed", history.get("lastExecution", {}).get("status"))
        self.assertEqual(1, sum(message.get("itemID") == item for message in messages))
        self.assertTrue(any(message.get("role") == "assistant" and "DURABILITY_ANSWER_RECOVERED" in json.dumps(message) for message in messages))
        resumed = next(request for request in self.provider.requests if request["resumed"])
        checkpoint = next(message for message in messages if message.get("type") == "compaction" and message.get("status") == "completed")
        self.assertEqual({"input": 28, "output": 5, "reasoning": 3, "cache": {"read": 10, "write": 2}}, checkpoint.get("tokens"))
        self.assertEqual(0.0125, checkpoint.get("cost"))
        self.assertEqual({"input": 16, "output": 4, "reasoning": 2, "cache": {"read": 4, "write": 0}}, self.normalized(PRIMARY_USAGE))
        self.assertEqual("durability-checkpoint", next(x["id"] for x in resumed["body"].get("input", []) if isinstance(x, dict) and x.get("type") == "compaction"))
        self.assertEqual(1, sum(request["compact"] for request in self.provider.requests))
        auto = [event for event in self.server.log(sid) if event.get("type", "").startswith("session.compaction.") and event.get("data", {}).get("reason") == "auto"]
        self.assertEqual(1, sum(event.get("type") == "session.compaction.ended" for event in auto))
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_UNPRICED_TOTALS_OBSERVATION")
        totals = self.observations(sid)[-1]
        self.assertEqual({"input": 54, "output": 13, "reasoning": 5, "cache": {"read": 14, "write": 2}}, totals.get("tokens"))
        self.assertEqual(0.0155, totals.get("cost"))

    def test_du_r03_receipts_survive_two_reopens_and_unpriced_preparation(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_BASELINE_" + "b" * 500)
        self.provider.marker = "DU_R_OVERFLOW_" + uuid.uuid4().hex
        self.prompt(sid, self.provider.marker)
        original = self.server.command("session.history", sessionID=sid)["messages"]
        receipts = [message for message in original if message.get("type") == "compaction" and message.get("status") == "completed"]
        self.assertEqual(1, len(receipts))
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_UNPRICED_PREPARATION_" + uuid.uuid4().hex)
        prior_totals = self.observations(sid)[-1]
        for _ in range(2):
            self.server.close()
            self.server = None
            self.provider.omit_usage = True
            self.start()
            self.prompt(sid, "DU_R_UNPRICED_PREPARATION_" + uuid.uuid4().hex)
            current = self.server.command("session.history", sessionID=sid)["messages"]
            self.assertEqual(receipts, [message for message in current if message.get("type") == "compaction" and message.get("status") == "completed"])
            self.assertEqual(1, sum(request["compact"] for request in self.provider.requests))
            current_totals = self.observations(sid)[-1]
            self.assertEqual(prior_totals.get("tokens"), current_totals.get("tokens"))
            self.assertEqual(prior_totals.get("cost"), current_totals.get("cost"))

    def test_du_r04_recovery_keeps_checkpoint_and_discards_partial_output(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_BASELINE_" + "b" * 500)
        self.provider.marker = "DU_R_CRASH_" + uuid.uuid4().hex
        self.provider.hold_primary = True
        item = "user-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=sid, itemID=item, text=self.provider.marker)
        self.assertTrue(self.provider.entered.wait(20))
        before_kill = self.server.command("session.history", sessionID=sid)["messages"]
        prior_checkpoints = [message for message in before_kill if message.get("type") == "compaction" and message.get("status") == "completed"]
        self.assertEqual(1, len(prior_checkpoints))
        self.assertFalse(any(message.get("role") == "assistant" and "DURABILITY_ANSWER_RECOVERED" in json.dumps(message) for message in before_kill))
        self.server.kill()
        self.server = None
        self.provider.hold_primary = False
        self.start()
        result = self.server.command("session.history", sessionID=sid)
        self.assertTrue(any(message.get("type") == "compaction" and message.get("status") == "completed" for message in result["messages"]))
        self.server.command("session.awaitIdle", sessionID=sid)
        final = self.server.command("session.history", sessionID=sid)
        self.assertTrue(any("DURABILITY_ANSWER_RECOVERED" in json.dumps(message) for message in final["messages"]))
        self.assertEqual(prior_checkpoints, [message for message in final["messages"] if message.get("type") == "compaction" and message.get("status") == "completed"])
        self.assertEqual(1, sum(request["compact"] for request in self.provider.requests))
        self.assertEqual(1, sum(message.get("itemID") == item for message in final["messages"]))

    def test_du_r05_failed_automatic_compaction_keeps_previous_checkpoint(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_GOOD_CHECKPOINT_BASELINE_" + "b" * 500)
        self.provider.marker = "DU_R_GOOD_OVERFLOW_" + uuid.uuid4().hex
        self.prompt(sid, self.provider.marker)
        self.provider.marker = "DU_R_FAILED_COMPACTION_" + uuid.uuid4().hex
        self.provider.fail_compaction = True
        item = "user-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=sid, itemID=item, text=self.provider.marker)
        self.server.command("session.awaitIdle", sessionID=sid)
        failures = [event for event in self.server.log(sid) if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("reason") == "auto"]
        self.assertTrue(failures)
        before = self.server.command("session.history", sessionID=sid)["messages"]
        self.assertEqual(1, sum(message.get("type") == "compaction" and message.get("status") == "completed" for message in before))
        self.server.close()
        self.server = None
        self.start()
        after = self.server.command("session.history", sessionID=sid)["messages"]
        self.assertEqual([message for message in before if message.get("type") == "compaction" and message.get("status") == "completed"],
                         [message for message in after if message.get("type") == "compaction" and message.get("status") == "completed"])
        self.assertEqual(2, sum(request["compact"] for request in self.provider.requests))

