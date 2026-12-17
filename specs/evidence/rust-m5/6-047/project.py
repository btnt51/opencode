"""Public inventory, setup outputs and fixture traffic for the four cold profiles."""
import gzip
import json
from pathlib import Path
import re

src = Path(__file__).parent
record = json.loads(gzip.decompress((src / "reference.json.gz").read_bytes()))
inputs = json.loads((src / "inputs.json").read_bytes())
profiles = {}
for item in record["profiles"]:
    assert item["alive"] and item["reaped"] and item["terminal"] and item["inputs_unchanged"]
    assert item["servers_closed"] and not item["remaining"] and not item["forced_kill"]
    assert item["exit_code"] == 130 and item["temporary_profile_removed"] and item["version"] == "2.3.2"
    assert all(not x["authorization"] and x["method"] == "GET" for x in item["traffic"])
    name = item["name"]
    assert name not in profiles and item["target"] == inputs["targets"][name]
    good, bad = item["plugins"]
    assert good["state"] == {"status":"active"} and good["id"] == "fixture.javascript"
    assert "id" not in bad and bad["state"]["status"] == "failed"
    assert re.fullmatch("err_[a-f0-9]{8}",bad["state"]["ref"])
    bad["state"]["ref"] = "<ref>"
    profiles[name] = {k:item[k] for k in ("config","plugins","markers","traffic")}
assert set(profiles) == set(inputs["targets"])
output = json.dumps(dict(version="2.3.2",profiles=profiles), indent=2) + "\n"
dest = src / "public.json"
if dest.exists():
    assert dest.read_text() == output
else:
    dest.write_text(output)
