#!/usr/bin/env python3
"""Replay a public Claude JSONL recording as the Claude Agent child process."""

import json
import os
import time
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def emit(row):
    sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def receive():
    line = sys.stdin.readline()
    return json.loads(line) if line else None


def main():
    recording = [json.loads(line) for line in (ROOT / "recording.jsonl").read_text().splitlines()]
    delayed = (ROOT / "delay-response").exists()
    (ROOT / "observed-max-tokens").write_text(os.environ.get("CLAUDE_CODE_MAX_OUTPUT_TOKENS", ""))
    init = receive()
    if init is None or init.get("type") != "control_request" or init.get("request", {}).get("subtype") != "initialize":
        return 3
    current_callbacks = {}
    recorded_callbacks = {}
    for hook_type, hooks in init.get("request", {}).get("hooks", {}).items():
        current_callbacks[hook_type] = [callback for hook in hooks for callback in hook.get("hookCallbackIds", [])]
    current_request_id = init.get("request_id")
    for row in recording:
        message = row.get("message", {})
        request = message.get("request", {})
        if row.get("from") != "claude" or request.get("subtype") != "hook_callback":
            continue
        hook_type = request.get("input", {}).get("hook_event_name")
        recorded_callbacks.setdefault(hook_type, [])
        if request.get("callback_id") not in recorded_callbacks[hook_type]:
            recorded_callbacks[hook_type].append(request.get("callback_id"))
    callbacks = {}
    for hook_type, recorded in recorded_callbacks.items():
        for recorded_id, current_id in zip(recorded, current_callbacks.get(hook_type, [])):
            callbacks[recorded_id] = current_id
    process_session = next((arg.split("=", 1)[1] for arg in sys.argv[1:] if arg.startswith("--session-id=")), None)
    recorded_session = next((row.get("message", {}).get("session_id") for row in recording if row.get("from") == "claude" and row.get("message", {}).get("session_id")), None)
    for row in recording:
        if row.get("from") == "spawn":
            continue
        message = row.get("message", {})
        if row.get("from") == "sdk":
            if message.get("type") == "control_request" and message.get("request", {}).get("subtype") == "initialize":
                continue
            actual = receive()
            while actual and actual.get("type") == "control_request" and actual.get("request", {}).get("subtype") == "interrupt":
                emit({"type": "control_response", "response": {"subtype": "success", "request_id": actual.get("request_id"), "response": {"still_queued": []}}})
                actual = receive()
            if actual is None:
                return 0
            if message.get("type") == "user" and actual.get("type") != "user":
                return 4
            if message.get("type") == "user" and actual.get("message", {}).get("content") != message.get("message", {}).get("content"):
                return 9
            if message.get("type") == "control_response":
                if actual.get("type") != "control_response":
                    return 5
                expected = message.get("response", {}).get("response", {}).get("mcp_response")
                received = actual.get("response", {}).get("response", {}).get("mcp_response")
                if expected and received is None:
                    return 6
                if expected and expected.get("result", {}).get("content") != received.get("result", {}).get("content"):
                    return 8
                continue
            if message.get("type") == "control_request":
                subtype = message.get("request", {}).get("subtype")
                if actual.get("type") != "control_request" or actual.get("request", {}).get("subtype") != subtype:
                    return 7
                current_request_id = actual.get("request_id")
                continue
        if row.get("from") == "claude":
            if delayed and message.get("type") == "stream_event":
                time.sleep(1)
            message = json.loads(json.dumps(message))
            if message.get("type") == "control_response":
                message["response"]["request_id"] = current_request_id
            if process_session and recorded_session:
                message = json.loads(json.dumps(message).replace(recorded_session, process_session))
            if message.get("type") == "control_request":
                request = message.get("request", {})
                if request.get("subtype") == "hook_callback":
                    request["callback_id"] = callbacks.get(request.get("callback_id"), request.get("callback_id"))
            emit(message)
    if not any(row.get("from") == "claude" and row.get("message", {}).get("type") == "result" for row in recording):
        return 0
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        if request.get("type") == "control_request" and request.get("request", {}).get("subtype") == "interrupt":
            emit({"type": "control_response", "response": {"subtype": "success", "request_id": request.get("request_id"), "response": {"still_queued": []}}})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
