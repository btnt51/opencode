"""Public product checks for OpenRouter's OpenAI-compatible chat route."""

import base64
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
    spec = importlib.util.spec_from_file_location("model_selection_public_driver", model_path)
    test.assertIsNotNone(spec)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    chat_path = root / "cli/tests/test_openai_chat_product.py"
    chat_spec = importlib.util.spec_from_file_location("openai_chat_public_driver", chat_path)
    test.assertIsNotNone(chat_spec)
    chat_module = importlib.util.module_from_spec(chat_spec)
    chat_spec.loader.exec_module(chat_module)
    return module, chat_module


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
        return "http://127.0.0.1:" + str(self.server_address[1]) + "/api/v1"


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
                "headers": [(key.lower(), value) for key, value in self.headers.items()],
                "body": body,
                "completed": threading.Event(),
            }
            with self.server.lock:
                self.server.requests.append(record)
            self.send_response(plan["status"])
            for key, value in plan.get("headers", {}).items():
                self.send_header(key, value)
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
                    record["early_close_after_limit"] = True
                    break
                if count <= 0:
                    raise ConnectionResetError("provider client closed response")
                sent += count
            record["sent_body_bytes"] = sent
            record["completed"].set()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


def success(answer):
    value = {
        "choices": [{"index": 0, "delta": {"role": "assistant", "content": answer}, "finish_reason": None}],
    }
    finish = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
    body = b"".join(b"data: " + json.dumps(frame, separators=(",", ":")).encode() + b"\n\n"
                    for frame in (value, finish)) + b"data: [DONE]\n\n"
    return {"status": 200, "body": body, "headers": {"Content-Type": "text/event-stream"}}


def raw_event(body, allow_early_close_after=None):
    result = {"status": 200, "body": body, "headers": {"Content-Type": "text/event-stream"}}
    if allow_early_close_after is not None:
        result["allow_early_close_after"] = allow_early_close_after
    return result


class OpenRouterChatProductTests(unittest.TestCase):
    def test_stateless_text_uses_openrouter_and_recovers_from_all_stream_limits(self):
        model_driver, chat_driver = load_public_drivers(self)
        driver = model_driver.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)
        profile = driver.profile("openrouter-chat-text")
        root_config = profile["root"] / "opencode.json"
        root_config.write_bytes(b"{}")
        root_snapshot = root_config.read_bytes()

        event_marker = "OR_EVENT_LIMIT_CANARY"
        event = b'data: ' + json.dumps({"choices": [], "padding": event_marker + "x" * 65_600},
                                        separators=(",", ":")).encode() + b"\n\n"
        event_no_lf_marker = "OR_NO_LF_CANARY"
        event_no_lf = b'data: ' + json.dumps({"choices": [], "padding": event_no_lf_marker + "x" * 65_600},
                                              separators=(",", ":")).encode()
        body_marker = "OR_BODY_LIMIT_CANARY"
        body_event = b'data: ' + json.dumps({"choices": [], "padding": body_marker + "x" * 56_000},
                                             separators=(",", ":")).encode() + b"\n\n"
        large_body = body_event * 20 + b"data: [DONE]\n\n"
        text_marker = "OR_TEXT_LIMIT_CANARY"
        large_text = text_marker + "é" * 16_390
        text_frames = [
            {"choices": [{"index": 0, "delta": {"content": large_text}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"content": "界" * 11_000}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        text_events = b"".join(b"data: " + json.dumps(frame, separators=(",", ":"), ensure_ascii=False).encode() + b"\n\n"
                               for frame in text_frames[:2])
        text_body = text_events + b"data: " + json.dumps(text_frames[2], separators=(",", ":")).encode() + b"\n\n" + b"data: [DONE]\n\n"
        text_excess_minimum = len(text_events)
        self.assertGreater(len(event), 65_536)
        self.assertGreater(len(event_no_lf), 65_536)
        self.assertGreater(len(large_body), 1_048_576)
        self.assertLess(len(body_event), 65_536)
        self.assertGreater(len((large_text + "界" * 11_000).encode()), 65_536)
        self.assertLess(len(text_body), 1_048_576)

        secret = "OPENROUTER_SYNTHETIC_KEY_" + uuid.uuid4().hex
        custom_header = "OPENROUTER_HEADER_" + uuid.uuid4().hex
        primary = Receiver([
            success("OPENROUTER_ANSWER_ONE"),
            success("OPENROUTER_ANSWER_TWO"),
            raw_event(event, 65_537), success("RECOVER_EVENT"),
            raw_event(event_no_lf, 65_537), success("RECOVER_NO_LF"),
            raw_event(large_body, 1_048_577), success("RECOVER_BODY"),
            raw_event(text_body, text_excess_minimum), success("RECOVER_TEXT"),
        ])
        other = Receiver([])
        decoy = Receiver([])
        receivers = {"A": primary, "B": other, "decoy": decoy}
        for receiver in receivers.values():
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers

        config = {"providers": {"fixture-openrouter": {
            "package": "@opencode/ai/providers/openrouter",
            "settings": {"apiKey": secret, "baseURL": primary.url, "transport": "http"},
            "models": {"alias": {
                "modelID": "anthropic/claude-sonnet-4.6",
                "capabilities": {"tools": False, "input": ["text"], "output": ["text"],
                                 "promptCacheKey": True},
                "limit": {"context": 200000, "output": 256},
                "headers": {"x-openrouter-check": custom_header},
            }},
        }}}
        config_path = driver.write_external_config(profile, config)
        config_snapshot = config_path.read_bytes()
        driver.start_product(profile, config_path)
        discovery_deadline = time.monotonic() + 10
        model_path = "/api/model?" + driver.location_query(profile["root"])
        agent_path = "/api/agent?" + driver.location_query(profile["root"])
        agents = []
        while time.monotonic() < discovery_deadline:
            remaining = discovery_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "model/agent discovery exceeded its shared window")
            models_response = driver.get_json(model_path, timeout=min(10, remaining))
            remaining = discovery_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "model/agent discovery exceeded its shared window")
            agents_response = driver.get_json(agent_path, timeout=min(10, remaining))
            models = driver.response_data(models_response)
            agents = driver.response_data(agents_response)
            self.assertIsInstance(models, list, "model discovery data shape")
            self.assertIsInstance(agents, list, "agent discovery data shape")
            model_pairs = {(item.get("providerID"), item.get("id")) for item in models if isinstance(item, dict)}
            agent_ids = [item.get("id") for item in agents
                         if isinstance(item, dict) and isinstance(item.get("id"), str)]
            if ("fixture-openrouter", "alias") in model_pairs and agent_ids:
                break
            time.sleep(min(0.03, max(0, discovery_deadline - time.monotonic())))
        else:
            self.fail("provider model and nonempty agents were not discovered within 10 seconds")
        agent_ids = [agent.get("id") for agent in agents if isinstance(agent.get("id"), str)]
        self.assertTrue(agent_ids, "no public agent was available for control Session")
        location = driver.location_query(profile["root"])
        sessions_path = "/api/session?" + location
        control_id = "openrouter-chat-text-control-" + uuid.uuid4().hex
        created_status, _created_raw, created = driver.request(
            "POST", sessions_path,
            {"id": control_id, "title": "openrouter-chat-text-control", "agent": agent_ids[0],
             "location": {"directory": str(profile["root"])},
             "model": {"providerID": "fixture-openrouter", "id": "alias"}}, timeout=10)
        self.assertEqual(created_status, 200, "control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), control_id, "control Session ID")
        before_sessions = driver.response_data(driver.get_json(sessions_path))

        def all_session_state():
            sessions = driver.response_data(driver.get_json(sessions_path))
            result = []
            for session in sessions:
                session_id = urllib.parse.quote(session["id"], safe="")
                suffix = "?" + location
                messages = driver.response_data(driver.get_json("/api/session/" + session_id + "/message?order=asc&limit=100&" + location))
                inbox = driver.response_data(driver.get_json("/api/session/" + session_id + "/inbox" + suffix))
                result.append({"session": session, "messages": messages, "inbox": inbox})
            return result

        before = all_session_state()
        steps = [
            ("OR_UNIQUE_PROMPT_ONE", "OPENROUTER_ANSWER_ONE", None, 200),
            ("OR_UNIQUE_PROMPT_TWO", "OPENROUTER_ANSWER_TWO", None, 200),
            ("OR_EVENT_LIMIT_PROBE", None, event_marker, 400),
            ("OR_AFTER_EVENT_LIMIT", "RECOVER_EVENT", None, 200),
            ("OR_NO_LF_PROBE", None, event_no_lf_marker, 400),
            ("OR_AFTER_NO_LF", "RECOVER_NO_LF", None, 200),
            ("OR_BODY_LIMIT_PROBE", None, body_marker, 400),
            ("OR_AFTER_BODY_LIMIT", "RECOVER_BODY", None, 200),
            ("OR_TEXT_LIMIT_PROBE", None, text_marker, 400),
            ("OR_AFTER_TEXT_LIMIT", "RECOVER_TEXT", None, 200),
        ]
        for index, (prompt, answer, marker, expected_status) in enumerate(steps):
            status, raw, response = driver.request(
                "POST", "/api/experimental/generate/text",
                {"model": {"providerID": "fixture-openrouter", "id": "alias"}, "prompt": prompt}, timeout=10)
            self.assertEqual(status, expected_status, "stateless generation status at step " + str(index))
            if answer is None:
                chat_driver.error_response_is_safe(self, raw, marker)
            else:
                driver.safe_compare({"data": {"text": answer}}, response, "success-" + str(index), "response")
            record = driver.wait_receiver_request(primary, index + 1, time.monotonic() + 10, "request-" + str(index))
            self.assertTrue(record["completed"].is_set(), "provider response did not complete")
            if marker is not None:
                minimum = (1_048_577 if marker == body_marker else
                           text_excess_minimum if marker == text_marker else 65_537)
                self.assertGreaterEqual(record.get("sent_body_bytes", 0), minimum,
                                        "provider closed oversized response before the public limit was exceeded")
            self.assertEqual(record["method"], "POST", "provider method")
            self.assertEqual(record["path"], "/api/v1/chat/completions", "OpenRouter path")
            authorization = [value for name, value in record["headers"] if name == "authorization"]
            self.assertEqual(authorization, ["Bearer " + secret], "OpenRouter authorization")
            self.assertEqual([value for name, value in record["headers"] if name == "x-openrouter-check"],
                             [custom_header], "provider model header")
            self.assertIsInstance(record["body"], dict, "provider request body")
            self.assertEqual(record["body"].get("model"), "anthropic/claude-sonnet-4.6", "provider model ID")
            self.assertIs(record["body"].get("stream"), True, "OpenRouter request streaming")
            self.assertNotIn(secret, json.dumps(record["body"], ensure_ascii=False), "provider key appeared in request body")
            self.assertEqual(record["body"].get("usage"), {"include": True}, "OpenRouter usage option")
            user_messages = [message for message in record["body"].get("messages", [])
                             if isinstance(message, dict) and message.get("role") == "user"]
            self.assertTrue(user_messages, "user prompt was not forwarded")
            user_content = user_messages[-1].get("content")
            if isinstance(user_content, str):
                user_text = user_content
            elif isinstance(user_content, list):
                user_text = "".join(part.get("text", "") for part in user_content
                                    if isinstance(part, dict) and part.get("type") == "text")
            else:
                user_text = ""
            self.assertEqual(user_text, prompt, "user prompt text")
            if index < 2:
                self.assertEqual(user_messages, [{"role": "user", "content": [
                    {"type": "text", "text": prompt, "cache_control": {"type": "ephemeral"}}
                ]}], "Claude user content cache shape")
            self.assertEqual(len(primary.requests), index + 1, "unexpected OpenRouter request count")
            self.assertEqual(len(other.requests), 0, "request reached unrelated origin")
            self.assertEqual(len(decoy.requests), 0, "request reached CLI decoy origin")

        self.assertEqual(driver.response_data(driver.get_json(sessions_path)), before_sessions,
                         "stateless calls changed the Session list")
        driver.safe_compare(before, all_session_state(), "session-state", "state")
        self.assertEqual(root_config.read_bytes(), root_snapshot, "ROOT config changed")
        self.assertEqual(config_path.read_bytes(), config_snapshot, "external trusted config changed")
        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "server exit code")
        self.assertEqual(len(primary.requests), len(steps), "OpenRouter requests after close")
        self.assertEqual(len(other.requests), 0, "unrelated origin received a request")
        self.assertEqual(len(decoy.requests), 0, "CLI decoy received a request")
        self.assertEqual(root_config.read_bytes(), root_snapshot, "ROOT config changed after close")
        self.assertEqual(config_path.read_bytes(), config_snapshot, "external config changed after close")


if __name__ == "__main__":
    unittest.main()
