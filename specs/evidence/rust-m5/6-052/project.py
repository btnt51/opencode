import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).parent
source = root / "reference.json.gz"
assert hashlib.sha256(source.read_bytes()).hexdigest() == "ee477a61617819c357106a0a16c61ab59ba83f2aa3d88a2f9dd032ecad71aed2"
with gzip.open(source) as stream:
    case, = json.load(stream)["profiles"]
user, assistant, idle = case["after"]["messages"]
model, = case["model_requests"]
assert model["user_content"] == [user["text"]]
assert model["marker"] == case["marker_at_http_return"] == case["marker_after"]
assert case["marker_before"] is None
assert case["command"]["http"] == 204 and case["command"]["bytes"] == 0
assert case["files_initial"] == case["files_before"]
assert case["files_after"] == case["files_at_exit"] == model["files"]
assert case["files_initial"]["invocation-input.txt"] == hashlib.sha256(b"LOCAL_RESULT\n").hexdigest()
public = {
    "version": case["version"],
    "commands": case["commands"],
    "catalog": case["catalog"],
    "source": case["source"],
    "input": {"invocation-input.txt": "LOCAL_RESULT\n"},
    "created": {"invocation-marker.txt": bytes.fromhex(model["marker"]).decode()},
    "payload": case["command"]["payload"],
    "http": case["command"]["http"],
    "user": user["text"],
    "answer": assistant["content"][0]["text"],
    "finish": assistant["finish"],
    "outcome": idle["outcome"],
}
(root / "public.json").write_text(json.dumps(public, ensure_ascii=False, indent=2) + "\n")
