"""Безопасная выборка для трёх запусков с одним хранилищем."""
from pathlib import Path
import gzip
import json

root = Path(__file__).parent
source = json.loads(gzip.decompress((root / "reference.json.gz").read_bytes()))
phases = source["profiles"]
assert [phase["phase"] for phase in phases] == ["A", "B", "C"]
first, second = phases[0]["operations"][:2]
ids = {first["connections"][0]["id"]: "$ID1", second["connections"][0]["id"]: "$ID2"}
assert len(ids) == 2

def project(value):
    if isinstance(value, dict):
        return {key: project(item) for key, item in value.items()}
    if isinstance(value, list):
        return [project(item) for item in value]
    if isinstance(value, str):
        return ids.get(value, value)
    return value

public = {"version": "2.3.2", "plugins": source["plugins"], "phases": []}
for phase in phases:
    assert phase["version"] == public["version"]
    item = {key: project(phase[key]) for key in ["phase", "initial", "events_before"]}
    item["operations"] = []
    for row in phase["operations"]:
        fields = {k: v for k, v in row.items() if k not in ("admission", "messages")}
        if row["name"] == "prompt":
            assert row["admission"]["payload"]["text"] == row["input"]
            assert row["messages"][-1]["outcome"] == "succeeded"
            fields["reply"] = row["messages"][-2]["content"][0]["text"]
        item["operations"].append(project(fields))
    public["phases"].append(item)
(root / "public.json").write_text(json.dumps(public, ensure_ascii=False, indent=2) + "\n")
