"""Public admission checks for durable prompt enqueue."""

import json
import os
import queue
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


E2E = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(E2E))

from test_tui_mvp import App, EventWatch, Provider, TOKEN
from test_m2b_http import JSONLReader, Provider as M2BProvider, Server


class DurableEnqueueTests(unittest.TestCase):
    def setUp(self):
        self.apps = []

    def tearDown(self):
        for app in reversed(self.apps):
            app.close()

    def app(self, provider=None, root=None):
        result = App(self, provider, root=root)
        self.apps.append(result)
        return result

    def observer(self, action, app, session_id, item_id):
        return self.observer_db(action, app.db, session_id, item_id)

    def observer_db(self, action, db, session_id, item_id):
        command = os.environ.get("M3_ADMISSION_OBSERVER")
        self.assertTrue(command, "M3_ADMISSION_OBSERVER is required for admission evidence")
        result = subprocess.run(
            [command, action, str(Path(db).resolve()), session_id, item_id],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, f"admission observer action {action} failed")
        return json.loads(result.stdout) if action == "receipt" else None

    def test_jsonl_prompt_is_durably_admitted(self):
        provider = Provider()
        temporary = tempfile.TemporaryDirectory(prefix="m3-jsonl-admission-")
        process = None
        root = Path(temporary.name)
        db = root / "state.sqlite"
        directory = root / "project"
        directory.mkdir()
        env = os.environ.copy()
        env.update(
            {
                "OPENCODE_RUST_HTTP_TOKEN": "m3_synthetic_token_0123456789",
                "OPENCODE_TEST_HOME": str(root / "home"),
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_DATA_HOME": str(root / "data"),
                "XDG_STATE_HOME": str(root / "state"),
            }
        )
        command = [
            os.environ["OPENCODE_RUST_BIN"],
            "agent",
            "--db",
            str(db),
            "--directory",
            str(directory),
            "--base-url",
            provider.url,
            "--model",
            "fixture",
            "--bun",
            os.environ["OPENCODE_BUN"],
            "--host",
            os.environ["OPENCODE_BRIDGE_HOST"],
        ]
        reader = None
        try:
            process = subprocess.Popen(
                command,
                cwd=E2E.parents[1],
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            reader = JSONLReader(process.stdout)
            ready = reader.next(70)
            self.assertEqual(ready.get("protocol"), "m2a/2")
            process.stdin.write(
                (json.dumps({"id": "create-A", "op": "session.create", "sessionID": "jsonl-session-A"}) + "\n").encode()
            )
            process.stdin.flush()
            created = reader.next()
            self.assertEqual(created["id"], "create-A")
            self.assertEqual(created["result"]["sessionID"], "jsonl-session-A")

            process.stdin.write(
                (
                    json.dumps(
                        {
                            "id": "prompt-A",
                            "op": "session.prompt",
                            "sessionID": "jsonl-session-A",
                            "itemID": "jsonl-admit-A",
                            "text": "jsonl durable text",
                            "resume": False,
                        }
                    )
                    + "\n"
                ).encode()
            )
            process.stdin.flush()
            accepted = reader.next()
            self.assertEqual(accepted["id"], "prompt-A")
            self.assertEqual(
                accepted["result"],
                {"sessionID": "jsonl-session-A", "itemID": "jsonl-admit-A"},
            )
            receipt = self.observer_db("receipt", db, "jsonl-session-A", "jsonl-admit-A")
            self.assertTrue(receipt["committed"])
            self.assertEqual(receipt["enqueueCount"], 1)
            self.assertEqual(receipt["sessionID"], "jsonl-session-A")
            self.assertEqual(receipt["itemID"], "jsonl-admit-A")
            self.assertEqual(receipt["text"], "jsonl durable text")
            self.assertEqual(provider.requests, [])
        finally:
            try:
                if process is not None and process.poll() is None:
                    process.stdin.write((json.dumps({"id": "close", "op": "close"}) + "\n").encode())
                    process.stdin.flush()
                    try:
                        closed = reader.next(10)
                        self.assertEqual(closed["id"], "close")
                        self.assertTrue(closed["ok"])
                        self.assertIsNone(closed["result"])
                        self.assertEqual(process.wait(timeout=10), 0)
                    except (subprocess.TimeoutExpired, EOFError):
                        process.terminate()
                        process.wait(timeout=3)
            finally:
                if process is not None:
                    if process.poll() is None:
                        process.terminate()
                        process.wait(timeout=3)
                    for stream in (process.stdin, process.stdout):
                        if stream and not stream.closed:
                            stream.close()
                provider.close()
                temporary.cleanup()

    def test_prompt_response_event_order_and_execution(self):
        app = self.app()
        session = app.create()
        session_id = session["id"]
        item_id = "admit-A"
        watch = app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, response = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": item_id, "text": "durable-A"},
            )
            self.assertEqual(status, 200)
            self.assertEqual(response["data"]["id"], item_id)
            self.assertEqual(response["data"]["sessionID"], session_id)
            self.assertTrue(response["data"]["time"]["created"])
            self.assertEqual(response["data"]["type"], "user")
            self.assertEqual(response["data"]["payload"]["text"], "durable-A")
            self.assertEqual(response["data"]["delivery"], "steer")

            events = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded",
                timeout=10,
            )
            self.assertEqual(
                [event.get("type") for event in events if event.get("type", "").startswith("session.execution.")][-1:],
                ["session.execution.succeeded"],
            )
            enqueued = [event for event in events if event.get("type") == "session.inbox.enqueued"]
            self.assertEqual(len(enqueued), 1)
            data = enqueued[0]["data"]
            self.assertEqual(data["sessionID"], session_id)
            self.assertEqual(data["inboxID"], item_id)
            self.assertEqual(data["item"]["payload"]["text"], "durable-A")
            receipt = self.observer("receipt", app, session_id, item_id)
            self.assertTrue(receipt["committed"])
            self.assertEqual(receipt["enqueueCount"], 1)
            self.assertEqual(receipt["sessionID"], session_id)
            self.assertEqual(receipt["itemID"], item_id)
            self.assertEqual(receipt["text"], "durable-A")
            self.assertEqual(enqueued[0]["id"], receipt["eventID"])
            self.assertEqual(enqueued[0]["durable"]["seq"], receipt["seq"])
            execution = next(
                index
                for index, event in enumerate(events)
                if event.get("type") in (
                    "session.execution.started",
                    "session.step.started",
                    "session.execution.succeeded",
                )
            )
            self.assertLess(events.index(enqueued[0]), execution)
            self.assertTrue(app.provider.requests)
            self.assertIn("durable-A", json.dumps(app.provider.requests[0]))
        finally:
            watch.close()

    def test_admit_only_survives_reopen_with_stable_receipt(self):
        app = self.app()
        session_id = app.create()["id"]
        item_id = "admit-pending-A"
        status, response = app.call(
            "POST",
            f"/api/session/{session_id}/prompt",
            {"id": item_id, "text": "pending durable text", "resume": False},
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["data"]["id"], item_id)
        before = self.observer("receipt", app, session_id, item_id)
        self.assertEqual(before["sessionID"], session_id)
        self.assertEqual(before["itemID"], item_id)
        self.assertTrue(before["committed"])
        self.assertEqual(before["enqueueCount"], 1)
        self.assertEqual(before["text"], "pending durable text")
        inbox_status, inbox_response = app.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(inbox_status, 200)
        entry = next(item for item in inbox_response["data"] if item["id"] == item_id)
        self.assertEqual(entry["payload"]["text"], "pending durable text")
        self.assertEqual(entry["delivery"], "steer")
        message_status, message_response = app.call("GET", f"/api/session/{session_id}/message")
        self.assertEqual(message_status, 200)
        self.assertFalse(any(item["id"] == item_id for item in message_response["data"]))
        self.assertEqual(app.provider.requests, [])

        root = app.root
        provider = app.provider
        app.stop()
        reopened = self.app(provider=provider, root=root)
        inbox_status, inbox_response = reopened.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(inbox_status, 200)
        entry = next(item for item in inbox_response["data"] if item["id"] == item_id)
        self.assertEqual(entry["payload"]["text"], "pending durable text")
        self.assertEqual(entry["delivery"], "steer")
        after = self.observer("receipt", reopened, session_id, item_id)
        self.assertTrue(after["committed"])
        self.assertEqual(after["enqueueCount"], 1)
        self.assertEqual(after["eventID"], before["eventID"])
        self.assertEqual(after["seq"], before["seq"])
        self.assertEqual(after["text"], before["text"])
        self.assertEqual(provider.requests, [])

    def test_resume_true_executes_on_fresh_profile(self):
        app = self.app()
        session_id = app.create()["id"]
        item_id = "resume-true-A"
        watch = app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, response = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": item_id, "text": "resume true text", "resume": True},
            )
            self.assertEqual(status, 200)
            self.assertEqual(response["data"]["id"], item_id)
            self.assertEqual(response["data"]["payload"]["text"], "resume true text")
            events = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded",
                timeout=10,
            )
            self.assertTrue(any(event.get("type") == "session.execution.succeeded" for event in events))
            self.assertTrue(app.provider.completed.is_set())
            self.assertTrue(app.provider.requests)
            self.assertIn("resume true text", json.dumps(app.provider.requests[0]))
            receipt = self.observer("receipt", app, session_id, item_id)
            self.assertTrue(receipt["committed"])
            self.assertEqual(receipt["enqueueCount"], 1)
            self.assertEqual(receipt["sessionID"], session_id)
            self.assertEqual(receipt["itemID"], item_id)
            self.assertEqual(receipt["text"], "resume true text")
        finally:
            watch.close()

    def test_experimental_command_default_resume_correlates_commits_and_executes(self):
        self.assert_experimental_command_prompt(resume=None, session_id="command-default-A")

    def test_experimental_command_resume_true_correlates_commits_and_executes(self):
        self.assert_experimental_command_prompt(resume=True, session_id="command-true-A")

    def assert_experimental_command_prompt(self, resume, session_id):
        provider = M2BProvider()
        server = None
        connection = None
        try:
            server = Server(self, provider=provider)
            status, _, created = server.command_request(
                "session.create",
                ident="create-" + session_id,
                sessionID=session_id,
            )
            self.assertEqual(status, 200)
            self.assertEqual(created["id"], "create-" + session_id)
            self.assertEqual(created["result"]["sessionID"], session_id)

            connection, response, reader = server.subscribe()
            self.assertEqual(response.status, 200)
            self.assertEqual(reader.next(), ("connected", {"protocol": "m2b/2"}))
            item_id = "item-" + session_id
            fields = {
                "sessionID": session_id,
                "itemID": item_id,
                "text": "provider text " + session_id,
            }
            if resume is not None:
                fields["resume"] = resume
            status, _, accepted = server.command_request(
                "session.prompt",
                ident="prompt-" + session_id,
                **fields,
            )
            self.assertEqual(status, 200)
            self.assertEqual(accepted["id"], "prompt-" + session_id)
            self.assertTrue(accepted["ok"])
            self.assertEqual(
                accepted["result"],
                {"sessionID": session_id, "itemID": item_id},
            )

            settled = None
            deadline = time.monotonic() + 20
            while settled is None and time.monotonic() < deadline:
                name, event = reader.next(timeout=min(10, max(0.1, deadline - time.monotonic())))
                if name == "execution.period.settled" and event.get("sessionID") == session_id:
                    settled = event
            self.assertIsNotNone(settled, "public execution settlement event did not arrive")
            self.assertEqual(settled["outcome"], "succeeded")
            receipt = self.observer_db("receipt", server.db, session_id, item_id)
            self.assertTrue(receipt["committed"])
            self.assertEqual(receipt["enqueueCount"], 1)
            self.assertEqual(receipt["sessionID"], session_id)
            self.assertEqual(receipt["itemID"], item_id)
            self.assertEqual(receipt["text"], "provider text " + session_id)

            requests = []
            while not provider.requests.empty():
                requests.append(provider.requests.get_nowait())
            self.assertTrue(requests)
            self.assertIn("provider text " + session_id, json.dumps(requests))
        finally:
            if connection is not None:
                connection.close()
            if server is not None:
                server.stop()
            else:
                provider.close()

    def test_write_failure_rejects_without_admission_then_recovers(self):
        app = self.app()
        session_id = app.create()["id"]
        root = app.root
        provider = app.provider
        try:
            app.stop()
            self.observer("fail-on", app, session_id, "reject-A")
            app = self.app(provider=provider, root=root)
            watch = app.watch()
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, _ = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": "reject-A", "text": "rejected text"},
            )
            self.assertEqual(status, 503)
            receipt = self.observer("receipt", app, session_id, "reject-A")
            self.assertEqual(receipt["sessionID"], session_id)
            self.assertEqual(receipt["itemID"], "reject-A")
            self.assertFalse(receipt["committed"])
            self.assertEqual(receipt["enqueueCount"], 0)
            self.assertEqual(app.provider.requests, [])
            self.assertFalse(
                any(event.get("type") == "session.inbox.enqueued" for event in drain(watch.items)),
                "a rejected prompt emitted an enqueue event",
            )

            watch.close()
            app.stop()
            self.observer("fail-off", app, session_id, "control-A")
            app = self.app(provider=provider, root=root)
            watch = app.watch()
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, _ = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": "control-A", "text": "control text"},
            )
            self.assertEqual(status, 200)
            events = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded",
                timeout=10,
            )
            self.assertTrue(any(event.get("type") == "session.inbox.enqueued" for event in events))
            self.assertTrue(
                all(
                    event.get("data", {}).get("inboxID") == "control-A"
                    for event in events
                    if event.get("type") == "session.inbox.enqueued"
                )
            )
            self.assertTrue(app.provider.requests)
            self.assertIn("control text", json.dumps(app.provider.requests[-1]))
            self.assertNotIn("rejected text", json.dumps(app.provider.requests))
        finally:
            if "watch" in locals():
                watch.close()
            if app.process.poll() is None:
                app.stop()
            self.observer("fail-off", app, session_id, "cleanup")

    def test_invalid_inputs_are_not_admitted_or_executed(self):
        app = self.app()
        session_id = app.create()["id"]
        watch = app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            for item_id, payload in (
                ("empty-A", {"id": "empty-A", "text": ""}),
                ("resume-A", {"id": "resume-A", "text": "invalid resume", "resume": "invalid"}),
            ):
                status, _ = app.call(
                    "POST",
                    f"/api/session/{session_id}/prompt",
                    payload,
                )
                self.assertEqual(status, 400)
                receipt = self.observer("receipt", app, session_id, item_id)
                self.assertFalse(receipt["committed"])
                self.assertEqual(receipt["enqueueCount"], 0)
            self.assertEqual(app.provider.requests, [])
            self.assertFalse(
                any(event.get("type") == "session.inbox.enqueued" for event in drain(watch.items)),
                "an invalid prompt emitted an enqueue event",
            )
        finally:
            watch.close()

    def test_legacy_enqueue_duplicate_after_upgrade_is_inert(self):
        legacy_binary = os.environ.get("OPENCODE_M3_LEGACY_BIN")
        self.assertTrue(legacy_binary, "OPENCODE_M3_LEGACY_BIN is required for legacy admission coverage")
        configured_binary = os.environ.get("OPENCODE_RUST_BIN")
        self.assertTrue(configured_binary, "OPENCODE_RUST_BIN is required for upgrade admission coverage")
        previous_binary = os.environ.get("OPENCODE_RUST_BIN")
        previous_host = os.environ.get("OPENCODE_BRIDGE_HOST")
        legacy_host = os.environ.get("OPENCODE_M3_LEGACY_HOST")
        os.environ["OPENCODE_RUST_BIN"] = legacy_binary
        if legacy_host is not None:
            os.environ["OPENCODE_BRIDGE_HOST"] = legacy_host
        try:
            app = self.app()
        finally:
            if previous_binary is None:
                os.environ.pop("OPENCODE_RUST_BIN", None)
            else:
                os.environ["OPENCODE_RUST_BIN"] = previous_binary
            if previous_host is None:
                os.environ.pop("OPENCODE_BRIDGE_HOST", None)
            else:
                os.environ["OPENCODE_BRIDGE_HOST"] = previous_host
        watch = None
        try:
            session = app.create()
            session_id = session["id"]
            item_id = "legacy-item-A"
            accepted = self.experimental_command(
                app,
                "session.enqueue",
                "old-enqueue",
                sessionID=session_id,
                itemID=item_id,
                text="legacy original text",
            )
            self.assertEqual(accepted["id"], "old-enqueue")
            self.assertTrue(accepted["ok"])
            self.assertEqual(
                accepted["result"],
                {"sessionID": session_id, "itemID": item_id},
            )
            history = self.experimental_command(
                app,
                "session.history",
                "history-before-upgrade",
                sessionID=session_id,
            )
            self.assertEqual(
                history["result"]["inbox"],
                [{"itemID": item_id, "text": "legacy original text"}],
            )
            inbox_status, inbox = app.call("GET", f"/api/session/{session_id}/inbox")
            self.assertEqual(inbox_status, 200)
            self.assertEqual(inbox["data"], [])

            root = app.root
            provider = app.provider
            app.stop()
            calls_before_upgrade = len(provider.requests)
            app = self.app(provider=provider, root=root)
            watch = app.watch()
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, repeated = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": item_id, "text": "changed duplicate text", "resume": True},
            )
            self.assertEqual(status, 200)
            self.assertEqual(repeated["data"]["id"], item_id)
            self.assertEqual(repeated["data"]["payload"]["text"], "legacy original text")
            history = self.experimental_command(
                app,
                "session.history",
                "history-after-upgrade",
                sessionID=session_id,
            )
            self.assertTrue(
                any(item["itemID"] == item_id and item["text"] == "legacy original text"
                    for item in history["result"]["inbox"])
            )
            inbox_status, inbox = app.call("GET", f"/api/session/{session_id}/inbox")
            self.assertEqual(inbox_status, 200)
            entry = next(item for item in inbox["data"] if item["id"] == item_id)
            self.assertEqual(entry["payload"]["text"], "legacy original text")
            self.assertEqual(len(provider.requests), calls_before_upgrade)

            watch.close()
            watch = None
            app.stop()
            app = self.app(provider=provider, root=root)
            inbox_status, inbox = app.call("GET", f"/api/session/{session_id}/inbox")
            self.assertEqual(inbox_status, 200)
            entry = next(item for item in inbox["data"] if item["id"] == item_id)
            self.assertEqual(entry["payload"]["text"], "legacy original text")
            self.assertEqual(len(provider.requests), calls_before_upgrade)
            watch = app.watch()
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)

            control_session = app.create()
            control_session_id = control_session["id"]
            control_id = "control-after-legacy-A"
            status, control = app.call(
                "POST",
                f"/api/session/{control_session_id}/prompt",
                {"id": control_id, "text": "control after legacy", "resume": True},
            )
            self.assertEqual(status, 200)
            self.assertEqual(control["data"]["id"], control_id)
            control_events = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded",
                timeout=10,
            )
            self.assertTrue(any(event.get("type") == "session.execution.succeeded" for event in control_events))
            self.assertFalse(
                any(
                    event.get("type") in ("session.execution.started", "session.execution.succeeded")
                    and event.get("data", {}).get("sessionID") == session_id
                    for event in control_events
                )
            )
            self.assertEqual(len(provider.requests), calls_before_upgrade + 1)
            control_request = json.dumps(provider.requests[-1])
            self.assertIn("control after legacy", control_request)
            self.assertNotIn("changed duplicate text", control_request)
            self.assertNotIn("legacy original text", control_request)
        finally:
            if watch is not None:
                watch.close()

    def test_projection_fault_keeps_admission_readable_and_deduplicated(self):
        app = self.app()
        session_id = app.create()["id"]
        item_id = "projection-fault-A"
        root = app.root
        provider = app.provider
        watch = None
        try:
            app.stop()
            self.observer("projection-fail-on", app, session_id, item_id)
            app = self.app(provider=provider, root=root)
            watch = app.watch()
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, accepted = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": item_id, "text": "projection original text"},
            )
            self.assertEqual(status, 200)
            self.assertEqual(accepted["data"]["id"], item_id)
            self.assertEqual(accepted["data"]["payload"]["text"], "projection original text")
            events = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded",
                timeout=10,
            )
            self.assertTrue(any(event.get("type") == "session.execution.succeeded" for event in events))
            enqueued = [event for event in events if event.get("type") == "session.inbox.enqueued"]
            self.assertEqual(len(enqueued), 1)
            self.assertEqual(enqueued[0]["data"]["sessionID"], session_id)
            self.assertEqual(enqueued[0]["data"]["inboxID"], item_id)
            receipt = self.observer("receipt", app, session_id, item_id)
            self.assertTrue(receipt["committed"])
            self.assertEqual(receipt["enqueueCount"], 1)
            self.assertEqual(enqueued[0]["id"], receipt["eventID"])
            self.assertEqual(enqueued[0]["durable"]["seq"], receipt["seq"])
            self.assertEqual(len(provider.requests), 1)
            self.assertIn("projection original text", json.dumps(provider.requests[0]))
            self.assert_user_message(app, session_id, item_id, "projection original text")

            watch.close()
            watch = None
            app.stop()
            self.observer("projection-fail-off", app, session_id, item_id)
            app = self.app(provider=provider, root=root)
            duplicate_status, duplicate = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": item_id, "text": "changed projection text", "resume": True},
            )
            self.assertEqual(duplicate_status, 200)
            self.assertEqual(duplicate["data"]["id"], item_id)
            self.assertEqual(duplicate["data"]["payload"]["text"], "projection original text")
            self.assert_user_message(app, session_id, item_id, "projection original text")
            reopened_receipt = self.observer("receipt", app, session_id, item_id)
            self.assertTrue(reopened_receipt["committed"])
            self.assertEqual(reopened_receipt["enqueueCount"], 1)
            self.assertEqual(reopened_receipt["eventID"], receipt["eventID"])
            self.assertEqual(reopened_receipt["seq"], receipt["seq"])
            self.assertEqual(reopened_receipt["text"], receipt["text"])
            self.assertEqual(len(provider.requests), 1)
        finally:
            if watch is not None:
                watch.close()
            if app.process.poll() is None:
                app.stop()
            self.observer("projection-fail-off", app, session_id, item_id)

    def assert_user_message(self, app, session_id, item_id, text):
        status, response = app.call(
            "GET",
            f"/api/session/{session_id}/message?limit=50&order=asc",
        )
        self.assertEqual(status, 200)
        message = next(item for item in response["data"] if item.get("id") == item_id)
        self.assertEqual(message["type"], "user")
        self.assertEqual(message["text"], text)

    def experimental_command(self, app, operation, request_id, **fields):
        request = Request(
            app.base + "/experimental/m2/command",
            data=json.dumps({"id": request_id, "op": operation, **fields}).encode(),
            headers={
                "Authorization": "Bearer " + TOKEN,
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=5) as response:
                return json.loads(response.read())
        except HTTPError as error:
            self.fail(f"experimental command returned HTTP {error.code}")


def drain(items):
    values = []
    while True:
        try:
            values.append(items.get_nowait())
        except queue.Empty:
            return values


if __name__ == "__main__":
    unittest.main()
