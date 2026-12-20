"""Public black-box coverage for Claude Agent provider failures."""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path


E2E = Path(__file__).resolve().parents[2]
RUST = E2E.parent
FIXTURES = Path(__file__).with_name("fixtures")
AUTH_SECRET = "PUBLIC_AUTH_SECRET_9D17"
DIAGNOSTIC_SECRET = "PUBLIC_ERROR_SECRET_6B24"
PROMPT = "PUBLIC_BILLING_FAILURE"


class ClaudeAgentErrorTests(unittest.TestCase):
    def test_billing_error_is_sanitized_and_closes_cleanly(self):
        with tempfile.TemporaryDirectory(prefix="claude-errors-") as temporary:
            profile = Path(temporary)
            root = profile / "root"
            home = profile / "home"
            xdg = profile / "xdg"
            tempdir = profile / "tmp"
            for path in (root, home, xdg, tempdir):
                path.mkdir()
            executable = Path(os.environ["OPENCODE_RUST_BIN"]).resolve()
            bun = Path(os.environ["OPENCODE_BUN"]).resolve()
            host = Path(os.environ["OPENCODE_BRIDGE_HOST"]).resolve()
            child = profile / "claude-replay.py"
            recording = profile / "recording.jsonl"
            shutil.copyfile(Path(__file__).with_name("claude_replay_error.py"), child)
            child.chmod(0o755)
            failure = [json.loads(line) for line in (FIXTURES / "billing-error.jsonl").read_text().splitlines()]
            rows = failure
            for row in rows:
                message = row.get("message", {})
                if message.get("type") == "assistant":
                    message["message"]["content"].append({"type": "text", "text": DIAGNOSTIC_SECRET})
                if message.get("type") == "result":
                    message["result"] += f" {DIAGNOSTIC_SECRET}"
            recording.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
            shutil.copyfile(FIXTURES / "startup.jsonl", profile / "startup.jsonl")

            env = os.environ.copy()
            env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(xdg / "config"), "XDG_CACHE_HOME": str(xdg / "cache"), "XDG_DATA_HOME": str(xdg / "data"), "XDG_STATE_HOME": str(xdg / "state"), "TMPDIR": str(tempdir), "OPENCODE_CLAUDE_PATH": str(child)})
            process = subprocess.Popen(
                [str(executable), "bridge", "--bun", str(bun), "--host", str(host)],
                cwd=RUST,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            stdout = bytearray()
            stderr = bytearray()
            records: queue.Queue[dict] = queue.Queue()
            stdout_done = threading.Event()
            stderr_done = threading.Event()

            def read_stdout():
                while True:
                    data = process.stdout.readline()
                    if not data:
                        break
                    stdout.extend(data)
                    try:
                        records.put(json.loads(data))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        records.put({"_invalid": True})
                stdout_done.set()

            def read_stderr():
                while True:
                    data = process.stderr.readline()
                    if not data:
                        break
                    stderr.extend(data)
                stderr_done.set()

            out_thread = threading.Thread(target=read_stdout, daemon=True)
            err_thread = threading.Thread(target=read_stderr, daemon=True)
            out_thread.start()
            err_thread.start()
            seen = []

            def receive(predicate, timeout=50):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    try:
                        row = records.get(timeout=max(0.01, deadline - time.monotonic()))
                    except queue.Empty:
                        break
                    seen.append(row)
                    if predicate(row):
                        return row
                self.fail("expected public bridge record was not received")

            def send(row):
                process.stdin.write(json.dumps(row, separators=(",", ":")).encode() + b"\n")
                process.stdin.flush()

            try:
                send({"id": 1, "op": "open", "mode": "effect", "directory": str(root), "plugins": []})
                self.assertTrue(receive(lambda row: row.get("id") == 1).get("ok"))
                send({"id": 2, "op": "model.create", "provider": "claude-agent", "modelID": "haiku", "settings": {"authToken": AUTH_SECRET}})
                created = receive(lambda row: row.get("id") == 2)
                self.assertTrue(created.get("ok"))
                handle = created["result"]["handle"]
                send({"id": 3, "op": "stream.start", "handle": handle, "prompt": PROMPT, "maxTokens": 512, "timeoutMs": 45000})
                started = receive(lambda row: row.get("id") == 3, timeout=45)
                self.assertTrue(started.get("ok"))
                stream = started["result"]["stream"]
                events = []
                stream_rows = []
                while not events or events[-1].get("type") != "end":
                    row = receive(lambda item: item.get("stream") == stream, timeout=45)
                    stream_rows.append(row)
                    events.append(row["event"])
                self.assertEqual([event.get("type") for event in events], ["stream-start", "end"])
                self.assertEqual(events[-1], {"type": "end", "status": "failed", "error": {"code": "STREAM_FAILED", "message": "Stream failed"}})
                self.assertEqual(sum(event.get("type") == "end" for event in events), 1)
                self.assertFalse(any(event.get("type") == "finish" for event in events))
                self.assertFalse(any(event.get("error", {}).get("code") == "TIMEOUT" for event in events))
                self.assertEqual([row["seq"] for row in stream_rows], list(range(len(stream_rows))))
                self.assertEqual(sum(row.get("id") == 3 for row in seen), 1)

                close_started = time.monotonic()
                send({"id": 4, "op": "close"})
                closed = receive(lambda row: row.get("id") == 4, timeout=5)
                self.assertTrue(closed.get("ok"))
                self.assertIsNone(closed.get("result"))
                process.stdin.close()
                process.wait(timeout=max(0.01, 5 - (time.monotonic() - close_started)))
                self.assertLessEqual(time.monotonic() - close_started, 5)
                out_thread.join(timeout=5)
                err_thread.join(timeout=5)
                self.assertEqual(process.returncode, 0)
                self.assertTrue(stdout_done.is_set())
                self.assertTrue(stderr_done.is_set())

                all_output = bytes(stdout + stderr)
                for forbidden in (AUTH_SECRET.encode(), DIAGNOSTIC_SECRET.encode(), b"authToken", b"Traceback", b"extra usage", b"API Error: 400"):
                    self.assertFalse(forbidden in all_output)
                records = [json.loads(line) for line in stdout.splitlines()]
                full_stream = [row for row in records if row.get("stream") == stream]
                self.assertEqual(full_stream[-1], stream_rows[-1])
                self.assertEqual(sum(row.get("event", {}).get("type") == "end" for row in full_stream), 1)
                self.assertEqual(full_stream[-1]["event"].get("type"), "end")
                self.assertLess(records.index(started), records.index(full_stream[0]))
                self.assertEqual([row["seq"] for row in full_stream], list(range(len(full_stream))))
                journal = [json.loads(line) for line in (profile / "process.jsonl").read_text().splitlines()]
                self.assertEqual(sum(row.get("stage") == "started" for row in journal), 1)
                self.assertEqual(sum(row.get("stage") == "user_segment" for row in journal), 1)
                self.assertEqual(sum(row.get("stage") == "result" for row in journal), 1)
                self.assertTrue(any(row.get("stage") == "idle" for row in journal))
                assistant_record = next(row for row in journal if row.get("stage") == "output" and row.get("type") == "assistant")
                result_record = next(row for row in journal if row.get("stage") == "result")
                self.assertTrue(assistant_record.get("is_api_error_message"))
                self.assertEqual(assistant_record.get("api_error_status"), 400)
                self.assertTrue(result_record.get("is_error"))
                self.assertEqual(result_record.get("api_error_status"), 400)
                self.assertEqual(result_record.get("subtype"), "success")
                self.assertTrue(any(row.get("stage") == "interrupt_received" for row in journal))
                self.assertTrue(any(row.get("stage") == "interrupt_receipt" for row in journal))
                self.assertTrue(any(row.get("stage") == "eof" for row in journal))
                interrupt = next(row for row in journal if row.get("stage") == "interrupt_received")
                receipt = next(row for row in journal if row.get("stage") == "interrupt_receipt")
                self.assertEqual(interrupt.get("request_id"), receipt.get("request_id"))
                result_index = next(index for index, row in enumerate(journal) if row.get("stage") == "result")
                idle_index = next(index for index, row in enumerate(journal) if row.get("stage") == "idle")
                receipt_index = next(index for index, row in enumerate(journal) if row.get("stage") == "interrupt_receipt")
                self.assertLess(result_index, idle_index)
                self.assertLess(idle_index, receipt_index)
                inputs = [row for row in journal if row.get("stage") == "input"]
                self.assertEqual(sum(row.get("type") == "user" for row in inputs), 1)
                assistant = next(row["message"] for row in failure if row.get("message", {}).get("type") == "assistant")
                result = next(row["message"] for row in failure if row.get("message", {}).get("type") == "result")
                self.assertTrue(assistant.get("is_api_error_message"))
                self.assertEqual(assistant.get("api_error_status"), 400)
                self.assertTrue(result.get("is_error"))
                self.assertEqual(result.get("subtype"), "success")
                self.assertEqual(result.get("api_error_status"), 400)
                self.assertIn("extra usage", result.get("result", ""))
                self.assertIn("API Error: 400", result.get("result", ""))
                self.assertIn(DIAGNOSTIC_SECRET, result.get("result", ""))
                self.assertIn(DIAGNOSTIC_SECRET, "".join(part.get("text", "") for part in assistant["message"].get("content", [])))
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=3)
                out_thread.join(timeout=1)
                err_thread.join(timeout=1)
                for pipe in (process.stdin, process.stdout, process.stderr):
                    if pipe is not None and not pipe.closed:
                        pipe.close()


if __name__ == "__main__":
    unittest.main()
