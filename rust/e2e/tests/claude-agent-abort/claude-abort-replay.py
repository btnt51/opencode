#!/usr/bin/env python3
"""Portable public JSONL child-process fixture for stream cancellation tests."""

import json
import queue
import sys
import threading
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
AUDIT = ROOT / "audit.json"
WAITING = ROOT / "result-waiting"
RELEASE = ROOT / "release-result"
LAUNCHES = ROOT / "launches.jsonl"


def emit(value):
    sys.stdout.write(json.dumps(value, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def main():
    with LAUNCHES.open("a") as output:
        output.write("launch\n")
    recording = [json.loads(line) for line in (ROOT / "fixtures" / "text-cancel.jsonl").read_text().splitlines()]
    incoming = queue.Queue()
    observed = []

    def read_stdin():
        for line in sys.stdin:
            try:
                incoming.put(json.loads(line))
            except json.JSONDecodeError:
                continue
        incoming.put(None)

    threading.Thread(target=read_stdin, daemon=True).start()

    def receive(timeout=30):
        try:
            return incoming.get(timeout=timeout)
        except queue.Empty:
            return None

    init = receive()
    if not init or init.get("type") != "control_request" or init.get("request", {}).get("subtype") != "initialize":
        return 2
    init_response = next(row["message"] for row in recording if row.get("from") == "claude" and row.get("message", {}).get("type") == "control_response")
    init_response["response"]["request_id"] = init.get("request_id")
    emit(init_response)

    process_session = next((arg.split("=", 1)[1] for arg in sys.argv[1:] if arg.startswith("--session-id=")), None)
    index = 0
    while index < len(recording):
        row = recording[index]
        if row.get("from") == "sdk" and row.get("message", {}).get("type") == "user":
            actual = receive()
            if actual is None or actual.get("type") != "user":
                return 3
            content = actual.get("message", {}).get("content", [])
            text = "".join(piece.get("text", "") for piece in content if piece.get("type") == "text")
            observed.append({"type": "user", "content": content})
            expected = "Write a very long numbered list of 500 different animal names. Start immediately." if len(observed) == 1 else "Continue"
            if text != expected:
                return 4
            index += 1
            while index < len(recording):
                current = recording[index]
                if current.get("from") == "sdk" and current.get("message", {}).get("type") == "user":
                    break
                if current.get("from") == "sdk" and current.get("message", {}).get("type") == "control_request":
                    request = current["message"]
                    if request.get("request", {}).get("subtype") != "interrupt":
                        index += 1
                        continue
                    control = receive(timeout=45)
                    if control is None or control.get("type") != "control_request" or control.get("request", {}).get("subtype") != "interrupt":
                        return 5
                    observed.append({"type": "shutdown-interrupt" if sum(item.get("type") == "user" for item in observed) == 2 else "interrupt"})
                    emit({"type": "control_response", "response": {"subtype": "success", "request_id": control.get("request_id"), "response": {"still_queued": []}}})
                    index += 1
                    continue
                if current.get("from") == "claude":
                    message = current["message"]
                    if message.get("type") == "result" and len(observed) == 2:
                        WAITING.write_text("result-waiting")
                        deadline = time.monotonic() + 4
                        while not RELEASE.exists() and time.monotonic() < deadline:
                            time.sleep(0.01)
                        if not RELEASE.exists():
                            return 6
                    if process_session and message.get("session_id"):
                        message["session_id"] = process_session
                    if message.get("type") != "control_response":
                        emit(message)
                index += 1
            continue
        index += 1

    AUDIT.write_text(json.dumps(observed, separators=(",", ":")))
    while True:
        request = incoming.get()
        if request is None:
            return 0
        if request.get("type") == "control_request" and request.get("request", {}).get("subtype") == "interrupt":
            observed.append({"type": "shutdown-interrupt"})
            AUDIT.write_text(json.dumps(observed, separators=(",", ":")))
            emit({"type": "control_response", "response": {"subtype": "success", "request_id": request.get("request_id"), "response": {"still_queued": []}}})


if __name__ == "__main__":
    raise SystemExit(main())
