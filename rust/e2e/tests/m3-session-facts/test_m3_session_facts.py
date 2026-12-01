"""Black-box checks for committed public Session inbox facts."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TUI_TEST = HERE.parents[1] / "test_tui_mvp.py"

import importlib.util

SPEC = importlib.util.spec_from_file_location("m3_session_facts_tui_helper", TUI_TEST)
TUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TUI)


class M3SessionFacts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-session-facts-")
        self.root = Path(self.temp.name)
        self.app = None
        self.provider = TUI.Provider()
        self.addCleanup(self.cleanup_app)

    def close_current_app(self):
        if self.app is not None:
            self.app.stop()
            self.app = None

    def cleanup_app(self):
        self.close_current_app()
        if self.provider is not None:
            self.provider.close()
            self.provider = None
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None

    def start_app(self):
        self.app = TUI.App(self, provider=self.provider, root=self.root)
        return self.app

    def read_facts(self, session_id, item_id):
        self.close_current_app()
        command = [
            sys.executable,
            os.environ["OPENCODE_M3_FACT_OBSERVER"],
            str(self.root / "state.db"),
            session_id,
            item_id,
        ]
        result = subprocess.run(command, cwd=HERE.parents[2], capture_output=True,
                                text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, "public fact observer failed")
        try:
            observed = json.loads(result.stdout)
        except (ValueError, UnicodeDecodeError):
            self.fail("public fact observer did not return its JSON result")
        self.assertEqual(observed["sessionID"], session_id)
        self.assertEqual(observed["itemID"], item_id)
        self.assertIsInstance(observed["events"], list)
        return observed["events"]

    def assert_envelope(self, event):
        self.assertTrue({"id", "type", "created", "location", "durable", "data"}.issubset(event))
        self.assertIsInstance(event["id"], str)
        self.assertIsInstance(event["type"], str)
        self.assertEqual(set(event["durable"]), {"aggregateID", "seq", "version"})
        self.assertIsInstance(event["durable"]["aggregateID"], str)
        self.assertIsInstance(event["durable"]["seq"], int)
        self.assertIsInstance(event["durable"]["version"], int)

    def test_committed_facts_preserve_prefix_across_retries_and_readback(self):
        app = self.start_app()
        session_id = app.create()["id"]
        item_id = "fact-reuse-a"
        checkpoints = []

        def checkpoint(new_facts=0):
            events = self.read_facts(session_id, item_id)
            for event in events:
                self.assert_envelope(event)
            if checkpoints:
                previous = checkpoints[-1]
                self.assertGreaterEqual(len(events), len(previous))
                self.assertEqual(events[:len(previous)], previous)
                self.assertEqual(len(events) - len(previous), new_facts)
            checkpoints.append(events)
            return events

        baseline = checkpoint()
        original = {"text": "old", "metadata": {"generation": 1}}
        status, _ = self.start_app().call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id, **original, "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        after_enqueue = checkpoint(1)

        status, _ = self.start_app().call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id,
            "text": "ignored retry",
            "metadata": {"generation": 99, "extra": [True, None]},
            "delivery": "steer",
            "resume": True,
        })
        self.assertEqual(status, 200)
        after_pending_retry = checkpoint()
        self.assertEqual(after_pending_retry, after_enqueue)

        status, _ = self.start_app().call("DELETE", f"/api/session/{session_id}/inbox/{item_id}")
        self.assertEqual(status, 204)
        after_cancel = checkpoint(1)

        status, _ = self.start_app().call("DELETE", f"/api/session/{session_id}/inbox/{item_id}")
        self.assertEqual(status, 204)
        after_cancel_retry = checkpoint()
        self.assertEqual(after_cancel_retry, after_cancel)

        replacement = {"text": "new", "metadata": {"generation": 2}}
        status, _ = self.start_app().call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id, **replacement, "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        after_readmission = checkpoint(1)

        status, _ = self.start_app().call("DELETE", f"/api/session/{session_id}/inbox/{item_id}")
        self.assertEqual(status, 204)
        after_second_cancel = checkpoint(1)
        self.assertEqual(checkpoint(), after_second_cancel)

        facts = after_second_cancel[len(baseline):]
        self.assertEqual([event["type"] for event in facts], [
            "session.inbox.enqueued",
            "session.inbox.cancelled",
            "session.inbox.enqueued",
            "session.inbox.cancelled",
        ])
        self.assertEqual(len({event["id"] for event in facts}), 4)
        seqs = [event["durable"]["seq"] for event in facts]
        self.assertEqual(seqs, sorted(seqs))
        self.assertTrue(all(left < right for left, right in zip(seqs, seqs[1:])))

        for event in facts:
            self.assertEqual(event["durable"]["aggregateID"], session_id)
            self.assertEqual(set(event["data"]), {"sessionID", "inboxID", "item"} if
                             event["type"] == "session.inbox.enqueued" else {"sessionID", "inboxID"})
            self.assertEqual(event["data"]["sessionID"], session_id)
            self.assertEqual(event["data"]["inboxID"], item_id)
            if event["type"] == "session.inbox.enqueued":
                self.assertEqual(event["data"]["item"], {
                    "type": "user",
                    "payload": original if event is facts[0] else replacement,
                    "delivery": "queue",
                })
if __name__ == "__main__":
    unittest.main()
