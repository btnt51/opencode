"""Одноразовый источник каталога MCP. Все события остаются в рабочем каталоге."""
import json
import os
from pathlib import Path
import sys
import time


def record(event, **details):
    with Path("catalog-events.jsonl").open("a", encoding="utf-8") as output:
        print(json.dumps({"event": event, "monotonic_ns": time.monotonic_ns(), **details}), file=output)


record("start", pid=os.getpid(), cwd=str(Path.cwd()), network=os.readlink("/proc/self/ns/net"),
       marker=os.getenv("MCP_CATALOG_MARKER"), inherited="MCP_CATALOG_PRIVATE" in os.environ)
for line in sys.stdin:
    frame = json.loads(line)
    method = frame.get("method")
    record("received", method=method, request_id=frame.get("id"))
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
    else:
        response["error"] = {"code": -32601, "message": "Method not found"}
    print(json.dumps(response), flush=True)
record("eof")
