"""Product-level checks for native Anthropic Messages text generation."""

import http.server
import importlib.util
import json
import threading
import time
import unittest
import urllib.parse
import uuid
from pathlib import Path


def load_public_drivers(test):
    root = Path(__file__).resolve().parents[2]
    model_path = root / "e2e/tests/model-selection/test_model_selection.py"
    model_spec = importlib.util.spec_from_file_location("model_selection_anthropic_driver", model_path)
    test.assertIsNotNone(model_spec, "public model-selection driver could not be located")
    model_module = importlib.util.module_from_spec(model_spec)
    model_spec.loader.exec_module(model_module)

    provider_path = Path(__file__).resolve().with_name("test_openai_chat_product.py")
    provider_spec = importlib.util.spec_from_file_location("anthropic_messages_provider_driver", provider_path)
    test.assertIsNotNone(provider_spec, "public provider receiver driver could not be located")
    provider_module = importlib.util.module_from_spec(provider_spec)
    provider_spec.loader.exec_module(provider_module)
    return model_module, provider_module


class Receiver(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, plans):
        self.lock = threading.Lock()
        self.plans = list(plans)
        self.requests = []
        self.active_handlers = 0
        super().__init__(("127.0.0.1", 0), Handler)

    @property
    def url(self):
        return "http://127.0.0.1:" + str(self.server_address[1]) + "/v1"


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
            plan = self.server.plans.pop(0) if self.server.plans else {
                "status": 500, "body": b"unexpected provider request", "headers": {},
            }
        try:
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            try:
                body = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                body = None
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
            sent = 0
            while sent < len(plan["body"]):
                try:
                    count = self.connection.send(plan["body"][sent:sent + 16_384])
                except (BrokenPipeError, ConnectionResetError):
                    record["sent_body_bytes"] = sent
                    threshold = plan.get("allow_early_close_after")
                    if threshold is None or sent < threshold:
                        raise
                    record["closed_after_limit"] = True
                    break
                if count <= 0:
                    raise ConnectionResetError("provider client closed response")
                sent += count
            record["sent_body_bytes"] = sent
            record["completed"].set()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


def event_frame(name, data, terminated=True):
    encoded = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    prefix = b"event: " + name.encode("ascii") + b"\ndata: "
    return prefix + encoded + (b"\n\n" if terminated else b"")


def anthropic_sse(frames):
    return b"".join(event_frame(frame["type"], frame) for frame in frames)


def success(answer):
    frames = [
        {"type": "message_start", "message": {"usage": {"input_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": answer}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}},
        {"type": "message_stop"},
    ]
    return {"status": 200, "body": anthropic_sse(frames), "headers": {"Content-Type": "text/event-stream; charset=utf-8"}}


def raw_sse(body, allow_early_close_after=None):
    result = {"status": 200, "body": body, "headers": {"Content-Type": "text/event-stream; charset=utf-8"}}
    if allow_early_close_after is not None:
        result["allow_early_close_after"] = allow_early_close_after
    return result


class AnthropicMessagesProductTests(unittest.TestCase):
    def test_stateless_anthropic_text_limits_recover_without_session_side_effects(self):
        driver_module, provider_module = load_public_drivers(self)
        driver = driver_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)
        profile = driver.profile("anthropic-messages-text")
        root_config = profile["root"] / "opencode.json"
        root_config.write_bytes(b"{}")
        root_config_before = root_config.read_bytes()

        event_marker = "ANTHROPIC_EVENT_LIMIT_CANARY"
        event_data = {"type": "ping", "padding": event_marker + "x" * 65_600}
        event_with_lf = event_frame("ping", event_data)
        event_no_lf = event_frame("ping", event_data, terminated=False)
        no_lf_marker = "ANTHROPIC_NO_LF_CANARY"
        event_no_lf = event_frame("ping", {"type": "ping", "padding": no_lf_marker + "x" * 65_600}, terminated=False)

        body_marker = "ANTHROPIC_BODY_LIMIT_CANARY"
        body_unit = event_frame("ping", {"type": "ping", "padding": body_marker + "x" * 56_000})
        large_body = body_unit * 20
        self.assertGreater(len(event_with_lf), 65_536)
        self.assertGreater(len(event_no_lf), 65_536)
        self.assertLess(len(body_unit), 65_536)
        self.assertGreater(len(large_body), 1_048_576)

        text_marker = "ANTHROPIC_TEXT_LIMIT_CANARY"
        first_text = text_marker + "é" * 16_390
        second_text = "界" * 11_000
        text_frames = [
            {"type": "message_start", "message": {"usage": {"input_tokens": 5}}},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": first_text}},
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": second_text}},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}},
            {"type": "message_stop"},
        ]
        text_body = anthropic_sse(text_frames)
        text_excess_minimum = sum(len(event_frame(frame["type"], frame)) for frame in text_frames[:4])
        self.assertGreater(len((first_text + second_text).encode("utf-8")), 65_536)
        self.assertLess(len(text_body), 1_048_576)
        self.assertTrue(all(len(event_frame(frame["type"], frame)) < 65_536 for frame in text_frames[:4]))

        api_key = "ANTHROPIC_SYNTHETIC_" + uuid.uuid4().hex
        model_header = "ANTHROPIC_MODEL_HEADER_" + uuid.uuid4().hex
        primary = Receiver([
            success("ANTHROPIC_UNIQUE_ANSWER_ONE"),
            success("ANTHROPIC_UNIQUE_ANSWER_TWO"),
            raw_sse(event_with_lf, 65_537), success("AFTER_EVENT_LIMIT"),
            raw_sse(event_no_lf, 65_537), success("AFTER_NO_LF_LIMIT"),
            raw_sse(large_body, 1_048_577), success("AFTER_BODY_LIMIT"),
            raw_sse(text_body, text_excess_minimum), success("AFTER_TEXT_LIMIT"),
        ])
        other = Receiver([])
        decoy = Receiver([])
        receivers = {"A": primary, "B": other, "decoy": decoy}
        for receiver in receivers.values():
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers

        config = {"providers": {"fixture-anthropic": {
            "package": "@opencode/ai/providers/anthropic",
            "settings": {"apiKey": api_key, "baseURL": primary.url, "transport": "http"},
            "models": {"alias": {
                "modelID": "claude-sonnet-4-5",
                "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                "limit": {"context": 200000, "output": 256},
                "headers": {"x-anthropic-profile": model_header},
            }},
        }}}
        config_path = driver.write_external_config(profile, config)
        config_before = config_path.read_bytes()
        driver.start_product(profile, config_path)

        location = driver.location_query(profile["root"])
        model_path = "/api/model?" + location
        agent_path = "/api/agent?" + location
        discovery_deadline = time.monotonic() + 10
        agents = []
        while time.monotonic() < discovery_deadline:
            remaining = discovery_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "model/agent discovery exceeded its shared window")
            models = driver.response_data(driver.get_json(model_path, timeout=min(10, remaining)))
            remaining = discovery_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "model/agent discovery exceeded its shared window")
            agents = driver.response_data(driver.get_json(agent_path, timeout=min(10, remaining)))
            self.assertIsInstance(models, list, "model discovery data shape")
            self.assertIsInstance(agents, list, "agent discovery data shape")
            model_pairs = {(item.get("providerID"), item.get("id")) for item in models if isinstance(item, dict)}
            agent_ids = [item.get("id") for item in agents if isinstance(item, dict) and isinstance(item.get("id"), str)]
            if ("fixture-anthropic", "alias") in model_pairs and agent_ids:
                break
            time.sleep(min(0.03, max(0, discovery_deadline - time.monotonic())))
        else:
            self.fail("provider model and nonempty agents were not discovered within 10 seconds")

        agent_id = next(item["id"] for item in agents if isinstance(item, dict) and isinstance(item.get("id"), str))
        sessions_path = "/api/session?" + location
        control_id = "anthropic-messages-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST", sessions_path,
            {"id": control_id, "title": "anthropic-messages-control", "agent": agent_id,
             "location": {"directory": str(profile["root"])},
             "model": {"providerID": "fixture-anthropic", "id": "alias"}}, timeout=10)
        self.assertEqual(status, 200, "control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), control_id, "control Session ID")

        def snapshot():
            sessions = driver.response_data(driver.get_json(sessions_path))
            records = []
            for session in sessions:
                session_id = urllib.parse.quote(session["id"], safe="")
                detail = driver.response_data(driver.get_json("/api/session/" + session_id + "?" + location))
                messages = driver.response_data(driver.get_json(
                    "/api/session/" + session_id + "/message?order=asc&limit=100&" + location))
                inbox = driver.response_data(driver.get_json(
                    "/api/session/" + session_id + "/inbox?" + location))
                records.append({"listed": session, "session": detail, "messages": messages, "inbox": inbox})
            return {"sessions": sessions, "records": records}

        before = snapshot()
        self.assertTrue(any(item.get("id") == control_id for item in before["sessions"]),
                        "control Session was not present in the state snapshot")
        steps = [
            ("ANTHROPIC_UNIQUE_PROMPT_ONE", "ANTHROPIC_UNIQUE_ANSWER_ONE", None, 200),
            ("ANTHROPIC_UNIQUE_PROMPT_TWO", "ANTHROPIC_UNIQUE_ANSWER_TWO", None, 200),
            ("ANTHROPIC_EVENT_LIMIT_PROBE", None, event_marker, 400),
            ("ANTHROPIC_AFTER_EVENT_LIMIT", "AFTER_EVENT_LIMIT", None, 200),
            ("ANTHROPIC_NO_LF_PROBE", None, no_lf_marker, 400),
            ("ANTHROPIC_AFTER_NO_LF", "AFTER_NO_LF_LIMIT", None, 200),
            ("ANTHROPIC_BODY_LIMIT_PROBE", None, body_marker, 400),
            ("ANTHROPIC_AFTER_BODY_LIMIT", "AFTER_BODY_LIMIT", None, 200),
            ("ANTHROPIC_TEXT_LIMIT_PROBE", None, text_marker, 400),
            ("ANTHROPIC_AFTER_TEXT_LIMIT", "AFTER_TEXT_LIMIT", None, 200),
        ]
        for index, (prompt, answer, marker, expected_status) in enumerate(steps):
            status, raw, response = driver.request(
                "POST", "/api/experimental/generate/text",
                {"model": {"providerID": "fixture-anthropic", "id": "alias"}, "prompt": prompt}, timeout=10)
            self.assertEqual(status, expected_status, "stateless Anthropic status step " + str(index))
            if answer is None:
                provider_module.error_response_is_safe(self, raw, marker)
            else:
                driver.safe_compare({"data": {"text": answer}}, response, "anthropic-" + str(index), "response")
            record = driver.wait_receiver_request(primary, index + 1, time.monotonic() + 10, "anthropic-" + str(index))
            self.assertTrue(record["completed"].is_set(), "Anthropic response was not sent")
            if marker is not None:
                minimum = (1_048_577 if marker == body_marker else
                           text_excess_minimum if marker == text_marker else 65_537)
                self.assertGreaterEqual(record.get("sent_body_bytes", 0), minimum,
                                        "client closed before the public response limit was exceeded")
            self.assertEqual(record["method"], "POST", "Anthropic provider method")
            self.assertEqual(record["path"], "/v1/messages?beta=true", "Anthropic endpoint")
            self.assertEqual([value for name, value in record["headers"] if name == "anthropic-version"],
                             ["2023-06-01"], "Anthropic version header")
            self.assertEqual([value for name, value in record["headers"] if name == "x-api-key"],
                             [api_key], "Anthropic x-api-key")
            self.assertFalse(any(name == "authorization" for name, _ in record["headers"]),
                             "Anthropic request used Authorization")
            self.assertEqual([value for name, value in record["headers"] if name == "x-anthropic-profile"],
                             [model_header], "configured Anthropic model header")
            body = record.get("body")
            self.assertIsInstance(body, dict, "Anthropic request body")
            self.assertEqual(body.get("model"), "claude-sonnet-4-5", "Anthropic wire model ID")
            self.assertEqual(body.get("max_tokens"), 256, "Anthropic technical token budget")
            self.assertIs(body.get("stream"), True, "Anthropic streaming request")
            self.assertNotIn(api_key, json.dumps(body, ensure_ascii=False), "Anthropic key appeared in request body")
            user_messages = [message for message in body.get("messages", [])
                             if isinstance(message, dict) and message.get("role") == "user"]
            self.assertTrue(user_messages, "Anthropic user prompt was not forwarded")
            content = user_messages[-1].get("content")
            if isinstance(content, str):
                user_text = content
            elif isinstance(content, list):
                user_text = "".join(part.get("text", "") for part in content
                                    if isinstance(part, dict) and part.get("type") == "text")
            else:
                user_text = ""
            self.assertEqual(user_text, prompt, "Anthropic user prompt")
            self.assertEqual(len(primary.requests), index + 1, "Anthropic provider request count")
            self.assertEqual(len(other.requests), 0, "request reached another origin")
            self.assertEqual(len(decoy.requests), 0, "request reached CLI decoy origin")

        driver.safe_compare(before, snapshot(), "anthropic-state", "session-history-inbox")
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_before, "trusted external config changed")
        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "Anthropic server exit status")
        self.assertEqual({name: len(records) for name, records in
                          driver.current_product["final_receiver_journal"].items()},
                         {"A": len(steps), "B": 0, "decoy": 0}, "provider request counts after close")
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT config changed after close")
        self.assertEqual(config_path.read_bytes(), config_before, "trusted config changed after close")


if __name__ == "__main__":
    unittest.main()
