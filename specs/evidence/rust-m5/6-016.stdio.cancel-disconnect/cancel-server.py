"""Одноразовый локальный MCP с наблюдаемой отменой и двумя режимами завершения."""
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time


def record(event, **details):
    with Path("cancel-events.jsonl").open("a", encoding="utf-8") as output:
        print(json.dumps({"event": event, "monotonic_ns": time.monotonic_ns(), **details}), file=output)


mode = os.environ["MCP_CANCEL_MODE"]
assert mode in ("cooperative", "hold")
stop = threading.Event()
worker = None
pending = None


def wait_for_cancellation():
    record("pending", request_id=pending)
    if stop.wait(30):
        record("stopped", request_id=pending)
        return
    record("watchdog")
    os._exit(93)


def ignore_term(signum, frame):
    record("term")


if mode == "hold":
    signal.signal(signal.SIGTERM, ignore_term)

record("start", mode=mode, pid=os.getpid(), cwd=str(Path.cwd()), network=os.readlink("/proc/self/ns/net"),
       marker=os.getenv("MCP_CATALOG_MARKER"), inherited="MCP_CATALOG_PRIVATE" in os.environ)
for line in sys.stdin:
    frame = json.loads(line)
    method = frame.get("method")
    record("received", method=method, request_id=frame.get("id"))
    if method == "notifications/cancelled":
        target = frame.get("params", {}).get("requestId")
        matches = pending is not None and type(target) is type(pending) and target == pending
        record("cancel", request_id=target, matches=matches, version=frame.get("jsonrpc"), has_id="id" in frame)
        if matches and mode == "cooperative":
            stop.set()
            worker.join()
        continue
    if "id" not in frame:
        continue
    response = {"jsonrpc": "2.0", "id": frame["id"]}
    if method == "initialize":
        response["result"] = {
            "protocolVersion": frame["params"]["protocolVersion"],
            "serverInfo": {"name": "echo", "version": "1.0.0", "title": "Local catalog fixture"},
            "capabilities": {"tools": {}},
            "instructions": "Local echo catalog marker.",
        }
    elif method == "tools/list":
        response["result"] = {"tools": [{
            "name": "echo",
            "description": "Return one message.",
            "inputSchema": {
                "type": "object",
                "properties": {"message": {"type": "string", "description": "Catalog message"}},
                "required": ["message"],
            },
        }]}
    elif method == "tools/call":
        pending = frame["id"]
        params = frame["params"]
        record("call", name=params["name"], arguments=params["arguments"], request_id=pending)
        worker = threading.Thread(target=wait_for_cancellation, daemon=True)
        worker.start()
        continue
    else:
        response["error"] = {"code": -32601, "message": "Method not found"}
    print(json.dumps(response), flush=True)
record("eof")
if mode == "hold" and worker is not None:
    worker.join()
if worker is not None and not stop.is_set():
    record("missing_cancel")
record("exit")
