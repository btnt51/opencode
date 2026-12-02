"""Public tests for coalesced prompt wakes in the Rust HTTP API."""

import http.client
import json
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

from test_m2b_http import SSEReader
from test_tui_mvp import App, EventWatch, Provider, TOKEN


class NativeEventWatch:
    def __init__(self, base):
        self.seen = []
        parts = urlsplit(base)
        self.connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=8)
        self.connection.request(
            "GET", "/experimental/m2/events",
            headers={"Authorization": "Bearer " + TOKEN, "Accept": "text/event-stream"},
        )
        self.response = self.connection.getresponse()
        self.reader = SSEReader(self.response, self.connection)

    def collect(self, predicate, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                value = self.reader.next(timeout=max(0.05, deadline - time.monotonic()))
            except TimeoutError:
                break
            self.seen.append(value)
            if predicate(value):
                return self.seen
        raise AssertionError("expected native public event was not observed")

    def close(self):
        self.connection.close()


def native_command(app, ident, operation, session_id, **fields):
    payload = {"id": ident, "op": operation, **fields}
    if session_id is not None:
        payload["sessionID"] = session_id
    request = Request(
        app.base + "/experimental/m2/command",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
    )
    with urlopen(request, timeout=10) as response:
        return response.status, json.loads(response.read())


def wait_for_active(testcase, app, session_ids, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status, reply = native_command(
            app, f"active-sessions-{time.monotonic_ns()}", "session.execution.active", None
        )
        testcase.assertEqual(status, 200)
        testcase.assertTrue(reply["ok"])
        if set(reply["result"]) == session_ids:
            return
        time.sleep(0.02)
    testcase.fail("public active-session list did not reach the expected set")


class PromptWakeTests(unittest.TestCase):
    def test_steers_during_held_prompt_coalesce_into_one_followup_request(self):
        provider = Provider()
        provider.mode = "hold"
        provider.hold_timeout = 65
        app = App(self, provider)
        watch = app.watch()
        native = NativeEventWatch(app.base)
        session_b_id = None
        cleaned_b = False
        try:
            session = app.create()
            session_id = session["id"]
            session_b = app.create()
            session_b_id = session_b["id"]
            session_c_id = app.create()["id"]
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)

            status, first = app.call(
                "POST", f"/api/session/{session_id}/prompt", {"id": "first", "text": "Start working"}
            )
            self.assertEqual(status, 200)
            self.assertEqual(first["data"]["id"], "first")
            self.assertEqual(first["data"]["sessionID"], session_id)
            self.assertEqual(first["data"]["type"], "user")
            self.assertEqual(first["data"]["delivery"], "steer")
            self.assertEqual(first["data"]["payload"]["text"], "Start working")
            self.assertTrue(provider.partial.wait(8), "provider did not hold the first request")
            self.assertEqual(len(provider.requests), 1)
            self.assertFalse(provider.completed.is_set())

            status, reserved = native_command(
                app, "reserve-B", "session.prompt", session_b_id,
                itemID="B-pending", text="Reserved B",
            )
            self.assertEqual(status, 200)
            self.assertTrue(reserved["ok"])
            wait_for_active(self, app, {session_id, session_b_id})
            self.assertEqual(len(provider.requests), 1)

            status, rejected = app.call(
                "POST", f"/api/session/{session_c_id}/prompt", {"id": "C-prompt", "text": "Rejected C"}
            )
            self.assertEqual(status, 409)
            status, active = native_command(app, "active-after-C", "session.execution.active", None)
            self.assertEqual(status, 200)
            self.assertEqual(set(active["result"]), {session_id, session_b_id})
            status, inbox_c = app.call("GET", f"/api/session/{session_c_id}/inbox")
            self.assertEqual(status, 200)
            self.assertEqual(inbox_c["data"], [])

            admissions = []
            for ident, text in (("steer1", "First steer"), ("steer2", "Second steer")):
                status, result = app.call(
                    "POST",
                    f"/api/session/{session_id}/prompt",
                    {"id": ident, "text": text},
                )
                self.assertEqual(status, 200)
                admission = result["data"]
                self.assertEqual(admission["id"], ident)
                self.assertEqual(admission["sessionID"], session_id)
                self.assertEqual(admission["type"], "user")
                self.assertEqual(admission["delivery"], "steer")
                self.assertEqual(admission["payload"]["text"], text)
                admissions.append(admission)

            duplicate_status, duplicate = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": "steer1", "text": "replacement"},
            )
            self.assertEqual(duplicate_status, 200)
            self.assertEqual(duplicate["data"], admissions[0])
            self.assertEqual(len(provider.requests), 1)
            self.assertFalse(provider.release.is_set())
            self.assertFalse(provider.completed.is_set())
            status, active = native_command(app, "active-after-steers", "session.execution.active", None)
            self.assertEqual(status, 200)
            self.assertEqual(set(active["result"]), {session_id, session_b_id})

            status, interrupted = native_command(
                app, "interrupt-B", "session.interrupt", session_b_id, awaitSettlement=True
            )
            self.assertEqual(status, 200)
            self.assertTrue(interrupted["ok"])
            status, idle_b = native_command(app, "idle-B", "session.awaitIdle", session_b_id)
            self.assertEqual(status, 200)
            self.assertTrue(idle_b["ok"])
            cleaned_b = True
            status, active = native_command(app, "active-after-B", "session.execution.active", None)
            self.assertEqual(status, 200)
            self.assertEqual(set(active["result"]), {session_id})
            status, history_b = native_command(app, "history-B", "session.history", session_b_id)
            self.assertEqual(status, 200)
            self.assertTrue(history_b["ok"])
            self.assertEqual([item["itemID"] for item in history_b["result"]["inbox"]], ["B-pending"])
            self.assertEqual(len(provider.requests), 1)
            self.assertFalse(provider.release.is_set())
            self.assertFalse(provider.completed.is_set())

            first_period = native.collect(
                lambda item: item[0] == "execution.period.started" and item[1].get("sessionID") == session_id
            )[-1][1]
            provider.mode = "demo"
            provider.release.set()
            api_events = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded", timeout=20
            )
            self.assertTrue(provider.completed.wait(3))
            self.assertEqual(len(provider.requests), 2)
            second_users = [
                message["content"]
                for message in provider.requests[1]["messages"]
                if message.get("role") == "user"
            ]
            self.assertEqual(second_users, ["Start working", "First steer", "Second steer"])

            settled = native.collect(
                lambda item: item[0] == "execution.period.settled"
                and item[1].get("sessionID") == session_id
                and item[1].get("periodID") == first_period.get("periodID")
            )[-1][1]
            self.assertEqual(settled.get("outcome"), "succeeded")
            self.assertIsNone(settled.get("code"))
            self.assertIsNone(settled.get("reason"))
            period_events = [
                item[0]
                for item in native.seen
                if item[1].get("sessionID") == session_id
                and item[0] in ("execution.period.started", "execution.period.settled")
            ]
            self.assertEqual(period_events, ["execution.period.started", "execution.period.settled"])

            history_status, history = native_command(app, "history", "session.history", session_id)
            self.assertEqual(history_status, 200)
            self.assertTrue(history["ok"])
            self.assertEqual(history["result"]["lastExecution"]["status"], "completed")
            self.assertEqual(
                [item["itemID"] for item in history["result"]["messages"] if item["role"] == "user"],
                ["first", "steer1", "steer2"],
            )
            self.assertEqual(history["result"]["inbox"], [])

            status, page = app.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")
            self.assertEqual(status, 200)
            rows = page["data"]
            self.assertEqual([item["type"] for item in rows], ["user", "assistant", "user", "user", "assistant"])
            self.assertEqual([rows[index]["id"] for index in (0, 2, 3)], ["first", "steer1", "steer2"])
            self.assertEqual([rows[index]["text"] for index in (0, 2, 3)],
                             ["Start working", "First steer", "Second steer"])
            for index in (0, 2, 3):
                self.assertIsInstance(rows[index].get("time"), dict)
                self.assertIsInstance(rows[index]["time"].get("created"), (int, float))
            self.assertEqual(
                "".join(part.get("text", "") for part in rows[1]["content"]),
                "Hello world",
            )
            self.assertEqual(
                "".join(part.get("text", "") for part in rows[4]["content"]),
                "Rust TUI demo: Second steer",
            )
            delivered = {
                event.get("data", {}).get("inboxID")
                for event in api_events
                if event.get("type") == "session.inbox.delivered"
            }
            self.assertEqual(delivered, {"first", "steer1", "steer2"})

            before = len(provider.requests)
            status, wake = native_command(app, "empty-input-wake", "session.wake", session_id, scope="input")
            self.assertEqual(status, 200)
            self.assertTrue(wake["ok"])
            status, idle = native_command(app, "empty-input-idle", "session.awaitIdle", session_id)
            self.assertEqual(status, 200)
            self.assertTrue(idle["ok"])
            self.assertEqual(len(provider.requests), before)
        finally:
            if session_b_id is not None and not cleaned_b:
                try:
                    native_command(app, "cleanup-interrupt-B", "session.interrupt", session_b_id,
                                   awaitSettlement=True)
                    native_command(app, "cleanup-idle-B", "session.awaitIdle", session_b_id)
                except Exception:
                    pass
            native.close()
            watch.close()
            app.close()
            provider.close()

if __name__ == "__main__":
    unittest.main()
