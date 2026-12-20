#!/usr/bin/env python3
"""Local Claude protocol replay with process and actual-input observations."""

import json
import os
import queue
import sys
import threading
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INCOMING = queue.Queue()
JOURNAL_LOCK = threading.Lock()


def record(stage, **fields):
    row = {"pid": os.getpid(), "ppid": os.getppid(), "stage": stage, "time": time.monotonic(), **fields}
    with JOURNAL_LOCK, (ROOT / "process.jsonl").open("a") as journal:
        journal.write(json.dumps(row, separators=(",", ":")) + "\n")


def emit(value):
    message_type = value.get("type")
    stage = "result" if message_type == "result" else "idle" if message_type == "system" and value.get("subtype") == "session_state_changed" and value.get("state") == "idle" else "output"
    record(stage, type=message_type, subtype=value.get("subtype"), request_id=value.get("response", {}).get("request_id"))
    sys.stdout.write(json.dumps(value, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def read_input():
    for line in sys.stdin:
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        request = value.get("request", {})
        record("input", type=value.get("type"), subtype=request.get("subtype"), request_id=value.get("request_id"), content=value.get("message", {}).get("content"))
        INCOMING.put(value)
    INCOMING.put(None)


def acknowledge_interrupt(request, response_template, idle_template=None, process_session=None, recorded_session=None):
    if idle_template is not None:
        idle = json.loads(json.dumps(idle_template))
        if process_session and recorded_session:
            idle = json.loads(json.dumps(idle).replace(recorded_session, process_session))
        emit(idle)
    response = json.loads(json.dumps(response_template))
    response["response"]["request_id"] = request.get("request_id")
    if process_session and recorded_session:
        response = json.loads(json.dumps(response).replace(recorded_session, process_session))
    emit(response)
    record("interrupt_receipt", request_id=request.get("request_id"))


def main():
    record("started")
    recording = [json.loads(line) for line in (ROOT / "recording.jsonl").read_text().splitlines()]
    segments = []
    current = None
    for row in recording:
        if row.get("from") == "sdk" and row.get("message", {}).get("type") == "user":
            if current is not None:
                segments.append(current)
            current = [row]
            continue
        if current is not None:
            current.append(row)
    if current is not None:
        segments.append(current)
    threading.Thread(target=read_input, daemon=True).start()
    first = INCOMING.get()
    if not first or first.get("type") != "control_request" or first.get("request", {}).get("subtype") != "initialize":
        return 2
    init_response = next(row["message"] for row in recording if row.get("from") == "claude" and row.get("message", {}).get("type") == "control_response")
    init_response["response"]["request_id"] = first["request_id"]
    emit(init_response)
    process_session = next((arg.split("=", 1)[1] for arg in sys.argv[1:] if arg.startswith("--session-id=")), None)
    recorded_session = next((row.get("message", {}).get("session_id") for row in recording if row.get("from") == "claude" and row.get("message", {}).get("session_id")), None)
    interrupt_response = next(row["message"] for row in reversed(recording) if row.get("from") == "claude" and row.get("message", {}).get("type") == "control_response")
    idle_template = next(row["message"] for row in reversed(recording) if row.get("from") == "claude" and row.get("message", {}).get("type") == "system" and row.get("message", {}).get("subtype") == "session_state_changed" and row.get("message", {}).get("state") == "idle")
    segment_index = 0
    while True:
        request = INCOMING.get()
        if request is None:
            return 0
        if request.get("type") == "control_request":
            subtype = request.get("request", {}).get("subtype")
            if subtype == "interrupt":
                record("interrupt_received", request_id=request.get("request_id"), subtype=subtype)
                acknowledge_interrupt(request, interrupt_response, idle_template, process_session, recorded_session)
            continue
        if request.get("type") != "user":
            continue
        if segment_index >= len(segments):
            return 3
        record("user_segment", index=segment_index, content=request.get("message", {}).get("content"))
        segment = segments[segment_index]
        segment_index += 1
        for row in segment[1:]:
            if row.get("from") == "sdk" and row.get("message", {}).get("type") == "control_request":
                expected_subtype = row["message"].get("request", {}).get("subtype")
                if expected_subtype == "interrupt":
                    incoming = INCOMING.get()
                    if incoming is None:
                        return 0
                    if incoming.get("type") == "control_request" and incoming.get("request", {}).get("subtype") == "interrupt":
                        record("interrupt_received", request_id=incoming.get("request_id"), subtype=expected_subtype)
                        acknowledge_interrupt(incoming, interrupt_response, process_session=process_session, recorded_session=recorded_session)
                continue
            if row.get("from") != "claude":
                continue
            message = json.loads(json.dumps(row["message"]))
            if message.get("type") == "control_response":
                continue
            if process_session and recorded_session:
                message = json.loads(json.dumps(message).replace(recorded_session, process_session))
            emit(message)
            if message.get("type") == "stream_event" and message.get("event", {}).get("type") == "content_block_delta" and (ROOT / "resource-gate").exists():
                (ROOT / "resource-waiting").write_text("waiting")
                while not (ROOT / "resource-release").exists():
                    time.sleep(0.01)
            if message.get("type") == "result":
                break


if __name__ == "__main__":
    raise SystemExit(main())
