import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent
REFERENCE_SHA256 = "5c1076d95fff76833cae5662b9075454b78bd700f5bd756ebf043869a5bdf89d"
CONTROL_INDEXES = [0, 4, 5]
SCOPE_CASE_SPECS = {
    "SC.TRANSFORM": {
        "completion": "registration-returned",
        "finalizer": "remove-transform-and-invalidate",
        "sources": [
            ("packages/core/src/state.ts", 243, 265),
            ("packages/plugin/src/effect/registration.ts", 3, 27),
        ],
        "normal": [("effects", f"/returnedControls/{index}") for index in (0, 3, 4, 5)],
    },
    "SC.HOOK": {
        "completion": "registration-returned",
        "finalizer": "remove-hook",
        "sources": [
            ("packages/core/src/plugin/hooks.ts", 69, 84),
            ("packages/plugin/src/effect/registration.ts", 3, 27),
        ],
        "normal": [
            ("errors", "/mechanisms/hook-failure-order-and-disposal/evidence/1"),
            ("errors", "/mechanisms/hook-failure-order-and-disposal/evidence/2"),
        ],
    },
    "SC.RPC": {
        "completion": "registration-returned",
        "finalizer": "withdraw-registration",
        "sources": [("packages/core/src/rpc.ts", 69, 89)],
        "normal": [("effects", "/returnedControls/1")],
    },
    "SC.STREAM": {
        "completion": "stream-consumer-ends",
        "finalizer": "release-subscription",
        "sources": [("packages/core/src/bus.ts", 735, 763)],
        "normal": [],
    },
    "SC.EDITOR": {
        "completion": "callback-returns",
        "finalizer": "enclosing-transform-only",
        "sources": [("packages/core/src/state.ts", 243, 265)],
        "normal": [],
    },
    "SC.PLUGIN": {
        "completion": "activation-or-shutdown",
        "finalizer": "scoped-plugin-cleanup",
        "sources": [
            ("packages/core/src/plugin.ts", 63, 95),
            ("packages/core/src/plugin.ts", 145, 153),
            ("packages/core/src/plugin.ts", 203, 253),
            ("packages/core/src/plugin.ts", 256, 267),
        ],
        "normal": [
            ("replacement", "/boundObservations/0"),
            ("replacement", "/boundObservations/1"),
            ("persistence", "/boundObservations/0"),
        ],
        "historical": [
            ("failure-cleanup", f"/boundObservations/{index}") for index in range(4)
        ],
    },
}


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
    if reference["task"] != "M5.10.r000":
        raise ValueError("reference task mismatch")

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

    def pinned_source_ref(path, line_start, line_end):
        raw = subprocess.check_output(
            [
                "git",
                "-C",
                str(ROOT),
                "show",
                f"{reference['baseline']['revision']}:{path}",
            ]
        )
        if line_end > len(raw.splitlines()):
            raise ValueError(f"pinned source range outside file: {path}:{line_start}-{line_end}")
        return {
            "revision": reference["baseline"]["revision"],
            "path": path,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "line_start": line_start,
            "line_end": line_end,
        }

    inventory_contexts = inputs["inventory"]["contexts"]
    success_rows = inputs["success"]["rows"]
    editor_rows = inputs["editors"]["rows"]
    effect_rows = inputs["effects"]["rows"]
    error_rows = inputs["errors"]["rows"]
    reconciliation_facets = inputs["reconciliation"]["facets"]

    contexts = {
        row["id"]: (index, row)
        for index, row in enumerate(inventory_contexts)
        if row["id"].startswith("effect.")
    }
    context_success = {
        row["id"]: (index, row)
        for index, row in enumerate(success_rows)
        if row["id"].startswith("effect.")
    }
    editors = {
        row["id"]: (index, row)
        for index, row in enumerate(editor_rows)
        if row["id"].startswith("effect.")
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
            if row["id"].startswith("effect.") or row["id"].startswith("editor.effect.")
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

    scope_cases = []
    for scope_id, spec in SCOPE_CASE_SPECS.items():
        k_refs = [
            pinned_source_ref(path, line_start, line_end)
            for path, line_start, line_end in spec["sources"]
        ]
        k_refs.sort(key=lambda item: (item["path"], item["line_start"]))
        n_refs = [ref(input_id, pointer) for input_id, pointer in spec.get("normal", [])]
        historical_n_refs = [
            ref(input_id, pointer)
            for input_id, pointer in spec.get("historical", [])
        ]
        scope_cases.append(
            {
                "id": scope_id,
                "completion": spec["completion"],
                "finalizer": spec["finalizer"],
                "k_refs": k_refs,
                "n_refs": sorted(n_refs, key=lambda item: (item["input_id"], item["pointer"])),
                "historical_n_refs": sorted(
                    historical_n_refs,
                    key=lambda item: (item["input_id"], item["pointer"]),
                ),
            }
        )

    context_transform_owners = {
        path.removesuffix(".transform"): f"context:effect.{path}"
        for raw_id in contexts
        if (path := raw_id.removeprefix("effect.")).endswith(".transform")
    }

    def scope_for(path, callable_id, editor=False):
        if editor:
            owners = [
                (owner_path, owner_id)
                for owner_path, owner_id in context_transform_owners.items()
                if path == owner_path or path.startswith(owner_path + ".")
            ]
            if not owners:
                raise ValueError(f"missing enclosing transform for {path}")
            owner_id = max(owners, key=lambda item: len(item[0]))[1]
            return {"kind": "enclosing-transform", "owner_ids": [owner_id], "case_ids": ["SC.EDITOR"]}
        if path.endswith(".transform"):
            return {"kind": "registration", "owner_ids": [callable_id], "case_ids": ["SC.TRANSFORM"]}
        if path.endswith(".hook"):
            return {"kind": "registration", "owner_ids": [callable_id], "case_ids": ["SC.HOOK"]}
        if path == "rpc.register":
            return {"kind": "registration", "owner_ids": [callable_id], "case_ids": ["SC.RPC"]}
        if path == "event.subscribe":
            return {"kind": "stream", "owner_ids": [callable_id], "case_ids": ["SC.STREAM"]}
        return {"kind": "none", "owner_ids": [], "case_ids": []}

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
        path = raw_id.removeprefix("effect.")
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
            "lifetime_case_ids": ["SC.PLUGIN"],
            "scope": scope_for(path, callable_id),
        }
        callables.append(callable_record)
        for operation in ("scope", "finalizer"):
            tasks.append(
                {
                    "id": f"M5.10.r.{domain}.{method}.{operation}",
                    "callable_id": callable_id,
                }
            )

    for raw_id in sorted(editors):
        path = raw_id.removeprefix("effect.")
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
            "lifetime_case_ids": ["SC.PLUGIN"],
            "scope": scope_for(path, callable_id, editor=True),
        }
        callables.append(callable_record)
        for operation in ("scope", "finalizer"):
            tasks.append(
                {
                    "id": f"M5.10.r.{domain}.{method}.{operation}",
                    "callable_id": callable_id,
                }
            )

    export_indexes = [33, 70, 101]
    helper = {
        "id": "@opencode/plugin/effect:Plugin.define",
        "alias_refs": sorted(
            [ref("exports", f"/rows/{row_index}/methods/0") for row_index in export_indexes],
            key=lambda item: (item["input_id"], item["pointer"]),
        ),
        "effects_ref": ref("effects", "/rows/915"),
        "normal_ref": ref("core", "/testResults/42"),
    }
    helpers = [helper]

    callables.sort(key=lambda item: item["id"])
    tasks.sort(key=lambda item: item["id"])
    mechanisms.sort(key=lambda item: item["id"])
    controls.sort(key=lambda item: item["id"])
    scenarios.sort(key=lambda item: item["id"])
    scope_cases.sort(key=lambda item: item["id"])
    counts = {
        "callable_cases": sum(len(item["cases"]) for item in callables),
        "callables": len(callables),
        "context": sum(item["domain"] != "editor" and not item["domain"].startswith("editor.") for item in callables),
        "controls": len(controls),
        "editor": sum(item["domain"].startswith("editor.") for item in callables),
        "helpers": len(helpers),
        "mechanisms": len(mechanisms),
        "scenarios": len(scenarios),
        "scope_cases": len(scope_cases),
        "shared_cases": sum(
            len(item["cases"]) for item in mechanisms + controls + scenarios
        ),
        "tasks": len(tasks),
    }
    document = {
        "schema_version": reference["schema_version"],
        "task": "M5.10.r000",
        "baseline": reference["baseline"],
        "historical": reference["historical"],
        "inputs": sorted(input_metadata, key=lambda item: item["id"]),
        "callables": callables,
        "helpers": helpers,
        "mechanisms": mechanisms,
        "controls": controls,
        "scenarios": scenarios,
        "scope_cases": scope_cases,
        "tasks": tasks,
        "counts": counts,
    }
    payload = canonical(document) + b"\n"
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


if __name__ == "__main__":
    main()
