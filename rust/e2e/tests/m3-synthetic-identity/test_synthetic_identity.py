"""Public tests for synthetic identity idempotency and cross-type conflicts."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
E2E_ROOT = HERE.parents[1]
RUST_ROOT = E2E_ROOT.parent
import sys

sys.path.insert(0, str(E2E_ROOT))
from test_tui_mvp import App, Provider, TOKEN  # noqa: E402


class SyntheticIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-synthetic-identity-")
        self.root = Path(self.temp.name)
        self.provider = Provider()
        self.app = None
        self.operation_count = 0
        self.start_server()
        self.addCleanup(self.cleanup)

    def cleanup(self):
        self.stop_server()
        self.provider.close()
        self.temp.cleanup()

    def start_server(self):
        self.app = App(self, self.provider, root=self.root)
        return self.app

    def stop_server(self):
        if self.app is not None:
            self.app.close()
            self.app = None

    def create_session(self):
        return self.app.create()["id"]

    def page(self, session_id, suffix):
        status, response = self.app.call("GET", f"/api/session/{session_id}/{suffix}")
        self.assertEqual(status, 200)
        return response["data"]

    def inbox(self, session_id):
        return self.page(session_id, "inbox")

    def messages(self, session_id):
        return self.page(session_id, "message?limit=100&order=asc")

    def synthetic_item(self, session_id, item_id):
        matches = [item for item in self.inbox(session_id) if item["id"] == item_id]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["type"], "synthetic")
        return matches[0]

    def synthetic_message(self, session_id, item_id):
        matches = [item for item in self.messages(session_id)
                   if item.get("type") == "synthetic" and item.get("id") == item_id]
        self.assertEqual(len(matches), 1)
        return matches[0]

    def bridge(self, session_id, item):
        self.stop_server()
        self.operation_count += 1
        operation_path = self.root / f"synthetic-operation-{self.operation_count}.json"
        operation_path.write_text(json.dumps({
            "db": str(self.root / "state.db"),
            "sessionID": session_id,
            "input": item,
        }))
        env = os.environ.copy()
        env["OPENCODE_M3_SYNTHETIC_OPERATION"] = str(operation_path)
        result = subprocess.run(
            [os.environ["OPENCODE_M3_SYNTHETIC_BRIDGE"], "--exact", "public_operation",
             "--ignored", "--nocapture"],
            cwd=RUST_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, 0, "public synthetic bridge failed")
        result_path = operation_path.with_suffix(".result.json")
        self.assertTrue(result_path.exists(), "public synthetic bridge omitted its result")
        receipt = json.loads(result_path.read_text())
        self.start_server()
        return receipt

    def resume_to_idle(self, session_id):
        watch = self.app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            command = {"id": f"resume-{session_id}", "op": "session.resume", "sessionID": session_id}
            request = Request(
                self.app.base + "/experimental/m2/command",
                data=json.dumps(command).encode(),
                headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read()), {"id": command["id"], "ok": True, "result": None})
            events = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded" and
                event.get("data", {}).get("sessionID") == session_id,
                timeout=15,
            )
            self.assertTrue(any(event.get("type") == "session.execution.succeeded" and
                                event.get("data", {}).get("sessionID") == session_id for event in events))
            self.assertTrue(self.provider.completed.wait(2))
        finally:
            watch.close()

    @staticmethod
    def synthetic_input(item_id, text, delivery="queue", suffix="first"):
        return {
            "id": item_id,
            "text": text,
            "description": f"description-{suffix}",
            "metadata": {"generation": suffix, "nested": {"keep": True}},
            "delivery": delivery,
        }

    def assert_conflict(self, receipt):
        self.assertEqual(receipt, {"ok": False, "error": "Conflict"})

    def test_same_session_retry_is_first_wins_pending_and_after_delivery(self):
        session_id = self.create_session()
        first = self.synthetic_input("synthetic-first-wins", "original payload", "queue", "first")
        initial = self.bridge(session_id, first)
        self.assertTrue(initial["ok"])
        pending_before = self.synthetic_item(session_id, first["id"])
        calls_before_retry = len(self.provider.requests)

        pending_retry = self.bridge(
            session_id,
            self.synthetic_input(first["id"], "changed pending payload", "steer", "pending-retry"),
        )
        self.assertEqual(pending_retry, initial)
        self.assertEqual(self.synthetic_item(session_id, first["id"]), pending_before)
        self.assertEqual(len(self.provider.requests), calls_before_retry)

        self.resume_to_idle(session_id)
        delivered_before = self.synthetic_message(session_id, first["id"])
        self.assertEqual(delivered_before["text"], first["text"])
        self.assertEqual(delivered_before["description"], first["description"])
        self.assertEqual(delivered_before["metadata"], first["metadata"])
        calls_before_retry = len(self.provider.requests)

        delivered_retry = self.bridge(
            session_id,
            self.synthetic_input(first["id"], "changed delivered payload", "steer", "delivered-retry"),
        )
        self.assertTrue(delivered_retry["ok"])
        admission = delivered_retry["admission"]
        self.assertEqual(admission["id"], first["id"])
        self.assertEqual(admission["sessionID"], session_id)
        self.assertEqual(admission["created"], delivered_before["time"]["created"])
        self.assertEqual(admission["delivery"], "steer")
        self.assertEqual(admission["payload"], {
            "text": first["text"],
            "description": first["description"],
            "metadata": first["metadata"],
        })
        self.assertEqual(self.synthetic_message(session_id, first["id"]), delivered_before)
        self.assertFalse(any(item["id"] == first["id"] for item in self.inbox(session_id)))
        self.assertEqual(len([item for item in self.messages(session_id)
                              if item.get("type") == "synthetic" and item.get("id") == first["id"]]), 1)
        self.assertEqual(len(self.provider.requests), calls_before_retry)

    def test_foreign_session_conflicts_pending_and_after_delivery(self):
        for delivered in (False, True):
            with self.subTest(delivered=delivered):
                first_session = self.create_session()
                foreign_session = self.create_session()
                item_id = f"foreign-{int(delivered)}"
                initial = self.bridge(first_session, self.synthetic_input(item_id, "owned"))
                self.assertTrue(initial["ok"])
                if delivered:
                    self.resume_to_idle(first_session)
                inbox_before = self.inbox(first_session)
                messages_before = self.messages(first_session)
                foreign_inbox_before = self.inbox(foreign_session)
                foreign_messages_before = self.messages(foreign_session)
                if delivered:
                    self.assertEqual(len([item for item in messages_before
                                          if item.get("type") == "synthetic" and item.get("id") == item_id]), 1)
                    self.assertFalse(any(item["id"] == item_id for item in inbox_before))
                else:
                    self.assertEqual(len([item for item in inbox_before
                                          if item["id"] == item_id and item["type"] == "synthetic"]), 1)
                    self.assertFalse(any(item.get("id") == item_id for item in messages_before))
                self.assertFalse(any(item["id"] == item_id for item in foreign_inbox_before))
                self.assertFalse(any(item.get("id") == item_id for item in foreign_messages_before))
                calls_before = len(self.provider.requests)

                self.assert_conflict(self.bridge(foreign_session, self.synthetic_input(item_id, "foreign")))

                self.assertEqual(self.inbox(first_session), inbox_before)
                self.assertEqual(self.messages(first_session), messages_before)
                self.assertEqual(self.inbox(foreign_session), foreign_inbox_before)
                self.assertEqual(self.messages(foreign_session), foreign_messages_before)
                self.assertEqual(len(self.provider.requests), calls_before)

    def test_user_synthetic_collisions_both_directions_pending_and_delivered(self):
        for delivered in (False, True):
            for synthetic_first in (False, True):
                with self.subTest(delivered=delivered, synthetic_first=synthetic_first):
                    session_id = self.create_session()
                    item_id = f"cross-{int(delivered)}-{int(synthetic_first)}"
                    calls_before = len(self.provider.requests)

                    if synthetic_first:
                        receipt = self.bridge(session_id, self.synthetic_input(item_id, "synthetic original"))
                        self.assertTrue(receipt["ok"])
                        if delivered:
                            self.resume_to_idle(session_id)
                    else:
                        status, _ = self.app.call("POST", f"/api/session/{session_id}/prompt", {
                            "id": item_id,
                            "text": "user original",
                            "metadata": {"source": "user-first"},
                            "delivery": "queue",
                            "resume": False,
                        })
                        self.assertEqual(status, 200)
                        if delivered:
                            self.resume_to_idle(session_id)

                    inbox_before = self.inbox(session_id)
                    messages_before = self.messages(session_id)
                    expected_type = "synthetic" if synthetic_first else "user"
                    if delivered:
                        self.assertEqual(len([item for item in messages_before
                                              if item.get("type") == expected_type and item.get("id") == item_id]), 1)
                        self.assertFalse(any(item["id"] == item_id for item in inbox_before))
                    else:
                        self.assertEqual(len([item for item in inbox_before
                                              if item["type"] == expected_type and item["id"] == item_id]), 1)
                        self.assertFalse(any(item.get("id") == item_id for item in messages_before))
                    calls_before_conflict = len(self.provider.requests)

                    if synthetic_first:
                        status, _ = self.app.call("POST", f"/api/session/{session_id}/prompt", {
                            "id": item_id,
                            "text": "user conflicting payload",
                            "metadata": {"source": "conflict"},
                            "delivery": "queue",
                            "resume": False,
                        })
                        self.assertEqual(status, 409)
                    else:
                        self.assert_conflict(self.bridge(
                            session_id,
                            self.synthetic_input(item_id, "synthetic conflicting payload"),
                        ))

                    self.assertEqual(self.inbox(session_id), inbox_before)
                    self.assertEqual(self.messages(session_id), messages_before)
                    self.assertEqual(len(self.provider.requests), calls_before_conflict)
                    if delivered:
                        self.assertEqual(len(self.provider.requests), calls_before + 1)

    def test_unknown_session_and_empty_id_errors(self):
        session_id = self.create_session()
        unknown = self.bridge("missing-persisted-session", self.synthetic_input("unknown", "text"))
        self.assertEqual(unknown, {"ok": False, "error": "NotFound"})
        empty_id = self.bridge(session_id, self.synthetic_input("", "text"))
        self.assertEqual(empty_id, {"ok": False, "error": "InvalidInput"})
        self.assertEqual(self.inbox(session_id), [])
        self.assertEqual(self.messages(session_id), [])

    def test_v2_cancel_releases_generic_synthetic_id_in_both_sessions_and_types(self):
        session_a = self.create_session()
        session_b = self.create_session()
        scenarios = (
            ("synthetic", session_a),
            ("synthetic", session_b),
            ("user", session_a),
            ("user", session_b),
        )

        for index, (new_type, target_session) in enumerate(scenarios):
            with self.subTest(new_type=new_type, target_session=target_session):
                item_id = f"cancelled-generic-{index}"
                original = self.bridge(session_a, self.synthetic_input(item_id, "old payload"))
                self.assertTrue(original["ok"])
                self.assertEqual(self.synthetic_item(session_a, item_id)["payload"]["text"], "old payload")
                self.assertFalse(any(item.get("id") == item_id for item in self.messages(session_a)))

                status, _ = self.app.call("DELETE", f"/api/session/{session_a}/inbox/{item_id}")
                self.assertEqual(status, 204)
                self.assertFalse(any(item["id"] == item_id for item in self.inbox(session_a)))
                self.assertFalse(any(item.get("id") == item_id for item in self.messages(session_a)))
                self.assertFalse(any(item["id"] == item_id for item in self.inbox(session_b)))
                self.assertFalse(any(item.get("id") == item_id for item in self.messages(session_b)))
                self.assertEqual(self.provider.requests, [])

                new_payload = f"new {new_type} payload {index}"
                if new_type == "synthetic":
                    accepted = self.bridge(target_session, self.synthetic_input(item_id, new_payload))
                    self.assertTrue(accepted["ok"])
                    self.assertEqual(accepted["admission"]["sessionID"], target_session)
                    self.assertEqual(accepted["admission"]["payload"]["text"], new_payload)
                else:
                    status, _ = self.app.call("POST", f"/api/session/{target_session}/prompt", {
                        "id": item_id,
                        "text": new_payload,
                        "metadata": {"source": "after-cancel"},
                        "delivery": "queue",
                        "resume": False,
                    })
                    self.assertEqual(status, 200)

                target_matches = [item for item in self.inbox(target_session) if item["id"] == item_id]
                self.assertEqual(len(target_matches), 1)
                self.assertEqual(target_matches[0]["sessionID"], target_session)
                self.assertEqual(target_matches[0]["type"], new_type)
                self.assertEqual(target_matches[0]["payload"]["text"], new_payload)
                other_session = session_b if target_session == session_a else session_a
                self.assertFalse(any(item["id"] == item_id for item in self.inbox(other_session)))
                self.assertFalse(any(item.get("id") == item_id
                                     for session_id in (session_a, session_b)
                                     for item in self.messages(session_id)))
                self.assertEqual(self.provider.requests, [])


if __name__ == "__main__":
    unittest.main()
