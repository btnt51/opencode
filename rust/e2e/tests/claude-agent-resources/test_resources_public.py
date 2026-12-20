"""Public JSONL process lifecycle checks for Claude Agent model resources."""

from __future__ import annotations

import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from test_m1b_bridge import Bridge


HERE = Path(__file__).resolve().parent
STREAM = HERE.parent / "claude-agent-stream"
ABORT = HERE.parent / "claude-agent-abort"
PROMPT = [{"role": "user", "content": [{"type": "text", "text": "Remember the marker COPPER-OTTER. Reply only with that marker."}]}]
NEXT_USER = [{"role": "user", "content": [{"type": "text", "text": "What was the marker? Reply only with it."}]}]
HISTORY = PROMPT + [{"role": "assistant", "content": [{"type": "text", "text": "COPPER-OTTER"}]}] + NEXT_USER
ANIMAL_PROMPT = [{"role": "user", "content": [{"type": "text", "text": "Write a very long numbered list of 500 different animal names. Start immediately."}]}]


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def process_info(pid):
    stat = Path(f"/proc/{pid}/stat").read_text().split()
    return {"pid": pid, "ppid": int(stat[3]), "state": stat[2], "started_ticks": int(stat[21])}


class ClaudeAgentResourcesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="opencode-claude-resources-")
        self.profile = Path(self.tmp.name)
        self.bridge = None
        self.observations = []

    def tearDown(self):
        if self.bridge:
            try:
                self.bridge.close(timeout=7)
            except Exception:
                self.bridge.terminate()
        self.tmp.cleanup()
        print("process-observations=" + json.dumps(self.observations, separators=(",", ":")))

    def launch(self, recording):
        root = self.profile / "project"
        home = self.profile / "home"
        xdg = self.profile / "xdg"
        tmp = self.profile / "tmp"
        for directory in (root, home, xdg / "config", xdg / "data", xdg / "cache", tmp):
            directory.mkdir(parents=True, exist_ok=True)
        fixture_dir = STREAM if recording == "text" else ABORT
        fixture_name = "text.jsonl" if recording == "text" else "text-cancel.jsonl"
        shutil.copyfile(fixture_dir / "fixtures" / fixture_name, self.profile / "recording.jsonl")
        program = self.profile / "resources-replay.py"
        shutil.copyfile(HERE / "resources-replay.py", program)
        program.chmod(0o755)
        (self.profile / "resource-gate").touch()
        self.bridge = Bridge(str(root), mode="effect", child_env={
            "HOME": str(home), "XDG_CONFIG_HOME": str(xdg / "config"), "XDG_DATA_HOME": str(xdg / "data"),
            "XDG_CACHE_HOME": str(xdg / "cache"), "TMPDIR": str(tmp), "ANTHROPIC_API_KEY": "",
            "CLAUDE_CODE_OAUTH_TOKEN": "", "OPENCODE_CLAUDE_PATH": str(program),
        })

    def create(self, request_id=2):
        self.bridge.send({"id": request_id, "op": "model.create", "provider": "claude-agent", "modelID": "haiku", "settings": {}})
        reply = self.bridge.receive(lambda item: item.get("id") == request_id, timeout=70)
        self.assertTrue(reply.get("ok"))
        return reply["result"]["handle"]

    def start(self, handle, prompt, request_id):
        self.bridge.send({"id": request_id, "op": "stream.start", "handle": handle, "prompt": prompt, "maxTokens": 512, "timeoutMs": 45000})
        reply = self.bridge.receive(lambda item: item.get("id") == request_id, timeout=70)
        self.assertTrue(reply.get("ok"))
        return reply["result"]["stream"]

    def finish_stream(self, stream):
        while True:
            row = self.bridge.receive(lambda item: item.get("stream") == stream, timeout=55)
            if row.get("event", {}).get("type") == "end":
                break
        with self.bridge.records_lock:
            full = [item for item in self.bridge.records_seen if item.get("stream") == stream]
        self.assertEqual([item["seq"] for item in full], list(range(len(full))))
        self.assertEqual(sum(item.get("event", {}).get("type") == "end" for item in full), 1)
        self.assertEqual(full[-1].get("event", {}).get("type"), "end")
        return [item["event"] for item in full]

    def child_identity(self, index=-1):
        journal = self.profile / "process.jsonl"
        deadline = time.monotonic() + 5
        while not journal.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        started = [row for row in rows(journal) if row.get("stage") == "started"]
        info = process_info(int(started[index]["pid"]))
        return (info["pid"], info["started_ticks"]), info["ppid"]

    def observe(self, stage, identity, outcome="present"):
        pid, started_ticks = identity
        info = process_info(pid) if outcome == "present" else {"pid": pid, "started_ticks": started_ticks}
        info.update({"stage": stage, "outcome": outcome, "time": time.monotonic()})
        self.observations.append(info)
        return info

    def wait_gone(self, identity, stage, timeout=5):
        pid, started_ticks = identity
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                current = process_info(pid)
                if current["started_ticks"] != started_ticks:
                    self.observe(stage, identity, "pid-reused")
                    return
            except FileNotFoundError:
                self.observe(stage, identity, "gone")
                return
            time.sleep(0.02)
        self.fail("known process identity remained present after the cleanup deadline")

    def assert_full_streams(self, records, streams):
        for stream in streams:
            indexed = [(i, row) for i, row in enumerate(records) if row.get("stream") == stream]
            self.assertTrue(indexed)
            self.assertEqual([row["seq"] for _, row in indexed], list(range(len(indexed))))
            end_indexes = [i for i, (_, row) in enumerate(indexed) if row.get("event", {}).get("type") == "end"]
            self.assertEqual(len(end_indexes), 1)
            self.assertEqual(end_indexes[0], len(indexed) - 1)

    def close_bridge(self):
        bridge = self.bridge
        bridge.send({"id": 9000, "op": "close"})
        reply = bridge.receive(lambda item: item.get("id") == 9000, timeout=8)
        self.assert_public_ok(reply, "close")
        self.assertIsNone(reply.get("result"))
        bridge.process.wait(timeout=8)
        if bridge.process.returncode != 0:
            self.print_public_failure("close-exit", {"exit": bridge.process.returncode})
        self.assertEqual(bridge.process.returncode, 0)
        bridge.close_pipes()
        self.bridge = None
        return list(bridge.records_seen)

    def print_public_failure(self, operation, details):
        journal_path = self.profile / "process.jsonl"
        sequence = []
        if journal_path.exists():
            sequence = [{key: row.get(key) for key in ("stage", "type", "subtype")} for row in rows(journal_path)]
        print("public-failure=" + json.dumps({"operation": operation, **details, "sequence": sequence}, separators=(",", ":")))

    def assert_public_ok(self, reply, operation):
        if not reply.get("ok"):
            self.print_public_failure(operation, {"error_code": reply.get("error", {}).get("code")})
        self.assertTrue(reply.get("ok"))

    def test_create_reuse_busy_release_and_new_process(self):
        self.launch("text")
        handle = self.create()
        self.assertFalse((self.profile / "process.jsonl").exists())
        first = self.start(handle, PROMPT, 3)
        delta = self.bridge.receive(lambda item: item.get("stream") == first and item.get("event", {}).get("type") == "text-delta", timeout=45)
        self.assertEqual(delta["event"].get("delta"), "COPPER-OTT")
        first_identity, _ = self.child_identity()
        self.observe("first-stream-active", first_identity)
        deadline = time.monotonic() + 5
        while not (self.profile / "resource-waiting").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.profile / "resource-waiting").exists())
        self.bridge.send({"id": 9, "op": "model.release", "handle": handle})
        busy = self.bridge.receive(lambda item: item.get("id") == 9)
        self.assertFalse(busy.get("ok"))
        self.assertEqual(busy.get("error", {}).get("code"), "RESOURCE_BUSY")
        (self.profile / "resource-release").touch()
        first_events = self.finish_stream(first)
        second = self.start(handle, HISTORY, 4)
        second_events = self.finish_stream(second)
        for events in (first_events, second_events):
            self.assertEqual("".join(event.get("delta", "") for event in events if event.get("type") == "text-delta"), "COPPER-OTTER")
            self.assertEqual(next(event for event in events if event.get("type") == "finish").get("finishReason", {}).get("unified"), "stop")
            self.assertEqual(events[-1], {"type": "end", "status": "completed"})
        self.assertEqual(self.child_identity()[0], first_identity)
        journal = rows(self.profile / "process.jsonl")
        actual_users = [row["content"] for row in journal if row.get("stage") == "user_segment"]
        self.assertEqual(actual_users, [PROMPT[0]["content"], NEXT_USER[0]["content"]])
        release_started = time.monotonic()
        self.bridge.send({"id": 5, "op": "model.release", "handle": handle})
        released = self.bridge.receive(lambda item: item.get("id") == 5)
        self.assert_public_ok(released, "model.release")
        self.assertIsNone(released.get("result"))
        self.wait_gone(first_identity, "released-process")
        self.assertLessEqual(time.monotonic() - release_started, 5)
        started_count = sum(row.get("stage") == "started" for row in rows(self.profile / "process.jsonl"))
        with self.bridge.records_lock:
            prior_streams = [row.get("stream") for row in self.bridge.records_seen if row.get("stream") is not None]
        self.bridge.send({"id": 11, "op": "stream.start", "handle": handle, "prompt": PROMPT, "maxTokens": 512, "timeoutMs": 45000})
        invalid_handle = self.bridge.receive(lambda item: item.get("id") == 11)
        self.assertFalse(invalid_handle.get("ok"))
        self.assertEqual(invalid_handle.get("error", {}).get("code"), "INVALID_HANDLE")
        self.bridge.send({"id": 12, "op": "stream.start", "handle": handle, "prompt": 42, "maxTokens": 512, "timeoutMs": 45000})
        invalid_prompt = self.bridge.receive(lambda item: item.get("id") == 12)
        self.assertFalse(invalid_prompt.get("ok"))
        self.assertEqual(invalid_prompt.get("error", {}).get("code"), "INVALID_REQUEST")
        self.assertEqual(sum(row.get("stage") == "started" for row in rows(self.profile / "process.jsonl")), started_count)
        with self.bridge.records_lock:
            after_streams = [row.get("stream") for row in self.bridge.records_seen if row.get("stream") is not None]
        self.assertEqual(after_streams, prior_streams)
        next_handle = self.create(7)
        third = self.start(next_handle, PROMPT, 8)
        third_events = self.finish_stream(third)
        self.assertEqual("".join(event.get("delta", "") for event in third_events if event.get("type") == "text-delta"), "COPPER-OTTER")
        self.assertEqual(next(event for event in third_events if event.get("type") == "finish").get("finishReason", {}).get("unified"), "stop")
        self.assertEqual(third_events[-1], {"type": "end", "status": "completed"})
        third_identity, _ = self.child_identity()
        self.assertNotEqual(third_identity, first_identity)
        self.observe("replacement-active", third_identity)
        self.bridge.send({"id": 10, "op": "model.release", "handle": next_handle})
        next_released = self.bridge.receive(lambda item: item.get("id") == 10)
        self.assert_public_ok(next_released, "replacement-release")
        self.assertIsNone(next_released.get("result"))
        self.wait_gone(third_identity, "replacement-gone")
        records = self.close_bridge()
        self.assert_full_streams(records, [first, second, third])

    def cancel_case(self, eof):
        self.launch("cancel")
        handle = self.create()
        stream = self.start(handle, ANIMAL_PROMPT, 3)
        delta = self.bridge.receive(lambda item: item.get("stream") == stream and item.get("event", {}).get("type") == "text-delta", timeout=45)
        self.assertEqual(delta["event"].get("delta"), "1")
        child_identity, host_pid = self.child_identity()
        host_identity = (host_pid, process_info(host_pid)["started_ticks"])
        self.observe("cancel-child-active", child_identity)
        self.observe("cancel-host-active", host_identity)
        deadline = time.monotonic() + 5
        while not (self.profile / "resource-waiting").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.profile / "resource-waiting").exists())
        self.bridge.send({"id": 4, "op": "model.release", "handle": handle})
        busy = self.bridge.receive(lambda item: item.get("id") == 4)
        self.assertFalse(busy.get("ok"))
        self.assertEqual(busy.get("error", {}).get("code"), "RESOURCE_BUSY")
        cleanup_started = time.monotonic()
        bridge = self.bridge
        if eof:
            bridge.process.stdin.close()
        else:
            bridge.send({"id": 5, "op": "close"})
        (self.profile / "resource-release").touch()
        bridge.process.wait(timeout=10)
        if bridge.process.returncode != 0:
            self.print_public_failure("cancel-exit", {"exit": bridge.process.returncode})
        self.assertEqual(bridge.process.returncode, 0)
        bridge.close_pipes()
        records = list(bridge.records_seen)
        self.bridge = None
        stream_rows = [item for item in records if item.get("stream") == stream]
        self.assertEqual([item["seq"] for item in stream_rows], list(range(len(stream_rows))))
        events = [item["event"] for item in stream_rows]
        self.assertEqual(events[-1], {"type": "end", "status": "cancelled"})
        self.assertEqual(sum(event.get("type") == "end" for event in events), 1)
        journal = rows(self.profile / "process.jsonl")
        received_indexes = [i for i, row in enumerate(journal) if row.get("stage") == "interrupt_received"]
        receipt_indexes = [i for i, row in enumerate(journal) if row.get("stage") == "interrupt_receipt"]
        idle_indexes = [i for i, row in enumerate(journal) if row.get("stage") == "idle"]
        result = next(i for i, row in enumerate(journal) if row.get("stage") == "result")
        self.assertGreaterEqual(len(received_indexes), 2)
        self.assertGreaterEqual(len(receipt_indexes), 2)
        self.assertTrue(idle_indexes)
        self.assertLess(received_indexes[0], receipt_indexes[0])
        self.assertLess(receipt_indexes[0], result)
        self.assertLess(result, received_indexes[-1])
        self.assertLess(received_indexes[-1], idle_indexes[-1])
        self.assertLess(idle_indexes[-1], receipt_indexes[-1])
        self.assertEqual(journal[receipt_indexes[-1]]["request_id"], journal[received_indexes[-1]]["request_id"])
        if not eof:
            ack_index = next(i for i, row in enumerate(records) if row.get("id") == 5)
            end_index = next(i for i, row in enumerate(records) if row.get("stream") == stream and row.get("event", {}).get("type") == "end")
            self.assertLess(end_index, ack_index)
            ack = records[ack_index]
            self.assertTrue(ack.get("ok"))
            self.assertIsNone(ack.get("result"))
        self.wait_gone(child_identity, "cancel-child-gone")
        self.wait_gone(host_identity, "cancel-host-gone")
        self.assertLessEqual(time.monotonic() - cleanup_started, 5)

    def test_close_cancels_then_exits_cleanly(self):
        self.cancel_case(eof=False)

    def test_stdin_eof_cancels_then_exits_cleanly(self):
        self.cancel_case(eof=True)


if __name__ == "__main__":
    unittest.main()
