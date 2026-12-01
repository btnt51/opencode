"""Public cold-reopen checks for event-backed inbox projections."""

import json
import os
import selectors
import signal
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
TUI_TEST = HERE.parents[1] / "test_tui_mvp.py"

import importlib.util

SPEC = importlib.util.spec_from_file_location("m3_session_projection_tui_helper", TUI_TEST)
TUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TUI)
NATIVE_TEST = HERE.parents[1] / "test_native_instructions.py"
NATIVE_SPEC = importlib.util.spec_from_file_location("m3_session_projection_native_helper", NATIVE_TEST)
NATIVE = importlib.util.module_from_spec(NATIVE_SPEC)
NATIVE_SPEC.loader.exec_module(NATIVE)


class ProfileApp:
    """Public CLI/HTTP test harness with a selectable closed database copy."""

    def __init__(self, case, provider, profile_root, database, directory, binary=None, host=None):
        self.case = case
        self.provider = provider
        self.root = Path(profile_root)
        self.db = Path(database)
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env.update({
            "OPENCODE_RUST_HTTP_TOKEN": TUI.TOKEN,
            "OPENCODE_TEST_HOME": str(self.root / "home"),
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
            "XDG_STATE_HOME": str(self.root / "state"),
        })
        env.pop("OPENROUTER_API_KEY", None)
        command = [binary or os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db),
                   "--directory", str(self.directory), "--base-url", self.provider.url,
                   "--model", TUI.MODEL, "--bun", os.environ["OPENCODE_BUN"],
                   "--host", host or os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--timeout-ms", "15000",
                   "--max-steps", "1", "--tool-policy", "none", "--tui-compat", "on"]
        self.process = subprocess.Popen(command, cwd=HERE.parents[2], env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        try:
            self.base = self.ready()
        except BaseException:
            self.stop_after_startup_failure()
            raise

    def ready(self):
        selector = selectors.DefaultSelector()
        try:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise AssertionError("server exited before public ready response")
                if selector.select(0.2):
                    line = self.process.stdout.readline()
                    if line:
                        ready = json.loads(line)
                        if ready.get("event") == "ready" and ready.get("url", "").startswith("http://127.0.0.1:"):
                            return ready["url"].rstrip("/")
            raise AssertionError("server did not become ready within 30 seconds")
        finally:
            try:
                selector.close()
            except BaseException:
                pass

    def stop_after_startup_failure(self):
        try:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait(timeout=2)
        except BaseException:
            try:
                self.process.kill()
                self.process.wait(timeout=2)
            except BaseException:
                pass
        try:
            if self.process.stdout is not None:
                self.process.stdout.close()
        except BaseException:
            pass

    def stop(self):
        if self.process.poll() is None:
            request = Request(self.base + "/experimental/m2/command",
                              data=json.dumps({"id": "close", "op": "close"}).encode(),
                              headers={"Authorization": "Bearer " + TUI.TOKEN,
                                       "Content-Type": "application/json"})
            try:
                with urlopen(request, timeout=2):
                    pass
                self.process.wait(timeout=3)
            except Exception:
                self.process.send_signal(signal.SIGTERM)
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=2)
        if self.process.stdout is not None:
            self.process.stdout.close()

    def call(self, method, path, data=None, token=TUI.TOKEN):
        import base64

        headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=None if data is None else json.dumps(data).encode(),
                          headers=headers, method=method)
        try:
            with urlopen(request, timeout=5) as response:
                body = response.read()
                return response.status, json.loads(body) if body else None
        except HTTPError as error:
            body = error.read()
            try:
                decoded = json.loads(body)
            except (ValueError, UnicodeDecodeError):
                decoded = body.decode("utf-8", "replace")
            return error.code, decoded

    def create(self):
        status, result = self.call("POST", "/api/session", {"location": {"directory": str(self.directory)}})
        self.case.assertEqual(status, 200)
        return result["data"]

    def watch(self):
        return TUI.EventWatch(self.base)


class M3SessionProjection(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-session-projection-")
        self.root = Path(self.temp.name)
        self.profile = self.root / "source-profile"
        self.app = None
        self.provider = TUI.Provider()
        self.addCleanup(self.cleanup)

    def cleanup(self):
        if self.app is not None:
            self.app.stop()
            self.app = None
        if self.provider is not None:
            self.provider.close()
            self.provider = None
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None

    def start_app(self, root=None, binary=None, host=None):
        db_root = Path(root or self.profile)
        db_root.mkdir(parents=True, exist_ok=True)
        self.app = ProfileApp(self, self.provider, db_root, db_root / "state.db",
                              self.profile / "project", binary=binary, host=host)
        return self.app

    def copy_profile(self, destination):
        destination = Path(destination)
        shutil.copytree(self.profile, destination, ignore=shutil.ignore_patterns("__pycache__"))

    def operator(self, operation, db, manifest):
        result = subprocess.run(
            ["python3", os.environ["OPENCODE_M3_PROJECTION_OPERATOR"], operation, str(db), str(manifest)],
            cwd=HERE.parents[2], capture_output=True, text=True, timeout=15, check=False,
        )
        self.assertEqual(result.returncode, 0, "public projection operator failed")
        try:
            return json.loads(result.stdout)
        except (ValueError, UnicodeDecodeError):
            self.fail("public projection operator did not return its JSON receipt")

    def public_page(self, app, path):
        status, page = app.call("GET", path)
        self.assertEqual(status, 200)
        self.assertIn("data", page)
        return page["data"]

    def prompt(self, app, session_id, item_id, text, metadata, delivery="queue"):
        status, _ = app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id, "text": text, "metadata": metadata,
            "delivery": delivery, "resume": False,
        })
        self.assertEqual(status, 200)

    def cancel(self, app, session_id, item_id):
        status, _ = app.call("DELETE", f"/api/session/{session_id}/inbox/{item_id}")
        self.assertEqual(status, 204)

    def start_native_agent(self, root):
        return NATIVE.NativeAgent(
            SimpleNamespace(base_url=self.provider.url), root,
            db_name="state.db", directory=self.profile / "project",
            project=self.profile / "project", instructions="off",
        )

    def resume_to_idle(self, app, session_id, item_id):
        watch = app.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        command = {"id": f"resume-{item_id}", "op": "session.resume", "sessionID": session_id}
        request = Request(
            app.base + "/experimental/m2/command",
            data=json.dumps(command).encode(),
            headers={"Authorization": "Bearer " + TUI.TOKEN, "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            status = response.status
            result = json.loads(response.read())
        self.assertEqual(status, 200)
        self.assertEqual(result, {"id": command["id"], "ok": True, "result": None})
        events = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded" and
            event.get("data", {}).get("sessionID") == session_id,
            timeout=15,
        )
        self.assertTrue(any(event.get("type") == "session.execution.succeeded" and
                            event.get("data", {}).get("sessionID") == session_id for event in events))
        self.assertTrue(self.provider.completed.wait(2))

    def test_loss_then_cold_reopen_restores_only_agreed_projections(self):
        app = self.start_app(binary=os.environ["OPENCODE_M3_PROJECTION_OLD_BIN"],
                             host=os.environ["OPENCODE_M3_PROJECTION_OLD_HOST"])
        session_id = app.create()["id"]
        old_watch = app.watch()
        self.addCleanup(old_watch.close)
        old_watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        status, _ = app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": "legacy-item", "text": "legacy old input",
        })
        self.assertEqual(status, 200)
        old_terminal = old_watch.collect(lambda event: event.get("type") == "session.execution.succeeded" and
                                         event.get("data", {}).get("sessionID") == session_id, timeout=15)
        self.assertTrue(any(event.get("type") == "session.execution.succeeded" and
                            event.get("data", {}).get("sessionID") == session_id for event in old_terminal))
        app.stop()
        self.app = None

        app = self.start_app()
        inbox_legacy = self.public_page(app, f"/api/session/{session_id}/inbox")
        self.assertEqual(inbox_legacy, [])
        legacy_messages = self.public_page(app, f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertTrue(any(message.get("type") == "user" and message.get("text") == "legacy old input"
                             for message in legacy_messages))

        self.prompt(app, session_id, "item-B", "cancelled B", {"generation": 1})
        self.cancel(app, session_id, "item-B")
        self.prompt(app, session_id, "item-D", "old D", {"generation": 1})
        self.cancel(app, session_id, "item-D")

        self.prompt(app, session_id, "item-C", "delivered C", {"generation": 1, "kind": "C"})
        self.resume_to_idle(app, session_id, "item-C")
        self.prompt(app, session_id, "item-D", "new D", {"generation": 2, "kind": "D"})
        self.resume_to_idle(app, session_id, "item-D")
        self.prompt(app, session_id, "item-U", "updated U", {"generation": 1, "kind": "U"}, delivery="steer")
        app.stop()
        self.app = None

        native = self.start_native_agent(self.profile)
        self.addCleanup(native.close)
        updated = native.command("session.inbox.update", sessionID=session_id, itemID="item-U", delivery="queue")
        self.assertTrue(updated["ok"])
        self.assertIsNone(updated["result"])
        native_u_before = native.command("session.inbox.list", sessionID=session_id)
        self.assertTrue(native_u_before["ok"])
        native_u_items = native_u_before["result"]
        self.assertIn({"itemID": "item-U", "text": "updated U", "delivery": "queue"}, native_u_items)
        provider_calls = len(self.provider.requests)
        self.assertEqual(provider_calls, 3)
        native.close()

        app = self.start_app()
        inbox_u_v2 = self.public_page(app, f"/api/session/{session_id}/inbox")
        v2_u_before = [item for item in inbox_u_v2 if item["id"] == "item-U"]
        self.prompt(app, session_id, "item-A", "pending A", {"generation": 1})

        inbox_before = self.public_page(app, f"/api/session/{session_id}/inbox")
        messages_before = self.public_page(app, f"/api/session/{session_id}/message?limit=100&order=asc")
        inbox_modes = {item["id"]: item["delivery"] for item in inbox_before}
        self.assertEqual(inbox_modes.get("item-A"), "queue")
        self.assertFalse(any(item["id"] == "item-B" for item in inbox_before))
        self.assertEqual([item for item in inbox_before if item["id"] == "item-U"], v2_u_before)
        users_before = [item for item in messages_before if item.get("type") == "user"]
        self.assertEqual([item["text"] for item in users_before], ["legacy old input", "delivered C", "new D"])
        self.assertEqual(len(self.provider.requests), provider_calls)

        app.stop()
        self.app = None
        native = self.start_native_agent(self.profile)
        self.addCleanup(native.close)
        native_inbox_before = native.command("session.inbox.list", sessionID=session_id)
        self.assertTrue(native_inbox_before["ok"])
        native_items_before = native_inbox_before["result"]
        self.assertIn({"itemID": "item-U", "text": "updated U", "delivery": "queue"}, native_items_before)
        self.assertIn({"itemID": "item-A", "text": "pending A", "delivery": "queue"}, native_items_before)
        self.assertEqual(len(self.provider.requests), provider_calls)
        native.close()

        self.app = None
        manifest = self.profile / "manifest.json"
        manifest.write_text(json.dumps({
            "session": session_id,
            "pending": "item-A",
            "cancelled": "item-B",
            "delivered": ["item-C", "item-D"],
            "updated": "item-U",
            "legacy": "legacy-item",
        }))
        source_snapshot = self.operator("snapshot", self.profile / "state.db", manifest)
        self.assertIsInstance(source_snapshot.get("authoritative_sha256"), str)
        self.assertTrue(source_snapshot["authoritative_sha256"])
        self.assertEqual(source_snapshot["baseline_modes"].get("item-U"), "baseline")

        recovery_root = self.root / "recovery-copy"
        self.copy_profile(recovery_root)
        recovery_manifest = recovery_root / "manifest.json"
        recovery_db = recovery_root / "state.db"
        before = self.operator("snapshot", recovery_db, recovery_manifest)
        self.assertEqual(before["authoritative_sha256"], source_snapshot["authoritative_sha256"])
        self.assertEqual(before["events"], source_snapshot["events"])
        self.assertEqual(before["rows"], source_snapshot["rows"])
        self.assertEqual(before["user_projections"], source_snapshot["user_projections"])
        self.assertEqual(before["baseline_modes"], source_snapshot["baseline_modes"])
        expected_rows = sum(bool(before["rows"].get(item_id)) for item_id in ("item-A", "item-B", "item-C", "item-D"))
        expected_users = sum(bool(before["user_projections"].get(item_id)) for item_id in ("item-A", "item-B", "item-C", "item-D"))
        updated_state = (before["rows"].get("item-U"), before["user_projections"].get("item-U"))
        self.assertEqual(updated_state[0], True)
        self.assertEqual(before["baseline_modes"].get("item-U"), "baseline")
        self.assertEqual(before["user_projections"].get("item-C"), True)
        self.assertEqual(before["user_projections"].get("item-D"), True)
        loss = self.operator("loss", recovery_db, recovery_manifest)
        self.assertEqual(loss["before"], before["authoritative_sha256"])
        self.assertEqual(loss["after"], loss["before"])
        self.assertEqual(loss["rows_removed"], expected_rows)
        self.assertEqual(loss["user_projections_removed"], expected_users)
        after_loss = self.operator("snapshot", recovery_db, recovery_manifest)
        self.assertEqual(after_loss["rows"].get("item-U"), updated_state[0])
        self.assertEqual(after_loss["user_projections"].get("item-U"), updated_state[1])
        self.assertEqual(after_loss["authoritative_sha256"], before["authoritative_sha256"])
        self.assertEqual(after_loss["baseline_modes"].get("item-U"), "baseline")

        app = self.start_app(root=recovery_root)
        inbox_after = self.public_page(app, f"/api/session/{session_id}/inbox")
        messages_after = self.public_page(app, f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(inbox_after, inbox_before)
        self.assertEqual(messages_after, messages_before)
        self.assertFalse(any(item["id"] == "item-B" for item in inbox_after))
        self.assertEqual([item for item in inbox_after if item["id"] == "item-U"], v2_u_before)
        users_after = [item for item in messages_after if item.get("type") == "user"]
        self.assertEqual([item["id"] for item in users_after], ["legacy-item", "item-C", "item-D"])
        self.assertEqual([item["text"] for item in users_after], ["legacy old input", "delivered C", "new D"])
        self.assertEqual([item.get("metadata") for item in users_after[1:]], [
            {"generation": 1, "kind": "C"}, {"generation": 2, "kind": "D"},
        ])
        self.assertTrue(all("text" in item and "content" not in item for item in users_after))
        self.assertFalse(any(item.get("type") == "user" and item.get("id") == "item-A" for item in messages_after))
        self.assertFalse(any(item.get("type") == "user" and item.get("id") == "item-B" for item in messages_after))
        provider_calls = len(self.provider.requests)
        self.assertEqual(provider_calls, 3)

        legacy_enqueued = [event for event in before["events"] if event.get("type") == "session.inbox.enqueued" and
                           event.get("data", {}).get("inboxID") == "legacy-item"]
        legacy_delivered = [event for event in before["events"] if event.get("type") == "session.inbox.delivered" and
                            event.get("data", {}).get("inboxID") == "legacy-item"]
        self.assertTrue(legacy_enqueued)
        self.assertEqual(legacy_delivered, [])

        app.stop()
        self.app = None
        native = self.start_native_agent(recovery_root)
        self.addCleanup(native.close)
        native_inbox_after = native.command("session.inbox.list", sessionID=session_id)
        self.assertTrue(native_inbox_after["ok"])
        self.assertEqual(native_inbox_after["result"], native_items_before)
        self.assertEqual(len(self.provider.requests), provider_calls)
        native.close()

        recovered = self.operator("snapshot", recovery_db, recovery_manifest)
        self.assertEqual(recovered["authoritative_sha256"], before["authoritative_sha256"])
        self.assertEqual(recovered["events"], before["events"])
        self.assertEqual(recovered["baseline_modes"].get("item-U"), "baseline")
        self.assertEqual(recovered["rows"].get("item-A"), True)
        self.assertEqual(recovered["rows"].get("item-B"), before["rows"].get("item-B"))
        self.assertEqual(recovered["rows"].get("item-C"), True)
        self.assertEqual(recovered["rows"].get("item-D"), True)
        self.assertEqual(recovered["user_projections"].get("item-C"), True)
        self.assertEqual(recovered["user_projections"].get("item-D"), True)
        self.assertEqual(recovered["rows"].get("item-U"), updated_state[0])
        self.assertEqual(recovered["user_projections"].get("item-U"), updated_state[1])
        for item_id in ("item-C", "item-D"):
            delivered = [event for event in recovered["events"] if event.get("type") == "session.inbox.delivered" and
                         event.get("data", {}).get("inboxID") == item_id]
            self.assertEqual(len(delivered), 1)
            self.assertEqual(set(delivered[0]["data"]), {"sessionID", "inboxID"})
            self.assertEqual(delivered[0]["data"]["sessionID"], session_id)

        app = self.start_app(root=recovery_root)
        self.assertEqual(self.public_page(app, f"/api/session/{session_id}/inbox"), inbox_before)
        self.assertEqual(self.public_page(app, f"/api/session/{session_id}/message?limit=100&order=asc"), messages_before)
        app.stop()
        self.app = None
        reopened_twice = self.operator("snapshot", recovery_db, recovery_manifest)
        self.assertEqual(reopened_twice["authoritative_sha256"], recovered["authoritative_sha256"])
        self.assertEqual(reopened_twice["events"], recovered["events"])
        self.assertEqual(len(self.provider.requests), provider_calls)

    def test_corrupt_recoverable_prefix_fails_before_ready(self):
        app = self.start_app()
        session_id = app.create()["id"]
        self.prompt(app, session_id, "item-A", "pending A", {"generation": 1})
        app.stop()
        self.app = None

        manifest = self.profile / "negative-manifest.json"
        manifest.write_text(json.dumps({
            "session": session_id,
            "pending": "item-A",
            "cancelled": "item-B",
            "delivered": [],
        }))
        corrupt_root = self.root / "corrupt-copy"
        self.copy_profile(corrupt_root)
        corrupt_manifest = corrupt_root / "negative-manifest.json"
        corrupted = self.operator("corrupt", corrupt_root / "state.db", corrupt_manifest)
        self.assertEqual(corrupted, {"corrupted": 1})
        corrupt_before = self.operator("snapshot", corrupt_root / "state.db", corrupt_manifest)

        provider = TUI.Provider()
        self.addCleanup(provider.close)
        env = os.environ.copy()
        env.update({
            "OPENCODE_RUST_HTTP_TOKEN": TUI.TOKEN,
            "OPENCODE_TEST_HOME": str(corrupt_root / "home"),
            "XDG_CONFIG_HOME": str(corrupt_root / "config"),
            "XDG_DATA_HOME": str(corrupt_root / "data"),
            "XDG_STATE_HOME": str(corrupt_root / "state"),
        })
        env.pop("OPENROUTER_API_KEY", None)
        command = [os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(corrupt_root / "state.db"),
                   "--directory", str(self.profile / "project"), "--base-url", provider.url,
                   "--model", TUI.MODEL, "--bun", os.environ["OPENCODE_BUN"],
                   "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--timeout-ms", "15000",
                   "--max-steps", "1", "--tool-policy", "none", "--tui-compat", "on"]
        process = subprocess.Popen(command, cwd=HERE.parents[2], env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            stdout, stderr = process.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            self.fail("corrupt recoverable prefix did not fail before readiness")
        self.assertNotEqual(process.returncode, 0)
        output = stdout + stderr
        ready_events = []
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(event, dict) and event.get("event") == "ready":
                ready_events.append(event)
        self.assertEqual(ready_events, [])
        self.assertIn("error: STORAGE_FAILED", output)
        self.assertEqual(provider.requests, [])
        corrupt_after = self.operator("snapshot", corrupt_root / "state.db", corrupt_manifest)
        self.assertEqual(corrupt_after["authoritative_sha256"], corrupt_before["authoritative_sha256"])
        self.assertEqual(corrupt_after["events"], corrupt_before["events"])


if __name__ == "__main__":
    unittest.main()
