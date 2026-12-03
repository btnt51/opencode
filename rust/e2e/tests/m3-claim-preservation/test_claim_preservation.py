import json
import os
import signal
import subprocess
import tempfile
import unittest

from test_m3b_retry import Client


class ClaimPreservationTests(unittest.TestCase):
    def run_claim_receipt(self, client, session):
        result = subprocess.run(
            [
                "python3",
                os.environ["OPENCODE_M3_REPLAY_CLAIM_RECEIPT"],
                str(client.db),
                session,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

    def assert_claim_receipts_preserved(self, client, session):
        first = self.run_claim_receipt(client, session)
        second = self.run_claim_receipt(client, session)
        self.assertEqual(first["sessionID"], session)
        self.assertEqual(second["sessionID"], session)
        self.assertIs(first["present"], True)
        self.assertIs(second["present"], True)
        self.assertTrue(first["sha256"])
        self.assertTrue(second["sha256"])
        self.assertEqual(first["sha256"], second["sha256"])

    def exercise_preserved_claim(self, stop_server):
        with tempfile.TemporaryDirectory() as temp:
            client = Client(temp, recovery="managed", tool_policy="none")
            gate = client.provider.gate()
            session = "session-claim-preservation"
            item = "item-claim-preservation"
            try:
                client.create(session)
                client.prompt(session, item, "Run the held request")
                client.provider.received.get(timeout=10)

                last_execution = client.history(session)["lastExecution"]
                self.assertEqual(last_execution["itemID"], item)
                self.assertEqual(last_execution["status"], "running")

                stop_server(client)
                self.assert_claim_receipts_preserved(client, session)
            finally:
                gate.release()
                client.provider.close()
                if client.proc.poll() is None:
                    client.stop()

    def test_claim_receipt_survives_public_close(self):
        def close(client):
            client.close_for_reopen()
            self.assertEqual(client.proc.returncode, 0)

        self.exercise_preserved_claim(close)

    def test_claim_receipt_survives_managed_recovery_kill(self):
        def kill(client):
            client.kill_for_managed_recovery()
            self.assertEqual(client.proc.returncode, -signal.SIGKILL)

        self.exercise_preserved_claim(kill)


if __name__ == "__main__":
    unittest.main()
