"""Independent checks of the public M5 Claude Agent JSONL recordings."""

import json
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"


def read(name):
    return [json.loads(line) for line in (FIXTURES / f"{name}.jsonl").read_text().splitlines()]


class PublicRecordingTests(unittest.TestCase):
    def test_text_recording_contains_two_reusable_streams_and_interrupt(self):
        rows = read("text")
        sdk = [row["message"] for row in rows if row.get("from") == "sdk"]
        claude = [row["message"] for row in rows if row.get("from") == "claude"]
        self.assertEqual(sdk[0]["request"]["subtype"], "initialize")
        self.assertEqual(sum(row.get("type") == "user" for row in sdk), 2)
        self.assertTrue(any(row.get("type") == "result" and row.get("result") == "COPPER-OTTER" for row in claude))
        self.assertTrue(any(row.get("type") == "control_request" and row.get("request", {}).get("subtype") == "interrupt" for row in sdk))

    def test_tools_recording_contains_tool_results_and_callback_cycle(self):
        rows = read("tools")
        sdk = [row["message"] for row in rows if row.get("from") == "sdk"]
        claude = [row["message"] for row in rows if row.get("from") == "claude"]
        calls = [row for row in claude if row.get("type") == "control_request" and row.get("request", {}).get("subtype") == "mcp_message"]
        self.assertEqual(len(calls), 3)
        results = [row["response"]["response"]["mcp_response"]["result"]["content"][0]["text"] for row in sdk if row.get("type") == "control_response" and row.get("response", {}).get("response", {}).get("mcp_response")]
        self.assertEqual(results, ["LILAC-HERON", "LEMON-IBIS", "COPPER-OTTER"])
        self.assertTrue(any("hookCallbackIds" in json.dumps(row) for row in sdk if row.get("type") == "control_request"))

    def test_utility_recording_has_thinking_token_usage_metadata(self):
        claude = [row["message"] for row in read("utility") if row.get("from") == "claude"]
        self.assertTrue(any(row.get("type") == "system" and row.get("subtype") == "thinking_tokens" for row in claude))


if __name__ == "__main__":
    unittest.main()
