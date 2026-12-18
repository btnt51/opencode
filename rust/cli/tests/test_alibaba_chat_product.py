"""Product-level Alibaba Chat text generation checks."""

import importlib.util
import json
import threading
import time
import urllib.parse
import uuid
import unittest
from pathlib import Path


class AlibabaChatProductTests(unittest.TestCase):
    def test_text_generation_uses_alibaba_chat_and_preserves_sessions(self):
        driver_path = Path(__file__).resolve().parents[2] / "e2e/tests/model-selection/test_model_selection.py"
        spec = importlib.util.spec_from_file_location("alibaba_text_model_selection", driver_path)
        self.assertIsNotNone(spec, "public model-selection driver could not be located")
        module = importlib.util.module_from_spec(spec)
        self.assertIsNotNone(spec.loader, "public model-selection driver loader is unavailable")
        spec.loader.exec_module(module)
        provider_test_path = Path(__file__).resolve().with_name("test_openai_chat_product.py")
        provider_spec = importlib.util.spec_from_file_location("alibaba_text_provider_receiver", provider_test_path)
        self.assertIsNotNone(provider_spec, "public provider receiver could not be located")
        provider_module = importlib.util.module_from_spec(provider_spec)
        self.assertIsNotNone(provider_spec.loader, "public provider receiver loader is unavailable")
        provider_spec.loader.exec_module(provider_module)
        driver = module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        profile = driver.profile("alibaba-chat-text")
        root_config = profile["root"] / "opencode.json"
        root_config.write_bytes(b"{}")
        root_config_before = root_config.read_bytes()
        unexpected = {"status": 500, "body": b"unexpected provider request", "headers": {}}
        receivers = {
            "A": provider_module.ProgrammableReceiver([
                provider_module.success_plan("ANSWER"),
                provider_module.success_plan("ANSWER_SECOND"),
            ]),
            "B": provider_module.ProgrammableReceiver([unexpected.copy()]),
            "decoy": provider_module.ProgrammableReceiver([unexpected.copy()]),
        }
        for receiver in receivers.values():
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers
        config = {
            "providers": {
                "fixture-alibaba": {
                    "package": "@opencode/ai/providers/alibaba/chat",
                    "settings": {
                        "apiKey": "public",
                        "baseURL": "http://127.0.0.1:{}{}".format(
                            receivers["A"].server_address[1], "/compatible-mode/v1"
                        ),
                        "enableThinking": False,
                    },
                    "models": {
                        "alias": {
                            "modelID": "wire-alibaba",
                            "limit": {"context": 65536, "output": 256},
                        }
                    },
                }
            }
        }
        config_path = driver.write_external_config(profile, config)
        config_before = config_path.read_bytes()
        driver.start_product(profile, config_path)
        _models, agents = driver.wait_receivers_registered(
            profile, {("fixture-alibaba", "alias")}, set()
        )
        agent_ids = [agent.get("id") for agent in agents if isinstance(agent.get("id"), str)]
        self.assertTrue(agent_ids, "no public agent was available for control Session")

        location = driver.location_query(profile["root"])
        session_id = "alibaba-chat-text-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST",
            "/api/session?" + location,
            {
                "id": session_id,
                "title": "alibaba-chat-text-control",
                "agent": agent_ids[0],
                "location": {"directory": str(profile["root"])},
                "model": {"providerID": "fixture-alibaba", "id": "alias"},
            },
            timeout=10,
        )
        self.assertEqual(status, 200, "control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), session_id, "control Session ID mismatch")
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
        prompts = ["UNIQUE", "UNIQUE_SECOND"]
        answers = ["ANSWER", "ANSWER_SECOND"]
        for index, (prompt, answer) in enumerate(zip(prompts, answers)):
            status, _raw, result = driver.request(
                "POST",
                "/api/experimental/generate/text",
                {"prompt": prompt, "model": {"providerID": "fixture-alibaba", "id": "alias"}},
                timeout=10,
            )
            self.assertEqual(status, 200, "stateless Alibaba generation HTTP status")
            driver.safe_compare({"data": {"text": answer}}, result, "generation-" + str(index), "response")
            record = driver.wait_receiver_request(
                receivers["A"], index + 1, time.monotonic() + 10, "generation-" + str(index)
            )
            self.assertTrue(record["completed"].is_set(), "provider response did not complete")
            self.assertEqual(record["path"], "/compatible-mode/v1/chat/completions", "provider path")
            self.assertEqual(record["method"], "POST", "provider method")
            self.assertEqual(
                [value for name, value in record["headers"] if name == "authorization"],
                ["Bearer public"],
                "provider Authorization header",
            )
            self.assertEqual(
                [value for name, value in record["headers"] if name == "content-type"],
                ["application/json"],
                "provider Content-Type header",
            )
            body = record.get("body")
            self.assertTrue(isinstance(body, dict), "Alibaba Chat body shape")
            self.assertEqual(body.get("model"), "wire-alibaba", "wire model ID")
            self.assertIs(body.get("enable_thinking"), False, "thinking must be disabled")
            self.assertTrue(isinstance(body.get("max_completion_tokens"), int), "output limit field")
            self.assertTrue(body.get("stream"), "Alibaba response was not streamed")
            messages = body.get("messages")
            self.assertTrue(isinstance(messages, list), "Alibaba messages shape")
            self.assertTrue(
                any(
                    isinstance(message, dict)
                    and message.get("role") == "user"
                    and message.get("content") == prompt
                    for message in messages
                ),
                "unique prompt was not sent to Alibaba",
            )
            self.assertEqual(driver.receiver_count(receivers["A"]), index + 1, "Alibaba request count")
            self.assertEqual(driver.receiver_count(receivers["B"]), 0, "request reached receiver B")
            self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "request reached CLI decoy")

        driver.safe_compare(before, snapshot(), "after-stateless-generation", "session-state")
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_before, "external provider config changed")
        self.assertEqual(driver.receiver_count(receivers["A"]), 2, "Alibaba receiver total")
        self.assertEqual(driver.receiver_count(receivers["B"]), 0, "receiver B total")
        self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "decoy receiver total")

        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "product exit status")
        self.assertEqual(
            {name: len(records) for name, records in driver.current_product["final_receiver_journal"].items()},
            {"A": 2, "B": 0, "decoy": 0},
            "receiver totals after close",
        )
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT config changed after close")
        self.assertEqual(config_path.read_bytes(), config_before, "external config changed after close")


if __name__ == "__main__":
    unittest.main()
