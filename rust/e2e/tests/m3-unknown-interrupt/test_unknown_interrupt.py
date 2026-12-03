"""Black-box checks for interrupting an unknown Session."""

import importlib.util
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
E2E = HERE.parents[1]
TUI_SPEC = importlib.util.spec_from_file_location("unknown_interrupt_tui_helper", E2E / "test_tui_mvp.py")
TUI = importlib.util.module_from_spec(TUI_SPEC)
TUI_SPEC.loader.exec_module(TUI)
LOG_SPEC = importlib.util.spec_from_file_location(
    "unknown_interrupt_log_helper", E2E / "tests/m3-session-log/test_m3_session_log.py"
)
LOG = importlib.util.module_from_spec(LOG_SPEC)
LOG_SPEC.loader.exec_module(LOG)


class UnknownInterruptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-unknown-interrupt-")
        self.addCleanup(self.temp.cleanup)
        self.provider = TUI.Provider()
        self.addCleanup(self.provider.close)
        self.app = TUI.App(self, provider=self.provider, root=Path(self.temp.name))
        self.addCleanup(self.app.close)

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

    def snapshot(self, session_id):
        active_status, active = self.app.call("GET", "/api/session/active")
        self.assertEqual(active_status, 200)
        sessions_status, sessions = self.app.call("GET", "/api/session")
        self.assertEqual(sessions_status, 200)
        return {
            "sessions": sessions["data"],
            "active": active["data"],
            "inbox": self.page(session_id, "inbox"),
            "messages": self.page(session_id, "message?limit=100&order=asc"),
            "log": self.durable_log(session_id),
        }

    def test_unknown_session_interrupt_returns_not_found_without_side_effects(self):
        session_id = self.app.create()["id"]
        item_id = "unknown-interrupt-control-user"
        text = "admit without resuming"
        status, response = self.app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id,
            "text": text,
            "delivery": "queue",
            "resume": False,
        })
        self.assertEqual(status, 200)
        self.assertEqual(response["data"]["id"], item_id)

        before = self.snapshot(session_id)
        self.assertEqual(before["active"], {})
        self.assertEqual(before["messages"], [])
        self.assertEqual(len(before["inbox"]), 1)
        self.assertEqual(before["inbox"][0]["id"], item_id)
        self.assertEqual(before["inbox"][0]["type"], "user")
        self.assertEqual(before["inbox"][0]["delivery"], "queue")
        self.assertEqual(before["inbox"][0]["payload"]["text"], text)
        self.assertEqual(self.provider.requests, [])

        expected = {
            "_tag": "SessionNotFoundError",
            "sessionID": "ses_missing_interrupt",
            "message": "Session not found: ses_missing_interrupt",
        }
        for _ in range(2):
            status, response = self.app.call("POST", "/api/session/ses_missing_interrupt/interrupt")
            self.assertEqual((status, response), (404, expected))

        after = self.snapshot(session_id)
        self.assertEqual(after, before)
        self.assertEqual(after["active"], {})
        self.assertEqual(self.provider.requests, [])


if __name__ == "__main__":
    unittest.main()
