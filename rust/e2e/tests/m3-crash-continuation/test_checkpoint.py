"""Public HTTP checks for retry-stream crash continuation."""

import base64
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

E2E = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(E2E))

from test_m3d_recovery import BIN, BUN, BRIDGE, TOKEN, private_env


SESSION_TEXT = "Hold the retry response while I restart the server."
ITEM_ID = "crash-continuation-item"
PARTIAL_TEXT = "M3_CRASH_PARTIAL_DELTA"
FINAL_TEXT = "M3_CRASH_RECOVERED_TEXT"
RESTART_NOTICE = "The server restarted while you were working. Continue from where you left off without repeating completed work."


def v2_call(base, method, path, body=None):
    headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode()}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(base + path, data=None if body is None else json.dumps(body).encode(),
                      headers=headers, method=method)
    try:
        with urlopen(request, timeout=8) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
    except HTTPError as error:
        raw = error.read()
        return error.code, json.loads(raw) if raw else None


class V2EventWatch:
    def __init__(self, base):
        self.items = queue.Queue()
        self.response = None
        request = Request(base + "/api/event", headers={
            "Authorization": "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode(),
            "Accept": "text/event-stream",
        })

        def read():
            try:
                with urlopen(request, timeout=30) as response:
                    self.response = response
                    for line in response:
                        if line.startswith(b"data:"):
                            try:
                                self.items.put(json.loads(line[5:].strip()))
                            except ValueError:
                                pass
            except Exception as error:
                self.items.put(error)

        self.thread = threading.Thread(target=read, daemon=True)
        self.thread.start()

    def wait(self, predicate, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                value = self.items.get(timeout=max(0.05, deadline - time.monotonic()))
            except queue.Empty:
                break
            if isinstance(value, Exception):
                raise AssertionError("public V2 event stream ended before the expected event")
            if predicate(value):
                return value
        raise AssertionError("timed out waiting for a public V2 event")

    def close(self):
        if self.response is not None:
            self.response.close()
        self.thread.join(timeout=2)


class ControlledProvider:
    def __init__(self):
        self.requests = []
        self.arrived = queue.Queue()
        self.retry_gate = threading.Event()
        self.recovery_gate = threading.Event()
        self.server = None
        self.thread = None

    def start(self):
        owner = self

        class Server(ThreadingHTTPServer):
            daemon_threads = True

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                owner.requests.append(payload)
                ordinal = len(owner.requests)
                owner.arrived.put((ordinal, payload))
                if ordinal == 1:
                    body = b'{"error":{"message":"retry"}}'
                    self.send_response(503)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Retry-After-Ms", "20")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                    return
                if ordinal == 2:
                    body = ('data: {"choices":[{"index":0,"delta":{"content":"' + PARTIAL_TEXT
                            + '"},"finish_reason":null}]}\n\n').encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                    owner.retry_gate.wait(60)
                    return
                if ordinal == 3:
                    if not owner.recovery_gate.wait(60):
                        return
                    body = ('data: {"choices":[{"index":0,"delta":{"content":"' + FINAL_TEXT
                            + '"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n').encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                    return
                self.send_error(500)

        self.server = Server(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        return self

    def wait_request(self, ordinal, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                number, payload = self.arrived.get(timeout=max(0.05, deadline - time.monotonic()))
            except queue.Empty:
                break
            if number == ordinal:
                return payload
        raise AssertionError(f"timed out waiting for public provider request {ordinal}")

    def close(self):
        self.retry_gate.set()
        self.recovery_gate.set()
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=2)


def text_content(message):
    return "".join(part.get("text", "") for part in message.get("content", [])
                   if isinstance(part, dict))


def descendants(pid):
    result = []
    pending = [pid]
    while pending:
        parent = pending.pop()
        observed = subprocess.run(["ps", "-o", "pid=", "--ppid", str(parent)],
                                  capture_output=True, text=True, timeout=3)
        if observed.returncode not in (0, 1):
            raise AssertionError("could not observe owned server child processes")
        children = [int(child) for child in observed.stdout.split()]
        result.extend(children)
        pending.extend(children)
    return result


def wait_descendants_stopped(pids, timeout=5):
    if not pids:
        return
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        observed = subprocess.run(["ps", "-o", "pid=,stat=", "-p", ",".join(map(str, pids))],
                                  capture_output=True, text=True, timeout=3)
        if observed.returncode == 1:
            return
        if observed.returncode != 0:
            raise AssertionError("could not observe exited owned server children")
        if all(line.split()[-1].startswith("Z") for line in observed.stdout.splitlines()):
            return
        time.sleep(0.02)
    raise AssertionError("owned server children did not exit after SIGKILL")


class ProfileServer:
    def __init__(self, root, project, provider, recovery):
        self.root = Path(root)
        self.profile = self.root / "profile"
        self.profile.mkdir(parents=True, exist_ok=True)
        self.db = self.profile / "state.sqlite"
        self.project = Path(project)
        self.temp = tempfile.TemporaryDirectory(prefix="m3-crash-continuation-home-")
        self.env = private_env(self.temp.name, OPENCODE_RUST_HTTP_TOKEN=TOKEN)
        command = [BIN, "serve", "--db", str(self.db), "--directory", str(self.project),
                   "--base-url", provider.url, "--model", "m3-crash-continuation",
                   "--allow-provider-env", "OPENROUTER_API_KEY", "--bun", BUN,
                   "--host", BRIDGE, "--port", "0", "--step-accounting", "logical",
                   "--restart-recovery", recovery, "--recovery-max-attempts", "1",
                   "--max-steps", "3", "--tool-policy", "none",
                   "--tui-compat", "on"]
        self.env["OPENROUTER_API_KEY"] = TOKEN
        self.proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      text=True, env=self.env, start_new_session=True)
        try:
            readable, _, _ = __import__("select").select([self.proc.stdout], [], [], 70)
            if not readable:
                raise TimeoutError("HTTP service readiness exceeded the public startup bound")
            ready = json.loads(self.proc.stdout.readline())
            self.base = ready["url"]
            if ready.get("protocol") != "m2b/2":
                raise AssertionError("HTTP readiness must advertise m2b/2")
            self.events = queue.Queue()
            self.seen = []
            self.claimed = set()
            self.reader = threading.Thread(target=self._read_events, daemon=True)
            self.reader.start()
            self.wait_event("connected", None)
        except BaseException:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=10)
            self.temp.cleanup()
            raise

    def _read_events(self):
        request = Request(self.base + "/experimental/m2/events", headers={"Authorization": f"Bearer {TOKEN}"})
        try:
            with urlopen(request, timeout=30) as response:
                event = None
                data = []
                for raw in response:
                    line = raw.decode("utf-8").rstrip("\r\n")
                    if not line:
                        if event is not None and data:
                            self.events.put((event, json.loads("\n".join(data))))
                        event, data = None, []
                    elif line.startswith("event: "):
                        event = line[7:]
                    elif line.startswith("data: "):
                        data.append(line[6:])
        except Exception as error:
            self.events.put(error)

    def wait_event(self, name, session, timeout=15):
        predicate = lambda event, payload: event == name and (session is None or payload.get("sessionID") == session)
        for index, (event, payload) in enumerate(self.seen):
            if index not in self.claimed and predicate(event, payload):
                self.claimed.add(index)
                return payload
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                value = self.events.get(timeout=max(0.05, deadline - time.monotonic()))
            except queue.Empty:
                break
            if isinstance(value, Exception):
                raise AssertionError("public native event stream ended unexpectedly")
            event, payload = value
            self.seen.append((event, payload))
            if predicate(event, payload):
                self.claimed.add(len(self.seen) - 1)
                return payload
        raise AssertionError(f"timed out waiting for public native event {name}")

    def command(self, operation, **fields):
        payload = json.dumps({"id": operation, "op": operation, **fields}).encode()
        request = Request(self.base + "/experimental/m2/command", payload,
                          {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
        with urlopen(request, timeout=25) as response:
            result = json.loads(response.read())
        if not result.get("ok"):
            raise AssertionError(f"public command {operation} failed")
        return result.get("result")

    def kill(self):
        if self.proc.poll() is None:
            os.kill(self.proc.pid, signal.SIGKILL)
            self.proc.wait(timeout=10)
        if hasattr(self, "reader"):
            self.reader.join(timeout=2)
        if self.proc.stdout and not self.proc.stdout.closed:
            self.proc.stdout.close()
        self.temp.cleanup()

    def close(self):
        try:
            if self.proc.poll() is None:
                try:
                    self.command("close")
                except Exception:
                    self.proc.terminate()
                try:
                    self.proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=10)
        finally:
            if hasattr(self, "reader"):
                self.reader.join(timeout=2)
            if self.proc.stdout and not self.proc.stdout.closed:
                self.proc.stdout.close()
            self.temp.cleanup()


class CrashContinuationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (BIN and BUN and BRIDGE):
            raise RuntimeError("coordinator must supply OPENCODE_RUST_BIN, OPENCODE_BUN and OPENCODE_BRIDGE_HOST")

    def test_crash_inside_second_provider_stream(self):
        provider = ControlledProvider().start()
        temporary = tempfile.TemporaryDirectory(prefix="m3-crash-continuation-")
        root = Path(temporary.name)
        project = root / "project"
        project.mkdir()
        original_root = root / "original"
        original = cold = cold_managed = recovered = terminal = None
        watch = recovery_watch = None
        try:
            original = ProfileServer(original_root, project, provider, recovery="managed")
            status, created = v2_call(original.base, "POST", "/api/session", {
                "location": {"directory": str(project)},
            })
            self.assertEqual(status, 200)
            session = created["data"]["id"]
            watch = V2EventWatch(original.base)
            watch.wait(lambda event: event.get("type") == "server.connected", timeout=10)
            status, prompted = v2_call(original.base, "POST", f"/api/session/{session}/prompt", {
                "id": ITEM_ID, "text": SESSION_TEXT,
            })
            self.assertEqual(status, 200)
            provider.wait_request(1, timeout=10)
            first_attempt = original.wait_event("attempt.started", session)
            self.assertEqual(1, first_attempt.get("attempt"))
            self.assertEqual(1, first_attempt.get("physicalAttempt"))
            second_attempt = original.wait_event(
                "attempt.started", session, timeout=20,
            )
            self.assertEqual(2, second_attempt.get("attempt"))
            self.assertEqual(2, second_attempt.get("physicalAttempt"))
            provider.wait_request(2, timeout=10)

            delta = watch.wait(lambda event: event.get("type") == "session.text.delta"
                               and event.get("data", {}).get("delta") == PARTIAL_TEXT, timeout=10)
            assistant_id = delta["data"]["assistantMessageID"]
            initial_messages = None
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                status, page = v2_call(original.base, "GET",
                                       f"/api/session/{session}/message?limit=100&order=asc")
                self.assertEqual(status, 200)
                initial_messages = page["data"]
                if any(item.get("id") == assistant_id for item in initial_messages):
                    break
                time.sleep(0.02)
            unfinished = next(item for item in initial_messages if item.get("id") == assistant_id)
            self.assertEqual(1, sum(item.get("id") == assistant_id for item in initial_messages))
            self.assertEqual("assistant", unfinished.get("type"))
            self.assertEqual("", text_content(unfinished))
            self.assertIsInstance(unfinished.get("time", {}).get("created"), (int, float))
            self.assertTrue(__import__("math").isfinite(unfinished["time"]["created"]))
            self.assertIsInstance(unfinished.get("time", {}).get("firstToken"), (int, float))
            self.assertTrue(__import__("math").isfinite(unfinished["time"]["firstToken"]))
            self.assertNotEqual("stop", unfinished.get("finish"))
            self.assertFalse(unfinished.get("usage"))
            self.assertFalse(provider.retry_gate.is_set())

            child_pids = descendants(original.proc.pid)
            original.kill()
            self.assertEqual(-signal.SIGKILL, original.proc.returncode)
            wait_descendants_stopped(child_pids)
            original = None
            provider.retry_gate.set()

            cold_root = root / "cold-copy"
            managed_root = root / "managed-copy"
            shutil.copytree(original_root, cold_root)
            shutil.copytree(original_root, managed_root)

            cold = ProfileServer(cold_root, project, provider, recovery="off")
            cold_history = cold.command("session.history", sessionID=session)
            self.assertEqual(("interrupted", "restart"),
                             (cold_history["lastExecution"]["status"], cold_history["lastExecution"]["reason"]))
            self.assertEqual(1, cold_history["lastExecution"]["steps"])
            self.assertEqual(2, cold_history["lastExecution"]["physicalAttempts"])
            cold.close()
            cold = None
            cold_managed = ProfileServer(cold_root, project, provider, recovery="managed")
            self.assertEqual(2, len(provider.requests))
            inert_history = cold_managed.command("session.history", sessionID=session)
            self.assertEqual(("interrupted", "restart"),
                             (inert_history["lastExecution"]["status"], inert_history["lastExecution"]["reason"]))
            cold_managed.close()
            cold_managed = None
            self.assertEqual(2, len(provider.requests))

            recovered = ProfileServer(managed_root, project, provider, recovery="managed")
            provider.wait_request(3, timeout=15)
            running = recovered.command("session.history", sessionID=session)
            self.assertEqual((1, 3, "running"),
                             (running["lastExecution"]["steps"], running["lastExecution"]["physicalAttempts"],
                              running["lastExecution"]["status"]))
            after_kill = v2_call(recovered.base, "GET",
                                 f"/api/session/{session}/message?limit=100&order=asc")[1]["data"]
            self.assertEqual(1, sum(item.get("id") == assistant_id for item in after_kill))
            recovered_unfinished = next(item for item in after_kill if item.get("id") == assistant_id)
            self.assertEqual("", text_content(recovered_unfinished))
            self.assertEqual(unfinished["time"]["created"], recovered_unfinished["time"]["created"])
            self.assertEqual(unfinished["time"]["firstToken"], recovered_unfinished["time"]["firstToken"])
            self.assertNotEqual("stop", recovered_unfinished.get("finish"))
            self.assertFalse(recovered_unfinished.get("usage"))
            recovery_watch = V2EventWatch(recovered.base)
            recovery_watch.wait(lambda event: event.get("type") == "server.connected", timeout=10)
            provider.recovery_gate.set()
            recovered.wait_event("execution.completed", session, timeout=20)
            result = recovered.command("session.history", sessionID=session)
            self.assertEqual(1, result["lastExecution"]["steps"])
            self.assertEqual(3, result["lastExecution"]["physicalAttempts"])
            self.assertEqual("completed", result["lastExecution"]["status"])
            messages = result["messages"]
            users = [message for message in messages if message.get("role") == "user"]
            self.assertEqual(1, len(users))
            self.assertEqual(SESSION_TEXT, users[0].get("content"))
            native_restart_notices = [message for message in messages
                                      if message.get("role") == "system"
                                      and message.get("content") == RESTART_NOTICE]
            self.assertEqual(1, len(native_restart_notices))
            self.assertFalse(any(PARTIAL_TEXT in json.dumps(message) for message in messages))
            self.assertFalse(any(message.get("usage") for message in messages
                                 if message.get("role") == "assistant"))

            provider_messages = provider.requests[2].get("messages", [])
            after_system = provider_messages
            while after_system and after_system[0].get("role") == "system":
                after_system = after_system[1:]
            self.assertEqual([
                {"role": "user", "content": SESSION_TEXT},
                {"role": "user", "content": RESTART_NOTICE},
            ], after_system)

            final_v2 = v2_call(recovered.base, "GET",
                               f"/api/session/{session}/message?limit=100&order=asc")[1]["data"]
            self.assertEqual(1, sum(item.get("id") == assistant_id for item in final_v2))
            v2_unfinished = next(item for item in final_v2 if item.get("id") == assistant_id)
            final_assistants = [item for item in final_v2 if item.get("type") == "assistant"
                                and item.get("id") != assistant_id]
            self.assertEqual("", text_content(v2_unfinished))
            self.assertEqual(unfinished["time"]["created"], v2_unfinished["time"]["created"])
            self.assertEqual(unfinished["time"]["firstToken"], v2_unfinished["time"]["firstToken"])
            self.assertEqual(1, len(final_assistants))
            self.assertNotEqual(assistant_id, final_assistants[0]["id"])
            self.assertEqual(FINAL_TEXT, text_content(final_assistants[0]))
            self.assertEqual("stop", final_assistants[0].get("finish"))
            self.assertFalse(v2_unfinished.get("usage"))
            v2_restart_notices = [item for item in final_v2
                                  if item.get("type") == "synthetic" and item.get("text") == RESTART_NOTICE]
            self.assertEqual(1, len(v2_restart_notices))
            restart_notice_id = v2_restart_notices[0]["id"]

            recovered.close()
            recovered = None
            terminal = ProfileServer(managed_root, project, provider, recovery="managed")
            terminal_messages = v2_call(terminal.base, "GET",
                                        f"/api/session/{session}/message?limit=100&order=asc")[1]["data"]
            self.assertEqual(1, sum(item.get("id") == assistant_id for item in terminal_messages))
            terminal_unfinished = next(item for item in terminal_messages if item.get("id") == assistant_id)
            self.assertEqual("", text_content(terminal_unfinished))
            self.assertEqual(unfinished["time"]["created"], terminal_unfinished["time"]["created"])
            self.assertEqual(unfinished["time"]["firstToken"], terminal_unfinished["time"]["firstToken"])
            terminal_restart_notices = [item for item in terminal_messages
                                        if item.get("type") == "synthetic" and item.get("text") == RESTART_NOTICE]
            self.assertEqual(1, len(terminal_restart_notices))
            self.assertEqual(restart_notice_id, terminal_restart_notices[0]["id"])
            self.assertEqual(3, len(provider.requests))
        finally:
            provider.retry_gate.set()
            provider.recovery_gate.set()
            if watch:
                watch.close()
            if recovery_watch:
                recovery_watch.close()
            for server in (terminal, recovered, cold_managed, cold, original):
                if server:
                    server.close()
            provider.close()
            temporary.cleanup()


if __name__ == "__main__":
    unittest.main()
