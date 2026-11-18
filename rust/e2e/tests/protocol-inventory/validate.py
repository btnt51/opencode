#!/usr/bin/env python3
"""Public-contract validator for the M0.33.r01 protocol inventory."""

import json
import sys

TASK = "M0.33.r01"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
FACETS = (
    "text.request", "text.response", "tools.call", "tools.result", "usage",
    "cache", "reasoning", "provider.error", "continuation", "stream.eof", "stream.cancel",
)
MEDIA_IDS = {
    "media:assemblyai-transcription", "media:bfl-images", "media:cartesia-speech",
    "media:deepgram-speech", "media:deepgram-transcription", "media:elevenlabs-speech",
    "media:fal-images", "media:fal-video", "media:google-images", "media:google-speech",
    "media:google-transcription", "media:google-video", "media:meta-images",
    "media:openai-images", "media:openai-speech", "media:openai-transcription",
    "media:replicate-images", "media:runway-video", "media:stability-images",
    "media:stability-upscale", "media:xai-images", "media:xai-video", "media:zai-images",
}
OWNER = {
    "text.request": "M0.33.r02", "text.response": "M0.33.r02",
    "tools.call": "M0.33.r03", "tools.result": "M0.33.r03",
    "usage": "M0.33.r04", "cache": "M0.33.r04", "reasoning": "M0.33.r04",
    "provider.error": "M0.33.r05", "continuation": "M0.33.r05",
    "stream.eof": "M0.33.r06", "stream.cancel": "M0.33.r06",
}

class Invalid(Exception):
    pass


def validate_inventory(document: object, public_oracle: object) -> dict:
    try:
        return _validate_inventory(document, public_oracle)
    except Exception:
        return _result_error("malformed_data", document)


def _validate_inventory(document: object, public_oracle: object) -> dict:
    errors = []

    def fail(code, subject="document"):
        item = {"code": str(code), "subject": str(subject)}
        if item not in errors:
            errors.append(item)

    def mapping(value):
        return value if isinstance(value, dict) else {}

    def seq(value):
        return value if isinstance(value, list) else []

    doc = mapping(document)
    oracle = mapping(public_oracle)
    if not isinstance(document, dict):
        fail("document_type")
    if not isinstance(public_oracle, dict):
        fail("oracle_type", "oracle")
    for label, value in (("document", doc), ("oracle", oracle)):
        if value.get("schema_version") != 1 or value.get("task") != TASK or value.get("baseline") != BASELINE:
            fail("identity", label)

    expected_keys = {
        "protocols": "expected_protocols", "route_aliases": "expected_aliases",
        "variants": "expected_variants", "provider_bindings": "expected_provider_bindings",
        "media_handoffs": "expected_media_handoffs", "auxiliary_dispositions": "expected_auxiliary_dispositions",
        "capability_matrix": "expected_cells", "unresolved": "expected_unresolved",
    }
    id_fields = {
        "protocols": "id", "route_aliases": "id", "variants": "id",
        "provider_bindings": "provider_id", "media_handoffs": "id",
        "auxiliary_dispositions": "id", "unresolved": "id",
    }
    count_names = {
        "protocols": "protocols", "route_aliases": "required_wrapper_bindings",
        "variants": "required_variants", "provider_bindings": "provider_bindings",
        "media_handoffs": "media_handoffs", "capability_matrix": "source_facet_cells",
    }
    actual = {key: seq(doc.get(key)) for key in expected_keys}
    for key, exp_key in expected_keys.items():
        if not isinstance(doc.get(key), list) or not isinstance(oracle.get(exp_key), list):
            fail("array_required", key)
            continue
        field = id_fields.get(key)
        if field:
            ids = [mapping(row).get(field) for row in actual[key]]
            if any(not isinstance(x, str) or not x for x in ids):
                fail("invalid_id", key)
            if len(ids) != len(set(x for x in ids if isinstance(x, str))):
                fail("duplicate_id", key)
        if _canonical(actual[key]) != _canonical(seq(oracle.get(exp_key))):
            fail("oracle_mismatch", key)

    protocols = {mapping(row).get("id"): mapping(row) for row in actual["protocols"]}
    expected_protocols = seq(oracle.get("expected_protocols"))
    if len(protocols) != len(actual["protocols"]):
        fail("duplicate_id", "protocols")
    if len(protocols) != 20:
        fail("protocol_count", "protocols")
    if sum(p.get("kind") == "native" for p in protocols.values()) != 19:
        fail("native_count", "protocols")
    if sum(p.get("kind") == "delegated-bridge" for p in protocols.values()) != 1:
        fail("bridge_count", "protocols")
    aliases = {mapping(row).get("id"): mapping(row) for row in actual["route_aliases"]}
    variants = {mapping(row).get("id"): mapping(row) for row in actual["variants"]}
    providers = {mapping(row).get("provider_id"): mapping(row) for row in actual["provider_bindings"]}
    cells = {(_cell_key(mapping(row))): mapping(row) for row in actual["capability_matrix"]}
    if len(cells) != len(actual["capability_matrix"]):
        fail("duplicate_cell", "capability_matrix")
    if len(actual["capability_matrix"]) != 220:
        fail("cell_count", "capability_matrix")
    if len(providers) != len(actual["provider_bindings"]) or len(providers) != 43:
        fail("provider_count", "provider_bindings")
    if len(actual["media_handoffs"]) != 23:
        fail("media_count", "media_handoffs")
    if len(aliases) != 2:
        fail("alias_count", "route_aliases")
    if len(variants) != 3:
        fail("variant_count", "variants")

    for flag, expected in (("source_only", True), ("new_Original_runs", 0),
                           ("Original_modules_imported", False), ("wire_runtime_qualified", False),
                           ("whole_M033_accepted", False), ("whole_M0_accepted", False),
                           ("whole_epic_accepted", False)):
        if doc.get(flag) != expected:
            fail("publication_flag", flag)
    if not isinstance(doc.get("inventory_complete"), bool):
        fail("publication_flag", "inventory_complete")

    for cell_key, cell in cells.items():
        protocol_id, facet = cell_key
        if protocol_id not in protocols or facet not in FACETS:
            fail("unknown_cell_key", f"{protocol_id}#{facet}")
        if cell.get("owner") != OWNER.get(facet):
            fail("cell_owner", f"{protocol_id}#{facet}")
        status = cell.get("status")
        if status not in {"known", "conditional", "explicitly-unsupported", "unresolved"}:
            fail("cell_status", f"{protocol_id}#{facet}")
        if status == "conditional" and not seq(cell.get("conditions")):
            fail("conditional_without_conditions", f"{protocol_id}#{facet}")
        if status == "explicitly-unsupported" and (not cell.get("reason") or not seq(cell.get("source_refs"))):
            fail("unsupported_without_justification", f"{protocol_id}#{facet}")
        if status == "unresolved":
            qid = cell.get("question_id")
            questions = {mapping(q).get("id"): mapping(q) for q in seq(doc.get("unresolved"))}
            if qid not in questions or questions[qid].get("owner") != cell.get("owner"):
                fail("unresolved_question_mismatch", f"{protocol_id}#{facet}")
        parent = cell.get("inherits_from")
        if cell.get("derivation") == "inherited" and not parent:
            fail("missing_inheritance", f"{protocol_id}#{facet}")
        if parent and (not isinstance(parent, str) or "#" not in parent or tuple(parent.split("#", 1)) not in cells):
            fail("dangling_inheritance", f"{protocol_id}#{facet}")
        if cell.get("runtime_refs"):
            fail("source_only_runtime_refs", f"{protocol_id}#{facet}")
    for key in cells:
        seen = set()
        cursor = key
        while cursor in cells:
            parent = mapping(cells[cursor]).get("inherits_from")
            if not parent:
                break
            parent_key = tuple(parent.split("#", 1)) if isinstance(parent, str) and "#" in parent else None
            if parent_key in seen or parent_key == key:
                fail("cyclic_inheritance", f"{key[0]}#{key[1]}")
                break
            seen.add(parent_key)
            cursor = parent_key

    scope_ids = set(seq(oracle.get("required_scope_ids")))
    observed_scope = set()
    for key in ("protocols", "route_aliases", "variants", "media_handoffs", "auxiliary_dispositions"):
        for row in actual[key]:
            observed_scope.update(x for x in seq(mapping(row).get("scope_ids")) if isinstance(x, str))
    if observed_scope != scope_ids:
        fail("scope_ids_mismatch", "scope_ids")
    for row in actual["auxiliary_dispositions"]:
        aux = mapping(row)
        if not isinstance(aux.get("id"), str) or not aux["id"].startswith("aux:"):
            fail("auxiliary_id", str(aux.get("id", "auxiliary_dispositions")))
        if not aux.get("reason") or not aux.get("owner"):
            fail("auxiliary_justification", str(aux.get("id", "auxiliary_dispositions")))
        if aux.get("disposition") == "other" and not aux.get("reason"):
            fail("auxiliary_other_reason", str(aux.get("id", "auxiliary_dispositions")))

    evidence_rows = seq(doc.get("evidence"))
    expected_evidence_rows = seq(oracle.get("evidence_index"))
    evidence_ids = [mapping(x).get("id") for x in evidence_rows]
    expected_evidence_ids = [mapping(x).get("id") for x in expected_evidence_rows]
    if any(not isinstance(eid, str) or not eid for eid in evidence_ids):
        fail("invalid_evidence_id", "evidence")
    if len(evidence_ids) != len(set(eid for eid in evidence_ids if isinstance(eid, str))):
        fail("duplicate_evidence_id", "evidence")
    if any(not isinstance(eid, str) or not eid for eid in expected_evidence_ids):
        fail("invalid_evidence_id", "oracle.evidence_index")
    if len(expected_evidence_ids) != len(set(eid for eid in expected_evidence_ids if isinstance(eid, str))):
        fail("duplicate_evidence_id", "oracle.evidence_index")
    evidence = {mapping(x).get("id"): mapping(x) for x in evidence_rows if isinstance(mapping(x).get("id"), str)}
    if _canonical(evidence_rows) != _canonical(expected_evidence_rows):
        fail("evidence_mismatch", "evidence")
    for rows in (actual["protocols"], actual["route_aliases"], actual["variants"],
                 actual["provider_bindings"], actual["media_handoffs"], actual["auxiliary_dispositions"],
                 actual["capability_matrix"], actual["unresolved"]):
        for row in rows:
            for ref in seq(mapping(row).get("source_refs")):
                if ref not in evidence:
                    fail("unknown_evidence_reference", str(ref))

    counts = {
        "protocols": len(actual["protocols"]),
        "native": sum(mapping(x).get("kind") == "native" for x in actual["protocols"]),
        "delegated_bridges": sum(mapping(x).get("kind") == "delegated-bridge" for x in actual["protocols"]),
        "required_wrapper_bindings": len(actual["route_aliases"]),
        "required_variants": len(actual["variants"]),
        "provider_bindings": len(actual["provider_bindings"]),
        "media_handoffs": len(actual["media_handoffs"]),
        "source_facet_cells": len(actual["capability_matrix"]),
    }
    return {"schema_version": 1, "task": TASK, "verdict": "FAIL" if errors else "PASS",
            "errors": errors, "counts": counts, "new_Original_runs": 0,
            "wire_runtime_qualified": False, "whole_M033_accepted": False}


def _canonical(value):
    if isinstance(value, dict):
        return {k: _canonical(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        # Contract says these fields are unique unordered collections.
        return sorted((_canonical(x) for x in value), key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False))
    return value


def _cell_key(cell):
    return cell.get("protocol_id"), cell.get("facet")


def _read_json(path):
    with open(path, "r", encoding="utf-8") as stream:
        return json.load(stream)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    values = {}
    if len(args) != 4:
        print(json.dumps(_result_error("bad_cli"), separators=(",", ":")))
        return 2
    for index in (0, 2):
        if args[index] not in ("--input", "--oracle") or args[index] in values:
            print(json.dumps(_result_error("bad_cli"), separators=(",", ":")))
            return 2
        values[args[index]] = args[index + 1]
    if set(values) != {"--input", "--oracle"}:
        print(json.dumps(_result_error("bad_cli"), separators=(",", ":")))
        return 2
    try:
        document = _read_json(values["--input"])
        oracle = _read_json(values["--oracle"])
    except (OSError, UnicodeError, json.JSONDecodeError):
        print(json.dumps(_result_error("input_unreadable"), separators=(",", ":")))
        return 2
    result = validate_inventory(document, oracle)
    print(json.dumps(result, separators=(",", ":"), ensure_ascii=False))
    if result["verdict"] == "PASS":
        return 0
    return 1


def _result_error(code, document=None):
    doc = document if isinstance(document, dict) else {}
    protocols = doc.get("protocols") if isinstance(doc.get("protocols"), list) else []
    aliases = doc.get("route_aliases") if isinstance(doc.get("route_aliases"), list) else []
    variants = doc.get("variants") if isinstance(doc.get("variants"), list) else []
    providers = doc.get("provider_bindings") if isinstance(doc.get("provider_bindings"), list) else []
    media = doc.get("media_handoffs") if isinstance(doc.get("media_handoffs"), list) else []
    cells = doc.get("capability_matrix") if isinstance(doc.get("capability_matrix"), list) else []
    return {"schema_version": 1, "task": TASK, "verdict": "FAIL",
            "errors": [{"code": code, "subject": "input"}],
            "counts": {"protocols": len(protocols),
                       "native": sum(isinstance(row, dict) and row.get("kind") == "native" for row in protocols),
                       "delegated_bridges": sum(isinstance(row, dict) and row.get("kind") == "delegated-bridge" for row in protocols),
                       "required_wrapper_bindings": len(aliases), "required_variants": len(variants),
                       "provider_bindings": len(providers), "media_handoffs": len(media),
                       "source_facet_cells": len(cells)},
            "new_Original_runs": 0, "wire_runtime_qualified": False,
            "whole_M033_accepted": False}


if __name__ == "__main__":
    sys.exit(main())
