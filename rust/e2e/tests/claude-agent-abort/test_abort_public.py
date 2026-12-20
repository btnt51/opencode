"""Public JSONL checks for Claude Agent stream cancellation."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from test_m1b_bridge import Bridge


HERE = Path(__file__).resolve().parent
RUST_DIR = HERE.parents[2]
PROMPT = [{"role": "user", "content": [{"type": "text", "text": "Write a very long numbered list of 500 different animal names. Start immediately."}]}]
CONTINUE = PROMPT + [{"role": "assistant", "content": [{"type": "text", "text": "1"}]}, {"role": "user", "content": [{"type": "text", "text": "Continue"}]}]


class ClaudeAgentAbortTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="opencode-claude-abort-")
        self.profile = Path(self.tmp.name)
        self.program = self.profile / "claude-abort-replay.py"
        (self.profile / "fixtures").mkdir()
        shutil.copyfile(HERE / "fixtures" / "text-cancel.jsonl", self.profile / "fixtures" / "text-cancel.jsonl")
        shutil.copyfile(HERE / "claude-abort-replay.py", self.program)
        self.program.chmod(0o755)
        self.bridge = None

    def tearDown(self):
        if self.bridge:
            try:
                self.bridge.close(timeout=7)
            except Exception:
                self.bridge.terminate()
        self.tmp.cleanup()

    def launch(self):
        home = self.profile / "home"
        xdg = self.profile / "xdg"
        root = self.profile / "project"
        for directory in (home, xdg, root):
            directory.mkdir(exist_ok=True)
        child_env = {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg / "config"),
            "XDG_DATA_HOME": str(xdg / "data"),
            "XDG_CACHE_HOME": str(xdg / "cache"),
            "TMPDIR": str(self.profile / "tmp"),
            "ANTHROPIC_API_KEY": "",
            "CLAUDE_CODE_OAUTH_TOKEN": "",
            "OPENCODE_CLAUDE_PATH": str(self.program),
            "ABORT_AUDIT": str(self.profile / "audit.json"),
            "ABORT_RELEASE": str(self.profile / "release-result"),
            "ABORT_WAITING": str(self.profile / "result-waiting"),
        }
        Path(child_env["TMPDIR"]).mkdir()
        self.bridge = Bridge(str(root), mode="effect", child_env=child_env)
        self.bridge.send({"id": 2, "op": "model.create", "provider": "claude-agent", "modelID": "haiku", "settings": {}})
        created = self.bridge.receive(lambda row: row.get("id") == 2, timeout=70)
        self.assertTrue(created.get("ok"))
        return created["result"]["handle"]

    def start(self, handle, prompt, request_id):
        self.bridge.send({"id": request_id, "op": "stream.start", "handle": handle, "prompt": prompt, "maxTokens": 512, "timeoutMs": 45000})
        reply = self.bridge.receive(lambda row: row.get("id") == request_id, timeout=70)
        self.assertTrue(reply.get("ok"))
        return reply["result"]["stream"]

    def event(self, stream, kind, timeout=5):
        return self.bridge.receive(lambda row: row.get("stream") == stream and row.get("event", {}).get("type") == kind, timeout=timeout)

    def cancel(self, stream, request_id):
        self.bridge.send({"id": request_id, "op": "stream.cancel", "stream": stream})

    def finish_stream(self, stream):
        self.event(stream, "end", timeout=5)
        with self.bridge.records_lock:
            seen = [row for row in self.bridge.records_seen if row.get("stream") == stream]
        self.assertEqual([row["seq"] for row in seen], list(range(len(seen))))
        return [row["event"] for row in seen]

    def close_and_records(self):
        bridge = self.bridge
        bridge.close(timeout=7)
        self.assertEqual(bridge.process.returncode, 0)
        self.bridge = None
        self.assertEqual(len((self.profile / "launches.jsonl").read_text().splitlines()), 1)
        with bridge.records_lock:
            records = list(bridge.records_seen)
        close = next(row for row in records if row.get("id") == 9000)
        self.assertTrue(close.get("ok"))
        self.assertIsNone(close.get("result"))
        return records

    def assert_no_post_end(self, rows, stream):
        stream_rows = [(index, row) for index, row in enumerate(rows) if row.get("stream") == stream]
        end_indexes = [index for index, row in stream_rows if row.get("event", {}).get("type") == "end"]
        self.assertEqual(len(end_indexes), 1)
        self.assertFalse(any(index > end_indexes[0] for index, _ in stream_rows))
        self.assertEqual([row["seq"] for _, row in stream_rows], list(range(len(stream_rows))))

    def cancel_and_resume(self, partial):
        handle = self.launch()
        stream = self.start(handle, PROMPT, 3)
        first = self.event(stream, "text-delta", timeout=45)
        self.assertEqual(first["event"].get("delta"), "1")
        started = time.monotonic()
        self.cancel(stream, 4)
        deadline = time.monotonic() + 5
        while not (self.profile / "result-waiting").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.profile / "result-waiting").exists())
        with self.assertRaises(AssertionError):
            self.bridge.receive(lambda row: row.get("id") == 4, timeout=0.15)
        (self.profile / "release-result").touch()
        cancelled = self.finish_stream(stream)
        reply = self.bridge.receive(lambda row: row.get("id") == 4, timeout=5)
        self.assertEqual(cancelled[-1], {"type": "end", "status": "cancelled"})
        self.assertTrue(reply.get("ok"))
        self.assertIsNone(reply.get("result"))
        self.assertLessEqual(time.monotonic() - started, 5)

        second_prompt = CONTINUE if partial else PROMPT + [{"role": "user", "content": [{"type": "text", "text": "Continue"}]}]
        next_stream = self.start(handle, second_prompt, 5)
        events = self.finish_stream(next_stream)
        self.assertEqual([event.get("delta") for event in events if event.get("type") == "text-delta"], ["COPPER-OTT", "ER"])
        finish = next(event for event in events if event.get("type") == "finish")
        self.assertEqual(finish.get("finishReason", {}).get("unified"), "stop")
        self.assertEqual(events[-1], {"type": "end", "status": "completed"})

        records = self.close_and_records()
        self.assert_no_post_end(records, stream)
        end_index = next(index for index, row in enumerate(records) if row.get("stream") == stream and row.get("event", {}).get("type") == "end")
        cancel_index = next(index for index, row in enumerate(records) if row.get("id") == 4)
        self.assertLess(end_index, cancel_index)
        self.assert_no_post_end(records, next_stream)
        audit = json.loads((self.profile / "audit.json").read_text())
        users = [row for row in audit if row.get("type") == "user"]
        self.assertEqual(len(users), 2)
        self.assertEqual("".join(piece.get("text", "") for piece in users[1]["content"] if piece.get("type") == "text"), "Continue")
        self.assertEqual(sum(row.get("type") == "interrupt" for row in audit), 1)
        self.assertEqual(sum(row.get("stream") == stream and row.get("event", {}).get("type") == "end" for row in records), 1)

    def test_cancel_with_partial_assistant_and_resume(self):
        self.cancel_and_resume(partial=True)

    def test_cancel_without_partial_assistant_and_resume(self):
        self.cancel_and_resume(partial=False)

    def test_invalid_and_repeated_cancels_do_not_affect_active_stream(self):
        handle = self.launch()
        stream = self.start(handle, PROMPT, 3)
        self.event(stream, "text-delta", timeout=45)
        for request_id, unknown in ((40, "missing-stream"),):
            self.cancel(unknown, request_id)
            self.assertEqual(self.bridge.receive(lambda row: row.get("id") == request_id), {"id": request_id, "ok": False, "error": {"code": "INVALID_HANDLE", "message": "Unknown stream"}})
        self.cancel(stream, 4)
        deadline = time.monotonic() + 5
        while not (self.profile / "result-waiting").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.profile / "result-waiting").exists())
        self.cancel("missing-stream", 5)
        self.assertEqual(self.bridge.receive(lambda row: row.get("id") == 5), {"id": 5, "ok": False, "error": {"code": "INVALID_HANDLE", "message": "Unknown stream"}})
        (self.profile / "release-result").touch()
        events = self.finish_stream(stream)
        ack = self.bridge.receive(lambda row: row.get("id") == 4, timeout=5)
        self.assertTrue(ack.get("ok"))
        self.assertEqual(events[-1], {"type": "end", "status": "cancelled"})
        self.cancel(stream, 6)
        self.assertEqual(self.bridge.receive(lambda row: row.get("id") == 6), {"id": 6, "ok": False, "error": {"code": "INVALID_HANDLE", "message": "Unknown stream"}})

        completed = self.start(handle, PROMPT + [{"role": "user", "content": [{"type": "text", "text": "Continue"}]}], 7)
        complete_events = self.finish_stream(completed)
        self.assertEqual(complete_events[-1], {"type": "end", "status": "completed"})
        self.cancel(completed, 8)
        self.assertEqual(self.bridge.receive(lambda row: row.get("id") == 8), {"id": 8, "ok": False, "error": {"code": "INVALID_HANDLE", "message": "Unknown stream"}})
        records = self.close_and_records()
        self.assert_no_post_end(records, stream)
        end_index = next(index for index, row in enumerate(records) if row.get("stream") == stream and row.get("event", {}).get("type") == "end")
        cancel_index = next(index for index, row in enumerate(records) if row.get("id") == 4)
        self.assertLess(end_index, cancel_index)
        self.assert_no_post_end(records, completed)
        audit = json.loads((self.profile / "audit.json").read_text())
        self.assertEqual(sum(row.get("type") == "interrupt" for row in audit), 1)
        self.assertEqual(sum(row.get("type") == "shutdown-interrupt" for row in audit), 1)


if __name__ == "__main__":
    unittest.main()
