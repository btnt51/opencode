"""Product-level checks for Alibaba Messages text generation."""

import importlib.util
import json
import threading
import time
import urllib.parse
import uuid
from pathlib import Path
import unittest


def load_public_drivers(test):
    product_path = Path(__file__).resolve().with_name("test_anthropic_messages_product.py")
    product_spec = importlib.util.spec_from_file_location("anthropic_messages_public_driver", product_path)
    test.assertIsNotNone(product_spec, "public Anthropic Messages driver could not be located")
    product_module = importlib.util.module_from_spec(product_spec)
    test.assertIsNotNone(product_spec.loader, "public Anthropic Messages driver loader is unavailable")
    product_spec.loader.exec_module(product_module)
    model_module, error_module = product_module.load_public_drivers(test)
    return product_module, model_module, error_module


class AlibabaMessagesProductTests(unittest.TestCase):
    def test_external_provider_two_generations_limits_recover_and_preserve_session_state(self):
        product_module, model_module, error_module = load_public_drivers(self)
        driver = model_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)
        profile = driver.profile("alibaba-messages-text")
        root_config = profile["root"] / "opencode.json"
        root_config.write_bytes(b"{}")
        root_config_before = root_config.read_bytes()

        event_marker = "ALIBABA_EVENT_LIMIT_CANARY"
        event_with_lf = product_module.event_frame(
            "ping", {"type": "ping", "padding": event_marker + "x" * 65_600}
        )
        no_lf_marker = "ALIBABA_NO_LF_CANARY"
        event_without_lf = product_module.event_frame(
            "ping", {"type": "ping", "padding": no_lf_marker + "x" * 65_600}, terminated=False
        )
        body_marker = "ALIBABA_BODY_LIMIT_CANARY"
        body_unit = product_module.event_frame(
            "ping", {"type": "ping", "padding": body_marker + "x" * 56_000}
        )
        large_body = body_unit * 20
        self.assertGreater(len(event_with_lf), 65_536)
        self.assertGreater(len(event_without_lf), 65_536)
        self.assertLess(len(body_unit), 65_536)
        self.assertGreater(len(large_body), 1_048_576)

        text_marker = "ALIBABA_TEXT_LIMIT_CANARY"
        first_text = text_marker + "é" * 16_390
        second_text = "界" * 11_000
        text_frames = [
            {"type": "message_start", "message": {"usage": {"input_tokens": 5}}},
            {"type": "content_block_start", "index": 0,
             "content_block": {"type": "text", "text": ""}},
            {"type": "content_block_delta", "index": 0,
             "delta": {"type": "text_delta", "text": first_text}},
            {"type": "content_block_delta", "index": 0,
             "delta": {"type": "text_delta", "text": second_text}},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"},
             "usage": {"output_tokens": 1}},
            {"type": "message_stop"},
        ]
        text_body = product_module.anthropic_sse(text_frames)
        text_excess_minimum = sum(
            len(product_module.event_frame(frame["type"], frame)) for frame in text_frames[:4]
        )
        self.assertGreater(len((first_text + second_text).encode("utf-8")), 65_536)
        self.assertLess(len(text_body), 1_048_576)
        self.assertTrue(
            all(len(product_module.event_frame(frame["type"], frame)) < 65_536
                for frame in text_frames[:4]),
            "individual public text-limit frames fit below the event limit",
        )

        api_key = "ALIBABA_SYNTHETIC_" + uuid.uuid4().hex
        model_header = "ALIBABA_MODEL_HEADER_" + uuid.uuid4().hex
        responses = [
            product_module.success("UNIQUE_RESPONSE_ONE"),
            product_module.success("UNIQUE_RESPONSE_TWO"),
            product_module.raw_sse(event_with_lf, 65_537),
            product_module.success("AFTER_EVENT_LIMIT"),
            product_module.raw_sse(event_without_lf, 65_537),
            product_module.success("AFTER_NO_LF_LIMIT"),
            product_module.raw_sse(large_body, 1_048_577),
            product_module.success("AFTER_BODY_LIMIT"),
            product_module.raw_sse(text_body, text_excess_minimum),
            product_module.success("AFTER_TEXT_LIMIT"),
        ]
        primary = product_module.Receiver(responses)
        other = product_module.Receiver([])
        decoy = product_module.Receiver([])
        receivers = {"A": primary, "B": other, "decoy": decoy}
        for receiver in receivers.values():
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers

        base_url = "http://127.0.0.1:" + str(primary.server_address[1]) + "/apps/anthropic/v1"
        config = {"providers": {"fixture-alibaba-messages": {
            "package": "@opencode/ai/providers/alibaba/messages",
            "settings": {"apiKey": api_key, "baseURL": base_url, "transport": "http"},
            "models": {"alias": {
                "modelID": "qwen3.7-plus",
                "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                "limit": {"context": 200000, "output": 256},
                "headers": {"x-alibaba-profile": model_header},
            }},
        }}}
        config_path = driver.write_external_config(profile, config)
        config_before = config_path.read_bytes()
        driver.start_product(profile, config_path)

        location = driver.location_query(profile["root"])
        deadline = time.monotonic() + 10
        models = []
        agents = []
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "Alibaba model/agent discovery exceeded its shared window")
            models_response = driver.get_json("/api/model?" + location, timeout=min(10, remaining))
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "Alibaba model/agent discovery exceeded its shared window")
            agents_response = driver.get_json("/api/agent?" + location, timeout=min(10, remaining))
            models = driver.response_data(models_response)
            agents = driver.response_data(agents_response)
            self.assertIsInstance(models, list, "Alibaba model catalog data shape")
            self.assertIsInstance(agents, list, "Alibaba agent catalog data shape")
            model_pairs = {(item.get("providerID"), item.get("id")) for item in models
                           if isinstance(item, dict)}
            agent_ids = [item.get("id") for item in agents
                         if isinstance(item, dict) and isinstance(item.get("id"), str)]
            if ("fixture-alibaba-messages", "alias") in model_pairs and agent_ids:
                break
            time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        else:
            self.fail("Alibaba provider model and nonempty agents were not discovered within ten seconds")

        agent_id = agent_ids[0]
        sessions_path = "/api/session?" + location
        control_id = "alibaba-messages-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST", sessions_path,
            {"id": control_id, "title": "alibaba-messages-control", "agent": agent_id,
             "location": {"directory": str(profile["root"])},
             "model": {"providerID": "fixture-alibaba-messages", "id": "alias"}},
            timeout=10,
        )
        self.assertEqual(status, 200, "Alibaba control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), control_id,
                         "Alibaba control Session ID")

        def snapshot():
            sessions = driver.response_data(driver.get_json(sessions_path))
            records = []
            for session in sessions:
                session_id = urllib.parse.quote(session["id"], safe="")
                detail = driver.response_data(driver.get_json(
                    "/api/session/" + session_id + "?" + location))
                messages = driver.response_data(driver.get_json(
                    "/api/session/" + session_id + "/message?order=asc&limit=100&" + location))
                inbox = driver.response_data(driver.get_json(
                    "/api/session/" + session_id + "/inbox?" + location))
                records.append({"listed": session, "session": detail,
                                "messages": messages, "inbox": inbox})
            return {"sessions": sessions, "records": records}

        before = snapshot()
        self.assertTrue(any(item.get("id") == control_id for item in before["sessions"]),
                        "control Session was absent from initial state snapshot")
        steps = [
            ("UNIQUE_PROMPT_ONE", "UNIQUE_RESPONSE_ONE", None, 200),
            ("UNIQUE_PROMPT_TWO", "UNIQUE_RESPONSE_TWO", None, 200),
            ("ALIBABA_EVENT_LIMIT_PROBE", None, event_marker, 400),
            ("ALIBABA_AFTER_EVENT_LIMIT", "AFTER_EVENT_LIMIT", None, 200),
            ("ALIBABA_NO_LF_PROBE", None, no_lf_marker, 400),
            ("ALIBABA_AFTER_NO_LF", "AFTER_NO_LF_LIMIT", None, 200),
            ("ALIBABA_BODY_LIMIT_PROBE", None, body_marker, 400),
            ("ALIBABA_AFTER_BODY_LIMIT", "AFTER_BODY_LIMIT", None, 200),
            ("ALIBABA_TEXT_LIMIT_PROBE", None, text_marker, 400),
            ("ALIBABA_AFTER_TEXT_LIMIT", "AFTER_TEXT_LIMIT", None, 200),
        ]
        for index, (prompt, answer, marker, expected_status) in enumerate(steps):
            status, raw, response = driver.request(
                "POST", "/api/experimental/generate/text",
                {"model": {"providerID": "fixture-alibaba-messages", "id": "alias"},
                 "prompt": prompt},
                timeout=10,
            )
            self.assertEqual(status, expected_status, "Alibaba generation status step " + str(index))
            if answer is None:
                error_module.error_response_is_safe(self, raw, marker)
            else:
                driver.safe_compare({"data": {"text": answer}}, response,
                                    "alibaba-" + str(index), "response")
            record = driver.wait_receiver_request(
                primary, index + 1, time.monotonic() + 10, "alibaba-" + str(index))
            self.assertTrue(record["completed"].is_set(), "Alibaba response was not fully sent")
            if marker is not None:
                minimum = (1_048_577 if marker == body_marker else
                           text_excess_minimum if marker == text_marker else 65_537)
                self.assertGreaterEqual(record.get("sent_body_bytes", 0), minimum,
                                        "Alibaba client closed before the response crossed its limit")
            self.assertEqual(record["method"], "POST", "Alibaba provider method")
            self.assertEqual(record["path"], "/apps/anthropic/v1/messages", "Alibaba endpoint")
            headers = record["headers"]
            self.assertEqual([value for name, value in headers if name == "anthropic-version"],
                             ["2023-06-01"], "Alibaba Anthropic version header")
            self.assertEqual([value for name, value in headers if name == "authorization"],
                             ["Bearer " + api_key], "Alibaba Bearer authorization")
            self.assertFalse(any(name == "x-api-key" for name, _ in headers),
                             "Alibaba request used x-api-key")
            self.assertEqual([value for name, value in headers if name == "x-alibaba-profile"],
                             [model_header], "configured Alibaba model header")
            body = record.get("body")
            self.assertIsInstance(body, dict, "Alibaba request body")
            self.assertEqual(body.get("model"), "qwen3.7-plus", "Alibaba wire model ID")
            self.assertNotIn(api_key, json.dumps(body, ensure_ascii=False),
                             "Alibaba key appeared in request body")
            user_messages = [message for message in body.get("messages", [])
                             if isinstance(message, dict) and message.get("role") == "user"]
            self.assertTrue(user_messages, "Alibaba user prompt was not forwarded")
            content = user_messages[-1].get("content")
            if isinstance(content, str):
                user_text = content
            elif isinstance(content, list):
                user_text = "".join(part.get("text", "") for part in content
                                    if isinstance(part, dict) and part.get("type") == "text")
            else:
                user_text = ""
            self.assertEqual(user_text, prompt, "Alibaba user prompt")
            self.assertEqual(len(primary.requests), index + 1, "Alibaba provider request count")
            self.assertEqual(len(other.requests), 0, "request reached another provider origin")
            self.assertEqual(len(decoy.requests), 0, "request reached CLI decoy origin")

        driver.safe_compare(before, snapshot(), "alibaba-state", "session-history-inbox")
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_before, "trusted external config changed")
        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "Alibaba server exit status")
        self.assertEqual({name: len(records) for name, records in
                          driver.current_product["final_receiver_journal"].items()},
                         {"A": len(steps), "B": 0, "decoy": 0},
                         "provider request counts after close")
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT config changed after close")
        self.assertEqual(config_path.read_bytes(), config_before, "trusted config changed after close")


if __name__ == "__main__":
    unittest.main()
