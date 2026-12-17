"""Подготовить ожидаемые публичные сообщения из наблюдения 2.3.2."""
from pathlib import Path
import gzip
import json

root = Path(__file__).parent
record = json.loads(gzip.decompress((root / "reference.json.gz").read_bytes()))
profile, = record["profiles"]
out = {"version": profile["version"], "cases": []}
for case in profile["cases"]:
    requests = []
    summary = None
    for request in case["requests"]:
        if request["kind"] == "compaction":
            summary = request["response"]
            continue
        requests.append({
            "kind": request["kind"],
            "messages": [
                {"role": item["role"], "content": item["content"]}
                for item in request["messages"]
                if item["role"] != "system"
            ],
            "response": request["response"],
        })
    history = [
        {key: item[key] for key in ["text", "description"] if key in item}
        for item in case["messages"] if item["type"] == "synthetic"
    ]
    out["cases"].append({
        "name": case["name"],
        "text": case["text"],
        "objective": case["armed"]["objective"],
        "summary": summary,
        "requests": requests,
        "synthetic": history,
    })
(root / "public.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
