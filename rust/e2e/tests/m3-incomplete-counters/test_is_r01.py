import tempfile
import unittest

from test_m3b_retry import Client


class IncompleteCounterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-incomplete-counters-")
        self.client = Client(self.temp.name, accounting="logical")

    def tearDown(self):
        self.client.stop()
        self.temp.cleanup()

    def test_comment_only_incomplete_retry_is_one_step_and_two_attempts(self):
        client = self.client
        client.create("comment-only")
        client.provider.add(200, b": comment only\n\n")
        client.provider.add()
        client.prompt("comment-only", "root", "retry an incomplete response")

        period_started = client.event(
            "execution.period.started",
            lambda event: event.get("sessionID") == "comment-only",
        )
        terminal = client.terminal("comment-only", "root")
        client.event(
            "execution.period.settled",
            lambda event: event.get("sessionID") == "comment-only"
            and event.get("periodID") == period_started["periodID"],
        )
        history = client.history("comment-only")

        self.assertEqual(terminal["status"], "completed")
        self.assertEqual(history["lastExecution"]["itemID"], "root")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
        self.assertEqual(len(client.provider.requests), 2)


if __name__ == "__main__":
    unittest.main()
