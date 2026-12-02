"""Black-box checks for public pending inbox delivery updates."""

import base64
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
E2E = HERE.parents[1]
TUI_SPEC = importlib.util.spec_from_file_location("pending_update_tui_helper", E2E / "test_tui_mvp.py")
TUI = importlib.util.module_from_spec(TUI_SPEC)
TUI_SPEC.loader.exec_module(TUI)
LOG_SPEC = importlib.util.spec_from_file_location(
    "pending_update_log_helper", E2E / "tests/m3-session-log/test_m3_session_log.py"
)
LOG = importlib.util.module_from_spec(LOG_SPEC)
LOG_SPEC.loader.exec_module(LOG)
REPLAY_SPEC = importlib.util.spec_from_file_location(
    "pending_update_replay_helper", E2E / "tests/m3-replay-ownership/test_replay_ownership.py"
)
REPLAY = importlib.util.module_from_spec(REPLAY_SPEC)
REPLAY_SPEC.loader.exec_module(REPLAY)


class PendingUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-pending-update-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.provider = TUI.Provider()
        self.addCleanup(self.provider.close)
        self.app = TUI.App(self, provider=self.provider, root=self.root)
        self.addCleanup(self.close_app)

    def close_app(self):
        if self.app is not None:
            self.app.close()
            self.app = None

    def log(self, session_id):
        stream = LOG.LogStream(self.app.base, session_id, follow=False)
        events = []
        try:
            while True:
                item = stream.next()
                events.append(item)
                if item.get("type") == "log.synced":
                    return events
        finally:
            stream.close()

    def api_patch(self, session_id, item_id, body):
        return self.app.call("PATCH", f"/api/session/{session_id}/inbox/{item_id}", body)

    def inbox(self, session_id):
        status, result = self.app.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        return result["data"]

    def admit(self, session_id, item_id, text, delivery="queue", resume=False, metadata=None):
        status, result = self.app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id,
            "text": text,
            "metadata": metadata or {"origin": item_id},
            "delivery": delivery,
            "resume": resume,
        })
        self.assertEqual(status, 200)
        return result["data"]

    def durable_events(self, session_id):
        return [item for item in self.log(session_id) if item.get("type") != "log.synced"]

    def test_patch_updates_pending_item_and_replays_once(self):
        self.provider.mode = "hold"
        session_id = self.app.create()["id"]
        self.app.call("POST", f"/api/session/{session_id}/prompt", {"text": "hold active request"})
        self.assertTrue(self.provider.partial.wait(5), "provider did not hold the active request")

        self.admit(session_id, "pending-before", "first neighbor")
        admitted = self.admit(session_id, "pending-target", "original target", metadata={"tag": "original"})
        self.admit(session_id, "pending-after", "last neighbor")
        before = self.inbox(session_id)
        target_before = next(item for item in before if item["id"] == "pending-target")
        self.assertEqual([item["id"] for item in before], ["pending-before", "pending-target", "pending-after"])

        watch = self.app.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        status, body = self.api_patch(session_id, "pending-target", {"delivery": "steer"})
        self.assertEqual((status, body), (204, None))

        changed = watch.collect(
            lambda event: event.get("type") == "session.inbox.delivery.changed"
            and event.get("data", {}).get("inboxID") == "pending-target",
            timeout=5,
        )
        public_event = next(
            event for event in changed
            if event.get("type") == "session.inbox.delivery.changed"
            and event.get("data", {}).get("inboxID") == "pending-target"
        )
        self.assertEqual(public_event.get("data"), {
            "sessionID": session_id, "inboxID": "pending-target", "delivery": "steer",
        })
        self.assertEqual(public_event.get("durable", {}).get("aggregateID"), session_id)

        after = self.inbox(session_id)
        target_after = next(item for item in after if item["id"] == "pending-target")
        self.assertEqual([item["id"] for item in after], ["pending-before", "pending-target", "pending-after"])
        self.assertEqual(target_after["delivery"], "steer")
        self.assertEqual({key: value for key, value in target_after.items() if key != "delivery"},
                         {key: value for key, value in target_before.items() if key != "delivery"})
        self.assertEqual(admitted["id"], target_after["id"])
        self.assertEqual(admitted["payload"], target_after["payload"])
        history_status, history = self.app.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")
        self.assertEqual(history_status, 200)
        self.assertFalse(any(message.get("id") == "pending-target" for message in history["data"]))

        durable = self.durable_events(session_id)
        matches = [event for event in durable
                   if event.get("type") == "session.inbox.delivery.changed"
                   and event.get("data", {}).get("inboxID") == "pending-target"]
        self.assertEqual(len(matches), 1)
        event = matches[0]
        self.assertEqual(event.get("data"), public_event.get("data"))
        self.assertEqual(event.get("durable", {}).get("aggregateID"), session_id)

        # A second pending item exercises the reverse direction while the request is held.
        reverse_admitted = self.admit(session_id, "pending-reverse", "reverse target", "steer")
        reverse_before = self.inbox(session_id)
        reverse_target_before = next(item for item in reverse_before if item["id"] == "pending-reverse")
        reverse_status, reverse_body = self.api_patch(
            session_id, "pending-reverse", {"delivery": "queue"}
        )
        self.assertEqual((reverse_status, reverse_body), (204, None))
        reverse_after = self.inbox(session_id)
        reverse_target_after = next(item for item in reverse_after if item["id"] == "pending-reverse")
        self.assertEqual(reverse_target_after["delivery"], "queue")
        self.assertEqual({key: value for key, value in reverse_target_after.items() if key != "delivery"},
                         {key: value for key, value in reverse_target_before.items() if key != "delivery"})
        self.assertEqual(reverse_admitted["payload"], reverse_target_after["payload"])

        # Replaying the same aggregate returns each committed event exactly once with stable identity/cursor.
        replayed = self.durable_events(session_id)
        replayed_matches = [item for item in replayed
                            if item.get("type") == "session.inbox.delivery.changed"
                            and item.get("data", {}).get("inboxID") == "pending-target"]
        self.assertEqual(len(replayed_matches), 1)
        self.assertEqual(replayed_matches[0].get("id"), event.get("id"))
        self.assertEqual(replayed_matches[0].get("durable", {}).get("seq"),
                         event.get("durable", {}).get("seq"))
        reverse_matches = [item for item in replayed
                           if item.get("type") == "session.inbox.delivery.changed"
                           and item.get("data", {}).get("inboxID") == "pending-reverse"]
        self.assertEqual(len(reverse_matches), 1)
        self.assertEqual(reverse_matches[0].get("data"), {
            "sessionID": session_id, "inboxID": "pending-reverse", "delivery": "queue",
        })
        self.assertEqual(self.provider.requests[0]["messages"][-1]["content"], "hold active request")

    def test_rejected_updates_do_not_change_inbox_or_log(self):
        session_id = self.app.create()["id"]
        other_session = self.app.create()["id"]
        delivered_session = self.app.create()["id"]
        pending_receipt = self.admit(session_id, "pending", "pending payload", delivery="steer")
        self.admit(other_session, "foreign", "foreign payload")
        self.admit(session_id, "cancelled", "cancelled payload")
        self.assertEqual(self.app.call("DELETE", f"/api/session/{session_id}/inbox/cancelled")[0], 204)

        delivered_id = "delivered"
        watch = self.app.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        self.admit(delivered_session, delivered_id, "delivered payload", resume=True)
        completed = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded"
            and event.get("data", {}).get("sessionID") == delivered_session,
            timeout=10,
        )
        self.assertTrue(any(event.get("type") == "session.execution.succeeded"
                            and event.get("data", {}).get("sessionID") == delivered_session
                            for event in completed))
        initial_pending = self.inbox(session_id)
        self.assertEqual(initial_pending, [pending_receipt])

        before_events = self.durable_events(session_id)
        before_inbox = self.inbox(session_id)
        errors = [
            self.api_patch(session_id, "pending", {"delivery": "steer"})[0],
            self.api_patch(session_id, "missing", {"delivery": "steer"})[0],
            self.api_patch(session_id, "foreign", {"delivery": "steer"})[0],
            self.api_patch(delivered_session, delivered_id, {"delivery": "steer"})[0],
            self.api_patch(session_id, "cancelled", {"delivery": "steer"})[0],
        ]
        self.assertEqual(errors, [409, 409, 409, 409, 409])
        self.assertEqual(self.api_patch("unknown-session", "pending", {"delivery": "steer"})[0], 404)
        self.assertEqual(self.api_patch(session_id, "pending", {"delivery": "bad"})[0], 400)
        self.assertEqual(self.inbox(session_id), before_inbox)
        self.assertEqual(self.durable_events(session_id), before_events)

        self.api_patch(session_id, "pending", {"delivery": "queue"})
        after_events = self.durable_events(session_id)
        self.assertEqual(after_events[-1]["type"], "session.inbox.delivery.changed")
        self.assertEqual(after_events[-1]["durable"]["seq"], before_events[-1]["durable"]["seq"] + 1)
        self.assertEqual(self.provider.requests[0]["messages"][-1]["content"], "delivered payload")

    def test_updated_idle_queue_mode_survives_closed_profile_reopen(self):
        session_id = self.app.create()["id"]
        self.admit(session_id, "idle-steer", "admit only", delivery="steer")
        self.assertEqual(self.provider.requests, [])
        status, body = self.api_patch(session_id, "idle-steer", {"delivery": "queue"})
        self.assertEqual((status, body), (204, None))
        self.assertEqual(self.provider.requests, [])
        before_events = self.durable_events(session_id)

        self.app.stop()
        self.app = TUI.App(self, provider=self.provider, root=self.root)

        after = self.inbox(session_id)
        self.assertEqual(len(after), 1)
        self.assertEqual(after[0]["id"], "idle-steer")
        self.assertEqual(after[0]["delivery"], "queue")
        self.assertEqual(self.durable_events(session_id), before_events)
        self.assertEqual(self.provider.requests, [])

    def test_delivery_changed_replays_into_closed_copy_idempotently(self):
        self.app.stop()
        source_root = self.root / "source"
        target_root = self.root / "target"
        source_root.mkdir()
        self.app = TUI.App(self, provider=self.provider, root=source_root)
        session_id = self.app.create()["id"]
        receipt = self.admit(
            session_id, "replayed-pending", "replay original", delivery="steer", metadata={"k": "v"}
        )
        self.app.stop()

        # The copy stays at the admission state while the source later emits the confirmed update.
        shutil.copytree(source_root, target_root)
        self.app = TUI.App(self, provider=self.provider, root=source_root)
        prior = self.durable_events(session_id)
        status, body = self.api_patch(session_id, "replayed-pending", {"delivery": "queue"})
        self.assertEqual((status, body), (204, None))
        updated = self.durable_events(session_id)
        changed = [event for event in updated if event.get("type") == "session.inbox.delivery.changed"]
        self.assertEqual(len(changed), 1)
        event = changed[0]
        self.assertEqual(event.get("data"), {
            "sessionID": session_id, "inboxID": "replayed-pending", "delivery": "queue",
        })
        self.assertEqual(event.get("durable", {}).get("aggregateID"), session_id)
        self.assertEqual(event.get("durable", {}).get("seq"), prior[-1]["durable"]["seq"] + 1)
        self.app.stop()

        actions = [REPLAY.replay_action(event, "pending-delivery-replay")]
        first = REPLAY.run_owner({"db": str(target_root / "state.db"), "actions": actions})
        REPLAY.assert_result(self, first, "ok")
        first_reopen = REPLAY.PublicServer(
            target_root, target_root / "state.db", source_root / "project", self.provider
        )
        first_history = first_reopen.log(session_id)
        first_reopen.stop()
        self.assertEqual(first_history, updated)
        first_changed = [item for item in first_history
                         if item.get("type") == "session.inbox.delivery.changed"
                         and item.get("data", {}).get("inboxID") == "replayed-pending"]
        self.assertEqual(len(first_changed), 1)
        self.assertEqual(first_changed[0].get("id"), event.get("id"))
        self.assertEqual(first_changed[0].get("durable", {}).get("seq"),
                         event.get("durable", {}).get("seq"))
        repeated = REPLAY.run_owner({"db": str(target_root / "state.db"), "actions": [
            REPLAY.replay_action(event, "pending-delivery-replay"),
        ]})
        REPLAY.assert_result(self, repeated, "ok")

        reopened = REPLAY.PublicServer(
            target_root, target_root / "state.db", source_root / "project", self.provider
        )
        self.addCleanup(reopened.stop)
        status, page = reopened.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        after_history = reopened.log(session_id)
        self.assertEqual(after_history, first_history)
        after_changed = [item for item in after_history
                         if item.get("type") == "session.inbox.delivery.changed"
                         and item.get("data", {}).get("inboxID") == "replayed-pending"]
        self.assertEqual(len(after_changed), 1)
        self.assertEqual(after_changed[0].get("id"), first_changed[0].get("id"))
        self.assertEqual(after_changed[0].get("durable", {}).get("seq"),
                         first_changed[0].get("durable", {}).get("seq"))
        pending = page["data"]
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["delivery"], "queue")
        self.assertEqual({key: value for key, value in pending[0].items() if key != "delivery"},
                         {key: value for key, value in receipt.items() if key != "delivery"})
        self.assertEqual(self.provider.requests, [])


if __name__ == "__main__":
    unittest.main()
