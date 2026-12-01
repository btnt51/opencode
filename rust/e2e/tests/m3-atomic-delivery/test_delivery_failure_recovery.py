"""Public end-to-end coverage for atomic inbox delivery recovery."""

import json
import os
import shlex
import subprocess
import sys
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


E2E = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(E2E))

from test_tui_mvp import App, Provider


TOKEN = "test_token_0123456789_abcdefghijklmnopqrstuvwxyz"


class AtomicDeliveryRecovery(unittest.TestCase):
    def setUp(self):
        self.provider = Provider()
        self.original = App(self, provider=self.provider)
        self.app = self.original
        self.session_id = self.app.create()["id"]
        self.item_id = "delivery-A"
        self.text = "deliver exactly once after recovery"

    def tearDown(self):
        try:
            self.app.stop()
        finally:
            try:
                self.original.close()
            finally:
                self.provider.close()

    def command(self, op, **fields):
        request = Request(
            self.app.base + "/experimental/m2/command",
            data=json.dumps({"id": f"m3-{time.monotonic_ns()}", "op": op, **fields}).encode(),
            headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def history(self):
        status, reply = self.command("session.history", sessionID=self.session_id)
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"], "public session.history request failed")
        return reply["result"]

    def observer(self, action):
        executable = os.environ.get("M3_DELIVERY_OBSERVER")
        self.assertTrue(executable, "M3_DELIVERY_OBSERVER must be supplied by the operator")
        result = subprocess.run(
            [*shlex.split(executable), action, str(self.app.db.resolve()), self.session_id, self.item_id],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, f"delivery observer action {action} failed")
        return json.loads(result.stdout)

    def receipt(self):
        result = self.observer("receipt")
        for field in ("sessionID", "itemID", "text", "pendingCount", "messageCount", "admissionCount", "eventID"):
            self.assertIn(field, result)
        self.assertEqual(result["sessionID"], self.session_id)
        self.assertEqual(result["itemID"], self.item_id)
        return result

    def restart(self):
        self.app.stop()
        self.app = App(self, provider=self.provider, root=self.original.root)

    def v2_state(self):
        inbox_status, inbox = self.app.call("GET", f"/api/session/{self.session_id}/inbox")
        message_status, messages = self.app.call("GET", f"/api/session/{self.session_id}/message?limit=100&order=asc")
        self.assertEqual(inbox_status, 200)
        self.assertEqual(message_status, 200)
        return json.dumps(inbox), messages["data"]

    def test_failed_delivery_stays_pending_and_recovers_once(self):
        status, admitted = self.app.call(
            "POST",
            f"/api/session/{self.session_id}/prompt",
            {"id": self.item_id, "text": self.text, "resume": False},
        )
        self.assertEqual(status, 200)
        self.assertTrue(admitted["data"])

        public_history = self.history()
        self.assertEqual(public_history["inbox"], [{"itemID": self.item_id, "text": self.text}])
        inbox_json, public_messages = self.v2_state()
        self.assertIn(self.item_id, inbox_json)
        self.assertFalse(any(message.get("type") == "user" and message.get("text") == self.text for message in public_messages))
        self.assertEqual(self.provider.requests, [])

        self.app.stop()
        before = self.receipt()
        self.assertEqual(before["pendingCount"], 1)
        self.assertEqual(before["messageCount"], 0)
        self.assertEqual(before["admissionCount"], 1)
        self.assertTrue(before["eventID"])

        self.observer("fail-on")
        self.restart()
        outcome = None
        try:
            outcome = self.command("session.resume", sessionID=self.session_id)
        except (URLError, TimeoutError, OSError):
            self.assertIsNotNone(self.app.process.poll(), "resume connection ended while the server remained running")
        if outcome is not None:
            status, reply = outcome
            error_code = reply.get("error", {}).get("code") if isinstance(reply, dict) else None
            accepted_error = error_code in ("STORAGE_FAILED", "SERVER_FAILED")
            self.assertTrue(
                (status >= 400 and accepted_error) or
                (status == 200 and not reply.get("ok") and accepted_error),
                "delivery fault did not produce the documented public storage/server error",
            )

        self.app.stop()
        failed = self.receipt()
        self.assertEqual(failed["eventID"], before["eventID"])
        self.assertEqual(failed["admissionCount"], before["admissionCount"])
        self.assertEqual(failed["pendingCount"], 1)
        self.assertEqual(failed["messageCount"], before["messageCount"])
        self.assertEqual(failed["text"], before["text"])
        self.assertEqual(self.provider.requests, [])

        self.observer("fail-off")
        self.restart()
        status, reply = self.command("session.resume", sessionID=self.session_id)
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"], "recovery resume was not accepted")

        deadline = time.monotonic() + 15
        delivered = None
        while time.monotonic() < deadline:
            public_history = self.history()
            delivered = [message for message in public_history["messages"]
                         if message.get("role") == "user" and message.get("itemID") == self.item_id]
            if delivered and not public_history["inbox"]:
                break
            time.sleep(0.05)
        self.assertEqual(len(delivered), 1)
        self.assertEqual(delivered[0]["content"], self.text)
        self.assertEqual(self.history()["inbox"], [])
        _, public_messages = self.v2_state()
        visible_user_messages = [message for message in public_messages
                                 if message.get("type") == "user" and message.get("text") == self.text]
        self.assertEqual(len(visible_user_messages), 1)
        self.assertTrue(self.provider.completed.wait(8), "provider response did not complete after recovery")
        self.assertEqual(len(self.provider.requests), 1)

        self.app.stop()
        success = self.receipt()
        self.assertEqual(success["eventID"], before["eventID"])
        self.assertEqual(success["admissionCount"], before["admissionCount"])
        self.assertEqual(success["pendingCount"], 0)
        self.assertEqual(success["messageCount"], 1)
        self.assertEqual(success["text"], self.text)
        self.assertEqual(len(visible_user_messages), 1)
        self.assertEqual(visible_user_messages[0].get("id"), self.item_id)


if __name__ == "__main__":
    unittest.main()
