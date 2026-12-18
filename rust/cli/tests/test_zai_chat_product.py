"""Product-level checks for Z.AI Chat text generation."""

import importlib.util
import threading
import time
import unittest
import urllib.parse
import uuid
from pathlib import Path


class ZaiChatProductTests(unittest.TestCase):
    def test_four_zai_packages_generate_without_session_side_effects(self):
        driver_path = Path(__file__).resolve().parents[2] / "e2e/tests/model-selection/test_model_selection.py"
        spec = importlib.util.spec_from_file_location("zai_text_model_selection", driver_path)
        self.assertIsNotNone(spec, "public model-selection driver could not be located")
        driver_module = importlib.util.module_from_spec(spec)
        self.assertIsNotNone(spec.loader, "public model-selection driver loader is unavailable")
        spec.loader.exec_module(driver_module)

        provider_test_path = Path(__file__).resolve().with_name("test_openai_chat_product.py")
        provider_spec = importlib.util.spec_from_file_location("zai_text_provider_receiver", provider_test_path)
        self.assertIsNotNone(provider_spec, "public provider receiver could not be located")
        provider_module = importlib.util.module_from_spec(provider_spec)
        self.assertIsNotNone(provider_spec.loader, "public provider receiver loader is unavailable")
        provider_spec.loader.exec_module(provider_module)

        driver = driver_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        packages = [
            "@opencode/ai/providers/zai",
            "@opencode/ai/providers/zai/chat",
            "@opencode/ai/providers/zai-coding-plan",
            "@opencode/ai/providers/zai-coding-plan/chat",
        ]
        for package_index, package in enumerate(packages):
            profile = driver.profile("zai-package-" + str(package_index))
            root_config = profile["root"] / "opencode.json"
            root_config.write_bytes(b"{}")
            root_config_before = root_config.read_bytes()

            prompts = [
                "ZAI_UNIQUE_PROMPT_{}_ONE".format(package_index),
                "ZAI_UNIQUE_PROMPT_{}_TWO".format(package_index),
            ]
            answers = [
                "ZAI_UNIQUE_RESPONSE_{}_ONE".format(package_index),
                "ZAI_UNIQUE_RESPONSE_{}_TWO".format(package_index),
            ]
            unexpected = {"status": 500, "body": b"unexpected provider request", "headers": {}}
            receivers = {
                "A": provider_module.ProgrammableReceiver(
                    [provider_module.success_plan(answers[0]), provider_module.success_plan(answers[1])]
                ),
                "B": provider_module.ProgrammableReceiver([unexpected.copy()]),
                "decoy": provider_module.ProgrammableReceiver([unexpected.copy()]),
            }
            for receiver in receivers.values():
                thread = threading.Thread(target=receiver.serve_forever, daemon=True)
                thread.start()
                driver.receivers.append((receiver, thread))
            driver.current_receivers = receivers

            package_header = "ZAI_PACKAGE_" + str(package_index)
            config = {
                "providers": {
                    "fixture-zai": {
                        "package": package,
                        "settings": {
                            "apiKey": "public",
                            "baseURL": receivers["A"].url,
                        },
                        "models": {
                            "alias": {
                                "modelID": "glm-5.3",
                                "limit": {"context": 65536, "output": 256},
                                "headers": {"x-zai-package": package_header},
                            }
                        },
                    }
                }
            }
            config_path = driver.write_external_config(profile, config)
            config_before = config_path.read_bytes()
            driver.start_product(profile, config_path)
            driver.wait_receivers_registered(profile, {("fixture-zai", "alias")}, set())

            location = driver.location_query(profile["root"])
            agent_deadline = time.monotonic() + 10
            agents = []
            while time.monotonic() < agent_deadline:
                remaining = agent_deadline - time.monotonic()
                status, _raw, response = driver.request(
                    "GET", "/api/agent?" + location, timeout=min(10, remaining)
                )
                self.assertEqual(status, 200, "public agent discovery failed")
                agents = driver.response_data(response)
                if isinstance(agents, list) and agents:
                    break
                time.sleep(min(0.05, max(0, agent_deadline - time.monotonic())))
            self.assertTrue(agents, "no public agent was available for control Session")

            session_id = "zai-control-{}-{}".format(package_index, uuid.uuid4().hex)
            status, _raw, created = driver.request(
                "POST",
                "/api/session?" + location,
                {
                    "id": session_id,
                    "title": "zai-control-" + str(package_index),
                    "agent": agents[0]["id"],
                    "location": {"directory": str(profile["root"])},
                    "model": {"providerID": "fixture-zai", "id": "alias"},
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
            for index, (prompt, answer) in enumerate(zip(prompts, answers)):
                status, _raw, result = driver.request(
                    "POST",
                    "/api/experimental/generate/text",
                    {"prompt": prompt, "model": {"providerID": "fixture-zai", "id": "alias"}},
                    timeout=10,
                )
                self.assertEqual(status, 200, "stateless Z.AI generation HTTP status")
                driver.safe_compare(
                    {"data": {"text": answer}}, result, "generation-{}-{}".format(package_index, index), "response"
                )

                record = driver.wait_receiver_request(
                    receivers["A"],
                    index + 1,
                    time.monotonic() + 10,
                    "zai-{}-{}".format(package_index, index),
                )
                self.assertTrue(record["completed"].is_set(), "provider response did not complete")
                self.assertEqual(record["method"], "POST", "provider method")
                self.assertEqual(record["path"], "/v1/chat/completions", "Z.AI Chat request path")
                self.assertEqual(
                    [value for name, value in record["headers"] if name == "authorization"],
                    ["Bearer public"],
                    "provider Authorization header",
                )
                self.assertEqual(
                    [value for name, value in record["headers"] if name == "x-zai-package"],
                    [package_header],
                    "configured model header",
                )
                body = record.get("body")
                self.assertTrue(isinstance(body, dict), "Z.AI Chat body shape")
                self.assertEqual(body.get("model"), "glm-5.3", "wire model ID")
                self.assertEqual(body.get("max_tokens"), 256, "configured output token limit")
                self.assertNotIn("max_completion_tokens", body, "unexpected OpenAI token field")
                self.assertNotIn("thinking", body, "unconfigured thinking option")
                self.assertNotIn("reasoning_effort", body, "unconfigured reasoning effort")
                self.assertTrue(
                    any(
                        isinstance(message, dict)
                        and message.get("role") == "user"
                        and message.get("content") == prompt
                        for message in body.get("messages", [])
                    ),
                    "unique prompt was not sent to Z.AI",
                )
                self.assertEqual(receivers["A"].count(), index + 1, "Z.AI request count")
                self.assertEqual(receivers["B"].count(), 0, "request reached another origin")
                self.assertEqual(receivers["decoy"].count(), 0, "request reached CLI origin")

            driver.safe_compare(before, snapshot(), "after-stateless-generation-" + str(package_index), "session-state")
            self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT opencode.json changed")
            self.assertEqual(config_path.read_bytes(), config_before, "external provider config changed")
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
