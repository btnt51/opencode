"""Public M3 claim release acceptance cases."""

import json
import os
import subprocess
import tempfile
import unittest

from test_m3b_retry import Client, json_bytes


class ClaimReleaseTests(unittest.TestCase):
    def assert_terminal_and_receipt(self, client, session, item, started, expected_status, expected_reason=None):
        terminal_name = {
            "completed": "execution.completed",
            "failed": "execution.failed",
            "interrupted": "execution.interrupted",
        }[expected_status]
        terminal = client.event(terminal_name, lambda event: event.get("sessionID") == session
                                and event.get("itemID") == item)
        self.assertEqual(terminal.get("periodID"), started.get("periodID"))
        if expected_reason is not None:
            self.assertEqual(terminal.get("reason"), expected_reason)
        settled = client.event("execution.period.settled", lambda event: event.get("sessionID") == session
                               and event.get("periodID") == started.get("periodID"))
        self.assertEqual(settled.get("periodID"), terminal.get("periodID"))

        history = client.history(session)
        self.assertEqual(history["lastExecution"]["itemID"], item)
        self.assertEqual(history["lastExecution"]["status"], expected_status)
        idle_status, idle = client.call("session.awaitIdle", session, ident=f"idle-{session}")
        self.assertEqual(idle_status, 200)
        self.assertTrue(idle.get("ok"))

    def assert_released_receipt(self, client, session):
        receipt_program = os.environ.get("OPENCODE_M3_REPLAY_CLAIM_RECEIPT")
        self.assertTrue(receipt_program, "public claim receipt observer path is unavailable")
        result = subprocess.run(
            ["python3", receipt_program, str(client.db.resolve()), session],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 0, "public claim receipt observer did not succeed")
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt.get("sessionID"), session)
        self.assertIs(receipt.get("present"), False)
        self.assertIsInstance(receipt.get("sha256"), str)
        self.assertTrue(receipt["sha256"])

    def execute_case(self, session, item, expected_status, expected_reason=None, interrupt=False, status=200):
        temp = tempfile.TemporaryDirectory(prefix="m3-claim-release-")
        client = None
        server_closed = False
        gate = None
        try:
            client = Client(temp.name, recovery="managed", tool_policy="none")
            if interrupt:
                gate = client.provider.gate()
            else:
                client.provider.add(status=status, body=json_bytes({"error": {"message": "unauthorized"}})
                                   if status == 401 else None,
                                   headers={"Content-Type": "application/json"} if status == 401 else None)
            client.create(session)
            client.prompt(session, item, "public claim release case")
            started = client.event("execution.period.started", lambda event: event.get("sessionID") == session)

            if interrupt:
                request, response = client.provider.received.get(timeout=10)
                self.assertIs(response, gate)
                self.assertTrue(client.call("session.interrupt", session, ident=f"interrupt-{session}")[1].get("ok"))

            self.assert_terminal_and_receipt(client, session, item, started, expected_status, expected_reason)
            client.close_for_reopen()
            server_closed = True
            self.assert_released_receipt(client, session)
            client.assert_no_observed_event("retry.scheduled", lambda event: event.get("sessionID") == session, session)
            self.assertEqual(len(client.provider.requests), 1)
        finally:
            if gate:
                gate.release()
            if client:
                if server_closed:
                    client.provider.close()
                else:
                    client.stop()
            temp.cleanup()

    def test_completed_execution_releases_claim(self):
        self.execute_case("m3-claim-complete", "root", "completed")

    def test_nonretryable_provider_failure_releases_claim_without_retry(self):
        self.execute_case("m3-claim-failed", "root", "failed", status=401)

    def test_user_interrupt_releases_claim_before_provider_gate_opens(self):
        self.execute_case("m3-claim-interrupted", "root", "interrupted", expected_reason="user", interrupt=True)


if __name__ == "__main__":
    unittest.main()
