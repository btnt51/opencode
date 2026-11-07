#!/usr/bin/env python3
"""Test-owned host used by the M1F supervisor qualification tests."""

import json
import os
import subprocess
import sys
import time


def emit(value):
    sys.stdout.write(json.dumps(value, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def main():
    mode = os.path.basename(__file__).removesuffix(".py").removeprefix("host-")
    marker = os.path.join(os.path.dirname(__file__), mode + ".pid")
    with open(marker, "a", encoding="utf-8") as handle:
        handle.write(str(os.getpid()))
        handle.flush()

    if mode == "cpu":
        while True:
            pass

    if mode == "block":
        while sys.stdin.buffer.read(1):
            pass
        time.sleep(60)
        return 0

    if mode == "traffic":
        count = 0
        while True:
            emit({"id": count, "ok": True, "result": "x" * 8192})
            count += 1

    if mode == "descendant":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        with open(os.path.join(os.path.dirname(__file__), "descendant.childpid"), "w", encoding="utf-8") as handle:
            handle.write(str(child.pid))
        os._exit(17)

    if mode == "malformed_utf8":
        sys.stdout.buffer.write(b"\xff\xfe\n")
        sys.stdout.buffer.flush()
        time.sleep(60)
        return 0

    if mode == "malformed_json":
        sys.stdout.write("M1F_SENTINEL_NOT_JSON\n")
        sys.stdout.flush()
        time.sleep(60)
        return 0

    if mode == "invalid_envelope":
        sys.stdout.write('{"id":true,"ok":true,"result":{}}\n')
        sys.stdout.flush()
        time.sleep(60)
        return 0

    if mode in ("event", "event_metadata"):
        for raw in sys.stdin.buffer:
            request = json.loads(raw)
            if request.get("op") == "close":
                emit({"id": request.get("id"), "ok": True, "result": None})
                return 0
            if mode == "event_metadata":
                emit({"stream": "s", "seq": 0, "event": {}, "id": "metadata"})
                emit({"id": request.get("id"), "ok": True, "result": None})
                continue
            emit({"stream": "test-stream", "seq": 0, "event": {"type": "text-delta", "text": "ok"}})
            emit({"id": request.get("id"), "ok": True, "result": None})

    if mode == "incomplete_eof":
        sys.stdout.write('{"id":1')
        sys.stdout.flush()
        return 0

    if mode == "final_without_lf":
        request = json.loads(sys.stdin.buffer.readline())
        sys.stdout.write(json.dumps({"id": request.get("id"), "ok": True, "result": None}, separators=(",", ":")))
        sys.stdout.flush()
        return 0

    if mode == "oversized":
        sys.stdout.write("x" * 1048577 + "\n")
        sys.stdout.flush()
        time.sleep(60)
        return 0

    rpc_count = 0
    for raw in sys.stdin.buffer:
        try:
            request = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return 17
        if mode in ("unexpected_exit", "unexpected_exit0") and request.get("op") == "rpc.call":
            rpc_count += 1
            if rpc_count == 2:
                os._exit(0 if mode == "unexpected_exit0" else 17)
        if mode in ("unexpected_exit", "unexpected_exit0") and request.get("op") == "open":
            emit({"id": request.get("id"), "ok": False, "error": {"code": "INSTANCE_FAILED", "message": "recoverable fixture failure"}})
            continue
        if mode == "eof_fragment":
            sys.stdout.write('{"id":1')
            sys.stdout.flush()
            return 0
        if request.get("op") == "close":
            emit({"id": request.get("id"), "ok": True, "result": None})
            return 0
        emit({"id": request.get("id"), "ok": True, "result": {"echo": request}})


if __name__ == "__main__":
    main()
