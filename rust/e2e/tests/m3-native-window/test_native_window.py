"""Public HTTP/process checks for native compaction windows (4-055)."""

import base64
import json
import os
from pathlib import Path
import select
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


class Provider:
    def __init__(self):
        self.requests = []
        self.compactions = 0
        self.fail = False
        self.invalid = False
        self.hold = False
        self.entered = threading.Event()
        self.release = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                owner.requests.append({"path": self.path, "body": body})
                serialized_body = json.dumps(body)
                answer = "NW_ANSWER_POST" if any(marker in serialized_body for marker in ("second window", "continue after ", "continue under changed route", "provider failure pre-attempt marker", "invalid result pre-attempt marker", "held compaction pre-attempt marker")) else "NW_ANSWER_PRE"
                trigger = any(x.get("type") == "compaction_trigger" for x in body.get("input", []) if isinstance(x, dict))
                compact_endpoint = self.path.endswith("/responses/compact")
                if trigger or compact_endpoint:
                    owner.compactions += 1
                checkpoint = {"type": "compaction", "id": f"native-cmp-{owner.compactions}", "encrypted_content": f"native-opaque-{owner.compactions}"}
                retained = {"id": f"nw-retained-{owner.compactions}", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": f"NW_XAI_RETAINED_{owner.compactions}", "annotations": []}]}
                if trigger and owner.hold:
                    owner.entered.set()
                    owner.release.wait(6)
                if trigger and owner.fail:
                    self.send_response(503)
                    self.send_header("x-should-retry", "false")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"fixture failure"}}')
                    return
                if compact_endpoint:
                    output = [] if owner.invalid else [retained, checkpoint]
                    result = {"object": "response.compaction", "output": output}
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    data = json.dumps(result).encode()
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if self.path.endswith("/chat/completions"):
                    frames = [("data: " + json.dumps({"choices": [{"index": 0, "delta": {"role": "assistant", "content": answer}, "finish_reason": None}]}) + "\n\n").encode(), b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n', b'data: [DONE]\n\n']
                else:
                    item = {"id": "nw-msg", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": answer, "annotations": []}]}
                    output = ([] if owner.invalid else [checkpoint]) if trigger else [item]
                    response = {"id": "nw-resp", "status": "completed", "output": output}
                    if trigger:
                        events = [{"type": "response.completed", "response": response}]
                    else:
                        events = [{"type": "response.created", "response": {"id": "nw-resp", "status": "in_progress"}}, {"type": "response.output_item.added", "output_index": 0, "item": {"id": item["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}}, {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": ""}}, {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": item["id"], "delta": answer}, {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "text": answer}, {"type": "response.content_part.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": answer}}, {"type": "response.output_item.done", "output_index": 0, "item": item}, {"type": "response.completed", "response": response}]
                    frames = [("data: " + json.dumps(event) + "\n\n").encode() for event in events]
                data = b"".join(frames)
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    if not (trigger and owner.hold):
                        raise

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()


class Server:
    def __init__(self, root, provider, route, model="fixture-model"):
        self.root = Path(root)
        self.profile = self.root / "profile"
        self.directory = self.root / "location"
        self.profile.mkdir(parents=True, exist_ok=True)
        self.directory.mkdir(parents=True, exist_ok=True)
        for name in ("home", "config", "data", "state"):
            (self.profile / name).mkdir(exist_ok=True)
        self.db = self.profile / "state.sqlite"
        self.token = "native_window_" + uuid.uuid4().hex
        env = os.environ.copy()
        env.update({"OPENCODE_RUST_HTTP_TOKEN": self.token, "OPENCODE_TEST_HOME": str(self.profile / "home"), "XDG_CONFIG_HOME": str(self.profile / "config"), "XDG_DATA_HOME": str(self.profile / "data"), "XDG_STATE_HOME": str(self.profile / "state")})
        env.pop("OPENROUTER_API_KEY", None)
        args = [os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db), "--directory", str(self.directory), "--base-url", provider.url, "--model", model, "--bun", os.environ["OPENCODE_BUN"], "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--step-accounting", "logical", "--model-route", route, "--instructions", "v2", "--tool-policy", "read", "--tui-compat", "on"]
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

    def request(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method, headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def command(self, op, **fields):
        rid = "nw-" + uuid.uuid4().hex
        status, response = self.request("POST", "/experimental/m2/command", {"id": rid, "op": op, **fields})
        if status != 200 or not response or response.get("id") != rid or response.get("ok") is not True:
            raise AssertionError("public command failed")
        return response["result"]

    def log(self, sid):
        auth = base64.b64encode(("opencode:" + self.token).encode()).decode()
        req = urllib.request.Request(self.base + f"/api/experimental/session/{sid}/log?follow=false", headers={"Authorization": "Basic " + auth})
        with urllib.request.urlopen(req, timeout=15) as response:
            body = response.read().decode()
        return [json.loads(line[5:].strip()) for line in body.splitlines() if line.startswith("data:")]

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


class NativeWindowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-native-window-")
        self.root = Path(self.temp.name)
        self.provider = Provider()
        self.server = None

    def tearDown(self):
        if self.server:
            self.server.close()
        self.provider.close()
        self.temp.cleanup()

    def start(self, route="openai-responses", model="fixture-model"):
        self.server = Server(self.root, self.provider, route, model)

    def create(self, sid):
        self.assertEqual(self.server.command("session.create", sessionID=sid)["sessionID"], sid)

    def prompt(self, sid, text):
        item = "user-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=sid, itemID=item, text=text)
        self.server.command("session.awaitIdle", sessionID=sid)
        return item

    def history(self, sid):
        return self.server.command("session.history", sessionID=sid)["messages"]

    def checkpoint_parts(self, messages):
        return [part for message in messages if message.get("role") == "assistant" for part in message.get("content", []) if part.get("type") == "compaction"]

    def primary_request(self, start, marker):
        return next(request["body"] for request in self.provider.requests[start:] if marker in json.dumps(request["body"]))

    def evidence(self, case, sid, messages, events):
        target = os.environ.get("OPENCODE_NATIVE_WINDOW_EVIDENCE")
        if not target:
            return
        path = Path(target)
        if not path.is_absolute():
            raise AssertionError("evidence path must be absolute")
        observation = {
            "case": case,
            "sessionID": sid,
            "messages": [{"role": message.get("role"), "type": message.get("type"), "id": message.get("id")} for message in messages],
            "events": [{"type": event.get("type"), "id": event.get("id"), "seq": event.get("durable", {}).get("seq"), "sessionID": event.get("data", {}).get("sessionID"), "itemID": event.get("data", {}).get("itemID")} for event in events if event.get("type") != "log.synced"],
        }
        with path.open("a") as output:
            output.write(json.dumps(observation) + "\n")

    def compact(self, sid):
        item = "compact-" + uuid.uuid4().hex
        self.server.command("session.compact", sessionID=sid, itemID=item, delivery="steer")
        self.server.command("session.awaitIdle", sessionID=sid)
        return item

    def test_completed_window_event_and_history_survive_reopen(self):
        self.start()
        sid = "window-" + uuid.uuid4().hex
        self.create(sid)
        self.prompt(sid, "native window user " + "a" * 60000)
        compact_id = self.compact(sid)
        events = self.server.log(sid)
        delivery = next(e for e in events if e.get("type") == "session.inbox.delivered" and e.get("data", {}).get("inboxID") == compact_id)
        started = next(e for e in events if e.get("type") == "session.compaction.started" and e.get("data", {}).get("inputID") == compact_id)
        ended = [e for e in events if e.get("type") == "session.compaction.ended"]
        self.assertEqual(started.get("data", {}).get("reason"), "manual")
        self.assertEqual(ended[-1].get("data", {}).get("sessionID"), sid)
        self.assertEqual(ended[-1].get("data", {}).get("reason"), "manual")
        self.assertLess(delivery["durable"]["seq"], started["durable"]["seq"])
        self.assertLess(started["durable"]["seq"], ended[-1]["durable"]["seq"])
        history = self.history(sid)
        checkpoints = [m for m in history if m.get("type") == "compaction" and m.get("status") == "completed"]
        self.assertTrue(checkpoints)
        checkpoint = checkpoints[-1]
        self.assertEqual(checkpoint.get("summary"), "")
        self.assertTrue(checkpoint.get("model", {}).get("id"))
        self.assertTrue(checkpoint.get("model", {}).get("providerID"))
        self.assertTrue(checkpoint.get("native", {}).get("messages"))
        self.assertTrue(ended)
        self.assertEqual(ended[-1]["data"].get("native", {}).get("messages"), checkpoint.get("native", {}).get("messages"))
        self.assertEqual(ended[-1]["data"].get("text"), "")
        self.evidence("reopen", sid, checkpoint["native"]["messages"], [delivery, started, ended[-1]])
        durable = [e for e in events if e.get("type") != "log.synced" and isinstance(e.get("durable", {}).get("seq"), int)]
        seqs = [e["durable"]["seq"] for e in durable]
        self.assertEqual(seqs, sorted(set(seqs)))
        first = [(e.get("id"), e.get("data"), e.get("durable", {}).get("seq")) for e in durable]
        persisted_history = history
        self.server.close()
        self.server = Server(self.root, self.provider, "openai-responses")
        self.assertEqual(self.history(sid), persisted_history)
        reopened = self.server.log(sid)
        reopened_durable = [e for e in reopened if e.get("type") != "log.synced" and isinstance(e.get("durable", {}).get("seq"), int)]
        self.assertEqual(first, [(e.get("id"), e.get("data"), e.get("durable", {}).get("seq")) for e in reopened_durable])

    def test_xai_checkpoint_preserves_provider_window(self):
        self.start("xai-responses")
        sid = "xai-" + uuid.uuid4().hex
        self.create(sid)
        text = "xai window " + "b" * 60000
        user_id = self.prompt(sid, text)
        self.compact(sid)
        history = self.history(sid)
        checkpoints = [m for m in history if m.get("type") == "compaction" and m.get("status") == "completed"]
        self.assertTrue(checkpoints)
        replacement = checkpoints[-1].get("native", {}).get("messages", [])
        self.assertEqual(len(replacement), 2)
        self.assertEqual(replacement[0].get("role"), "assistant")
        self.assertEqual(replacement[0].get("content"), [{"type": "text", "text": "NW_XAI_RETAINED_1"}])
        self.assertEqual(replacement[0].get("providerMetadata", {}).get("xai", {}).get("type"), "message")
        self.assertEqual(replacement[1].get("role"), "assistant")
        self.assertEqual(replacement[1].get("content"), [{"type": "compaction", "provider": "xai", "id": "native-cmp-1", "encrypted": "native-opaque-1"}])
        users = [m for m in history if m.get("role") == "user"]
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0].get("itemID"), user_id)
        self.assertEqual(users[0].get("content"), text)
        self.evidence("xai", sid, replacement, self.server.log(sid))

    def test_reopen_uses_updated_instructions_and_replaces_checkpoint(self):
        self.start()
        sid = "restart-" + uuid.uuid4().hex
        self.create(sid)
        first_text = "first window " + "c" * 60000
        first_user_id = self.prompt(sid, first_text)
        self.compact(sid)
        self.server.close()
        (self.server.directory / "AGENTS.md").write_text("NATIVE_WINDOW_CURRENT_INSTRUCTIONS")
        request_count = len(self.provider.requests)
        self.server = Server(self.root, self.provider, "openai-responses")
        second_text = "second window " + "d" * 60000
        second_user_id = self.prompt(sid, second_text)
        self.compact(sid)
        requests = [r["body"] for r in self.provider.requests[request_count:]]
        request_wire = json.dumps(requests)
        self.assertIn("NATIVE_WINDOW_CURRENT_INSTRUCTIONS", request_wire)
        first_reopened = json.dumps(self.primary_request(request_count, "second window"))
        self.assertIn("native-opaque-1", first_reopened)
        self.assertNotIn("NW_ANSWER_PRE", first_reopened)
        history = self.history(sid)
        checkpoints = [m for m in history if m.get("type") == "compaction" and m.get("status") == "completed"]
        self.assertGreaterEqual(len(checkpoints), 2)
        previous = json.dumps(checkpoints[-2].get("native", {}))
        newest = json.dumps(checkpoints[-1].get("native", {}))
        self.assertIn("native-cmp-1", previous)
        self.assertNotIn("native-cmp-1", newest)
        self.assertIn(f"native-cmp-{self.provider.compactions}", newest)
        self.assertIn(f"native-opaque-{self.provider.compactions}", newest)
        users = [m for m in history if m.get("role") == "user"]
        self.assertEqual([m.get("itemID") for m in users], [first_user_id, second_user_id])
        self.assertEqual([m.get("content") for m in users], [first_text, second_text])
        self.assertIn("second window", first_reopened)

    def test_provider_failure_and_invalid_result_do_not_erase_prior_users(self):
        self.start()
        sid = "recovery-" + uuid.uuid4().hex
        self.create(sid)
        first_id = self.prompt(sid, "retained original " + "e" * 60000)
        self.compact(sid)
        before = self.history(sid)
        prior = [m for m in before if m.get("type") == "compaction" and m.get("status") == "completed"]
        self.assertTrue(prior)
        self.prompt(sid, "provider failure pre-attempt marker")
        self.provider.fail = True
        self.compact(sid)
        self.server.command("session.awaitIdle", sessionID=sid)
        self.provider.fail = False
        failed_events = [e for e in self.server.log(sid) if e.get("type") == "session.compaction.failed"]
        self.assertEqual(len(failed_events), 1)
        self.assertEqual(failed_events[0].get("data", {}).get("sessionID"), sid)
        self.assertEqual(failed_events[0].get("data", {}).get("error", {}).get("type"), "provider.internal")
        self.assertEqual(failed_events[0].get("data", {}).get("error", {}).get("status"), 503)
        after_failure = self.history(sid)
        self.assertTrue(any(m.get("role") == "user" and "provider failure pre-attempt marker" in json.dumps(m) for m in after_failure))
        self.assertEqual([m for m in after_failure if m.get("type") == "compaction" and m.get("status") == "completed"], prior)
        self.assertTrue(any(m.get("itemID") == first_id and "retained original" in json.dumps(m) for m in after_failure if m.get("role") == "user"))
        self.server.close()
        self.server = Server(self.root, self.provider, "openai-responses")
        request_count = len(self.provider.requests)
        self.prompt(sid, "continue after provider failure")
        continued = json.dumps(self.primary_request(request_count, "continue after provider failure"))
        self.assertIn("continue after provider failure", continued)
        self.assertIn("native-opaque-1", continued)
        self.assertNotIn("NW_ANSWER_PRE", continued)
        self.assertEqual([m for m in self.history(sid) if m.get("type") == "compaction" and m.get("status") == "completed"], prior)
        self.evidence("failure_reopen", sid, prior[-1].get("native", {}).get("messages", []), self.server.log(sid))
        self.provider.invalid = True
        self.prompt(sid, "invalid result pre-attempt marker")
        self.compact(sid)
        self.server.command("session.awaitIdle", sessionID=sid)
        self.provider.invalid = False
        invalid_events = [e for e in self.server.log(sid) if e.get("type") == "session.compaction.failed" and e.get("data", {}).get("error", {}).get("type") == "provider.invalid-output"]
        self.assertEqual(len(invalid_events), 1)
        self.assertEqual(invalid_events[0].get("data", {}).get("sessionID"), sid)
        self.assertEqual(invalid_events[0].get("data", {}).get("error", {}).get("type"), "provider.invalid-output")
        after_invalid = self.history(sid)
        self.assertTrue(any(m.get("role") == "user" and "invalid result pre-attempt marker" in json.dumps(m) for m in after_invalid))
        self.assertEqual([m for m in after_invalid if m.get("type") == "compaction" and m.get("status") == "completed"], prior)
        self.assertTrue(any(m.get("itemID") == first_id for m in after_invalid if m.get("role") == "user"))
        self.server.close()
        self.server = Server(self.root, self.provider, "openai-responses")
        request_count = len(self.provider.requests)
        self.prompt(sid, "continue after invalid result")
        continued = json.dumps(self.primary_request(request_count, "continue after invalid result"))
        self.assertIn("continue after invalid result", continued)
        self.assertIn("native-opaque-1", continued)
        self.assertNotIn("NW_ANSWER_PRE", continued)
        self.assertEqual([m for m in self.history(sid) if m.get("type") == "compaction" and m.get("status") == "completed"], prior)
        self.evidence("invalid_reopen", sid, prior[-1].get("native", {}).get("messages", []), self.server.log(sid))

    def test_synthetic_is_excluded_from_compaction_window(self):
        self.start()
        sid = "synthetic-" + uuid.uuid4().hex
        self.create(sid)
        u1 = self.prompt(sid, "user one marker")
        u2 = self.prompt(sid, "user two marker")
        self.server.close()
        bridge = os.environ.get("OPENCODE_M3_SYNTHETIC_BRIDGE")
        if not bridge:
            self.skipTest("public synthetic admission bridge was not supplied")
        item_id = "synthetic-item-" + uuid.uuid4().hex
        operation = self.root / ("synthetic-" + uuid.uuid4().hex + ".json")
        operation.write_text(json.dumps({"db": str(self.server.db), "sessionID": sid, "input": {"id": item_id, "text": "synthetic excluded marker", "delivery": "steer"}}))
        subprocess.run([bridge, "--exact", "public_operation", "--ignored", "--nocapture"], cwd=self.root, env={**os.environ, "OPENCODE_M3_SYNTHETIC_OPERATION": str(operation)}, check=True, timeout=30, capture_output=True, text=True)
        result = json.loads(operation.with_suffix(".result.json").read_text())
        self.assertTrue(result.get("ok"))
        self.server = Server(self.root, self.provider, "openai-responses")
        request_count = len(self.provider.requests)
        self.assertIsNone(self.server.command("session.resume", sessionID=sid))
        self.server.command("session.awaitIdle", sessionID=sid)
        delivery_wire = json.dumps([r["body"] for r in self.provider.requests[request_count:]])
        self.assertIn("synthetic excluded marker", delivery_wire)
        self.compact(sid)
        history = self.history(sid)
        checkpoint = next(m for m in reversed(history) if m.get("type") == "compaction" and m.get("status") == "completed")
        window = json.dumps(checkpoint.get("native", {}).get("messages", []))
        self.assertEqual(sum(m.get("type") == "compaction" for m in history), 1)
        self.assertLess(window.index("user one marker"), window.index("user two marker"))
        self.assertNotIn(item_id, window)
        self.assertNotIn("synthetic excluded marker", window)
        users = [m for m in history if m.get("itemID") in (u1, u2)]
        self.assertEqual([(m.get("itemID"), m.get("content")) for m in users], [(u1, "user one marker"), (u2, "user two marker")])
        synthetic = next(m for m in history if m.get("itemID") == item_id)
        self.assertEqual(synthetic.get("role"), "user")
        self.assertEqual(synthetic.get("type"), "synthetic")
        self.assertEqual(synthetic.get("content"), "synthetic excluded marker")
        self.evidence("synthetic", sid, checkpoint.get("native", {}).get("messages", []), self.server.log(sid))

    def test_ascii_15000_token_boundary_keeps_whole_message(self):
        self.start()
        sid = "boundary-" + uuid.uuid4().hex
        self.create(sid)
        fit_text = "x" * 60000
        fits = self.prompt(sid, fit_text)
        before = len(self.provider.requests)
        self.compact(sid)
        fit_checkpoint = next(m for m in reversed(self.history(sid)) if m.get("type") == "compaction" and m.get("status") == "completed")
        fit_messages = fit_checkpoint.get("native", {}).get("messages", [])
        fit_window = json.dumps(fit_messages)
        self.assertIn(fits, fit_window)
        self.assertIn(fit_text, fit_window)
        self.assertEqual([m.get("role") for m in fit_messages], ["user", "assistant"])
        self.assertEqual(len(self.checkpoint_parts(fit_messages)), 1)
        self.assertTrue(any("compaction_trigger" in json.dumps(r["body"]) for r in self.provider.requests[before:]))
        sid2 = "oversized-" + uuid.uuid4().hex
        self.create(sid2)
        too_large = self.prompt(sid2, "y" * 60004)
        self.compact(sid2)
        oversized_checkpoint = next(m for m in reversed(self.history(sid2)) if m.get("type") == "compaction" and m.get("status") == "completed")
        oversized_messages = oversized_checkpoint.get("native", {}).get("messages", [])
        oversized_window = json.dumps(oversized_messages)
        self.assertNotIn(too_large, oversized_window)
        self.assertNotIn("y" * 60004, oversized_window)
        self.assertNotIn("user", [m.get("role") for m in oversized_messages])
        self.assertEqual(len(self.checkpoint_parts(oversized_messages)), 1)

    def test_held_compaction_interruption_keeps_last_completed_checkpoint(self):
        self.start()
        sid = "held-" + uuid.uuid4().hex
        self.create(sid)
        self.prompt(sid, "prior user retained")
        self.compact(sid)
        prior = [m for m in self.history(sid) if m.get("type") == "compaction" and m.get("status") == "completed"]
        self.assertTrue(prior)
        self.prompt(sid, "held compaction pre-attempt marker")
        self.provider.hold = True
        held_id = "held-" + uuid.uuid4().hex

        def compact_while_held():
            self.server.command("session.compact", sessionID=sid, itemID=held_id, delivery="steer")

        worker = threading.Thread(target=compact_while_held, daemon=True)
        worker.start()
        self.assertTrue(self.provider.entered.wait(timeout=10), "provider observed held native compaction")
        interrupted = {}

        def interrupt_while_held():
            try:
                interrupted["result"] = self.server.command("session.interrupt", sessionID=sid, awaitSettlement=True)
            except Exception:
                interrupted["error"] = True

        interrupt_worker = threading.Thread(target=interrupt_while_held, daemon=True)
        interrupt_worker.start()
        time.sleep(0.1)
        self.provider.release.set()
        worker.join(timeout=15)
        interrupt_worker.join(timeout=15)
        self.assertFalse(worker.is_alive())
        self.assertFalse(interrupt_worker.is_alive())
        self.assertNotIn("error", interrupted)
        self.server.command("session.awaitIdle", sessionID=sid)
        events = self.server.log(sid)
        held_started = next(e for e in events if e.get("type") == "session.compaction.started" and e.get("data", {}).get("inputID") == held_id)
        held_failure = next(e for e in events if e.get("type") == "session.compaction.failed" and e.get("data", {}).get("sessionID") == sid and e.get("durable", {}).get("seq", 0) > held_started.get("durable", {}).get("seq", 0))
        self.assertEqual(held_failure.get("data", {}).get("reason"), "manual")
        self.assertIn(held_failure.get("data", {}).get("error", {}).get("type"), ("aborted", "compaction.interrupted"))
        self.assertTrue(held_failure.get("data", {}).get("error", {}).get("message"))
        self.assertTrue(any(m.get("role") == "user" and "held compaction pre-attempt marker" in json.dumps(m) for m in self.history(sid)))
        self.server.close()
        self.provider.hold = False
        self.server = Server(self.root, self.provider, "openai-responses")
        request_count = len(self.provider.requests)
        self.prompt(sid, "continue after interruption")
        continued = json.dumps(self.primary_request(request_count, "continue after interruption"))
        self.assertIn("continue after interruption", continued)
        self.assertIn("native-opaque-1", continued)
        self.assertNotIn("NW_ANSWER_PRE", continued)
        after = [m for m in self.history(sid) if m.get("type") == "compaction" and m.get("status") == "completed"]
        self.assertEqual(after, prior)
        self.evidence("interrupted_reopen", sid, after[-1].get("native", {}).get("messages", []), self.server.log(sid))

    def test_incompatible_reopen_omits_encrypted_checkpoint_from_wire(self):
        cases = [
            ("model-only", "openai-responses", "openai-responses", "fixture-model", "different-model"),
            ("provider-only", "openai-responses", "xai-responses", "fixture-model", "fixture-model"),
        ]
        for name, old_route, new_route, old_model, new_model in cases:
            with self.subTest(case=name):
                root = self.root / name
                try:
                    self.server = Server(root, self.provider, old_route, old_model)
                    sid = "incompatible-" + uuid.uuid4().hex
                    self.create(sid)
                    self.prompt(sid, "original model user")
                    self.compact(sid)
                    old_checkpoint = f"native-opaque-{self.provider.compactions}"
                    self.server.close()
                    self.server = None
                    request_count = len(self.provider.requests)
                    self.server = Server(root, self.provider, new_route, new_model)
                    self.prompt(sid, "continue under changed route")
                    wire = json.dumps([r["body"] for r in self.provider.requests[request_count:]])
                    self.assertIn("original model user", wire)
                    self.assertIn("continue under changed route", wire)
                    self.assertNotIn(old_checkpoint, wire)
                    history = self.history(sid)
                    self.assertTrue(any(m.get("role") == "user" and "original model user" in json.dumps(m) for m in history))
                finally:
                    if self.server:
                        self.server.close()
                        self.server = None

    def test_native_windows_are_isolated_between_sessions(self):
        self.start()
        one = "one-" + uuid.uuid4().hex
        two = "two-" + uuid.uuid4().hex
        self.create(one)
        self.create(two)
        self.prompt(one, "session one private marker")
        self.compact(one)
        self.prompt(two, "session two private marker")
        self.compact(two)
        history_one = json.dumps(self.history(one))
        history_two = json.dumps(self.history(two))
        self.assertIn("session one private marker", history_one)
        self.assertNotIn("session two private marker", history_one)
        self.assertIn("session two private marker", history_two)
        self.assertNotIn("session one private marker", history_two)


if __name__ == "__main__":
    unittest.main()
