import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).parent
source = root / "reference.json.gz"
assert hashlib.sha256(source.read_bytes()).hexdigest() == "e2914e14a38f306ccf17d696401428f0805a5c529af028e89a5cefdb3526713b"
with gzip.open(source) as stream:
    receipt = json.load(stream)
empty, active = receipt["profiles"]
assert [p["name"] for p in (empty, active)] == ["empty", "active"]
public = {"version": empty["version"], "profiles": {}}
for profile in (empty, active):
    step = profile["attempts"][-1]
    assert step["mode"] == "reject"
    assert step["before"] == step["after"] and step["updated_list"] == [step["after"]]
    assert step["servers_before"] == step["servers_after"]
    assert step["waiting"]["time"] == step["start"]["time"] == step["result"]["time"]
    assert step["result"] == step["again"]
    if profile is active:
        assert step["previous"] == profile["attempts"][0]["result"]
        assert step["previous"]["status"] == "complete"
    requests = profile["requests"][step["request_start"]:step["request_end"]]
    public["profiles"][profile["name"]] = {
        "connections": len(step["before"]["connections"]),
        "status": step["servers_after"][0]["status"],
        "callback": step["landing"],
        "terminal": {k: v for k, v in step["result"].items() if k != "time"},
        "duration_ms": step["result"]["time"]["expires"] - step["result"]["time"]["created"],
        "requests": [{k: v for k, v in r.items() if k in ("method", "path", "rpc", "status", "absent", "session")} for r in requests],
    }

call, = active["calls"]
user, tool, answer, idle = call["history"]
block, = tool["content"]
public["retained"] = {
    "prompt": user["text"],
    "message": block["state"]["input"]["message"],
    "name": block["name"],
    "call_id": block["id"],
    "result": block["state"]["content"][0]["text"],
    "finish": answer["content"][0]["text"],
    "outcome": idle["outcome"],
}
assert active["executions"] == [public["retained"]["message"]]
(root / "public.json").write_text(json.dumps(public, ensure_ascii=False, indent=2) + "\n")
