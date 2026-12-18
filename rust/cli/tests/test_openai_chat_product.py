"""Product-level checks for native OpenAI chat text generation."""

import http.server
import importlib.util
import json
import threading
import time
import unittest
import urllib.parse
import uuid
from pathlib import Path


def sse_response(frames):
    chunks = []
    for frame in frames:
        if frame == "[DONE]":
            chunks.append(b"data: [DONE]\n\n")
        else:
            chunks.append(b"data: " + json.dumps(frame, separators=(",", ":"),
                                                   ensure_ascii=False).encode("utf-8") + b"\n\n")
    return b"".join(chunks)


class ProgrammableReceiver(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, plans):
        self.lock = threading.Lock()
        self.plans = list(plans)
        self.requests = []
        self.active_handlers = 0
        super().__init__(("127.0.0.1", 0), ProgrammableHandler)

    @property
    def url(self):
        return "http://127.0.0.1:" + str(self.server_address[1]) + "/v1"

    def count(self):
        with self.lock:
            return len(self.requests)


class ProgrammableHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def do_PUT(self):
        self.respond()

    def do_PATCH(self):
        self.respond()

    def do_DELETE(self):
        self.respond()

    def do_OPTIONS(self):
        self.respond()

    def do_HEAD(self):
        self.respond()

    def do_TRACE(self):
        self.respond()

    def respond(self):
        with self.server.lock:
            self.server.active_handlers += 1
            plan = self.server.plans.pop(0) if self.server.plans else {
                "status": 500, "body": b"unexpected provider request", "headers": {},
            }
        try:
            raw_body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            body = json.loads(raw_body) if raw_body else None
            record = {
                "method": self.command,
                "path": self.path,
                "headers": [(name.lower(), value) for name, value in self.headers.items()],
                "body": body,
                "completed": threading.Event(),
            }
            with self.server.lock:
                self.server.requests.append(record)
            self.send_response(plan["status"])
            for name, value in plan.get("headers", {}).items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(plan["body"])))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(plan["body"])
                self.wfile.flush()
            record["completed"].set()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


def success_plan(answer):
    return {"status": 200, "body": sse_response([
        {"choices": [{"index": 0, "delta": {"role": "assistant", "content": answer},
                      "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        "[DONE]",
    ]), "headers": {"Content-Type": "text/event-stream; charset=utf-8"}}


def raw_sse_plan(body):
    return {"status": 200, "body": body.encode("utf-8"),
            "headers": {"Content-Type": "text/event-stream; charset=utf-8"}}


def error_response_is_safe(test, raw, marker):
    if marker.encode("utf-8") in raw:
        test.fail("provider payload appeared in generation error")
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        test.fail("generation error response was not JSON")
    if not isinstance(value, dict):
        test.fail("generation error response was not a JSON object")


class OpenAIChatTextProductTests(unittest.TestCase):
    def test_native_provider_generates_text_without_changing_sessions(self):
        driver_path = Path(__file__).resolve().parents[2] / "e2e/tests/model-selection/test_model_selection.py"
        spec = importlib.util.spec_from_file_location("test_model_selection", driver_path)
        self.assertIsNotNone(spec, "public model-selection driver could not be located")
        driver_module = importlib.util.module_from_spec(spec)
        self.assertIsNotNone(spec.loader, "public model-selection driver loader is unavailable")
        spec.loader.exec_module(driver_module)
        driver = driver_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        profile = driver.profile("openai-chat-text")
        root_file = profile["root"] / "opencode.json"
        root_file.write_bytes(b"{}")
        root_bytes = root_file.read_bytes()

        event_canary = "EVENT_LIMIT_CANARY"
        event_frame = {"choices": [{"index": 0, "delta": {"content": "ok"}, "finish_reason": None}],
                       "padding": event_canary + "x" * 65_600}
        event_body = ("data: " + json.dumps(event_frame, separators=(",", ":")) + "\n\n")
        self.assertGreater(len(event_body.encode("utf-8")), 65_536)
        self.assertLess(len(event_body.encode("utf-8")), 1_048_576)

        no_lf_canary = "NO_LF_LIMIT_CANARY"
        no_lf_frame = {"choices": [], "padding": no_lf_canary + "x" * 65_600}
        no_lf_body = "data: " + json.dumps(no_lf_frame, separators=(",", ":"))
        self.assertGreater(len(no_lf_body.encode("utf-8")), 65_536)
        self.assertLess(len(no_lf_body.encode("utf-8")), 1_048_576)

        body_canary = "BODY_LIMIT_CANARY"
        body_frame = {"choices": [], "padding": body_canary + "x" * 56_000}
        body_event = "data: " + json.dumps(body_frame, separators=(",", ":")) + "\n\n"
        large_body = body_event * 19 + "data: [DONE]\n\n"
        self.assertGreater(len(large_body.encode("utf-8")), 1_048_576)
        self.assertLess(len(body_event.encode("utf-8")), 65_536)

        text_canary = "TEXT_LIMIT_CANARY"
        first_delta = text_canary + "é" * 16_390
        second_delta = text_canary + "界" * 10_950
        self.assertGreater(len((first_delta + second_delta).encode("utf-8")), 65_536)
        text_body = sse_response([
            {"choices": [{"index": 0, "delta": {"content": first_delta}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"content": second_delta}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            "[DONE]",
        ])
        self.assertLess(len(text_body), 1_048_576)
        text_events = sse_response([
            {"choices": [{"index": 0, "delta": {"content": first_delta}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"content": second_delta}, "finish_reason": None}]},
        ]).split(b"\n\n")
        self.assertTrue(all(len(event) < 65_536 for event in text_events if event))

        second_origin = ProgrammableReceiver([])
        redirect_canary = "REDIRECT_PRIVATE_CANARY"
        plans = [
            success_plan("OWN_MODEL_ANSWER"),
            success_plan("OWN_MODEL_ANSWER_SECOND"),
            raw_sse_plan(event_body),
            success_plan("AFTER_EVENT_LIMIT_ANSWER"),
            raw_sse_plan(no_lf_body),
            success_plan("AFTER_NO_LF_ANSWER"),
            raw_sse_plan(large_body),
            success_plan("AFTER_BODY_LIMIT_ANSWER"),
            raw_sse_plan(text_body.decode("utf-8")),
            success_plan("AFTER_TEXT_LIMIT_ANSWER"),
            {"status": 302, "body": redirect_canary.encode("utf-8"),
             "headers": {"Location": second_origin.url + "/chat/completions"}},
            success_plan("AFTER_REDIRECT_ANSWER"),
        ]
        primary = ProgrammableReceiver(plans)
        receiver_specs = {
            "A": primary,
            "B": driver_module.Receiver("B"),
            "decoy": driver_module.Receiver("decoy"),
        }
        for receiver in (*receiver_specs.values(), second_origin):
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        receivers = receiver_specs
        driver.current_receivers = receiver_specs

        config = {
            "providers": {
                "fixture-native": {
                    "package": "@opencode/ai/providers/openai/chat",
                    "settings": {"apiKey": "public", "baseURL": receivers["A"].url,
                                 "transport": "http"},
                    "models": {
                        "alias": {
                            "modelID": "wire-native",
                            "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                            "limit": {"context": 65536, "output": 256},
                            "headers": {"x-native-check": "OWN_CANARY"},
                        },
                    },
                },
            },
        }
        config_path = driver.write_external_config(profile, config)
        config_bytes = config_path.read_bytes()
        driver.start_product(profile, config_path)
        _models, agents = driver.wait_receivers_registered(
            profile, {("fixture-native", "alias")}, set())
        agent_ids = [agent.get("id") for agent in agents if isinstance(agent.get("id"), str)]
        self.assertTrue(agent_ids, "no public agent was available for control Session")

        location = driver.location_query(profile["root"])
        session_id = "openai-chat-text-control-" + uuid.uuid4().hex
        created_status, _raw, created = driver.request(
            "POST", "/api/session?" + location,
            {"id": session_id, "title": "openai-chat-text-control", "agent": agent_ids[0],
             "location": {"directory": str(profile["root"])},
             "model": {"providerID": "fixture-native", "id": "alias"}}, timeout=10)
        self.assertEqual(created_status, 200, "control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), session_id,
                         "control Session ID mismatch")

        encoded_id = urllib.parse.quote(session_id, safe="")
        session_path = "/api/session/" + encoded_id + "?" + location
        messages_path = "/api/session/" + encoded_id + "/message?order=asc&limit=100&" + location
        inbox_path = "/api/session/" + encoded_id + "/inbox?" + location
        sessions_path = "/api/session?" + location

        def snapshot():
            return {
                "session": driver.response_data(driver.get_json(session_path)),
                "messages": driver.response_data(driver.get_json(messages_path)),
                "inbox": driver.response_data(driver.get_json(inbox_path)),
                "sessions": driver.response_data(driver.get_json(sessions_path)),
            }

        before = snapshot()
        steps = [
            ("OWN_UNIQUE_TEXT", "OWN_MODEL_ANSWER", None, 200),
            ("OWN_UNIQUE_TEXT_SECOND", "OWN_MODEL_ANSWER_SECOND", None, 200),
            ("EVENT_LIMIT_PROBE", None, event_canary, 400),
            ("AFTER_EVENT_LIMIT", "AFTER_EVENT_LIMIT_ANSWER", None, 200),
            ("NO_LF_LIMIT_PROBE", None, no_lf_canary, 400),
            ("AFTER_NO_LF", "AFTER_NO_LF_ANSWER", None, 200),
            ("BODY_LIMIT_PROBE", None, body_canary, 400),
            ("AFTER_BODY_LIMIT", "AFTER_BODY_LIMIT_ANSWER", None, 200),
            ("TEXT_LIMIT_PROBE", None, text_canary, 400),
            ("AFTER_TEXT_LIMIT", "AFTER_TEXT_LIMIT_ANSWER", None, 200),
            ("REDIRECT_PROBE", None, redirect_canary, None),
            ("AFTER_REDIRECT", "AFTER_REDIRECT_ANSWER", None, 200),
        ]
        for index, (prompt, answer, canary, expected_status) in enumerate(steps):
            status, _raw, response = driver.request(
                "POST", "/api/experimental/generate/text",
                {"prompt": prompt, "model": {"providerID": "fixture-native", "id": "alias"}}, timeout=10)
            if answer is None:
                if expected_status is None:
                    self.assertNotEqual(status, 200, "redirected generation unexpectedly succeeded")
                else:
                    self.assertEqual(status, expected_status, "over-limit generation HTTP status")
                error_response_is_safe(self, _raw, canary)
            else:
                self.assertEqual(status, expected_status, "stateless text generation HTTP status")
                driver.safe_compare({"data": {"text": answer}}, response,
                                    "generation-" + str(index), "response")
            record = driver.wait_receiver_request(receivers["A"], index + 1,
                                                 time.monotonic() + 10,
                                                 "generation-" + str(index))
            self.assertTrue(record["completed"].is_set(), "model response did not complete")
            self.assertEqual(record["method"], "POST", "provider method")
            self.assertEqual(record["path"], "/v1/chat/completions", "model request path")
            authorization = [value for name, value in record["headers"] if name == "authorization"]
            self.assertEqual(authorization, ["Bearer public"], "provider Authorization header")
            custom_headers = [value for name, value in record["headers"] if name == "x-native-check"]
            self.assertEqual(custom_headers, ["OWN_CANARY"], "provider custom header")
            body = record.get("body")
            self.assertTrue(isinstance(body, dict), "chat completion body shape")
            self.assertEqual(body.get("model"), "wire-native", "wire model ID")
            self.assertIs(body.get("stream"), True, "chat response was not streamed")
            messages = body.get("messages")
            self.assertTrue(isinstance(messages, list), "chat messages shape")
            self.assertTrue(any(isinstance(message, dict) and message.get("role") == "user"
                                and message.get("content") == prompt for message in messages),
                            "unique prompt was not sent to the model")
            self.assertEqual(driver.receiver_count(receivers["A"]), index + 1,
                             "local provider request count")
            self.assertEqual(driver.receiver_count(receivers["B"]), 0, "request reached receiver B")
            self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "request reached CLI decoy")
            self.assertEqual(second_origin.count(), 0, "redirect reached second origin")

        driver.safe_compare(before, snapshot(), "after-stateless-generation", "session-state")
        self.assertEqual(driver.receiver_count(receivers["A"]), len(steps), "native receiver total")
        self.assertEqual(driver.receiver_count(receivers["B"]), 0, "receiver B total")
        self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "decoy receiver total")
        self.assertEqual(second_origin.count(), 0, "second origin received a request before close")
        self.assertEqual(root_file.read_bytes(), root_bytes, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_bytes, "external provider config changed")

        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "product exit status")
        self.assertEqual({name: len(records) for name, records in
                          driver.current_product["final_receiver_journal"].items()},
                         {"A": len(steps), "B": 0, "decoy": 0}, "receiver totals after close")
        self.assertEqual(second_origin.count(), 0, "second origin received a request before EOF")
        self.assertEqual(root_file.read_bytes(), root_bytes, "ROOT opencode.json changed after close")
        self.assertEqual(config_path.read_bytes(), config_bytes, "external provider config changed after close")


if __name__ == "__main__":
    unittest.main()
