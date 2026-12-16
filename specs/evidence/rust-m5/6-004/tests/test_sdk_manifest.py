"""Public-contract checks for the 6-004 SDK evidence manifest."""

import base64
import gzip
import hashlib
import json
import re
import unittest
import zlib
from pathlib import Path


PROVIDER_DATA = {
    "aihubmix": {"package": "@aihubmix/ai-sdk-provider", "catalog_model_count": 149, "pin": "2.2.1", "requirement": "^3.0.0"},
    "sap-ai-core": {"package": "@jerome-benoit/sap-ai-provider-v2", "catalog_model_count": 46, "pin": "5.1.2", "requirement": "^4.0.37"},
    "qvac": {"package": "@qvac/ai-sdk-provider", "catalog_model_count": 9, "pin": "0.15.0", "requirement": "^4.0.10"},
    "salad-cloud": {"package": "@saladtechnologies-oss/ai-sdk-provider", "catalog_model_count": 1, "pin": "0.2.0", "requirement": "^4.0.7"},
    "merge-gateway": {"package": "merge-gateway-ai-sdk-provider", "catalog_model_count": 201, "pin": "0.3.0", "requirement": ">=2.0.0"},
    "watsonx": {"package": "watsonx-ai-provider", "catalog_model_count": 5, "pin": "2.1.0", "requirement": "^3.0.8"},
    "gitlab": {"package": "gitlab-ai-provider", "catalog_model_count": 31, "pin": None, "requirement": None},
    "claude-agent": {"package": "@opencode/claude-agent", "catalog_model_count": None, "pin": None, "requirement": None},
}
FIXTURE_VERSIONS = {provider_id: data["pin"] for provider_id, data in PROVIDER_DATA.items() if data["pin"] is not None}
OPERATIONS = ("abort", "errors", "models", "resources", "stream")
MODEL_CASES = ["provider-stock:69", "provider-stock:73"] + ["core-stock:" + str(index) for index in range(180, 187)]
MODEL_CASES = sorted(MODEL_CASES)
GITLAB_MODEL_CASES = sorted(MODEL_CASES + ["core-stock:" + str(index) for index in range(244, 252)])
AI_SDK_CELLS = [
    "protocol:ai-sdk#" + facet
    for facet in (
        "cache", "continuation", "provider.error", "reasoning", "stream.cancel", "stream.eof",
        "text.request", "text.response", "tools.call", "tools.result", "usage",
    )
]
OP_HANDOFF_FACETS = {
    "models": (),
    "abort": ("stream.cancel",),
    "resources": ("stream.cancel", "stream.eof"),
    "errors": ("provider.error",),
    "stream": tuple(facet for facet in (
        "cache", "continuation", "reasoning", "stream.eof", "text.request", "text.response",
        "tools.call", "tools.result", "usage",
    )),
}
EXCLUSION_IDS = {
    "@ai-sdk/alibaba", "@ai-sdk/amazon-bedrock", "@ai-sdk/anthropic", "@ai-sdk/azure",
    "@ai-sdk/cerebras", "@ai-sdk/cohere", "@ai-sdk/deepinfra", "@ai-sdk/gateway",
    "@ai-sdk/google", "@ai-sdk/google-vertex", "@ai-sdk/google-vertex/anthropic", "@ai-sdk/groq",
    "@ai-sdk/mistral", "@ai-sdk/openai", "@ai-sdk/openai-compatible", "@ai-sdk/togetherai",
    "@ai-sdk/xai", "@openrouter/ai-sdk-provider", "ai-gateway-provider", "venice-ai-sdk-provider",
    "host-specific", "azure-chat", "mantle", "legacy-native-aliases",
}
TOP_KEYS = {
    "schema_version", "document_role", "story", "task", "evidence_kind", "runtime_executed",
    "rust_qualified", "revisions", "inputs", "counts", "providers", "operations", "fixture_pins",
    "cases", "exclusions", "handoff_cells", "boundaries",
}
REF_KEYS = {"role", "input_id", "pointer"}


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


class SDKManifestContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        try:
            cls.reference_bytes = (cls.root / "reference.json").read_bytes()
            cls.gz_bytes = (cls.root / "manifest.json.gz").read_bytes()
        except OSError:
            raise AssertionError("required public input is missing") from None
        cls.reference = cls.decode_json(cls.reference_bytes, "reference JSON")
        if hashlib.sha256(cls.reference_bytes).hexdigest() != "64b9e248df81ae217cbd5b82973630e009bff55f3578a42715e9f5277280d0fd":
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
            raise AssertionError("gzip metadata does not match level 9 and mtime 0")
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
        self.require(all(isinstance(value, str) and value for value in ids), label + " contains an invalid ID")
        self.require(len(ids) == len(set(ids)), label + " contains duplicate IDs")
        return ids

    def check_ref(self, ref, input_ids, label):
        self.require(isinstance(ref, dict) and set(ref) == REF_KEYS, label + " has an invalid ref shape")
        self.require(isinstance(ref["role"], str), label + " ref role is not a string")
        self.require(isinstance(ref["input_id"], str) and ref["input_id"] in input_ids, label + " ref input_id is unresolved")
        self.require(isinstance(ref["pointer"], str), label + " ref pointer is not a string")

    def check_hashes(self, section, records):
        hashes = self.reference["record_hashes"][section]
        ids = self.unique_records(records, section)
        self.require(set(ids) == set(hashes), section + " IDs differ from reference hashes")
        self.require(ids == sorted(ids), section + " records are not sorted by ID")
        for item in records:
            try:
                digest = record_hash(item)
            except (TypeError, ValueError):
                self.fail(section + " record cannot be canonicalized: " + item["id"])
            self.require(digest == hashes[item["id"]], section + " record hash mismatch: " + item["id"])

    def test_document_packaging_counts_and_inputs(self):
        manifest = self.manifest
        self.require(set(manifest) == TOP_KEYS, "top-level keys differ from contract")
        self.require(manifest["schema_version"] == 1, "schema_version mismatch")
        self.require(manifest["document_role"] == "manifest", "document_role mismatch")
        self.require(manifest["story"] == "6-004", "story mismatch")
        self.require(manifest["task"] == "M5.04.r000", "task mismatch")
        self.require(manifest["evidence_kind"] == "K", "evidence_kind mismatch")
        self.require(manifest["runtime_executed"] is False, "runtime_executed must be false")
        self.require(manifest["rust_qualified"] is False, "rust_qualified must be false")
        self.require(manifest["revisions"] == self.reference["revisions"], "revision fields differ from reference")
        self.require(manifest["inputs"] == self.reference["inputs"], "inputs differ from reference metadata")
        input_ids = self.unique_records(manifest["inputs"], "inputs")
        self.require(input_ids == sorted(input_ids), "inputs are not sorted by ID")
        for item in manifest["inputs"]:
            self.require(set(item) == {"id", "path", "sha256", "git_blob"}, "input metadata has incorrect keys: " + item["id"])
            self.require(item["git_blob"] is None or re.fullmatch(r"[0-9a-f]{40}", item["git_blob"]) is not None, "input git_blob metadata is invalid: " + item["id"])
            self.require(re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is not None, "input SHA-256 metadata is invalid: " + item["id"])
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts differ from expected_counts")
        expected = self.reference["expected_counts"]
        for section in ("providers", "operations", "fixture_pins", "cases", "exclusions", "handoff_cells", "boundaries"):
            self.require(len(manifest[section]) == expected[section], section + " count mismatch")
        self.require(set(input_ids) == {item["id"] for item in self.reference["inputs"]}, "input IDs differ from reference")

    def test_providers_and_fixture_pins(self):
        providers = self.manifest["providers"]
        provider_ids = self.unique_records(providers, "providers")
        self.require(set(provider_ids) == set(PROVIDER_DATA), "provider IDs differ from contract")
        self.require(provider_ids == sorted(provider_ids), "providers are not sorted by ID")
        input_ids = {item["id"] for item in self.manifest["inputs"]}
        provider_map = {item["id"]: item for item in providers}
        common_dependency = "@ai-sdk/provider@3.0.19"
        for provider_id, expected in PROVIDER_DATA.items():
            provider = provider_map[provider_id]
            self.require(set(provider) == {
                "id", "package", "category", "catalog_model_count", "version", "version_kind", "implementation_identity",
                "dependencies", "install_spec", "conditions", "gaps", "refs",
            }, "provider record has incorrect keys: " + provider_id)
            self.require(provider["package"] == expected["package"], "provider package mismatch: " + provider_id)
            self.require(provider["catalog_model_count"] == expected["catalog_model_count"], "provider model count mismatch: " + provider_id)
            if provider_id == "claude-agent":
                self.require(provider["category"] == "internal", "Claude category mismatch")
                self.require(provider["version"] is None, "Claude version must remain null")
                self.require(provider["version_kind"] == "internal", "Claude version_kind mismatch")
                self.require(provider["implementation_identity"] == {
                    "package": "@opencode/core", "version": "2.3.2", "revision": self.manifest["revisions"]["verified_release"],
                }, "Claude implementation identity mismatch")
                self.require(provider["install_spec"] is None, "Claude install_spec must be null")
                self.require(provider["dependencies"] == [common_dependency, "@anthropic-ai/claude-agent-sdk@0.3.301"], "Claude dependencies mismatch")
            else:
                self.require(provider["category"] == "catalog", "catalog provider category mismatch: " + provider_id)
                self.require(provider["implementation_identity"] is None, "non-Claude implementation identity must be null: " + provider_id)
                self.require(provider["dependencies"] == [common_dependency], "provider dependencies mismatch: " + provider_id)
                if provider_id in FIXTURE_VERSIONS:
                    self.require(provider["version"] is None, "provider runtime version must be null: " + provider_id)
                    self.require(provider["version_kind"] == "runtime-resolved", "provider version_kind mismatch: " + provider_id)
                    self.require(provider["install_spec"] == expected["package"], "provider install_spec mismatch: " + provider_id)
                else:
                    self.require(provider["version"] == "6.24.0", "GitLab version mismatch")
                    self.require(provider["version_kind"] == "lock", "GitLab version_kind mismatch")
                    self.require(provider["install_spec"] is None, "GitLab install_spec must be null")

            expected_conditions = {"runtime-qualification-required"}
            expected_gaps = {"runtime-not-qualified"}
            if provider_id in FIXTURE_VERSIONS:
                expected_conditions.add("catalog-declared")
                expected_gaps.add("baseline-version-unpinned")
                if expected["requirement"].startswith("^4."):
                    expected_gaps.add("fixture-provider-major-conflict")
            if provider_id == "gitlab":
                expected_conditions.add("builtin-hook")
            if provider_id == "claude-agent":
                expected_conditions.update({"implicit-local-location-required", "local-spawner-required"})
            self.require(set(provider["conditions"]) == expected_conditions, "provider conditions mismatch: " + provider_id)
            self.require(set(provider["gaps"]) == expected_gaps, "provider gaps mismatch: " + provider_id)
            self.require(provider["conditions"] == sorted(provider["conditions"]), "provider conditions are not sorted: " + provider_id)
            self.require(provider["gaps"] == sorted(provider["gaps"]), "provider gaps are not sorted: " + provider_id)
            self.require(provider["dependencies"] == sorted(provider["dependencies"]), "provider dependencies are not sorted: " + provider_id)
            self.require(len(provider["conditions"]) == len(set(provider["conditions"])), "duplicate provider conditions: " + provider_id)
            self.require(len(provider["gaps"]) == len(set(provider["gaps"])), "duplicate provider gaps: " + provider_id)
            self.require(isinstance(provider["refs"], list), "provider refs are not a list: " + provider_id)
            for ref in provider["refs"]:
                self.check_ref(ref, input_ids, "provider " + provider_id)
            ref_keys = [(ref.get("role"), ref.get("input_id"), ref.get("pointer")) for ref in provider["refs"]]
            self.require(len(ref_keys) == len(set(ref_keys)), "duplicate provider refs: " + provider_id)
            self.require(ref_keys == sorted(ref_keys), "provider refs are not sorted: " + provider_id)

        fixture_pins = self.manifest["fixture_pins"]
        pin_ids = self.unique_records(fixture_pins, "fixture_pins")
        self.require(set(pin_ids) == set(FIXTURE_VERSIONS), "fixture pin IDs differ from contract")
        self.require(pin_ids == sorted(pin_ids), "fixture pins are not sorted by ID")
        for pin in fixture_pins:
            provider_id = pin["id"]
            expected = PROVIDER_DATA[provider_id]
            self.require(set(pin) == {
                "id", "package", "version", "integrity", "basis", "captured_date", "registry_ref",
                "provider_requirement", "compatibility", "runtime_executed",
            }, "fixture pin has incorrect keys: " + provider_id)
            self.require(pin["package"] == expected["package"], "fixture pin package mismatch: " + provider_id)
            self.require(pin["version"] == expected["pin"], "fixture pin version mismatch: " + provider_id)
            self.require(pin["basis"] == "registry-latest-capture", "fixture pin basis mismatch: " + provider_id)
            self.require(pin["captured_date"] == "2026-12-16", "fixture pin date mismatch: " + provider_id)
            self.require(pin["runtime_executed"] is False, "fixture pin runtime_executed must be false: " + provider_id)
            self.require(isinstance(pin["integrity"], str) and pin["integrity"].startswith("sha512-"), "fixture integrity format mismatch: " + provider_id)
            try:
                decoded_integrity = base64.b64decode(pin["integrity"][7:], validate=True)
            except (ValueError, TypeError):
                self.fail("fixture integrity is not base64 SHA-512: " + provider_id)
            self.require(len(decoded_integrity) == 64, "fixture integrity length mismatch: " + provider_id)
            registry_ref = pin["registry_ref"]
            self.check_ref(registry_ref, input_ids, "fixture registry " + provider_id)
            self.require(registry_ref["input_id"] == "registry:" + provider_id, "fixture registry input mismatch: " + provider_id)
            self.require(registry_ref["pointer"] == "/versions/" + expected["pin"], "fixture registry pointer mismatch: " + provider_id)
            expected_field = "peerDependencies" if provider_id == "merge-gateway" else "dependencies"
            self.require(pin["provider_requirement"] == {"field": expected_field, "range": expected["requirement"]}, "provider requirement mismatch: " + provider_id)
            expected_compatibility = "metadata-major-conflict" if expected["requirement"].startswith("^4.") else "runtime-unqualified"
            self.require(pin["compatibility"] == expected_compatibility, "fixture compatibility mismatch: " + provider_id)

    def test_operations_and_handoff_assignments(self):
        providers = {item["id"]: item for item in self.manifest["providers"]}
        operations = self.manifest["operations"]
        operation_ids = self.unique_records(operations, "operations")
        self.require(operation_ids == sorted(operation_ids), "operations are not sorted by ID")
        operation_keys = {"id", "sdk_id", "operation", "source_case_ids", "handoff_cell_ids", "evidence_scope", "conditions", "gaps", "runtime_executed", "rust_qualified", "version_ref"}
        assignments = {}
        for item in operations:
            self.require(set(item) == operation_keys, "operation has incorrect keys: " + item["id"])
            provider_id = item["sdk_id"]
            operation = item["operation"]
            self.require(provider_id in providers, "operation provider is unresolved: " + item["id"])
            self.require(operation in OPERATIONS, "operation name is invalid: " + item["id"])
            self.require(item["id"] == "M5.04.r." + provider_id + "." + operation, "operation ID mismatch: " + item["id"])
            assignments.setdefault(provider_id, []).append(operation)
            provider = providers[provider_id]
            self.require(item["conditions"] == provider["conditions"], "operation conditions mismatch: " + item["id"])
            self.require(item["gaps"] == provider["gaps"], "operation gaps mismatch: " + item["id"])
            self.require(item["runtime_executed"] is False, "operation runtime_executed must be false: " + item["id"])
            self.require(item["rust_qualified"] is False, "operation rust_qualified must be false: " + item["id"])
            expected_version_ref = "fixture_pins/" + provider_id if provider_id in FIXTURE_VERSIONS else "providers/" + provider_id
            self.require(item["version_ref"] == expected_version_ref, "operation version_ref mismatch: " + item["id"])
            expected_scope = "provider-specific-contract" if provider_id == "gitlab" and operation == "models" else "shared-contract"
            self.require(item["evidence_scope"] == expected_scope, "operation evidence_scope mismatch: " + item["id"])
            expected_cases = GITLAB_MODEL_CASES if provider_id == "gitlab" and operation == "models" else (MODEL_CASES if operation == "models" else [])
            self.require(item["source_case_ids"] == expected_cases, "operation source cases mismatch: " + item["id"])
            expected_handoffs = sorted("protocol:ai-sdk#" + facet for facet in OP_HANDOFF_FACETS[operation])
            self.require(item["handoff_cell_ids"] == expected_handoffs, "operation handoff cells mismatch: " + item["id"])

        for provider_id, operation_names in assignments.items():
            self.require(sorted(operation_names) == sorted(OPERATIONS), "operation matrix incomplete: " + provider_id)

        handoff_cells = self.manifest["handoff_cells"]
        handoff_ids = self.unique_records(handoff_cells, "handoff_cells")
        expected_ids = sorted(self.reference["record_hashes"]["handoff_cells"])
        self.require(handoff_ids == expected_ids, "handoff cell IDs differ from reference")
        for cell in handoff_cells:
            self.require(set(cell) == {"id", "ref"}, "handoff cell has incorrect keys: " + cell["id"])
            self.require(cell["id"].startswith("protocol:ai-sdk#"), "handoff cell is outside ai-sdk: " + cell["id"])
            self.check_ref(cell["ref"], {item["id"] for item in self.manifest["inputs"]}, "handoff cell " + cell["id"])
        assigned_handoffs = {cell_id for item in operations for cell_id in item["handoff_cell_ids"]}
        self.require(assigned_handoffs == set(expected_ids), "operation handoff assignments are incomplete")

    def test_cases_exclusions_boundaries_and_hashes(self):
        input_ids = {item["id"] for item in self.manifest["inputs"]}
        cases = self.manifest["cases"]
        case_ids = self.unique_records(cases, "cases")
        self.require(case_ids == sorted(case_ids), "cases are not sorted by ID")
        case_hash_ids = set(self.reference["record_hashes"]["cases"])
        self.require(set(case_ids) == case_hash_ids, "case IDs differ from reference hashes")
        original_ids = {"aisdk-original8:" + str(index) for index in range(69)}
        self.require({case_id for case_id in case_ids if case_id.startswith("aisdk-original8:")} == original_ids, "original8 case IDs differ from contract")
        self.require(len(case_ids) - len(original_ids) == 17, "shared scenario count mismatch")
        for case in cases:
            self.require(set(case) == {"id", "title", "revision", "ref", "scope"}, "case has incorrect keys: " + case["id"])
            self.check_ref(case["ref"], input_ids, "case " + case["id"])
            if case["id"] in original_ids:
                self.require(isinstance(case["title"], str), "original8 title is not a string: " + case["id"])
                expected_scope = "native-exclusion" if case["title"].startswith("AISDKNative >") else "shared-adapter"
                self.require(case["scope"] == expected_scope, "original8 case scope mismatch: " + case["id"])
                self.require(case["revision"] == self.manifest["revisions"]["current_characterization"], "original8 revision mismatch: " + case["id"])
            else:
                self.require(case["scope"] in {"shared-loader", "gitlab-hook"}, "shared scenario scope mismatch: " + case["id"])

        exclusions = self.manifest["exclusions"]
        exclusion_ids = self.unique_records(exclusions, "exclusions")
        self.require(set(exclusion_ids) == EXCLUSION_IDS, "exclusion IDs differ from contract")
        self.require(exclusion_ids == sorted(exclusion_ids), "exclusions are not sorted by ID")
        for exclusion in exclusions:
            self.require(exclusion.get("owner") == "M5.03", "exclusion owner mismatch: " + exclusion["id"])

        boundaries = self.manifest["boundaries"]
        boundary_ids = self.unique_records(boundaries, "boundaries")
        self.require(boundary_ids == ["custom"], "custom boundary set mismatch")
        boundary = boundaries[0]
        for key, value in {
            "official_unversioned": "@ai-v6", "explicit_spec": "preserve", "factory": "create*",
            "language": "hook-or-sdk.languageModel",
        }.items():
            self.require(boundary.get(key) == value, "custom boundary mismatch: " + key)

        for section in ("providers", "operations", "fixture_pins", "cases", "exclusions", "handoff_cells", "boundaries"):
            records = self.manifest[section]
            ids = self.unique_records(records, section)
            self.require(set(ids) == set(self.reference["record_hashes"][section]), section + " hash IDs mismatch")
            for record in records:
                try:
                    digest = record_hash(record)
                except (TypeError, ValueError):
                    self.fail(section + " record cannot be canonicalized: " + record["id"])
                self.require(digest == self.reference["record_hashes"][section][record["id"]], section + " record hash mismatch: " + record["id"])


if __name__ == "__main__":
    unittest.main()
