"""Black-box native JSONL checks for a missing read path."""

import hashlib
import http.server
import json
import os
import pathlib
import queue
import socket
import sys
import subprocess
import threading
import time
import unittest
import uuid

import original_directory_observer as fixture
import test_native_directory_read as directory_test


CASE_ID = "MISS01"
MISSING_PATH = "cases/missing-da77f4975c0049df84df93372a80f2f9.txt"
ERROR_TEXT = "File not found: " + MISSING_PATH
MODEL_ERROR = json.dumps({"error": {"type": "tool.execution", "message": ERROR_TEXT}, "content": []}, separators=(",", ":"))
CALL_ID = "read-call-" + CASE_ID


def response_chunk(delta, finish=None):
    return fixture.sse_chunk({
        "id": "missing-" + CASE_ID,
        "object": "chat.completion.chunk",
        "created": 1,
        "model": "local",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
    })


def digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return {"length": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest()}


def provider_snapshot(requests):
    return [{
        "roles": [item.get("role") for item in messages],
        "assistant_text": [digest(item.get("content", "")) for item in messages if item.get("role") == "assistant"],
        "tool_calls": [call.get("id") for item in messages if item.get("role") == "assistant" for call in item.get("tool_calls", [])],
        "tool_results": [{"call_id": item.get("tool_call_id"), "content": digest(item.get("content", ""))} for item in messages if item.get("role") == "tool"],
    } for messages in requests]


def persist(path, observation):
    events = observation.get("events") or observation.get("first_events", [])
    tool_event = next((item for item in events if item.get("event") == "tool.completed" and item.get("callID") == CALL_ID), {})
    history = observation.get("history_after_read", {}).get("result", {})
    messages = history.get("messages", [])
    tool = next((item for item in messages if item.get("role") == "tool" and item.get("tool_call_id") == CALL_ID), {})
    provider_messages = observation.get("provider_second_messages") or []
    projection = {
        "case_id": observation.get("case_id"),
        "arguments": observation.get("arguments"),
        "fixture_before": observation.get("fixture_before"),
        "fixture_after": observation.get("fixture_after"),
        "tool_event": {"isError": tool_event.get("isError"), "type": (tool_event.get("output") or {}).get("type"),
                       "code": (tool_event.get("output") or {}).get("code"), "message": digest(tool_event.get("content", ""))},
        "history_tool": {"call_id": tool.get("tool_call_id"), "content": digest(tool.get("content", ""))},
        "provider_second_request": {"call_ids": [call.get("id") for item in provider_messages if item.get("role") == "assistant" for call in item.get("tool_calls", [])],
                                    "tool_results": [{"call_id": item.get("tool_call_id"), "content": digest(item.get("content", ""))} for item in provider_messages if item.get("role") == "tool"]},
        "terminal_events": [{"event": item.get("event"), "itemID": item.get("itemID")} for item in events if item.get("event") in ("execution.completed", "execution.failed", "execution.interrupted")],
        "next_prompt_ok": (observation.get("next_prompt") or {}).get("ok"),
        "next_terminal_event": (observation.get("next_terminal") or {}).get("event"),
        "provider_request_count": len(observation.get("provider_requests") or observation.get("provider_requests_after_read", [])),
        "provider_requests_safe": observation.get("provider_requests_safe", []),
        "cleanup": observation.get("cleanup"),
        "provider_closed": observation.get("provider_closed"),
    }
    path.write_text(json.dumps(projection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class MissingProvider:
    def __init__(self):
        self.requests = []
        self.errors = []
        self.lock = threading.Lock()

    def handler(self):
        state = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, _format, *_args):
                return

            def do_POST(self):
                if self.path != "/v1/chat/completions":
                    self.send_error(404)
                    return
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                messages = body.get("messages", [])
                with state.lock:
                    state.requests.append(messages)
                    index = len(state.requests)
                    if index == 1:
                        chunks = response_chunk({"role": "assistant", "tool_calls": [{
                            "index": 0,
                            "id": CALL_ID,
                            "type": "function",
                            "function": {"name": "read", "arguments": json.dumps({"path": MISSING_PATH}, separators=(",", ":"))},
                        }]})
                        chunks += response_chunk({}, "tool_calls") + "data: [DONE]\n\n"
                    elif index == 2:
                        result = next((item for item in reversed(messages) if item.get("role") == "tool"), None)
                        if not result or result.get("tool_call_id") != CALL_ID:
                            state.errors.append("read error continuation missing the public call ID")
                        state.error_content = result.get("content") if result else None
                        if state.error_content != MODEL_ERROR:
                            state.errors.append("read error continuation did not contain the expected public error envelope")
                        chunks = response_chunk({"role": "assistant", "content": "FILE_DONE"})
                        chunks += response_chunk({}, "stop") + "data: [DONE]\n\n"
                    elif index == 3:
                        chunks = response_chunk({"role": "assistant", "content": "NEXT_DONE"})
                        chunks += response_chunk({}, "stop") + "data: [DONE]\n\n"
                    else:
                        state.errors.append("unexpected extra provider request")
                        self.send_error(500)
                        return
                encoded = chunks.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)
                self.wfile.flush()

        return Handler



class NativeMissingRead(unittest.TestCase):
    def test_missing_read_error_continues_and_next_prompt_runs(self):
        binary = os.environ["OPENCODE_RUST_BIN"]
        bun = os.environ["OPENCODE_BUN"]
        host = os.environ["OPENCODE_BRIDGE_HOST"]
        permission_config = pathlib.Path(os.environ["OPENCODE_EPIC5_PERMISSION_CONFIG"]).resolve()
        project = pathlib.Path(os.environ["OPENCODE_EPIC5_PROJECT"]).resolve()
        artifacts = pathlib.Path(os.environ["OPENCODE_EPIC5_ARTIFACTS"]).resolve()
        project.mkdir(parents=True, exist_ok=True)
        artifacts.mkdir(parents=True, exist_ok=True)
        fixture.make_fixtures(project)
        before = fixture.snapshot(project)
        if MISSING_PATH in before:
            raise AssertionError("the uniquely named missing path must be absent before the case starts")
        provider = MissingProvider()
        provider_socket = socket.socket()
        provider_socket.bind(("127.0.0.1", 0))
        port = provider_socket.getsockname()[1]
        provider_socket.close()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", port), provider.handler())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        observation = {"case_id": CASE_ID, "arguments": {"path": MISSING_PATH}, "fixture_before": before, "events": [], "cleanup": {}}
        output = artifacts / "native-missing-read-observations.json"
        agent = None
        primary_failure = None
        secondary_failures = []
        try:
            agent = directory_test.JsonlAgent(binary, artifacts / ("miss01-" + uuid.uuid4().hex + ".sqlite"), project,
                               "http://127.0.0.1:" + str(port) + "/v1", bun, host, permission_config=permission_config)
            agent.wait_ready()
            session_id = "read-miss01"
            item_id = "item-miss01"
            observation["create"] = agent.request("session.create", sessionID=session_id)
            observation["prompt"] = agent.request("session.prompt", sessionID=session_id, itemID=item_id,
                                                    text="Read the requested file.")
            observation["first_terminal"] = agent.wait_terminal(session_id, item_id)
            observation["history_after_read"] = agent.request("session.history", sessionID=session_id)
            observation["first_events"] = list(agent.events)
            observation["provider_requests_after_read"] = list(provider.requests)
            observation["provider_error_content"] = provider.error_content if hasattr(provider, "error_content") else None
            observation["provider_second_messages"] = provider.requests[1] if len(provider.requests) > 1 else None
            persist(output, observation)
            second_item = "item-miss01-next"
            observation["next_prompt"] = agent.request("session.prompt", sessionID=session_id, itemID=second_item,
                                                         text="Continue with the next check.")
            observation["next_terminal"] = agent.wait_terminal(session_id, second_item)
            observation["history_after_next"] = agent.request("session.history", sessionID=session_id)
            observation["events"] = list(agent.events)
            observation["provider_requests"] = list(provider.requests)
            observation["provider_error_content"] = provider.error_content if hasattr(provider, "error_content") else None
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
                observation["provider_requests_safe"] = provider_snapshot(provider.requests)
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
        self.assertTrue(observation["prompt"].get("ok"), "initial session.prompt failed")
        event = next(item for item in observation["first_events"] if item.get("event") == "tool.completed" and item.get("callID") == CALL_ID)
        self.assertIs(event.get("isError"), True, "missing read did not publish isError:true")
        self.assertEqual(event.get("output"), {"type": "error", "code": "NOT_FOUND", "message": ERROR_TEXT})
        self.assertEqual(event.get("content"), MODEL_ERROR)
        history = observation["history_after_read"].get("result", {})
        messages = history.get("messages", [])
        tool = next(item for item in messages if item.get("role") == "tool" and item.get("tool_call_id") == CALL_ID)
        self.assertEqual(tool.get("content"), MODEL_ERROR)
        self.assertEqual(observation["provider_error_content"], MODEL_ERROR)
        self.assertEqual(len(observation["provider_requests_after_read"]), 2)
        assistant_after_read = [item for item in messages if item.get("role") == "assistant"]
        self.assertEqual(assistant_after_read[-1].get("content"), "FILE_DONE")
        second_messages = observation["provider_second_messages"]
        self.assertTrue(any(item.get("role") == "assistant" and any(call.get("id") == CALL_ID for call in item.get("tool_calls", [])) for item in second_messages))
        self.assertTrue(any(item.get("role") == "tool" and item.get("tool_call_id") == CALL_ID and item.get("content") == MODEL_ERROR for item in second_messages))
        self.assertEqual(observation["first_terminal"].get("event"), "execution.completed")
        self.assertTrue(observation["next_prompt"].get("ok"), "fresh session.prompt failed")
        self.assertEqual(observation["next_terminal"].get("event"), "execution.completed")
        next_messages = observation["history_after_next"].get("result", {}).get("messages", [])
        self.assertEqual([item.get("content") for item in next_messages if item.get("role") == "assistant"][-1], "NEXT_DONE")
        self.assertEqual(len(observation["provider_requests"]), 3)
        self.assertEqual(observation["fixture_before"], observation["fixture_after"])
        self.assertNotIn(MISSING_PATH, observation["fixture_after"])
        self.assertTrue(observation["cleanup"].get("close_reply", {}).get("ok"), "public close failed")
        self.assertEqual(observation["cleanup"].get("close_reply", {}).get("result"), None)
        self.assertEqual(observation["cleanup"].get("exit_code"), 0)
        self.assertTrue(observation["cleanup"].get("reaped"))
        self.assertLessEqual(observation["cleanup"].get("elapsed_ms", 10_001), 10_000)
        self.assertFalse(observation["cleanup"].get("forced"))
        self.assertTrue(observation["cleanup"].get("reader_stopped"), "native stdout and stderr readers did not stop")
        self.assertTrue(observation["provider_closed"])
        self.assertEqual(provider.errors, [])


if __name__ == "__main__":
    unittest.main()
