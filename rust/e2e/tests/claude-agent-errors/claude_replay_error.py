#!/usr/bin/env python3
"""Synthetic local replay for public Claude Agent error coverage."""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def record(stage, **fields):
    row = {"stage": stage, "time": time.monotonic(), **fields}
    with (ROOT / "process.jsonl").open("a") as journal:
        journal.write(json.dumps(row, separators=(",", ":")) + "\n")


def emit(value):
    kind = value.get("type")
    stage = "result" if kind == "result" else "idle" if kind == "system" and value.get("subtype") == "session_state_changed" and value.get("state") == "idle" else "output"
    record(stage, type=kind, subtype=value.get("subtype"), request_id=value.get("response", {}).get("request_id"), api_error_status=value.get("api_error_status"), is_error=value.get("is_error"), is_api_error_message=value.get("is_api_error_message"), result=value.get("result"), error=value.get("error"))
    sys.stdout.write(json.dumps(value, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def main():
    record("started")
    recording = [json.loads(line) for line in (ROOT / "recording.jsonl").read_text().splitlines()]
    startup = [json.loads(line) for line in (ROOT / "startup.jsonl").read_text().splitlines()]
    init_request = json.loads(sys.stdin.readline())
    request = init_request.get("request", {})
    record("input", type=init_request.get("type"), subtype=request.get("subtype"), request_id=init_request.get("request_id"))
    if init_request.get("type") != "control_request" or request.get("subtype") != "initialize":
        return 2
    init = next(row["message"] for row in startup if row.get("from") == "claude" and row.get("message", {}).get("type") == "control_response")
    init["response"]["request_id"] = init_request["request_id"]
    emit(init)
    user = json.loads(sys.stdin.readline())
    record("input", type=user.get("type"), content=user.get("message", {}).get("content"))
    if user.get("type") != "user":
        return 3
    record("user_segment", content=user.get("message", {}).get("content"))
    recorded_session = next((row.get("message", {}).get("session_id") for row in recording if row.get("from") == "claude" and row.get("message", {}).get("session_id")), None)
    process_session = next((arg.split("=", 1)[1] for arg in sys.argv[1:] if arg.startswith("--session-id=")), None)
    for row in recording:
        if row.get("from") != "claude":
            continue
        message = row.get("message", {})
        if recorded_session and process_session:
            message = json.loads(json.dumps(message).replace(recorded_session, process_session))
        emit(message)
    for line in sys.stdin:
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        request = value.get("request", {})
        record("input", type=value.get("type"), subtype=request.get("subtype"), request_id=value.get("request_id"))
        if value.get("type") == "control_request" and request.get("subtype") == "interrupt":
            record("interrupt_received", request_id=value.get("request_id"))
            emit({"type": "control_response", "response": {"request_id": value.get("request_id"), "subtype": "success", "response": {"still_queued": []}}})
            record("interrupt_receipt", request_id=value.get("request_id"))
    record("eof")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
