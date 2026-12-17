"""Одноразовый сервер четырёх исходов вызова MCP через stdio."""
import json
import os
from pathlib import Path
import sys
import time


def record(event, **details):
    with Path("call-events.jsonl").open("a", encoding="utf-8") as output:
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
    elif method == "tools/call":
        params = frame["params"]
        record("call", name=params["name"], arguments=params["arguments"], request_id=frame["id"])
        value = params["arguments"]["message"]
        if value == "STDIO_SUCCESS":
            response["result"] = {"content": [{"type": "text", "text": "Echo: STDIO_SUCCESS"}]}
        elif value == "STDIO_ISERROR":
            response["result"] = {"isError": True, "content": [{"type": "text", "text": "fixture isError failure"}]}
        elif value == "STDIO_PROTOCOL_ERROR":
            response["error"] = {"code": -32000, "message": "fixture protocol failure"}
        elif value == "STDIO_TIMEOUT":
            time.sleep(3.2)
            response["result"] = {"content": [{"type": "text", "text": "LATE_STDIO_SUCCESS"}]}
        else:
            response["error"] = {"code": -32602, "message": "Unexpected input"}
        record("response", frame=response)
    else:
        response["error"] = {"code": -32601, "message": "Method not found"}
    print(json.dumps(response), flush=True)
record("eof")
