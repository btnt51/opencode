"""Public compaction-control behavior checks (4-065)."""

import importlib.util
import json
import threading
import time
import unittest
import uuid
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "m3-native-window" / "test_native_window.py"
spec = importlib.util.spec_from_file_location("m3_native_window_fixture", FIXTURE)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class ControlledProvider:
    """Local Responses endpoint with observable holds and failures."""

    def __init__(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        self.requests = []
        self.hold_primary = False
        self.hold_compaction = False
        self.fail_compaction = False
        self.primary_entered = threading.Event()
        self.compaction_entered = threading.Event()
        self.release_primary = threading.Event()
        self.release_compaction = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                record = {"path": self.path, "body": payload}
                owner.requests.append(record)
                trigger = any(
                    item.get("type") == "compaction_trigger"
                    for item in payload.get("input", [])
                    if isinstance(item, dict)
                )
                if trigger and owner.hold_compaction:
                    owner.compaction_entered.set()
                    owner.release_compaction.wait(12)
                if not trigger and owner.hold_primary:
                    owner.primary_entered.set()
                    owner.release_primary.wait(12)
                if trigger and owner.fail_compaction:
                    record["status"] = 503
                    self.send_response(503)
                    self.send_header("x-should-retry", "false")
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"fixture compaction failure"}}')
                    return

                if trigger:
                    result = {"id": "fixture-compaction-response", "status": "completed", "output": [{"type": "compaction", "id": "fixture-checkpoint", "encrypted_content": "fixture-opaque"}]}
                    events = [{"type": "response.completed", "response": result}]
                else:
                    message = {"id": "fixture-message", "type": "message", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "CC_ANSWER", "annotations": []}]}
                    result = {"id": "fixture-primary-response", "status": "completed", "output": [message]}
                    events = [
                        {"type": "response.created", "response": {"id": result["id"], "status": "in_progress"}},
                        {"type": "response.output_item.added", "output_index": 0, "item": {"id": message["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                        {"type": "response.content_part.added", "output_index": 0, "content_index": 0, "item_id": message["id"], "part": {"type": "output_text", "text": ""}},
                        {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": message["id"], "delta": "CC_ANSWER"},
                        {"type": "response.output_text.done", "output_index": 0, "content_index": 0, "item_id": message["id"], "text": "CC_ANSWER"},
                        {"type": "response.content_part.done", "output_index": 0, "content_index": 0, "item_id": message["id"], "part": message["content"][0]},
                        {"type": "response.output_item.done", "output_index": 0, "item": message},
                        {"type": "response.completed", "response": result},
                    ]
                encoded = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events)
                self.send_response(200)
                record["status"] = 200
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def release_holds(self):
        self.release_primary.set()
        self.release_compaction.set()

    def close(self):
        self.release_holds()
        self.httpd.shutdown()
        self.httpd.server_close()


class CompactionControlTests(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.temporary = tempfile.TemporaryDirectory(prefix="m3-compaction-control-")
        self.root = Path(self.temporary.name)
        self.provider = ControlledProvider()
        self.server = fixture.Server(self.root, self.provider, "openai-responses")
        self.sid = "cc-" + uuid.uuid4().hex
        self.create(self.sid)

    def tearDown(self):
        self.provider.release_holds()
        if self.server:
            self.server.close()
        self.provider.close()
        self.temporary.cleanup()

    def create(self, sid):
        status, response = self.request(
            "POST",
            "/api/session",
            {"id": sid, "location": {"directory": str(self.server.directory)}},
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["data"]["id"], sid)
        status, current = self.request("GET", f"/api/session/{sid}")
        self.assertEqual(status, 200)
        self.assertEqual(current["data"]["id"], sid)

    def request(self, method, path, body=None):
        import base64
        import urllib.error
        import urllib.request

        data = None if body is None else json.dumps(body).encode()
        authorization = base64.b64encode(("opencode:" + self.server.token).encode()).decode()
        request = urllib.request.Request(
            self.server.base + path,
            data=data,
            method=method,
            headers={"Authorization": "Basic " + authorization, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def compact(self, sid, item_id, delivery=None):
        body = {"id": item_id}
        if delivery is not None:
            body["delivery"] = delivery
        return self.request("POST", f"/api/session/{sid}/compact", body)

    def compaction_calls(self):
        return [
            request
            for request in self.provider.requests
            if any(
                item.get("type") == "compaction_trigger"
                for item in request["body"].get("input", [])
                if isinstance(item, dict)
            )
        ]

    def inbox(self, sid):
        status, response = self.request("GET", f"/api/session/{sid}/inbox")
        self.assertEqual(status, 200)
        return response["data"]

    def history(self, sid):
        return self.server.command("session.history", sessionID=sid)["messages"]

    def idle(self, sid):
        self.server.command("session.awaitIdle", sessionID=sid)

    def prompt(self, sid, text, item_id=None):
        self.server.command(
            "session.prompt",
            sessionID=sid,
            itemID=item_id or "user-" + uuid.uuid4().hex,
            text=text,
        )
        self.idle(sid)

    def admit_prompt(self, sid, text):
        self.server.command(
            "session.prompt",
            sessionID=sid,
            itemID="user-" + uuid.uuid4().hex,
            text=text,
            resume=True,
            delivery="steer",
        )

    def logs(self, sid):
        return self.server.log(sid)

    def successful_compaction(self, sid, item_id):
        events = self.logs(sid)
        starts = [
            (index, event)
            for index, event in enumerate(events)
            if event.get("type") == "session.compaction.started"
            and event.get("data", {}).get("inputID") == item_id
        ]
        self.assertEqual(len(starts), 1)
        start_index, start = starts[0]
        start_seq = start.get("durable", {}).get("seq", 0)
        next_start = next(
            (
                event.get("durable", {}).get("seq", 0)
                for event in events[start_index + 1 :]
                if event.get("type") == "session.compaction.started"
                and event.get("durable", {}).get("seq", 0) > start_seq
            ),
            None,
        )
        terminals = [
            event
            for event in events[start_index + 1 :]
            if event.get("type") in ("session.compaction.ended", "session.compaction.failed")
            and event.get("durable", {}).get("seq", 0) > start_seq
            and (next_start is None or event.get("durable", {}).get("seq", 0) < next_start)
        ]
        self.assertEqual(len(terminals), 1)
        self.assertEqual(terminals[0].get("type"), "session.compaction.ended")
        self.assertEqual(terminals[0].get("data", {}).get("sessionID"), sid)
        return start, terminals[0]

    def test_cc_r01_duplicate_pending_admission_and_conflicts(self):
        self.provider.hold_primary = True
        worker = threading.Thread(target=lambda: self.admit_prompt(self.sid, "ordinary response hold"), daemon=True)
        worker.start()
        try:
            self.assertTrue(self.provider.primary_entered.wait(12), "provider observed held ordinary response")
            item_id = "cc-item-" + uuid.uuid4().hex
            status, first = self.compact(self.sid, item_id, delivery="queue")
            self.assertEqual(status, 200)
            receipt = first["data"]
            self.assertEqual(receipt["id"], item_id)
            self.assertEqual(receipt["delivery"], "queue")
            self.assertTrue(receipt.get("time"))
            self.assertEqual(self.compact(self.sid, item_id), (200, {"data": receipt}))
            simultaneous = []
            threads = [
                threading.Thread(target=lambda candidate=candidate: simultaneous.append(self.compact(self.sid, candidate)), daemon=True)
                for candidate in ("retry-" + uuid.uuid4().hex, "retry-" + uuid.uuid4().hex)
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=15)
            self.assertTrue(all(not thread.is_alive() for thread in threads))
            self.assertEqual(len(simultaneous), 2)
            for result_status, response in simultaneous:
                self.assertEqual(result_status, 200)
                self.assertEqual(response["data"], receipt)
            self.assertEqual(self.inbox(self.sid), [receipt])

            other = "cc-" + uuid.uuid4().hex
            self.create(other)
            self.assertEqual(self.compact(other, item_id)[0], 409)
            occupied_user = "occupied-" + uuid.uuid4().hex
            self.server.command("session.prompt", sessionID=self.sid, itemID=occupied_user, text="occupied id", resume=False, delivery="queue")
            self.assertEqual(self.compact(self.sid, occupied_user)[0], 409)
            self.assertEqual(self.compact("unknown-" + uuid.uuid4().hex, "unknown-item")[0], 404)
        finally:
            self.provider.release_primary.set()
            worker.join(timeout=15)
            self.assertFalse(worker.is_alive(), "held provider request settled after release")
        self.idle(self.sid)

    def test_cc_r02_delivery_cancel_reuse_and_failed_delivered_reuse(self):
        self.provider.hold_primary = True
        worker = threading.Thread(target=lambda: self.admit_prompt(self.sid, "ordinary response held during cancellation"), daemon=True)
        worker.start()
        item_id = "cc-cancel-" + uuid.uuid4().hex
        try:
            self.assertTrue(self.provider.primary_entered.wait(12), "provider observed held ordinary response")
            status, _ = self.compact(self.sid, item_id)
            self.assertEqual(status, 200)
            patch_status, _ = self.request("PATCH", f"/api/session/{self.sid}/inbox/{item_id}", {"delivery": "queue"})
            self.assertEqual(patch_status, 204)
            self.assertEqual(self.inbox(self.sid)[0]["delivery"], "queue")
            delete_status, _ = self.request("DELETE", f"/api/session/{self.sid}/inbox/{item_id}")
            self.assertEqual(delete_status, 204)
            self.assertEqual(self.request("DELETE", f"/api/session/{self.sid}/inbox/{item_id}")[0], 204)
            self.assertEqual(self.inbox(self.sid), [])
            cancellation = [event for event in self.logs(self.sid) if event.get("type") == "session.inbox.cancelled" and event.get("data", {}).get("inboxID") == item_id]
            self.assertEqual(len(cancellation), 1)
            self.assertEqual(self.compaction_calls(), [])
            self.assertFalse(any(message.get("type") == "compaction" for message in self.history(self.sid)))
        finally:
            self.provider.release_primary.set()
            worker.join(timeout=15)
            self.assertFalse(worker.is_alive(), "held provider request settled after release")
        self.idle(self.sid)

        self.provider.fail_compaction = True
        status, readmitted = self.compact(self.sid, item_id)
        self.assertEqual(status, 200)
        self.assertEqual(readmitted["data"]["id"], item_id)
        self.idle(self.sid)
        failed_history = [message for message in self.history(self.sid) if message.get("type") == "compaction" and message.get("status") == "failed"]
        self.assertEqual(len(failed_history), 1)
        self.assertEqual(self.compact(self.sid, item_id)[0], 409)

    def test_cc_r03_success_failure_and_advisory_resume(self):
        self.prompt(self.sid, "CC prior answer marker")
        item_id = "cc-success-" + uuid.uuid4().hex
        before = len(self.provider.requests)
        status, _ = self.compact(self.sid, item_id)
        self.assertEqual(status, 200)
        self.idle(self.sid)
        successful_facts = self.successful_compaction(self.sid, item_id)
        _, terminal = successful_facts
        self.assertEqual(terminal.get("data", {}).get("sessionID"), self.sid)
        self.assertEqual(self.inbox(self.sid), [])
        history = self.history(self.sid)
        self.assertTrue(any(message.get("type") == "compaction" and message.get("status") == "completed" for message in history))
        executions = len(self.provider.requests)
        self.assertGreater(executions, before)
        compactions_before_resume = self.compaction_calls()
        self.server.command("session.resume", sessionID=self.sid)
        self.idle(self.sid)
        self.assertEqual(self.compaction_calls(), compactions_before_resume)
        self.assertEqual(self.successful_compaction(self.sid, item_id), successful_facts)

        self.prompt(self.sid, "CC failure after checkpoint")
        self.provider.fail_compaction = True
        failed_id = "cc-failed-" + uuid.uuid4().hex
        prior_history = self.history(self.sid)
        status, _ = self.compact(self.sid, failed_id)
        self.assertEqual(status, 200)
        self.idle(self.sid)
        failure_events = [event for event in self.logs(self.sid) if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("inputID") == failed_id]
        self.assertEqual(len(failure_events), 1)
        self.assertIn("error", failure_events[0].get("data", {}))
        failed_call = [call for call in self.compaction_calls() if any(item.get("type") == "compaction_trigger" for item in call["body"].get("input", []) if isinstance(item, dict)) and call.get("status") == 503]
        self.assertTrue(failed_call)
        self.assertTrue(failure_events[0].get("data", {}).get("error", {}).get("message"))
        self.assertTrue(any(message.get("type") == "compaction" and message.get("status") == "completed" for message in self.history(self.sid)))
        self.assertEqual(len([message for message in self.history(self.sid) if message.get("type") == "compaction" and message.get("status") == "failed"]), 1)
        failed_history = self.history(self.sid)
        self.assertEqual(failed_history[:len(prior_history)], prior_history)

    def test_cc_r04_active_delete_interrupt_and_new_control(self):
        self.prompt(self.sid, "CC checkpoint before active cancellation")
        self.compact(self.sid, "cc-prior-" + uuid.uuid4().hex)
        self.idle(self.sid)
        prior_checkpoints = [message for message in self.history(self.sid) if message.get("type") == "compaction" and message.get("status") == "completed"]
        self.assertTrue(prior_checkpoints)
        self.prompt(self.sid, "CC active operation followup")
        item_id = "cc-active-" + uuid.uuid4().hex
        self.provider.hold_compaction = True
        status, _ = self.compact(self.sid, item_id)
        self.assertEqual(status, 200)
        try:
            self.assertTrue(self.provider.compaction_entered.wait(10), "provider observed active compaction")
            self.assertEqual(self.request("DELETE", f"/api/session/{self.sid}/inbox/{item_id}")[0], 204)
            held_events = self.logs(self.sid)
            held_starts = [event for event in held_events if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == item_id]
            self.assertEqual(len(held_starts), 1)
            held_start_seq = held_starts[0].get("durable", {}).get("seq", 0)
            self.assertFalse(any(event.get("type") in ("session.compaction.ended", "session.compaction.failed") and event.get("durable", {}).get("seq", 0) > held_start_seq for event in held_events))
            self.assertIn(self.sid, self.server.command("session.execution.active"))
            interrupted = {}

            def interrupt_active():
                try:
                    interrupted["result"] = self.server.command("session.interrupt", sessionID=self.sid, awaitSettlement=True)
                except Exception:
                    interrupted["error"] = True

            interrupt = threading.Thread(target=interrupt_active, daemon=True)
            interrupt.start()
            time.sleep(0.1)
        finally:
            self.provider.release_compaction.set()
        interrupt.join(timeout=15)
        self.assertFalse(interrupt.is_alive())
        self.assertNotIn("error", interrupted)
        self.idle(self.sid)
        events = self.logs(self.sid)
        failures = [event for event in events if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("inputID") == item_id]
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0].get("data", {}).get("error", {}).get("type"), "aborted")
        self.assertTrue(failures[0].get("data", {}).get("error", {}).get("message"))
        starts = [event for event in events if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == item_id]
        self.assertEqual(len(starts), 1)
        start_seq = starts[0].get("durable", {}).get("seq", 0)
        terminals = [event for event in events if event.get("type") in ("session.compaction.ended", "session.compaction.failed") and event.get("durable", {}).get("seq", 0) > start_seq]
        self.assertEqual(terminals, failures)
        self.assertEqual(self.inbox(self.sid), [])
        self.assertTrue(any(json.dumps(checkpoint) in json.dumps(self.history(self.sid)) for checkpoint in prior_checkpoints))

        self.provider.hold_compaction = False
        self.provider.fail_compaction = False
        self.prompt(self.sid, "CC ordinary work after aborted compaction")
        next_id = "cc-after-abort-" + uuid.uuid4().hex
        self.assertEqual(self.compact(self.sid, next_id)[0], 200)
        self.idle(self.sid)
        self.successful_compaction(self.sid, next_id)

    def test_cc_r05_cancellation_and_terminal_results_persist_independently(self):
        other = "cc-" + uuid.uuid4().hex
        self.create(other)
        self.provider.hold_primary = True
        worker = threading.Thread(target=lambda: self.admit_prompt(self.sid, "ordinary response held for persisted cancellation"), daemon=True)
        worker.start()
        cancelled_id = "cc-persist-cancel-" + uuid.uuid4().hex
        try:
            self.assertTrue(self.provider.primary_entered.wait(12), "provider observed held ordinary response")
            self.assertEqual(self.compact(self.sid, cancelled_id)[0], 200)
            self.assertEqual(self.request("DELETE", f"/api/session/{self.sid}/inbox/{cancelled_id}")[0], 204)
            self.assertEqual(self.compaction_calls(), [])
        finally:
            self.provider.release_primary.set()
            worker.join(timeout=15)
            self.assertFalse(worker.is_alive(), "held provider request settled after release")
        self.idle(self.sid)
        completed_id = "cc-persist-complete-" + uuid.uuid4().hex
        self.prompt(self.sid, "CC persistence checkpoint")
        self.assertEqual(self.compact(self.sid, completed_id)[0], 200)
        self.idle(self.sid)
        self.prompt(other, "CC independent session checkpoint")
        second_id = "cc-other-" + uuid.uuid4().hex
        self.assertEqual(self.compact(other, second_id)[0], 200)
        self.idle(other)
        prior_success, prior_success_terminal = self.successful_compaction(self.sid, completed_id)
        other_success, other_success_terminal = self.successful_compaction(other, second_id)
        self.prompt(self.sid, "CC failed result before reopen")
        other_history_before_failure = self.history(other)
        prior_failed_history = self.history(self.sid)
        self.provider.fail_compaction = True
        failed_id = "cc-persist-failed-" + uuid.uuid4().hex
        self.assertEqual(self.compact(self.sid, failed_id)[0], 200)
        self.idle(self.sid)
        self.assertEqual(self.history(self.sid)[:len(prior_failed_history)], prior_failed_history)
        failed_result = [message for message in self.history(self.sid) if message.get("type") == "compaction" and message.get("status") == "failed"]
        self.assertEqual(len(failed_result), 1)
        self.assertTrue(any(call.get("status") == 503 for call in self.compaction_calls()))
        self.assertEqual(self.history(other), other_history_before_failure)
        first_history = self.history(self.sid)
        other_history = self.history(other)
        first_calls = len(self.provider.requests)

        self.server.close()
        self.server = fixture.Server(self.root, self.provider, "openai-responses")
        self.assertEqual(self.history(self.sid), first_history)
        self.assertEqual(self.history(other), other_history)
        self.assertEqual(self.inbox(self.sid), [])
        self.assertEqual(len(self.provider.requests), first_calls)
        self.assertTrue(any(event.get("type") == "session.inbox.cancelled" and event.get("data", {}).get("inboxID") == cancelled_id for event in self.logs(self.sid)))
        self.successful_compaction(self.sid, completed_id)
        prior_failure_events = [event for event in self.logs(self.sid) if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("inputID") == failed_id]
        self.assertEqual(len(prior_failure_events), 1)
        self.assertFalse(any(event.get("type") == "session.compaction.failed" and event.get("data", {}).get("inputID") == failed_id for event in self.logs(other)))
        self.assertFalse(any(cancelled_id in json.dumps(event) for event in self.logs(other)))
        persisted_events = [
            event
            for event in self.logs(self.sid)
            if (event.get("type") == "session.inbox.cancelled" and event.get("data", {}).get("inboxID") == cancelled_id)
            or event == prior_success
            or event == prior_success_terminal
            or event == prior_failure_events[0]
        ]
        self.assertIn(prior_success, persisted_events)
        self.assertIn(prior_success_terminal, persisted_events)
        self.assertIn(prior_failure_events[0], persisted_events)
        self.provider.fail_compaction = False
        calls_before_reuse = len(self.compaction_calls())
        self.prompt(self.sid, "CC ordinary context before re-admitted cancelled operation")
        self.assertTrue(any(message.get("role") == "user" and "CC ordinary context before re-admitted cancelled operation" in json.dumps(message) for message in self.history(self.sid)))
        status, re_admitted = self.compact(self.sid, cancelled_id)
        self.assertEqual(status, 200)
        self.assertEqual(re_admitted["data"]["id"], cancelled_id)
        self.idle(self.sid)
        reused_start, reused_terminal = self.successful_compaction(self.sid, cancelled_id)
        self.assertEqual(reused_start.get("data", {}).get("inputID"), cancelled_id)
        self.assertGreater(reused_terminal.get("durable", {}).get("seq", 0), prior_success_terminal.get("durable", {}).get("seq", 0))
        self.assertEqual(len(self.compaction_calls()), calls_before_reuse + 1)
        final_events = self.logs(self.sid)
        self.assertIn(prior_success, final_events)
        self.assertIn(prior_success_terminal, final_events)
        self.assertIn(prior_failure_events[0], final_events)
        self.assertEqual(len([event for event in final_events if event.get("type") == "session.inbox.cancelled" and event.get("data", {}).get("inboxID") == cancelled_id]), 1)
        self.successful_compaction(other, second_id)


if __name__ == "__main__":
    unittest.main()
