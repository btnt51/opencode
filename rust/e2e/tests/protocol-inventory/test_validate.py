"""Contract tests against the independently prepared public oracle/publication."""

import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from validate import validate_inventory

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path("/home/btnt51/ai/opencode/specs/evidence/rust-m0r3-protocol-inventory")
PUBLICATION = Path(os.environ.get("PROTOCOL_INVENTORY_PUBLICATION", DEFAULT_ROOT / "publication1.json"))
ORACLE = Path(os.environ.get("PROTOCOL_INVENTORY_ORACLE", DEFAULT_ROOT / "public-oracle1.json"))


def public_pair():
    if not PUBLICATION.is_file() or not ORACLE.is_file():
        raise unittest.SkipTest("approved public publication/oracle inputs are not available")
    return json.loads(PUBLICATION.read_text(encoding="utf-8")), json.loads(ORACLE.read_text(encoding="utf-8"))


class MalformedCardinalityTests(unittest.TestCase):
    def test_malformed_nested_identifier_preserves_actual_array_count(self):
        result = validate_inventory({"protocols": [{"id": []}]}, {})
        self.assertEqual(result["verdict"], "FAIL")
        self.assertEqual(result["counts"]["protocols"], 1)


class InventoryContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document, cls.oracle = public_pair()

    def rejected(self, mutate, code=None):
        candidate = copy.deepcopy(self.document)
        mutate(candidate)
        result = validate_inventory(candidate, self.oracle)
        self.assertEqual(result.get("verdict"), "FAIL")
        if code:
            self.assertIn(code, {item.get("code") for item in result.get("errors", [])})
        return result

    def test_frozen_publication_passes_and_counts_are_contractual(self):
        result = validate_inventory(self.document, self.oracle)
        self.assertEqual(result["verdict"], "PASS", result["errors"])
        self.assertEqual(result["counts"], {
            "protocols": 20, "native": 19, "delegated_bridges": 1,
            "required_wrapper_bindings": 2, "required_variants": 3,
            "provider_bindings": 43, "media_handoffs": 23, "source_facet_cells": 220,
        })

    def test_missing_protocol_fails(self):
        self.rejected(lambda d: d["protocols"].pop(), "oracle_mismatch")

    def test_missing_bridge_fails(self):
        self.rejected(lambda d: d["protocols"].__setitem__(slice(None), [p for p in d["protocols"] if p["kind"] != "delegated-bridge"]), "bridge_count")

    def test_duplicate_protocol_id_fails(self):
        self.rejected(lambda d: d["protocols"].append(copy.deepcopy(d["protocols"][0])), "duplicate_id")

    def test_wrong_alias_target_fails(self):
        def change(d):
            d["route_aliases"][0]["protocol_id"] = "protocol:openai-responses"
        self.rejected(change, "oracle_mismatch")

    def test_variant_cannot_be_promoted_to_protocol(self):
        def change(d):
            d["protocols"].append({"id": "variant:gemini:google-vertex-body", "wire_id": "x", "kind": "native", "public_exposures": [], "source_refs": []})
        self.rejected(change, "oracle_mismatch")

    def test_media_binding_cannot_be_treated_as_llm(self):
        def change(d):
            row = next(x for x in d["provider_bindings"] if x["disposition"] == "media-only")
            row["disposition"] = "llm"
        self.rejected(change, "oracle_mismatch")

    def test_missing_provider_fails(self):
        self.rejected(lambda d: d["provider_bindings"].pop(), "oracle_mismatch")

    def test_missing_facet_fails(self):
        self.rejected(lambda d: d["capability_matrix"].pop(), "oracle_mismatch")

    def test_conditional_requires_conditions(self):
        def change(d):
            row = next(x for x in d["capability_matrix"] if x["status"] == "conditional")
            row["conditions"] = []
        self.rejected(change, "conditional_without_conditions")

    def test_unsupported_requires_reason_and_evidence(self):
        def change(d):
            row = d["capability_matrix"][0]
            row["status"] = "explicitly-unsupported"
            row["reason"] = None
            row["source_refs"] = []
        self.rejected(change, "unsupported_without_justification")

    def test_unresolved_requires_matching_question_owner(self):
        def change(d):
            row = d["capability_matrix"][0]
            row["status"] = "unresolved"
            row["question_id"] = "question:missing"
        self.rejected(change, "unresolved_question_mismatch")

    def test_dangling_inheritance_fails(self):
        def change(d):
            row = next(x for x in d["capability_matrix"] if x["derivation"] == "inherited")
            row["inherits_from"] = "protocol:missing#text.request"
        self.rejected(change, "dangling_inheritance")

    def test_cyclic_inheritance_fails(self):
        def change(d):
            rows = [x for x in d["capability_matrix"] if x["derivation"] == "inherited"]
            self.assertGreaterEqual(len(rows), 1)
            first = rows[0]
            first["inherits_from"] = f"{first['protocol_id']}#{first['facet']}"
        self.rejected(change, "cyclic_inheritance")

    def test_publication_baseline_and_hash_evidence_must_match_oracle(self):
        def change(d):
            d["baseline"] = "different"
        self.rejected(change, "identity")

    def test_k_evidence_cannot_be_promoted(self):
        def change(d):
            d["evidence"][0]["classification"] = "N"
        self.rejected(change, "evidence_mismatch")

    def test_duplicate_evidence_promoted_to_n_before_original_fails(self):
        def change(d):
            duplicate = copy.deepcopy(d["evidence"][0])
            duplicate["classification"] = "N"
            d["evidence"].insert(0, duplicate)
        self.rejected(change, "duplicate_evidence_id")

    def test_duplicate_evidence_bad_hash_after_original_fails(self):
        def change(d):
            duplicate = copy.deepcopy(d["evidence"][0])
            duplicate["authority_sha256"] = "0" * 64
            d["evidence"].append(duplicate)
        self.rejected(change, "duplicate_evidence_id")

    def test_duplicate_evidence_bad_hash_before_original_fails(self):
        def change(d):
            duplicate = copy.deepcopy(d["evidence"][0])
            duplicate["authority_sha256"] = "0" * 64
            d["evidence"].insert(0, duplicate)
        self.rejected(change, "duplicate_evidence_id")

    def test_duplicate_evidence_promoted_to_n_after_original_fails(self):
        def change(d):
            duplicate = copy.deepcopy(d["evidence"][0])
            duplicate["classification"] = "N"
            d["evidence"].append(duplicate)
        self.rejected(change, "duplicate_evidence_id")

    def test_identical_duplicate_evidence_fails(self):
        def change(d):
            d["evidence"].append(copy.deepcopy(d["evidence"][0]))
        self.rejected(change, "duplicate_evidence_id")

    def test_empty_evidence_id_fails(self):
        def change(d):
            d["evidence"][0]["id"] = ""
        self.rejected(change, "invalid_evidence_id")

    def test_wire_or_acceptance_promotion_fails(self):
        def change(d):
            d["wire_runtime_qualified"] = True
        self.rejected(change, "publication_flag")

    def test_malformed_values_return_structured_failure(self):
        for document, oracle in ((None, self.oracle), ({}, None), ([], [])):
            result = validate_inventory(document, oracle)
            self.assertEqual(result["verdict"], "FAIL")
            self.assertIsInstance(result["errors"], list)
            self.assertEqual(result["new_Original_runs"], 0)

    def test_real_cli_passes_frozen_inputs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "validate.py"), "--input", str(PUBLICATION), "--oracle", str(ORACLE)],
            cwd="/home/btnt51/ai/opencode/rust/e2e", text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        parsed = json.loads(result.stdout)
        self.assertEqual(parsed["verdict"], "PASS")
        self.assertTrue(result.stdout.endswith("\n"))
        self.assertEqual(result.stderr, "")

    def test_real_cli_bad_json_is_sanitized_exit_two(self):
        # CLI error contract is exercised with malformed JSON in an isolated temporary file.
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / "bad.json"
            bad.write_text("{", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(HERE / "validate.py"), "--input", str(bad), "--oracle", str(ORACLE)],
                cwd="/home/btnt51/ai/opencode/rust/e2e", text=True, capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 2)
        parsed = json.loads(result.stdout)
        self.assertEqual(parsed["verdict"], "FAIL")
        self.assertEqual(parsed["counts"]["protocols"], 0)
        self.assertNotIn("Traceback", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
