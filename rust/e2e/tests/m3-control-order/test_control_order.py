"""Public queue, steer, compaction, and move ordering checks (4-051/4-068)."""

import base64
import importlib.util
import json
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parents[4]
LOCATION_FIXTURE = ROOT / "rust/e2e/tests/m3-location-host/test_location_host.py"
spec = importlib.util.spec_from_file_location("m3_location_public_fixture", LOCATION_FIXTURE)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class ResponsesProvider:
    """Loopback Responses endpoint that records requests and can hold/fail calls."""

    def __init__(self):
        self.requests = []
        self.held = threading.Event()
        self.release = threading.Event()
        self.hold_next = False
        self.hold_compaction = False
        self.fail_compaction = False
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
                row = {"path": self.path, "body": body, "status": None}
                owner.requests.append(row)
                is_compaction = any(
                    item.get("type") == "compaction_trigger"
                    for item in body.get("input", [])
                    if isinstance(item, dict)
                )
                if owner.hold_next or (is_compaction and owner.hold_compaction):
                    owner.hold_next = False
                    owner.held.set()
                    owner.release.wait(12)
                if is_compaction and owner.fail_compaction:
                    row["status"] = 503
                    self.send_response(503)
                    self.send_header("x-should-retry", "false")
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"fixture compaction failure"}}')
                    return
                if is_compaction:
                    result = {"id": "fixture-compaction", "status": "completed", "output": [
                        {"type": "compaction", "id": "fixture-checkpoint", "encrypted_content": "opaque"}
                    ]}
                    events = [{"type": "response.completed", "response": result}]
                else:
                    answer = "ORDER_ANSWER"
                    message = {"id": "fixture-message", "type": "message", "role": "assistant",
                               "status": "completed", "content": [{"type": "output_text", "text": answer, "annotations": []}]}
                    result = {"id": "fixture-response", "status": "completed", "output": [message]}
                    events = [
                        {"type": "response.created", "response": {"id": result["id"], "status": "in_progress"}},
                        {"type": "response.output_item.added", "output_index": 0,
                         "item": {"id": message["id"], "type": "message", "role": "assistant", "status": "in_progress", "content": []}},
                        {"type": "response.content_part.added", "output_index": 0, "content_index": 0,
                         "item_id": message["id"], "part": {"type": "output_text", "text": ""}},
                        {"type": "response.output_text.delta", "output_index": 0, "content_index": 0,
                         "item_id": message["id"], "delta": answer},
                        {"type": "response.output_text.done", "output_index": 0, "content_index": 0,
                         "item_id": message["id"], "text": answer},
                        {"type": "response.content_part.done", "output_index": 0, "content_index": 0,
                         "item_id": message["id"], "part": message["content"][0]},
                        {"type": "response.output_item.done", "output_index": 0, "item": message},
                        {"type": "response.completed", "response": result},
                    ]
                data = b"".join(("data: " + json.dumps(event) + "\n\n").encode() for event in events)
                row["status"] = 200
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()


class ControlOrderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-control-order-")
        self.server = None
        self.addCleanup(self.cleanup_resources)
        self.root = Path(self.temp.name).resolve()
        self.a, self.b = self.root / "A", self.root / "B"
        self.a.mkdir()
        self.b.mkdir()
        self.provider = ResponsesProvider()
        self.sid = "order-" + uuid.uuid4().hex
        self.start_server()
        self.create_session(self.sid, self.a)

    def cleanup_resources(self):
        if hasattr(self, "provider"):
            self.provider.release.set()
        if self.server is not None:
            self.server.close()
        if hasattr(self, "provider"):
            self.provider.close()
        if hasattr(self, "temp"):
            self.temp.cleanup()

    def start_server(self, db=None, profile=None):
        if self.server is not None:
            self.server.close()
            self.server = None
        profile_path = (Path(profile) if profile is not None else self.root / "profile").resolve()
        (profile_path / "home").mkdir(parents=True, exist_ok=True)
        config = fixture.manifest(self.root / "locations.json", [
            {"directory": str(self.a), "model": "fixture-A", "modelRoute": "openai-responses", "toolPolicy": "none"},
            {"directory": str(self.b), "model": "fixture-B", "modelRoute": "openai-responses", "toolPolicy": "none"},
        ])
        self.server = fixture.LocationServer(
            self.root, self.provider, config, extra=("--model-route", "openai-responses", "--instructions", "v2", "--tui-compat", "on", "--restart-recovery", "off"),
            directory=self.a, db=db, profile=profile_path,
        )

    def request(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        auth = base64.b64encode(("opencode:" + self.server.token).encode()).decode()
        req = urllib.request.Request(self.server.base + path, data=data, method=method,
                                     headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=14) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def create_session(self, sid, directory):
        status, response = self.request("POST", "/api/session", {"id": sid, "location": {"directory": str(directory)}})
        self.assertEqual(status, 200)
        self.assertEqual(response["data"]["id"], sid)

    def http_prompt(self, sid, marker, delivery="steer", resume=True, item_id=None):
        return self.request("POST", f"/api/session/{sid}/prompt", {
            "id": item_id or marker.replace(" ", "-"), "text": marker,
            "delivery": delivery, "resume": resume,
        })

    def compact(self, sid, item_id, delivery="queue"):
        return self.request("POST", f"/api/session/{sid}/compact", {"id": self.normalize_id(item_id), "delivery": delivery})

    @staticmethod
    def normalize_id(value):
        return value.replace(" ", "-")

    def move(self, sid, directory, delivery="queue"):
        return self.request("POST", f"/api/session/{sid}/move", {"directory": str(directory), "delivery": delivery})

    def command(self, op, sid, **fields):
        ident = "order-cmd-" + uuid.uuid4().hex
        status, result = self.server.command(op, ident, sessionID=sid, **fields)
        self.assertEqual(status, 200, result)
        self.assertTrue(result.get("ok"), result)
        return result["result"]

    def history(self, sid=None):
        return self.command("session.history", sid or self.sid)

    def idle(self, sid=None):
        return self.command("session.awaitIdle", sid or self.sid)

    def logs(self, sid=None):
        sid = sid or self.sid
        auth = base64.b64encode(("opencode:" + self.server.token).encode()).decode()
        req = urllib.request.Request(self.server.base + f"/api/experimental/session/{sid}/log?follow=false",
                                     headers={"Authorization": "Basic " + auth})
        with urllib.request.urlopen(req, timeout=14) as response:
            return [json.loads(line[6:]) for line in response.read().decode().splitlines() if line.startswith("data: ")]

    def inbox(self, sid=None):
        status, body = self.request("GET", f"/api/session/{sid or self.sid}/inbox")
        self.assertEqual(status, 200)
        return body["data"]

    def calls(self, compaction=None):
        rows = [row for row in self.provider.requests if any(
            item.get("type") == "compaction_trigger" for item in row["body"].get("input", []) if isinstance(item, dict)
        )]
        return rows if compaction is None else [row for row in rows if row["status"] == compaction]

    def await_provider(self, count):
        deadline = time.monotonic() + 10
        while len(self.provider.requests) < count and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertGreaterEqual(len(self.provider.requests), count)

    def start_hold(self, marker="held ordinary request"):
        self.provider.release.clear()
        self.provider.held.clear()
        self.provider.hold_next = True
        status, _ = self.http_prompt(self.sid, marker)
        self.assertEqual(status, 200)
        self.assertTrue(self.provider.held.wait(10), "provider observed held request")

    def release_and_idle(self, sid=None):
        self.provider.release.set()
        self.idle(sid)

    def assert_user_order(self, sid, markers):
        history = self.history(sid)
        texts = [message.get("content", "") for message in history.get("messages", []) if message.get("role") == "user"]
        indexes = [next(index for index, text in enumerate(texts) if marker in text) for marker in markers]
        self.assertEqual(indexes, sorted(indexes))
        for marker in markers:
            self.assertEqual(sum(marker in text for text in texts), 1)

    def test_OR_D01_steers_precede_queued_items_at_held_boundary(self):
        self.start_hold("OR-D01 root")
        queued = ["OR-D01 Q1", "OR-D01 Q2"]
        steered = ["OR-D01 S1", "OR-D01 S2"]
        for marker in queued:
            self.assertEqual(self.http_prompt(self.sid, marker, "queue", False)[0], 200)
        for marker in steered:
            self.assertEqual(self.http_prompt(self.sid, marker, "steer", False)[0], 200)
        self.assertEqual([item["id"] for item in self.inbox()], [marker.replace(" ", "-") for marker in queued + steered])
        self.assertEqual(len(self.provider.requests), 1)
        self.release_and_idle()
        sent = [json.dumps(row["body"].get("input", [])) for row in self.provider.requests[1:]]
        s1_index = next(i for i, request in enumerate(sent) if "OR-D01 S1" in request)
        s2_index = next(i for i, request in enumerate(sent) if "OR-D01 S2" in request)
        self.assertLessEqual(s1_index, s2_index)
        for index in {s1_index, s2_index}:
            self.assertNotIn("OR-D01 Q1", sent[index])
            self.assertNotIn("OR-D01 Q2", sent[index])
        if s1_index == s2_index:
            self.assertLess(sent[s1_index].index("OR-D01 S1"), sent[s1_index].index("OR-D01 S2"))
        else:
            self.assertLess(s1_index, s2_index)
        self.assert_user_order(self.sid, steered + queued)
        self.assertEqual(self.inbox(), [])

    def test_OR_D02_one_queued_item_per_delivery_then_steer_precedes_next(self):
        q1, q2, steer = "OR-D02 Q1", "OR-D02 Q2", "OR-D02 S"
        self.assertEqual(self.http_prompt(self.sid, q1, "queue", False)[0], 200)
        self.assertEqual(self.http_prompt(self.sid, q2, "queue", False)[0], 200)
        self.provider.release.clear()
        self.provider.held.clear()
        self.provider.hold_next = True
        resumed = {}
        worker = threading.Thread(target=lambda: resumed.setdefault("result", self.command("session.resume", self.sid)), daemon=True)
        worker.start()
        self.assertTrue(self.provider.held.wait(10), "provider held first queued request")
        first = json.dumps(self.provider.requests[-1]["body"].get("input", []))
        self.assertIn(q1, first)
        self.assertNotIn(q2, first)
        self.assertEqual([row.get("id") for row in self.inbox()], [q2.replace(" ", "-")])
        self.assertEqual(self.http_prompt(self.sid, steer, "steer", False)[0], 200)
        self.assertEqual([row.get("id") for row in self.inbox()], [q2.replace(" ", "-"), steer.replace(" ", "-")])
        self.provider.release.set()
        worker.join(timeout=14)
        self.assertFalse(worker.is_alive())
        self.idle()
        sent = [json.dumps(row["body"].get("input", [])) for row in self.provider.requests]
        self.assertLess(next(i for i, value in enumerate(sent) if steer in value), next(i for i, value in enumerate(sent) if q2 in value))
        self.assert_user_order(self.sid, [q1, steer, q2])
        self.assertEqual(self.inbox(), [])

    def test_OR_D03_steer_precedes_queued_compaction_then_queued_user(self):
        self.assertEqual(self.http_prompt(self.sid, "OR-D03 prior context")[0], 200)
        self.idle()
        self.start_hold("OR-D03 ordinary root")
        control = "OR-D03 C"
        self.assertEqual(self.compact(self.sid, control, "queue")[0], 200)
        self.assertEqual(self.http_prompt(self.sid, "OR-D03 S", "steer", False)[0], 200)
        self.assertEqual(self.http_prompt(self.sid, "OR-D03 Q", "queue", False)[0], 200)
        self.provider.release.set()
        self.idle()
        events = self.logs()
        starts = [event for event in events if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == self.normalize_id(control)]
        self.assertEqual(len(starts), 1)
        terminal = next(event for event in events if event.get("type") == "session.compaction.ended" and event.get("durable", {}).get("seq", 0) > starts[0].get("durable", {}).get("seq", 0))
        history = self.history()["messages"]
        texts = [message.get("content", "") for message in history if message.get("role") == "user"]
        self.assertLess(next(i for i, text in enumerate(texts) if "OR-D03 S" in text), next(i for i, text in enumerate(texts) if "OR-D03 Q" in text))
        delivered = [event for event in events if event.get("type") == "session.inbox.delivered"]
        s_delivery = next(event for event in delivered if event.get("data", {}).get("inboxID") == "OR-D03-S")
        q_delivery = next(event for event in delivered if event.get("data", {}).get("inboxID") == "OR-D03-Q")
        self.assertLess(s_delivery.get("durable", {}).get("seq", 0), terminal.get("durable", {}).get("seq", 0))
        self.assertLess(terminal.get("durable", {}).get("seq", 0), q_delivery.get("durable", {}).get("seq", 0))
        self.assertEqual(len(self.calls(200)), 1)
        wire = json.dumps(self.calls(200)[0]["body"].get("input", []))
        self.assertNotIn("OR-D03 Q", wire)
        self.assertEqual(self.inbox(), [])
        self.assertGreater(terminal.get("durable", {}).get("seq", 0), starts[0].get("durable", {}).get("seq", 0))

    def test_OR_D03_compaction_failure_and_pending_cancel_do_not_discard_work(self):
        self.assertEqual(self.http_prompt(self.sid, "OR-D03 failure prior context")[0], 200)
        self.idle()
        self.start_hold("OR-D03 failure root")
        control = "OR-D03 cancelled compaction"
        self.assertEqual(self.compact(self.sid, control, "queue")[0], 200)
        self.assertEqual(self.http_prompt(self.sid, "OR-D03 retained work", "queue", False)[0], 200)
        self.assertEqual(self.request("DELETE", f"/api/session/{self.sid}/inbox/{self.normalize_id(control)}")[0], 204)
        self.provider.release.set()
        self.idle()
        self.assertEqual(self.calls(), [])
        texts = [message.get("content", "") for message in self.history()["messages"] if message.get("role") == "user"]
        self.assertEqual(sum("OR-D03 retained work" in text for text in texts), 1)
        self.assertEqual(self.inbox(), [])

        self.provider.fail_compaction = True
        self.start_hold("OR-D03 failed control root")
        failed_control = "OR-D03 failed compaction"
        self.assertEqual(self.compact(self.sid, failed_control, "queue")[0], 200)
        self.assertEqual(self.http_prompt(self.sid, "OR-D03 work after failure", "queue", False)[0], 200)
        self.provider.release.set()
        self.idle()
        self.assertEqual(len([row for row in self.calls(503)]), 1)
        failed = [event for event in self.logs() if event.get("type") == "session.compaction.failed" and event.get("data", {}).get("inputID") == self.normalize_id(failed_control)]
        self.assertEqual(len(failed), 1)
        texts = [message.get("content", "") for message in self.history()["messages"] if message.get("role") == "user"]
        self.assertEqual(sum("OR-D03 work after failure" in text for text in texts), 1)
        delivered = [event for event in self.logs() if event.get("type") == "session.inbox.delivered"]
        q_delivery = next(event for event in delivered if event.get("data", {}).get("inboxID") == "OR-D03-work-after-failure")
        self.assertLess(failed[0].get("durable", {}).get("seq", 0), q_delivery.get("durable", {}).get("seq", 0))
        self.assertEqual(self.inbox(), [])

    def test_CPY_R01_steered_compaction_is_silent_for_new_steers(self):
        for placement in ("before", "between", "after"):
            if placement != "before":
                self.provider.release.set()
                self.server.close()
                self.provider.held.clear()
                self.provider.release.clear()
                self.provider.requests.clear()
                self.server = None
                self.sid = "order-" + uuid.uuid4().hex
                self.start_server(db=self.root / f"profile-{placement}" / "state.sqlite", profile=self.root / f"profile-{placement}")
                self.create_session(self.sid, self.a)
            self.assertEqual(self.http_prompt(self.sid, f"CPY-R01 prior {placement}")[0], 200)
            self.idle()
            self.start_hold(f"CPY-R01 root {placement}")
            c, s1, s2 = (f"CPY-R01 {placement} C", f"CPY-R01 {placement} S1", f"CPY-R01 {placement} S2")
            if placement == "before":
                self.assertEqual(self.compact(self.sid, c, "steer")[0], 200)
                self.assertEqual(self.http_prompt(self.sid, s1, "steer", False)[0], 200)
                self.assertEqual(self.http_prompt(self.sid, s2, "steer", False)[0], 200)
            elif placement == "between":
                self.assertEqual(self.http_prompt(self.sid, s1, "steer", False)[0], 200)
                self.assertEqual(self.compact(self.sid, c, "steer")[0], 200)
                self.assertEqual(self.http_prompt(self.sid, s2, "steer", False)[0], 200)
            else:
                self.assertEqual(self.http_prompt(self.sid, s1, "steer", False)[0], 200)
                self.assertEqual(self.http_prompt(self.sid, s2, "steer", False)[0], 200)
                self.assertEqual(self.compact(self.sid, c, "steer")[0], 200)
            self.provider.release.set()
            self.idle()
            self.assertEqual(len([row for row in self.calls() if row["status"] == 200]), 1)
            wire = json.dumps(self.calls(200)[0]["body"].get("input", []))
            self.assertNotIn(s1, wire)
            self.assertNotIn(s2, wire)
            self.assert_user_order(self.sid, [s1, s2])
            events = self.logs()
            starts = [event for event in events if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == self.normalize_id(c)]
            self.assertEqual(len(starts), 1)
            terminals = [event for event in events if event.get("type") in ("session.compaction.ended", "session.compaction.failed") and event.get("durable", {}).get("seq", 0) > starts[0].get("durable", {}).get("seq", 0)]
            self.assertEqual(len(terminals), 1)
            self.assertEqual(terminals[0].get("type"), "session.compaction.ended")
            self.assertEqual(self.inbox(), [])

    def test_CPY_R02_move_and_compaction_follow_steered_order_across_locations(self):
        scenarios = (
            ("CPY-R02 move-first", ("steer", "move", "compact", "steer"), ["fixture-A", "fixture-B", "fixture-B"]),
            ("CPY-R02 compact-first", ("compact", "steer", "steer", "move"), ["fixture-A", "fixture-A", "fixture-A"]),
        )
        for label, sequence, _models in scenarios:
            if label.endswith("compact-first"):
                self.provider.release.set()
                self.server.close()
                self.provider.requests.clear()
                self.provider.held.clear()
                self.provider.release.clear()
                self.server = None
                self.sid = "order-" + uuid.uuid4().hex
                self.start_server(db=self.root / "profile-compact-first" / "state.sqlite", profile=self.root / "profile-compact-first")
                self.create_session(self.sid, self.a)
            self.assertEqual(self.http_prompt(self.sid, label + " prior")[0], 200)
            self.idle()
            self.start_hold(label + " held root")
            steer_markers = [label + " S1", label + " S2"]
            ids = {"steer": iter(steer_markers), "compact": label + " C"}
            for kind in sequence:
                if kind == "steer":
                    self.assertEqual(self.http_prompt(self.sid, next(ids["steer"]), "steer", False)[0], 200)
                elif kind == "move":
                    self.assertEqual(self.move(self.sid, self.b, "steer")[0], 204)
                else:
                    self.assertEqual(self.compact(self.sid, ids["compact"], "steer")[0], 200)
            self.provider.release.set()
            self.idle()
            calls = self.provider.requests
            compact_calls = self.calls(200)
            self.assertEqual(len(compact_calls), 1)
            starts = [event for event in self.logs() if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == self.normalize_id(ids["compact"])]
            self.assertEqual(len(starts), 1)
            terminals = [event for event in self.logs() if event.get("type") in ("session.compaction.ended", "session.compaction.failed") and event.get("durable", {}).get("seq", 0) > starts[0].get("durable", {}).get("seq", 0)]
            self.assertEqual(len(terminals), 1)
            self.assertEqual(terminals[0].get("type"), "session.compaction.ended")
            terminal = terminals[0]
            model_order = [row["body"].get("model") for row in calls]
            request_inputs = [json.dumps(row["body"].get("input", [])) for row in calls]
            s1_index = next(index for index, value in enumerate(request_inputs) if steer_markers[0] in value)
            s2_index = next(index for index, value in enumerate(request_inputs) if steer_markers[1] in value)
            combined_wire = json.dumps(request_inputs)
            compact_index = next(index for index, row in enumerate(calls) if any(
                item.get("type") == "compaction_trigger" for item in row["body"].get("input", []) if isinstance(item, dict)
            ))
            move_events = [event for event in self.logs() if event.get("type") == "session.moved"]
            self.assertEqual(len(move_events), 1)
            if label.endswith("move-first"):
                self.assertLess(s1_index, compact_index)
                self.assertLess(compact_index, s2_index)
                self.assertEqual(model_order[s1_index], "fixture-A")
                self.assertEqual(compact_calls[0]["body"].get("model"), "fixture-B")
                self.assertEqual(model_order[s2_index], "fixture-B")
                self.assertLess(move_events[0].get("durable", {}).get("seq", 0), starts[0].get("durable", {}).get("seq", 0))
                self.assertGreater(move_events[0].get("durable", {}).get("seq", 0), 0)
                delivered = [event for event in self.logs() if event.get("type") == "session.inbox.delivered"]
                self.assertLess(next(event["durable"]["seq"] for event in delivered if event.get("data", {}).get("inboxID") == steer_markers[0].replace(" ", "-")), move_events[0]["durable"]["seq"])
                self.assertLess(move_events[0]["durable"]["seq"], starts[0]["durable"]["seq"])
                self.assertLess(terminal["durable"]["seq"], next(event["durable"]["seq"] for event in delivered if event.get("data", {}).get("inboxID") == steer_markers[1].replace(" ", "-")))
                self.assertEqual(self.history()["location"]["directory"], str(self.b))
            else:
                self.assertLess(compact_index, s1_index)
                self.assertLessEqual(s1_index, s2_index)
                self.assertLess(combined_wire.index(steer_markers[0]), combined_wire.index(steer_markers[1]))
                self.assertEqual(compact_calls[0]["body"].get("model"), "fixture-A")
                self.assertEqual(model_order[s1_index], "fixture-A")
                self.assertEqual(model_order[s2_index], "fixture-A")
                self.assertGreater(move_events[0].get("durable", {}).get("seq", 0), starts[0].get("durable", {}).get("seq", 0))
                delivered = [event for event in self.logs() if event.get("type") == "session.inbox.delivered"]
                self.assertLess(terminal["durable"]["seq"], next(event["durable"]["seq"] for event in delivered if event.get("data", {}).get("inboxID") == steer_markers[0].replace(" ", "-")))
                self.assertLess(next(event["durable"]["seq"] for event in delivered if event.get("data", {}).get("inboxID") == steer_markers[1].replace(" ", "-")), move_events[0]["durable"]["seq"])
                self.assertEqual(self.history()["location"]["directory"], str(self.b))
            self.assertEqual(self.inbox(), [])

    def test_CPY_R03_pending_items_drain_without_extra_resume(self):
        self.assertEqual(self.http_prompt(self.sid, "CPY-R03 prior context")[0], 200)
        self.idle()
        self.start_hold("CPY-R03 held work")
        c, s1, s2 = "CPY-R03 C", "CPY-R03 S1", "CPY-R03 S2"
        self.assertEqual(self.compact(self.sid, c, "steer")[0], 200)
        self.assertEqual(self.http_prompt(self.sid, s1, "steer", False)[0], 200)
        self.assertEqual(self.http_prompt(self.sid, s2, "steer", False)[0], 200)
        before = len(self.provider.requests)
        self.provider.release.set()
        self.idle()
        self.assertGreater(len(self.provider.requests), before)
        self.assertEqual(self.inbox(), [])
        history = self.history()["messages"]
        for marker in (s1, s2):
            self.assertEqual(sum(message.get("role") == "user" and marker in message.get("content", "") for message in history), 1)
        events = self.logs()
        starts = [event for event in events if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == self.normalize_id(c)]
        self.assertEqual(len(starts), 1)
        self.assertEqual(len([event for event in events if event.get("type") == "session.compaction.ended" and event.get("durable", {}).get("seq", 0) > starts[0].get("durable", {}).get("seq", 0)]), 1)
        self.assertEqual(self.history()["location"]["directory"], str(self.a))

    def test_OR_D04_update_or_cancel_pending_item_and_settlement_survives_reopen(self):
        self.assertEqual(self.http_prompt(self.sid, "OR-D04 prior context")[0], 200)
        self.idle()
        self.start_hold("OR-D04 held work")
        control = "OR-D04 settled compaction"
        self.assertEqual(self.compact(self.sid, control, "queue")[0], 200)
        changed = "OR-D04 changed to steer"
        self.assertEqual(self.http_prompt(self.sid, changed, "queue", False)[0], 200)
        pending = self.inbox()
        user = next(row for row in pending if row.get("type") == "user")
        self.assertEqual(self.request("PATCH", f"/api/session/{self.sid}/inbox/{user['id']}", {"delivery": "steer"})[0], 204)
        cancelled = "OR-D04 cancelled marker"
        status, receipt = self.http_prompt(self.sid, cancelled, "queue", False)
        self.assertEqual(status, 200)
        cancel_id = receipt["data"]["id"]
        self.assertEqual(self.request("DELETE", f"/api/session/{self.sid}/inbox/{cancel_id}")[0], 204)
        db, profile = self.server.db, self.server.profile
        self.provider.release.set()
        self.idle()
        self.assertEqual(self.inbox(), [])
        self.assertEqual(len([row for row in self.calls() if row["status"] == 200]), 1)
        all_wire = json.dumps([row["body"] for row in self.provider.requests])
        self.assertNotIn(cancelled, all_wire)
        self.assert_user_order(self.sid, [changed])
        events_before = self.logs()
        delivered_before = [event for event in events_before if event.get("type") == "session.inbox.delivered"]
        changed_deliveries = [event for event in delivered_before if event.get("data", {}).get("inboxID") == user["id"]]
        self.assertEqual(len(changed_deliveries), 1)
        expected_user_ids = {
            self.normalize_id("OR-D04 prior context"),
            self.normalize_id("OR-D04 held work"),
            user["id"],
        }
        delivered_user_ids = [event.get("data", {}).get("inboxID") for event in delivered_before if event.get("data", {}).get("inboxID") in expected_user_ids]
        self.assertCountEqual(delivered_user_ids, expected_user_ids)
        self.assertNotIn(cancel_id, delivered_user_ids)
        starts = [event for event in events_before if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == self.normalize_id(control)]
        self.assertEqual(len(starts), 1)
        terminals = [event for event in events_before if event.get("type") in ("session.compaction.ended", "session.compaction.failed") and event.get("durable", {}).get("seq", 0) > starts[0].get("durable", {}).get("seq", 0)]
        self.assertEqual(len(terminals), 1)
        self.assertEqual(terminals[0].get("type"), "session.compaction.ended")
        self.assertLess(changed_deliveries[0].get("durable", {}).get("seq", 0), starts[0].get("durable", {}).get("seq", 0))
        changed_request = next(index for index, row in enumerate(self.provider.requests) if changed in json.dumps(row["body"].get("input", [])))
        compaction_request = next(index for index, row in enumerate(self.provider.requests) if any(item.get("type") == "compaction_trigger" for item in row["body"].get("input", []) if isinstance(item, dict)))
        self.assertLess(changed_request, compaction_request)
        compaction_count = len(self.calls())
        terminal_count = len(terminals)
        history_before = self.history()
        self.server.close()
        self.server = None
        self.start_server(db=db, profile=profile)
        self.assertEqual(self.history(), history_before)
        self.assertEqual(self.inbox(), [])
        self.assertEqual(len(self.calls()), compaction_count)
        reopened_events = self.logs()
        reopened_delivered = [event for event in reopened_events if event.get("type") == "session.inbox.delivered" and event.get("data", {}).get("inboxID") == user["id"]]
        self.assertEqual(len(reopened_delivered), 1)
        reopened_user_ids = [event.get("data", {}).get("inboxID") for event in reopened_events if event.get("type") == "session.inbox.delivered" and event.get("data", {}).get("inboxID") in expected_user_ids]
        self.assertCountEqual(reopened_user_ids, delivered_user_ids)
        reopened_starts = [event for event in reopened_events if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == self.normalize_id(control)]
        self.assertEqual(len(reopened_starts), 1)
        reopened_terminals = [event for event in reopened_events if event.get("type") in ("session.compaction.ended", "session.compaction.failed") and event.get("durable", {}).get("seq", 0) > reopened_starts[0].get("durable", {}).get("seq", 0)]
        self.assertEqual(len(reopened_terminals), terminal_count)
        self.assertEqual(reopened_terminals[0].get("type"), "session.compaction.ended")
        self.command("session.resume", self.sid)
        self.idle()
        self.assertEqual(len(self.calls()), compaction_count)
        resumed_events = self.logs()
        self.assertEqual(len([event for event in resumed_events if event.get("type") == "session.inbox.delivered" and event.get("data", {}).get("inboxID") == user["id"]]), 1)
        resumed_user_ids = [event.get("data", {}).get("inboxID") for event in resumed_events if event.get("type") == "session.inbox.delivered" and event.get("data", {}).get("inboxID") in expected_user_ids]
        self.assertCountEqual(resumed_user_ids, delivered_user_ids)
        resumed_starts = [event for event in resumed_events if event.get("type") == "session.compaction.started" and event.get("data", {}).get("inputID") == self.normalize_id(control)]
        self.assertEqual(len(resumed_starts), 1)
        resumed_terminals = [event for event in resumed_events if event.get("type") in ("session.compaction.ended", "session.compaction.failed") and event.get("durable", {}).get("seq", 0) > resumed_starts[0].get("durable", {}).get("seq", 0)]
        self.assertEqual(len(resumed_terminals), terminal_count)
        self.assertEqual(resumed_terminals[0].get("type"), "session.compaction.ended")


if __name__ == "__main__":
    unittest.main()
