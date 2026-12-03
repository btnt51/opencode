"""Public managed-recovery checks for crash claim receipts."""

import base64
import importlib.util
import json
import os
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
E2E = HERE.parents[1]
RETRY_SPEC = importlib.util.spec_from_file_location("claim_crash_retry_helper", E2E / "test_m3b_retry.py")
RETRY = importlib.util.module_from_spec(RETRY_SPEC)
RETRY_SPEC.loader.exec_module(RETRY)


def v2_call(base, method, path, body=None):
    headers = {"Authorization": "Basic " + base64.b64encode(
        ("opencode:" + RETRY.TOKEN).encode()).decode()}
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


class ClaimCrashTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-claim-crash-")
        self.client = RETRY.Client(
            self.temp.name,
            args=("--tui-compat", "on"),
            max_steps=2,
            tool_policy="none",
            recovery="managed",
            accounting="logical",
        )
        self.addCleanup(self.cleanup)

    def cleanup(self):
        self.client.stop()
        self.temp.cleanup()

    def create_session(self):
        status, reply = v2_call(self.client.url, "POST", "/api/session", {
            "location": {"directory": str(self.client.project)},
        })
        self.assertEqual(status, 200)
        return reply["data"]["id"]

    def admit_only(self, session_id, item_id, text):
        status, reply = v2_call(self.client.url, "POST", f"/api/session/{session_id}/prompt", {
            "id": item_id,
            "text": text,
            "delivery": "queue",
            "resume": False,
        })
        self.assertEqual(status, 200)
        return reply["data"]

    def inbox(self, base, session_id):
        status, reply = v2_call(base, "GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        return reply["data"]

    def messages(self, base, session_id):
        status, reply = v2_call(base, "GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        return reply["data"]

    def active(self, base):
        status, reply = v2_call(base, "GET", "/api/session/active")
        self.assertEqual(status, 200)
        return reply["data"]

    def receipt(self, session_id):
        result = subprocess.run(
            ["python3", os.environ["OPENCODE_M3_REPLAY_CLAIM_RECEIPT"], str(self.client.db), session_id],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

    def assert_negative_receipt(self, session_id):
        receipt = self.receipt(session_id)
        self.assertEqual(receipt["sessionID"], session_id)
        self.assertIs(receipt["present"], False)
        self.assertTrue(receipt["sha256"])

    def test_ca_r01_admit_only_claim_receipt_is_absent_before_managed_reopen(self):
        session_id = self.create_session()
        item_id = "claim-crash-pending"
        text = "keep this item pending after owner death"
        accepted = self.admit_only(session_id, item_id, text)
        self.assertEqual(accepted["id"], item_id)
        self.assertEqual(accepted["sessionID"], session_id)
        self.assertEqual(accepted["payload"]["text"], text)
        self.assertEqual(accepted["delivery"], "queue")
        self.assertEqual(self.inbox(self.client.url, session_id), [accepted])
        self.assertEqual(self.messages(self.client.url, session_id), [])
        self.assertNotIn(session_id, self.active(self.client.url))
        self.assertEqual(len(self.client.provider.requests), 0)

        self.client.kill_for_managed_recovery()
        self.assertEqual(self.client.proc.returncode, -signal.SIGKILL)
        self.assert_negative_receipt(session_id)

        self.client.restart_profile("logical", "managed")
        self.assertEqual(self.inbox(self.client.url, session_id), [accepted])
        self.assertEqual(self.messages(self.client.url, session_id), [])
        self.assertNotIn(session_id, self.active(self.client.url))
        status, reply = self.client.call("session.awaitIdle", session_id, ident="await-claim-r01-idle")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        self.assertEqual(len(self.client.provider.requests), 0)

    def test_ca_r03_completed_claim_receipt_is_absent_before_managed_reopen(self):
        session_id = "claim-crash-completed"
        item_id = "root"
        text = "complete this root prompt before owner death"
        self.client.create(session_id)
        self.client.provider.add(body=RETRY.sse_text("completed response"))
        self.client.prompt(session_id, item_id, text)

        completed_event = self.client.event(
            "execution.completed",
            lambda event: event.get("sessionID") == session_id and event.get("itemID") == item_id,
        )
        settled = self.client.event(
            "execution.period.settled",
            lambda event: event.get("sessionID") == session_id
            and event.get("periodID") == completed_event.get("periodID"),
        )
        self.assertEqual(settled["sessionID"], session_id)
        self.assertEqual(settled["periodID"], completed_event["periodID"])
        self.assertEqual(settled["outcome"], "succeeded")

        history = self.client.history(session_id)
        self.assertEqual(history["lastExecution"]["status"], "completed")
        users = [message for message in history["messages"]
                 if message.get("role") == "user" and message.get("itemID") == item_id]
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["content"], text)
        self.assertNotIn(session_id, self.active(self.client.url))
        provider_count = len(self.client.provider.requests)
        self.assertEqual(provider_count, 1)

        self.client.kill_for_managed_recovery()
        self.assertEqual(self.client.proc.returncode, -signal.SIGKILL)
        self.assert_negative_receipt(session_id)

        self.client.restart_profile("logical", "managed")
        status, reply = self.client.call("session.awaitIdle", session_id, ident="await-claim-r03-idle")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        reopened = self.client.history(session_id)
        self.assertEqual(reopened["lastExecution"]["status"], "completed")
        reopened_users = [message for message in reopened["messages"]
                          if message.get("role") == "user" and message.get("itemID") == item_id]
        self.assertEqual(len(reopened_users), 1)
        self.assertEqual(reopened_users[0]["content"], text)
        self.assertNotIn(session_id, self.active(self.client.url))
        self.assertEqual(len(self.client.provider.requests), provider_count)


if __name__ == "__main__":
    unittest.main()
