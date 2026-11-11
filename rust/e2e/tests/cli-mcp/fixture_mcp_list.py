#!/usr/bin/env python3
"""Small stdio MCP fixture for the public `mcp list` reference case."""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def record(path, value):
    with Path(path).open("a", encoding="utf-8") as transcript:
        transcript.write(json.dumps(value, separators=(",", ":")) + "\n")
        transcript.flush()


mode, transcript_path = sys.argv[1:]
record(
    transcript_path,
    {
        "event": "startup",
        "pid": os.getpid(),
        "mode": mode,
        "started_at": datetime.now(timezone.utc).isoformat(),
    },
)

for line in sys.stdin:
    try:
        request = json.loads(line)
    except json.JSONDecodeError:
        record(transcript_path, {"event": "invalid_json", "line": line.rstrip("\n")})
        continue

    record(transcript_path, {"event": "request", "request": request})
    method = request.get("method") if isinstance(request, dict) else None

    if mode == "failed" and method == "initialize":
        record(transcript_path, {"event": "intentional_exit", "code": 23})
        raise SystemExit(23)

    response = None
    if method == "initialize":
        params = request.get("params", {})
        response = {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "result": {
                "protocolVersion": params.get("protocolVersion"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mcplist-fixture", "version": "1"},
            },
        }
    elif method == "tools/list":
        response = {"jsonrpc": "2.0", "id": request.get("id"), "result": {"tools": []}}
    elif method == "notifications/initialized":
        pass
    else:
        record(transcript_path, {"event": "unexpected_request", "request": request})

    if response is not None:
        sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
        sys.stdout.flush()

record(transcript_path, {"event": "stdin_closed", "intended_exit": 0})
