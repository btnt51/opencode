"""Public HTTP checks for automatic overflow compaction (4-069)."""

import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


FIXTURE = Path(__file__).parents[1] / "m3-native-window" / "test_native_window.py"
SPEC = importlib.util.spec_from_file_location("m3_native_window_fixture", FIXTURE)
NATIVE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(NATIVE)


class OverflowProvider:
    def __init__(self):
        self.requests = []
        self.overflow_markers = set()
        self.always_overflow_markers = set()
        self.after_output_markers = set()
        self.compaction_overflow = False
        self.compaction_failures_remaining = 0
        self.reported_usage = None
        self.reject_checkpoint_resume = False
        self.success_answer = "OVERFLOW_RECOVERED_ANSWER"
        self.primary_counts = {}
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                with owner.lock:
                    owner.requests.append({"path": self.path, "body": body})
                wire = json.dumps(body)
                trigger = any(item.get("type") == "compaction_trigger" for item in body.get("input", []) if isinstance(item, dict))
                compact_endpoint = self.path.endswith("/responses/compact")
                if trigger or compact_endpoint:
                    if owner.compaction_overflow or owner.compaction_failures_remaining > 0:
                        if owner.compaction_failures_remaining > 0:
                            owner.compaction_failures_remaining -= 1
                        self.send_error_json()
                        return
                    checkpoint = {"type": "compaction", "id": "overflow-checkpoint", "encrypted_content": "overflow-checkpoint-cipher"}
                    if compact_endpoint:
                        self.send_json({"object": "response.compaction", "output": [checkpoint]})
                        return
                    response = {"id": "overflow-compaction", "status": "completed", "output": [checkpoint]}
                    self.send_events([{"type": "response.completed", "response": response}])
                    return

                markers = owner.overflow_markers | owner.always_overflow_markers | owner.after_output_markers
                marker = next((value for value in markers if value in wire), None)
                if marker is not None:
                    with owner.lock:
                        owner.primary_counts[marker] = owner.primary_counts.get(marker, 0) + 1
                        attempt = owner.primary_counts[marker]
                    if marker in owner.always_overflow_markers or (marker in owner.overflow_markers and attempt == 1):
                        self.send_error_json()
                        return
                    if marker in owner.after_output_markers:
                        self.send_events([
                            {"type": "response.created", "response": {"id": "overflow-after-output", "status": "in_progress"}},
                            {"type": "response.output_item.added", "output_index": 0, "item": {"id": "overflow-visible", "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                            {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": "overflow-visible", "part": {"type": "output_text", "text": ""}},
                            {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": "overflow-visible", "delta": "VISIBLE_BEFORE_OVERFLOW"},
                            {"type": "response.failed", "response": {"id": "overflow-after-output", "status": "failed", "error": {"code": "context_length_exceeded", "message": "context length exceeded"}}},
                        ])
                        return

                if owner.reject_checkpoint_resume and any(
                    item.get("type") == "compaction" and item.get("id") == "overflow-checkpoint"
                    for item in body.get("input", [])
                    if isinstance(item, dict)
                ):
                    self.send_error_json()
                    return

                answer = owner.success_answer
                item = {"id": "overflow-answer", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": answer, "annotations": []}]}
                response = {"id": "overflow-answer-response", "status": "completed", "output": [item]}
                if owner.reported_usage:
                    response["usage"] = owner.reported_usage
                self.send_events([
                    {"type": "response.created", "response": {"id": "overflow-answer-response", "status": "in_progress"}},
                    {"type": "response.output_item.added", "output_index": 0, "item": {"id": item["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                    {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": ""}},
                    {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": item["id"], "delta": answer},
                    {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "text": answer},
                    {"type": "response.content_part.done", "output_index": 0, "content_index": 0, "item_id": item["id"], "part": {"type": "output_text", "text": answer}},
                    {"type": "response.output_item.done", "output_index": 0, "item": item},
                    {"type": "response.completed", "response": response},
                ])

            def send_error_json(self):
                data = json.dumps({"error": {"code": "context_length_exceeded", "message": "The input exceeds the model context length."}}).encode()
                self.send_response(400)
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
                self.wfile.write(data)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class OverflowRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="m3-overflow-recovery-")
        self.provider = OverflowProvider()
        self.server = None

    def tearDown(self):
        if self.server:
            self.server.close()
        self.provider.close()
        self.temporary.cleanup()

    def start(self, route="openai-responses"):
        self.server = NATIVE.Server(Path(self.temporary.name), self.provider, route)

    def create(self):
        session_id = "overflow-" + uuid.uuid4().hex
        self.server.command("session.create", sessionID=session_id)
        return session_id

    def prompt(self, session_id, text):
        item_id = "user-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=session_id, itemID=item_id, text=text)
        self.server.command("session.awaitIdle", sessionID=session_id)
        return item_id

    def history(self, session_id):
        return self.server.command("session.history", sessionID=session_id)["messages"]

    def events(self, session_id):
        return self.server.log(session_id)

    def exchange_history(self, session_id):
        for index in range(8):
            self.prompt(session_id, f"OLDER_EXCHANGE_{index}_" + chr(97 + index) * 1800)

    def auto_events(self, session_id):
        return [event for event in self.events(session_id) if event.get("type", "").startswith("session.compaction.") and event.get("data", {}).get("reason") == "auto"]

    def primary_requests(self, marker=None, start=0):
        return [request for request in self.provider.requests[start:] if (marker is None or marker in json.dumps(request["body"])) and not request["path"].endswith("/responses/compact") and not any(item.get("type") == "compaction_trigger" for item in request["body"].get("input", []) if isinstance(item, dict))]

    @staticmethod
    def carries_checkpoint(request):
        return any(
            item.get("type") == "compaction"
            and item.get("id") == "overflow-checkpoint"
            and item.get("encrypted_content") == "overflow-checkpoint-cipher"
            for item in request["body"].get("input", [])
            if isinstance(item, dict)
        )

    def compaction_requests(self):
        return [request for request in self.provider.requests if request["path"].endswith("/responses/compact") or any(item.get("type") == "compaction_trigger" for item in request["body"].get("input", []) if isinstance(item, dict))]

    def test_of_r01_recover_then_second_primary_overflow_does_not_recompact(self):
        for route in ("openai-responses", "xai-responses"):
            with self.subTest(route=route):
                if self.server:
                    self.server.close()
                self.server = None
                self.provider.close()
                self.provider = OverflowProvider()
                self.start(route)
                session_id = self.create()
                self.exchange_history(session_id)
                marker = "OF_R01_SINGLE_ADMISSION_" + uuid.uuid4().hex
                item_id = "user-" + uuid.uuid4().hex
                self.provider.overflow_markers.add(marker)
                self.provider.reject_checkpoint_resume = True
                request_start = len(self.provider.requests)
                self.server.command("session.prompt", sessionID=session_id, itemID=item_id, text=marker)
                self.server.command("session.awaitIdle", sessionID=session_id)
                primaries = self.primary_requests(start=request_start)
                compactions = self.compaction_requests()
                self.assertEqual(len(primaries), 2)
                self.assertEqual(len(compactions), 1)
                self.assertIn(marker, json.dumps(primaries[0]["body"]))
                self.assertTrue(self.carries_checkpoint(primaries[1]))
                self.assertEqual(sum(message.get("itemID") == item_id for message in self.history(session_id)), 1)
                events = self.auto_events(session_id)
                self.assertTrue(any(event.get("type") == "session.compaction.started" for event in events))
                self.assertEqual(sum(event.get("type") == "session.compaction.started" for event in events), 1)
                self.assertEqual(sum(event.get("type") == "session.compaction.ended" for event in events), 1)
                self.assertFalse(any(event.get("type") == "session.compaction.failed" for event in events))
                resumed_wire = json.dumps(primaries[1]["body"])
                self.assertIn("overflow-checkpoint", resumed_wire)
                self.assertIn("overflow-checkpoint-cipher", resumed_wire)
                execution = self.server.command("session.history", sessionID=session_id).get("lastExecution", {})
                self.assertEqual(execution.get("status"), "failed")

    def test_of_r01_primary_overflow_before_output_recovers_and_admits_once(self):
        for route in ("openai-responses", "xai-responses"):
            with self.subTest(route=route):
                if self.server:
                    self.server.close()
                self.server = None
                self.provider.close()
                self.provider = OverflowProvider()
                self.start(route)
                session_id = self.create()
                self.exchange_history(session_id)
                marker = "OF_R01_RECOVER_" + uuid.uuid4().hex
                self.provider.overflow_markers.add(marker)
                answer = "OF_R01_RESUMED_RESPONSE_" + uuid.uuid4().hex
                self.provider.success_answer = answer
                request_start = len(self.provider.requests)
                item_id = self.prompt(session_id, marker)
                primaries = self.primary_requests(start=request_start)
                self.assertEqual(len(primaries), 2)
                self.assertIn(marker, json.dumps(primaries[0]["body"]))
                self.assertTrue(self.carries_checkpoint(primaries[1]))
                self.assertEqual(len(self.compaction_requests()), 1)
                self.assertEqual(sum(message.get("itemID") == item_id for message in self.history(session_id)), 1)
                history_result = self.server.command("session.history", sessionID=session_id)
                messages = history_result["messages"]
                prompt_index = next(index for index, message in enumerate(messages) if message.get("itemID") == item_id)
                self.assertTrue(any(message.get("role") == "assistant" and answer in json.dumps(message) for message in messages[prompt_index + 1:]))
                self.assertEqual(history_result.get("lastExecution", {}).get("status"), "completed")
                auto = self.auto_events(session_id)
                self.assertEqual(sum(event.get("type") == "session.compaction.started" for event in auto), 1)
                self.assertEqual(sum(event.get("type") == "session.compaction.ended" for event in auto), 1)
                self.assertFalse(any(event.get("type") == "session.compaction.failed" for event in auto))

    def test_of_r02_r03_repeated_context_rejections_are_bounded_and_clip_old_history(self):
        self.start()
        session_id = self.create()
        self.exchange_history(session_id)
        marker = "OF_R02_RETRY_" + uuid.uuid4().hex
        self.provider.overflow_markers.add(marker)
        self.provider.compaction_overflow = True
        item_id = "user-" + uuid.uuid4().hex
        self.server.command("session.prompt", sessionID=session_id, itemID=item_id, text=marker)
        self.server.command("session.awaitIdle", sessionID=session_id)
        attempts = self.compaction_requests()
        self.assertGreaterEqual(len(attempts), 2)
        self.assertLessEqual(len(attempts), 5)
        self.assertTrue(all("OLDER_EXCHANGE_" in json.dumps(attempt["body"]) for attempt in attempts[:1]))
        shortened = [json.dumps(attempt["body"]) for attempt in attempts[1:]]
        self.assertTrue(any("[User]:" in body for body in shortened))
        self.assertTrue(any("OLDER_EXCHANGE_0_" not in body and "OLDER_EXCHANGE_7_" in body for body in shortened))
        self.assertEqual(sum(message.get("itemID") == item_id for message in self.history(session_id)), 1)

    def test_of_r04_tool_stripping_preserves_newest_exchange_and_prior_checkpoint(self):
        self.start()
        session_id = self.create()
        self.prompt(session_id, "OF_R04_CHECKPOINT_BASELINE")
        self.server.command("session.compact", sessionID=session_id, itemID="manual-" + uuid.uuid4().hex, delivery="steer")
        self.server.command("session.awaitIdle", sessionID=session_id)
        self.exchange_history(session_id)
        marker = "OF_R04_NEWEST_EXCHANGE_" + uuid.uuid4().hex
        self.provider.overflow_markers.add(marker)
        self.provider.compaction_overflow = True
        self.server.command("session.prompt", sessionID=session_id, itemID="user-" + uuid.uuid4().hex, text=marker)
        self.server.command("session.awaitIdle", sessionID=session_id)
        primary = self.primary_requests(marker)[0]["body"]
        self.assertTrue(primary.get("tools"), "the public read profile exposes tools before compaction")
        attempts = [attempt for attempt in self.compaction_requests() if marker in json.dumps(attempt["body"])]
        following = [json.dumps(attempt["body"]) for attempt in attempts[1:]]
        self.assertTrue(any("tools" not in attempt["body"] or not attempt["body"].get("tools") for attempt in attempts[1:]))
        self.assertTrue(any("OLDER_EXCHANGE_0_" not in body and marker in body for body in following))
        checkpoint = next(message for message in self.history(session_id) if message.get("type") == "compaction" and message.get("status") == "completed")
        checkpoint_native = json.dumps(checkpoint.get("native", {}))
        checkpoint_part = next(
            part
            for message in checkpoint.get("native", {}).get("messages", [])
            for part in message.get("content", [])
            if part.get("type") == "compaction"
        )
        checkpoint_id = checkpoint_part.get("id")
        checkpoint_cipher = checkpoint_part.get("encrypted")
        for attempt in attempts:
            self.assertTrue(any(
                item.get("type") == "compaction"
                and item.get("id") == checkpoint_id
                and item.get("encrypted_content") == checkpoint_cipher
                for item in attempt["body"].get("input", [])
                if isinstance(item, dict)
            ))
        self.assertIn("OF_R04_CHECKPOINT_BASELINE", checkpoint_native)

    def test_of_r05_visible_output_failure_does_not_start_compaction(self):
        self.start()
        session_id = self.create()
        marker = "OF_R05_AFTER_OUTPUT_" + uuid.uuid4().hex
        self.provider.after_output_markers.add(marker)
        self.prompt(session_id, marker)
        self.assertEqual(len(self.compaction_requests()), 0)
        history = json.dumps(self.history(session_id))
        self.assertIn("VISIBLE_BEFORE_OVERFLOW", history)
        self.assertTrue(any(message.get("role") == "user" and marker in json.dumps(message) for message in self.history(session_id)))
        execution = self.server.command("session.history", sessionID=session_id).get("lastExecution", {})
        self.assertEqual(execution.get("status"), "failed")
        self.assertFalse(any(event.get("type") == "session.compaction.started" and event.get("data", {}).get("reason") == "auto" for event in self.events(session_id)))

    def test_of_r03_usage_measurement_is_scoped_to_the_reporting_provider(self):
        self.start()
        session_id = self.create()
        self.provider.reported_usage = {
            "input_tokens": 40000,
            "output_tokens": 8,
            "total_tokens": 40008,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        }
        older = self.prompt(session_id, "OF_R03_OLDER_EXCHANGE_" + "a" * 500)
        newer = self.prompt(session_id, "OF_R03_NEWER_EXCHANGE_" + "b" * 500)
        self.assertTrue(any(message.get("itemID") == older for message in self.history(session_id)))
        self.assertTrue(any(message.get("itemID") == newer for message in self.history(session_id)))
        first_overflow = "OF_R03_SAME_PROVIDER_" + uuid.uuid4().hex
        self.provider.overflow_markers.add(first_overflow)
        self.prompt(session_id, first_overflow)
        same_provider_attempts = [request for request in self.compaction_requests() if first_overflow in json.dumps(request["body"])]
        self.assertEqual(len(same_provider_attempts), 1)
        same_provider_body = json.dumps(same_provider_attempts[0]["body"])
        self.assertIn("OF_R03_OLDER_EXCHANGE_", same_provider_body)
        self.assertIn("OF_R03_NEWER_EXCHANGE_", same_provider_body)

        self.server.close()
        self.server = None
        self.provider.close()
        self.provider = OverflowProvider()
        self.provider.compaction_failures_remaining = 1
        self.start("xai-responses")
        second_overflow = "OF_R03_NEW_PROVIDER_" + uuid.uuid4().hex
        self.provider.overflow_markers.add(second_overflow)
        self.prompt(session_id, second_overflow)
        new_provider_attempts = [request for request in self.compaction_requests() if second_overflow in json.dumps(request["body"])]
        self.assertGreaterEqual(len(new_provider_attempts), 2)
        self.assertLessEqual(len(new_provider_attempts), 5)
        self.assertTrue(all(request["path"].endswith("/responses/compact") for request in new_provider_attempts))
        shortened_bodies = [json.dumps(request["body"]) for request in new_provider_attempts[1:]]
        self.assertTrue(any("[User]:" in body and second_overflow in body for body in shortened_bodies))
        self.assertTrue(any("OF_R03_NEWER_EXCHANGE_" not in body and second_overflow in body for body in shortened_bodies))


if __name__ == "__main__":
    unittest.main()
