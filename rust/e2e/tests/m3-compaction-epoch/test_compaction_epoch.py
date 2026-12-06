"""Black-box checks for instruction baselines across native compaction epochs."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RUST_DIR = Path(__file__).resolve().parents[3]
FIXTURE_PATH = RUST_DIR / "e2e/tests/m3-native-window/test_native_window.py"
SPEC = importlib.util.spec_from_file_location("m3_native_window_fixture", FIXTURE_PATH)
native_window = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(native_window)
sys.path.insert(0, str(RUST_DIR / "e2e"))
from test_native_instructions import NativeAgent


class ResponsesProvider:
    def __init__(self):
        self.requests = []
        self.fail_compaction = False
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                owner.requests.append({"path": self.path, "body": body})
                trigger = any(item.get("type") == "compaction_trigger" for item in body.get("input", []) if isinstance(item, dict))
                compaction = trigger or self.path.endswith("/responses/compact")
                if owner.fail_compaction and compaction:
                    payload = json.dumps({"error": {"message": "fixture provider failure", "type": "server_error"}}).encode()
                    self.send_response(503)
                    self.send_header("x-should-retry", "false")
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if self.path.endswith("/responses/compact"):
                    payload = json.dumps({"object": "response.compaction", "output": [{"id": "epoch-retained", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "EPOCH_RETAINED", "annotations": []}]}, {"type": "compaction", "id": "epoch-checkpoint", "encrypted_content": "epoch-ciphertext"}]}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                response = {
                    "id": "epoch-response-" + str(len(owner.requests)),
                    "status": "completed",
                    "output": [{"type": "compaction", "id": "epoch-checkpoint", "encrypted_content": "epoch-ciphertext"}] if trigger else [{"type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "EPOCH_ANSWER", "annotations": []}]}],
                }
                frames = [{"type": "response.completed", "response": response}]
                data = b"".join(("data: " + json.dumps(frame) + "\n\n").encode() for frame in frames)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"
        self.base_url = self.url

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)


class CompactionEpochTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-compaction-epoch-")
        self.root = Path(self.temp.name)
        self.provider = ResponsesProvider()
        self.server = None

    def tearDown(self):
        if self.server:
            self.server.close()
        self.provider.close()
        self.temp.cleanup()

    def start(self):
        self.server = native_window.Server(self.root, self.provider, "openai-responses")

    def create(self):
        sid = "epoch-" + uuid.uuid4().hex
        self.server.command("session.create", sessionID=sid)
        return sid

    def put(self, sid, value):
        self.server.command("session.instructions.entry.put", sessionID=sid, key="epoch-test", value=value)

    def prompt(self, sid, text):
        self.server.command("session.prompt", sessionID=sid, itemID="user-" + uuid.uuid4().hex, text=text)
        self.server.command("session.awaitIdle", sessionID=sid)

    def compact(self, sid):
        item = "compact-" + uuid.uuid4().hex
        self.server.command("session.compact", sessionID=sid, itemID=item, delivery="steer")
        self.server.command("session.awaitIdle", sessionID=sid)
        return item

    def request_body(self, index=-1):
        return self.provider.requests[index]["body"]

    @staticmethod
    def text(value):
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            return "\n".join(CompactionEpochTests.text(item) for item in value)
        if isinstance(value, dict):
            return "\n".join(CompactionEpochTests.text(item) for item in value.values())
        return ""

    def assert_baseline(self, body, value):
        block = f'<context key="epoch-test">\n{value}\n</context>'
        instructions = body.get("instructions")
        if isinstance(instructions, str) and block in instructions:
            return
        input_items = body.get("input", [])
        first_user = next((index for index, item in enumerate(input_items) if isinstance(item, dict) and item.get("role") == "user"), len(input_items))
        leading_instructions = [
            item for index, item in enumerate(input_items)
            if index < first_user and isinstance(item, dict) and item.get("role") in ("developer", "system")
        ]
        self.assertTrue(leading_instructions and block in self.text(leading_instructions[0]), "expected current value in initial instruction block")

    def assert_change_before_prompt(self, body, value, prompt_text):
        change = f'The context under "epoch-test" changed and supersedes the previous value:\n<context key="epoch-test">\n{value}\n</context>'
        input_items = body.get("input", [])
        changes = [
            index for index, item in enumerate(input_items)
            if isinstance(item, dict) and item.get("role") in ("developer", "system") and change in self.text(item)
        ]
        self.assertEqual(len(changes), 1)
        prompt_positions = [
            index for index, item in enumerate(input_items)
            if isinstance(item, dict) and item.get("role") == "user" and prompt_text in self.text(item)
        ]
        self.assertEqual(len(prompt_positions), 1)
        self.assertTrue(any(index < changes[0] for index, item in enumerate(input_items) if isinstance(item, dict) and item.get("role") == "user"))
        self.assertLess(changes[0], prompt_positions[0])

    @staticmethod
    def is_compaction_trigger(request):
        return any(item.get("type") == "compaction_trigger" for item in request["body"].get("input", []) if isinstance(item, dict))

    def test_ie_r01_r02_promoted_baseline_replaces_chronological_changes(self):
        self.start()
        sid = self.create()
        self.put(sid, "IE_A")
        self.prompt(sid, "first epoch prompt")
        self.put(sid, "IE_B")
        self.prompt(sid, "second epoch prompt")
        self.compact(sid)
        trigger = next(request["body"] for request in self.provider.requests if self.is_compaction_trigger(request))
        self.assert_baseline(trigger, "IE_A")
        change_b = 'The context under "epoch-test" changed and supersedes the previous value:\n<context key="epoch-test">\nIE_B\n</context>'
        trigger_items = trigger.get("input", [])
        change_positions = [index for index, item in enumerate(trigger_items) if isinstance(item, dict) and item.get("role") in ("developer", "system") and change_b in self.text(item)]
        self.assertEqual(len(change_positions), 1)
        first_user = next(index for index, item in enumerate(trigger_items) if isinstance(item, dict) and item.get("role") == "user" and "first epoch prompt" in self.text(item))
        second_user = next(index for index, item in enumerate(trigger_items) if isinstance(item, dict) and item.get("role") == "user" and "second epoch prompt" in self.text(item))
        self.assertLess(first_user, change_positions[0])
        self.assertLess(change_positions[0], second_user)
        ended = [event for event in self.server.log(sid) if event.get("type") == "session.compaction.ended"]
        self.assertTrue(ended)
        before = len(self.provider.requests)
        self.prompt(sid, "after B promotion")
        body = self.request_body(before)
        self.assert_baseline(body, "IE_B")
        self.assertNotIn("supersedes the previous value", self.text(body))
        self.put(sid, "IE_C")
        before = len(self.provider.requests)
        self.prompt(sid, "after C change")
        body = self.request_body(before)
        self.assert_baseline(body, "IE_B")
        wire = self.text(body)
        change_b = 'The context under "epoch-test" changed and supersedes the previous value:\n<context key="epoch-test">\nIE_B\n</context>'
        change_c = 'The context under "epoch-test" changed and supersedes the previous value:\n<context key="epoch-test">\nIE_C\n</context>'
        self.assertEqual(wire.count(change_c), 1)
        self.assertEqual(wire.count(change_b), 0)
        self.assert_change_before_prompt(body, "IE_C", "after C change")

    def test_ie_r03_failed_attempt_preserves_checkpoint_and_change(self):
        self.start()
        sid = self.create()
        self.put(sid, "IE_A")
        self.prompt(sid, "initial prompt")
        self.put(sid, "IE_B")
        self.prompt(sid, "promote B")
        self.compact(sid)
        checkpoint = next(message for message in reversed(self.server.command("session.history", sessionID=sid)["messages"]) if message.get("type") == "compaction" and message.get("status") == "completed")
        self.put(sid, "IE_C")
        request_count = len(self.provider.requests)
        unavailable_id = self.compact(sid)
        self.assertEqual(len(self.provider.requests), request_count)
        unavailable = [event for event in self.server.log(sid) if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("inputID") == unavailable_id]
        self.assertEqual(len(unavailable), 1)
        self.assertEqual(unavailable[0].get("data", {}).get("error", {}).get("type"), "compaction.unavailable")
        self.assertIn(checkpoint, self.server.command("session.history", sessionID=sid)["messages"])
        before = len(self.provider.requests)
        self.prompt(sid, "context after unavailable compaction")
        body = self.request_body(before)
        self.assert_baseline(body, "IE_B")
        change_c = 'The context under "epoch-test" changed and supersedes the previous value:\n<context key="epoch-test">\nIE_C\n</context>'
        change_b = 'The context under "epoch-test" changed and supersedes the previous value:\n<context key="epoch-test">\nIE_B\n</context>'
        self.assertEqual(self.text(body).count(change_c), 1)
        self.assertEqual(self.text(body).count(change_b), 0)
        self.assert_change_before_prompt(body, "IE_C", "context after unavailable compaction")
        self.provider.fail_compaction = True
        request_count = len(self.provider.requests)
        provider_failure_id = self.compact(sid)
        self.provider.fail_compaction = False
        self.assertGreater(len(self.provider.requests), request_count)
        self.assertTrue(any(any(item.get("type") == "compaction_trigger" for item in request["body"].get("input", []) if isinstance(item, dict)) for request in self.provider.requests[request_count:]))
        provider_failure = [event for event in self.server.log(sid) if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("inputID") == provider_failure_id]
        self.assertEqual(len(provider_failure), 1)
        error = provider_failure[0].get("data", {}).get("error", {})
        self.assertEqual(error.get("type"), "provider.internal")
        self.assertEqual(error.get("status"), 503)
        before = len(self.provider.requests)
        self.prompt(sid, "after provider compaction failure")
        body = self.request_body(before)
        self.assert_baseline(body, "IE_B")
        self.assertEqual(self.text(body).count(change_c), 1)
        self.assertEqual(self.text(body).count(change_b), 0)
        self.assert_change_before_prompt(body, "IE_C", "after provider compaction failure")
        self.assertIn("epoch-ciphertext", self.text(body))

    def test_ie_r04_reopen_persists_epoch_and_session_entries(self):
        self.start()
        sid = self.create()
        other = self.create()
        self.put(sid, "IE_A")
        self.prompt(sid, "before promotion")
        self.put(sid, "IE_B")
        self.prompt(sid, "promote B")
        self.compact(sid)
        self.put(sid, "IE_C")
        self.prompt(sid, "record C")
        self.put(other, "OTHER_SESSION")
        self.server.close()
        self.server = None
        self.start()
        entries = self.server.command("session.instructions.entry.list", sessionID=sid)
        other_entries = self.server.command("session.instructions.entry.list", sessionID=other)
        self.assertEqual(entries, [{"key": "epoch-test", "value": "IE_C"}])
        self.assertEqual(other_entries, [{"key": "epoch-test", "value": "OTHER_SESSION"}])
        before = len(self.provider.requests)
        self.prompt(sid, "after reopen")
        body = self.request_body(before)
        self.assert_baseline(body, "IE_B")
        wire = self.text(body)
        change_c = 'The context under "epoch-test" changed and supersedes the previous value:\n<context key="epoch-test">\nIE_C\n</context>'
        self.assertEqual(wire.count(change_c), 1)
        self.assert_change_before_prompt(body, "IE_C", "after reopen")
        before = len(self.provider.requests)
        self.prompt(other, "other session after reopen")
        self.assert_baseline(self.request_body(before), "OTHER_SESSION")

    def test_ie_r05_revert_suffix_keeps_promoted_baseline(self):
        self.start()
        sid = self.create()
        self.put(sid, "IE_A")
        self.prompt(sid, "before B")
        self.put(sid, "IE_B")
        self.prompt(sid, "promote B")
        self.compact(sid)
        self.prompt(sid, "conversation suffix to revert")
        history = self.server.command("session.history", sessionID=sid)["messages"]
        message = next(item for item in history if item.get("role") == "user" and "conversation suffix to revert" in self.text(item))
        message_id = message.get("id") or message.get("itemID")
        profile = self.server.profile
        directory = self.server.directory
        self.server.close()
        self.server = None
        native = NativeAgent(
            self.provider,
            self.root,
            db_name="profile/state.sqlite",
            directory=directory,
            test_home=profile / "home",
            reuse=True,
            binary=os.environ.get("OPENCODE_RUST_BIN"),
            host=os.environ.get("OPENCODE_BRIDGE_HOST"),
        )
        try:
            staged = native.command("session.revert.stage", sessionID=sid, messageID=message_id, files=False)
            self.assertTrue(staged.get("ok"))
            committed = native.command("session.revert.commit", sessionID=sid)
            self.assertTrue(committed.get("ok"))
        finally:
            native.close()
        self.start()
        before = len(self.provider.requests)
        self.prompt(sid, "after revert")
        body = self.request_body(before)
        self.assert_baseline(body, "IE_B")
        wire = self.text(body)
        self.assertNotIn("conversation suffix to revert", wire)
        self.assertNotIn("IE_A", wire)


if __name__ == "__main__":
    unittest.main()
