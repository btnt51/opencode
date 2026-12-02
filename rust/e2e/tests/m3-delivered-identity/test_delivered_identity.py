"""Black-box checks for retries of delivered prompt identities."""

import importlib.util
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
TESTS = HERE.parent


def load_test_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TUI = load_test_module("m3_delivered_identity_tui", TESTS.parent / "test_tui_mvp.py")
PROJECTION = load_test_module(
    "m3_delivered_identity_projection",
    TESTS / "m3-session-projection" / "test_m3_session_projection.py",
)
ProfileApp = PROJECTION.ProfileApp


class DeliveredIdentity(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="epic4-023-")
        self.root = Path(self.temp.name)
        self.directory = self.root / "project"
        self.directory.mkdir()
        self.provider = TUI.Provider()
        self.app = None
        self.addCleanup(self.cleanup)

    def cleanup(self):
        if self.app is not None:
            self.app.stop()
        self.provider.close()
        self.temp.cleanup()

    def start_app(self, database, binary=None, host=None):
        self.app = ProfileApp(
            self,
            self.provider,
            self.root,
            database,
            self.directory,
            binary=binary,
            host=host,
        )
        return self.app

    def public_page(self, path):
        status, response = self.app.call("GET", path)
        self.assertEqual(status, 200)
        self.assertIn("data", response)
        return response["data"]

    def wait_idle(self, session_id):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self.public_page("/api/session/active") == {}:
                return
            time.sleep(0.1)
        self.fail(f"session {session_id} did not become idle")

    def prompt(self, session_id, item_id, text, metadata, resume=True):
        return self.app.call(
            "POST",
            f"/api/session/{session_id}/prompt",
            {"id": item_id, "text": text, "metadata": metadata, "resume": resume},
        )

    def messages(self, session_id):
        return self.public_page(f"/api/session/{session_id}/message?limit=20&order=asc")

    def assert_original_user(self, session_id, original):
        users = [message for message in self.messages(session_id) if message.get("type") == "user"]
        self.assertEqual(len([message for message in users if message.get("id") == original["id"]]), 1)
        user = next(message for message in users if message.get("id") == original["id"])
        self.assertEqual(self.user_text(user), self.user_text(original))
        self.assertEqual(user.get("time"), original.get("time"))
        if self.user_metadata(original) is not None:
            self.assertEqual(self.user_metadata(user), self.user_metadata(original))
        return user

    def assert_user_identity(self, actual, original):
        self.assertEqual(actual.get("id"), original.get("id"))
        self.assertEqual(actual.get("type"), "user")
        self.assertEqual(self.user_text(actual), self.user_text(original))
        self.assertEqual(actual.get("time"), original.get("time"))

    @staticmethod
    def user_text(user):
        return user.get("text", user.get("payload", {}).get("text"))

    @staticmethod
    def user_metadata(user):
        return user.get("metadata", user.get("payload", {}).get("metadata"))

    def make_delivered_legacy_user(self, item_id):
        app = self.start_app(
            self.root / "legacy.db",
            binary=os.environ["OPENCODE_M3_LEGACY_BIN"],
            host=os.environ["OPENCODE_M3_LEGACY_HOST"],
        )
        status, session = app.call("POST", "/api/session", {"location": {"directory": str(self.directory)}})
        self.assertEqual(status, 200)
        session_id = session["data"]["id"]
        watch = app.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        status, _ = app.call(
            "POST",
            f"/api/session/{session_id}/prompt",
            {"id": item_id, "text": "original legacy text"},
        )
        self.assertEqual(status, 200)
        terminal = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded"
            and event.get("data", {}).get("sessionID") == session_id,
            timeout=20,
        )
        self.assertTrue(
            any(
                event.get("type") == "session.execution.succeeded"
                and event.get("data", {}).get("sessionID") == session_id
                for event in terminal
            )
        )
        self.assertTrue(self.provider.completed.wait(3))
        self.assertEqual(self.public_page("/api/session/active"), {})
        observed = next(message for message in self.messages(session_id) if message.get("id") == item_id)
        app.stop()
        self.app = None
        return session_id, observed

    def prepare_profiles(self, session_id, item_id):
        result = subprocess.run(
            [
                "python3",
                os.environ["OPENCODE_M3_DELIVERED_PREPARE"],
                str(self.root / "legacy.db"),
                str(self.root / "projection.db"),
                session_id,
                item_id,
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, 0, "public delivered-profile preparation failed")
        try:
            return json.loads(result.stdout)
        except (ValueError, UnicodeDecodeError):
            self.fail("public delivered-profile preparation returned no JSON receipt")

    def check_retries_are_inert(self, database, session_id, item_id, original, baseline_calls):
        app = self.start_app(database)
        self.assertEqual(self.public_page("/api/session/active"), {})
        self.assertEqual(len(self.provider.requests), baseline_calls)
        replacements = [
            ("replacement one", {"source": "retry-one"}),
            ("replacement two", {"source": "retry-two"}),
        ]
        for replacement_text, replacement_metadata in replacements:
            before = len(self.provider.requests)
            self.assertEqual(before, baseline_calls)
            status, response = self.prompt(session_id, item_id, replacement_text, replacement_metadata)
            self.assertEqual(status, 200)
            self.assertIn("data", response)
            self.assert_user_identity(response["data"], original)
            self.assertEqual(self.provider.requests[before:], [])
            user = self.assert_original_user(session_id, original)
            self.assertNotEqual(self.user_text(user), replacement_text)
            self.assertNotEqual(self.user_metadata(user), replacement_metadata)
            self.assertEqual(self.public_page(f"/api/session/{session_id}/inbox"), [])
            self.assertEqual(self.public_page("/api/session/active"), {})
            self.assertEqual(len(self.provider.requests), before)
        app.stop()
        self.app = None

    def test_delivered_legacy_item_survives_cached_and_projection_only_retries(self):
        item_id = "delivered-identity-item"
        session_id, observed = self.make_delivered_legacy_user(item_id)
        baseline_calls = len(self.provider.requests)
        receipt = self.prepare_profiles(session_id, item_id)

        self.assertEqual(receipt.get("schema"), 1)
        self.assertEqual(receipt.get("session"), session_id)
        self.assertEqual(receipt.get("id"), item_id)
        self.assertEqual(receipt.get("user"), observed)
        self.assertEqual(receipt.get("L"), {"retainedEnqueue": False, "cachedAdmission": True})
        self.assertEqual(receipt.get("P"), {"retainedEnqueue": False, "cachedAdmission": False})

        self.check_retries_are_inert(self.root / "legacy.db", session_id, item_id, observed, baseline_calls)
        self.check_retries_are_inert(self.root / "projection.db", session_id, item_id, observed, baseline_calls)

    def test_current_profile_preserves_first_nonempty_metadata(self):
        item_id = "current-metadata-item"
        app = self.start_app(self.root / "current.db")
        status, session = app.call("POST", "/api/session", {"location": {"directory": str(self.directory)}})
        self.assertEqual(status, 200)
        session_id = session["data"]["id"]
        original_metadata = {"source": "original", "labels": ["kept"]}
        before_initial = len(self.provider.requests)
        status, _ = self.prompt(session_id, item_id, "original current text", original_metadata)
        self.assertEqual(status, 200)
        deadline = time.monotonic() + 10
        while len(self.provider.requests) == before_initial and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.provider.requests), before_initial + 1)
        self.assertTrue(self.provider.completed.wait(10))
        self.wait_idle(session_id)
        original = next(message for message in self.messages(session_id) if message.get("id") == item_id)
        self.assertEqual(self.user_metadata(original), original_metadata)

        before = len(self.provider.requests)
        status, response = self.prompt(session_id, item_id, "replacement current text", {"source": "replacement"})
        self.assertEqual(status, 200)
        self.assertIn("data", response)
        self.assert_user_identity(response["data"], original)
        self.assertEqual(self.provider.requests[before:], [])
        user = self.assert_original_user(session_id, original)
        self.assertEqual(self.user_metadata(user), original_metadata)
        self.assertEqual(self.public_page(f"/api/session/{session_id}/inbox"), [])
        self.assertEqual(len(self.provider.requests), before)

