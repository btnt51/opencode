"""Reconcile the pinned source objects and the source review candidate."""

import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import quote


REVIEW = Path(__file__).resolve().parent
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
INPUTS = (
    "inventory-draft.json",
    "signature-bindings-draft.json",
    "proofs-private.json",
    "source-index.json",
)


def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def require(condition, case, identity):
    if not condition:
        raise SystemExit(json.dumps({"status": "FAIL", "case": case, "identity": identity}))


def main():
    raw = [(REVIEW / item).read_bytes() for item in INPUTS]
    print(json.dumps({"inputs": dict(zip(INPUTS, map(digest, raw))), "script": digest(Path(__file__).read_bytes())}), flush=True)
    inventory, bindings, proof_document, source_index = map(json.loads, raw)
    require(inventory["baseline_commit"] == source_index["baseline_commit"] == PIN, "pin", PIN)
    entries = source_index["sources"]
    requests = "\n".join(f'{PIN}:{entry["path"]}' for entry in entries) + "\n"
    result = subprocess.run(["git", "cat-file", "--batch"], input=requests.encode(), capture_output=True)
    require(result.returncode == 0, "git", result.returncode)
    sources = {}
    position = 0
    for entry in entries:
        path = entry["path"]
        end = result.stdout.index(b"\n", position)
        header = result.stdout[position:end].decode().split()
        require(header == [entry["git_blob"], "blob", str(entry["bytes"])], "source-object", path)
        start = end + 1
        data = result.stdout[start:start + entry["bytes"]]
        position = start + entry["bytes"] + 1
        require(entry["commit"] == PIN and digest(data)["sha256"] == entry["sha256"], "source-hash", path)
        require(path not in sources, "source-identity", path)
        sources[path] = (entry, len(data.split(b"\n")))
    require(position == len(result.stdout), "git-record-count", len(entries))
    proofs = {}
    for proof in proof_document["proofs"]:
        identity = proof["id"]
        require(proof["path"] in sources and identity not in proofs, "proof-identity", identity)
        entry, lines = sources[proof["path"]]
        require(all(proof[key] == entry[key] for key in ("git_blob", "sha256")), "proof-object", identity)
        require(proof["baseline_commit"] == PIN and 1 <= proof["line_start"] <= proof["line_end"] <= lines, "proof-span", identity)
        proofs[identity] = proof

    def check_refs(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key.endswith("_refs") and isinstance(child, list):
                    for ref in child:
                        if isinstance(ref, str) and ref.startswith("K-"):
                            require(ref in proofs, "proof-reference", ref)
                check_refs(child)
        elif isinstance(value, list):
            for child in value:
                check_refs(child)

    check_refs(inventory)
    check_refs(bindings)
    entities = {}
    kinds = Counter()
    for entity in inventory["entities"]:
        identity = entity["id"]
        kind = entity["surface"] + "/" + entity["kind"]
        path = "/".join(quote(segment, safe="~()*!.'-") for segment in entity["literal_path"])
        require(identity == f"v2.plugin/{kind}/{path}" and identity not in entities, "entity-identity", identity)
        entities[identity] = entity
        kinds[kind] += 1
    for identity, entity in entities.items():
        require(entity["owner"] is None or entity["owner"] in entities, "owner", identity)
    modules = inventory["modules"]
    for module in modules:
        for identity in module["exported_identities"]:
            require(identity in entities, "module-export", identity)
    for group in inventory["logical_groups"]:
        for identity in group["members"]:
            require(identity in entities, "logical-group-member", identity)
            require(set(group["evidence_refs"]) & set(entities[identity]["evidence_refs"]), "logical-group-proof", identity)
    counts = {
        "modules": len(modules),
        "entities": len(entities),
        "direct_export_occurrences": sum(len(module["disposition"]) for module in modules),
        "expanded_export_occurrences": sum(len(module["exported_identities"]) for module in modules),
        "facade_by_surface_kind": dict(kinds),
        "callables": sum(entity["kind"] == "callable" for entity in entities.values()),
        "callable_objects": sum(entity["kind"] == "callable-object" for entity in entities.values()),
        "boundaries": len(inventory["boundaries"]),
        "logical_groups": len(inventory["logical_groups"]),
        "residuals": len(inventory["residuals"]),
        "mapped_binding_templates": len(bindings["bindings"]),
        "generic_declaration_templates": len(bindings["generic_declaration_templates"]),
        "generic_alias_templates": len(bindings["generic_alias_templates"]),
        "conditional_type_templates": len(bindings["conditional_type_templates"]),
        "factory_return_templates": len(bindings["factory_return_members"]),
        "generic_projections": len(inventory["generic_projection_records"]),
    }
    for key, value in counts.items():
        require(inventory["counts"][key] == value, "count", key)
    require(inventory["evidence_kind"] == "K", "scope", inventory["evidence_kind"])
    print(json.dumps({"status": "PASS", "sources": len(sources), "proofs": len(proofs), "counts": counts}))


if __name__ == "__main__":
    main()
