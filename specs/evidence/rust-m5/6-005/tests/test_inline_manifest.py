"""Public-contract checks for the 6-005 inline media manifest."""

import gzip
import hashlib
import json
import unittest
import zlib
from pathlib import Path


ROUTE_ROWS = (
    ("deepgram-transcription", "nova-3", 0, 4),
    ("google-images", "gemini-3.1-flash-image", 1, 8),
    ("meta-images", "muse-image-1.0", 2, 12),
    ("stability-images", "core", 3, 18),
    ("xai-images", "grok-imagine-image", 4, 20),
    ("zai-images", "glm-image", 5, 22),
)
ROUTE_INDEX = {
    "media:" + suffix: (inline_index, catalog_index, model_id)
    for suffix, model_id, inline_index, catalog_index in ROUTE_ROWS
}
CASE_FIELDS = ("model", "input", "body", "result", "error")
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
ROUTE_KEYS = {"id", "model_id", "kind", "contract_ref", "runtime_ref", "variants_ref"}
CASE_KEYS = {"id", "route_id", "field", "ref"}
OPERATION_KEYS = {"id", "route_id", "case_ids"}
APPLICABILITY_KEYS = {
    "id", "route_id", "kind", "included", "disposition", "historical_runtime_transfer",
    *(name for name, _ in AU03_FIELDS),
}
REF_KEYS = {"input_id", "pointer", "sha256"}
HISTORICAL_RUNTIME = {
    "disposition": "source-only", "caseID": None, "runtimeAttempt": None, "evidenceRefs": [],
}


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


class InlineManifestContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        try:
            cls.reference_bytes = (cls.root / "reference.json").read_bytes()
            cls.gz_bytes = (cls.root / "manifest.json.gz").read_bytes()
        except OSError:
            raise AssertionError("required public input is missing") from None
        cls.reference = cls.decode_json(cls.reference_bytes, "reference JSON")
        if hashlib.sha256(cls.reference_bytes).hexdigest() != "7aeb2b527754f440258d0047c370c5324b870c8886dcb06d810d284c77cf9275":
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

    def check_record_hashes(self, section, records):
        hashes = self.reference["record_hashes"][section]
        ids = self.unique_records(records, section)
        self.require(ids == sorted(ids), section + " records are not sorted by ID")
        self.require(set(ids) == set(hashes), section + " IDs differ from reference hashes")
        for item in records:
            try:
                digest = record_hash(item)
            except (TypeError, ValueError):
                self.fail(section + " record cannot be canonicalized: " + item["id"])
            self.require(digest == hashes[item["id"]], section + " record hash mismatch: " + item["id"])

    def test_manifest_header_counts_and_routes(self):
        manifest = self.manifest
        self.require(set(manifest) == TOP_KEYS, "top-level keys differ from contract")
        self.require(manifest["schema_version"] == 1, "schema_version mismatch")
        self.require(manifest["story"] == "6-005", "story mismatch")
        self.require(manifest["task"] == "M5.05.r000", "task mismatch")
        self.require(manifest["evidence_kind"] == "K", "evidence_kind mismatch")
        self.require(manifest["runtime_executed"] is False, "runtime_executed must be false")
        self.require(manifest["rust_qualified"] is False, "rust_qualified must be false")
        self.require(manifest["revisions"] == self.reference["revisions"], "revision fields differ from reference")
        self.require(manifest["inputs"] == self.reference["inputs"], "inputs differ from reference")
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts differ from expected_counts")
        input_ids = self.unique_records(manifest["inputs"], "inputs")
        self.require(manifest["counts"] == {"routes": 6, "cases": 30, "operations": 12, "applicability": 23, "included": 6, "excluded": 17}, "count values differ from contract")
        self.require(self.reference["route_models"] == {route_id: data[2] for route_id, data in ROUTE_INDEX.items()}, "reference route_models mismatch")

        routes = manifest["routes"]
        route_ids = self.unique_records(routes, "routes")
        self.require(route_ids == sorted(route_ids), "routes are not sorted by ID")
        self.require(set(route_ids) == set(ROUTE_INDEX), "route IDs differ from contract")
        for route in routes:
            route_id = route["id"]
            self.require(set(route) == ROUTE_KEYS, "route has incorrect keys: " + route_id)
            inline_index, catalog_index, model_id = ROUTE_INDEX[route_id]
            self.require(route["model_id"] == model_id, "route model_id mismatch: " + route_id)
            self.require(route["kind"] == "inline", "route kind mismatch: " + route_id)
            expected_refs = {
                "contract_ref": ("inline", "/routes/" + str(inline_index)),
                "runtime_ref": ("catalog", "/routes/" + str(catalog_index) + "/runtime"),
                "variants_ref": ("catalog", "/routes/" + str(catalog_index) + "/variants"),
            }
            for field, (input_id, pointer) in expected_refs.items():
                ref = route[field]
                self.check_ref(ref, input_ids, "route " + route_id + " " + field)
                self.require(ref["input_id"] == input_id and ref["pointer"] == pointer, "route pointer mismatch: " + route_id + " " + field)

    def test_cases_operations_and_distribution(self):
        manifest = self.manifest
        route_map = {route["id"]: route for route in manifest["routes"]}
        input_ids = {item["id"] for item in manifest["inputs"]}
        cases = manifest["cases"]
        case_ids = self.unique_records(cases, "cases")
        self.require(case_ids == sorted(case_ids), "cases are not sorted by ID")
        expected_case_ids = {route_id + "#" + field for route_id in route_map for field in CASE_FIELDS}
        self.require(set(case_ids) == expected_case_ids, "case matrix mismatch")
        self.require(len(cases) == 30, "case count mismatch")
        case_field_pointers = {
            "model": "public_model", "input": "input", "body": "request", "result": "success", "error": "error",
        }
        for case in cases:
            case_id = case["id"]
            self.require(set(case) == CASE_KEYS, "case has incorrect keys: " + case_id)
            route_id, field = case_id.rsplit("#", 1)
            self.require(case["route_id"] == route_id and case["field"] == field, "case ID fields disagree: " + case_id)
            inline_index = ROUTE_INDEX[route_id][0]
            ref = case["ref"]
            self.check_ref(ref, input_ids, "case " + case_id)
            self.require(ref["input_id"] == "inline", "case input ID mismatch: " + case_id)
            self.require(ref["pointer"] == "/routes/" + str(inline_index) + "/" + case_field_pointers[field], "case pointer mismatch: " + case_id)

        operations = manifest["operations"]
        operation_ids = self.unique_records(operations, "operations")
        self.require(operation_ids == sorted(operation_ids), "operations are not sorted by ID")
        expected_operations = {
            "M5.05.r." + suffix + "." + operation
            for suffix, _, _, _ in ROUTE_ROWS
            for operation in ("body-result", "errors")
        }
        self.require(set(operation_ids) == expected_operations, "operation IDs differ from contract")
        self.require(len(operations) == 12, "operation count mismatch")
        for operation in operations:
            operation_id = operation["id"]
            self.require(set(operation) == OPERATION_KEYS, "operation has incorrect keys: " + operation_id)
            parts = operation_id.removeprefix("M5.05.r.").rsplit(".", 1)
            suffix, kind = parts
            route_id = "media:" + suffix
            self.require(operation["route_id"] == route_id and route_id in route_map, "operation route mismatch: " + operation_id)
            self.require(kind in ("body-result", "errors"), "operation kind mismatch: " + operation_id)
            expected_fields = ("model", "input", "body", "result" if kind == "body-result" else "error")
            expected_ids = sorted(route_id + "#" + field for field in expected_fields)
            self.require(operation["case_ids"] == expected_ids, "operation case distribution mismatch: " + operation_id)

    def test_applicability_and_field_reference_coverage(self):
        manifest = self.manifest
        selection = self.reference["selection"]
        applicability = manifest["applicability"]
        applicability_ids = self.unique_records(applicability, "applicability")
        self.require(applicability_ids == sorted(applicability_ids), "applicability is not sorted by ID")
        self.require(set(applicability_ids) == set(self.reference["record_hashes"]["applicability"]), "applicability IDs differ from reference hashes")
        self.require(len(applicability) == 23, "applicability count mismatch")
        applicability_route_ids = [record["route_id"] for record in applicability]
        self.require(len(applicability_route_ids) == len(set(applicability_route_ids)), "duplicate applicability route IDs")
        self.require(set(applicability_route_ids) == set(selection), "applicability routes differ from selection")
        input_ids = {item["id"] for item in manifest["inputs"]}
        residual_index = {route_id: index for index, route_id in enumerate(sorted(selection))}
        included_routes = {"media:" + suffix for suffix, _, _, _ in ROUTE_ROWS}
        operation_routes = {operation["route_id"] for operation in manifest["operations"]}
        case_routes = {case["route_id"] for case in manifest["cases"]}
        ref_keys = []

        for record in applicability:
            record_id = record["id"]
            self.require(set(record) == APPLICABILITY_KEYS, "applicability record has incorrect keys: " + record_id)
            route_id = record["route_id"]
            self.require(route_id in selection, "applicability route is unresolved: " + record_id)
            expected_selection = selection[route_id]
            for key in ("kind", "included", "disposition"):
                self.require(record[key] == expected_selection[key], "applicability selection mismatch: " + record_id + " " + key)
            self.require(record["historical_runtime_transfer"] is False, "applicability transfers historical runtime: " + record_id)
            self.require(record["included"] is (route_id in included_routes), "applicability inclusion mismatch: " + record_id)
            if route_id in included_routes:
                expected_disposition = "historical-adapter-not-shipped-at-current-revision" if route_id == "media:stability-images" else "current-exact-adapter"
                self.require(record["disposition"] == expected_disposition, "included disposition mismatch: " + record_id)
            else:
                self.require(route_id not in operation_routes, "excluded route has operations: " + record_id)
                self.require(route_id not in case_routes, "excluded route has cases: " + record_id)

            residual_position = residual_index[route_id]
            for ref_name, au03_field in AU03_FIELDS:
                ref = record[ref_name]
                self.check_ref(ref, input_ids, "applicability " + record_id + " " + ref_name)
                expected_pointer = "/mediaResiduals/" + str(residual_position) + "/" + au03_field
                self.require(ref["input_id"] == "au03" and ref["pointer"] == expected_pointer, "applicability pointer mismatch: " + record_id + " " + ref_name)
                if route_id in included_routes and ref_name == "historical_runtime_ref":
                    self.require(ref["sha256"] == record_hash(HISTORICAL_RUNTIME), "historical runtime hash mismatch: " + route_id)
                ref_keys.append(ref["input_id"] + "#" + ref["pointer"])

        for route_id, route in ((route["id"], route) for route in manifest["routes"]):
            residual = next(record for record in applicability if record["route_id"] == route_id)
            self.require(residual["included"] is True, "inline route not included: " + route_id)

        all_ref_keys = []
        for route in manifest["routes"]:
            for field in ("contract_ref", "runtime_ref", "variants_ref"):
                ref = route[field]
                all_ref_keys.append(ref["input_id"] + "#" + ref["pointer"])
        for case in manifest["cases"]:
            ref = case["ref"]
            all_ref_keys.append(ref["input_id"] + "#" + ref["pointer"])
        all_ref_keys.extend(ref_keys)
        field_hashes = self.reference["field_hashes"]
        self.require(len(all_ref_keys) == len(set(all_ref_keys)), "duplicate field references")
        self.require(set(all_ref_keys) == set(field_hashes), "field reference set differs from field_hashes")
        self.require(len(field_hashes) == 278, "field_hashes count mismatch")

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
