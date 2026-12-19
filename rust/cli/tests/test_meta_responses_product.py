"""Product-level checks for external Meta Responses providers."""

import importlib.util
import json
import threading
import time
import unittest
import urllib.parse
import uuid
from pathlib import Path


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AssertionError("public test helper could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def responses_plan(answer):
    chat_test = load_module(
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


class MetaResponsesProductTests(unittest.TestCase):
    def test_external_meta_packages_generate_responses_without_changing_state_or_docs(self):
        model_module = load_module(
            "test_model_selection",
            Path(__file__).resolve().parents[2] / "e2e/tests/model-selection/test_model_selection.py",
        )
        chat_test = load_module(
            "test_openai_chat_product",
            Path(__file__).with_name("test_openai_chat_product.py"),
        )
        driver = model_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        profile = driver.profile("meta-messages-text")
        root_config = profile["root"] / "opencode.json"
        redirect_origin = chat_test.ProgrammableReceiver([])
        primary = chat_test.ProgrammableReceiver([
            responses_plan("UNIQUE_META_RESPONSE_ONE"),
            responses_plan("UNIQUE_META_RESPONSE_TWO"),
            {"status": 302, "body": b"META_REDIRECT_PRIVATE_CANARY",
             "headers": {"Location": redirect_origin.url + "/v1/responses"}},
            responses_plan("AFTER_META_REDIRECT"),
        ])
        other = chat_test.ProgrammableReceiver([])
        decoy = chat_test.ProgrammableReceiver([])
        receivers = {"A": primary, "B": other, "decoy": decoy}

        root_bytes = json.dumps({"providers": {
            "FIXTURE_META": {"settings": {"apiKey": "ROOT_META_KEY", "baseURL": decoy.url}},
            "FIXTURE_META_RESPONSES": {
                "settings": {"apiKey": "ROOT_META_RESPONSES_KEY", "baseURL": decoy.url}
            },
        }}).encode("utf-8")
        root_config.write_bytes(root_bytes)
        for receiver in (*receivers.values(), redirect_origin):
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers

        synthetic_key = "META_RESPONSES_SYNTHETIC_" + uuid.uuid4().hex
        first_header = "META_RESPONSES_MODEL_ONE_" + uuid.uuid4().hex
        second_header = "META_RESPONSES_MODEL_TWO_" + uuid.uuid4().hex
        config = {"providers": {
            "FIXTURE_META": {
                "package": "@opencode/ai/providers/meta",
                "settings": {"baseURL": primary.url, "apiKey": synthetic_key},
                "models": {
                    "alias": {
                        "modelID": "muse-spark-1.3",
                        "headers": {"x-meta-responses-model": first_header},
                        "limit": {"context": 65536, "output": 256},
                    },
                },
            },
            "FIXTURE_META_RESPONSES": {
                "package": "@opencode/ai/providers/meta/responses",
                "settings": {"baseURL": primary.url, "apiKey": synthetic_key},
                "models": {
                    "alias": {
                        "modelID": "muse-spark-1.3",
                        "headers": {"x-meta-responses-model": second_header},
                        "limit": {"context": 65536, "output": 256},
                    },
                },
            },
        }}
        config_path = driver.write_external_config(profile, config)
        config_bytes = config_path.read_bytes()
        driver.start_product(profile, config_path)
        expected_models = {
            ("FIXTURE_META", "alias"),
            ("FIXTURE_META_RESPONSES", "alias"),
        }
        models, agents = driver.wait_receivers_registered(profile, expected_models, set())
        self.assertIsInstance(models, list)
        agent_ids = [agent.get("id") for agent in agents if isinstance(agent.get("id"), str)]
        self.assertTrue(agent_ids, "no public agent was available for control Session")

        location = driver.location_query(profile["root"])
        session_id = "meta-responses-control-" + uuid.uuid4().hex
        status, _raw, created = driver.request(
            "POST", "/api/session?" + location,
            {"id": session_id, "title": "meta-responses-control", "agent": agent_ids[0],
             "location": {"directory": str(profile["root"])},
             "model": {"providerID": "FIXTURE_META", "id": "alias"}},
            timeout=10,
        )
        self.assertEqual(status, 200, "control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), session_id)

        def snapshot():
            sessions = driver.response_data(driver.get_json("/api/session?" + location))
            records = []
            for session in sessions:
                encoded_id = urllib.parse.quote(session["id"], safe="")
                records.append({
                    "listed": session,
                    "session": driver.response_data(driver.get_json(
                        "/api/session/" + encoded_id + "?" + location)),
                    "messages": driver.response_data(driver.get_json(
                        "/api/session/" + encoded_id + "/message?order=asc&limit=100&" + location)),
                    "inbox": driver.response_data(driver.get_json(
                        "/api/session/" + encoded_id + "/inbox?" + location)),
                })
            return {"sessions": sessions, "records": records}

        before = snapshot()
        self.assertTrue(any(item.get("id") == session_id for item in before["sessions"]))
        documents_before = {"external_config": config_path.read_bytes(), "root_config": root_config.read_bytes()}
        steps = [
            ("UNIQUE_META_PROMPT_ONE", "UNIQUE_META_RESPONSE_ONE", "FIXTURE_META", first_header),
            ("UNIQUE_META_PROMPT_TWO", "UNIQUE_META_RESPONSE_TWO", "FIXTURE_META_RESPONSES", second_header),
            ("META_REDIRECT_PROBE", None, "FIXTURE_META", first_header),
            ("META_AFTER_REDIRECT", "AFTER_META_REDIRECT", "FIXTURE_META", first_header),
        ]
        for index, (prompt, answer, provider_id, model_header) in enumerate(steps):
            status, _raw, response = driver.request(
                "POST", "/api/experimental/generate/text",
                {"prompt": prompt, "model": {"providerID": provider_id, "id": "alias"}},
                timeout=10,
            )
            if answer is None:
                self.assertNotEqual(status, 200, "cross-origin redirect unexpectedly succeeded")
            else:
                self.assertEqual(status, 200, "Meta Responses generation status")
                driver.safe_compare({"data": {"text": answer}}, response,
                                    "meta-responses-" + str(index), "response")

            record = driver.wait_receiver_request(primary, index + 1, time.monotonic() + 10,
                                                 "meta-responses-" + str(index))
            self.assertTrue(record["completed"].is_set(), "provider response did not complete")
            self.assertEqual(record["method"], "POST")
            self.assertEqual(record["path"], "/v1/responses")
            headers = dict(record["headers"])
            self.assertEqual(headers.get("authorization"), "Bearer " + synthetic_key)
            self.assertEqual(headers.get("x-meta-responses-model"), model_header)
            self.assertEqual(record["body"].get("model"), "muse-spark-1.3")
            self.assertEqual(record["body"].get("max_output_tokens"), 256)
            self.assertNotIn("messages", record["body"])
            self.assertTrue(any(
                item.get("role") == "user" and any(
                    part.get("type") == "input_text" and part.get("text") == prompt
                    for part in item.get("content", [])
                )
                for item in record["body"].get("input", []) if isinstance(item, dict)
            ), "prompt was not sent to Meta Responses")
            self.assertEqual(len(primary.requests), index + 1)
            self.assertEqual(len(other.requests), 0)
            self.assertEqual(len(decoy.requests), 0)
            with redirect_origin.lock:
                redirected = list(redirect_origin.requests)
            self.assertTrue(all(
                value != "Bearer " + synthetic_key
                for request in redirected
                for name, value in request["headers"]
                if name == "authorization"
            ), "synthetic API key crossed to the redirect origin")

        driver.safe_compare(before, snapshot(), "meta-responses-state", "session-history-inbox")
        self.assertEqual(config_path.read_bytes(), documents_before["external_config"])
        self.assertEqual(root_config.read_bytes(), documents_before["root_config"])
        driver.close_product(driver.current_product)
        self.assertEqual(driver.current_product["process"].returncode, 0, "Meta product exit status")
        self.assertEqual({name: len(records) for name, records in
                          driver.current_product["final_receiver_journal"].items()},
                         {"A": len(steps), "B": 0, "decoy": 0}, "provider request counts after close")
        self.assertEqual(config_path.read_bytes(), documents_before["external_config"])
        self.assertEqual(root_config.read_bytes(), documents_before["root_config"])


if __name__ == "__main__":
    unittest.main()
