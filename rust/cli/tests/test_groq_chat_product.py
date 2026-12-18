"""Product-level Groq Chat text generation checks."""

import importlib.util
import threading
import time
import urllib.parse
import uuid
import unittest
from pathlib import Path


class GroqChatProductTests(unittest.TestCase):
    def test_text_generation_uses_groq_route_and_preserves_sessions(self):
        driver_path = Path(__file__).resolve().parents[2] / "e2e/tests/model-selection/test_model_selection.py"
        spec = importlib.util.spec_from_file_location("groq_text_model_selection", driver_path)
        self.assertIsNotNone(spec, "public model-selection driver could not be located")
        driver_module = importlib.util.module_from_spec(spec)
        self.assertIsNotNone(spec.loader, "public model-selection driver loader is unavailable")
        spec.loader.exec_module(driver_module)

        provider_test_path = Path(__file__).resolve().with_name("test_openai_chat_product.py")
        provider_spec = importlib.util.spec_from_file_location("groq_text_provider_receiver", provider_test_path)
        self.assertIsNotNone(provider_spec, "public provider receiver could not be located")
        provider_module = importlib.util.module_from_spec(provider_spec)
        self.assertIsNotNone(provider_spec.loader, "public provider receiver loader is unavailable")
        provider_spec.loader.exec_module(provider_module)

        driver = driver_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)
        profile = driver.profile("groq-chat-text")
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
                "fixture-groq": {
                    "package": "@opencode/ai/providers/groq",
                    "settings": {
                        "apiKey": "public",
                        "baseURL": "http://127.0.0.1:{}/openai/v1".format(receivers["A"].server_address[1]),
                        "includeReasoning": False,
                    },
                    "models": {
                        "alias": {
                            "modelID": "openai/gpt-oss-20b",
                            "limit": {"context": 65536, "output": 256},
                            "headers": {"x-groq-check": "OWN_CANARY"},
                        }
                    },
                }
            }
        }
        config_path = driver.write_external_config(profile, config)
        config_before = config_path.read_bytes()
        driver.start_product(profile, config_path)
        driver.wait_receivers_registered(profile, {("fixture-groq", "alias")}, set())
        agent_path = "/api/agent?" + driver.location_query(profile["root"])
        agent_deadline = time.monotonic() + 10
        agent_ids = []
        while time.monotonic() < agent_deadline:
            remaining = agent_deadline - time.monotonic()
            status, _raw, response = driver.request("GET", agent_path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "public agent discovery failed")
            agents = driver.response_data(response)
            agent_ids = [agent.get("id") for agent in agents if isinstance(agent, dict) and isinstance(agent.get("id"), str)]
            if agent_ids:
                break
            time.sleep(min(0.05, max(0, agent_deadline - time.monotonic())))
        self.assertTrue(agent_ids, "no public agent was available for control Session")

        location = driver.location_query(profile["root"])
        session_id = "groq-chat-text-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST",
            "/api/session?" + location,
            {
                "id": session_id,
                "title": "groq-chat-text-control",
                "agent": agent_ids[0],
                "location": {"directory": str(profile["root"])},
                "model": {"providerID": "fixture-groq", "id": "alias"},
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
                {"prompt": prompt, "model": {"providerID": "fixture-groq", "id": "alias"}},
                timeout=10,
            )
            self.assertEqual(status, 200, "stateless Groq generation HTTP status")
            driver.safe_compare({"data": {"text": answer}}, result, "generation-" + str(index), "response")
            record = driver.wait_receiver_request(
                receivers["A"], index + 1, time.monotonic() + 10, "generation-" + str(index)
            )
            self.assertTrue(record["completed"].is_set(), "provider response did not complete")
            self.assertEqual(record["method"], "POST", "provider method")
            self.assertEqual(record["path"], "/openai/v1/chat/completions", "Groq request path")
            self.assertEqual(
                [value for name, value in record["headers"] if name == "authorization"],
                ["Bearer public"],
                "provider Authorization header",
            )
            self.assertEqual(
                [value for name, value in record["headers"] if name == "x-groq-check"],
                ["OWN_CANARY"],
                "model custom header",
            )
            body = record.get("body")
            self.assertTrue(isinstance(body, dict), "Groq Chat body shape")
            self.assertEqual(body.get("model"), "openai/gpt-oss-20b", "wire model ID")
            self.assertIs(body.get("include_reasoning"), False, "Groq reasoning setting")
            self.assertNotIn("reasoning_format", body, "GPT-OSS reasoning format was synthesized")
            self.assertTrue(body.get("stream"), "Groq response was not streamed")
            self.assertTrue(
                any(
                    isinstance(message, dict)
                    and message.get("role") == "user"
                    and message.get("content") == prompt
                    for message in body.get("messages", [])
                ),
                "unique prompt was not sent to Groq",
            )
            self.assertEqual(driver.receiver_count(receivers["A"]), index + 1, "Groq request count")
            self.assertEqual(driver.receiver_count(receivers["B"]), 0, "request reached other origin")
            self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "request reached CLI origin")

        driver.safe_compare(before, snapshot(), "after-stateless-generation", "session-state")
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_before, "external provider config changed")
        self.assertEqual(driver.receiver_count(receivers["A"]), 2, "Groq receiver total")
        self.assertEqual(driver.receiver_count(receivers["B"]), 0, "other-origin receiver total")
        self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "CLI-origin receiver total")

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
