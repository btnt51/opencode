"""Product-level checks for native OpenAI Responses text generation."""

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


class OpenAIResponsesProductTests(unittest.TestCase):
    def test_native_provider_generates_text_without_changing_sessions(self):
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
        receivers = {
            "A": chat_test.ProgrammableReceiver([
                responses_plan("UNIQUE_RESPONSE_ONE"),
                responses_plan("UNIQUE_RESPONSE_TWO"),
                {"status": 302, "body": b"REDIRECT_PRIVATE_CANARY",
                 "headers": {"Location": redirect_origin.url + "/v1/responses"}},
            ]),
            "B": chat_test.ProgrammableReceiver([]),
            "decoy": chat_test.ProgrammableReceiver([]),
        }
        root_bytes = json.dumps({"providers": {
            "fixture-openai": {"settings": {"apiKey": "ROOT_OVERRIDE_CANARY",
                                                "baseURL": receivers["decoy"].url}},
            "fixture-openai-responses": {"settings": {"apiKey": "ROOT_OVERRIDE_CANARY",
                                                         "baseURL": receivers["decoy"].url}},
        }}).encode("utf-8")
        root_file.write_bytes(root_bytes)
        for receiver in (*receivers.values(), redirect_origin):
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers

        synthetic_key = "responses-test-" + uuid.uuid4().hex
        config = {
            "providers": {
                "fixture-openai": {
                    "package": "@opencode/ai/providers/openai",
                    "settings": {"apiKey": synthetic_key, "baseURL": receivers["A"].url,
                                 "transport": "http"},
                    "models": {
                        "alias": {
                            "modelID": "wire-openai-native",
                            "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                            "limit": {"context": 65536, "output": 256},
                            "headers": {"x-native-check": "OPENAI_NATIVE_CANARY"},
                        },
                    },
                },
                "fixture-openai-responses": {
                    "package": "@opencode/ai/providers/openai/responses",
                    "settings": {"apiKey": synthetic_key, "baseURL": receivers["A"].url,
                                 "transport": "http"},
                    "models": {
                        "alias-responses": {
                            "modelID": "wire-responses-native",
                            "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                            "limit": {"context": 65536, "output": 256},
                            "headers": {"x-native-responses-check": "RESPONSES_NATIVE_CANARY"},
                        },
                    },
                },
            },
        }
        config_path = driver.write_external_config(profile, config)
        config_bytes = config_path.read_bytes()
        driver.start_product(profile, config_path)
        _models, agents = driver.wait_receivers_registered(profile, {
            ("fixture-openai", "alias"), ("fixture-openai-responses", "alias-responses")
        }, set())
        agent_ids = [agent.get("id") for agent in agents if isinstance(agent.get("id"), str)]
        self.assertTrue(agent_ids, "no public agent was available for control Session")

        location = driver.location_query(profile["root"])
        session_id = "openai-responses-text-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST", "/api/session?" + location,
            {"id": session_id, "title": "openai-responses-text-control", "agent": agent_ids[0],
             "location": {"directory": str(profile["root"])},
             "model": {"providerID": "fixture-openai", "id": "alias"}}, timeout=10)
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
        for index, (prompt, answer, provider_id, model_id, wire_model, header_name, header_value) in enumerate([
            ("RESPONSES_UNIQUE_PROMPT_ONE", "UNIQUE_RESPONSE_ONE", "fixture-openai", "alias",
             "wire-openai-native", "x-native-check", "OPENAI_NATIVE_CANARY"),
            ("RESPONSES_UNIQUE_PROMPT_TWO", "UNIQUE_RESPONSE_TWO", "fixture-openai-responses",
             "alias-responses", "wire-responses-native", "x-native-responses-check",
             "RESPONSES_NATIVE_CANARY"),
        ]):
            status, _raw, response = driver.request(
                "POST", "/api/experimental/generate/text",
                {"prompt": prompt, "model": {"providerID": provider_id, "id": model_id}}, timeout=10)
            self.assertEqual(status, 200, "stateless text generation status")
            driver.safe_compare({"data": {"text": answer}}, response,
                                "responses-generation-" + str(index), "response")

            record = driver.wait_receiver_request(receivers["A"], index + 1,
                                                 time.monotonic() + 10,
                                                 "responses-generation-" + str(index))
            self.assertTrue(record["completed"].is_set(), "provider response did not complete")
            self.assertEqual(record["method"], "POST")
            self.assertEqual(record["path"], "/v1/responses")
            header = dict(record["headers"])
            self.assertEqual(header.get("authorization"), "Bearer " + synthetic_key)
            self.assertEqual(header.get(header_name), header_value)
            body = record["body"]
            self.assertIsInstance(body, dict, "Responses request body shape")
            self.assertNotIn("messages", body, "Responses request uses input without messages")
            self.assertEqual(body.get("model"), wire_model)
            self.assertTrue(any(
                item.get("role") == "user" and
                any(part.get("type") == "input_text" and part.get("text") == prompt
                    for part in item.get("content", []))
                for item in body.get("input", []) if isinstance(item, dict)
            ), "unique prompt was not sent to Responses API")
            self.assertEqual(len(receivers["A"].requests), index + 1)
            self.assertEqual(len(receivers["B"].requests), 0)
            self.assertEqual(len(receivers["decoy"].requests), 0)

        redirect_status, _redirect_raw, _redirect_response = driver.request(
            "POST", "/api/experimental/generate/text",
            {"prompt": "RESPONSES_REDIRECT_PROBE", "model": {
                "providerID": "fixture-openai-responses", "id": "alias-responses"}},
            timeout=10)
        self.assertNotEqual(redirect_status, 200, "redirected generation unexpectedly succeeded")
        redirect_record = driver.wait_receiver_request(receivers["A"], 3,
                                                      time.monotonic() + 10, "redirect-probe")
        self.assertEqual(redirect_record["path"], "/v1/responses")
        self.assertEqual(redirect_origin.count(), 0, "redirect reached a second origin")
        self.assertEqual(len(receivers["A"].requests), 3)
        self.assertEqual(len(receivers["B"].requests), 0)
        self.assertEqual(len(receivers["decoy"].requests), 0)

        driver.safe_compare(before, snapshot(), "after-stateless-generation", "session-state")
        self.assertEqual(root_file.read_bytes(), root_bytes, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_bytes, "external provider config changed")
        self.assertEqual(redirect_origin.count(), 0, "redirect origin received a request before close")

        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "product exit status")
        self.assertEqual({name: len(records) for name, records in
                          driver.current_product["final_receiver_journal"].items()},
                         {"A": 3, "B": 0, "decoy": 0}, "receiver totals after close")
        self.assertEqual(redirect_origin.count(), 0, "redirect origin received a request before EOF")
        self.assertEqual(root_file.read_bytes(), root_bytes, "ROOT opencode.json changed after close")
        self.assertEqual(config_path.read_bytes(), config_bytes, "external config changed after close")


if __name__ == "__main__":
    unittest.main()
