"""Public-contract checks for the 6-007 queued media manifest."""

import gzip
import hashlib
import json
import unittest
import zlib
from pathlib import Path


ROUTE_ROWS = (
    ("assemblyai-transcription", "universal-2", "MQ01", 0, 0),
    ("bfl-images", "flux-pro-1.1", "MQ02", 1, 1),
    ("fal-images", "fal-ai/flux/schnell", "MQ03", 2, 6),
    ("fal-video", "fal-ai/veo3", "MQ04", 3, 7),
    ("google-video", "veo-3.1-generate-preview", "MQ05", 4, 11),
    ("replicate-images", "black-forest-labs/flux-schnell", "MQ06", 5, 16),
    ("runway-video", "gen4.5", "MQ07", 6, 17),
    ("stability-upscale", "creative", "MQ08", 7, 19),
    ("xai-video", "grok-imagine-video", "MQ09", 8, 21),
)
ROUTE_FIELDS = ("model", "submit", "poll", "resume", "result", "cancel", "error")
CASE_POINTERS = {field: field if field != "error" else "terminalError" for field in ROUTE_FIELDS}
SHARED_FIELDS = ("resume", "refresh", "result", "cancel")
OPERATION_CASES = {
    "submit": ("model", "submit"),
    "poll-resume": ("model", "submit", "poll", "resume", "result", "shared:queued#resume", "shared:queued#refresh", "shared:queued#result"),
    "cancel-error": ("model", "submit", "cancel", "error", "shared:queued#cancel"),
}
AU03_FIELDS = (
    ("historical_runtime_ref", "historicalRuntime"),
    ("current_source_ref", "currentSource"),
    ("replacement_source_ref", "replacementSource"),
    ("current_provider_binding_ref", "currentProviderBinding"),
    ("named_cases_ref", "currentNamedCases"),
    ("physical_stream_ref", "physicalStreamEvidence"),
    ("physical_finite_ref", "physicalFiniteEvidence"),
    ("physical_queued_ref", "physicalQueuedEvidence"),
    ("physical_semantics_ref", "physicalSemantics"),
    ("required_unknown_ref", "requiredUnknown"),
)
TOP_KEYS = {
    "schema_version", "story", "task", "evidence_kind", "runtime_executed", "rust_qualified",
    "revisions", "inputs", "counts", "routes", "cases", "operations", "applicability",
}
ROUTE_KEYS = {"id", "model_id", "kind", "case_id", "runtime_case_id", "contract_ref", "runtime_ref", "variants_ref"}
CASE_KEYS = {"id", "route_id", "field", "ref"}
OPERATION_KEYS = {"id", "route_id", "case_ids"}
APPLICABILITY_KEYS = {
    "id", "route_id", "kind", "included", "disposition", "historical_runtime_transfer",
    *(name for name, _ in AU03_FIELDS),
}
REF_KEYS = {"input_id", "pointer", "sha256"}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def record_hash(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


class QueuedManifestContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        try:
            cls.reference_bytes = (cls.root / "reference.json").read_bytes()
            cls.gz_bytes = (cls.root / "manifest.json.gz").read_bytes()
        except OSError:
            raise AssertionError("required public input is missing") from None
        cls.reference = cls.decode_json(cls.reference_bytes, "reference JSON")
        if hashlib.sha256(cls.reference_bytes).hexdigest() != "769312ccdd973bc73e442dfabfe0ef6de90f52dbb56bc074382890fbbd0d1470":
            raise AssertionError("reference.json SHA-256 mismatch")
        cls.manifest = cls.decode_manifest(cls.gz_bytes)

    @staticmethod
    def decode_json(data, label):
        try:
            return json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            raise AssertionError(label + " is not valid UTF-8 JSON") from None

    @classmethod
    def decode_manifest(cls, data):
        if len(data) < 18 or data[:2] != b"\x1f\x8b" or data[2] != 8:
            raise AssertionError("manifest is not a gzip stream")
        flags = data[3]
        if flags & 0x08 or flags & 0xE0:
            raise AssertionError("gzip filename or reserved flags are invalid")
        if data[4:8] != b"\x00\x00\x00\x00" or data[8] != 2:
            raise AssertionError("gzip metadata mismatch")
        try:
            payload = gzip.decompress(data)
        except (OSError, EOFError, zlib.error):
            raise AssertionError("manifest gzip stream is invalid") from None
        if not payload.endswith(b"\n") or payload.endswith(b"\n\n"):
            raise AssertionError("manifest must end with exactly one LF")
        manifest = cls.decode_json(payload[:-1], "manifest document")
        try:
            encoded = canonical(manifest)
        except (TypeError, ValueError):
            raise AssertionError("manifest document cannot be canonicalized") from None
        if encoded != payload[:-1]:
            raise AssertionError("manifest document is not canonical")
        return manifest

    def require(self, condition, message):
        if not condition:
            self.fail(message)

    def unique_records(self, records, label):
        ids = [record.get("id") for record in records]
        self.require(all(isinstance(value, str) and value for value in ids), label + " contains invalid IDs")
        self.require(len(ids) == len(set(ids)), label + " contains duplicate IDs")
        return ids

    def check_ref(self, ref, input_ids, label):
        self.require(isinstance(ref, dict) and set(ref) == REF_KEYS, label + " has invalid ref shape")
        self.require(isinstance(ref["input_id"], str) and ref["input_id"] in input_ids, label + " has unresolved input_id")
        self.require(isinstance(ref["pointer"], str), label + " has invalid pointer")
        key = ref["input_id"] + "#" + ref["pointer"]
        self.require(key in self.reference["field_hashes"], label + " has no field hash")
        self.require(ref["sha256"] == self.reference["field_hashes"][key], label + " field hash mismatch")

    def test_header_counts_and_routes(self):
        manifest = self.manifest
        self.require(set(manifest) == TOP_KEYS, "top-level keys differ from contract")
        self.require(manifest["schema_version"] == 1, "schema_version mismatch")
        self.require(manifest["story"] == "6-007", "story mismatch")
        self.require(manifest["task"] == "M5.07.r000", "task mismatch")
        self.require(manifest["evidence_kind"] == "K", "evidence_kind mismatch")
        self.require(manifest["runtime_executed"] is False, "runtime_executed must be false")
        self.require(manifest["rust_qualified"] is False, "rust_qualified must be false")
        self.require(manifest["revisions"] == self.reference["revisions"], "revision fields differ from reference")
        self.require(manifest["inputs"] == self.reference["inputs"], "inputs differ from reference")
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts differ from expected_counts")
        self.require(manifest["counts"] == {
            "routes": 9, "cases": 67, "operations": 27, "applicability": 23,
            "included": 9, "excluded": 14, "route_cases": 63, "shared_cases": 4,
        }, "count values differ from contract")
        input_ids = self.unique_records(manifest["inputs"], "inputs")

        routes = manifest["routes"]
        route_ids = self.unique_records(routes, "routes")
        self.require(route_ids == sorted(route_ids), "routes are not sorted by ID")
        expected_routes = {"media:" + suffix: (model_id, case_id, index, catalog_index) for suffix, model_id, case_id, index, catalog_index in ROUTE_ROWS}
        self.require(set(route_ids) == set(expected_routes), "route IDs differ from contract")
        expected_route_models = {
            route_id: {
                "model_id": values[0], "case_id": values[1],
                "runtime_case_id": "MQ-FAL-RESUME-1" if route_id == "media:fal-images" else None,
            }
            for route_id, values in expected_routes.items()
        }
        self.require(self.reference["route_models"] == expected_route_models, "reference route_models mismatch")
        summary = self.reference["case_summary"]
        included_route_ids = {"media:" + suffix for suffix, _, _, _, _ in ROUTE_ROWS}
        expected_cancel_mechanisms = {
            "media:assemblyai-transcription": "successful-no-op",
            "media:bfl-images": "successful-no-op",
            "media:fal-images": "http-dispatch",
            "media:fal-video": "http-dispatch",
            "media:google-video": "successful-no-op",
            "media:replicate-images": "http-dispatch",
            "media:runway-video": "http-dispatch",
            "media:stability-upscale": "successful-no-op",
            "media:xai-video": "successful-no-op",
        }
        expected_resume_keys = ["decodeToken", "invalidToken", "request", "snapshot", "withoutSecondSubmit"]
        self.require(set(summary) == included_route_ids, "case_summary route IDs mismatch")
        mechanisms = set()
        missing_snapshots = set()
        for route_id, item in summary.items():
            self.require(set(item) == {"cancel_mechanism", "error_snapshot", "resume_keys"}, "case_summary keys mismatch: " + route_id)
            self.require(item["cancel_mechanism"] == expected_cancel_mechanisms[route_id], "cancel mechanism mismatch: " + route_id)
            mechanisms.add(item["cancel_mechanism"])
            self.require(isinstance(item["error_snapshot"], bool), "error_snapshot must be boolean: " + route_id)
            self.require(item["resume_keys"] == expected_resume_keys, "resume summary mismatch: " + route_id)
            if not item["error_snapshot"]:
                missing_snapshots.add(route_id)
        self.require(mechanisms == {"http-dispatch", "successful-no-op"}, "case_summary does not distinguish cancel mechanisms")
        self.require(missing_snapshots == {"media:stability-upscale"}, "Stability Upscale snapshot summary mismatch")
        runtime_case_routes = [route["id"] for route in routes if route.get("runtime_case_id") is not None]
        self.require(runtime_case_routes == ["media:fal-images"], "historical runtime case assignment mismatch")
        for route in routes:
            route_id = route["id"]
            self.require(set(route) == ROUTE_KEYS, "route has incorrect keys: " + route_id)
            model_id, case_id, queued_index, catalog_index = expected_routes[route_id]
            self.require(route["model_id"] == model_id, "route model_id mismatch: " + route_id)
            self.require(route["kind"] == "queued", "route kind mismatch: " + route_id)
            self.require(route["case_id"] == case_id, "route case_id mismatch: " + route_id)
            expected_runtime_case_id = "MQ-FAL-RESUME-1" if route_id == "media:fal-images" else None
            self.require(route["runtime_case_id"] == expected_runtime_case_id, "route runtime_case_id mismatch: " + route_id)
            expected_refs = {
                "contract_ref": ("queued", "/cards/" + str(queued_index)),
                "runtime_ref": ("catalog", "/routes/" + str(catalog_index) + "/runtime"),
                "variants_ref": ("catalog", "/routes/" + str(catalog_index) + "/variants"),
            }
            for field, (input_id, pointer) in expected_refs.items():
                ref = route[field]
                self.check_ref(ref, input_ids, "route " + route_id + " " + field)
                self.require(ref["input_id"] == input_id and ref["pointer"] == pointer, "route pointer mismatch: " + route_id + " " + field)
            if route_id == "media:fal-images":
                key = "catalog#/routes/6/runtime"
                self.require(route["runtime_ref"]["sha256"] == self.reference["field_hashes"][key], "MQ-FAL-RESUME-1 runtime_ref hash mismatch")

    def test_cases_operations_and_distribution(self):
        manifest = self.manifest
        route_records = manifest["routes"]
        self.unique_records(route_records, "routes")
        route_map = {route["id"]: route for route in route_records}
        input_ids = {item["id"] for item in manifest["inputs"]}
        cases = manifest["cases"]
        case_ids = self.unique_records(cases, "cases")
        self.require(case_ids == sorted(case_ids), "cases are not sorted by ID")
        route_case_ids = {route_id + "#" + field for route_id in route_map for field in ROUTE_FIELDS}
        shared_case_ids = {"shared:queued#" + field for field in SHARED_FIELDS}
        self.require(set(case_ids) == route_case_ids | shared_case_ids, "case matrix mismatch")
        self.require(len(cases) == 67 and len(route_case_ids) == 63 and len(shared_case_ids) == 4, "case distribution counts mismatch")
        for suffix, _, _, queued_index, _ in ROUTE_ROWS:
            route_id = "media:" + suffix
            for field, source_field in CASE_POINTERS.items():
                case_id = route_id + "#" + field
                case = next(item for item in cases if item["id"] == case_id)
                self.require(set(case) == CASE_KEYS, "case has incorrect keys: " + case_id)
                self.require(case["route_id"] == route_id and case["field"] == field, "case ID fields disagree: " + case_id)
                ref = case["ref"]
                self.check_ref(ref, input_ids, "case " + case_id)
                pointer = "/cards/" + str(queued_index) + "/" + source_field
                self.require(ref["input_id"] == "queued" and ref["pointer"] == pointer, "case pointer mismatch: " + case_id)
                if route_id == "media:stability-upscale" and field == "error":
                    key = "queued#/cards/7/terminalError"
                    self.require(ref["sha256"] == self.reference["field_hashes"][key], "Stability Upscale error field hash mismatch")
        for field in SHARED_FIELDS:
            case_id = "shared:queued#" + field
            case = next(item for item in cases if item["id"] == case_id)
            self.require(set(case) == CASE_KEYS, "shared case has incorrect keys: " + case_id)
            self.require(case["route_id"] is None and case["field"] == field, "shared case fields mismatch: " + case_id)
            self.check_ref(case["ref"], input_ids, "shared case " + case_id)
            self.require(case["ref"]["input_id"] == "queued" and case["ref"]["pointer"] == "/shared/" + field, "shared case pointer mismatch: " + case_id)

        operations = manifest["operations"]
        operation_ids = self.unique_records(operations, "operations")
        self.require(operation_ids == sorted(operation_ids), "operations are not sorted by ID")
        expected_operations = {
            "M5.07.r." + suffix + "." + operation
            for suffix, _, _, _, _ in ROUTE_ROWS
            for operation in OPERATION_CASES
        }
        self.require(set(operation_ids) == expected_operations, "operation IDs differ from contract")
        self.require(len(operations) == 27, "operation count mismatch")
        for operation in operations:
            operation_id = operation["id"]
            self.require(set(operation) == OPERATION_KEYS, "operation has incorrect keys: " + operation_id)
            suffix, name = operation_id.removeprefix("M5.07.r.").rsplit(".", 1)
            route_id = "media:" + suffix
            self.require(operation["route_id"] == route_id and route_id in route_map, "operation route mismatch: " + operation_id)
            self.require(name in OPERATION_CASES, "operation name mismatch: " + operation_id)
            case_ids_for_op = []
            for value in OPERATION_CASES[name]:
                case_ids_for_op.append(value if value.startswith("shared:") else route_id + "#" + value)
            self.require(operation["case_ids"] == sorted(case_ids_for_op), "operation case distribution mismatch: " + operation_id)

    def test_applicability_and_field_reference_coverage(self):
        manifest = self.manifest
        selection = self.reference["selection"]
        applicability = manifest["applicability"]
        ids = self.unique_records(applicability, "applicability")
        self.require(ids == sorted(ids), "applicability is not sorted by ID")
        self.require(set(ids) == set(self.reference["record_hashes"]["applicability"]), "applicability IDs differ from reference hashes")
        self.require(len(applicability) == 23, "applicability count mismatch")
        route_ids = [record["route_id"] for record in applicability]
        self.require(len(route_ids) == len(set(route_ids)), "duplicate applicability route IDs")
        self.require(set(route_ids) == set(selection), "applicability routes differ from selection")
        input_ids = {item["id"] for item in self.manifest["inputs"]}
        residual_indices = {route_id: index for index, route_id in enumerate(sorted(selection))}
        included_routes = {"media:" + suffix for suffix, _, _, _, _ in ROUTE_ROWS}
        expected_dispositions = {
            "media:assemblyai-transcription": "current-exact-adapter",
            "media:bfl-images": "historical-adapter-not-shipped-at-current-revision",
            "media:fal-images": "historical-adapter-not-shipped-at-current-revision",
            "media:fal-video": "historical-adapter-not-shipped-at-current-revision",
            "media:google-video": "different-current-wire-route",
            "media:replicate-images": "historical-adapter-not-shipped-at-current-revision",
            "media:runway-video": "historical-adapter-not-shipped-at-current-revision",
            "media:stability-upscale": "historical-adapter-not-shipped-at-current-revision",
            "media:xai-video": "current-exact-adapter",
        }
        operation_routes = {item["route_id"] for item in manifest["operations"]}
        case_routes = {item["route_id"] for item in manifest["cases"] if item["route_id"] is not None}
        applicability_refs = []
        for record in applicability:
            record_id = record["id"]
            self.require(set(record) == APPLICABILITY_KEYS, "applicability record has incorrect keys: " + record_id)
            route_id = record["route_id"]
            self.require(route_id in selection, "applicability route is unresolved: " + record_id)
            expected_selection = selection[route_id]
            for key in ("kind", "included", "disposition"):
                self.require(record[key] == expected_selection[key], "applicability selection mismatch: " + record_id + " " + key)
            self.require(record["historical_runtime_transfer"] is False, "historical runtime transfer is not false: " + record_id)
            self.require(record["included"] is (route_id in included_routes), "applicability inclusion mismatch: " + record_id)
            if route_id in included_routes:
                self.require(record["disposition"] == expected_dispositions[route_id], "included disposition mismatch: " + record_id)
                self.require(route_id in operation_routes and route_id in case_routes, "included route lacks cases or operations: " + record_id)
            else:
                self.require(route_id not in operation_routes, "excluded route has operations: " + record_id)
                self.require(route_id not in case_routes, "excluded route has cases: " + record_id)

            index = residual_indices[route_id]
            for ref_name, au03_field in AU03_FIELDS:
                ref = record[ref_name]
                self.check_ref(ref, input_ids, "applicability " + record_id + " " + ref_name)
                pointer = "/mediaResiduals/" + str(index) + "/" + au03_field
                self.require(ref["input_id"] == "au03" and ref["pointer"] == pointer, "applicability pointer mismatch: " + record_id + " " + ref_name)
                applicability_refs.append(ref["input_id"] + "#" + ref["pointer"])

        all_refs = []
        for route in manifest["routes"]:
            all_refs.extend(route[name]["input_id"] + "#" + route[name]["pointer"] for name in ("contract_ref", "runtime_ref", "variants_ref"))
        all_refs.extend(item["ref"]["input_id"] + "#" + item["ref"]["pointer"] for item in manifest["cases"])
        all_refs.extend(applicability_refs)
        field_hashes = self.reference["field_hashes"]
        self.require(len(all_refs) == len(set(all_refs)), "duplicate field references")
        self.require(set(all_refs) == set(field_hashes), "field references differ from field_hashes")
        self.require(len(field_hashes) == 324, "field_hashes count mismatch")

    def test_record_hashes(self):
        for section in ("routes", "cases", "operations", "applicability"):
            records = self.manifest[section]
            ids = self.unique_records(records, section)
            hashes = self.reference["record_hashes"][section]
            self.require(ids == sorted(ids), section + " is not sorted by ID")
            self.require(set(ids) == set(hashes), section + " IDs differ from record_hashes")
            for record in records:
                try:
                    digest = record_hash(record)
                except (TypeError, ValueError):
                    self.fail(section + " record cannot be canonicalized: " + record["id"])
                self.require(digest == hashes[record["id"]], section + " record hash mismatch: " + record["id"])


if __name__ == "__main__":
    unittest.main()
