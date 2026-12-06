"""Public HTTP checks for prepared compaction and its provider boundary."""

import json
import base64
import os
from pathlib import Path
import select
import signal
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PLUGIN = Path(__file__).with_name("prepared-effect.ts")


class LoopbackProvider:
    def __init__(self):
        self.requests = []
        self.fail_compaction = False
        self.fail_primary = False
        self.hold_compaction = False
        self.tearing_down = False
        self.compaction_entered = threading.Event()
        self.release_compaction = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                payload = json.loads(raw) if raw else {}
                record = {"path": self.path, "headers": dict(self.headers.items()), "body": payload}
                owner.requests.append(record)
                if owner.fail_compaction and payload.get("input"):
                    if any(item.get("type") == "compaction_trigger" for item in payload.get("input", []) if isinstance(item, dict)):
                        record["status"] = 503
                        self.send_response(503)
                        self.send_header("x-should-retry", "false")
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(b'{"error":{"type":"provider.fixture_failure","message":"PQ_TRIGGER_FAILURE"}}')
                        return
                is_trigger = any(item.get("type") == "compaction_trigger" for item in payload.get("input", []) if isinstance(item, dict))
                if owner.hold_compaction and is_trigger:
                    owner.compaction_entered.set()
                    owner.release_compaction.wait(6)
                if owner.fail_primary and not is_trigger and not self.path.endswith("/responses/compact"):
                    record["status"] = 503
                    self.send_response(503)
                    self.send_header("x-should-retry", "false")
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"type":"provider.fixture_failure","message":"PQ_PRIMARY_FAILURE"}}')
                    return
                if self.path.endswith("/responses/compact"):
                    body = {
                        "object": "response.compaction",
                        "output": [{"type": "compaction", "id": "cmp2", "encrypted_content": "opaque2"}],
                    }
                    self.send_response(200)
                    record["status"] = 200
                    self.send_header("Content-Type", "application/json")
                    encoded = json.dumps(body).encode()
                    self.send_header("Content-Length", str(len(encoded)))
                    self.end_headers()
                    self.wfile.write(encoded)
                    return
                if self.path.endswith("/chat/completions"):
                    chunks = [
                        {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "PQ_ANSWER"}, "finish_reason": None}]},
                        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                    ]
                    encoded = b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks) + b"data: [DONE]\n\n"
                    self.send_response(200)
                    record["status"] = 200
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(encoded)))
                    self.end_headers()
                    self.wfile.write(encoded)
                    return
                prompt_output = [{
                        "id": "msg_prompt",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [{"type": "output_text", "text": "PQ_ANSWER", "annotations": []}],
                    }]
                response = {"id": "resp_prompt", "status": "completed", "output": prompt_output}
                if is_trigger:
                    response = {
                        "id": "resp_comp",
                        "status": "completed",
                        "output": [{"type": "compaction", "id": "cmp1", "encrypted_content": "opaque"}],
                    }
                if is_trigger:
                    frames = [{"type": "response.completed", "response": response}]
                else:
                    item = prompt_output[0]
                    frames = [
                        {"type": "response.created", "response": {"id": "resp_prompt", "status": "in_progress"}},
                        {"type": "response.output_item.added", "output_index": 0, "item": {"id": item["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                        {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": ""}},
                        {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": item["id"], "delta": "PQ_ANSWER"},
                        {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "text": "PQ_ANSWER"},
                        {"type": "response.content_part.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": "PQ_ANSWER"}},
                        {"type": "response.output_item.done", "output_index": 0, "item": item},
                        {"type": "response.completed", "response": response},
                    ]
                encoded = b"".join(b"data: " + json.dumps(event).encode() + b"\n\n" for event in frames)
                self.send_response(200)
                record["status"] = 200
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                try:
                    self.wfile.write(encoded)
                except (BrokenPipeError, ConnectionResetError):
                    if not owner.tearing_down:
                        raise

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.tearing_down = True
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)

    def release_for_teardown(self):
        self.tearing_down = True
        self.release_compaction.set()


class PreparedServer:
    def __init__(self, root, provider, alternate, route, *, plugin=True, tool_policy="read"):
        self.root = Path(root)
        self.profile = self.root / "profile"
        self.profile.mkdir(parents=True, exist_ok=True)
        self.directory = self.root / "location"
        self.directory.mkdir(exist_ok=True)
        for directory in (
            self.profile / "home",
            self.profile / "config",
            self.profile / "data",
            self.profile / "state",
        ):
            directory.mkdir(parents=True, exist_ok=True)
        self.db = self.profile / "state.sqlite"
        self.token = "prepared_test_" + uuid.uuid4().hex
        self.observations = self.directory / ".pq-observations.jsonl"
        (self.directory / ".pq-prepared-config.json").write_text(json.dumps({
            "observations": str(self.observations),
            "alternateURL": alternate.url,
        }))
        node_modules = self.root / "node_modules"
        scope = node_modules / "@opencode"
        scope.mkdir(parents=True)
        os.symlink(os.environ["OPENCODE_TEST_PLUGIN_ROOT"], scope / "plugin", target_is_directory=True)
        os.symlink(os.environ["OPENCODE_TEST_EFFECT_ROOT"], node_modules / "effect", target_is_directory=True)
        fixture_dir = self.root / "fixtures"
        fixture_dir.mkdir()
        shutil.copyfile(PLUGIN, fixture_dir / PLUGIN.name)
        self.env = os.environ.copy()
        self.env.update({
            "OPENCODE_RUST_HTTP_TOKEN": self.token,
            "OPENCODE_TEST_HOME": str(self.profile / "home"),
            "XDG_CONFIG_HOME": str(self.profile / "config"),
            "XDG_DATA_HOME": str(self.profile / "data"),
            "XDG_STATE_HOME": str(self.profile / "state"),
            "OPENCODE_TEST_PLUGIN_ROOT": os.environ["OPENCODE_TEST_PLUGIN_ROOT"],
            "OPENCODE_TEST_EFFECT_ROOT": os.environ["OPENCODE_TEST_EFFECT_ROOT"],
        })
        self.env.pop("OPENROUTER_API_KEY", None)
        args = [
            os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db),
            "--directory", str(self.directory), "--base-url", provider.url,
            "--model", "fixture-default", "--bun", os.environ["OPENCODE_BUN"],
            "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0",
            "--step-accounting", "logical",
            "--instructions", "v2", "--tool-policy", tool_policy,
            "--tui-compat", "on",
        ]
        if plugin:
            args.extend(["--plugin-mode", "effect"])
        if route is not None:
            args.extend(["--model-route", route])
        if plugin:
            args.extend(["--plugin", str(fixture_dir / PLUGIN.name)])
        self.process = subprocess.Popen(
            args, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True,
        )
        self.base = self._ready()

    def _ready(self):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError("server exited before public ready response")
            if not select.select([self.process.stdout], [], [], min(0.2, deadline - time.monotonic()))[0]:
                continue
            line = self.process.stdout.readline()
            if line:
                record = json.loads(line)
                if record.get("event") == "ready" and record.get("url"):
                    return record["url"].rstrip("/")
        raise AssertionError("server did not emit a public ready response")

    def request(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def command(self, op, **fields):
        request_id = "command-" + uuid.uuid4().hex
        status, response = self.request("POST", "/experimental/m2/command", {"id": request_id, "op": op, **fields})
        self.assert_command(status, response, request_id)
        return response["result"]

    @staticmethod
    def assert_command(status, response, request_id):
        if status != 200 or not response or response.get("ok") is not True or response.get("id") != request_id:
            raise AssertionError("public command did not succeed with its request ID")

    def log(self, session_id):
        request = urllib.request.Request(
            self.base + f"/api/experimental/session/{session_id}/log?follow=false",
            headers={"Authorization": "Basic " + base64.b64encode(("opencode:" + self.token).encode()).decode()},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                if response.status != 200:
                    raise AssertionError("public session log request did not succeed")
                body = response.read().decode()
        except urllib.error.HTTPError:
            raise AssertionError("public session log request did not succeed") from None
        events = []
        for line in body.splitlines():
            if line.startswith("data:"):
                events.append(json.loads(line.removeprefix("data:").strip()))
        return events

    def plugin_events(self):
        if not self.observations.exists():
            return []
        return [json.loads(line) for line in self.observations.read_text().splitlines() if line]

    def close(self):
        if self.process.poll() is None:
            try:
                body = json.dumps({"id": "close-" + uuid.uuid4().hex, "op": "close"}).encode()
                request = urllib.request.Request(
                    self.base + "/experimental/m2/command", data=body, method="POST",
                    headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(request, timeout=2):
                    pass
                self.process.wait(timeout=3)
            except Exception:
                self.process.send_signal(signal.SIGTERM)
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=2)
        if self.process.stdout:
            self.process.stdout.close()


class PreparedCompactionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="m3-prepared-compaction-")
        self.root = Path(self.temporary.name)
        self.primary = LoopbackProvider()
        self.receiver = LoopbackProvider()
        self.server = None

    def tearDown(self):
        self.receiver.release_for_teardown()
        if self.server is not None:
            self.server.close()
        self.primary.close()
        self.receiver.close()
        self.temporary.cleanup()

    def start(self, route="openai-responses", *, plugin=True):
        self.server = PreparedServer(
            tempfile.mkdtemp(prefix="server-", dir=self.root), self.primary, self.receiver, route, plugin=plugin,
        )

    def start_implicit(self):
        self.server = PreparedServer(
            tempfile.mkdtemp(prefix="legacy-", dir=self.root), self.primary, self.receiver, None,
            plugin=False, tool_policy="none",
        )

    def create(self, session_id):
        result = self.server.command("session.create", sessionID=session_id)
        self.assertEqual(result["sessionID"], session_id)

    def prompt_idle(self, session_id, text):
        item_id = "prompt-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=session_id, itemID=item_id, text=text)
        self.server.command("session.awaitIdle", sessionID=session_id)
        history = self.server.command("session.history", sessionID=session_id)
        self.assertIn("PQ_ANSWER", json.dumps(history))
        return item_id

    def compact_idle(self, session_id, item_id=None):
        item_id = item_id or "compact-" + uuid.uuid4().hex
        result = self.server.command("session.compact", sessionID=session_id, itemID=item_id, delivery="steer")
        self.assertEqual(result.get("id"), item_id)
        self.assertEqual(result.get("sessionID"), session_id)
        self.assertEqual(result.get("type"), "compaction")
        self.assertEqual(result.get("payload"), {})
        self.assertEqual(result.get("delivery"), "steer")
        self.assertIsInstance(result["time"].get("created"), (int, float))
        self.server.command("session.awaitIdle", sessionID=session_id)
        return item_id

    def inbox(self, session_id):
        result = self.server.command("session.inbox.list", sessionID=session_id)
        self.assertIsInstance(result, list)
        return result

    def assert_session_hook_identity(self, session_id, directory, provider_id):
        observations = [
            event for event in self.server.plugin_events()
            if event.get("sessionID") == session_id and event.get("identity")
        ]
        self.assertTrue(any(event.get("hook") == "context" for event in observations))
        self.assertTrue(any(event.get("hook") == "compaction" for event in observations))
        for hook in ("model.request", "http.request", "http.response"):
            self.assertTrue(any(event.get("hook") == hook and event.get("kind") == "compaction" for event in observations))
        for event in observations:
            identity = event["identity"]
            self.assertEqual(identity.get("id"), session_id)
            self.assertEqual(identity.get("directory"), str(directory))
            self.assertEqual(identity.get("modelID"), "fixture-default")
            self.assertEqual(identity.get("providerID"), provider_id)
            self.assertFalse(identity.get("parentIDPresent"))

    def assert_manual_ended(self, session_id, item_id, provider_id):
        events = self.server.log(session_id)
        delivered = next(index for index, event in enumerate(events) if event.get("type") == "session.inbox.delivered" and event.get("data", {}).get("sessionID") == session_id and event.get("data", {}).get("inboxID") == item_id)
        started = next(index for index, event in enumerate(events) if event.get("type") == "session.compaction.started" and event.get("data", {}).get("sessionID") == session_id and event.get("data", {}).get("reason") == "manual" and event.get("data", {}).get("inputID") == item_id)
        ended = next(index for index, event in enumerate(events) if event.get("type") == "session.compaction.ended" and event.get("data", {}).get("sessionID") == session_id and event.get("data", {}).get("reason") == "manual")
        self.assertLess(delivered, started)
        self.assertLess(started, ended)
        data = events[ended]["data"]
        self.assertTrue(data.get("model", {}).get("id"))
        self.assertEqual(data.get("model", {}).get("providerID"), provider_id)
        self.assertIsInstance(data.get("text"), str)

    def save_evidence(self, requirement, session_id):
        destination = os.environ.get("OPENCODE_PREPARED_COMPACTION_EVIDENCE")
        if not destination:
            return
        events = self.server.log(session_id)
        requests = self.primary.requests + self.receiver.requests
        entry = {
            "requirement": requirement,
            "requests": [
                {
                    "method": "POST",
                    "path": request["path"],
                    "headers": {
                        key.lower(): value
                        for key, value in request["headers"].items()
                        if key.lower().startswith("x-pq-")
                    },
                    "body": request["body"],
                }
                for request in requests
            ],
            "events": [
                {
                    "type": event.get("type"),
                    "id": event.get("id"),
                    "data": {
                        key: event.get("data", {}).get(key)
                        for key in ("sessionID", "inboxID", "inputID", "reason")
                        if key in event.get("data", {})
                    },
                }
                for event in events
            ],
            "pluginHooks": [
                {key: event.get(key) for key in ("hook", "kind", "status", "sessionID", "identity") if key in event}
                for event in self.server.plugin_events()
            ],
        }
        with open(destination, "a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")

    def test_pq_r01_manual_compaction_is_admitted_delivered_and_settled(self):
        self.start("xai-responses", plugin=False)
        session_id = "session-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "ordinary prompt before manual compaction")
        item_id = "compact1"
        result = self.server.command("session.compact", sessionID=session_id, itemID=item_id, delivery="steer")
        self.assertEqual(result["id"], item_id)
        self.assertEqual(result["sessionID"], session_id)
        self.assertEqual(result["type"], "compaction")
        self.assertEqual(result["payload"], {})
        self.assertEqual(result["delivery"], "steer")
        self.assertIsInstance(result["time"].get("created"), (int, float))
        self.server.command("session.awaitIdle", sessionID=session_id)
        self.assertNotIn(item_id, [entry.get("itemID") for entry in self.inbox(session_id)])
        events = self.server.log(session_id)
        delivered = next((index for index, event in enumerate(events) if event.get("type") == "session.inbox.delivered" and event.get("data", {}).get("inboxID") == item_id), None)
        started = next((index for index, event in enumerate(events) if event.get("type") == "session.compaction.started" and event.get("data", {}).get("reason") == "manual"), None)
        ended = next((index for index, event in enumerate(events) if event.get("type") == "session.compaction.ended" and event.get("data", {}).get("reason") == "manual"), None)
        self.assertIsNotNone(delivered)
        self.assertIsNotNone(started)
        self.assertIsNotNone(ended)
        self.assertLess(delivered, started)
        self.assertLess(started, ended)
        start_event = events[started]
        ended_event = events[ended]
        self.assertEqual(start_event["data"].get("sessionID"), session_id)
        self.assertEqual(start_event["data"].get("inputID"), item_id)
        self.assertEqual(ended_event["data"].get("sessionID"), session_id)
        self.assertIsInstance(ended_event["data"].get("text"), str)
        model = ended_event["data"].get("model", {})
        self.assertTrue(model.get("id"))
        self.assertEqual(model.get("providerID"), "xai")
        self.save_evidence("PQ-R01", session_id)

    def test_pq_r02_compaction_hook_prepares_public_input_and_tools(self):
        self.start("openai-responses")
        (self.server.directory / "AGENTS.md").write_text("PQ_AGENTS_ORIGINAL")
        session_id = "opaque-session-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "PQ_HISTORY_ORIGINAL")
        self.compact_idle(session_id, "compact-r02")
        request = next(record for record in self.receiver.requests if any(
            item.get("type") == "compaction_trigger"
            for item in record["body"].get("input", []) if isinstance(item, dict)
        ))
        body = json.dumps(request["body"])
        for text in ("PQ_AGENTS_ORIGINAL", "PQ_HISTORY_ORIGINAL", "PQ_SYSTEM", "PQ_MESSAGE", "PQ_HTTP_BODY"):
            self.assertIn(text, body)
        self.assertTrue(any(event.get("hook") == "compaction" for event in self.server.plugin_events()))
        tools = request["body"].get("tools", [])
        tool_names = [tool.get("name") for tool in tools if isinstance(tool, dict)]
        self.assertIn("pq_read", tool_names)
        self.assertNotIn("read", tool_names)
        self.assertNotIn("invented", tool_names)
        read_tool = next(tool for tool in tools if tool.get("name") == "pq_read")
        self.assertEqual(read_tool.get("description"), "PQ_READ")
        self.assertIn("PQ_PATH", json.dumps(read_tool.get("parameters", read_tool.get("input", {}))))
        self.assertNotIn("PQ_INVENTED", body)
        self.assert_session_hook_identity(session_id, self.server.directory, "openai")
        self.save_evidence("PQ-R02", session_id)

    def test_pq_r03_model_and_http_hooks_reach_redirected_receiver(self):
        self.start("openai-responses")
        session_id = "opaque-session-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "PQ_R03_HISTORY")
        self.compact_idle(session_id, "compact-r03")
        compaction_requests = [record for record in self.receiver.requests if record["path"].endswith("/responses")]
        self.assertEqual(len(compaction_requests), 1)
        received = compaction_requests[0]
        headers = {key.lower(): value for key, value in received["headers"].items()}
        self.assertEqual(headers.get("x-pq-model"), "compaction")
        self.assertEqual(headers.get("x-pq-http"), "compaction")
        self.assertIn("PQ_HTTP_BODY", json.dumps(received["body"]))
        self.assertFalse(any(record["body"].get("input", [{}])[-1].get("type") == "compaction_trigger" for record in self.primary.requests if record["body"].get("input")))
        events = self.server.plugin_events()
        self.assertTrue(any(event.get("hook") == "http.request" and event.get("kind") == "compaction" for event in events))
        self.assertTrue(any(event.get("hook") == "http.response" and event.get("kind") == "compaction" and event.get("status") == 200 for event in events))
        self.assert_session_hook_identity(session_id, self.server.directory, "openai")
        self.save_evidence("PQ-R03", session_id)

    def test_pq_r04_xai_uses_prepared_endpoint_and_openai_trigger_shape(self):
        self.start("openai-responses")
        session_id = "opaque-openai-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "PQ_R04_HISTORY")
        self.compact_idle(session_id, "compact-r04-openai")
        trigger = next(record for record in self.receiver.requests if any(
            item.get("type") == "compaction_trigger"
            for item in record["body"].get("input", []) if isinstance(item, dict)
        ))
        body = trigger["body"]
        self.assertIs(body.get("stream"), True)
        triggers = [item for item in body.get("input", []) if isinstance(item, dict) and item.get("type") == "compaction_trigger"]
        self.assertEqual(len(triggers), 1)
        self.assertIs(body["input"][-1], triggers[0])
        self.assertEqual(body.get("max_output_tokens"), 1234)
        self.assertEqual(body.get("service_tier"), "auto")
        self.assertNotIn("PQ_INVENTED", json.dumps(body))
        self.assert_manual_ended(session_id, "compact-r04-openai", "openai")
        self.assert_session_hook_identity(session_id, self.server.directory, "openai")

        self.server.close()
        self.server = None
        self.primary.requests.clear()
        self.receiver.requests.clear()
        self.start("xai-responses")
        session_id = "opaque-xai-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "PQ_R04_XAI_HISTORY")
        self.compact_idle(session_id, "compact-r04-xai")
        endpoint = next(record for record in self.receiver.requests if record["path"].endswith("/responses/compact"))
        self.assertFalse(any(item.get("type") == "compaction_trigger" for item in endpoint["body"].get("input", []) if isinstance(item, dict)))
        prepared = json.dumps(endpoint["body"])
        for text in ("PQ_SYSTEM", "PQ_MESSAGE", "PQ_HTTP_BODY", "PQ_READ", "PQ_PATH"):
            self.assertIn(text, prepared)
        self.assertEqual(endpoint["body"].get("service_tier"), "auto")
        self.assertNotIn("max_output_tokens", endpoint["body"])
        self.assert_manual_ended(session_id, "compact-r04-xai", "xai")
        self.assert_session_hook_identity(session_id, self.server.directory, "xai")
        self.save_evidence("PQ-R04", session_id)

    def test_pq_r04_failed_trigger_does_not_call_compact_endpoint(self):
        self.start("openai-responses")
        self.receiver.fail_compaction = True
        session_id = "session-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "PQ_FAILURE_HISTORY")
        self.server.command("session.compact", sessionID=session_id, itemID="compact-failure", delivery="steer")
        self.server.command("session.awaitIdle", sessionID=session_id)
        trigger_record = next(record for record in self.receiver.requests if record["body"].get("input") and any(
            item.get("type") == "compaction_trigger" for item in record["body"]["input"] if isinstance(item, dict)
        ))
        self.assertEqual(trigger_record.get("status"), 503)
        self.assertFalse(any(record["path"].endswith("/responses/compact") for record in self.receiver.requests))
        failure = next(event for event in self.server.log(session_id) if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("reason") == "manual")
        error = failure["data"].get("error", {})
        self.assertEqual(error.get("type"), "provider.internal")
        self.assertEqual(error.get("status"), 503)
        self.assertTrue(error.get("message"))
        self.save_evidence("PQ-R04-trigger-failure", session_id)

    def test_pq_r05_chat_is_unsupported_and_implicit_profile_remains_pending(self):
        self.start("openai-chat", plugin=False)
        session_id = "session-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "PQ_CHAT_HISTORY")
        before = len(self.primary.requests) + len(self.receiver.requests)
        item_id = "compact-chat-" + uuid.uuid4().hex
        self.server.command("session.compact", sessionID=session_id, itemID=item_id, delivery="steer")
        self.server.command("session.awaitIdle", sessionID=session_id)
        after = len(self.primary.requests) + len(self.receiver.requests)
        self.assertEqual(after, before)
        failed = [event for event in self.server.log(session_id) if event.get("type") == "session.compaction.failed"]
        manual_failure = next(event for event in failed if event.get("data", {}).get("reason") == "manual")
        self.assertEqual(manual_failure.get("data", {}).get("error", {}).get("type"), "provider.unsupported-operation")

        self.server.close()
        self.server = None
        before_implicit = len(self.primary.requests) + len(self.receiver.requests)
        self.start_implicit()
        implicit_id = "session-implicit-" + uuid.uuid4().hex
        self.create(implicit_id)
        pending_id = "compact-implicit-" + uuid.uuid4().hex
        self.server.command("session.compact", sessionID=implicit_id, itemID=pending_id, delivery="steer")
        self.assertIn(pending_id, [entry.get("itemID") for entry in self.inbox(implicit_id)])
        self.assertEqual(len(self.primary.requests) + len(self.receiver.requests), before_implicit)
        self.save_evidence("PQ-R05", implicit_id)

    def test_pq_r05_primary_provider_failure_is_publicly_recorded(self):
        self.start("openai-responses", plugin=False)
        self.primary.fail_primary = True
        session_id = "session-" + uuid.uuid4().hex
        self.create(session_id)
        self.server.command("session.prompt", sessionID=session_id, itemID="prompt-provider-failure", text="PQ_PRIMARY_INPUT")
        self.server.command("session.awaitIdle", sessionID=session_id)
        history = self.server.command("session.history", sessionID=session_id)
        execution = history.get("lastExecution", {})
        self.assertEqual(execution.get("status"), "failed")
        self.assertTrue(execution.get("reason"))
        self.assertTrue(any(record["path"].endswith("/responses") for record in self.primary.requests))
        self.save_evidence("PQ-R05-primary-failure", session_id)

    def test_pq_r05_held_compaction_transport_is_bounded_on_shutdown(self):
        self.start("openai-responses")
        session_id = "session-" + uuid.uuid4().hex
        self.create(session_id)
        self.prompt_idle(session_id, "PQ_HELD_HISTORY")
        self.receiver.hold_compaction = True
        self.receiver.compaction_entered.clear()
        self.receiver.release_compaction.clear()
        self.server.command("session.compact", sessionID=session_id, itemID="compact-held", delivery="steer")
        server = self.server
        await_result = {}

        def wait_idle():
            try:
                server.command("session.awaitIdle", sessionID=session_id)
                await_result["settled"] = True
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                await_result["closed"] = True
            except AssertionError:
                raise
            except Exception as error:
                await_result["unexpected"] = type(error).__name__

        worker = threading.Thread(target=wait_idle, daemon=True)
        worker.start()
        self.assertTrue(self.receiver.compaction_entered.wait(timeout=5))
        requests_before_release = len(self.primary.requests) + len(self.receiver.requests)
        self.server = None
        started = time.monotonic()
        try:
            server.close()
        finally:
            self.receiver.release_for_teardown()
        self.assertLess(time.monotonic() - started, 10)
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive())
        self.assertNotIn("unexpected", await_result)
        self.assertTrue(await_result.get("closed") or await_result.get("settled"))
        self.assertIsNotNone(server.process.poll())
        self.assertTrue(self.receiver.release_compaction.is_set())
        self.assertEqual(len(self.primary.requests) + len(self.receiver.requests), requests_before_release)


if __name__ == "__main__":
    unittest.main()
