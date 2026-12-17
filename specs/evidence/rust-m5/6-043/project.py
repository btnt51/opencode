"""Сформировать из Н публичные ожидания без динамических адресов и идентификаторов."""
from pathlib import Path
import gzip
import json

root = Path(__file__).parent
record = json.loads(gzip.decompress((root / "reference.json.gz").read_bytes()))
profile, = record["profiles"]
out = {"version": profile["version"], "config": profile["config"], "default": profile["default"], "cases": []}
out["agents"] = [
    {k: item[k] for k in ["id","model"] if k in item}
    for item in [r["body"]["data"] for r in profile["http"] if r["path"].startswith("/api/agent?")][-1]
    if item["id"].startswith("fixture-")
]
for row in profile["cases"]:
    route, = [k for k, entries in row["requests"].items() if entries]
    request, = row["requests"][route]
    out["cases"].append({
        "name": row["name"],
        "input": row["input"],
        "status": row.get("switch_status", 200),
        "session": {k: row["session"][k] for k in ("title", "model", "agent") if k in row["session"]},
        "text": row["admission"]["payload"]["text"],
        "receiver": route,
        "path": request["path"],
        "model": request["body"]["model"],
        "conversation": [{k:m[k] for k in ("role","content")} for m in request["body"]["messages"] if m["role"]!="system"],
        "response": request["response"],
        "history": [
            {k:m[k] for k in ("type","model","previous","text","agent","finish","content") if k in m}
            for m in row["messages"] if m["type"]!="idle"
        ],
    })
content=json.dumps(out,ensure_ascii=False,indent=2)
for key in ["a","b"]:
    content=content.replace(profile["config"]["providers"]["fixture-"+key]["settings"]["baseURL"],"$URL_"+key.upper())
(root / "public.json").write_text(content.replace(profile["workspace"],"$ROOT")+"\n")
