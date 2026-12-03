"""Public checks that interrupting an idle Session is a no-op."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
E2E = HERE.parents[1]
TUI_SPEC = importlib.util.spec_from_file_location("idle_interrupt_tui_helper", E2E / "test_tui_mvp.py")
TUI = importlib.util.module_from_spec(TUI_SPEC)
TUI_SPEC.loader.exec_module(TUI)
LOG_SPEC = importlib.util.spec_from_file_location(
    "idle_interrupt_log_helper", E2E / "tests/m3-session-log/test_m3_session_log.py"
)
LOG = importlib.util.module_from_spec(LOG_SPEC)
LOG_SPEC.loader.exec_module(LOG)


class IdleInterruptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-idle-interrupt-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.await_count = 0
        self.provider = TUI.Provider()
        self.addCleanup(self.provider.close)
        self.app = TUI.App(self, provider=self.provider, root=self.root)
        self.addCleanup(self.close_app)

    def close_app(self):
        if self.app is not None:
            self.app.close()
            self.app = None

    def reopen(self):
        self.app.stop()
        self.app = TUI.App(self, provider=self.provider, root=self.root)

    def page(self, session_id, suffix):
        status, response = self.app.call("GET", f"/api/session/{session_id}/{suffix}")
        self.assertEqual(status, 200)
        return response["data"]

    def durable_log(self, session_id):
        stream = LOG.LogStream(self.app.base, session_id, follow=False)
        events = []
        try:
            while True:
                item = stream.next()
                if item.get("type") == "log.synced":
                    return events
                events.append(item)
        finally:
            stream.close()

    def await_idle(self, session_id):
        self.await_count += 1
        command = {
            "id": f"await-idle-{session_id}-{self.await_count}",
            "op": "session.awaitIdle",
            "sessionID": session_id,
        }
        request = Request(
            self.app.base + "/experimental/m2/command",
            data=json.dumps(command).encode(),
            headers={
                "Authorization": "Bearer " + TUI.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {
                "id": command["id"], "ok": True, "result": None,
            })

    def idle_snapshot(self, session_id):
        status, active = self.app.call("GET", "/api/session/active")
        self.assertEqual(status, 200)
        return {
            "active": active["data"],
            "inbox": self.page(session_id, "inbox"),
            "messages": self.page(session_id, "message?limit=100&order=asc"),
            "log": self.durable_log(session_id),
        }

    def assert_empty(self, snapshot):
        self.assertEqual(snapshot["active"], {})
        self.assertEqual(snapshot["inbox"], [])
        self.assertEqual(snapshot["messages"], [])

    def assert_pending_user(self, snapshot, item_id, text):
        self.assertEqual(snapshot["active"], {})
        self.assertEqual(snapshot["messages"], [])
        self.assertEqual(len(snapshot["inbox"]), 1)
        self.assertEqual(snapshot["inbox"][0]["id"], item_id)
        self.assertEqual(snapshot["inbox"][0]["type"], "user")
        self.assertEqual(snapshot["inbox"][0]["delivery"], "queue")
        self.assertEqual(snapshot["inbox"][0]["payload"]["text"], text)

    def assert_idle_interrupt_noop(self, session_id, before):
        self.assertEqual(self.idle_snapshot(session_id), before)
        watch = self.app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, body = self.app.call("POST", f"/api/session/{session_id}/interrupt")
            self.assertEqual((status, body), (200, {"interrupted": False}))
            self.await_idle(session_id)
            observed = watch.collect(lambda _event: False, timeout=1)
            self.assertFalse(any(
                event.get("type", "").startswith("session.execution.")
                and event.get("data", {}).get("sessionID") == session_id
                for event in observed
            ))
            self.assertEqual(self.idle_snapshot(session_id), before)
            self.assertEqual(self.provider.requests, [])
        finally:
            watch.close()

    def test_idle_interrupt_is_noop_before_queue_and_after_reopen(self):
        session_id = self.app.create()["id"]

        initial = self.idle_snapshot(session_id)
        self.assert_empty(initial)
        self.assert_idle_interrupt_noop(session_id, initial)

        item_id = "idle-queued-input"
        text = "admit without resuming"
        status, response = self.app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id,
            "text": text,
            "delivery": "queue",
            "resume": False,
        })
        self.assertEqual(status, 200)
        self.assertEqual(response["data"]["id"], item_id)
        pending = self.idle_snapshot(session_id)
        self.assert_pending_user(pending, item_id, text)
        self.assert_idle_interrupt_noop(session_id, pending)

        self.reopen()
        self.assertEqual(self.idle_snapshot(session_id), pending)
        self.assert_idle_interrupt_noop(session_id, pending)
