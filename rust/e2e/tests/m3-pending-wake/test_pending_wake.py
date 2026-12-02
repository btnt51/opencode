"""Public V2 checks for waking and delivering updated pending inbox items."""

import base64
import importlib.util
import json
import queue
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
E2E = HERE.parents[1]
TUI_SPEC = importlib.util.spec_from_file_location("pending_wake_tui_helper", E2E / "test_tui_mvp.py")
TUI = importlib.util.module_from_spec(TUI_SPEC)
TUI_SPEC.loader.exec_module(TUI)
RETRY_SPEC = importlib.util.spec_from_file_location("pending_wake_retry_helper", E2E / "test_m3b_retry.py")
RETRY = importlib.util.module_from_spec(RETRY_SPEC)
RETRY_SPEC.loader.exec_module(RETRY)


class PendingWakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-pending-wake-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.provider = None
        self.app = None
        self.addCleanup(self.close_provider)
        self.addCleanup(self.close_app)

    def start_app(self):
        self.provider = TUI.Provider()
        self.app = TUI.App(self, provider=self.provider, root=self.root)

    def close_provider(self):
        if self.provider is not None:
            self.provider.close()
            self.provider = None

    def close_app(self):
        if self.app is not None:
            self.app.close()
            self.app = None

    def admit(self, session_id, item_id, text, delivery="queue", resume=False, metadata=None):
        status, result = self.app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id,
            "text": text,
            "metadata": metadata,
            "delivery": delivery,
            "resume": resume,
        })
        self.assertEqual(status, 200)
        return result["data"]

    def inbox(self, session_id):
        status, result = self.app.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        return result["data"]

    def patch(self, session_id, item_id, delivery):
        return self.app.call("PATCH", f"/api/session/{session_id}/inbox/{item_id}", {"delivery": delivery})

    def log(self, session_id):
        return self.read_log(self.app.base, TUI.TOKEN, session_id)

    @staticmethod
    def read_log(base, token, session_id):
        path = f"/api/experimental/session/{session_id}/log?{urlencode({'follow': 'false'})}"
        headers = {
            "Authorization": "Basic " + base64.b64encode(("opencode:" + token).encode()).decode(),
            "Accept": "text/event-stream",
        }
        request = Request(base + path, headers=headers)
        events = []
        with urlopen(request, timeout=8) as response:
            data = []
            for line in response:
                if line in (b"\n", b"\r\n"):
                    if data:
                        event = json.loads(b"".join(data))
                        events.append(event)
                        if event.get("type") == "log.synced":
                            return events
                        data = []
                    continue
                if line.startswith(b"data:"):
                    data.append(line[5:].strip() + b"\n")
        return events

    def test_idle_queue_to_steer_wakes_once_without_changing_item(self):
        self.start_app()
        session_id = self.app.create()["id"]
        metadata = {"origin": "wake-case", "sequence": 7}
        receipt = self.admit(session_id, "wake-item", "process this queued item", metadata=metadata)
        self.assertEqual(self.provider.requests, [])
        self.assertEqual(receipt["payload"], {"text": "process this queued item", "metadata": metadata})

        watch = self.app.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        self.assertEqual(self.patch(session_id, "wake-item", "steer"), (204, None))
        events = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded"
            and event.get("data", {}).get("sessionID") == session_id,
            timeout=10,
        )

        self.assertEqual(len(self.provider.requests), 1)
        user_inputs = [message["content"] for message in self.provider.requests[0]["messages"]
                       if message.get("role") == "user"]
        self.assertEqual(user_inputs, ["process this queued item"])
        delivered = [event for event in events if event.get("type") == "session.inbox.delivered"
                     and event.get("data", {}).get("inboxID") == "wake-item"]
        self.assertEqual(len(delivered), 1)
        self.assertEqual(self.inbox(session_id), [])

        status, messages = self.app.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")
        self.assertEqual(status, 200)
        user_messages = [message for message in messages["data"]
                         if message.get("type") == "user" and message.get("id") == "wake-item"]
        self.assertEqual(len(user_messages), 1)
        self.assertEqual(user_messages[0]["text"], "process this queued item")
        self.assertEqual(user_messages[0].get("metadata"), metadata)
        enqueued = [event for event in self.log(session_id)
                    if event.get("type") == "session.inbox.enqueued"
                    and event.get("data", {}).get("inboxID") == "wake-item"]
        self.assertEqual(len(enqueued), 1)
        self.assertEqual(enqueued[0]["data"]["item"]["payload"]["metadata"], metadata)

    def test_steer_to_queue_is_absent_from_next_step_then_delivers_once(self):
        client = RETRY.Client(
            self.temp.name,
            args=("--tui-compat", "on"),
            max_steps=4,
            tool_policy="none",
            timeout_ms=15000,
        )
        self.addCleanup(client.stop)
        provider = client.provider
        initial_gate = provider.gate()
        provider.add(body=RETRY.sse_text("first root answer"))
        next_gate = provider.gate()
        provider.add(body=RETRY.sse_text("second root answer"))
        provider.add(body=RETRY.sse_text("deliver the queued item"))

        status, created = self.v2_call(client.url, "POST", "/api/session", {
            "location": {"directory": str(client.project)},
        })
        self.assertEqual(status, 200)
        session_id = created["data"]["id"]
        status, _ = self.v2_call(client.url, "POST", f"/api/session/{session_id}/prompt", {
            "id": "root-R", "text": "begin the held request",
        })
        self.assertEqual(status, 200)
        _, first_gate = provider.received.get(timeout=8)
        self.assertIs(first_gate, initial_gate)

        root_period = client.event(
            "execution.period.started",
            lambda event: event.get("sessionID") == session_id,
            timeout=8,
        )
        initial_promotion = client.event(
            "inbox.promoted",
            lambda event: event.get("sessionID") == session_id and event.get("afterStep") == 0,
            timeout=8,
        )
        self.assertEqual(initial_promotion.get("itemID"), "root-R")
        self.assertEqual(initial_promotion.get("afterStep"), 0)
        for item_id, text in (("B", "positive-control steer B"), ("D", "demoted steer D")):
            status, admitted = self.v2_call(client.url, "POST", f"/api/session/{session_id}/prompt", {
                "id": item_id, "text": text, "metadata": {"item": item_id},
                "delivery": "steer", "resume": False,
            })
            self.assertEqual(status, 200)
            self.assertEqual(admitted["data"]["id"], item_id)
        self.assertEqual(self.v2_call(client.url, "PATCH",
                                      f"/api/session/{session_id}/inbox/D",
                                      {"delivery": "queue"}), (204, None))
        self.assertEqual(len(provider.requests), 1)

        initial_gate.release()
        second_request, second_gate = provider.received.get(timeout=10)
        self.assertIs(second_gate, next_gate)
        self.assertEqual(len(provider.requests), 2)
        request_users = [message.get("content") for message in second_request["messages"]
                         if message.get("role") == "user"]
        self.assertIn("begin the held request", request_users)
        self.assertIn("positive-control steer B", request_users)
        self.assertNotIn("demoted steer D", json.dumps(second_request["messages"]))
        self.assertTrue(any(message.get("role") == "assistant"
                            and message.get("content") == "first root answer"
                            for message in second_request["messages"]))

        promoted = client.event(
            "inbox.promoted",
            lambda event: event.get("sessionID") == session_id and event.get("afterStep", 0) > 0,
            timeout=8,
        )
        self.assertEqual(promoted.get("itemID"), "root-R")
        self.assertEqual(promoted.get("itemIDs"), ["B"])
        self.assertEqual(promoted.get("afterStep"), 1)
        self.assertEqual(promoted.get("periodID"), root_period.get("periodID"))

        status, inbox = self.v2_call(client.url, "GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        pending = [item for item in inbox["data"] if item.get("id") == "D"]
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["delivery"], "queue")
        current = client.history(session_id)
        self.assertEqual(current["lastExecution"]["status"], "running")
        self.assertEqual(current["lastExecution"]["itemID"], "root-R")
        self.assertEqual(sum(message.get("itemID") == "B" for message in current["messages"]), 1)
        self.assertFalse(any(message.get("itemID") == "D" for message in current["messages"]))
        seen = []
        while True:
            try:
                seen.append(client.seen_events.get_nowait())
            except queue.Empty:
                break
        promotions = [data for name, data in seen
                      if name == "inbox.promoted" and data.get("sessionID") == session_id]
        initial_promotions = [event for event in promotions if event.get("afterStep") == 0]
        mid_step_promotions = [event for event in promotions if event.get("afterStep", 0) > 0]
        self.assertEqual(len(initial_promotions), 1)
        self.assertEqual(initial_promotions[0].get("itemID"), "root-R")
        self.assertEqual([event.get("itemIDs") for event in mid_step_promotions], [["B"]])
        period_events = [data for name, data in seen
                         if name == "execution.period.started" and data.get("sessionID") == session_id]
        self.assertEqual([event.get("periodID") for event in period_events], [root_period.get("periodID")])
        before_release_log = self.read_log(client.url, RETRY.TOKEN, session_id)
        self.assertFalse(any(event.get("type") == "session.inbox.delivered"
                             and event.get("data", {}).get("inboxID") == "D"
                             for event in before_release_log))

        next_gate.release()
        deadline = time.monotonic() + 12
        resumed = False
        while time.monotonic() < deadline:
            status, inbox = self.v2_call(client.url, "GET", f"/api/session/{session_id}/inbox")
            self.assertEqual(status, 200)
            current = client.history(session_id)
            latest = current.get("lastExecution") or {}
            delivered = any(message.get("itemID") == "D" for message in current["messages"])
            if delivered and latest.get("status") == "completed" and latest.get("itemID") == "D":
                break
            pending_d = any(item.get("id") == "D" for item in inbox["data"])
            if pending_d and latest.get("status") != "running" and not resumed:
                self.assertEqual(self.resume(client.url, session_id, RETRY.TOKEN)[0], 200)
                resumed = True
            time.sleep(0.05)
        else:
            self.fail("queued item did not complete successfully at an eligible boundary")

        final = client.history(session_id)
        target_users = [message for message in final["messages"]
                        if message.get("role") == "user" and message.get("itemID") == "D"]
        self.assertEqual(len(target_users), 1)
        self.assertEqual(target_users[0]["content"], "demoted steer D")
        self.assertEqual(final["lastExecution"]["status"], "completed")
        self.assertEqual(final["lastExecution"]["itemID"], "D")
        after_release_log = self.read_log(client.url, RETRY.TOKEN, session_id)
        delivered_events = [event for event in after_release_log
                            if event.get("type") == "session.inbox.delivered"
                            and event.get("data", {}).get("inboxID") == "D"]
        self.assertEqual(len(delivered_events), 1)
        enqueued = [event for event in after_release_log
                    if event.get("type") == "session.inbox.enqueued"
                    and event.get("data", {}).get("inboxID") == "D"]
        self.assertEqual(len(enqueued), 1)
        status, messages = self.v2_call(client.url, "GET", f"/api/session/{session_id}/message?limit=30&order=asc")
        self.assertEqual(status, 200)
        visible = [message for message in messages["data"]
                   if message.get("id") == "D" and message.get("type") == "user"]
        self.assertEqual(len(visible), 1)
        self.assertEqual(visible[0]["text"], "demoted steer D")
        self.assertEqual(visible[0].get("metadata"), {"item": "D"})
        self.assertEqual(enqueued[0]["data"]["item"]["payload"], {
            "text": "demoted steer D", "metadata": {"item": "D"},
        })

    def test_reopened_profile_keeps_queue_mode_without_provider_call(self):
        self.start_app()
        session_id = self.app.create()["id"]
        metadata = {"keep": True}
        receipt = self.admit(session_id, "reopened-queue", "queued across profile reopen",
                             delivery="steer", metadata=metadata)
        self.assertEqual(self.provider.requests, [])
        self.assertEqual(self.patch(session_id, "reopened-queue", "queue"), (204, None))
        self.assertEqual(receipt["payload"], {"text": "queued across profile reopen", "metadata": metadata})

        self.app.stop()
        self.app = TUI.App(self, provider=self.provider, root=self.root)

        pending = self.inbox(session_id)
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["id"], "reopened-queue")
        self.assertEqual(pending[0]["delivery"], "queue")
        self.assertEqual(pending[0]["payload"], {
            "text": "queued across profile reopen", "metadata": metadata,
        })
        self.assertEqual(self.provider.requests, [])
        watch = self.app.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        self.assertEqual(self.resume(self.app.base, session_id, TUI.TOKEN)[0], 200)
        events = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded"
            and event.get("data", {}).get("sessionID") == session_id,
            timeout=10,
        )
        self.assertEqual(len(self.provider.requests), 1)
        self.assertEqual(len([event for event in events if event.get("type") == "session.inbox.delivered"
                              and event.get("data", {}).get("inboxID") == "reopened-queue"]), 1)
        status, messages = self.app.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")
        self.assertEqual(status, 200)
        users = [message for message in messages["data"]
                 if message.get("type") == "user" and message.get("id") == "reopened-queue"]
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["text"], "queued across profile reopen")
        self.assertEqual(users[0].get("metadata"), metadata)
        reopened_log = self.log(session_id)
        enqueued = [event for event in reopened_log
                    if event.get("type") == "session.inbox.enqueued"
                    and event.get("data", {}).get("inboxID") == "reopened-queue"]
        self.assertEqual(len(enqueued), 1)
        self.assertEqual(enqueued[0]["data"]["item"]["payload"]["metadata"], metadata)

    @staticmethod
    def v2_call(base, method, path, body=None, token=None):
        token = token or RETRY.TOKEN
        headers = {"Authorization": "Basic " + base64.b64encode(
            ("opencode:" + token).encode()).decode()}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(base + path, data=None if body is None else json.dumps(body).encode(),
                          headers=headers, method=method)
        try:
            with urlopen(request, timeout=8) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    @staticmethod
    def resume(base, session_id, token):
        payload = {"id": "resume-demoted", "op": "session.resume", "sessionID": session_id}
        request = Request(base + "/experimental/m2/command", data=json.dumps(payload).encode(),
                          headers={"Authorization": "Bearer " + token,
                                   "Content-Type": "application/json"})
        with urlopen(request, timeout=8) as response:
            return response.status, json.loads(response.read())


if __name__ == "__main__":
    unittest.main()
