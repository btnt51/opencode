"""Public crash recovery checks for durable M3 admission."""

import json
import os
import queue
import resource
import select
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path


E2E = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(E2E))

from test_m2a_agent import BIN, BUN, HOST, Provider


def now():
    return time.time_ns()


class NativeAgent:
    def __init__(self, root, provider, default_sigxfsz=False):
        self.root = Path(root)
        self.db = self.root / "state.sqlite"
        self.directory = self.root / "project"
        self.directory.mkdir(exist_ok=True)
        self.lines = queue.Queue()
        self.proc = subprocess.Popen(
            [
                str(BIN), "agent", "--db", str(self.db), "--directory", str(self.directory),
                "--base-url", provider.url, "--model", "fixture", "--bun", str(BUN),
                "--host", str(HOST),
            ],
            cwd=E2E.parents[1],
            env={
                **os.environ,
                "OPENCODE_RUST_HTTP_TOKEN": "m3_synthetic_token_0123456789",
                "OPENCODE_TEST_HOME": str(self.root / "home"),
                "XDG_CONFIG_HOME": str(self.root / "config"),
                "XDG_DATA_HOME": str(self.root / "data"),
                "XDG_STATE_HOME": str(self.root / "state"),
            },
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
            preexec_fn=(lambda: signal.signal(signal.SIGXFSZ, signal.SIG_DFL)) if default_sigxfsz else None,
        )
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()

    def _read_stdout(self):
        for line in self.proc.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def read(self, timeout=10):
        try:
            line = self.lines.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError("Timed out waiting for public JSONL response")
        if line is None:
            raise EOFError("Agent closed public JSONL output")
        return json.loads(line)

    def send(self, value, timeout=10):
        payload = memoryview((json.dumps(value, ensure_ascii=False) + "\n").encode())
        descriptor = self.proc.stdin.fileno()
        os.set_blocking(descriptor, False)
        deadline = time.monotonic() + timeout
        while payload:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError("Timed out writing public JSONL request")
            _, writable, _ = select.select([], [descriptor], [], remaining)
            if not writable:
                raise AssertionError("Timed out writing public JSONL request")
            try:
                payload = payload[os.write(descriptor, payload):]
            except BlockingIOError:
                continue

    def request(self, value, timeout=10):
        self.send(value, timeout)
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError("Timed out waiting for correlated public JSONL response")
            row = self.read(remaining)
            if row.get("id") == value.get("id"):
                return row

    def ready(self):
        row = self.read(70)
        if row != {"event": "ready", "protocol": "m2a/2"}:
            raise AssertionError("Unexpected public readiness event")

    def close(self):
        if self.proc.poll() is None:
            try:
                self.request({"id": "test-cleanup", "op": "close"}, timeout=10)
                self.proc.wait(timeout=10)
            except (AssertionError, EOFError, OSError, subprocess.TimeoutExpired):
                if self.proc.poll() is None:
                    self.proc.terminate()
                    try:
                        self.proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        self.proc.kill()
                        self.proc.wait(timeout=3)
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            if stream and not stream.closed:
                stream.close()


class CrashRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="m3-admission-crash-")
        self.root = Path(self.temporary.name)
        self.provider = Provider()
        self.agents = []

    def tearDown(self):
        for agent in reversed(self.agents):
            agent.close()
        self.provider.close()
        self.temporary.cleanup()

    def agent(self, default_sigxfsz=False):
        result = NativeAgent(self.root, self.provider, default_sigxfsz=default_sigxfsz)
        self.agents.append(result)
        result.ready()
        return result

    def record(self, operation, **details):
        destination = os.environ.get("OPENCODE_M3_CRASH_RECEIPTS")
        if not destination:
            return
        path = Path(destination)
        self.assertEqual(path.resolve().parent, Path("/tmp").resolve(), "receipt log must be in /tmp")
        with path.open("a", encoding="utf-8") as output:
            output.write(json.dumps({"at": now(), "operation": operation, **details}, ensure_ascii=False) + "\n")

    def observer(self, db, session_id, item_id):
        command = os.environ["M3_ADMISSION_OBSERVER"]
        result = subprocess.run(
            [command, "receipt", str(db), session_id, item_id],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, "public admission receipt command failed")
        return json.loads(result.stdout)

    def cold_receipt(self, db, session_id, item_id):
        command = os.environ["OPENCODE_M3_CRASH_OBSERVER"]
        result = subprocess.run(
            [sys.executable, command, str(db), session_id, item_id],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, "public cold receipt command failed")
        receipt = json.loads(result.stdout)
        self.record("cold-receipt", db=str(db), sessionID=session_id, itemID=item_id, receipt=receipt)
        return receipt

    def create_session(self, agent, session_id):
        response = agent.request({"id": "create", "op": "session.create", "sessionID": session_id})
        self.assertTrue(response.get("ok"))
        self.assertEqual(response.get("result"), {"sessionID": session_id})

    def test_sigxfsz_rolls_back_unacknowledged_admission(self):
        session_id = "crash-fsize-session"
        sentinel_id = "crash-fsize-sentinel"
        item_id = "crash-fsize-cut"
        seed = self.agent()
        self.create_session(seed, session_id)
        accepted = seed.request({
            "id": "seed-sentinel", "op": "session.prompt", "sessionID": session_id,
            "itemID": sentinel_id, "text": "durable sentinel", "resume": False,
        })
        self.assertTrue(accepted.get("ok"))
        sentinel_receipt = self.observer(seed.db, session_id, sentinel_id)
        self.assertTrue(sentinel_receipt["committed"])
        self.assertEqual(sentinel_receipt["enqueueCount"], 1)
        self.record("seed-ack", pid=seed.proc.pid, ack=accepted, receipt=sentinel_receipt)
        seed.close()

        limited = self.agent(default_sigxfsz=True)
        self.assertEqual(limited.db, seed.db)
        limit = limited.db.stat().st_size
        _, hard_limit = resource.prlimit(limited.proc.pid, resource.RLIMIT_FSIZE)
        resource.prlimit(limited.proc.pid, resource.RLIMIT_FSIZE, (limit, hard_limit))
        self.record("fsize-armed", pid=limited.proc.pid, limit=limit, at=now())

        prompt = {
            "id": "fsize-admission", "op": "session.prompt", "sessionID": session_id,
            "itemID": item_id, "text": "x" * 65000, "resume": False,
        }
        prompt_at = now()
        limited.send(prompt, timeout=10)
        self.record("fsize-prompt-sent", pid=limited.proc.pid, itemID=item_id, at=prompt_at)
        output = []
        saw_eof = False
        eof_deadline = time.monotonic() + 10
        while time.monotonic() < eof_deadline:
            try:
                output.append(limited.read(max(0.01, eof_deadline - time.monotonic())))
            except EOFError:
                saw_eof = True
                break
        self.assertTrue(saw_eof, "native agent did not close JSONL output after SIGXFSZ cut")
        self.assertIsNotNone(limited.proc.poll(), "native agent did not exit after SIGXFSZ cut")
        self.assertEqual(limited.proc.returncode, -signal.SIGXFSZ)
        self.assertFalse(any(row.get("id") == prompt["id"] and row.get("ok") for row in output))
        self.record("fsize-death", pid=limited.proc.pid, returncode=limited.proc.returncode,
                    ack=[row for row in output if row.get("id") == prompt["id"]], at=now())

        cold = self.cold_receipt(limited.db, session_id, item_id)
        self.assertEqual(cold["integrity"], "ok")
        self.assertEqual(cold["itemCount"], 0)
        self.assertEqual(cold["enqueueCount"], 0)
        self.assertIsNone(cold["eventID"])
        self.assertIsNone(cold["seq"])
        self.assertIsNone(cold["text"])
        sentinel_after = self.cold_receipt(limited.db, session_id, sentinel_id)
        self.assertEqual(sentinel_after["integrity"], "ok")
        self.assertEqual(sentinel_after["itemCount"], 1)
        self.assertEqual(sentinel_after["enqueueCount"], sentinel_receipt["enqueueCount"])
        self.assertEqual(sentinel_after["eventID"], sentinel_receipt["eventID"])
        self.assertEqual(sentinel_after["seq"], sentinel_receipt["seq"])
        self.assertEqual(sentinel_after["text"], "durable sentinel")

        reopened = self.agent()
        history = reopened.request({"id": "history-after-fsize", "op": "session.history", "sessionID": session_id})
        self.assertTrue(history.get("ok"))
        self.assertEqual(history["result"]["inbox"], [{"itemID": sentinel_id, "text": "durable sentinel"}])
        self.assertEqual(self.provider.requests, [])

    def test_sigkill_after_admission_ack_preserves_one_pending_item(self):
        session_id = "crash-kill-session"
        item_id = "crash-kill-item"
        agent = self.agent()
        self.create_session(agent, session_id)
        prompt = {
            "id": "confirmed-admission", "op": "session.prompt", "sessionID": session_id,
            "itemID": item_id, "text": "confirmed durable text", "resume": False,
        }
        sent_at = now()
        accepted = agent.request(prompt)
        ack_at = now()
        self.assertTrue(accepted.get("ok"))
        self.assertEqual(accepted.get("result"), {"sessionID": session_id, "itemID": item_id})
        live = self.observer(agent.db, session_id, item_id)
        self.assertTrue(live["committed"])
        self.assertEqual(live["sessionID"], session_id)
        self.assertEqual(live["itemID"], item_id)
        self.assertEqual(live["enqueueCount"], 1)
        self.assertEqual(live["text"], prompt["text"])
        self.record("confirmed-admission", pid=agent.proc.pid, sentAt=sent_at, ackAt=ack_at,
                    ack=accepted, liveReceipt=live)

        owned_pid = agent.proc.pid
        self.assertIsNone(agent.proc.poll(), "test-owned native process exited before SIGKILL cut")
        kill_at = now()
        agent.proc.send_signal(signal.SIGKILL)
        self.record("sigkill-sent", pid=owned_pid, at=kill_at, signal=signal.SIGKILL)
        agent.proc.wait(timeout=10)
        self.assertEqual(agent.proc.returncode, -signal.SIGKILL)
        self.record("sigkill-observed", pid=owned_pid, returncode=agent.proc.returncode, at=now())

        cold = self.cold_receipt(agent.db, session_id, item_id)
        self.assertEqual(cold["integrity"], "ok")
        self.assertEqual(cold["itemCount"], 1)
        self.assertEqual(cold["enqueueCount"], 1)
        for key in ("eventID", "seq", "text"):
            self.assertEqual(cold[key], live[key])

        reopened = self.agent()
        history_response = reopened.request({"id": "history-after-kill", "op": "session.history", "sessionID": session_id})
        self.assertTrue(history_response.get("ok"))
        history = history_response["result"]
        self.assertEqual(history["inbox"], [{"itemID": item_id, "text": prompt["text"]}])
        self.assertFalse(any(message.get("role") == "user" and message.get("itemID") == item_id
                             for message in history["messages"]))
        self.assertEqual(self.provider.requests, [])

