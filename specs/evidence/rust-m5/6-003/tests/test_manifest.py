"""Public-contract checks for the 6-003 evidence manifest."""

import gzip
import hashlib
import json
import unittest
import zlib
from pathlib import Path


PROTOCOL_SUFFIXES = (
    "ai-sdk", "alibaba-chat", "alibaba-messages", "alibaba-responses", "anthropic-messages",
    "bedrock-converse", "gemini", "groq-chat", "meta-messages", "meta-responses", "minimax-chat",
    "mistral-chat", "moonshot-chat", "open-responses", "openai-chat", "openai-responses",
    "openrouter-chat", "xai-responses", "zai-chat", "zai-messages",
)
FACETS = (
    "text.request", "text.response", "tools.call", "tools.result", "usage", "cache", "reasoning",
    "provider.error", "continuation", "stream.eof", "stream.cancel",
)
GROUP_FACETS = {
    "text": ("text.request", "text.response", "stream.eof"),
    "tools": ("tools.call", "tools.result"),
    "usage-cache": ("usage", "cache"),
    "reasoning-continuation": ("reasoning", "continuation"),
    "errors": ("provider.error", "stream.cancel"),
}
TOP_KEYS = {
    "schema_version", "document_role", "story", "task", "evidence_kind", "runtime_executed",
    "rust_qualified", "revisions", "inputs", "counts", "facets", "protocols", "cells",
    "named_cases", "scope_refs", "groups", "handoffs",
}
CELL_KEYS = {"id", "protocol_id", "facet", "historical", "source_case_ids", "literal_case_refs", "current"}
HISTORICAL_KEYS = {
    "status", "derivation", "conditions", "reason", "inherits_from", "owner", "source_ref",
    "selected_witness", "residual_id",
}
CURRENT_KEYS = {
    "residual_id", "disposition", "required_unknown", "source_case_ids", "shared_case_ids",
    "runtime_transfer_to_historical", "facet_execution_credit_from_navigation",
    "native_http_composition_scope", "limits",
}
LITERAL_REF_KEYS = {"case_id", "path", "sha256", "pointer"}
NAMED_CASE_KEYS = {"id", "title", "revision", "receipt", "boundary", "live_cloud"}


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


class ManifestContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        try:
            cls.reference_bytes = (cls.root / "reference.json").read_bytes()
            cls.gz_bytes = (cls.root / "manifest.json.gz").read_bytes()
        except OSError:
            raise AssertionError("required public input is missing") from None

        cls.reference = cls.decode_json(cls.reference_bytes, "reference JSON")
        if hashlib.sha256(cls.reference_bytes).hexdigest() != "7ff179b2d3900899dc94cd4a48dcdee45d3c6e320e5aba872daa7cd69b03e87b":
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
        if data[4:8] != b"\x00\x00\x00\x00":
            raise AssertionError("gzip mtime is not zero")
        if data[8] != 2:
            raise AssertionError("gzip header does not mark maximum compression")
        try:
            payload = gzip.decompress(data)
        except (OSError, EOFError, zlib.error):
            raise AssertionError("manifest gzip stream is invalid") from None
        if not payload.endswith(b"\n") or payload.endswith(b"\n\n"):
            raise AssertionError("manifest must end with exactly one LF")
        manifest = cls.decode_json(payload[:-1], "manifest document")
        try:
            canonical_payload = canonical(manifest)
        except (TypeError, ValueError):
            raise AssertionError("manifest document cannot be canonicalized") from None
        if canonical_payload != payload[:-1]:
            raise AssertionError("manifest JSON is not canonical")
        return manifest

    def require(self, condition, label):
        if not condition:
            self.fail(label)

    def unique_ids(self, records, key, label):
        values = [item.get(key) for item in records]
        self.require(all(isinstance(value, str) and value for value in values), label + " contains an empty ID")
        self.require(len(values) == len(set(values)), label + " contains duplicate IDs")
        return values

    def test_document_metadata_and_counts(self):
        manifest = self.manifest
        self.require(set(manifest) == TOP_KEYS, "top-level keys differ from contract")
        self.require(manifest["schema_version"] == 1, "schema_version mismatch")
        self.require(manifest["document_role"] == "manifest", "document_role mismatch")
        self.require(manifest["story"] == "6-003", "story mismatch")
        self.require(manifest["task"] == "M5.03.r000", "task mismatch")
        self.require(manifest["evidence_kind"] == "K", "evidence_kind mismatch")
        self.require(manifest["runtime_executed"] is False, "runtime_executed must be false")
        self.require(manifest["rust_qualified"] is False, "rust_qualified must be false")
        self.require(manifest["revisions"] == self.reference["revisions"], "revision fields differ from reference")
        self.require(manifest["inputs"] == self.reference["inputs"], "input list differs from reference")
        self.require(all(set(item) == {"path", "sha256"} for item in manifest["inputs"]), "input item keys differ from contract")
        self.require([item.get("path") for item in manifest["inputs"]] == sorted(item.get("path") for item in manifest["inputs"]), "inputs are not sorted by path")
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts differ from expected_counts")
        self.require(manifest["facets"] == list(FACETS), "facet order differs from contract")

    def test_protocol_and_cell_cartesian_product(self):
        protocols = self.manifest["protocols"]
        protocol_ids = self.unique_ids(protocols, "id", "protocols")
        expected_protocol_ids = {"protocol:" + suffix for suffix in PROTOCOL_SUFFIXES}
        self.require(set(protocol_ids) == expected_protocol_ids, "protocol IDs differ from contract")
        self.require(protocol_ids == sorted(protocol_ids), "protocols are not sorted by ID")
        protocol_map = {item["id"]: item for item in protocols}
        for protocol_id, item in protocol_map.items():
            expected_kind = "delegated" if protocol_id == "protocol:ai-sdk" else "native"
            self.require(set(item) == {"id", "kind"}, "protocol record has incorrect keys: " + protocol_id)
            self.require(item["kind"] == expected_kind, "protocol kind mismatch: " + protocol_id)
        native_protocol_count = sum(item["kind"] == "native" for item in protocols)
        delegated_protocol_count = sum(item["kind"] == "delegated" for item in protocols)
        self.require(native_protocol_count == self.reference["expected_counts"]["native_protocols"], "native protocol count mismatch")
        self.require(delegated_protocol_count == self.reference["expected_counts"]["delegated_protocols"], "delegated protocol count mismatch")

        cells = self.manifest["cells"]
        cell_ids = self.unique_ids(cells, "id", "cells")
        expected_cells = {protocol_id + "#" + facet for protocol_id in expected_protocol_ids for facet in FACETS}
        self.require(set(cell_ids) == expected_cells, "cell IDs are not the complete protocol/facet product")
        self.require(cell_ids == sorted(cell_ids), "cells are not sorted by ID")
        native_cell_count = sum(item["protocol_id"] != "protocol:ai-sdk" for item in cells)
        delegated_cell_count = sum(item["protocol_id"] == "protocol:ai-sdk" for item in cells)
        self.require(native_cell_count == self.reference["expected_counts"]["native_cells"], "native cell count mismatch")
        self.require(delegated_cell_count == self.reference["expected_counts"]["delegated_cells"], "delegated cell count mismatch")
        for cell in cells:
            cell_id = cell["id"]
            self.require(set(cell) == CELL_KEYS, "cell record has incorrect keys: " + cell_id)
            self.require(cell["protocol_id"] + "#" + cell["facet"] == cell_id, "cell ID fields disagree: " + cell_id)
            self.require(protocol_map[cell["protocol_id"]]["kind"] == ("delegated" if cell["protocol_id"] == "protocol:ai-sdk" else "native"), "cell protocol reference is invalid: " + cell_id)

    def test_literal_cases_and_historical_current_boundaries(self):
        manifest = self.manifest
        cell_records = manifest["cells"]
        self.unique_ids(cell_records, "id", "cells")
        cells = {item["id"]: item for item in cell_records}
        bindings = self.reference["literal_case_bindings"]
        literal_ids = set(bindings)
        self.require(len(literal_ids) == 11, "reference literal binding count mismatch")
        expected_bindings = {
            "protocol:openai-chat#text.request": ["TX01"],
            "protocol:openai-chat#text.response": ["TX01"],
            "protocol:openai-chat#tools.call": ["TC01"],
            "protocol:openai-chat#tools.result": ["TC01"],
            "protocol:openai-chat#stream.eof": ["SC01.EOF"],
            "protocol:openai-chat#stream.cancel": ["SC01.CANCEL"],
            "protocol:gemini#usage": ["GEMINI_USAGE_CACHE_REASONING_1"],
            "protocol:gemini#cache": ["GEMINI_USAGE_CACHE_REASONING_1"],
            "protocol:gemini#reasoning": ["GEMINI_USAGE_CACHE_REASONING_1"],
            "protocol:openai-responses#provider.error": ["EC01"],
            "protocol:openai-responses#continuation": ["EC01"],
        }
        self.require(bindings == expected_bindings, "reference literal-case bindings differ from contract")
        input_hashes = {item["path"]: item["sha256"] for item in self.reference["inputs"]}
        named_case_records = manifest["named_cases"]
        self.unique_ids(named_case_records, "id", "named_cases")
        named_case_ids = {item["id"] for item in named_case_records}
        current_case_ids = set()
        selected_count = 0
        residual_count = 0
        current_count = 0
        current_null_count = 0

        for cell_id, cell in cells.items():
            historical = cell["historical"]
            self.require(set(historical) == HISTORICAL_KEYS, "historical record has incorrect keys: " + cell_id)
            if historical["inherits_from"] is not None:
                self.require(historical["inherits_from"] in cells, "unresolved inheritance reference: " + cell_id)

            literal_refs = cell["literal_case_refs"]
            ref_case_ids = [item.get("case_id") for item in literal_refs]
            self.require(cell["source_case_ids"] == [cell_id] + ref_case_ids, "source_case_ids do not match this cell's literal refs: " + cell_id)
            selected_count += historical["selected_witness"] is not None
            residual_count += historical["residual_id"] is not None
            if cell_id in literal_ids:
                current_null_count += 1
                self.require(cell["current"] is None, "literal case cell must have current=null: " + cell_id)
                self.require([item.get("case_id") for item in literal_refs] == bindings[cell_id], "literal refs mismatch: " + cell_id)
                for ref in literal_refs:
                    self.require(set(ref) == LITERAL_REF_KEYS, "literal ref has incorrect keys: " + cell_id)
                    self.require(ref["pointer"] == "/case", "literal ref pointer mismatch: " + cell_id)
                    self.require(ref["path"] in input_hashes, "literal ref path is unresolved: " + cell_id)
                    self.require(ref["sha256"] == input_hashes[ref["path"]], "literal ref hash mismatch: " + cell_id)
                    if ref["case_id"] == "SC01.CANCEL":
                        self.require(ref["path"].endswith("cancel-expectation.json"), "SC01.CANCEL path mismatch")
                        self.require(ref["pointer"] == "/case", "SC01.CANCEL pointer mismatch")
            else:
                self.require(literal_refs == [], "non-selected cell has literal_case_refs: " + cell_id)
                current = cell["current"]
                self.require(isinstance(current, dict), "non-literal cell must have a current residual: " + cell_id)
                current_count += 1
                self.require(set(current) == CURRENT_KEYS, "current record has incorrect keys: " + cell_id)
                self.require(current["required_unknown"] is None or isinstance(current["required_unknown"], list), "required_unknown must be null or a list: " + cell_id)
                self.require(current["runtime_transfer_to_historical"] is False, "runtime transfer is not false: " + cell_id)
                self.require(current["facet_execution_credit_from_navigation"] is False, "navigation cannot credit facet execution: " + cell_id)
                self.require(current["limits"] is not None, "current limits are missing: " + cell_id)
                for case_list_name in ("source_case_ids", "shared_case_ids"):
                    case_list = current[case_list_name]
                    self.require(case_list == sorted(case_list), case_list_name + " are not sorted: " + cell_id)
                    self.require(all(case_id in named_case_ids for case_id in case_list), "unresolved current case reference: " + cell_id)
                    current_case_ids.update(case_list)

        self.require(selected_count == self.reference["expected_counts"]["historical_selected"], "historical selected count mismatch")
        self.require(residual_count == self.reference["expected_counts"]["historical_residual"], "historical residual count mismatch")
        self.require(current_count == self.reference["expected_counts"]["current_dispositions"], "current disposition count mismatch")
        self.require(len(literal_ids) == 11, "literal cell count mismatch")
        self.require(current_null_count == 11, "current-null count mismatch")
        self.require({cell_id for cell_id, cell in cells.items() if cell["current"] is None} == literal_ids, "current-null classification differs from literal cells")
        self.require(current_case_ids == named_case_ids, "named_cases are not exactly the union of current source/shared case IDs")

    def test_named_cases_scope_refs_and_record_hashes(self):
        manifest = self.manifest
        hashes = self.reference["record_hashes"]
        cases = manifest["named_cases"]
        case_ids = self.unique_ids(cases, "id", "named_cases")
        self.require(case_ids == sorted(case_ids), "named_cases are not sorted by ID")
        self.require(set(case_ids) == set(hashes["named_cases"]), "named case IDs differ from reference hashes")
        for case in cases:
            self.require(set(case) == NAMED_CASE_KEYS, "named case has incorrect keys: " + case["id"])

        for section in ("protocols", "cells", "named_cases"):
            records = manifest[section]
            self.unique_ids(records, "id", section)
            id_to_record = {item["id"]: item for item in records}
            expected_hashes = hashes[section]
            self.require(len(id_to_record) == len(records), section + " duplicate IDs before hashing")
            self.require(set(id_to_record) == set(expected_hashes), section + " record hash IDs mismatch")
            for record_id, record in id_to_record.items():
                try:
                    digest = record_hash(record)
                except (TypeError, ValueError):
                    self.fail(section + " record cannot be canonicalized: " + record_id)
                self.require(digest == expected_hashes[record_id], section + " record hash mismatch: " + record_id)

        scope_refs = manifest["scope_refs"]
        self.require(isinstance(scope_refs, dict), "scope_refs must be an object")
        expected_scope_hashes = hashes["scope_refs"]
        self.require(set(scope_refs) == set(expected_scope_hashes), "scope_refs section IDs mismatch")
        for section, record in scope_refs.items():
            self.require(set(record) == {"count", "ref"}, "scope_ref has incorrect keys: " + section)
            self.require(isinstance(record["count"], int) and record["count"] >= 0, "scope_ref count is invalid: " + section)
            try:
                digest = record_hash(record)
            except (TypeError, ValueError):
                self.fail("scope_ref cannot be canonicalized: " + section)
            self.require(digest == expected_scope_hashes[section], "scope_ref record hash mismatch: " + section)

    def test_native_groups_and_delegated_handoff(self):
        manifest = self.manifest
        protocol_records = manifest["protocols"]
        self.unique_ids(protocol_records, "id", "protocols")
        protocols = {item["id"]: item for item in protocol_records}
        native_ids = sorted(protocol_id for protocol_id, item in protocols.items() if item["kind"] == "native")
        cell_records = manifest["cells"]
        self.unique_ids(cell_records, "id", "cells")
        cells = {item["id"]: item for item in cell_records}
        groups = manifest["groups"]
        group_ids = self.unique_ids(groups, "id", "groups")
        self.require(group_ids == sorted(group_ids), "groups are not sorted by ID")
        expected_groups = {}
        for protocol_id in native_ids:
            suffix = protocol_id.removeprefix("protocol:")
            for group_name, facets in GROUP_FACETS.items():
                group_id = "M5.03.r." + suffix + "." + group_name
                expected_cells = sorted(protocol_id + "#" + facet for facet in facets)
                expected_groups[group_id] = (protocol_id, expected_cells)
        self.require(set(group_ids) == set(expected_groups), "group IDs differ from native protocol/facet plan")
        assigned = []
        for group in groups:
            group_id = group["id"]
            self.require(set(group) == {"id", "protocol_id", "cell_ids"}, "group has incorrect keys: " + group_id)
            expected_protocol, expected_cells = expected_groups[group_id]
            self.require(group["protocol_id"] == expected_protocol, "group protocol mismatch: " + group_id)
            self.require(group["cell_ids"] == expected_cells, "group cell assignment mismatch: " + group_id)
            self.require(group["cell_ids"] == sorted(group["cell_ids"]), "group cells are not sorted: " + group_id)
            self.require(all(cells[cell_id]["protocol_id"] == expected_protocol for cell_id in group["cell_ids"]), "group contains a foreign cell: " + group_id)
            assigned.extend(group["cell_ids"])
        expected_native_cells = sorted(cell_id for cell_id, item in cells.items() if protocols[item["protocol_id"]]["kind"] == "native")
        self.require(len(assigned) == len(set(assigned)), "native cell has multiple group assignments")
        self.require(sorted(assigned) == expected_native_cells, "native group assignments are incomplete")

        handoffs = manifest["handoffs"]
        self.require(len(handoffs) == 1, "expected exactly one handoff")
        handoff = handoffs[0]
        self.require(set(handoff) == {"owner", "protocol_id", "cell_ids"}, "handoff has incorrect keys")
        delegated_cells = sorted("protocol:ai-sdk#" + facet for facet in FACETS)
        self.require(handoff["owner"] == "M5.04", "handoff owner mismatch")
        self.require(handoff["protocol_id"] == "protocol:ai-sdk", "handoff protocol mismatch")
        self.require(handoff["cell_ids"] == delegated_cells, "handoff cell assignment mismatch")
        self.require(handoff["cell_ids"] == sorted(handoff["cell_ids"]), "handoff cells are not sorted")


if __name__ == "__main__":
    unittest.main()
