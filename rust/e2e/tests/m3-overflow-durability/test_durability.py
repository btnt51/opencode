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
RECOVERED_USAGE = {"input_tokens": 24, "output_tokens": 7, "total_tokens": 31,
                   "input_tokens_details": {"cached_tokens": 5},
                   "output_tokens_details": {"reasoning_tokens": 3}, "cost": 0.004}


class Provider:
    def __init__(self):
        self.requests = []
        self.markers = set()
        self.rejected_markers = set()
        self.fail_compaction = False
        self.hold_primary = False
        self.partial_marker = None
        self.zero_cost_next = False
        self.recovery_mode = False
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
                marker = next((value for value in owner.markers if value in wire and value not in owner.rejected_markers), None)
                marker = marker or next((value for value in owner.markers if value in wire), None)
                overflow = marker and marker not in owner.rejected_markers
                if owner.zero_cost_next and not compact:
                    usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "cost": 0}
                    owner.zero_cost_next = False
                elif resumed and owner.hold_primary:
                    usage = None
                elif owner.omit_usage:
                    usage = None
                elif resumed and owner.recovery_mode:
                    usage = RECOVERED_USAGE
                elif resumed:
                    usage = PRIMARY_USAGE
                else:
                    usage = {"input_tokens": 10, "output_tokens": 4, "total_tokens": 14, "cost": 0.001}
                reported_usage = None if (compact and owner.fail_compaction) or overflow else COMPACTION_USAGE if compact else usage
                with owner.lock:
                    owner.requests.append({"path": self.path, "body": body, "compact": compact, "resumed": resumed,
                                           "marker": marker, "reported_usage": reported_usage,
                                           "partial_sent": False, "completed": False})
                    request_row = owner.requests[-1]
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
                if overflow:
                    owner.rejected_markers.add(marker)
                    data = b'{"error":{"code":"context_length_exceeded","message":"fixture overflow"}}'
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                answer = "DURABILITY_ANSWER_RECOVERED" if resumed else "DURABILITY_BASELINE_ANSWER"
                item = {"id": f"durability-answer-{len(owner.requests)}", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": answer, "annotations": []}]}
                events = [
                    {"type": "response.created", "response": {"id": "durability-primary", "status": "in_progress"}},
                    {"type": "response.output_item.added", "output_index": 0, "item": {"id": item["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                    {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": ""}},
                    {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": item["id"], "delta": answer},
                    {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "text": answer},
                    {"type": "response.content_part.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": item["content"][0]},
                    {"type": "response.output_item.done", "output_index": 0, "item": item},
                    {"type": "response.completed", "response": {"id": "durability-primary", "status": "completed", "output": [item], **({"usage": usage} if usage is not None else {})}},
                ]
                if resumed and owner.hold_primary:
                    events[3]["delta"] = owner.partial_marker
                    initial = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events[:4])
                    trailing = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events[4:])
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(initial)
                    self.wfile.flush()
                    request_row["partial_sent"] = True
                    owner.entered.set()
                    owner.release.wait(20)
                    try:
                        self.wfile.write(trailing)
                        self.wfile.flush()
                        request_row["completed"] = True
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                    return
                self.events(events)
                request_row["completed"] = True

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
    def usage_vector(message):
        usage = message["usage"]
        return [usage["inputTokens"], usage["outputTokens"], usage.get("cacheReadInputTokens", 0),
                usage.get("reasoningTokens", 0), usage["totalTokens"], usage["nonCachedInputTokens"]]

    @staticmethod
    def assistant_receipts(history):
        return [message for message in history["messages"] if message.get("role") == "assistant"]

    @staticmethod
    def event_identities(events):
        return [(event.get("id"), event.get("data"), event.get("durable", {}).get("seq"))
                for event in events if event.get("type") != "log.synced" and isinstance(event.get("durable", {}).get("seq"), int)]

    @staticmethod
    def receipt_prefix(history):
        return [(message.get("id"), message.get("role"), message.get("type"), message.get("status"),
                 message.get("usage"), message.get("cost"), message.get("tokens"), message.get("native"), message.get("model"))
                for message in history["messages"] if message.get("role") == "assistant" or message.get("type") == "compaction"]

    @staticmethod
    def carries_checkpoint(request):
        return any(item.get("type") == "compaction" and item.get("id") == "durability-checkpoint"
                   and item.get("encrypted_content") == "durability-cipher"
                   for item in request["body"].get("input", []) if isinstance(item, dict))

    @staticmethod
    def add_tokens(left, right):
        return {"input": left["input"] + right["input"], "output": left["output"] + right["output"],
                "reasoning": left["reasoning"] + right["reasoning"],
                "cache": {"read": left["cache"]["read"] + right["cache"]["read"],
                          "write": left["cache"]["write"] + right["cache"]["write"]}}

    def test_du_r01_r02_overflow_usage_checkpoint_and_resumed_answer(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_BASELINE_" + "b" * 500)
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_BASELINE_TOTALS_" + "c" * 100)
        baseline = self.observations(sid)[-1]
        self.assertEqual({"input": 10, "output": 4, "reasoning": 0, "cache": {"read": 0, "write": 0}}, baseline.get("tokens"))
        self.assertAlmostEqual(0.001, baseline.get("cost"), delta=0.000001)
        self.provider.omit_usage = False
        marker = "DU_R_OVERFLOW_" + uuid.uuid4().hex
        self.provider.markers.add(marker)
        item = self.prompt(sid, marker)
        history = self.server.command("session.history", sessionID=sid)
        messages = history["messages"]
        self.assertEqual("completed", history.get("lastExecution", {}).get("status"))
        self.assertEqual(1, sum(message.get("itemID") == item for message in messages))
        answers = self.assistant_receipts(history)
        self.assertEqual([10, 4, 0, 0, 14, 10], self.usage_vector(answers[0]))
        self.assertEqual(0.001, answers[0]["usage"].get("cost"))
        resumed_receipt = next(message for message in answers if "DURABILITY_ANSWER_RECOVERED" in json.dumps(message))
        self.assertEqual([20, 6, 4, 2, 26, 16], self.usage_vector(resumed_receipt))
        self.assertEqual(0.002, resumed_receipt["usage"].get("cost"))
        self.assertNotEqual(answers[-2].get("id"), resumed_receipt.get("id"))
        resumed = next(request for request in self.provider.requests if request["resumed"])
        self.assertEqual("durability-fixture", resumed["body"].get("model"))
        self.assertEqual(PRIMARY_USAGE, resumed.get("reported_usage"))
        self.assertEqual(COMPACTION_USAGE, next(request for request in self.provider.requests if request["compact"]).get("reported_usage"))
        checkpoint = next(message for message in messages if message.get("type") == "compaction" and message.get("status") == "completed")
        self.assertTrue(checkpoint.get("model", {}).get("id"))
        self.assertTrue(checkpoint.get("model", {}).get("providerID"))
        self.assertEqual(checkpoint["model"]["id"], resumed["body"].get("model"))
        self.assertEqual({"input": 28, "output": 5, "reasoning": 3, "cache": {"read": 10, "write": 2}}, checkpoint.get("tokens"))
        self.assertEqual(0.0125, checkpoint.get("cost"))
        auto = [event for event in self.server.log(sid) if event.get("type", "").startswith("session.compaction.") and event.get("data", {}).get("reason") == "auto"]
        terminal = next(event for event in auto if event.get("type") == "session.compaction.ended")
        self.assertEqual(checkpoint.get("tokens"), terminal.get("data", {}).get("tokens"))
        self.assertEqual(checkpoint.get("cost"), terminal.get("data", {}).get("cost"))
        self.assertEqual("durability-checkpoint", next(x["id"] for x in resumed["body"].get("input", []) if isinstance(x, dict) and x.get("type") == "compaction"))
        self.assertEqual(1, sum(request["compact"] for request in self.provider.requests))
        self.assertEqual(1, sum(event.get("type") == "session.compaction.ended" for event in auto))
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_UNPRICED_TOTALS_OBSERVATION")
        totals = self.observations(sid)[-1]
        added = {"input": 44, "output": 9, "reasoning": 5, "cache": {"read": 14, "write": 2}}
        self.assertEqual(self.add_tokens(baseline["tokens"], added), totals.get("tokens"))
        self.assertAlmostEqual(baseline["cost"] + 0.0125 + 0.002, totals.get("cost"), delta=0.000001)

    def test_du_r03_receipts_survive_two_reopens_and_unpriced_preparation(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_BASELINE_" + "b" * 500)
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_BASELINE_TOTALS_" + "c" * 100)
        baseline = self.observations(sid)[-1]
        self.assertEqual({"input": 10, "output": 4, "reasoning": 0, "cache": {"read": 0, "write": 0}}, baseline.get("tokens"))
        self.assertAlmostEqual(0.001, baseline.get("cost"), delta=0.000001)
        self.provider.omit_usage = False
        marker = "DU_R_OVERFLOW_" + uuid.uuid4().hex
        self.provider.markers.add(marker)
        self.prompt(sid, marker)
        original = self.server.command("session.history", sessionID=sid)["messages"]
        receipts = [message for message in original if message.get("type") == "compaction" and message.get("status") == "completed"]
        self.assertEqual(1, len(receipts))
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_UNPRICED_PREPARATION_" + uuid.uuid4().hex)
        prior_totals = self.observations(sid)[-1]
        self.assertEqual(self.add_tokens(baseline["tokens"], {"input": 44, "output": 9, "reasoning": 5,
                                                               "cache": {"read": 14, "write": 2}}), prior_totals.get("tokens"))
        self.assertAlmostEqual(baseline["cost"] + 0.0125 + 0.002, prior_totals["cost"], delta=0.000001)
        prior_history = self.server.command("session.history", sessionID=sid)
        prior_receipts = self.receipt_prefix(prior_history)
        prior_events = self.event_identities(self.server.log(sid))
        request_count = len(self.provider.requests)
        for reopen in range(2):
            self.server.close()
            self.server = None
            instruction = "DU_R_CURRENT_INSTRUCTIONS_" + uuid.uuid4().hex
            (self.root / "location" / "AGENTS.md").write_text(instruction)
            self.provider.zero_cost_next = reopen == 0
            self.provider.omit_usage = reopen == 1
            self.start()
            request_count = len(self.provider.requests)
            self.prompt(sid, "DU_R_UNPRICED_PREPARATION_" + uuid.uuid4().hex)
            current_result = self.server.command("session.history", sessionID=sid)
            current = current_result["messages"]
            self.assertEqual(receipts, [message for message in current if message.get("type") == "compaction" and message.get("status") == "completed"])
            self.assertEqual(1, sum(request["compact"] for request in self.provider.requests))
            new_requests = self.provider.requests[request_count:]
            self.assertTrue(any(instruction in json.dumps(request["body"]) and self.carries_checkpoint(request) for request in new_requests if not request["compact"]))
            current_prefix = self.receipt_prefix(current_result)
            self.assertEqual(prior_receipts, current_prefix[:len(prior_receipts)])
            reopened_checkpoint = next(message for message in current if message.get("type") == "compaction" and message.get("status") == "completed")
            latest_assistant = self.assistant_receipts(current_result)[-1]
            latest_provider = next(request for request in reversed(new_requests) if not request["compact"])
            self.assertTrue(reopened_checkpoint.get("model", {}).get("id"))
            self.assertTrue(reopened_checkpoint.get("model", {}).get("providerID"))
            self.assertEqual(reopened_checkpoint["model"]["id"], latest_provider["body"].get("model"))
            if reopen == 0:
                self.assertEqual([0, 0, 0, 0, 0, 0], self.usage_vector(latest_assistant))
                self.assertIn("cost", latest_assistant["usage"])
                self.assertEqual(0, latest_assistant["usage"].get("cost"))
                self.assertEqual({"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "cost": 0}, latest_provider.get("reported_usage"))
            else:
                self.assertNotIn("usage", latest_assistant)
                self.assertNotIn("cost", latest_assistant)
                self.assertIsNone(latest_provider.get("reported_usage"))
            durable_events = self.event_identities(self.server.log(sid))
            self.assertEqual(prior_events, durable_events[:len(prior_events)])
            current_totals = self.observations(sid)[-1]
            self.assertEqual(prior_totals.get("tokens"), current_totals.get("tokens"))
            self.assertEqual(prior_totals.get("cost"), current_totals.get("cost"))
            prior_receipts = current_prefix
            prior_events = durable_events

    def test_du_r04_recovery_keeps_checkpoint_and_discards_partial_output(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_BASELINE_" + "b" * 500)
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_CRASH_BASELINE_TOTALS_" + "c" * 100)
        baseline = self.observations(sid)[-1]
        self.assertEqual({"input": 10, "output": 4, "reasoning": 0, "cache": {"read": 0, "write": 0}}, baseline.get("tokens"))
        self.assertAlmostEqual(0.001, baseline.get("cost"), delta=0.000001)
        self.provider.omit_usage = False
        marker = "DU_R_CRASH_" + uuid.uuid4().hex
        partial = "DU_R_PARTIAL_PREKILL_" + uuid.uuid4().hex
        self.provider.markers.add(marker)
        self.provider.partial_marker = partial
        self.provider.hold_primary = True
        item = "user-" + uuid.uuid4().hex
        history_before_attempt = self.server.command("session.history", sessionID=sid)
        prior_assistant_ids = {message.get("id") for message in self.assistant_receipts(history_before_attempt)}
        self.server.command("session.prompt", sessionID=sid, itemID=item, text=marker)
        self.assertTrue(self.provider.entered.wait(20))
        held_request = next(request for request in self.provider.requests if request.get("resumed") and request.get("marker") == marker)
        self.assertTrue(held_request.get("partial_sent"))
        self.assertFalse(held_request.get("completed"))
        self.assertIsNone(held_request.get("reported_usage"))
        before_kill_result = self.server.command("session.history", sessionID=sid)
        before_kill = before_kill_result["messages"]
        prior_checkpoints = [message for message in before_kill if message.get("type") == "compaction" and message.get("status") == "completed"]
        self.assertEqual(1, len(prior_checkpoints))
        prior_assistants = [(message.get("id"), message.get("usage"), message.get("cost"), message.get("content"))
                            for message in self.assistant_receipts(before_kill_result) if message.get("usage")]
        auto_ended = next(event for event in self.server.log(sid) if event.get("type") == "session.compaction.ended" and event.get("data", {}).get("reason") == "auto")
        self.assertEqual(prior_checkpoints[0].get("tokens"), auto_ended.get("data", {}).get("tokens"))
        self.assertEqual(prior_checkpoints[0].get("cost"), auto_ended.get("data", {}).get("cost"))
        self.assertTrue(prior_checkpoints[0].get("model", {}).get("id"))
        self.assertTrue(prior_checkpoints[0].get("model", {}).get("providerID"))
        partial_records = [message for message in before_kill if partial in json.dumps(message)]
        self.assertFalse(any(message.get("usage") or message.get("finish") == "stop" for message in partial_records))
        incomplete_attempts = [message for message in self.assistant_receipts(before_kill_result) if message.get("id") not in prior_assistant_ids]
        self.assertFalse(any(message.get("usage") or message.get("cost") or message.get("finish") == "stop" for message in incomplete_attempts))
        self.assertTrue(self.carries_checkpoint(held_request))
        self.server.kill()
        self.server = None
        self.provider.hold_primary = False
        self.provider.recovery_mode = True
        self.start()
        result = self.server.command("session.history", sessionID=sid)
        self.assertTrue(any(message.get("type") == "compaction" and message.get("status") == "completed" for message in result["messages"]))
        self.server.command("session.awaitIdle", sessionID=sid)
        final = self.server.command("session.history", sessionID=sid)
        recovered_receipt = next(message for message in self.assistant_receipts(final) if "DURABILITY_ANSWER_RECOVERED" in json.dumps(message))
        self.assertEqual([24, 7, 5, 3, 31, 19], self.usage_vector(recovered_receipt))
        self.assertEqual(0.004, recovered_receipt["usage"].get("cost"))
        self.assertNotIn(partial, json.dumps([message for message in self.assistant_receipts(final) if message.get("usage")]))
        self.assertEqual(prior_assistants, [(message.get("id"), message.get("usage"), message.get("cost"), message.get("content"))
                                            for message in self.assistant_receipts(final) if message.get("usage")][:len(prior_assistants)])
        self.assertEqual(prior_checkpoints, [message for message in final["messages"] if message.get("type") == "compaction" and message.get("status") == "completed"])
        self.assertEqual(1, sum(request["compact"] for request in self.provider.requests))
        self.assertEqual(1, sum(message.get("itemID") == item for message in final["messages"]))
        recovered_requests = [request for request in self.provider.requests if request.get("resumed") and request.get("marker") == marker]
        self.assertEqual(2, len(recovered_requests))
        self.assertTrue(all(self.carries_checkpoint(request) for request in recovered_requests))
        self.assertEqual(prior_checkpoints[0]["model"]["id"], recovered_requests[-1]["body"].get("model"))
        self.assertEqual(RECOVERED_USAGE, recovered_requests[-1].get("reported_usage"))
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_CRASH_TOTALS_OBSERVATION")
        totals = self.observations(sid)[-1]
        self.assertEqual(self.add_tokens(baseline["tokens"], {"input": 47, "output": 9, "reasoning": 6,
                                                               "cache": {"read": 15, "write": 2}}), totals.get("tokens"))
        self.assertAlmostEqual(baseline["cost"] + 0.0125 + 0.004, totals.get("cost"), delta=0.000001)

    def test_du_r05_failed_automatic_compaction_keeps_previous_checkpoint(self):
        self.start()
        sid = self.create()
        self.prompt(sid, "DU_R_GOOD_CHECKPOINT_BASELINE_" + "b" * 500)
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_GOOD_CHECKPOINT_TOTALS")
        good_baseline = self.observations(sid)[-1]
        self.provider.omit_usage = False
        good_marker = "DU_R_GOOD_OVERFLOW_" + uuid.uuid4().hex
        self.provider.markers.add(good_marker)
        self.prompt(sid, good_marker)
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_FAILURE_BASELINE_TOTALS")
        baseline = self.observations(sid)[-1]
        self.assertEqual({"input": 54, "output": 13, "reasoning": 5, "cache": {"read": 14, "write": 2}}, baseline.get("tokens"))
        self.assertAlmostEqual(0.0155, baseline.get("cost"), delta=0.000001)
        before_history = self.server.command("session.history", sessionID=sid)
        prior_checkpoints = [message for message in before_history["messages"] if message.get("type") == "compaction" and message.get("status") == "completed"]
        self.assertEqual(1, len(prior_checkpoints))
        prior_receipts = self.receipt_prefix(before_history)
        prior_events = self.event_identities(self.server.log(sid))
        failed_marker = "DU_R_FAILED_COMPACTION_" + uuid.uuid4().hex
        self.provider.markers.add(failed_marker)
        self.provider.fail_compaction = True
        self.provider.omit_usage = False
        item = "user-" + uuid.uuid4().hex
        failure_request_count = len(self.provider.requests)
        self.server.command("session.prompt", sessionID=sid, itemID=item, text=failed_marker)
        self.server.command("session.awaitIdle", sessionID=sid)
        events_after_prompt = [event for event in self.server.log(sid) if event.get("durable", {}).get("seq", 0) > max((row[2] for row in prior_events), default=0)]
        failures = [event for event in events_after_prompt if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("reason") == "auto" and event.get("data", {}).get("sessionID") == sid]
        self.assertEqual(1, len(failures))
        started = [event for event in events_after_prompt if event.get("type") == "session.compaction.started" and event.get("data", {}).get("reason") == "auto" and event.get("data", {}).get("sessionID") == sid]
        delivered = [event for event in events_after_prompt if event.get("type") == "session.inbox.delivered" and event.get("data", {}).get("inboxID") == item]
        self.assertEqual(1, len(started))
        self.assertEqual(1, len(delivered))
        self.assertLess(delivered[0].get("durable", {}).get("seq", 0), started[0].get("durable", {}).get("seq", 0))
        self.assertLess(started[0].get("durable", {}).get("seq", 0), failures[0].get("durable", {}).get("seq", 0))
        rejected = next(request for request in self.provider.requests if request.get("marker") == failed_marker and not request["compact"])
        self.assertTrue(rejected["resumed"])
        self.assertTrue(self.carries_checkpoint(rejected))
        self.assertFalse(rejected["reported_usage"])
        failed_compaction = next(request for request in self.provider.requests[failure_request_count:] if request.get("compact"))
        self.assertIsNone(failed_compaction.get("reported_usage"))
        failed_history = self.server.command("session.history", sessionID=sid)
        before = failed_history["messages"]
        self.assertEqual(1, sum(message.get("itemID") == item for message in before))
        self.assertEqual(prior_checkpoints, [message for message in before if message.get("type") == "compaction" and message.get("status") == "completed"])
        self.assertEqual(self.add_tokens(good_baseline["tokens"], {"input": 44, "output": 9, "reasoning": 5,
                                                                   "cache": {"read": 14, "write": 2}}), baseline.get("tokens"))
        self.assertAlmostEqual(good_baseline["cost"] + 0.0125 + 0.002, baseline["cost"], delta=0.000001)
        failure_receipts = self.receipt_prefix(failed_history)
        self.assertEqual(prior_receipts, failure_receipts[:len(prior_receipts)])
        new_receipts = failure_receipts[len(prior_receipts):]
        self.assertEqual(1, len(new_receipts))
        failed_receipt = next(message for message in before if message.get("type") == "compaction" and message.get("status") == "failed")
        self.assertEqual(new_receipts[0][0], failed_receipt.get("id"))
        self.assertNotIn("tokens", failed_receipt)
        self.assertNotIn("cost", failed_receipt)
        self.assertNotIn("native", failed_receipt)
        self.assertEqual(baseline["tokens"], self.observations(sid)[-1]["tokens"])
        self.assertEqual(baseline["cost"], self.observations(sid)[-1]["cost"])
        settled_events = self.event_identities(self.server.log(sid))
        self.server.close()
        self.server = None
        instruction = "DU_R_FAILURE_CURRENT_INSTRUCTIONS_" + uuid.uuid4().hex
        (self.root / "location" / "AGENTS.md").write_text(instruction)
        self.start()
        reopened_history = self.server.command("session.history", sessionID=sid)
        self.assertEqual(failure_receipts, self.receipt_prefix(reopened_history))
        self.assertEqual(prior_checkpoints, [message for message in reopened_history["messages"] if message.get("type") == "compaction" and message.get("status") == "completed"])
        self.assertEqual(settled_events, self.event_identities(self.server.log(sid)))
        request_count = len(self.provider.requests)
        self.provider.omit_usage = True
        self.prompt(sid, "DU_R_POST_FAILURE_ORDINARY_REQUEST")
        after_history = self.server.command("session.history", sessionID=sid)
        after = after_history["messages"]
        self.assertEqual([message for message in before if message.get("type") == "compaction" and message.get("status") == "completed"],
                         [message for message in after if message.get("type") == "compaction" and message.get("status") == "completed"])
        new_requests = self.provider.requests[request_count:]
        self.assertTrue(any(instruction in json.dumps(request["body"]) and self.carries_checkpoint(request)
                            for request in new_requests if not request["compact"]))
        persisted_checkpoint = next(message for message in after if message.get("type") == "compaction" and message.get("status") == "completed")
        self.assertTrue(persisted_checkpoint.get("model", {}).get("id"))
        self.assertTrue(persisted_checkpoint.get("model", {}).get("providerID"))
        self.assertTrue(any(persisted_checkpoint["model"]["id"] == request["body"].get("model")
                            for request in new_requests if not request["compact"]))
        self.assertEqual(failure_receipts, self.receipt_prefix(after_history)[:len(failure_receipts)])
        self.assertEqual(settled_events, self.event_identities(self.server.log(sid))[:len(settled_events)])
        final_totals = self.observations(sid)[-1]
        self.assertEqual(baseline["tokens"], final_totals["tokens"])
        self.assertEqual(baseline["cost"], final_totals["cost"])
        self.assertEqual(2, sum(request["compact"] for request in self.provider.requests))

