import base64
import json
import os
import queue
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from test_m3d_recovery import Provider


class Server:
    def __init__(self, directory, provider):
        self.directory = Path(directory).resolve()
        self.provider = provider
        self.token = "retry_fixture_" + uuid.uuid4().hex
        self.base = None
        self.process = None
        self.stdout = queue.Queue()

    def start(self):
        env = os.environ.copy()
        env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        self.process = subprocess.Popen(
            [
                os.environ["OPENCODE_RUST_BIN"], "serve",
                "--db", str(self.directory / "state.sqlite"),
                "--directory", str(self.directory),
                "--base-url", self.provider.url,
                "--model", "fixture-chat",
                "--bun", os.environ["OPENCODE_BUN"],
                "--host", os.environ["OPENCODE_BRIDGE_HOST"],
                "--port", "0",
                "--tool-policy", "none",
                "--max-steps", "1",
                "--step-accounting", "logical",
                "--restart-recovery", "off",
                "--tui-compat", "on",
            ],
            cwd=self.directory,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )

        def read_ready():
            line = self.process.stdout.readline()
            self.stdout.put(line)

        threading.Thread(target=read_ready, daemon=True).start()
        line = self.stdout.get(timeout=30)
        ready = json.loads(line)
        if ready.get("event") != "ready":
            raise AssertionError("server did not announce readiness")
        self.base = ready["url"].rstrip("/")

    def close(self):
        if self.process is None:
            return
        if self.process.poll() is None:
            try:
                self.native({"id": "close", "op": "close"})
            except Exception:
                pass
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
        self.close_stdout()

    def close_stdout(self):
        if self.process is not None and self.process.poll() is not None and self.process.stdout is not None:
            self.process.stdout.close()

    def request(self, method, path, body=None, native=False):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json"}
        if native:
            headers["Authorization"] = "Bearer " + self.token
        else:
            credentials = base64.b64encode(("opencode:" + self.token).encode()).decode()
            headers["Authorization"] = "Basic " + credentials
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def native(self, body):
        status, response = self.request("POST", "/experimental/m2/command", body, native=True)
        if status != 200 or response.get("ok") is not True:
            raise AssertionError("native command did not succeed")
        return response["result"]

    def close_owner(self):
        try:
            self.native({"id": "close-owner", "op": "close"})
            self.process.wait(timeout=10)
        finally:
            self.close_stdout()


class PostTextContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-post-text-context-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name).resolve()
        (self.directory / "project").mkdir()
        self.provider = Provider([])
        self.addCleanup(self.provider.close)
        self.provider.start()
        self.server = Server(self.directory / "project", self.provider)
        self.addCleanup(self.server.close)
        self.server.start()
        self.sessions = []
        self.sequence = 0

    def tearDown(self):
        pass

    def create_session(self):
        self.sequence += 1
        session_id = "post-text-" + str(self.sequence) + "-" + uuid.uuid4().hex[:8]
        status, response = self.server.request(
            "POST", "/api/session", {"id": session_id, "location": {"directory": str(self.directory / "project")}}
        )
        self.assertEqual(status, 200)
        self.sessions.append(session_id)
        return session_id

    def prompt(self, session_id, prompt_id, text):
        status, _ = self.server.request(
            "POST", f"/api/session/{session_id}/prompt", {"id": prompt_id, "text": text}
        )
        self.assertEqual(status, 200)

    def reply_success(self, request, answer):
        self.provider.replies.put((
            200,
            {"content-type": "text/event-stream"},
            (f'data: {{"choices":[{{"index":0,"delta":{{"content":"{answer}"}},"finish_reason":"stop"}}]}}\n\ndata: [DONE]\n\n').encode(),
        ))

    def reply_text_eof(self, content):
        self.provider.replies.put((
            200,
            {"content-type": "text/event-stream"},
            (f'data: {{"choices":[{{"index":0,"delta":{{"content":"{content}"}},"finish_reason":null}}]}}\n\n').encode(),
        ))

    def command(self, op, session_id, **kwargs):
        return self.server.native({"id": uuid.uuid4().hex, "op": op, "sessionID": session_id, **kwargs})

    def await_idle(self, session_id):
        self.command("session.awaitIdle", session_id)

    def history(self, session_id):
        return self.command("session.history", session_id)

    def events(self):
        headers = {
            "Authorization": "Bearer " + self.server.token,
            "Accept": "text/event-stream",
        }
        request = urllib.request.Request(self.server.base + "/experimental/m2/events", headers=headers)
        response = urllib.request.urlopen(request, timeout=15)
        self.addCleanup(response.close)
        connected = response.readline()
        self.assertEqual(connected.strip(), b"event: connected")
        protocol = response.readline()
        self.assertIn(b'm2b/2', protocol)
        return response

    def messages(self, session_id):
        status, response = self.server.request(
            "GET", f"/api/session/{session_id}/message?limit=100&order=asc"
        )
        self.assertEqual(status, 200)
        return response["data"]

    def wait_request(self):
        return self.provider.wait_request(timeout=10)

    def retry_count(self, response, session_id, item_id, expected):
        found = 0
        period_id = None
        completed = False
        settled = False
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                line = response.readline()
            except (TimeoutError, socket.timeout):
                break
            if not line:
                break
            if not line.startswith(b"data: "):
                continue
            event = json.loads(line[6:])
            if event.get("event") == "retry.scheduled" and event.get("sessionID") == session_id and event.get("itemID") == item_id:
                found += 1
            if event.get("event") == "execution.completed" and event.get("sessionID") == session_id and event.get("itemID") == item_id:
                period_id = event.get("periodID")
                completed = True
            if completed and event.get("event") == "execution.period.settled" and event.get("sessionID") == session_id and event.get("periodID") == period_id:
                settled = True
                break
        self.assertEqual(found, expected)
        self.assertIsNotNone(period_id)
        self.assertTrue(completed)
        self.assertTrue(settled)
        response.close()

    def test_incomplete_text_retries_original_prompt(self):
        session_id = self.create_session()
        self.prompt(session_id, "seed", "Seed question alpha")
        seed = self.wait_request()
        self.reply_success(seed, "Seed answer alpha")
        self.await_idle(session_id)

        events = self.events()
        self.prompt(session_id, "target", "Target question alpha")
        first = self.wait_request()
        self.assert_target_request(first, "Seed question alpha", "Seed answer alpha", "Target question alpha")
        self.reply_text_eof("Partial")
        retry = self.wait_request()
        self.assertEqual(retry["messages"], first["messages"])
        self.assert_target_request(retry, "Seed question alpha", "Seed answer alpha", "Target question alpha")
        self.reply_success(retry, "Target answer alpha")
        self.await_idle(session_id)
        self.retry_count(events, session_id, "target", 1)
        self.assertEqual(len(self.provider.requests), 3)

        history = self.history(session_id)
        messages = self.messages(session_id)
        failed_id, success_id = self.assert_history(messages, "Target question alpha", "Target answer alpha", "Partial")
        self.assertNotEqual(failed_id, success_id)
        self.assertNotEqual(success_id, self.seed_assistant_id(messages, "Seed answer alpha"))
        self.assert_native_transcript(history, "Partial", "Target answer alpha")
        self.assert_attempt_counts(history, steps=1, physical_attempts=2)

        request_count = len(self.provider.requests)
        self.server.close_owner()
        self.server = Server(self.directory / "project", self.provider)
        self.addCleanup(self.server.close)
        self.server.start()
        reopened = self.messages(session_id)
        self.assertEqual(reopened, messages)
        self.assertEqual(self.history(session_id), history)
        self.assertEqual(len(self.provider.requests), request_count)

    def test_503_then_incomplete_text_keeps_one_step(self):
        session_id = self.create_session()
        self.prompt(session_id, "seed-2", "Seed question beta")
        seed = self.wait_request()
        self.reply_success(seed, "Seed answer beta")
        self.await_idle(session_id)

        events = self.events()
        self.prompt(session_id, "target-2", "Target question beta")
        first = self.wait_request()
        self.assert_target_request(first, "Seed question beta", "Seed answer beta", "Target question beta")
        self.provider.replies.put((503, {"content-type": "application/json"}, b'{"error":"temporary"}'))
        second = self.wait_request()
        self.assertEqual(second["messages"], first["messages"])
        self.assert_target_request(second, "Seed question beta", "Seed answer beta", "Target question beta")
        self.reply_text_eof("Partial")
        third = self.wait_request()
        self.assertEqual(third["messages"], first["messages"])
        self.assert_target_request(third, "Seed question beta", "Seed answer beta", "Target question beta")
        self.reply_success(third, "Target answer beta")
        self.await_idle(session_id)
        self.retry_count(events, session_id, "target-2", 2)
        self.assertEqual(len(self.provider.requests), 4)

        history = self.history(session_id)
        messages = self.messages(session_id)
        failed_id, success_id = self.assert_history(messages, "Target question beta", "Target answer beta", "Partial")
        self.assertNotEqual(failed_id, success_id)
        self.assertNotEqual(success_id, self.seed_assistant_id(messages, "Seed answer beta"))
        self.assert_native_transcript(history, "Partial", "Target answer beta")
        self.assert_attempt_counts(history, steps=1, physical_attempts=3)

        request_count = len(self.provider.requests)
        self.server.close_owner()
        self.server = Server(self.directory / "project", self.provider)
        self.addCleanup(self.server.close)
        self.server.start()
        self.assertEqual(self.messages(session_id), messages)
        self.assertEqual(self.history(session_id), history)
        self.assertEqual(len(self.provider.requests), request_count)

    def assert_target_request(self, request, seed_user, seed_answer, target_user):
        messages = request["messages"]
        self.assertTrue(any(seed_user in json.dumps(message) for message in messages))
        self.assertTrue(any(seed_answer in json.dumps(message) for message in messages))
        users = [message for message in messages if message.get("role") == "user"]
        self.assertEqual(sum(target_user in json.dumps(message.get("content")) for message in users), 1)
        self.assertLess(
            next(index for index, message in enumerate(messages) if seed_user in json.dumps(message)),
            next(index for index, message in enumerate(messages) if seed_answer in json.dumps(message)),
        )
        self.assertLess(
            next(index for index, message in enumerate(messages) if seed_answer in json.dumps(message)),
            next(index for index, message in enumerate(messages) if message.get("role") == "user" and target_user in json.dumps(message.get("content"))),
        )

    def assert_history(self, messages, user_text, success_text, failed_text):
        user = [m for m in messages if m.get("type") == "user" and m.get("text") == user_text]
        assistants = [m for m in messages if m.get("type") == "assistant"]
        self.assertEqual(len(user), 1)
        failed = [m for m in assistants if failed_text in json.dumps(m.get("content", [])) and m.get("finish") == "error"]
        successful = [m for m in assistants if success_text in json.dumps(m.get("content", [])) and m.get("finish") == "stop"]
        self.assertEqual(len(failed), 1)
        self.assertEqual(len(successful), 1)
        self.assertEqual(failed[0].get("error", {}).get("type"), "provider.invalid-output")
        self.assertNotIn("usage", failed[0])
        self.assertNotIn("usageMs", failed[0])
        self.assertFalse(any(m.get("type") == "synthetic" for m in messages))
        return failed[0]["id"], successful[0]["id"]

    def seed_assistant_id(self, messages, answer):
        return next(
            message["id"] for message in messages
            if message.get("type") == "assistant" and answer in json.dumps(message.get("content", []))
        )

    def assert_attempt_counts(self, history, steps, physical_attempts):
        execution = history["lastExecution"]
        self.assertEqual(execution["steps"], steps)
        self.assertEqual(execution["physicalAttempts"], physical_attempts)

    def assert_native_transcript(self, history, failed_text, terminal_text):
        messages = history["messages"]
        failed = [m for m in messages if m.get("role") == "assistant" and failed_text in json.dumps(m.get("content")) and m.get("finish") == "error"]
        terminal = [
            m for m in messages
            if m.get("role") == "assistant"
            and terminal_text in json.dumps(m.get("content"))
            and m.get("finish") != "error"
            and "error" not in m
        ]
        self.assertEqual(len(failed), 1)
        self.assertEqual(len(terminal), 1)
        self.assertEqual(failed[0].get("error", {}).get("code"), "PROVIDER_PROTOCOL")
        self.assertNotIn("usage", failed[0])
        self.assertNotEqual(failed[0].get("id"), terminal[0].get("id"))


if __name__ == "__main__":
    unittest.main()
