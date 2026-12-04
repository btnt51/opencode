"""Public HTTP checks for Session move delivery and location changes."""

import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[4]
FIXTURE = ROOT / "rust/e2e/tests/m3-location-host/test_location_host.py"
spec = importlib.util.spec_from_file_location("location_fixture", FIXTURE)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class PhaseProvider:
    def __init__(self):
        self.requests = []
        self.a_entered = threading.Event()
        self.release_a = threading.Event()
        self.b_entered = threading.Event()
        self.release_b = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                owner.requests.append(payload)
                model = payload.get("model")
                model_requests = [row for row in owner.requests if row.get("model") == model]
                if model == "fixture-A" and len(model_requests) == 1:
                    owner.a_entered.set()
                    owner.release_a.wait(30)
                    delta = {"tool_calls": [{
                        "index": 0,
                        "id": "phase-read-call",
                        "type": "function",
                        "function": {"name": "read", "arguments": "{\"path\":\"marker.txt\"}"},
                    }]}
                    finish = "tool_calls"
                elif model == "fixture-B" and len(model_requests) == 1:
                    owner.b_entered.set()
                    owner.release_b.wait(30)
                    delta = {"role": "assistant", "content": "B continuation completed"}
                    finish = "stop"
                else:
                    delta = {"role": "assistant", "content": "plain provider response"}
                    finish = "stop"
                rows = [
                    {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                    {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
                ]
                body = b"".join(b"data: " + json.dumps(row).encode() + b"\n\n" for row in rows) + b"data: [DONE]\n\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.release_a.clear()
        self.release_b.clear()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.release_a.set()
        self.release_b.set()
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)


class MoveControl(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-move-control-")
        self.root = Path(self.temp.name).resolve()
        self.a = self.root / "A"
        self.b = self.root / "B"
        self.a.mkdir()
        self.b.mkdir()
        self.provider = fixture.ScriptedProvider()
        self.sid = "move-" + uuid.uuid4().hex
        self.server = None
        self.configure()
        self.command("session.create", sessionID=self.sid, location={"directory": str(self.a)})

    def tearDown(self):
        if self.server is not None:
            self.server.close()
        self.provider.close()
        self.temp.cleanup()

    def configure(self, entries=None, db=None, directory=None):
        if self.server is not None:
            self.server.close()
        manifest = fixture.manifest(
            self.root / "locations.json",
            entries or [
                {"directory": str(self.a), "model": "fixture-A", "toolPolicy": "none"},
                {"directory": str(self.b), "model": "fixture-B", "toolPolicy": "none"},
            ],
        )
        self.server = fixture.LocationServer(
            self.root, self.provider, manifest=manifest,
            extra=("--restart-recovery", "off"), directory=directory or self.a, db=db,
        )

    def command(self, op, **fields):
        ident = "move-command-" + uuid.uuid4().hex
        status, response = self.server.command(op, ident, **fields)
        self.assertEqual(status, 200, response)
        self.assertEqual(response.get("id"), ident)
        self.assertTrue(response.get("ok"), response)
        return response["result"]

    def v2(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        token = base64.b64encode(("opencode:" + self.server.token).encode()).decode()
        request = urllib.request.Request(
            self.server.base + path, data=data, method=method,
            headers={"Authorization": "Basic " + token, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def current(self):
        result = self.command("session.history", sessionID=self.sid)
        return result["location"], result

    def log(self):
        request = urllib.request.Request(
            self.server.base + f"/api/experimental/session/{self.sid}/log?follow=false",
            headers={"Authorization": "Bearer " + self.server.token},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            raw = response.read().decode()
        return [json.loads(line[6:]) for line in raw.splitlines() if line.startswith("data: ")]

    def run_prompt(self, marker):
        self.command("session.prompt", sessionID=self.sid, itemID="item-" + uuid.uuid4().hex, text=marker)
        self.command("session.awaitIdle", sessionID=self.sid)

    def test_move_requests_are_distinct_cancelable_and_execute_after_active_span(self):
        self.provider.hold = threading.Event()
        self.provider.release.clear()
        marker = "held-before-move-" + uuid.uuid4().hex
        self.command("session.prompt", sessionID=self.sid, itemID="root-" + uuid.uuid4().hex, text=marker, resume=False)
        resumed = {}

        def resume():
            resumed["response"] = self.server.command("session.resume", "resume-" + uuid.uuid4().hex, sessionID=self.sid)

        worker = threading.Thread(target=resume, daemon=True)
        worker.start()
        self.assertTrue(self.provider.hold.wait(10), "provider confirmed the active request")
        first = self.command("session.move", sessionID=self.sid, directory=str(self.b))
        second = self.command("session.move", sessionID=self.sid, directory=str(self.b))
        self.assertEqual(first["type"], "move")
        self.assertEqual(second["type"], "move")
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(self.current()[0]["directory"], str(self.a))
        self.command("session.inbox.cancel", sessionID=self.sid, itemID=first["id"])
        pending = self.command("session.inbox.list", sessionID=self.sid)
        self.assertEqual([item["itemID"] for item in pending], [second["id"]])
        self.assertEqual(len(self.provider.requests), 1)

        self.provider.release.set()
        worker.join(timeout=20)
        self.assertFalse(worker.is_alive(), "active request settled after provider release")
        self.assertEqual(resumed["response"][0], 200)
        self.command("session.awaitIdle", sessionID=self.sid)
        self.assertEqual(self.current()[0]["directory"], str(self.b))
        self.assertEqual(self.command("session.inbox.list", sessionID=self.sid), [])
        self.run_prompt("after-move-" + uuid.uuid4().hex)
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-B")

    def test_move_log_records_and_location_survive_reopen(self):
        marker = "log-move-" + uuid.uuid4().hex
        receipt = self.command("session.move", sessionID=self.sid, directory=str(self.b))
        self.assertTrue(receipt["id"])
        self.command("session.awaitIdle", sessionID=self.sid)
        records = self.log()
        records = [row for row in records if row.get("type") in ("session.inbox.delivered", "session.moved")]
        delivered = [row for row in records if row.get("type") == "session.inbox.delivered"]
        moved = [row for row in records if row.get("type") == "session.moved"]
        move_delivered = [row for row in delivered if row["data"]["inboxID"] == receipt["id"]]
        self.assertEqual(len(move_delivered), 1)
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0]["data"]["sessionID"], self.sid)
        self.assertEqual(moved[0]["data"]["location"]["directory"], str(self.b))
        self.assertEqual(moved[0]["location"]["directory"], str(self.a))
        for row in (move_delivered[0], moved[0]):
            self.assertTrue(row["id"])
            self.assertIsInstance(row["created"], int)
            self.assertGreaterEqual(row["created"], 0)
            self.assertEqual(row["durable"]["aggregateID"], self.sid)
        self.assertLess(move_delivered[0]["durable"]["seq"], moved[0]["durable"]["seq"])
        location, history = self.current()
        self.assertEqual(location["directory"], str(self.b))
        self.assertEqual(history["projectID"], moved[0]["data"]["projectID"])
        self.assertEqual(history["subpath"], moved[0]["data"]["subpath"])
        saved_db = self.server.db
        self.server.close()
        self.configure(db=saved_db)
        self.assertEqual(self.current()[0]["directory"], str(self.b))
        reopened = self.log()
        stable_move_records = [row for row in reopened if row.get("type") in ("session.inbox.delivered", "session.moved")]
        self.assertIn(move_delivered[0], stable_move_records)
        self.assertIn(moved[0], stable_move_records)
        self.assertEqual(sum(row == moved[0] for row in stable_move_records), 1)
        self.run_prompt(marker)
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-B")

    def test_location_scoped_model_tools_permissions_survive_reopen_and_return(self):
        (self.a / "marker.txt").write_text("ONLY_A")
        (self.b / "marker.txt").write_text("ONLY_B")
        permission_a = self.root / "permission-A.json"
        permission_b = self.root / "permission-B.json"
        permission_a.write_text(json.dumps({"projectID": "owned-A", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "deny"},
        ]}))
        permission_b.write_text(json.dumps({"projectID": "owned-B", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "allow"},
        ]}))
        self.provider.tool_calls = True
        self.configure([
            {"directory": str(self.a), "model": "fixture-A", "toolPolicy": "read", "permissionConfig": str(permission_a)},
            {"directory": str(self.b), "model": "fixture-B", "toolPolicy": "read", "permissionConfig": str(permission_b)},
        ])
        self.command("session.create", sessionID=self.sid, location={"directory": str(self.a)})
        self.run_prompt("deny-in-A-" + uuid.uuid4().hex)
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-A")
        self.assertEqual([tool["function"]["name"] for tool in self.provider.requests[-1]["tools"]], ["read"])
        first_call_id = self.provider.call_ids[-1]
        history_a1 = self.command("session.history", sessionID=self.sid)
        result_a1 = next(
            message for message in history_a1["messages"]
            if message.get("role") == "tool" and message.get("tool_call_id") == first_call_id
        )
        self.assertTrue(result_a1["isError"])
        self.assertEqual(result_a1["output"]["code"], "PERMISSION_DENIED")

        self.command("session.move", sessionID=self.sid, directory=str(self.b))
        self.command("session.awaitIdle", sessionID=self.sid)
        self.run_prompt("allow-in-B-" + uuid.uuid4().hex)
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-B")
        self.assertEqual([tool["function"]["name"] for tool in self.provider.requests[-1]["tools"]], ["read"])
        second_call_id = self.provider.call_ids[-1]
        history_b = self.command("session.history", sessionID=self.sid)
        self.assertEqual(history_b["location"]["directory"], str(self.b))
        result_b = next(
            message for message in history_b["messages"]
            if message.get("role") == "tool" and message.get("tool_call_id") == second_call_id
        )
        self.assertFalse(result_b["isError"])
        self.assertIn("ONLY_B", json.dumps(result_b))
        saved_db = self.server.db
        self.server.close()
        self.configure([
            {"directory": str(self.a), "model": "fixture-A", "toolPolicy": "read", "permissionConfig": str(permission_a)},
            {"directory": str(self.b), "model": "fixture-B", "toolPolicy": "read", "permissionConfig": str(permission_b)},
        ], db=saved_db)
        self.assertEqual(self.current()[0]["directory"], str(self.b))
        self.command("session.move", sessionID=self.sid, directory=str(self.a))
        self.command("session.awaitIdle", sessionID=self.sid)
        self.run_prompt("deny-again-in-A-" + uuid.uuid4().hex)
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-A")
        self.assertEqual([tool["function"]["name"] for tool in self.provider.requests[-1]["tools"]], ["read"])
        third_call_id = self.provider.call_ids[-1]
        history_a2 = self.command("session.history", sessionID=self.sid)
        self.assertEqual(history_a2["location"]["directory"], str(self.a))
        result_a2 = next(
            message for message in history_a2["messages"]
            if message.get("role") == "tool" and message.get("tool_call_id") == third_call_id
        )
        self.assertTrue(result_a2["isError"])
        self.assertEqual(result_a2["output"]["code"], "PERMISSION_DENIED")
        self.assertIn(result_b, history_a2["messages"])
        self.assertEqual(len(set((first_call_id, second_call_id, third_call_id))), 3)
        self.assertEqual(len(self.provider.requests), 6)

    def test_move_after_held_tool_span_routes_same_root_continuation_to_destination(self):
        (self.a / "marker.txt").write_text("ONLY_A")
        (self.b / "marker.txt").write_text("ONLY_B")
        permission_a = self.root / "permission-A.json"
        permission_b = self.root / "permission-B.json"
        permission_a.write_text(json.dumps({"projectID": "owned-A", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "deny"},
        ]}))
        permission_b.write_text(json.dumps({"projectID": "owned-B", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "allow"},
        ]}))
        self.server.close()
        self.provider.close()
        self.provider = PhaseProvider()
        self.configure([
            {"directory": str(self.a), "model": "fixture-A", "toolPolicy": "read", "permissionConfig": str(permission_a)},
            {"directory": str(self.b), "model": "fixture-B", "toolPolicy": "read", "permissionConfig": str(permission_b)},
        ])
        self.command("session.create", sessionID=self.sid, location={"directory": str(self.a)})
        self.command(
            "session.prompt", sessionID=self.sid, itemID="tool-root-" + uuid.uuid4().hex,
            text="read marker.txt", resume=False,
        )
        resumed = {}

        def resume():
            resumed["response"] = self.server.command("session.resume", "resume-tool-root", sessionID=self.sid)

        worker = threading.Thread(target=resume, daemon=True)
        worker.start()
        self.assertTrue(self.provider.a_entered.wait(10), "provider confirmed the held A request")
        self.assertEqual(self.provider.requests[0]["model"], "fixture-A")
        self.assertEqual([tool["function"]["name"] for tool in self.provider.requests[0]["tools"]], ["read"])
        move_b = self.command("session.move", sessionID=self.sid, directory=str(self.b))
        self.assertEqual(move_b["type"], "move")
        move_a = self.command("session.move", sessionID=self.sid, directory=str(self.a), delivery="queue")
        self.assertEqual(move_a["type"], "move")
        self.assertNotEqual(move_a["id"], move_b["id"])

        self.provider.release_a.set()
        self.assertTrue(self.provider.b_entered.wait(15), "the same root reached its held B continuation")
        continuation = self.provider.requests[1]
        self.assertEqual(continuation["model"], "fixture-B")
        self.assertEqual([tool["function"]["name"] for tool in continuation["tools"]], ["read"])
        self.assertEqual(self.current()[0]["directory"], str(self.b))
        pending = self.command("session.inbox.list", sessionID=self.sid)
        self.assertEqual([item["itemID"] for item in pending], [move_a["id"]])
        self.assertEqual(pending[0]["delivery"], "queue")
        history = self.command("session.history", sessionID=self.sid)
        root_users = [message for message in history["messages"] if message.get("role") == "user"]
        self.assertEqual(len(root_users), 1)
        provider_tool = next(
            message for message in continuation["messages"]
            if message.get("role") == "tool" and message.get("tool_call_id") == "phase-read-call"
        )
        self.assertEqual(json.loads(provider_tool["content"]), {
            "error": {"type": "permission.rejected", "message": "Permission denied: read"},
            "content": [],
        })
        self.assertNotIn("ONLY_A", json.dumps(provider_tool))
        self.assertNotIn("ONLY_B", json.dumps(provider_tool))
        a_tool = next(
            message for message in history["messages"]
            if message.get("role") == "tool" and message.get("tool_call_id") == "phase-read-call"
        )
        self.assertEqual(a_tool["tool_call_id"], "phase-read-call")
        self.assertTrue(a_tool["isError"])
        self.assertEqual(a_tool["output"]["code"], "PERMISSION_DENIED")
        held_records = self.log()
        self.assertFalse(any(
            row.get("type") == "session.inbox.delivered" and row.get("data", {}).get("inboxID") == move_a["id"]
            for row in held_records
        ))
        self.assertFalse(any(
            row.get("type") == "session.moved" and row.get("data", {}).get("location", {}).get("directory") == str(self.a)
            for row in held_records
        ))

        self.provider.release_b.set()
        worker.join(timeout=20)
        self.assertFalse(worker.is_alive(), "B continuation and queued move settled after release")
        self.assertEqual(resumed["response"][0], 200)
        self.command("session.awaitIdle", sessionID=self.sid)
        self.assertEqual(self.current()[0]["directory"], str(self.a))
        self.assertEqual(self.command("session.inbox.list", sessionID=self.sid), [])
        settled = self.command("session.history", sessionID=self.sid)
        self.assertIn("B continuation completed", json.dumps(settled))
        settled_users = [message for message in settled["messages"] if message.get("role") == "user"]
        self.assertEqual(len(settled_users), 1)
        records = self.log()
        moved_b = [row for row in records if row.get("type") == "session.moved" and row.get("data", {}).get("location", {}).get("directory") == str(self.b)]
        moved_a = [row for row in records if row.get("type") == "session.moved" and row.get("data", {}).get("location", {}).get("directory") == str(self.a)]
        delivered_a = [row for row in records if row.get("type") == "session.inbox.delivered" and row.get("data", {}).get("inboxID") == move_a["id"]]
        self.assertEqual(len(moved_b), 1)
        self.assertEqual(len(moved_a), 1)
        self.assertEqual(len(delivered_a), 1)
        self.assertLess(moved_b[0]["durable"]["seq"], delivered_a[0]["durable"]["seq"])
        self.assertLess(delivered_a[0]["durable"]["seq"], moved_a[0]["durable"]["seq"])

        self.run_prompt("later-independent-A-prompt-" + uuid.uuid4().hex)
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-A")
        self.assertEqual(self.current()[0]["directory"], str(self.a))
        after_prompt = self.command("session.history", sessionID=self.sid)
        self.assertIn("B continuation completed", json.dumps(after_prompt))

    def test_removed_idle_source_cancels_pending_move_without_losing_compaction_or_user(self):
        compact = self.command("session.compact", sessionID=self.sid, itemID="parked-compaction")
        self.command("session.awaitIdle", sessionID=self.sid)
        queued_user = "queued-user-" + uuid.uuid4().hex
        user_marker = "queued-user-marker-" + uuid.uuid4().hex
        self.command(
            "session.prompt", sessionID=self.sid, itemID=queued_user, text=user_marker,
            delivery="queue", resume=False,
        )
        move = self.command("session.move", sessionID=self.sid, directory=str(self.b))
        self.assertEqual(move["type"], "move")
        self.assertEqual(
            [item["itemID"] for item in self.command("session.inbox.list", sessionID=self.sid)],
            [compact["id"], queued_user, move["id"]],
        )
        synthetic_id = "synthetic-" + uuid.uuid4().hex
        operation = self.root / "synthetic.operation.json"
        operation.write_text(json.dumps({
            "db": str(self.server.db),
            "sessionID": self.sid,
            "input": {
                "id": synthetic_id,
                "text": "synthetic queued marker",
                "description": "fixture",
                "metadata": {"owned": True},
                "delivery": "queue",
            },
        }))
        saved_db = self.server.db
        self.server.close()
        environment = os.environ.copy()
        environment["OPENCODE_M3_SYNTHETIC_OPERATION"] = str(operation)
        subprocess.run(
            [os.environ["OPENCODE_M3_SYNTHETIC_BRIDGE"], "--exact", "public_operation", "--ignored", "--nocapture"],
            cwd=ROOT, env=environment, check=True, timeout=60, capture_output=True, text=True,
        )
        bridge_result = json.loads(operation.with_suffix(".result.json").read_text())
        self.assertTrue(bridge_result["ok"])
        self.assertEqual(bridge_result["admission"]["id"], synthetic_id)
        self.assertEqual(bridge_result["admission"]["sessionID"], self.sid)
        synthetic_payload = bridge_result["admission"]["payload"]
        self.configure(db=saved_db)
        pending_before = self.command("session.inbox.list", sessionID=self.sid)
        self.assertEqual([item["itemID"] for item in pending_before], [compact["id"], queued_user, move["id"], synthetic_id])
        synthetic_before = pending_before[-1]
        self.assertEqual(synthetic_before, {
            "itemID": synthetic_id,
            "text": "synthetic queued marker",
            "delivery": "queue",
        })
        pending_before_by_id = {item["itemID"]: item for item in pending_before}
        enqueued_before = [
            row for row in self.log()
            if row.get("type") == "session.inbox.enqueued"
            and row.get("data", {}).get("item", {}).get("payload") == synthetic_payload
        ]
        self.assertEqual(len(enqueued_before), 1)
        self.assertEqual(enqueued_before[0]["data"]["item"]["payload"], synthetic_payload)

        self.a.rmdir()
        direct = self.command("session.move", sessionID=self.sid, directory=str(self.b))
        self.assertIsNone(direct)
        pending = self.command("session.inbox.list", sessionID=self.sid)
        self.assertEqual([item["itemID"] for item in pending], [compact["id"], queued_user, synthetic_id])
        self.assertEqual(pending[-1], synthetic_before)
        records = self.log()
        pending_after_by_id = {item["itemID"]: item for item in pending}
        self.assertEqual(pending_after_by_id[compact["id"]], pending_before_by_id[compact["id"]])
        self.assertEqual(pending_after_by_id[queued_user], pending_before_by_id[queued_user])
        enqueued_after = [
            row for row in records
            if row.get("type") == "session.inbox.enqueued"
            and row.get("data", {}).get("item", {}).get("payload") == synthetic_payload
        ]
        self.assertEqual(enqueued_after, enqueued_before)
        delivered = [row for row in records if row.get("type") == "session.inbox.delivered"]
        moved = [row for row in records if row.get("type") == "session.moved"]
        cancelled = [row for row in records if row.get("type") == "session.inbox.cancelled"]
        self.assertFalse(any(row.get("data", {}).get("inboxID") == move["id"] for row in delivered))
        cancelled_move = [row for row in cancelled if row.get("data", {}).get("inboxID") == move["id"]]
        self.assertEqual(len(cancelled_move), 1)
        self.assertEqual(cancelled_move[0]["data"]["sessionID"], self.sid)
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0]["data"]["location"]["directory"], str(self.b))
        self.assertLess(cancelled_move[0]["durable"]["seq"], moved[0]["durable"]["seq"])
        self.command("session.inbox.cancel", sessionID=self.sid, itemID=synthetic_id)
        self.command("session.inbox.cancel", sessionID=self.sid, itemID=compact["id"])
        self.command("session.resume", sessionID=self.sid)
        self.command("session.awaitIdle", sessionID=self.sid)
        records = self.log()
        delivered = [row for row in records if row.get("type") == "session.inbox.delivered"]
        self.assertEqual([row.get("data", {}).get("inboxID") for row in delivered], [queued_user])
        self.assertIn(cancelled_move[0], records)
        self.assertIn(moved[0], records)
        self.assertEqual(self.command("session.inbox.list", sessionID=self.sid), [])
        self.assertEqual(self.provider.requests[0]["model"], "fixture-B")
        history = self.command("session.history", sessionID=self.sid)
        self.assertEqual(history["location"]["directory"], str(self.b))
        self.assertEqual(json.dumps(history).count(user_marker), 1)

    def test_source_disappearing_during_active_request_moves_to_lexical_alias_and_reopens(self):
        (self.b / "marker.txt").write_text("ONLY_B")
        permission_a = self.root / "permission-A.json"
        permission_b = self.root / "permission-B.json"
        permission_a.write_text(json.dumps({"projectID": "owned-A", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "deny"},
        ]}))
        permission_b.write_text(json.dumps({"projectID": "owned-B", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "allow"},
        ]}))
        self.configure([
            {"directory": str(self.a), "model": "fixture-A", "toolPolicy": "read", "permissionConfig": str(permission_a)},
            {"directory": str(self.b), "model": "fixture-B", "toolPolicy": "read", "permissionConfig": str(permission_b)},
        ])
        self.command("session.create", sessionID=self.sid, location={"directory": str(self.a)})
        alias = self.root / "lexical-B"
        alias.symlink_to(self.b, target_is_directory=True)
        self.provider.hold = threading.Event()
        self.provider.release.clear()
        self.command(
            "session.prompt", sessionID=self.sid, itemID="held-source", text="held before source removal",
            resume=False,
        )
        resumed = {}

        def resume():
            resumed["response"] = self.server.command("session.resume", "resume-source", sessionID=self.sid)

        worker = threading.Thread(target=resume, daemon=True)
        worker.start()
        self.assertTrue(self.provider.hold.wait(10), "provider confirmed the active request")
        self.a.rmdir()
        receipt = self.command("session.move", sessionID=self.sid, directory=str(alias))
        self.assertEqual(receipt["type"], "move")
        self.assertTrue(receipt["id"])
        self.assertEqual(
            [item["itemID"] for item in self.command("session.inbox.list", sessionID=self.sid)],
            [receipt["id"]],
        )
        self.assertEqual(self.current()[0]["directory"], str(self.a))
        self.assertFalse(any(row.get("type") == "session.moved" for row in self.log()))
        self.provider.release.set()
        worker.join(timeout=20)
        self.assertFalse(worker.is_alive(), "active request settled after provider release")
        self.assertEqual(resumed["response"][0], 200)
        self.command("session.awaitIdle", sessionID=self.sid)
        self.assertEqual(self.current()[0]["directory"], str(alias))
        records = self.log()
        self.assertEqual(
            sum(row.get("type") == "session.inbox.delivered" and row.get("data", {}).get("inboxID") == receipt["id"] for row in records),
            1,
        )
        moved = [row for row in records if row.get("type") == "session.moved"]
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0]["data"]["location"]["directory"], str(alias))

        saved_db = self.server.db
        self.server.close()
        alias.unlink()
        self.a.mkdir()
        self.configure(
            entries=[
                {"directory": str(self.a), "model": "fixture-A", "toolPolicy": "read", "permissionConfig": str(permission_a)},
                {"directory": str(self.b), "model": "fixture-B", "toolPolicy": "read", "permissionConfig": str(permission_b)},
            ],
            db=saved_db,
            directory=self.a,
        )
        self.assertEqual(self.current()[0]["directory"], str(alias))
        self.assertFalse(alias.exists())
        self.provider.tool_calls = True
        self.run_prompt("read-after-alias-removal-" + uuid.uuid4().hex)
        self.assertEqual(self.provider.requests[-2]["model"], "fixture-B")
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-B")
        history = self.command("session.history", sessionID=self.sid)
        self.assertEqual(history["location"]["directory"], str(alias))
        tool_results = [message for message in history["messages"] if message.get("role") == "tool"]
        self.assertTrue(any("ONLY_B" in json.dumps(message) for message in tool_results))

    def test_v2_move_cancellation_errors_and_invalid_destinations(self):
        self.server.close()
        profile = self.root / "single-location-profile"
        self.server = fixture.LocationServer(
            self.root, self.provider,
            extra=("--tui-compat", "on", "--restart-recovery", "off"),
            directory=self.a, profile=profile,
        )
        sid = "v2-move-" + uuid.uuid4().hex
        status, created = self.v2("POST", "/api/session", {"id": sid, "location": {"directory": str(self.a)}})
        self.assertEqual(status, 200)
        self.assertEqual(created["data"]["id"], sid)

        status, barrier_response = self.v2("POST", f"/api/session/{sid}/compact", {"id": "v2-move-barrier"})
        self.assertEqual(status, 200)
        barrier_id = barrier_response["data"]["id"]
        self.command("session.awaitIdle", sessionID=sid)
        status, body = self.v2("POST", f"/api/session/{sid}/move", {"directory": str(self.a)})
        self.assertEqual(status, 204)
        self.assertIsNone(body)
        self.command("session.awaitIdle", sessionID=sid)
        inbox_status, inbox = self.v2("GET", f"/api/session/{sid}/inbox")
        self.assertEqual(inbox_status, 200)
        item = next(row for row in inbox["data"] if row["type"] == "move")
        self.assertEqual([row["id"] for row in inbox["data"]], [barrier_id, item["id"]])
        status, body = self.v2("DELETE", f"/api/session/{sid}/inbox/{item['id']}")
        self.assertEqual(status, 204)
        self.assertIsNone(body)
        status, body = self.v2("DELETE", f"/api/session/{sid}/inbox/{item['id']}")
        self.assertEqual(status, 204)
        self.assertIsNone(body)
        self.assertEqual(
            self.v2("PATCH", f"/api/session/{sid}/inbox/{item['id']}", {"delivery": "queue"})[0],
            409,
        )
        self.assertEqual(
            [row["id"] for row in self.v2("GET", f"/api/session/{sid}/inbox")[1]["data"]],
            [barrier_id],
        )
        self.assertEqual(self.v2("DELETE", f"/api/session/{sid}/inbox/{barrier_id}")[0], 204)
        before_status, before = self.v2("GET", f"/api/session/{sid}")
        before_inbox = self.v2("GET", f"/api/session/{sid}/inbox")[1]["data"]
        unserved = self.root / "unserved"
        unserved.mkdir()
        status, _ = self.v2("POST", f"/api/session/{sid}/move", {"directory": str(unserved)})
        self.assertEqual(status, 400)
        self.assertEqual(self.v2("GET", f"/api/session/{sid}")[0], before_status)
        self.assertEqual(self.v2("GET", f"/api/session/{sid}")[1], before)
        self.assertEqual(self.v2("GET", f"/api/session/{sid}/inbox")[1]["data"], before_inbox)
        self.assertEqual(self.v2("POST", "/api/session/unknown-move/move", {"directory": str(self.a)})[0], 404)
