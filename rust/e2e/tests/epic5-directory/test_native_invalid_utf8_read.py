"""Black-box native JSONL check for a read containing invalid UTF-8."""

import json
import os
import pathlib
import socket
import sys
import threading
import unittest
import uuid
import http.server

import original_directory_observer as fixture
import test_native_directory_read as directory_test


CASE_ID = "ENC01"
CALL_ID = "read-call-" + CASE_ID
ARGUMENTS = {"path": "cases/invalid.txt", "offset": 1, "limit": 10}
FILE_BYTES = bytes((0x41, 0xFF, 0x42, 0x0A))
CONTENT = "Read file cases/invalid.txt, lines 1-1\n1: A�B"
PAGE = {"type": "text-page", "content": "A�B", "mime": "text/plain", "offset": 1, "truncated": False}


def persist(path, observation):
    path.write_text(json.dumps(observation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class NativeInvalidUtf8Read(unittest.TestCase):
    def test_invalid_utf8_read_result_is_preserved(self):
        binary = os.environ["OPENCODE_RUST_BIN"]
        bun = os.environ["OPENCODE_BUN"]
        host = os.environ["OPENCODE_BRIDGE_HOST"]
        permission_config = pathlib.Path(os.environ["OPENCODE_EPIC5_PERMISSION_CONFIG"]).resolve()
        project = pathlib.Path(os.environ["OPENCODE_EPIC5_PROJECT"]).resolve()
        artifacts = pathlib.Path(os.environ["OPENCODE_EPIC5_ARTIFACTS"]).resolve()
        project.mkdir(parents=True, exist_ok=True)
        artifacts.mkdir(parents=True, exist_ok=True)
        fixture.make_fixtures(project)
        invalid_file = project / ARGUMENTS["path"]
        invalid_file.write_bytes(FILE_BYTES)
        before = fixture.snapshot(project)
        provider = fixture.ProviderState()
        provider.active_case = CASE_ID
        provider.calls[CASE_ID] = ARGUMENTS
        provider_socket = socket.socket()
        provider_socket.bind(("127.0.0.1", 0))
        port = provider_socket.getsockname()[1]
        provider_socket.close()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", port), fixture.provider_handler(provider))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        output = artifacts / "native-invalid-utf8-read-observations.json"
        observation = {
            "case_id": CASE_ID,
            "arguments": ARGUMENTS,
            "fixture_bytes_hex": FILE_BYTES.hex(),
            "fixture_before": before,
            "events": [],
            "cleanup": {},
        }
        agent = None
        primary_failure = None
        secondary_failures = []
        try:
            agent = directory_test.JsonlAgent(
                binary,
                artifacts / ("enc01-" + uuid.uuid4().hex + ".sqlite"),
                project,
                "http://127.0.0.1:" + str(port) + "/v1",
                bun,
                host,
                permission_config=permission_config,
            )
            agent.wait_ready()
            session_id = "read-enc01"
            item_id = "item-enc01"
            observation["create"] = agent.request("session.create", sessionID=session_id)
            observation["prompt"] = agent.request(
                "session.prompt", sessionID=session_id, itemID=item_id, text="Read the requested file."
            )
            observation["terminal"] = agent.wait_terminal(session_id, item_id)
            observation["history"] = agent.request("session.history", sessionID=session_id)
            observation["events"] = list(agent.events)
            observation["provider_requests"] = list(provider.requests)
            observation["provider_content"] = provider.calls.get(CASE_ID + "_content")
            observation["fixture_after_read"] = fixture.snapshot(project)
            persist(output, observation)
        except BaseException as error:
            primary_failure = error
            raise
        finally:
            def record_secondary(phase, error):
                secondary_failures.append({"phase": phase, "error": type(error).__name__})
                observation["secondary_failures"] = list(secondary_failures)

            try:
                if agent:
                    observation["cleanup"] = agent.close()
            except Exception as error:
                observation["cleanup_error"] = type(error).__name__
                record_secondary("cleanup", error)
            try:
                if agent:
                    observation["events"] = list(agent.events)
                observation["provider_requests"] = list(provider.requests)
                observation["provider_content"] = provider.calls.get(CASE_ID + "_content")
                observation["provider_errors"] = list(provider.errors)
                observation["provider_closed"] = None
            except Exception as error:
                observation["observation_capture_error"] = type(error).__name__
                record_secondary("observation_capture", error)
            try:
                server.shutdown()
            except Exception as error:
                observation["provider_shutdown_error"] = type(error).__name__
                record_secondary("provider_shutdown", error)
            try:
                server.server_close()
            except Exception as error:
                observation["provider_close_error"] = type(error).__name__
                record_secondary("provider_close", error)
            try:
                thread.join(timeout=1)
                observation["provider_closed"] = not thread.is_alive()
            except Exception as error:
                observation["provider_close_wait_error"] = type(error).__name__
                record_secondary("provider_close_wait", error)
            try:
                observation["fixture_after"] = fixture.snapshot(project)
            except Exception as error:
                observation["fixture_snapshot_error"] = type(error).__name__
                record_secondary("fixture_snapshot", error)
            try:
                persist(output, observation)
            except Exception as error:
                observation["persist_error"] = type(error).__name__
                record_secondary("persist", error)
            if secondary_failures:
                diagnostic = "; ".join(item["phase"] + ":" + item["error"] for item in secondary_failures)
                if primary_failure is None:
                    raise AssertionError("observation or cleanup failed after the case: " + diagnostic)
                if hasattr(primary_failure, "add_note"):
                    primary_failure.add_note("Secondary observation/cleanup failure: " + diagnostic)
                print("Secondary observation/cleanup failure: " + diagnostic, file=sys.stderr)

        self.assertTrue(observation["create"].get("ok"), "session.create failed")
        self.assertTrue(observation["prompt"].get("ok"), "session.prompt failed")
        self.assertEqual(observation["fixture_bytes_hex"], "41ff420a")
        self.assertEqual(observation["terminal"].get("event"), "execution.completed")
        self.assertEqual(observation["terminal"].get("steps"), 2)
        event = next(item for item in observation["events"] if item.get("event") == "tool.completed" and item.get("callID") == CALL_ID)
        self.assertIs(event.get("isError"), False)
        self.assertEqual(event.get("content"), CONTENT)
        self.assertEqual(event.get("output"), PAGE)
        self.assertNotIn("next", event["output"])
        self.assertEqual(event.get("itemID"), "item-enc01")
        messages = observation["history"].get("result", {}).get("messages", [])
        tool_messages = [item for item in messages if item.get("role") == "tool" and item.get("tool_call_id") == CALL_ID]
        self.assertEqual(len(tool_messages), 1)
        self.assertEqual(tool_messages[0].get("content"), CONTENT)
        self.assertEqual(observation["provider_content"], CONTENT)
        requests = observation["provider_requests"]
        self.assertEqual(len(requests), 2)
        self.assertTrue(any(item.get("role") == "assistant" and any(call.get("id") == CALL_ID for call in item.get("tool_calls", [])) for item in requests[1].get("messages", [])))
        self.assertTrue(any(item.get("role") == "tool" and item.get("tool_call_id") == CALL_ID and item.get("content") == CONTENT for item in requests[1].get("messages", [])))
        self.assertEqual([item.get("content") for item in messages if item.get("role") == "assistant"][-1], "FILE_DONE")
        self.assertEqual(observation["fixture_before"], observation["fixture_after"])
        self.assertEqual(observation["provider_errors"], [])
        self.assertTrue(observation["provider_closed"])
        cleanup = observation["cleanup"]
        self.assertTrue(cleanup.get("close_reply", {}).get("ok"))
        self.assertIn("result", cleanup["close_reply"])
        self.assertIsNone(cleanup["close_reply"]["result"])
        self.assertEqual(cleanup.get("exit_code"), 0)
        self.assertTrue(cleanup.get("reaped"))
        self.assertLessEqual(cleanup.get("elapsed_ms", 10_001), 10_000)
        self.assertFalse(cleanup.get("forced"))
        self.assertTrue(cleanup.get("reader_stopped"))
