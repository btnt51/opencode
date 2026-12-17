"""Public goal completion persistence checks across a service restart."""

import hashlib
import json
import os
import time
import unittest
from pathlib import Path


GOAL_COMPLETE_SHA256 = "d475a947110fe31e362ef9824140c1af2f83ab3e347c4d5881e657fd9cbb6f9b"


class GoalCompleteTests(unittest.TestCase):
    def goal_projection(self, driver, actual, expected, label):
        self.assertTrue(isinstance(actual, dict), label + " goal output was not an object")
        dynamic = {"id", "boot", "updatedAt"}
        projected = {key: value for key, value in actual.items() if key not in dynamic}
        self.assertTrue(driver.json_types_equal(expected, projected),
                        label + " goal static fields differed from the public fixture")
        for key in dynamic:
            self.assertIn(key, actual, label + " goal output lacked " + key)
        self.assertTrue(isinstance(actual["id"], str) and actual["id"],
                        label + " goal ID was missing")
        self.assertTrue(isinstance(actual["boot"], str) and actual["boot"],
                        label + " goal boot value was missing")
        self.assertTrue(type(actual["updatedAt"]) in (int, float),
                        label + " goal updatedAt was not numeric")
        return {key: actual[key] for key in dynamic}

    def message_projection(self, message):
        keys = ("type", "text", "description", "metadata", "content", "finish", "outcome")
        return {key: message[key] for key in keys if key in message}

    def replace_goal_id(self, value, goal_id):
        if isinstance(value, str):
            return value.replace("GOAL_ID", goal_id)
        if isinstance(value, list):
            return [self.replace_goal_id(item, goal_id) for item in value]
        if isinstance(value, dict):
            return {key: self.replace_goal_id(item, goal_id) for key, item in value.items()}
        return value

    def test_goal_completes_and_persists_across_restart(self):
        from test_goal_instructions import GoalInstructionsTests

        driver = GoalInstructionsTests("test_goal_command_instructions_and_rpc")
        driver.setUp()
        try:
            complete_path_value = os.environ.get("OPENCODE_TEST_GOAL_COMPLETE")
            self.assertTrue(complete_path_value and Path(complete_path_value).is_absolute(),
                            "absolute OPENCODE_TEST_GOAL_COMPLETE is required")
            complete_path = Path(complete_path_value)
            complete_raw = complete_path.read_bytes()
            self.assertEqual(hashlib.sha256(complete_raw).hexdigest(), GOAL_COMPLETE_SHA256,
                             "public goal-complete fixture SHA-256 mismatch")
            complete_fixture = json.loads(complete_raw)
            self.assertEqual(complete_fixture.get("version"), "2.3.2")
            self.assertEqual(complete_fixture.get("http"), 204)
            self.assertEqual(len(complete_fixture.get("requests", [])), 4,
                             "public goal-complete fixture must contain four model requests")
            self.assertIn("before", complete_fixture)
            self.assertIsNone(complete_fixture["before"], "public initial goal output was not null")

            instruction_path = driver.required_path("OPENCODE_TEST_GOAL_INSTRUCTIONS")
            instruction_raw = instruction_path.read_bytes()
            instruction_cases = driver.get_fixture()
            instruction_case = next(
                case for case in instruction_cases if case.get("name") == "kickoff-continue"
            )
            self.assertEqual(len(instruction_case["requests"]), 4)
            reminder_text = instruction_cases[1]["requests"][1]["messages"][1]["content"]
            expected_responses = [item["response"] for item in complete_fixture["requests"]]
            driver.model.configure(expected_responses, hold_first=True)

            profile = driver.make_profile("goal-complete")
            driver.start_product(profile, complete_fixture, effect=False)
            deadline = time.monotonic() + 35
            driver.wait_goal_command(profile["root"], deadline)
            title = "Goal completion"
            session_id = driver.create_session(profile["root"], title, deadline)

            initial_rpc_deadline = time.monotonic() + 10
            while True:
                remaining = initial_rpc_deadline - time.monotonic()
                self.assertGreater(remaining, 0, "initial goal RPC did not register within 10 seconds")
                initial_status, _initial_raw, initial_response = driver.request(
                    "POST", "/api/rpc/opencode.goal/get", {"input": {"sessionID": session_id}},
                    timeout=min(10, remaining),
                )
                self.assertLessEqual(time.monotonic(), initial_rpc_deadline,
                                     "initial goal RPC response arrived after its deadline")
                if initial_status == 200:
                    break
                self.assertEqual(initial_status, 400, "initial goal RPC returned an unexpected status")
                self.assertEqual(driver.response_data(initial_response), {
                    "_tag": "RpcError", "type": "rpc.unavailable",
                    "message": "RPC is unavailable: opencode.goal",
                }, "initial goal RPC returned an unexpected error")
                time.sleep(min(0.1, max(0, initial_rpc_deadline - time.monotonic())))
            initial_data = driver.response_data(initial_response)
            self.assertTrue(isinstance(initial_data, dict), "initial goal RPC response data was missing")
            self.assertIn("output", initial_data)
            self.assertIsNone(initial_data["output"], "new Session goal output was not null")

            driver.invoke_goal(profile["root"], session_id, complete_fixture["text"], deadline)
            driver.wait_request_count(1, deadline)
            with driver.model.lock:
                first_response = driver.model.requests[0]
            self.assertFalse(first_response["completed"].is_set(),
                             "first model response completed before the active goal check")
            self.assertEqual(driver.model_count(), 1)

            armed_output = driver.goal_rpc(session_id, deadline)
            armed_dynamic = self.goal_projection(driver, armed_output, complete_fixture["armed"], "armed")
            self.assertFalse(first_response["completed"].is_set(),
                             "goal RPC released the held first model response")
            self.assertEqual(driver.model_count(), 1, "goal RPC caused another model request")

            driver.model.release_first.set()
            actual_requests = driver.assert_requests(instruction_case["requests"], deadline)
            self.assertEqual(len(actual_requests), 4, "goal completion did not issue exactly four model requests")
            with driver.model.lock:
                self.assertEqual([item["response"] for item in driver.model.requests], expected_responses,
                                 "model response sequence differed from the public fixture")

            history = driver.get_history(profile["root"], session_id, deadline)
            output = driver.goal_rpc(session_id, deadline)
            complete_dynamic = self.goal_projection(driver, output, complete_fixture["after"], "complete")
            self.assertEqual(complete_dynamic["id"], armed_dynamic["id"],
                             "active and completed goal IDs differed")
            self.assertEqual(complete_dynamic["boot"], armed_dynamic["boot"],
                             "active and completed goal boot values differed")
            self.assertGreaterEqual(complete_dynamic["updatedAt"], armed_dynamic["updatedAt"],
                                    "goal updatedAt moved backwards")
            goal_id = complete_dynamic["id"]

            expected_history = self.replace_goal_id(complete_fixture["messages"], goal_id)
            self.assertTrue(isinstance(expected_history, list) and isinstance(history, list),
                            "goal message arrays were not arrays")
            expected_projection = [self.message_projection(message) for message in expected_history]
            actual_projection = [self.message_projection(message) for message in history]
            self.assertTrue(driver.json_types_equal(expected_projection, actual_projection),
                            "projected Session messages differed from the public fixture")
            driver.check_goal_history(instruction_case, history, reminder_text)

            active_path = "/api/session/active?" + driver.location_query(profile["root"])
            inbox_path = driver.session_path(
                session_id, "/inbox?" + driver.location_query(profile["root"]),
            )
            self.assertEqual(driver.response_data(driver.get_json(active_path, timeout=10)),
                             complete_fixture["active"], "active Session list was not empty")
            self.assertEqual(driver.response_data(driver.get_json(inbox_path, timeout=10)),
                             complete_fixture["inbox"], "Session inbox was not empty")
            session_value = driver.response_data(driver.get_json(driver.session_path(session_id)))
            session_location = session_value.get("location")
            self.assertTrue(isinstance(session_location, dict), "Session location was not an object")
            self.assertEqual(session_location.get("directory"), str(profile["root"]))
            session_snapshot = {
                "id": session_value.get("id"),
                "title": session_value.get("title"),
                "location": session_location,
            }
            self.assertEqual(session_snapshot["id"], session_id)
            self.assertEqual(session_snapshot["title"], title)
            driver.assert_session_identity(profile, session_id, title, deadline)
            self.assertEqual(driver.model_count(), 4,
                             "unexpected model request appeared after goal completion")

            output_snapshot = json.loads(json.dumps(output, ensure_ascii=False))
            history_snapshot = json.loads(json.dumps(history, ensure_ascii=False))
            active_snapshot = json.loads(json.dumps(complete_fixture["active"]))
            inbox_snapshot = json.loads(json.dumps(complete_fixture["inbox"]))
            self.assertIsNone(driver.server.poll(), "first process exited before normal M2 close")
            driver.close_product(profile)
            self.assertEqual(driver.model_count(), 4,
                             "model request count changed while closing the first process")
            self.assertFalse(driver.reader.is_alive(), "first process output reader did not reach EOF")
            for stream in (driver.server.stdin, driver.server.stdout, driver.server.stderr):
                if stream is not None and not stream.closed:
                    stream.close()

            second = dict(profile)
            second_env = driver.area / "goal-complete-restart-environment"
            second_env.mkdir(parents=True, exist_ok=True)
            for key, name in (("home", "home"), ("tmp", "tmp"), ("xdg_config", "xdg-config"),
                              ("xdg_data", "xdg-data"), ("xdg_cache", "xdg-cache"),
                              ("xdg_state", "xdg-state")):
                second[key] = second_env / name
                second[key].mkdir(parents=True, exist_ok=True)
            self.assertEqual(second["root"], profile["root"])
            self.assertEqual(second["control"], profile["control"])
            self.assertNotEqual(second["home"], profile["home"])
            self.assertNotEqual(second["tmp"], profile["tmp"])
            self.assertNotEqual(second["xdg_config"], profile["xdg_config"])
            self.assertNotEqual(second["xdg_data"], profile["xdg_data"])
            self.assertNotEqual(second["xdg_cache"], profile["xdg_cache"])
            self.assertNotEqual(second["xdg_state"], profile["xdg_state"])

            driver.start_product(second, complete_fixture, effect=False)
            restart_deadline = time.monotonic() + 10
            restarted_output = None
            rpc_path = "/api/rpc/opencode.goal/get"
            while time.monotonic() < restart_deadline:
                remaining = restart_deadline - time.monotonic()
                status, _raw, response = driver.request(
                    "POST", rpc_path, {"input": {"sessionID": session_id}},
                    timeout=min(10, remaining),
                )
                self.assertLessEqual(time.monotonic(), restart_deadline,
                                     "goal RPC discovery response arrived after its deadline")
                if status == 200:
                    value = driver.response_data(response)
                    self.assertTrue(isinstance(value, dict) and "output" in value,
                                    "registered goal RPC response lacked output")
                    restarted_output = value["output"]
                    break
                self.assertEqual(status, 400, "goal RPC discovery returned an unexpected status")
                self.assertEqual(driver.response_data(response), {
                    "_tag": "RpcError", "type": "rpc.unavailable",
                    "message": "RPC is unavailable: opencode.goal",
                }, "goal RPC discovery returned an unexpected error")
                time.sleep(min(0.05, max(0, restart_deadline - time.monotonic())))
            self.assertTrue(isinstance(restarted_output, dict),
                            "goal RPC did not register within 10 seconds after restart")
            self.assertTrue(driver.json_types_equal(output_snapshot, restarted_output),
                            "complete goal output changed after restart")

            restarted_history = driver.get_history(second["root"], session_id,
                                                   time.monotonic() + 35)
            self.assertTrue(driver.json_types_equal(history_snapshot, restarted_history),
                            "complete Session message array changed after restart")
            self.assertEqual(driver.response_data(driver.get_json(
                "/api/session/active?" + driver.location_query(second["root"]), timeout=10,
            )), active_snapshot, "active Session list changed after restart")
            self.assertEqual(driver.response_data(driver.get_json(
                driver.session_path(session_id, "/inbox?" + driver.location_query(second["root"])), timeout=10,
            )), inbox_snapshot, "Session inbox changed after restart")
            restarted_session = driver.response_data(driver.get_json(driver.session_path(session_id)))
            self.assertEqual({"id": restarted_session.get("id"),
                              "title": restarted_session.get("title"),
                              "location": restarted_session.get("location")}, session_snapshot)
            driver.assert_session_identity(second, session_id, title, time.monotonic() + 35)
            self.assertEqual(driver.model_count(), 4,
                             "model request count changed while reading persisted goal state")

            self.assertIsNone(driver.server.poll(), "second process exited before normal M2 close")
            driver.close_product(second)
            self.assertEqual(driver.model_count(), 4,
                             "model request count changed through the second process close")
            self.assertEqual(complete_path.read_bytes(), complete_raw,
                             "public goal-complete fixture changed during the test")
            self.assertEqual(instruction_path.read_bytes(), instruction_raw,
                             "public goal-instructions fixture changed during the test")
            self.assertEqual(list(profile["empty"].iterdir()), [], "EMPTY_DIR changed during the test")
        finally:
            driver.tearDown()


if __name__ == "__main__":
    unittest.main()
