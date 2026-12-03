"""Public contract coverage for interrupting an active session."""

import time
import unittest

from test_tui_mvp import App, Provider


class ActiveInterruptTests(unittest.TestCase):
    def test_interrupt_acknowledges_and_releases_session_while_provider_is_held(self):
        provider = Provider()
        provider.mode = "hold"
        provider.hold_timeout = 60
        app = App(self, provider)
        watch = None
        try:
            session = app.create()
            watch = app.watch()
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)

            prompt_status, _ = app.call("POST", f"/api/session/{session['id']}/prompt", {"text": "please hold"})
            self.assertEqual(prompt_status, 200)
            self.assertTrue(provider.partial.wait(4), "provider did not begin the held response")
            self.assertFalse(provider.release.is_set())

            status, response = app.call("POST", f"/api/session/{session['id']}/interrupt")
            self.assertEqual(status, 200)
            self.assertEqual(response, {"interrupted": True})
            self.assertFalse(provider.release.is_set(), "provider gate opened before interruption was observed")

            events = watch.collect(lambda event: event.get("type") == "session.execution.interrupted", timeout=8)
            self.assertTrue(any(event.get("type") == "session.execution.interrupted" for event in events))
            self.assertFalse(provider.release.is_set(), "provider gate opened before terminal interruption")

            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                active_status, active = app.call("GET", "/api/session/active")
                self.assertEqual(active_status, 200)
                if active["data"] == {}:
                    break
                time.sleep(0.05)
            self.assertEqual(active["data"], {}, "interrupted session remained active while provider was held")

            message_status, page = app.call("GET", f"/api/session/{session['id']}/message?limit=20&order=asc")
            self.assertEqual(message_status, 200)
            self.assertEqual([item.get("text") for item in page["data"] if item.get("type") == "user"], ["please hold"])
            self.assertFalse(any(item.get("type") == "assistant" for item in page["data"]))
            self.assertEqual(len(provider.requests), 1)
            self.assertFalse(provider.completed.is_set())
        finally:
            if watch is not None:
                watch.close()
            provider.release.set()
            try:
                app.close()
            finally:
                provider.close()


if __name__ == "__main__":
    unittest.main()
