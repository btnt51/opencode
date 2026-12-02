"""Public HTTP checks for prompt delivery across owner death."""

import base64
import json
import os
import queue
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
E2E = HERE.parents[1]
import importlib.util

SPEC = importlib.util.spec_from_file_location("delivery_crash_tui_helper", E2E / "test_tui_mvp.py")
TUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TUI)
CRASH_SPEC = importlib.util.spec_from_file_location(
    "delivery_crash_owned_work_helper", E2E / "tests/m3-crash-owned-work/test_m3_crash_owned_work.py")
CRASH_HELPERS = importlib.util.module_from_spec(CRASH_SPEC)
CRASH_SPEC.loader.exec_module(CRASH_HELPERS)


class ZeroByteProvider:
    """Loopback provider that sends no HTTP response bytes until released."""

    def __init__(self):
        self.requests = queue.Queue()
        self.gates = []
        self.request_count = 0
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                gate = threading.Event()
                request = {"payload": payload, "gate": gate, "response_bytes": 0}
                with owner.lock:
                    owner.gates.append(gate)
                    owner.request_count += 1
                owner.requests.put(request)
                gate.wait(30)
                if not gate.is_set():
                    return
                body = b"".join(
                    ("data: " + json.dumps(event) + "\n\n").encode()
                    for event in (
                        {"id": "delivery-fixture", "object": "chat.completion.chunk", "model": TUI.MODEL,
                         "choices": [{"index": 0, "delta": {"content": "delivery recovered"}, "finish_reason": None}]},
                        {"id": "delivery-fixture", "object": "chat.completion.chunk", "model": TUI.MODEL,
                         "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                    )
                ) + b"data: [DONE]\n\n"
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                    request["response_bytes"] = len(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *_args):
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def next_request(self, timeout=8):
        return self.requests.get(timeout=timeout)

    def assert_silent(self, case, timeout=0.3):
        with case.assertRaises(queue.Empty):
            self.requests.get(timeout=timeout)

    def close(self):
        with self.lock:
            gates = list(self.gates)
        for gate in gates:
            gate.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class ManagedProfileApp:
    """ProfileApp-compatible public HTTP harness with managed recovery enabled."""

    def __init__(self, case, provider, profile_root, managed=True, physical_steps=False):
        self.case = case
        self.provider = provider
        self.root = Path(profile_root)
        self.db = self.root / "state.db"
        self.directory = self.root / "project"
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
        command = [os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db),
                   "--directory", str(self.directory), "--base-url", self.provider.url,
                   "--model", TUI.MODEL, "--bun", os.environ["OPENCODE_BUN"],
                   "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--timeout-ms", "15000",
                   "--max-steps", "2" if physical_steps else "1", "--tool-policy", "none", "--tui-compat", "on"]
        if physical_steps:
            command.extend(["--step-accounting", "physical"])
        if managed:
            command.extend(["--restart-recovery", "managed"])
        self.process = subprocess.Popen(command, cwd=E2E, env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, start_new_session=True)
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
                            self.base = ready["url"].rstrip("/")
                            return
            raise AssertionError("server did not become ready within 30 seconds")
        except BaseException:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait(timeout=3)
            raise
        finally:
            selector.close()

    def call(self, method, path, data=None):
        headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + TUI.TOKEN).encode()).decode()}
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
            return error.code, json.loads(body) if body else None

    def create(self):
        status, result = self.call("POST", "/api/session", {"location": {"directory": str(self.directory)}})
        self.case.assertEqual(status, 200)
        return result["data"]

    def watch(self):
        return TUI.EventWatch(self.base)

    def kill_owner(self):
        pid = self.process.pid
        self.case.assertIsNone(self.process.poll(), "test-owned server exited before SIGKILL")
        rows = CRASH_HELPERS.process_rows([pid])
        self.case.assertIn(pid, rows, "test-owned process must be observable before SIGKILL")
        self.case.assertEqual(rows[pid]["pgid"], pid, "SIGKILL target must own its process group")
        os.killpg(pid, signal.SIGKILL)
        self.process.wait(timeout=10)
        self.case.assertEqual(self.process.returncode, -signal.SIGKILL)
        if self.process.stdout is not None:
            self.process.stdout.close()
        deadline = time.monotonic() + 5
        alive = [pid]
        while time.monotonic() < deadline:
            members = [int(path.name) for path in Path("/proc").glob("[0-9]*") if path.name.isdigit()]
            group_rows = CRASH_HELPERS.process_rows(members)
            alive = [member for member, row in group_rows.items()
                     if row["pgid"] == pid and row["state"] not in {"Z", "X"}]
            if not alive:
                break
            time.sleep(0.02)
        self.case.assertEqual(alive, [], "test-owned process group must have no live members before reopen")

    def stop(self):
        if self.process.poll() is not None:
            if self.process.stdout is not None:
                self.process.stdout.close()
            return
        os.killpg(self.process.pid, signal.SIGTERM)
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait(timeout=2)
        if self.process.stdout is not None:
            self.process.stdout.close()


class DeliveryCrashTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-delivery-crash-")
        self.root = Path(self.temp.name)
        self.provider = ZeroByteProvider()
        self.apps = []
        self.watches = []
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for watch in self.watches:
            watch.close()
        for app in reversed(self.apps):
            app.stop()
        self.provider.close()
        self.temp.cleanup()

    def start_default(self, root):
        app = ManagedProfileApp(self, self.provider, root, managed=False)
        self.apps.append(app)
        return app

    def start_managed(self, root):
        app = ManagedProfileApp(self, self.provider, root, physical_steps=True)
        self.apps.append(app)
        return app

    def public_data(self, app, path):
        status, result = app.call("GET", path)
        self.assertEqual(status, 200)
        self.assertIn("data", result)
        return result["data"]

    def submit(self, app, session_id, item_id, text, metadata, resume):
        return app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id, "text": text, "metadata": metadata, "resume": resume,
        })

    def native_resume(self, app, session_id):
        command = {"id": "resume-1", "op": "session.resume", "sessionID": session_id}
        request = Request(app.base + "/experimental/m2/command", data=json.dumps(command).encode(),
                          headers={"Authorization": "Bearer " + TUI.TOKEN, "Content-Type": "application/json"})
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "resume-1", "ok": True, "result": None})

    def native_call(self, app, command):
        request = Request(app.base + "/experimental/m2/command", data=json.dumps(command).encode(),
                          headers={"Authorization": "Bearer " + TUI.TOKEN,
                                   "Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=3) as response:
                body = response.read()
                return response.status, json.loads(body) if body else None
        except HTTPError as error:
            body = error.read()
            return error.code, json.loads(body) if body else None

    def public_diagnostics(self, app, session_id):
        history_status, history_reply = self.native_call(app, {
            "id": "diagnostic-history", "op": "session.history", "sessionID": session_id,
        })
        history = history_reply.get("result", {}) if isinstance(history_reply, dict) else {}
        last = history.get("lastExecution", {}) if isinstance(history, dict) else {}
        messages = history.get("messages", []) if isinstance(history, dict) else []
        active_status, active_reply = self.native_call(app, {
            "id": "diagnostic-active", "op": "session.execution.active",
        })
        active = active_reply.get("result", []) if isinstance(active_reply, dict) else []
        return {
            "historyHttpStatus": history_status,
            "lastExecution": {key: last[key] for key in ("status", "reason", "code") if key in last},
            "messageCount": len(messages) if isinstance(messages, list) else None,
            "messageTypes": sorted({message.get("role") for message in messages
                                     if isinstance(message, dict) and message.get("role")}),
            "activeHttpStatus": active_status,
            "activeCount": len(active) if isinstance(active, list) else None,
            "activeContainsSession": session_id in active if isinstance(active, list) else None,
        }

    def resume_while_releasing(self, app, session_id):
        failures = []

        def resume():
            try:
                self.native_resume(app, session_id)
            except BaseException as error:
                failures.append(error)

        thread = threading.Thread(target=resume)
        thread.start()
        request = self.provider.next_request()
        request["gate"].set()
        thread.join(timeout=10)
        self.assertFalse(thread.is_alive(), "explicit resume did not return after provider response release")
        self.assertEqual(failures, [])
        return request

    def write_receipt(self, row):
        receipt = os.environ.get("OPENCODE_M3_DELIVERY_CRASH_RECEIPT")
        if not receipt:
            return
        path = Path(receipt)
        existing = json.loads(path.read_text()) if path.exists() else {"cases": []}
        existing.setdefault("cases", []).append(row)
        path.write_text(json.dumps(existing))

    def await_success(self, watch, session_id):
        events = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded" and
            event.get("data", {}).get("sessionID") == session_id,
            timeout=20,
        )
        self.assertTrue(any(event.get("type") == "session.execution.succeeded" and
                             event.get("data", {}).get("sessionID") == session_id for event in events))

    def await_managed_provider_request(self, app, session_id):
        try:
            return self.provider.next_request()
        except queue.Empty:
            self.fail(json.dumps({"providerError": "expected model request was not observed",
                                  "diagnostics": self.public_diagnostics(app, session_id)}))

    def content_text(self, message):
        return "".join(part.get("text", "") for part in message.get("content", []))

    def await_terminal_public(self, app, session_id):
        deadline = time.monotonic() + 10
        messages = []
        active = {session_id: True}
        while time.monotonic() < deadline:
            message_status, message_reply = app.call(
                "GET", f"/api/session/{session_id}/message?limit=100&order=asc")
            if message_status != 200 or not isinstance(message_reply, dict) or "data" not in message_reply:
                diagnostics = self.public_diagnostics(app, session_id)
                self.fail(json.dumps({"v2MessageHttpStatus": message_status,
                                      "v2MessageError": self.public_error(message_reply),
                                      "diagnostics": diagnostics}))
            messages = message_reply["data"]
            active_status, active_reply = app.call("GET", "/api/session/active")
            if active_status != 200 or not isinstance(active_reply, dict) or "data" not in active_reply:
                diagnostics = self.public_diagnostics(app, session_id)
                self.fail(json.dumps({"v2ActiveHttpStatus": active_status,
                                      "v2ActiveError": self.public_error(active_reply),
                                      "diagnostics": diagnostics}))
            active = active_reply["data"]
            if any(message.get("type") == "assistant" and self.content_text(message) == "delivery recovered"
                   for message in messages) and session_id not in active:
                return messages
            time.sleep(0.05)
        self.fail(json.dumps({"v2Error": "persisted assistant completion and idle state were not both observable",
                              "diagnostics": self.public_diagnostics(app, session_id)}))

    def public_error(self, response):
        if not isinstance(response, dict):
            return None
        error = response.get("error")
        if not isinstance(error, dict):
            return {key: response[key] for key in ("code", "reason") if key in response}
        return {key: error[key] for key in ("code", "reason") if key in error}

    def original_users(self, messages, item_id, text):
        return [message for message in messages
                if message.get("type") == "user" and message.get("id") == item_id and message.get("text") == text]

    def assert_restart_notice(self, messages, user_id):
        notices = [message for message in messages
                   if message.get("type") == "synthetic" and
                   message.get("metadata", {}).get("notice") == "restart"]
        self.assertEqual(len(notices), 1)
        notice = notices[0]
        self.assertEqual(notice["description"], "Continuing after restart")
        self.assertEqual(notice["text"], "The server restarted while you were working. Continue from where you left off without repeating completed work.")
        self.assertIsInstance(notice.get("id"), str)
        self.assertNotEqual(notice["id"], "")
        assistant_ids = {message.get("id") for message in messages if message.get("type") == "assistant"}
        self.assertNotIn(notice["id"], assistant_ids | {user_id})
        created = notice.get("time", {}).get("created")
        self.assertIsInstance(created, (int, float))
        self.assertNotIsInstance(created, bool)
        return notice

    def test_r01_admit_only_survives_sigkill_and_explicit_resume(self):
        root = self.root / "pending-profile"
        app = self.start_default(root)
        session_id = app.create()["id"]
        item_id = "pending-original"
        text = "durable prompt before explicit resume"
        metadata = {"source": "delivery-crash", "revision": 1}
        status, accepted = self.submit(app, session_id, item_id, text, metadata, resume=False)
        admitted_at = time.time()
        self.assertEqual(status, 200)
        record = accepted["data"]
        self.assertEqual(record["id"], item_id)
        self.assertEqual(record["sessionID"], session_id)
        self.assertEqual(record["type"], "user")
        self.assertEqual(record["payload"]["text"], text)
        self.assertEqual(record["payload"]["metadata"], metadata)
        admission_created = record["time"]["created"]
        inbox = self.public_data(app, f"/api/session/{session_id}/inbox")
        messages = self.public_data(app, f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual([item["id"] for item in inbox], [item_id])
        self.assertFalse(any(message.get("type") == "user" and message.get("id") == item_id for message in messages))
        self.provider.assert_silent(self)

        owner_pid = app.process.pid
        self.assertEqual(self.provider.request_count, 0)
        app.kill_owner()
        owner_exit_status = app.process.returncode
        reopened = self.start_default(root)
        inbox = self.public_data(reopened, f"/api/session/{session_id}/inbox")
        messages = self.public_data(reopened, f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual([item["id"] for item in inbox], [item_id])
        self.assertEqual(inbox[0]["payload"]["text"], text)
        self.assertEqual(inbox[0]["payload"]["metadata"], metadata)
        self.assertEqual(inbox[0]["time"]["created"], admission_created)
        self.assertFalse(any(message.get("type") == "user" and message.get("id") == item_id for message in messages))
        watch = reopened.watch()
        self.watches.append(watch)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        self.resume_while_releasing(reopened, session_id)
        self.await_success(watch, session_id)
        final_messages = self.public_data(reopened, f"/api/session/{session_id}/message?limit=100&order=asc")
        final_inbox = self.public_data(reopened, f"/api/session/{session_id}/inbox")
        user = self.original_users(final_messages, item_id, text)
        self.assertEqual(len(user), 1)
        self.assertEqual(user[0]["metadata"], metadata)
        user_created_at = user[0]["time"]["created"]
        visible_user_at = time.time()
        self.assertEqual(final_inbox, [])
        self.assertEqual(len(self.provider.requests.queue), 0)
        reopened.stop()
        terminal_reopen = self.start_default(root)
        terminal_messages = self.public_data(terminal_reopen, f"/api/session/{session_id}/message?limit=100&order=asc")
        terminal_user = self.original_users(terminal_messages, item_id, text)
        self.assertEqual(len(terminal_user), 1)
        self.assertEqual(terminal_user[0]["time"]["created"], user_created_at)
        self.assertEqual(terminal_user[0]["metadata"], metadata)
        self.assertEqual(self.public_data(terminal_reopen, f"/api/session/{session_id}/inbox"), [])
        self.provider.assert_silent(self, timeout=0.5)
        self.write_receipt({"requirement": "CD-R01", "modeNumber": 1, "mode": "admit-only",
                            "ownerPID": owner_pid, "ownerExitStatus": owner_exit_status,
                            "providerRequestCountAtCut": 0,
                            "providerRequestCount": self.provider.request_count,
                            "admissionTime": admitted_at, "visibleUserTime": visible_user_at,
                            "admissionCreated": admission_created, "userCreated": user_created_at})

    def test_r02_r03_r04_managed_restart_delivers_original_once_and_stays_terminal(self):
        root = self.root / "managed-profile"
        app = self.start_managed(root)
        session_id = app.create()["id"]
        item_id = "managed-original"
        text = "continue this accepted prompt"
        metadata = {"source": "delivery-crash", "revision": 2}
        watch = app.watch()
        self.watches.append(watch)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)

        status, accepted = self.submit(app, session_id, item_id, text, metadata, resume=True)
        admitted_at = time.time()
        self.assertEqual(status, 200)
        record = accepted["data"]
        admission_created = record["time"]["created"]
        self.assertEqual((record["id"], record["sessionID"], record["type"]), (item_id, session_id, "user"))
        self.assertEqual(record["payload"]["text"], text)
        self.assertEqual(record["payload"]["metadata"], metadata)
        original_request = self.await_managed_provider_request(app, session_id)
        self.assertEqual(original_request["payload"]["messages"][-1]["content"], text)
        messages_before = self.public_data(app, f"/api/session/{session_id}/message?limit=100&order=asc")
        inbox_before = self.public_data(app, f"/api/session/{session_id}/inbox")
        delivered_before = self.original_users(messages_before, item_id, text)
        self.assertEqual(len(delivered_before), 1)
        user_created_at = delivered_before[0]["time"]["created"]
        self.assertEqual(inbox_before, [])
        events_before = watch.collect(lambda _event: False, timeout=0.3)
        terminal_types = {"session.execution.succeeded", "session.execution.failed", "session.execution.interrupted"}
        self.assertFalse(any(event.get("type") in terminal_types for event in events_before))
        self.assertFalse(original_request["gate"].is_set())
        self.assertEqual(original_request["response_bytes"], 0)
        with self.provider.lock:
            self.assertFalse(any(gate.is_set() for gate in self.provider.gates))
        owner_pid = app.process.pid
        app.kill_owner()
        owner_exit_status = app.process.returncode

        recovered = self.start_managed(root)
        recovered_watch = recovered.watch()
        self.watches.append(recovered_watch)
        recovered_watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        recovery_request = self.await_managed_provider_request(recovered, session_id)
        self.assertEqual(recovery_request["response_bytes"], 0)
        recovery_request["gate"].set()
        final_messages = self.await_terminal_public(recovered, session_id)
        users = self.original_users(final_messages, item_id, text)
        recovered_notice = self.assert_restart_notice(final_messages, item_id)
        visible_user_at = time.time()
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["metadata"], metadata)
        self.assertEqual(users[0]["time"]["created"], user_created_at)
        self.assertEqual(sum(message.get("type") == "user" and message.get("text") == text
                             for message in final_messages), 1)
        self.assertTrue(any(message.get("type") == "assistant" and self.content_text(message) == "delivery recovered"
                            for message in final_messages))
        self.assertNotIn(session_id, self.public_data(recovered, "/api/session/active"))
        self.assertEqual(self.public_data(recovered, f"/api/session/{session_id}/inbox"), [])

        recovered.stop()
        request_count_before_terminal_reopen = self.provider.request_count
        self.assertEqual(request_count_before_terminal_reopen, 2)
        terminal = self.start_managed(root)
        terminal_messages = self.await_terminal_public(terminal, session_id)
        terminal_notice = self.assert_restart_notice(terminal_messages, item_id)
        self.assertEqual(terminal_notice, recovered_notice)
        self.assertEqual(len(self.original_users(terminal_messages, item_id, text)), 1)
        self.assertEqual(self.original_users(terminal_messages, item_id, text)[0]["time"]["created"], user_created_at)
        terminal_users = self.original_users(terminal_messages, item_id, text)
        self.assertEqual(terminal_users[0]["metadata"], metadata)
        self.assertNotIn(session_id, self.public_data(terminal, "/api/session/active"))
        self.assertEqual(self.public_data(terminal, f"/api/session/{session_id}/inbox"), [])
        self.assertTrue(any(message.get("type") == "assistant" and self.content_text(message) == "delivery recovered"
                            for message in terminal_messages))
        self.provider.assert_silent(self, timeout=0.5)
        self.assertEqual(self.provider.request_count, request_count_before_terminal_reopen)
        self.write_receipt({"requirement": "CD-R02", "modeNumber": 2, "mode": "managed",
                            "ownerPID": owner_pid, "ownerExitStatus": owner_exit_status,
                            "providerRequestCountAtCut": 1,
                            "providerRequestCount": self.provider.request_count,
                            "admissionTime": admitted_at, "visibleUserTime": visible_user_at,
                            "admissionCreated": admission_created, "userCreated": user_created_at})


if __name__ == "__main__":
    unittest.main()
