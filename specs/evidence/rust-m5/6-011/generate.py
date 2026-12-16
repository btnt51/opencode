import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent
REFERENCE_SHA256 = "8ffadaefcca1fc5818d1a1242ef3c768d00778a462ad2d9200e1cd81f88f6c79"
CONTROL_INDEXES = [0, 4, 5]


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    reference_path = OUTPUT_DIR / "reference.json"
    reference_bytes = reference_path.read_bytes()
    if hashlib.sha256(reference_bytes).hexdigest() != REFERENCE_SHA256:
        raise ValueError("reference hash mismatch")
    reference = json.loads(reference_bytes)

    inputs = {}
    input_metadata = []
    for item in reference["inputs"]:
        raw = (ROOT / item["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"input hash mismatch: {item['id']}")
        content = gzip.decompress(raw) if item["path"].endswith(".gz") else raw
        inputs[item["id"]] = json.loads(content)
        input_metadata.append(
            {"id": item["id"], "path": item["path"], "sha256": item["sha256"]}
        )

    def value_at(input_id, pointer):
        value = inputs[input_id]
        if pointer:
            for segment in pointer.strip("/").split("/"):
                value = value[int(segment)] if isinstance(value, list) else value[segment]
        return value

    def ref(input_id, pointer):
        value_hash = hashlib.sha256(canonical(value_at(input_id, pointer))).hexdigest()
        expected = reference["field_hashes"][f"{input_id}#{pointer}"]
        if value_hash != expected:
            raise ValueError(f"field hash mismatch: {input_id}#{pointer}")
        return {"input_id": input_id, "pointer": pointer, "sha256": value_hash}

    def domain_method(path, editor=False):
        domain_segment, separator, method = path.partition(".")
        domain = f"editor.{domain_segment}" if editor else domain_segment
        if not separator:
            method = "$call" if path == "rpc" else path
        return domain, method

    def source_path(input_id):
        return next(item["path"] for item in reference["inputs"] if item["id"] == input_id)

    inventory_contexts = inputs["inventory"]["contexts"]
    success_rows = inputs["success"]["rows"]
    editor_rows = inputs["editors"]["rows"]
    effect_rows = inputs["effects"]["rows"]
    error_rows = inputs["errors"]["rows"]
    reconciliation_facets = inputs["reconciliation"]["facets"]

    contexts = {
        row["id"]: (index, row)
        for index, row in enumerate(inventory_contexts)
        if row["id"].startswith("promise.")
    }
    context_success = {
        row["id"]: (index, row)
        for index, row in enumerate(success_rows)
        if row["id"].startswith("promise.")
    }
    editors = {
        row["id"]: (index, row)
        for index, row in enumerate(editor_rows)
        if row["id"].startswith("promise.")
    }
    effects_by_key = {row["rowKey"]: (index, row) for index, row in enumerate(effect_rows)}
    errors_by_id = {row["id"]: (index, row) for index, row in enumerate(error_rows)}
    facets_by_key = {
        row["key"]: (index, row) for index, row in enumerate(reconciliation_facets)
    }

    mechanisms_source = inputs["errors"]["mechanisms"]
    control_source = inputs["errors"]["returnedControls"]
    scenario_source = inputs["errors"]["scenarios"]
    scenario_index = 2
    mechanism_keys = sorted(
        {
            mechanism_key
            for row in error_rows
            if row["id"].startswith("promise.") or row["id"].startswith("editor.promise.")
            for mechanism_key in row["applicability"]
            if mechanism_key in mechanisms_source
        }
    )
    mechanisms = []
    for mechanism_key in mechanism_keys:
        evidence = mechanisms_source[mechanism_key]["evidence"]
        mechanism_cases = []
        for evidence_index, _ in enumerate(evidence):
            pointer = f"/mechanisms/{mechanism_key}/evidence/{evidence_index}"
            case = {
                "id": f"errors#{pointer}",
                "kind": "mechanism",
                "ref": ref("errors", pointer),
            }
            mechanism_cases.append(case)
        mechanisms.append(
            {
                "id": mechanism_key,
                "ref": ref("errors", f"/mechanisms/{mechanism_key}"),
                "cases": sorted(mechanism_cases, key=lambda item: item["id"]),
            }
        )

    controls = []
    for control_index in CONTROL_INDEXES:
        control_row = control_source[control_index]
        control_cases = []
        for evidence_index, _ in enumerate(control_row["evidence"]):
            pointer = f"/returnedControls/{control_index}/evidence/{evidence_index}"
            control_cases.append(
                {
                    "id": f"errors#{pointer}",
                    "kind": "control",
                    "ref": ref("errors", pointer),
                }
            )
        controls.append(
            {
                "id": control_row["family"],
                "ref": ref("errors", f"/returnedControls/{control_index}"),
                "cases": sorted(control_cases, key=lambda item: item["id"]),
            }
        )

    scenario_row = scenario_source[scenario_index]
    scenario_cases = []
    for case_index, _ in enumerate(scenario_row["cases"]):
        pointer = f"/scenarios/{scenario_index}/cases/{case_index}"
        scenario_cases.append(
            {
                "id": f"errors#{pointer}",
                "kind": "scenario",
                "ref": ref("errors", pointer),
            }
        )
    scenarios = [
        {
            "id": scenario_row["id"],
            "ref": ref("errors", f"/scenarios/{scenario_index}"),
            "cases": sorted(scenario_cases, key=lambda item: item["id"]),
        }
    ]

    def normal_cases(input_id, row_index, row, fields):
        found = []
        for field in fields:
            for evidence_index, _ in enumerate(row.get(field, [])):
                pointer = f"/rows/{row_index}/{field}/{evidence_index}"
                found.append(
                    {
                        "id": f"{input_id}#{pointer}",
                        "kind": "normal",
                        "ref": ref(input_id, pointer),
                    }
                )
        return found

    def effect_cases(row_index, row):
        found = []
        for field in ("witnesses", "additionalEffectObservations"):
            for evidence_index, _ in enumerate(row.get(field, [])):
                pointer = f"/rows/{row_index}/{field}/{evidence_index}"
                found.append(
                    {
                        "id": f"effects#{pointer}",
                        "kind": "effect",
                        "ref": ref("effects", pointer),
                    }
                )
        return found

    callables = []
    tasks = []
    all_context_paths = sorted(contexts)
    for raw_id in all_context_paths:
        path = raw_id.removeprefix("promise.")
        callable_id = f"context:{raw_id}"
        context_index, _ = contexts[raw_id]
        success_index, success_row = context_success[raw_id]
        effect_key = f"context:{raw_id}"
        effect_index, effect_row = effects_by_key[effect_key]
        error_index, error_row = errors_by_id[raw_id]
        facet_key = f"context:{raw_id}"
        facet_index, facet_row = facets_by_key[facet_key]
        domain, method = domain_method(path)
        cases = normal_cases(
            "success",
            success_index,
            success_row,
            ["witnesses", "stockPositiveWitnesses"],
        )
        cases.extend(normal_cases("errors", error_index, error_row, ["normalOutcomeWitnesses"]))
        cases.extend(effect_cases(effect_index, effect_row))
        applicability = sorted(error_row["applicability"])
        for mechanism_key in applicability:
            if mechanism_key in mechanisms_source:
                pointer = f"/mechanisms/{mechanism_key}"
                cases.append(
                    {
                        "id": f"errors#{pointer}",
                        "kind": "mechanism",
                        "ref": ref("errors", pointer),
                    }
                )
        if path in {"rpc", "rpc.register"}:
            pointer = "/returnedControls/4"
            cases.append({"id": f"errors#{pointer}", "kind": "control", "ref": ref("errors", pointer)})
        elif path == "event.subscribe":
            pointer = "/returnedControls/5"
            cases.append({"id": f"errors#{pointer}", "kind": "control", "ref": ref("errors", pointer)})
        elif path.split(".")[-1] in {"transform", "reload", "hook"}:
            pointer = "/returnedControls/0"
            cases.append({"id": f"errors#{pointer}", "kind": "control", "ref": ref("errors", pointer)})
        if path.split(".")[-1] == "hook":
            pointer = f"/scenarios/{scenario_index}"
            cases.append({"id": f"errors#{pointer}", "kind": "scenario", "ref": ref("errors", pointer)})
        expected_facets = {
            "success": (source_path("success"), f"/rows/{success_index}"),
            "effects": (source_path("effects"), f"/rows/{effect_index}"),
            "rejection": (source_path("errors"), f"/rows/{error_index}"),
            "source": (source_path("inventory"), f"/contexts/{context_index}"),
        }
        for facet_name, (expected_file, expected_pointer) in expected_facets.items():
            actual = facet_row["facets"].get(facet_name)
            if not actual or (actual["file"], actual["pointer"]) != (expected_file, expected_pointer):
                raise ValueError(f"facet binding mismatch: {facet_key} {facet_name}")
        refs = [
            ref("inventory", f"/contexts/{context_index}"),
            ref("success", f"/rows/{success_index}"),
            ref("effects", f"/rows/{effect_index}"),
            ref("errors", f"/rows/{error_index}"),
            ref("reconciliation", f"/facets/{facet_index}"),
        ]
        callable_record = {
            "id": callable_id,
            "domain": domain,
            "method": method,
            "refs": sorted(refs, key=lambda item: (item["input_id"], item["pointer"])),
            "applicability": applicability,
            "ordering_status": error_row["orderingStatus"],
            "error_status": error_row["rejectionStatus"],
            "cases": sorted(cases, key=lambda item: item["id"]),
        }
        callables.append(callable_record)
        for operation in ("transform-order", "error"):
            tasks.append(
                {
                    "id": f"M5.09.r.{domain}.{method}.{operation}",
                    "callable_id": callable_id,
                }
            )

    for raw_id in sorted(editors):
        path = raw_id.removeprefix("promise.")
        callable_id = f"callback-editor:{raw_id}"
        editor_index, editor_row = editors[raw_id]
        effect_key = f"callback-editor:{raw_id}"
        effect_index, effect_row = effects_by_key[effect_key]
        error_id = f"editor.{raw_id}"
        error_index, error_row = errors_by_id[error_id]
        facet_key = f"callback-editor:{raw_id}"
        facet_index, facet_row = facets_by_key[facet_key]
        domain, method = domain_method(path, editor=True)
        cases = normal_cases("editors", editor_index, editor_row, ["witnesses"])
        cases.extend(normal_cases("errors", error_index, error_row, ["normalOutcomeWitnesses"]))
        cases.extend(effect_cases(effect_index, effect_row))
        applicability = sorted(error_row["applicability"])
        for mechanism_key in applicability:
            if mechanism_key in mechanisms_source:
                pointer = f"/mechanisms/{mechanism_key}"
                cases.append(
                    {
                        "id": f"errors#{pointer}",
                        "kind": "mechanism",
                        "ref": ref("errors", pointer),
                    }
                )
        pointer = "/returnedControls/0"
        cases.append({"id": f"errors#{pointer}", "kind": "control", "ref": ref("errors", pointer)})
        expected_facets = {
            "success": (source_path("editors"), f"/rows/{editor_index}"),
            "effects": (source_path("effects"), f"/rows/{effect_index}"),
            "rejection": (source_path("errors"), f"/rows/{error_index}"),
        }
        for facet_name, (expected_file, expected_pointer) in expected_facets.items():
            actual = facet_row["facets"].get(facet_name)
            if not actual or (actual["file"], actual["pointer"]) != (expected_file, expected_pointer):
                raise ValueError(f"facet binding mismatch: {facet_key} {facet_name}")
        refs = [
            ref("editors", f"/rows/{editor_index}"),
            ref("effects", f"/rows/{effect_index}"),
            ref("errors", f"/rows/{error_index}"),
            ref("reconciliation", f"/facets/{facet_index}"),
        ]
        callable_record = {
            "id": callable_id,
            "domain": domain,
            "method": method,
            "refs": sorted(refs, key=lambda item: (item["input_id"], item["pointer"])),
            "applicability": applicability,
            "ordering_status": error_row["orderingStatus"],
            "error_status": error_row["rejectionStatus"],
            "cases": sorted(cases, key=lambda item: item["id"]),
        }
        callables.append(callable_record)
        for operation in ("transform-order", "error"):
            tasks.append(
                {
                    "id": f"M5.09.r.{domain}.{method}.{operation}",
                    "callable_id": callable_id,
                }
            )

    export_indexes = [10, 462, 494]
    helper = {
        "id": "@opencode/plugin:Plugin.define",
        "alias_refs": [
            ref("exports", f"/rows/{row_index}/methods/0")
            for row_index in export_indexes
        ],
        "effects_ref": ref("effects", "/rows/914"),
        "normal_ref": ref("core", "/testResults/491"),
    }
    helpers = [helper]

    callables.sort(key=lambda item: item["id"])
    tasks.sort(key=lambda item: item["id"])
    mechanisms.sort(key=lambda item: item["id"])
    controls.sort(key=lambda item: item["id"])
    scenarios.sort(key=lambda item: item["id"])
    counts = {
        "callable_cases": sum(len(item["cases"]) for item in callables),
        "callables": len(callables),
        "context": sum(item["domain"] != "editor" and not item["domain"].startswith("editor.") for item in callables),
        "controls": len(controls),
        "editor": sum(item["domain"].startswith("editor.") for item in callables),
        "helpers": len(helpers),
        "mechanisms": len(mechanisms),
        "scenarios": len(scenarios),
        "shared_cases": sum(
            len(item["cases"]) for item in mechanisms + controls + scenarios
        ),
        "tasks": len(tasks),
    }
    document = {
        "schema_version": reference["schema_version"],
        "task": reference["task"],
        "baseline": reference["baseline"],
        "historical": reference["historical"],
        "inputs": sorted(input_metadata, key=lambda item: item["id"]),
        "callables": callables,
        "helpers": helpers,
        "mechanisms": mechanisms,
        "controls": controls,
        "scenarios": scenarios,
        "tasks": tasks,
        "counts": counts,
    }
    payload = canonical(document) + b"\n"
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


if __name__ == "__main__":
    main()
