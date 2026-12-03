"""Public V2 mixed user and synthetic steer ordering check."""

import base64
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
E2E = HERE.parents[1]
RUST_ROOT = E2E.parent
import sys

sys.path.insert(0, str(E2E))
import test_m3b_retry as RETRY  # noqa: E402


class MixedSteerBatchTests(unittest.TestCase):
    def test_user_synthetic_user_steers_promote_in_admission_order(self):
        temp_dir = tempfile.TemporaryDirectory(prefix="m3-safe-steering-")
        self.addCleanup(temp_dir.cleanup)
        temp = temp_dir.name
        client1 = RETRY.Client(
            temp,
            args=("--tui-compat", "on"),
            max_steps=4,
            tool_policy="none",
            timeout_ms=15000,
        )
        client1_stopped = False

        def cleanup_client1():
            if not client1_stopped:
                client1.stop()

        self.addCleanup(cleanup_client1)

        status, created = v2_call(client1.url, "POST", "/api/session", {
            "location": {"directory": str(client1.project)},
        })
        self.assertEqual(status, 200)
        session_id = created["data"]["id"]
        metadata_u1 = {"source": "mixed-case", "ordinal": 1}
        metadata_s = {"generation": "mixed", "nested": {"keep": True}}
        metadata_u2 = {"source": "mixed-case", "ordinal": 2}
        status, admitted = v2_call(client1.url, "POST", f"/api/session/{session_id}/prompt", {
            "id": "U1", "text": "first user steer", "metadata": metadata_u1,
            "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        self.assertEqual(admitted["data"]["id"], "U1")

        synthetic = {
            "id": "S",
            "text": "synthetic steer",
            "description": "mixed synthetic description",
            "metadata": metadata_s,
            "delivery": "queue",
        }
        operation = Path(temp) / "synthetic-operation.json"
        operation.write_text(json.dumps({
            "db": str(client1.db),
            "sessionID": session_id,
            "input": synthetic,
        }))

        client1.stop()
        client1_stopped = True
        environment = os.environ.copy()
        environment["OPENCODE_M3_SYNTHETIC_OPERATION"] = str(operation)
        bridge = environment["OPENCODE_M3_SYNTHETIC_BRIDGE"]
        result = subprocess.run(
            [bridge, "--exact", "public_operation", "--ignored", "--nocapture"],
            cwd=RUST_ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, 0, "public synthetic bridge failed")
        receipt_path = operation.with_suffix(".result.json")
        self.assertTrue(receipt_path.exists(), "public synthetic bridge omitted its result")
        self.assertTrue(json.loads(receipt_path.read_text()).get("ok"))

        client2 = RETRY.Client(
            temp,
            args=("--tui-compat", "on"),
            max_steps=4,
            tool_policy="none",
            timeout_ms=15000,
            directory=client1.project,
            model=client1.model,
        )
        self.addCleanup(client2.stop)
        status, admitted = v2_call(client2.url, "POST", f"/api/session/{session_id}/prompt", {
            "id": "U2", "text": "last user steer", "metadata": metadata_u2,
            "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        self.assertEqual(admitted["data"]["id"], "U2")

        provider = client2.provider
        first_gate = provider.gate()
        provider.add(body=RETRY.sse_text("first root answer"))
        next_gate = provider.gate()
        provider.add(body=RETRY.sse_text("second root answer"))
        status, _ = v2_call(client2.url, "POST", f"/api/session/{session_id}/prompt", {
            "id": "R", "text": "begin root request", "delivery": "steer",
        })
        self.assertEqual(status, 200)
        _, held_gate = provider.received.get(timeout=8)
        self.assertIs(held_gate, first_gate)
        self.assertEqual(len(provider.requests), 1)
        self.assertEqual(
            [message.get("content") for message in provider.requests[0]["messages"]
             if message.get("role") == "user"],
            ["begin root request"],
        )

        root_period = client2.event(
            "execution.period.started",
            lambda event: event.get("sessionID") == session_id,
            timeout=8,
        )
        first_promotion = client2.event(
            "inbox.promoted",
            lambda event: event.get("sessionID") == session_id and event.get("afterStep") == 0,
            timeout=8,
        )
        self.assertEqual(first_promotion.get("itemID"), "R")

        for item_id in ("U2", "S", "U1"):
            status, _ = v2_call(
                client2.url,
                "PATCH",
                f"/api/session/{session_id}/inbox/{item_id}",
                {"delivery": "steer"},
            )
            self.assertEqual(status, 204)

        self.assertEqual(len(provider.requests), 1)

        first_gate.release()
        next_request, second_gate = provider.received.get(timeout=10)
        self.assertIs(second_gate, next_gate)
        promoted = client2.event(
            "inbox.promoted",
            lambda event: event.get("sessionID") == session_id and event.get("afterStep", 0) > 0,
            timeout=8,
        )
        self.assertEqual(promoted.get("itemID"), "R")
        self.assertEqual(promoted.get("itemIDs"), ["U1", "S", "U2"])
        self.assertEqual(promoted.get("afterStep"), 1)
        self.assertEqual(promoted.get("periodID"), root_period.get("periodID"))

        messages = next_request["messages"]
        assistant_index = next(
            index for index, message in enumerate(messages)
            if message.get("role") == "assistant" and message.get("content") == "first root answer"
        )
        item_indexes = {
            text: next(index for index, message in enumerate(messages)
                       if message.get("role") == "user" and message.get("content") == text)
            for text in ("first user steer", "synthetic steer", "last user steer")
        }
        self.assertLess(assistant_index, item_indexes["first user steer"])
        self.assertLess(item_indexes["first user steer"], item_indexes["synthetic steer"])
        self.assertLess(item_indexes["synthetic steer"], item_indexes["last user steer"])
        self.assertEqual(len(provider.requests), 2)

        second_gate.release()
        terminal = client2.terminal(session_id, "R", timeout=15)
        self.assertEqual(terminal.get("status"), "completed")
        status, visible = v2_call(
            client2.url, "GET", f"/api/session/{session_id}/message?limit=100&order=asc",
        )
        self.assertEqual(status, 200)
        expected = {
            "U1": ("user", "first user steer", metadata_u1),
            "S": ("synthetic", "synthetic steer", metadata_s),
            "U2": ("user", "last user steer", metadata_u2),
        }
        for item_id, (message_type, text, metadata) in expected.items():
            matching = [message for message in visible["data"] if message.get("id") == item_id]
            self.assertEqual(len(matching), 1)
            self.assertEqual(matching[0].get("type"), message_type)
            self.assertEqual(matching[0].get("text"), text)
            self.assertEqual(matching[0].get("metadata"), metadata)
        synthetic_message = next(message for message in visible["data"] if message.get("id") == "S")
        self.assertEqual(synthetic_message.get("type"), "synthetic")
        self.assertEqual(synthetic_message.get("description"), "mixed synthetic description")
        status, inbox = v2_call(client2.url, "GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(inbox["data"], [])


def v2_call(base, method, path, body=None):
    headers = {"Authorization": "Basic " + base64.b64encode(
        ("opencode:" + RETRY.TOKEN).encode()).decode()}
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


if __name__ == "__main__":
    unittest.main()
