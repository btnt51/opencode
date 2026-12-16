import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def read_input(ref, path):
    raw = (ROOT / path).read_bytes()
    expected = next(item["sha256"] for item in ref["inputs"] if item["path"] == path)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"input hash mismatch: {path}")
    return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    reference_path = OUT / "reference.json"
    if hashlib.sha256(reference_path.read_bytes()).hexdigest() != (
        "7ff179b2d3900899dc94cd4a48dcdee45d3c6e320e5aba872daa7cd69b03e87b"
    ):
        raise ValueError("reference hash mismatch")
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    loaded = {
        item["path"]: read_input(reference, item["path"])
        for item in reference["inputs"]
    }
    mandatory = loaded["specs/evidence/rust-m0r3-epic-mandatory/protocols.json.gz"]
    inventory = loaded["specs/evidence/rust-m0r3-protocol-inventory/publication1.json"]
    catalog = loaded["specs/evidence/rust-m0r7-protocol-reconciliation/catalog.json"]

    facets = [
        "text.request",
        "text.response",
        "tools.call",
        "tools.result",
        "usage",
        "cache",
        "reasoning",
        "provider.error",
        "continuation",
        "stream.eof",
        "stream.cancel",
    ]
    protocols = sorted(
        [
            {
                "id": item["id"],
                "kind": "delegated" if item["id"] == "protocol:ai-sdk" else "native",
            }
            for item in inventory["protocols"]
        ],
        key=lambda item: item["id"],
    )
    residuals = {
        item["original"]["cellID"]: item
        for item in mandatory["protocolResiduals"]
    }
    literal_inputs = {
        item["path"]: item["sha256"] for item in reference["inputs"]
    }
    cells = []
    named_ids = set()

    for source in sorted(catalog["cells"], key=lambda item: item["id"]):
        cell_id = source["id"]
        protocol_id, facet = cell_id.rsplit("#", 1)
        historical_source = source["sourceCell"]
        witness = source["selectedWitness"]
        residual = residuals.get(cell_id)
        historical = {
            "status": historical_source["status"],
            "derivation": historical_source["derivation"],
            "conditions": historical_source["conditions"],
            "reason": historical_source["reason"],
            "inherits_from": historical_source["inherits_from"],
            "owner": historical_source["owner"],
            "source_ref": source["sourceRef"],
            "selected_witness": witness,
            "residual_id": source["residualID"],
        }

        literal_refs = []
        literal_ids = []
        if witness:
            for witness_ref in witness["refs"]:
                pointed = loaded[witness_ref["path"]]
                case = pointed.get("case") if isinstance(pointed, dict) else None
                if case is None:
                    continue
                case_id = case.get("id") if isinstance(case, dict) else case
                if not isinstance(case_id, str):
                    continue
                literal_ids.append(case_id)
                literal_refs.append(
                    {
                        "case_id": case_id,
                        "path": witness_ref["path"],
                        "sha256": literal_inputs[witness_ref["path"]],
                        "pointer": "/case",
                    }
                )

        current = None
        if residual:
            source_cases = sorted(residual["independentSourceAssociatedScenarios"])
            shared_cases = sorted(residual["independentSharedComponentScenarios"])
            named_ids.update(source_cases)
            named_ids.update(shared_cases)
            current = {
                "residual_id": residual["id"],
                "disposition": residual["disposition"],
                "required_unknown": residual["requiredUnknown"],
                "source_case_ids": source_cases,
                "shared_case_ids": shared_cases,
                "runtime_transfer_to_historical": residual["runtimeTransferToHistorical"],
                "facet_execution_credit_from_navigation": residual[
                    "facetExecutionCreditFromNavigation"
                ],
                "native_http_composition_scope": residual["nativeHTTPCompositionScope"],
                "limits": residual["limits"],
            }

        source_case_ids = [cell_id]
        source_case_ids.extend(item for item in literal_ids if item not in source_case_ids)
        cells.append(
            {
                "id": cell_id,
                "protocol_id": protocol_id,
                "facet": facet,
                "historical": historical,
                "source_case_ids": source_case_ids,
                "literal_case_refs": literal_refs,
                "current": current,
            }
        )

    case_pool = mandatory["namedCasePool"]
    named_cases = []
    for case_id in sorted(named_ids):
        case = case_pool[case_id]
        named_cases.append(
            {
                "id": case_id,
                "title": case["title"],
                "revision": case["source"]["revision"],
                "receipt": case["receipt"],
                "boundary": case["boundary"],
                "live_cloud": case["liveCloud"],
            }
        )

    group_buckets = [
        ("text", ["text.request", "text.response", "stream.eof"]),
        ("tools", ["tools.call", "tools.result"]),
        ("usage-cache", ["usage", "cache"]),
        ("reasoning-continuation", ["reasoning", "continuation"]),
        ("errors", ["provider.error", "stream.cancel"]),
    ]
    groups = []
    for protocol in protocols:
        if protocol["kind"] != "native":
            continue
        suffix = protocol["id"].split(":", 1)[1]
        for label, grouped_facets in group_buckets:
            groups.append(
                {
                    "id": f"M5.03.r.{suffix}.{label}",
                    "protocol_id": protocol["id"],
                    "cell_ids": sorted(
                        f"{protocol['id']}#{facet}" for facet in grouped_facets
                    ),
                }
            )
    groups.sort(key=lambda item: item["id"])
    handoffs = [
        {
            "owner": "M5.04",
            "protocol_id": "protocol:ai-sdk",
            "cell_ids": sorted(
                cell["id"] for cell in cells if cell["protocol_id"] == "protocol:ai-sdk"
            ),
        }
    ]

    scope_refs = {}
    for section in (
        "route_aliases",
        "variants",
        "provider_bindings",
        "media_handoffs",
        "auxiliary_dispositions",
    ):
        section_ref = catalog["sourceSections"][section]
        scope_refs[section] = {
            "count": len(inventory[section]),
            "ref": section_ref,
        }

    document = {
        "schema_version": 1,
        "document_role": "manifest",
        "story": "6-003",
        "task": "M5.03.r000",
        "evidence_kind": "K",
        "runtime_executed": False,
        "rust_qualified": False,
        "revisions": reference["revisions"],
        "inputs": sorted(reference["inputs"], key=lambda item: item["path"]),
        "counts": reference["expected_counts"],
        "facets": facets,
        "protocols": protocols,
        "cells": cells,
        "named_cases": named_cases,
        "scope_refs": scope_refs,
        "groups": groups,
        "handoffs": handoffs,
    }
    payload = canonical(document) + b"\n"
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


if __name__ == "__main__":
    main()
