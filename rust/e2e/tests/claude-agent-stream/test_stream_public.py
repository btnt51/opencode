"""Black-box Claude Agent bridge checks through the public JSONL protocol."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from test_m1b_bridge import Bridge


HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"


def rows(name):
    return [json.loads(line) for line in (FIXTURES / f"{name}.jsonl").read_text().splitlines()]


class ClaudeAgentStreamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="opencode-claude-stream-")
        self.profile = Path(self.tmp.name)
        self.recording = self.profile / "recording.jsonl"
        self.program = self.profile / "claude-replay.py"
        self.bridge = None

    def tearDown(self):
        if self.bridge:
            try:
                self.bridge.close(timeout=7)
            except Exception:
                self.bridge.terminate()
        self.tmp.cleanup()

    def launch(self, name="text", rows_override=None):
        recording_rows = rows_override if rows_override is not None else rows(name)
        self.recording.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in recording_rows))
        shutil.copyfile(HERE / "claude-replay.py", self.program)
        self.program.chmod(0o755)
        self.bridge = Bridge(str(self.profile), mode="effect", child_env={"OPENCODE_CLAUDE_PATH": str(self.program)})
        self.bridge.send({"id": 2, "op": "model.create", "provider": "claude-agent", "modelID": "haiku", "settings": {}})
        created = self.bridge.receive(lambda item: item.get("id") == 2, timeout=70)
        self.assertTrue(created.get("ok"))
        return created["result"]["handle"]

    def start(self, handle, prompt, request_id=3, **options):
        self.bridge.send({"id": request_id, "op": "stream.start", "handle": handle, "prompt": prompt, "maxTokens": 512, "timeoutMs": 45000, **options})
        reply = self.bridge.receive(lambda item: item.get("id") == request_id, timeout=70)
        self.assertTrue(reply.get("ok"))
        return reply["result"]["stream"]

    def rejected_start(self, handle, prompt, request_id, **options):
        self.bridge.send({"id": request_id, "op": "stream.start", "handle": handle, "prompt": prompt, "maxTokens": 512, "timeoutMs": 45000, **options})
        reply = self.bridge.receive(lambda item: item.get("id") == request_id, timeout=10)
        self.assertFalse(reply.get("ok"))
        return reply

    def events(self, stream):
        result = []
        while not result or result[-1]["event"].get("type") != "end":
            result.append(self.bridge.receive(lambda item: item.get("stream") == stream, timeout=50))
        self.assertEqual([item["seq"] for item in result], list(range(len(result))))
        self.assertTrue(all(item.get("stream") == stream for item in result))
        return [item["event"] for item in result]

    def assert_public_stream_records(self, stream, request_id, close=False):
        bridge = self.bridge
        if close:
            bridge.close(timeout=7)
            self.assertEqual(bridge.process.returncode, 0)
            self.bridge = None
        with bridge.records_lock:
            records = list(bridge.records_seen)
        ack = next(index for index, row in enumerate(records) if row.get("id") == request_id)
        streamed = [(index, row) for index, row in enumerate(records) if row.get("stream") == stream]
        self.assertTrue(streamed)
        self.assertLess(ack, streamed[0][0])
        ends = [(index, row) for index, row in streamed if row.get("event", {}).get("type") == "end"]
        self.assertEqual(len(ends), 1)
        self.assertFalse(any(index > ends[0][0] for index, _ in streamed))

    def test_text_stream_and_reused_history(self):
        handle = self.launch()
        prompt = [{"role": "user", "content": [{"type": "text", "text": "Remember the marker COPPER-OTTER. Reply only with that marker."}]}]
        stream = self.start(handle, prompt)
        events = self.events(stream)
        self.assert_public_stream_records(stream, 3)
        self.assertEqual([event["type"] for event in events], ["stream-start", "response-metadata", "text-start", "text-delta", "text-delta", "text-end", "finish", "end"])
        self.assertEqual([event["delta"] for event in events if event["type"] == "text-delta"], ["COPPER-OTT", "ER"])
        self.assertEqual(events[-2]["finishReason"]["unified"], "stop")
        self.assertEqual(events[-1], {"type": "end", "status": "completed"})
        self.assertEqual(events[-2]["usage"]["inputTokens"], {"total": 2729, "noCache": 2, "cacheRead": 658, "cacheWrite": 2069})
        self.assertEqual(events[-2]["usage"]["outputTokens"], {"total": 11, "text": 11, "reasoning": 0})
        message_start = next(row["message"]["event"]["message"] for row in rows("text") if row.get("from") == "claude" and row.get("message", {}).get("type") == "stream_event" and row["message"].get("event", {}).get("type") == "message_start")
        self.assertEqual(events[1]["id"], message_start["id"])
        self.assertEqual(events[1]["modelId"], message_start["model"])
        text_ids = [event["id"] for event in events if event["type"] in {"text-start", "text-delta", "text-end"}]
        self.assertTrue(text_ids)
        self.assertEqual(len(set(text_ids)), 1)

        history = prompt + [{"role": "assistant", "content": [{"type": "text", "text": "COPPER-OTTER"}]}, {"role": "user", "content": [{"type": "text", "text": "What was the marker? Reply only with it."}]}]
        second = self.start(handle, history, request_id=4)
        next_events = self.events(second)
        self.assert_public_stream_records(second, 4)
        self.assertEqual(next_events[-2]["finishReason"]["unified"], "stop")
        self.assertEqual(next_events[-2]["usage"]["inputTokens"], {"total": 2756, "noCache": 4, "cacheRead": 2413, "cacheWrite": 339})
        self.assertEqual(next_events[-2]["usage"]["outputTokens"], {"total": 11, "text": 11, "reasoning": 0})
        self.assertEqual("".join(event.get("delta", "") for event in next_events if event["type"] == "text-delta"), "COPPER-OTTER")

    def test_tool_history_and_client_results(self):
        handle = self.launch("tools")
        tools = [
            {"name": "lookup", "description": "Find marker", "inputSchema": {"type": "object", "properties": {"key": {"type": "string", "enum": ["a", "b"]}}, "required": ["key"], "additionalProperties": False}},
            {"name": "confirm", "inputSchema": {"type": "object", "properties": {"markers": {"type": "array", "items": {"type": "string"}}}, "required": ["markers"], "additionalProperties": False}},
        ]
        prompts = rows("tools")
        user_prompts = [row["message"] for row in prompts if row.get("from") == "sdk" and row.get("message", {}).get("type") == "user"]
        prompt = [user_prompts[0]["message"]]
        stream = self.start(handle, prompt, tools=tools)
        first = self.events(stream)
        self.assert_public_stream_records(stream, 3)
        calls = [event for event in first if event["type"] == "tool-call"]
        self.assertEqual([call.get("toolName") for call in calls], ["lookup", "lookup"])
        self.assertEqual([json.loads(call["input"]) for call in calls], [{"key": "a"}, {"key": "b"}])
        self.assertEqual(len({call["toolCallId"] for call in calls}), 2)
        self.assertEqual(first[-2]["finishReason"]["unified"], "tool-calls")
        self.assertEqual(first[-1]["status"], "completed")
        self.assertEqual(first[-2]["usage"]["inputTokens"]["total"], 3484)
        self.assertEqual(first[-2]["usage"]["outputTokens"]["total"], 107)

        lookup_values = ["LILAC-HERON", "LEMON-IBIS"]
        assistant_calls = [{"type": "tool-call", "toolCallId": call["toolCallId"], "toolName": call["toolName"], "input": json.loads(call["input"])} for call in calls]
        tool_results = [{"type": "tool-result", "toolCallId": call["toolCallId"], "toolName": "lookup", "output": {"type": "text", "value": value}} for call, value in zip(calls, lookup_values)]
        tool_history = prompt + [{"role": "assistant", "content": assistant_calls}, {"role": "tool", "content": tool_results}]
        next_stream = self.start(handle, tool_history, request_id=4, tools=tools)
        second = self.events(next_stream)
        self.assert_public_stream_records(next_stream, 4)
        confirm = [event for event in second if event["type"] == "tool-call"]
        self.assertEqual(len(confirm), 1)
        self.assertEqual(confirm[0]["toolName"], "confirm")
        self.assertEqual(json.loads(confirm[0]["input"]), {"markers": lookup_values})
        self.assertEqual(second[-2]["finishReason"]["unified"], "tool-calls")
        self.assertEqual(second[-2]["usage"]["inputTokens"]["total"], 3704)
        self.assertEqual(second[-2]["usage"]["outputTokens"]["total"], 77)

        complete_history = tool_history + [{"role": "assistant", "content": [{"type": "tool-call", "toolCallId": confirm[0]["toolCallId"], "toolName": "confirm", "input": json.loads(confirm[0]["input"])}]}, {"role": "tool", "content": [{"type": "tool-result", "toolCallId": confirm[0]["toolCallId"], "toolName": "confirm", "output": {"type": "text", "value": "COPPER-OTTER"}}]}]
        final_stream = self.start(handle, complete_history, request_id=5, tools=tools)
        final = self.events(final_stream)
        self.assert_public_stream_records(final_stream, 5)
        self.assertEqual(final[-2]["finishReason"]["unified"], "stop")
        self.assertEqual(final[-2]["usage"]["inputTokens"]["total"], 3819)
        self.assertEqual(final[-2]["usage"]["outputTokens"]["total"], 11)
        self.assertEqual("".join(event.get("delta", "") for event in final if event["type"] == "text-delta"), "COPPER-OTTER")
        self.assertEqual(final[-1]["status"], "completed")

    def test_reasoning_is_separate_and_precedes_text(self):
        source = rows("text")
        block_start = next(i for i, row in enumerate(source) if row.get("from") == "claude" and row.get("message", {}).get("type") == "stream_event" and row["message"].get("event", {}).get("type") == "content_block_start")
        message = source[block_start]["message"]
        session_id = message.get("session_id")
        api_message_id = message.get("api_message_id")
        base = {"type": "stream_event", "session_id": session_id, "parent_tool_use_id": None, "api_message_id": api_message_id}
        reasoning = [
            {"from": "claude", "message": {**base, "event": {"type": "content_block_start", "index": 7, "content_block": {"type": "thinking", "thinking": ""}}}},
            {"from": "claude", "message": {**base, "event": {"type": "content_block_delta", "index": 7, "delta": {"type": "thinking_delta", "thinking": "FIXTURE_REASONING"}}}},
            {"from": "claude", "message": {**base, "event": {"type": "content_block_stop", "index": 7}}},
        ]
        source[block_start:block_start] = reasoning
        handle = self.launch(rows_override=source)
        stream = self.start(handle, [{"role": "user", "content": [{"type": "text", "text": "Remember the marker COPPER-OTTER. Reply only with that marker."}]}])
        result = self.events(stream)
        types = [event["type"] for event in result]
        self.assertLess(types.index("reasoning-start"), types.index("reasoning-delta"))
        self.assertLess(types.index("reasoning-delta"), types.index("reasoning-end"))
        self.assertLess(types.index("reasoning-end"), types.index("text-start"))
        self.assertEqual(next(event["delta"] for event in result if event["type"] == "reasoning-delta"), "FIXTURE_REASONING")
        self.assertEqual("".join(event.get("delta", "") for event in result if event["type"] == "text-delta"), "COPPER-OTTER")

    def test_public_close_and_release_are_null_and_exit_cleanly(self):
        handle = self.launch()
        self.bridge.send({"id": 8, "op": "model.release", "handle": handle})
        self.assertIsNone(self.bridge.receive(lambda item: item.get("id") == 8)["result"])
        self.bridge.send({"id": 9000, "op": "close"})
        closed = self.bridge.receive(lambda item: item.get("id") == 9000)
        self.assertTrue(closed.get("ok"))
        self.assertIsNone(closed.get("result"))
        self.bridge.process.wait(timeout=7)
        self.assertEqual(self.bridge.process.returncode, 0)
        self.bridge.close_pipes()
        self.bridge = None

    def test_invalid_stream_limits_are_rejected(self):
        handle = self.launch()
        prompt = [{"role": "user", "content": [{"type": "text", "text": "x"}]}]
        for request_id, options in enumerate(({"maxTokens": 0}, {"maxTokens": 513}, {"timeoutMs": 0}, {"timeoutMs": 45001}), 10):
            self.rejected_start(handle, prompt, request_id, **options)

    def test_minimum_max_tokens_is_accepted(self):
        handle = self.launch()
        prompt = [{"role": "user", "content": [{"type": "text", "text": "Remember the marker COPPER-OTTER. Reply only with that marker."}]}]
        stream = self.start(handle, prompt, maxTokens=1)
        self.assertEqual(self.events(stream)[-1]["status"], "completed")
        self.bridge.drain(0.1)
        self.assertEqual((self.profile / "observed-max-tokens").read_text(), "1")

    def test_premature_eof_and_timeout_fail_the_stream(self):
        source = rows("text")
        end = next(i for i, row in enumerate(source) if row.get("from") == "claude" and row.get("message", {}).get("type") == "result")
        handle = self.launch(rows_override=source[:end])
        stream = self.start(handle, [{"role": "user", "content": [{"type": "text", "text": "Remember the marker COPPER-OTTER. Reply only with that marker."}]}])
        failed = self.events(stream)
        ends = [event for event in failed if event.get("type") == "end"]
        self.assertEqual(len(ends), 1)
        self.assertEqual(ends[0], {"type": "end", "status": "failed", "error": {"code": "STREAM_FAILED", "message": "Stream failed"}})
        self.assert_public_stream_records(stream, 3, close=True)
        self.tmp.cleanup()
        self.tmp = tempfile.TemporaryDirectory(prefix="opencode-claude-timeout-")
        self.profile = Path(self.tmp.name)
        self.recording = self.profile / "recording.jsonl"
        self.program = self.profile / "claude-replay.py"
        self.recording.write_text("".join(json.dumps(row) + "\n" for row in rows("text")))
        shutil.copyfile(HERE / "claude-replay.py", self.program)
        self.program.chmod(0o755)
        (self.profile / "delay-response").touch()
        self.bridge = Bridge(str(self.profile), mode="effect", child_env={"OPENCODE_CLAUDE_PATH": str(self.program)})
        self.bridge.send({"id": 2, "op": "model.create", "provider": "claude-agent", "modelID": "haiku", "settings": {}})
        handle = self.bridge.receive(lambda item: item.get("id") == 2, timeout=70)["result"]["handle"]
        stream = self.start(handle, [{"role": "user", "content": [{"type": "text", "text": "Remember the marker COPPER-OTTER. Reply only with that marker."}]}], request_id=6, timeoutMs=1)
        timed_out = self.events(stream)
        self.assertEqual(timed_out[-1]["status"], "failed")
        self.assertEqual(timed_out[-1]["error"]["code"], "TIMEOUT")
        self.assert_public_stream_records(stream, 6, close=True)


if __name__ == "__main__":
    unittest.main()
