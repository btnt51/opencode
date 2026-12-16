import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent
REFERENCE_SHA256 = "7aeb2b527754f440258d0047c370c5324b870c8886dcb06d810d284c77cf9275"
APPLICABILITY_FIELDS = {
    "historical_runtime_ref": "historicalRuntime",
    "current_source_ref": "currentSource",
    "replacement_source_ref": "replacementSource",
    "current_provider_binding_ref": "currentProviderBinding",
    "named_cases_ref": "currentNamedCases",
    "physical_stream_ref": "physicalStreamEvidence",
    "physical_finite_ref": "physicalFiniteEvidence",
    "physical_queued_ref": "physicalQueuedEvidence",
    "physical_semantics_ref": "physicalSemantics",
    "required_unknown_ref": "requiredUnknown",
}
CASE_FIELDS = {
    "model": "public_model",
    "input": "input",
    "body": "request",
    "result": "success",
    "error": "error",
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

    inputs = {}
    for item in reference["inputs"]:
        raw = (ROOT / item["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"input hash mismatch: {item['id']}")
        content = gzip.decompress(raw) if item["path"].endswith(".gz") else raw
        inputs[item["id"]] = json.loads(content)

    inline_routes = inputs["inline"]["routes"]
    catalog_routes = inputs["catalog"]["routes"]
    residuals = inputs["au03"]["mediaResiduals"]
    inline_indexes = {route["id"]: index for index, route in enumerate(inline_routes)}
    catalog_indexes = {route["id"]: index for index, route in enumerate(catalog_routes)}
    catalog_by_id = {route["id"]: route for route in catalog_routes}

    def value_at(input_id, pointer):
        value = inputs[input_id]
        if pointer:
            for segment in pointer.strip("/").split("/"):
                value = value[int(segment)] if isinstance(value, list) else value[segment]
        return value

    def field_ref(input_id, pointer):
        value_hash = hashlib.sha256(canonical(value_at(input_id, pointer))).hexdigest()
        expected = reference["field_hashes"][f"{input_id}#{pointer}"]
        if value_hash != expected:
            raise ValueError(f"field hash mismatch: {input_id}#{pointer}")
        return {"input_id": input_id, "pointer": pointer, "sha256": value_hash}

    route_records = []
    cases = []
    for route_id, catalog_route in catalog_by_id.items():
        if catalog_route["kind"] != "inline":
            continue
        inline_index = inline_indexes[route_id]
        catalog_index = catalog_indexes[route_id]
        inline_route = inline_routes[inline_index]
        if catalog_route["selectedCaseProjection"] != inline_route:
            raise ValueError(f"selected case projection mismatch: {route_id}")
        historical_runtime = {
            "disposition": "source-only",
            "caseID": None,
            "runtimeAttempt": None,
            "evidenceRefs": [],
        }
        if catalog_route["runtime"] != historical_runtime:
            raise ValueError(f"unexpected runtime data: {route_id}")
        route_records.append(
            {
                "id": route_id,
                "model_id": inline_route["model_id"],
                "kind": catalog_route["kind"],
                "contract_ref": field_ref("inline", f"/routes/{inline_index}"),
                "runtime_ref": field_ref("catalog", f"/routes/{catalog_index}/runtime"),
                "variants_ref": field_ref("catalog", f"/routes/{catalog_index}/variants"),
            }
        )
        for case_field, source_field in CASE_FIELDS.items():
            case_id = f"{route_id}#{case_field}"
            cases.append(
                {
                    "id": case_id,
                    "route_id": route_id,
                    "field": case_field,
                    "ref": field_ref("inline", f"/routes/{inline_index}/{source_field}"),
                }
            )

    operations = []
    for route in route_records:
        route_id = route["id"]
        prefix = route_id.removeprefix("media:")
        operations.extend(
            [
                {
                    "id": f"M5.05.r.{prefix}.body-result",
                    "route_id": route_id,
                    "case_ids": sorted(
                        [f"{route_id}#model", f"{route_id}#input", f"{route_id}#body", f"{route_id}#result"]
                    ),
                },
                {
                    "id": f"M5.05.r.{prefix}.errors",
                    "route_id": route_id,
                    "case_ids": sorted(
                        [f"{route_id}#model", f"{route_id}#input", f"{route_id}#body", f"{route_id}#error"]
                    ),
                },
            ]
        )

    applicability = []
    for residual_index, residual in enumerate(residuals):
        route_id = residual["original"]["routeID"]
        route_kind = catalog_by_id[route_id]["kind"]
        refs = {
            output_key: field_ref(
                "au03",
                f"/mediaResiduals/{residual_index}/{source_key}",
            )
            for output_key, source_key in APPLICABILITY_FIELDS.items()
        }
        applicability.append(
            {
                "id": residual["id"],
                "route_id": route_id,
                "kind": route_kind,
                "included": route_kind == "inline",
                "disposition": residual["disposition"],
                "historical_runtime_transfer": residual["historicalRuntimeTransfer"],
                **refs,
            }
        )

    route_records.sort(key=lambda item: item["id"])
    cases.sort(key=lambda item: item["id"])
    operations.sort(key=lambda item: item["id"])
    applicability.sort(key=lambda item: item["id"])
    document = {
        "schema_version": 1,
        "story": "6-005",
        "task": "M5.05.r000",
        "evidence_kind": "K",
        "runtime_executed": False,
        "rust_qualified": False,
        "revisions": reference["revisions"],
        "inputs": reference["inputs"],
        "counts": reference["expected_counts"],
        "routes": route_records,
        "cases": cases,
        "operations": operations,
        "applicability": applicability,
    }
    payload = canonical(document) + b"\n"
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


if __name__ == "__main__":
    main()
