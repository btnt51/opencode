"""Product-level checks for stateless Mistral Chat generation."""

import importlib.util
import json
import threading
import time
import urllib.parse
import uuid
import unittest
from pathlib import Path


class MistralChatProductTests(unittest.TestCase):
    def test_stateless_mistral_error_recovers_without_session_side_effects(self):
        driver_path = Path(__file__).resolve().parents[2] / "e2e/tests/model-selection/test_model_selection.py"
        spec = importlib.util.spec_from_file_location("mistral_text_model_selection", driver_path)
        self.assertIsNotNone(spec, "public model-selection driver could not be located")
        driver_module = importlib.util.module_from_spec(spec)
        self.assertIsNotNone(spec.loader, "public model-selection driver loader is unavailable")
        spec.loader.exec_module(driver_module)

        provider_test_path = Path(__file__).resolve().with_name("test_openai_chat_product.py")
        provider_spec = importlib.util.spec_from_file_location("mistral_text_provider_receiver", provider_test_path)
        self.assertIsNotNone(provider_spec, "public provider receiver could not be located")
        provider_module = importlib.util.module_from_spec(provider_spec)
        self.assertIsNotNone(provider_spec.loader, "public provider receiver loader is unavailable")
        provider_spec.loader.exec_module(provider_module)

        driver = driver_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        profile = driver.profile("mistral-chat")
        root_config = profile["root"] / "opencode.json"
        root_config.write_bytes(b"{}")
        root_config_before = root_config.read_bytes()

        private_marker = "MISTRAL_PRIVATE_ERROR_CANARY"
        overflow_marker = "MISTRAL_SSE_OVERFLOW_CANARY"
        overflow_frame = {
            "choices": [{"index": 0, "delta": {"content": "partial"}, "finish_reason": None}],
            "padding": overflow_marker + "x" * 65_600,
        }
        overflow_body = "data: " + json.dumps(overflow_frame, separators=(",", ":")) + "\n\n"
        self.assertGreater(len(overflow_body.encode("utf-8")), 65_536)
        self.assertLess(len(overflow_body.encode("utf-8")), 1_048_576)
        recovery_prompt = "MISTRAL_UNIQUE_RECOVERY_PROMPT"
        second_prompt = "MISTRAL_UNIQUE_SECOND_PROMPT"
        recovery_answer = "MISTRAL_UNIQUE_RECOVERY_ANSWER"
        second_answer = "MISTRAL_UNIQUE_SECOND_ANSWER"
        unexpected = {"status": 500, "body": b"unexpected provider request", "headers": {}}
        receivers = {
            "A": provider_module.ProgrammableReceiver([
                {
                    "status": 400,
                    "body": ('{"error":{"message":"' + private_marker + '"}}').encode("utf-8"),
                    "headers": {"Content-Type": "application/json"},
                },
                provider_module.success_plan(recovery_answer),
                provider_module.raw_sse_plan(overflow_body),
                provider_module.success_plan(second_answer),
            ]),
            "B": provider_module.ProgrammableReceiver([unexpected.copy()]),
            "decoy": provider_module.ProgrammableReceiver([unexpected.copy()]),
        }
        for receiver in receivers.values():
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers

        package_header = "MISTRAL_PACKAGE_PUBLIC"
        config = {
            "providers": {
                "fixture-mistral": {
                    "package": "@opencode/ai/providers/mistral",
                    "settings": {
                        "apiKey": "public",
                        "baseURL": receivers["A"].url,
                    },
                    "models": {
                        "alias": {
                            "modelID": "mistral-small-latest",
                            "limit": {"context": 32768, "output": 40},
                            "headers": {"x-mistral-profile": package_header},
                        }
                    },
                }
            }
        }
        config_path = driver.write_external_config(profile, config)
        config_before = config_path.read_bytes()
        driver.start_product(profile, config_path)
        driver.wait_receivers_registered(profile, {("fixture-mistral", "alias")}, set())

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

        session_id = "mistral-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST",
            "/api/session?" + location,
            {
                "id": session_id,
                "title": "mistral-control",
                "agent": agents[0]["id"],
                "location": {"directory": str(profile["root"])},
                "model": {"providerID": "fixture-mistral", "id": "alias"},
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
        recovery_request = {
            "prompt": recovery_prompt,
            "model": {"providerID": "fixture-mistral", "id": "alias"},
        }
        status, raw, error_response = driver.request(
            "POST", "/api/experimental/generate/text", recovery_request, timeout=10
        )
        self.assertEqual(status, 400, "Mistral upstream HTTP 400 was not preserved")
        self.assertTrue(isinstance(error_response, dict), "Mistral upstream error response was not JSON")
        self.assertNotIn(private_marker.encode("utf-8"), raw, "provider error body escaped stateless API")
        self.assertEqual(receivers["A"].count(), 1, "Mistral 400 request was retried")
        first_record = driver.wait_receiver_request(
            receivers["A"], 1, time.monotonic() + 10, "mistral-error"
        )
        self.assertTrue(first_record["completed"].is_set(), "Mistral error response did not complete")
        self.assertEqual(first_record["method"], "POST", "provider method for rejected request")
        self.assertEqual(first_record["path"], "/v1/chat/completions", "Mistral rejected request path")
        self.assertEqual(
            [value for name, value in first_record["headers"] if name == "authorization"],
            ["Bearer public"],
            "provider Authorization header for rejected request",
        )
        self.assertEqual(
            [value for name, value in first_record["headers"] if name == "x-mistral-profile"],
            [package_header],
            "configured model header for rejected request",
        )
        first_body = first_record.get("body")
        self.assertTrue(isinstance(first_body, dict), "Mistral rejected body shape")
        self.assertEqual(first_body.get("model"), "mistral-small-latest", "rejected wire model ID")
        self.assertEqual(first_body.get("max_tokens"), 256, "rejected stateless token budget")
        self.assertTrue(
            any(
                isinstance(message, dict)
                and message.get("role") == "user"
                and message.get("content") == recovery_prompt
                for message in first_body.get("messages", [])
            ),
            "rejected unique prompt was not sent to Mistral",
        )

        for index, (prompt, answer) in enumerate([(recovery_prompt, recovery_answer)]):
            status, _raw, result = driver.request(
                "POST",
                "/api/experimental/generate/text",
                {"prompt": prompt, "model": {"providerID": "fixture-mistral", "id": "alias"}},
                timeout=10,
            )
            self.assertEqual(status, 200, "stateless Mistral generation HTTP status")
            driver.safe_compare(
                {"data": {"text": answer}}, result, "generation-" + str(index), "response"
            )
            record = driver.wait_receiver_request(
                receivers["A"], index + 2, time.monotonic() + 10, "mistral-success-" + str(index)
            )
            self.assertTrue(record["completed"].is_set(), "Mistral provider response did not complete")
            self.assertEqual(record["method"], "POST", "provider method")
            self.assertEqual(record["path"], "/v1/chat/completions", "Mistral Chat request path")
            self.assertEqual(
                [value for name, value in record["headers"] if name == "authorization"],
                ["Bearer public"],
                "provider Authorization header",
            )
            self.assertEqual(
                [value for name, value in record["headers"] if name == "x-mistral-profile"],
                [package_header],
                "configured model header",
            )
            body = record.get("body")
            self.assertTrue(isinstance(body, dict), "Mistral Chat body shape")
            self.assertEqual(body.get("model"), "mistral-small-latest", "wire model ID")
            self.assertEqual(body.get("max_tokens"), 256, "stateless token budget")
            self.assertTrue(
                any(
                    isinstance(message, dict)
                    and message.get("role") == "user"
                    and message.get("content") == prompt
                    for message in body.get("messages", [])
                ),
                "unique prompt was not sent to Mistral",
            )
            self.assertEqual(receivers["B"].count(), 0, "request reached another origin")
            self.assertEqual(receivers["decoy"].count(), 0, "request reached CLI origin")

        status, raw, overflow_response = driver.request(
            "POST",
            "/api/experimental/generate/text",
            {"prompt": second_prompt, "model": {"providerID": "fixture-mistral", "id": "alias"}},
            timeout=10,
        )
        self.assertEqual(status, 400, "oversized Mistral SSE did not return HTTP 400")
        self.assertTrue(isinstance(overflow_response, dict), "oversized SSE error response was not JSON")
        self.assertNotIn(overflow_marker.encode("utf-8"), raw, "oversized SSE payload escaped stateless API")
        self.assertEqual(receivers["A"].count(), 3, "oversized SSE request was retried")
        overflow_record = driver.wait_receiver_request(
            receivers["A"], 3, time.monotonic() + 10, "mistral-sse-overflow"
        )
        self.assertTrue(overflow_record["completed"].is_set(), "oversized SSE response did not complete")
        self.assertEqual(overflow_record["method"], "POST", "provider method for oversized SSE")
        self.assertEqual(overflow_record["path"], "/v1/chat/completions", "oversized Mistral request path")
        self.assertEqual(
            [value for name, value in overflow_record["headers"] if name == "authorization"],
            ["Bearer public"],
            "provider Authorization header for oversized SSE",
        )
        self.assertEqual(
            [value for name, value in overflow_record["headers"] if name == "x-mistral-profile"],
            [package_header],
            "configured model header for oversized SSE",
        )
        overflow_request_body = overflow_record.get("body")
        self.assertTrue(isinstance(overflow_request_body, dict), "oversized Mistral request body shape")
        self.assertEqual(overflow_request_body.get("model"), "mistral-small-latest", "oversized wire model ID")
        self.assertEqual(overflow_request_body.get("max_tokens"), 256, "oversized stateless token budget")
        self.assertTrue(
            any(
                isinstance(message, dict)
                and message.get("role") == "user"
                and message.get("content") == second_prompt
                for message in overflow_request_body.get("messages", [])
            ),
            "oversized unique prompt was not sent to Mistral",
        )
        self.assertEqual(receivers["B"].count(), 0, "oversized request reached another origin")
        self.assertEqual(receivers["decoy"].count(), 0, "oversized request reached CLI origin")

        status, _raw, result = driver.request(
            "POST",
            "/api/experimental/generate/text",
            {"prompt": second_prompt, "model": {"providerID": "fixture-mistral", "id": "alias"}},
            timeout=10,
        )
        self.assertEqual(status, 200, "Mistral SSE overflow recovery HTTP status")
        driver.safe_compare({"data": {"text": second_answer}}, result, "generation-recovery", "response")
        recovery_record = driver.wait_receiver_request(
            receivers["A"], 4, time.monotonic() + 10, "mistral-sse-recovery"
        )
        self.assertTrue(recovery_record["completed"].is_set(), "Mistral recovery response did not complete")
        self.assertEqual(recovery_record["method"], "POST", "provider method after oversized SSE")
        self.assertEqual(recovery_record["path"], "/v1/chat/completions", "Mistral recovery request path")
        self.assertEqual(
            [value for name, value in recovery_record["headers"] if name == "authorization"],
            ["Bearer public"],
            "provider Authorization header after oversized SSE",
        )
        self.assertEqual(
            [value for name, value in recovery_record["headers"] if name == "x-mistral-profile"],
            [package_header],
            "configured model header after oversized SSE",
        )
        recovery_request_body = recovery_record.get("body")
        self.assertTrue(isinstance(recovery_request_body, dict), "Mistral recovery request body shape")
        self.assertEqual(recovery_request_body.get("model"), "mistral-small-latest", "recovery wire model ID")
        self.assertEqual(recovery_request_body.get("max_tokens"), 256, "recovery stateless token budget")
        self.assertTrue(
            any(
                isinstance(message, dict)
                and message.get("role") == "user"
                and message.get("content") == second_prompt
                for message in recovery_request_body.get("messages", [])
            ),
            "Mistral recovery prompt was not sent",
        )
        self.assertEqual(receivers["B"].count(), 0, "recovery request reached another origin")
        self.assertEqual(receivers["decoy"].count(), 0, "recovery request reached CLI origin")

        self.assertEqual(receivers["A"].count(), 4, "Mistral receiver request count")
        driver.safe_compare(before, snapshot(), "after-stateless-generation", "session-state")
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT opencode.json changed")
        self.assertEqual(config_path.read_bytes(), config_before, "external provider config changed")
        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "product exit status")
        self.assertEqual(
            {name: len(records) for name, records in driver.current_product["final_receiver_journal"].items()},
            {"A": 4, "B": 0, "decoy": 0},
            "receiver totals after close",
        )
        self.assertEqual(root_config.read_bytes(), root_config_before, "ROOT config changed after close")
        self.assertEqual(config_path.read_bytes(), config_before, "external config changed after close")


if __name__ == "__main__":
    unittest.main()
