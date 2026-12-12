"""Black-box native JSONL checks for public text-page read bounds."""

import json
import os
import pathlib
import threading
import unittest
import uuid

import test_native_directory_read as shared


CASES = {
    "PAGE01": {"arguments": {"path": "cases/lines.txt", "offset": 1, "limit": 3000}, "start": 1, "end": 2000, "truncated": True, "next": 2001},
    "PAGE02": {"arguments": {"path": "cases/lines.txt", "offset": 2001, "limit": 3000}, "start": 2001, "end": 2200, "truncated": False},
    "PAGE03": {"arguments": {"path": "cases/wide.txt", "offset": 1, "limit": 2000}, "start": 1, "end": 170, "truncated": True, "next": 171},
    "PAGE04": {"arguments": {"path": "cases/long.txt", "offset": 1, "limit": 10}, "start": 1, "end": 1, "truncated": False},
}


def expected_content(case_id):
    case = CASES[case_id]
    if case_id in ("PAGE01", "PAGE02"):
        rows = ["L%04d" % number for number in range(case["start"], case["end"] + 1)]
    elif case_id == "PAGE03":
        rows = ["x" * 300 for _ in range(case["start"], case["end"] + 1)]
    else:
        rows = ["q" * 2000 + "... (line truncated to 2000 chars)"]
    return "\n".join(rows)


def expected_model_content(case_id):
    case = CASES[case_id]
    content = expected_content(case_id)
    rows = content.split("\n")
    rendered = ["%d: %s" % (case["start"] + index, row) for index, row in enumerate(rows)]
    if case["truncated"]:
        rendered.append("[Output truncated. Continue reading with offset: %d]" % case["next"])
    return "Read file %s, lines %d-%d\n%s" % (
        case["arguments"]["path"], case["start"], case["end"], "\n".join(rendered)
    )


class NativeReadBounds(unittest.TestCase):
    def test_public_read_page_bounds(self):
        import http.server
        import socket

        binary = os.environ["OPENCODE_RUST_BIN"]
        bun = os.environ["OPENCODE_BUN"]
        host = os.environ["OPENCODE_BRIDGE_HOST"]
        project = pathlib.Path(os.environ["OPENCODE_EPIC5_PROJECT"]).resolve()
        artifacts = pathlib.Path(os.environ["OPENCODE_EPIC5_ARTIFACTS"]).resolve()
        project.mkdir(parents=True, exist_ok=True)
        artifacts.mkdir(parents=True, exist_ok=True)
        shared.fixture.make_fixtures(project)
        (project / "cases" / "lines.txt").write_text(
            "".join("L%04d\n" % number for number in range(1, 2201)), encoding="utf-8"
        )
        (project / "cases" / "wide.txt").write_text(("x" * 300 + "\n") * 200, encoding="utf-8")
        (project / "cases" / "long.txt").write_text("q" * 2001 + "\n", encoding="utf-8")
        before = shared.fixture.snapshot(project)
        provider = shared.fixture.ProviderState()
        provider_socket = socket.socket()
        provider_socket.bind(("127.0.0.1", 0))
        port = provider_socket.getsockname()[1]
        provider_socket.close()
        provider_server = http.server.ThreadingHTTPServer(("127.0.0.1", port), shared.fixture.provider_handler(provider))
        provider_thread = threading.Thread(target=provider_server.serve_forever, daemon=True)
        provider_thread.start()
        observations = {"fixture_before": before, "cases": {}, "cleanup": {}, "provider_errors": []}
        report_path = artifacts / "native-read-bounds-observations.json"

        def persist():
            report_path.write_text(json.dumps(observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        primary_failure = None
        primary_context = None
        secondary_failures = []

        def capture_failure(label, error):
            secondary_failures.append(label + ": " + type(error).__name__)

        try:
            for case_id, contract in CASES.items():
                provider.active_case = case_id
                provider.calls[case_id] = contract["arguments"]
                observation = observations["cases"].setdefault(case_id, {
                    "arguments": contract["arguments"], "call_id": "read-call-" + case_id
                })
                persist()
                agent = None
                try:
                    agent = shared.JsonlAgent(
                        binary, artifacts / (case_id.lower() + "-" + uuid.uuid4().hex + ".sqlite"),
                        project, "http://127.0.0.1:" + str(port) + "/v1", bun, host,
                    )
                    agent.wait_ready()
                    session_id = "read-" + case_id.lower()
                    observation["create"] = agent.request("session.create", sessionID=session_id)
                    persist()
                    item_id = "item-" + case_id.lower()
                    observation["prompt"] = agent.request(
                        "session.prompt", sessionID=session_id, itemID=item_id,
                        text="Read the requested file page and report its contents.",
                    )
                    persist()
                    observation["terminal"] = agent.wait_terminal(session_id, item_id)
                    persist()
                    observation["history"] = agent.request("session.history", sessionID=session_id)
                except Exception as error:
                    observation["case_failure"] = type(error).__name__
                    if agent is not None:
                        observation["events"] = list(agent.events)
                        try:
                            observation["history_after_failure"] = agent.request("session.history", timeout=2, sessionID="read-" + case_id.lower())
                        except Exception as history_error:
                            observation["history_failure"] = type(history_error).__name__
                    if primary_failure is None:
                        primary_failure = error
                        primary_context = case_id
                finally:
                    try:
                        observation["events"] = list(agent.events) if agent is not None else observation.get("events", [])
                        observation["provider_requests"] = [item for item in provider.requests if item["case_id"] == case_id]
                        observation["provider_continuation_content"] = provider.calls.get(case_id + "_content")
                    except Exception as error:
                        capture_failure(case_id + " observation capture", error)
                    if agent is not None:
                        try:
                            observations["cleanup"][case_id] = agent.close()
                        except Exception as error:
                            capture_failure(case_id + " agent cleanup", error)
                    try:
                        persist()
                    except Exception as error:
                        capture_failure(case_id + " persistence", error)
        except Exception as error:
            if primary_failure is None:
                primary_failure = error
        finally:
            def persist_final():
                observations["secondary_failures"] = secondary_failures
                persist()

            for label, action in (
                ("provider error capture", lambda: observations.update({"provider_errors": list(provider.errors)})),
                ("fixture snapshot", lambda: observations.update({"fixture_after": shared.fixture.snapshot(project)})),
                ("provider shutdown", provider_server.shutdown),
                ("provider server close", provider_server.server_close),
                ("provider thread join", lambda: provider_thread.join(timeout=1)),
                ("provider close capture", lambda: observations.update({"provider_closed": not provider_thread.is_alive()})),
                ("final persistence", persist_final),
            ):
                try:
                    action()
                except Exception as error:
                    capture_failure(label, error)

        if primary_failure is not None:
            if hasattr(primary_failure, "add_note"):
                primary_failure.add_note("Primary public read bounds failure in " + str(primary_context or "setup/operation"))
                for failure in secondary_failures:
                    primary_failure.add_note("Secondary cleanup/capture failure: " + failure)
            raise primary_failure
        if secondary_failures:
            self.fail("public read bounds cleanup/capture failed: " + "; ".join(secondary_failures))
        for case_id, contract in CASES.items():
            observation = observations["cases"][case_id]
            expected = expected_content(case_id)
            expected_model = expected_model_content(case_id)
            self.assertTrue(observation["create"].get("ok"), case_id + " session.create failed")
            self.assertTrue(observation["prompt"].get("ok"), case_id + " session.prompt failed")
            self.assertEqual(observation["terminal"].get("event"), "execution.completed", case_id)
            event = next(event for event in observation["events"] if event.get("event") == "tool.completed" and event.get("callID") == observation["call_id"])
            self.assertEqual(event.get("name"), "read")
            self.assertEqual(event.get("content"), expected_model)
            self.assertIs(event.get("isError"), False)
            output = event.get("output", {})
            self.assertEqual(output.get("type"), "text-page")
            self.assertEqual(output.get("mime"), "text/plain")
            self.assertEqual(output.get("offset"), contract["arguments"]["offset"])
            self.assertIs(output.get("truncated"), contract["truncated"])
            self.assertEqual(output.get("content"), expected)
            if "next" in contract:
                self.assertEqual(output.get("next"), contract["next"])
            else:
                self.assertNotIn("next", output)
            if case_id == "PAGE03":
                self.assertEqual(len(expected.encode("utf-8")), 51169)
            history = observation["history"].get("result", {}).get("messages", [])
            tool_messages = [message for message in history if message.get("role") == "tool" and message.get("tool_call_id") == observation["call_id"]]
            self.assertEqual(len(tool_messages), 1)
            self.assertEqual(tool_messages[0].get("content"), expected_model)
            self.assertEqual(observation["provider_continuation_content"], expected_model)
            self.assertEqual(len(observation["provider_requests"]), 2)
            continuation_messages = observation["provider_requests"][1].get("messages", [])
            continuation_calls = [call for message in continuation_messages if message.get("role") == "assistant" for call in message.get("tool_calls", [])]
            self.assertTrue(any(call.get("id") == observation["call_id"] for call in continuation_calls), case_id + " continuation omitted the assistant call ID")
            self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == observation["call_id"] and message.get("content") == expected_model for message in continuation_messages), case_id + " continuation omitted the matching tool result")
            assistant = [message for message in history if message.get("role") == "assistant"]
            self.assertTrue(any(message.get("content") == "FILE_DONE" for message in assistant))
        for case_id, cleanup in observations["cleanup"].items():
            self.assertTrue(cleanup["reaped"], case_id + " native process was not reaped")
            self.assertLessEqual(cleanup["elapsed_ms"], 10000, case_id + " close exceeded ten seconds")
            self.assertFalse(cleanup["forced"], case_id + " required forced termination")
            self.assertTrue(cleanup["reader_stopped"], case_id + " readers did not stop")
            self.assertIs(cleanup["close_reply"].get("ok"), True)
            self.assertIn("result", cleanup["close_reply"])
            self.assertIsNone(cleanup["close_reply"]["result"])
            self.assertEqual(cleanup["exit_code"], 0)
        self.assertEqual(observations["provider_errors"], [])
        self.assertTrue(observations["provider_closed"])
        self.assertEqual(observations["fixture_before"], observations["fixture_after"])


if __name__ == "__main__":
    unittest.main()
