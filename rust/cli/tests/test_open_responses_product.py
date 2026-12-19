"""Product-level checks for OpenAI-compatible Responses providers."""

import importlib.util
import json
import threading
import time
import unittest
import urllib.parse
import uuid
from pathlib import Path


def load_test_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AssertionError("public test driver could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def responses_plan(answer):
    chat_test = load_test_module(
        "test_openai_chat_product",
        Path(__file__).with_name("test_openai_chat_product.py"),
    )
    frames = [
        {"type": "response.output_item.added", "item": {"type": "message", "id": "msg_1"}},
        {"type": "response.output_text.delta", "item_id": "msg_1", "delta": answer},
        {"type": "response.output_item.done", "item": {"type": "message", "id": "msg_1"}},
        {"type": "response.completed", "response": {"id": "resp_1"}},
    ]
    return {
        "status": 200,
        "body": chat_test.sse_response(frames),
        "headers": {"Content-Type": "text/event-stream; charset=utf-8"},
    }


def raw_sse_plan(body):
    return {
        "status": 200,
        "body": body,
        "headers": {"Content-Type": "text/event-stream; charset=utf-8"},
    }


class OpenResponsesProductTests(unittest.TestCase):
    def test_external_providers_generate_text_and_enforce_stream_limits(self):
        driver_module = load_test_module(
            "test_model_selection",
            Path(__file__).resolve().parents[2] / "e2e/tests/model-selection/test_model_selection.py",
        )
        chat_test = load_test_module(
            "test_openai_chat_product",
            Path(__file__).with_name("test_openai_chat_product.py"),
        )
        driver = driver_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        profile = driver.profile("openai-responses-text")
        root_file = profile["root"] / "opencode.json"
        redirect_origin = chat_test.ProgrammableReceiver([])

        event_canary = "OPEN_RES_EVENT_LIMIT_CANARY"
        event_body = ("data: " + json.dumps({
            "type": "future_event", "detail": event_canary + "x" * 65_600,
        }, separators=(",", ":")) + "\n\n").encode("utf-8")
        self.assertGreater(len(event_body), 65_536)
        self.assertLess(len(event_body), 1_048_576)

        no_lf_canary = "OPEN_RES_NO_LF_LIMIT_CANARY"
        no_lf_body = ("data: " + json.dumps({
            "type": "future_event", "detail": no_lf_canary + "x" * 65_600,
        }, separators=(",", ":"))).encode("utf-8")
        self.assertGreater(len(no_lf_body), 65_536)
        self.assertLess(len(no_lf_body), 1_048_576)

        body_canary = "OPEN_RES_BODY_LIMIT_CANARY"
        body_event = ("data: " + json.dumps({
            "type": "future_event", "detail": body_canary + "x" * 1_100,
        }, separators=(",", ":")) + "\n\n").encode("utf-8")
        self.assertLess(len(body_event), 65_536)
        large_body = body_event * 1_100
        self.assertGreater(len(large_body), 1_048_576)

        text_canary = "OPEN_RES_TEXT_LIMIT_CANARY"
        text_frames = [
            {"type": "response.output_item.added", "item": {"type": "message", "id": "msg_limit"}},
            {"type": "response.output_text.delta", "item_id": "msg_limit",
             "delta": text_canary + "a" * 40_000},
            {"type": "response.output_text.delta", "item_id": "msg_limit",
             "delta": text_canary + "b" * 40_000},
            {"type": "response.completed", "response": {"id": "resp_limit"}},
        ]
        chat_test_module = load_test_module(
            "test_openai_chat_product",
            Path(__file__).with_name("test_openai_chat_product.py"),
        )
        text_body = chat_test_module.sse_response(text_frames)
        self.assertGreater(len(text_frames[1]["delta"] + text_frames[2]["delta"]), 65_536)
        self.assertLess(len(text_body), 1_048_576)

        redirect_canary = "OPEN_RES_REDIRECT_PRIVATE_CANARY"
        receivers = {
            "A": chat_test.ProgrammableReceiver([
                responses_plan("OPEN_RES_UNIQUE_ANSWER_ONE"),
                responses_plan("OPEN_RES_UNIQUE_ANSWER_TWO"),
                raw_sse_plan(event_body),
                responses_plan("AFTER_OPEN_RES_EVENT_LIMIT"),
                raw_sse_plan(no_lf_body),
                responses_plan("AFTER_OPEN_RES_NO_LF_LIMIT"),
                raw_sse_plan(large_body),
                responses_plan("AFTER_OPEN_RES_BODY_LIMIT"),
                raw_sse_plan(text_body),
                responses_plan("AFTER_OPEN_RES_TEXT_LIMIT"),
                {"status": 302, "body": redirect_canary.encode("utf-8"),
                 "headers": {"Location": redirect_origin.url + "/v1/responses"}},
                responses_plan("AFTER_OPEN_RES_REDIRECT"),
            ]),
            "B": chat_test.ProgrammableReceiver([]),
            "decoy": chat_test.ProgrammableReceiver([]),
        }
        root_bytes = json.dumps({"providers": {
            "fixture-open-responses": {"settings": {
                "apiKey": "ROOT_OVERRIDE_CANARY", "baseURL": receivers["decoy"].url,
            }},
            "fixture-open-responses-short": {"settings": {
                "apiKey": "ROOT_OVERRIDE_CANARY", "baseURL": receivers["decoy"].url,
            }},
        }}).encode("utf-8")
        root_file.write_bytes(root_bytes)
        for receiver in (*receivers.values(), redirect_origin):
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers

        synthetic_key = "open-responses-synthetic"
        config = {"providers": {
            "fixture-open-responses": {
                "package": "@opencode/ai/providers/openai-compatible/responses",
                "settings": {"baseURL": receivers["A"].url, "apiKey": synthetic_key,
                             "provider": "neutral-fixture", "transport": "http"},
                "models": {
                    "alias-one": {
                        "modelID": "wire-open-responses-one",
                        "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                        "limit": {"context": 65536, "output": 256},
                        "headers": {"x-open-responses-model": "OPEN_RESPONSES_ONE"},
                    },
                },
            },
            "fixture-open-responses-short": {
                "package": "@opencode/ai/providers/openai-compatible-responses",
                "settings": {"baseURL": receivers["A"].url, "apiKey": synthetic_key,
                             "provider": "neutral-fixture", "transport": "http"},
                "models": {
                    "alias-two": {
                        "modelID": "wire-open-responses-two",
                        "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                        "limit": {"context": 65536, "output": 256},
                        "headers": {"x-open-responses-model": "OPEN_RESPONSES_TWO"},
                    },
                },
            },
        }}
        config_path = driver.write_external_config(profile, config)
        config_bytes = config_path.read_bytes()
        driver.start_product(profile, config_path)
        _models, agents = driver.wait_receivers_registered(profile, {
            ("fixture-open-responses", "alias-one"),
            ("fixture-open-responses-short", "alias-two"),
        }, set())
        agent_ids = [agent.get("id") for agent in agents if isinstance(agent.get("id"), str)]
        self.assertTrue(agent_ids, "no public agent was available for control Session")

        location = driver.location_query(profile["root"])
        session_id = "open-responses-text-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST", "/api/session?" + location,
            {"id": session_id, "title": "open-responses-text-control", "agent": agent_ids[0],
             "location": {"directory": str(profile["root"])},
             "model": {"providerID": "fixture-open-responses", "id": "alias-one"}}, timeout=10)
        self.assertEqual(status, 200, "control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), session_id)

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
            ("OPEN_RES_UNIQUE_PROMPT_ONE", "OPEN_RES_UNIQUE_ANSWER_ONE", None, 200,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("OPEN_RES_UNIQUE_PROMPT_TWO", "OPEN_RES_UNIQUE_ANSWER_TWO", None, 200,
             "fixture-open-responses-short", "alias-two", "wire-open-responses-two", "OPEN_RESPONSES_TWO"),
            ("OPEN_RES_EVENT_LIMIT_PROBE", None, event_canary, 400,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("AFTER_OPEN_RES_EVENT_LIMIT", "AFTER_OPEN_RES_EVENT_LIMIT", None, 200,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("OPEN_RES_NO_LF_LIMIT_PROBE", None, no_lf_canary, 400,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("AFTER_OPEN_RES_NO_LF_LIMIT", "AFTER_OPEN_RES_NO_LF_LIMIT", None, 200,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("OPEN_RES_BODY_LIMIT_PROBE", None, body_canary, 400,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("AFTER_OPEN_RES_BODY_LIMIT", "AFTER_OPEN_RES_BODY_LIMIT", None, 200,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("OPEN_RES_TEXT_LIMIT_PROBE", None, text_canary, 400,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("AFTER_OPEN_RES_TEXT_LIMIT", "AFTER_OPEN_RES_TEXT_LIMIT", None, 200,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("OPEN_RES_REDIRECT_PROBE", None, redirect_canary, None,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
            ("AFTER_OPEN_RES_REDIRECT", "AFTER_OPEN_RES_REDIRECT", None, 200,
             "fixture-open-responses", "alias-one", "wire-open-responses-one", "OPEN_RESPONSES_ONE"),
        ]
        for index, (prompt, answer, canary, expected_status, provider_id, alias,
                    wire_model, model_header) in enumerate(steps):
            status, raw, response = driver.request(
                "POST", "/api/experimental/generate/text",
                {"prompt": prompt, "model": {"providerID": provider_id, "id": alias}}, timeout=10)
            if answer is None:
                if expected_status is None:
                    self.assertNotEqual(status, 200, "redirected generation unexpectedly succeeded")
                else:
                    self.assertEqual(status, expected_status, "over-limit generation HTTP status")
                chat_test.error_response_is_safe(self, raw, canary)
            else:
                self.assertEqual(status, expected_status, "stateless generation status")
                driver.safe_compare({"data": {"text": answer}}, response,
                                    "open-responses-generation-" + str(index), "response")

            record = driver.wait_receiver_request(receivers["A"], index + 1,
                                                 time.monotonic() + 10,
                                                 "open-responses-generation-" + str(index))
            self.assertTrue(record["completed"].is_set(), "provider response did not complete")
            self.assertEqual(record["method"], "POST")
            self.assertEqual(record["path"], "/v1/responses")
            header = dict(record["headers"])
            self.assertEqual(header.get("authorization"), "Bearer " + synthetic_key)
            self.assertEqual(header.get("x-open-responses-model"), model_header)
            body = record["body"]
            self.assertIsInstance(body, dict, "Responses request body shape")
            self.assertEqual(body.get("model"), wire_model)
            self.assertNotIn("messages", body)
            self.assertTrue(any(
                item.get("role") == "user" and any(
                    part.get("type") == "input_text" and part.get("text") == prompt
                    for part in item.get("content", [])
                )
                for item in body.get("input", []) if isinstance(item, dict)
            ), "unique prompt was not sent to Responses API")
            self.assertEqual(len(receivers["A"].requests), index + 1)
            self.assertEqual(len(receivers["B"].requests), 0)
            self.assertEqual(len(receivers["decoy"].requests), 0)
            with redirect_origin.lock:
                redirect_requests = list(redirect_origin.requests)
            self.assertTrue(all(
                value != "Bearer " + synthetic_key
                for request in redirect_requests
                for name, value in request["headers"]
                if name == "authorization"
            ), "synthetic API key crossed to the redirect origin")

        driver.safe_compare(before, snapshot(), "after-stateless-generation", "session-state")
        self.assertEqual(root_file.read_bytes(), root_bytes, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_bytes, "external provider config changed")

        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "product exit status")
        self.assertEqual({name: len(records) for name, records in
                          driver.current_product["final_receiver_journal"].items()},
                         {"A": len(steps), "B": 0, "decoy": 0}, "receiver totals after close")
        self.assertEqual(root_file.read_bytes(), root_bytes, "ROOT opencode.json changed after close")
        self.assertEqual(config_path.read_bytes(), config_bytes,
                         "external provider config changed after close")


if __name__ == "__main__":
    unittest.main()
