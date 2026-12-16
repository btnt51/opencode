import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent
REFERENCE_SHA256 = "769312ccdd973bc73e442dfabfe0ef6de90f52dbb56bc074382890fbbd0d1470"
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
ROUTE_CASE_FIELDS = {
    "model": "model",
    "submit": "submit",
    "poll": "poll",
    "resume": "resume",
    "result": "result",
    "cancel": "cancel",
    "error": "terminalError",
}
SHARED_FIELDS = ["resume", "refresh", "result", "cancel"]
OPERATION_FIELDS = {
    "submit": ["model", "submit"],
    "poll-resume": ["model", "submit", "poll", "resume", "result"],
    "cancel-error": ["model", "submit", "cancel", "error"],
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

    queued_cards = inputs["queued"]["cards"]
    catalog_routes = inputs["catalog"]["routes"]
    residuals = inputs["au03"]["mediaResiduals"]
    queued_indexes = {card["identity"]: index for index, card in enumerate(queued_cards)}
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

    routes = []
    cases = []
    for route_id, catalog_route in catalog_by_id.items():
        if catalog_route["kind"] != "queued":
            continue
        queued_index = queued_indexes[route_id]
        catalog_index = catalog_indexes[route_id]
        card = queued_cards[queued_index]
        if catalog_route["selectedCaseProjection"] != card:
            raise ValueError(f"selected case projection mismatch: {route_id}")
        routes.append(
            {
                "id": route_id,
                "model_id": card["model"],
                "kind": catalog_route["kind"],
                "case_id": card["id"],
                "runtime_case_id": catalog_route["runtime"]["caseID"],
                "contract_ref": field_ref("queued", f"/cards/{queued_index}"),
                "runtime_ref": field_ref("catalog", f"/routes/{catalog_index}/runtime"),
                "variants_ref": field_ref("catalog", f"/routes/{catalog_index}/variants"),
            }
        )
        for case_field, source_field in ROUTE_CASE_FIELDS.items():
            cases.append(
                {
                    "id": f"{route_id}#{case_field}",
                    "route_id": route_id,
                    "field": case_field,
                    "ref": field_ref("queued", f"/cards/{queued_index}/{source_field}"),
                }
            )

    shared_cases = []
    for case_field in SHARED_FIELDS:
        shared_cases.append(
            {
                "id": f"shared:queued#{case_field}",
                "route_id": None,
                "field": case_field,
                "ref": field_ref("queued", f"/shared/{case_field}"),
            }
        )
    cases.extend(shared_cases)

    operations = []
    shared_ids = [case["id"] for case in shared_cases]
    for route in routes:
        route_id = route["id"]
        suffix = route_id.removeprefix("media:")
        for operation, fields in OPERATION_FIELDS.items():
            case_ids = [f"{route_id}#{field}" for field in fields]
            if operation == "poll-resume":
                case_ids.extend(shared_ids[:3])
            if operation == "cancel-error":
                case_ids.append(shared_ids[3])
            operations.append(
                {
                    "id": f"M5.07.r.{suffix}.{operation}",
                    "route_id": route_id,
                    "case_ids": sorted(case_ids),
                }
            )

    applicability = []
    for residual_index, residual in enumerate(residuals):
        route_id = residual["original"]["routeID"]
        kind = catalog_by_id[route_id]["kind"]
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
                "kind": kind,
                "included": kind == "queued",
                "disposition": residual["disposition"],
                "historical_runtime_transfer": False,
                **refs,
            }
        )

    routes.sort(key=lambda item: item["id"])
    cases.sort(key=lambda item: item["id"])
    operations.sort(key=lambda item: item["id"])
    applicability.sort(key=lambda item: item["id"])
    document = {
        "schema_version": 1,
        "story": "6-007",
        "task": "M5.07.r000",
        "evidence_kind": "K",
        "runtime_executed": False,
        "rust_qualified": False,
        "revisions": reference["revisions"],
        "inputs": reference["inputs"],
        "counts": reference["expected_counts"],
        "routes": routes,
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
