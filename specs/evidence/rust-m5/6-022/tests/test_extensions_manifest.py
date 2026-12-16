"""Public-contract checks for the 6-022 extension manifest publication."""

import copy
import gzip
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path


REFERENCE_SHA256 = "d5d45641c34a8fcff428c71b162385749fde88d0e316e893455f6027fa8f88d3"
TASK = "M5.20.r000"
TOP_KEYS = {
    "schema_version", "task", "baseline", "inputs", "sources", "operations", "bindings",
    "cases", "groups", "gaps", "exclusions", "counts",
}
COLLECTIONS = ("operations", "bindings", "cases", "groups", "gaps", "exclusions", "sources")
KINDS = {"normal", "error", "policy", "registration", "instructions", "event", "scope", "declaration"}
HTTP = {
    "http.reference.list": ("GET", "/api/reference"),
    "http.websearch.providers": ("GET", "/api/websearch/provider"),
    "http.websearch.query": ("POST", "/api/websearch"),
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def record_hash(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


class ExtensionsManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.reference_bytes = (cls.root / "reference.json").read_bytes()
        if hashlib.sha256(cls.reference_bytes).hexdigest() != REFERENCE_SHA256:
            raise AssertionError("public reference.json SHA-256 mismatch")
        cls.reference = json.loads(cls.reference_bytes.decode("utf-8"), object_pairs_hook=unique_object)
        cls.published_bytes = (cls.root / "manifest.json.gz").read_bytes()
        cls.published = cls.decode_manifest(cls.published_bytes)

    @classmethod
    def decode_manifest(cls, data):
        if len(data) < 18 or data[:3] != b"\x1f\x8b\x08":
            raise AssertionError("manifest is not a gzip stream")
        if data[3] & 0x08 or data[3] & 0xE0:
            raise AssertionError("gzip filename or reserved flags are invalid")
        if data[4:8] != b"\0\0\0\0" or data[8] != 2:
            raise AssertionError("gzip metadata mismatch")
        try:
            payload = gzip.decompress(data)
        except (OSError, EOFError, zlib.error):
            raise AssertionError("manifest gzip stream is invalid") from None
        if not payload.endswith(b"\n") or payload.endswith(b"\n\n"):
            raise AssertionError("manifest must end with exactly one LF")
        try:
            value = json.loads(payload[:-1].decode("utf-8"), object_pairs_hook=unique_object)
            encoded = canonical(value)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
            raise AssertionError("manifest is not canonical UTF-8 JSON") from None
        if encoded != payload[:-1]:
            raise AssertionError("manifest JSON is not canonical")
        return value

    def require(self, condition, message):
        if not condition:
            raise AssertionError(message)

    def require_ref(self, ref):
        self.require(isinstance(ref, dict) and set(ref) == {"input_id", "pointer", "sha256"}, "input reference shape mismatch")
        pointer = ref["pointer"]
        self.require(isinstance(pointer, str) and (pointer == "" or pointer.startswith("/")), "reference is not an RFC6901 pointer")
        self.require(re.search(r"~(?![01])", pointer) is None, "reference has invalid RFC6901 escaping")
        address = ref["input_id"] + "#" + pointer
        self.require(address in self.reference["field_hashes"], "reference address is unresolved")
        self.require(ref["sha256"] == self.reference["field_hashes"][address], "reference field hash mismatch")

    def collect_input_refs(self, value):
        if isinstance(value, dict):
            if set(value) == {"input_id", "pointer", "sha256"}:
                self.require_ref(value)
                return {value["input_id"] + "#" + value["pointer"]: value["sha256"]}
            merged = {}
            for child in value.values():
                merged.update(self.collect_input_refs(child))
            return merged
        if isinstance(value, list):
            merged = {}
            for child in value:
                merged.update(self.collect_input_refs(child))
            return merged
        return {}

    def check_sorted_records(self, manifest, collection):
        rows = manifest[collection]
        ids = [row.get("id") for row in rows]
        self.require(all(isinstance(value, str) and value for value in ids), collection + " has invalid IDs")
        self.require(ids == sorted(ids), collection + " is not sorted by ID")
        self.require(len(ids) == len(set(ids)), collection + " has duplicate IDs")
        return {row["id"]: row for row in rows}

    def validate_manifest(self, manifest):
        self.require(set(manifest) == TOP_KEYS, "top-level keys mismatch")
        self.require(manifest["schema_version"] == 1, "schema_version mismatch")
        self.require(manifest["task"] == TASK, "task differs from the public contract")
        self.require(self.reference["task"] == TASK, "reference task differs from the public contract")
        self.require(manifest["baseline"] == {
            "version": "2.3.2", "revision": "0cb1d0f04eade50562487292f53f5146cb07734d",
        }, "baseline mismatch")
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts differ from reference")
        self.require(manifest["counts"] == {
            "inputs": 24, "sources": 59, "operations": 23, "bindings": 37,
            "cases": 316, "groups": 46, "gaps": 208, "exclusions": 2,
        }, "count values differ from contract")
        self.require(manifest["inputs"] == self.reference["inputs"], "input list differs from reference")
        self.require(manifest["sources"] == self.reference["sources"], "source list differs from reference")
        self.require(all(item["id"] == item["path"] for item in manifest["inputs"]), "input ID differs from path")
        for collection in COLLECTIONS:
            self.check_sorted_records(manifest, collection)

        records = {name: {row["id"]: row for row in manifest[name]} for name in COLLECTIONS}
        for collection in COLLECTIONS:
            expected_hashes = self.reference["record_hashes"][collection]
            self.require(set(records[collection]) == set(expected_hashes), collection + " IDs differ from reference")
            for record_id, row in records[collection].items():
                self.require(record_hash(row) == expected_hashes[record_id], collection + " record hash mismatch")

        operation_ids = set(self.reference["operation_bindings"])
        self.require(set(records["operations"]) == operation_ids, "operation IDs differ from reference")
        expected_case_links = self.reference["case_links"]
        self.require(set(records["cases"]) == set(expected_case_links), "case IDs differ from reference")
        for operation_id, operation in records["operations"].items():
            self.require(set(operation) >= {"id", "surface", "binding_ids", "case_ids"}, "operation shape mismatch")
            self.require(operation["binding_ids"] == self.reference["operation_bindings"][operation_id], "operation binding link mismatch")
            expected_cases = sorted(case_id for case_id, links in expected_case_links.items() if operation_id in links[0])
            self.require(operation["case_ids"] == expected_cases, "operation case link mismatch")
            self.require(operation["surface"] == operation_id.split(".", 1)[0], "operation surface mismatch")
        self.require("plugin.reference.list" in operation_ids and "editor.reference.list" in operation_ids
                     and "http.reference.list" in operation_ids, "reference.list surfaces are not distinct")

        expected_binding_owner = {
            binding_id: operation_id
            for operation_id, binding_ids in self.reference["operation_bindings"].items()
            for binding_id in binding_ids
        }
        self.require(set(records["bindings"]) == set(expected_binding_owner), "binding IDs differ from reference")
        for binding_id, binding in records["bindings"].items():
            self.require(set(binding) >= {"id", "operation_id", "mode", "refs"}, "binding shape mismatch")
            self.require(binding["operation_id"] == expected_binding_owner[binding_id], "binding owner mismatch")
            if binding_id.startswith("callback-editor:effect.") or binding_id.startswith("context:effect."):
                mode = "effect"
            elif binding_id.startswith("callback-editor:promise.") or binding_id.startswith("context:promise."):
                mode = "promise"
            elif binding_id.startswith("http."):
                mode = "http"
            elif binding_id.startswith("model."):
                mode = "model"
            else:
                mode = "codemode"
            self.require(binding["mode"] == mode, "binding mode mismatch")
            self.check_reference_arrays(binding)
            if binding_id in HTTP:
                method, path = HTTP[binding_id]
                self.require(binding.get("identifier") == binding_id.removeprefix("http."), "HTTP identifier mismatch")
                self.require(binding.get("method") == method and binding.get("path") == path, "HTTP route mismatch")

        for case_id, case in records["cases"].items():
            self.require(set(case) >= {"id", "operation_ids", "group_kinds", "kind", "variant", "refs",
                                       "source_refs", "test_refs", "n_refs", "historical_refs"}, "case shape mismatch")
            operation_ids_for_case, group_kinds = expected_case_links[case_id]
            self.require(case["operation_ids"] == operation_ids_for_case, "case operation link mismatch")
            self.require(case["group_kinds"] == group_kinds, "case group link mismatch")
            self.require(case["kind"] in KINDS, "unknown case category")
            self.require(case["variant"] is None or isinstance(case["variant"], (str, int, float, bool, list, dict)),
                         "case variant shape mismatch")
            self.check_reference_arrays(case)
            self.check_ranges(case["source_refs"], records["sources"])
            self.check_ranges(case["test_refs"], records["sources"])

        groups = records["groups"]
        expected_group_ids = {
            "M5.20.r." + operation_id + "." + kind
            for operation_id in operation_ids for kind in ("success", "failure-policy")
        }
        self.require(set(groups) == expected_group_ids, "group/task IDs differ from operations")
        for group_id, group in groups.items():
            self.require(set(group) >= {"id", "operation_id", "kind", "case_ids", "gap_ids"}, "group shape mismatch")
            operation_id, kind = group["operation_id"], group["kind"]
            self.require(group_id == "M5.20.r." + operation_id + "." + kind, "group ID mismatch")
            self.require(kind in {"success", "failure-policy"}, "group kind mismatch")
            case_ids = sorted(case_id for case_id, case in records["cases"].items()
                              if operation_id in case["operation_ids"] and kind in case["group_kinds"])
            self.require(group["case_ids"] == case_ids, "group case link mismatch")
            gap_ids = sorted(gap_id for gap_id, gap in records["gaps"].items() if gap["case_id"] in case_ids)
            self.require(group["gap_ids"] == gap_ids, "group gap link mismatch")

        self.require(set(records["exclusions"]) == {"codemode-library-api", "core-check"}, "exclusion IDs mismatch")
        for gap_id, gap in records["gaps"].items():
            self.require(set(gap) >= {"id", "case_id", "reason"}, "gap shape mismatch")
            self.require(gap_id == gap["case_id"] + "#" + gap["reason"], "gap ID mismatch")
            self.require(gap["case_id"] in records["cases"], "gap points to unknown case")
        self.require(sum(gap["reason"] == "missing-current-runtime" for gap in records["gaps"].values()) == 190,
                     "missing-current-runtime gap count mismatch")
        self.require(sum(gap["reason"] == "scope-incompatible" for gap in records["gaps"].values()) == 18,
                     "scope-incompatible gap count mismatch")

        expected_diagnostics = {case_id for case_id in records["cases"] if case_id.startswith("diagnostic.")}
        self.require(len(expected_diagnostics) == 11, "diagnostic declaration count mismatch")
        self.require(all(records["cases"][case_id]["kind"] == "declaration" for case_id in expected_diagnostics),
                     "diagnostic case category mismatch")
        required_cases = {"callback.effect", "callback.promise", "stock.exa", "stock.firecrawl", "stock.parallel",
                          "stock.tavily", "stock.tinyfish", "plugin.reference.updated", "plugin.websearch.updated",
                          "guidance.observed", "codemode.path", "codemode.job"}
        self.require(required_cases <= set(records["cases"]), "required public cases are missing")
        all_refs = self.collect_input_refs(manifest)
        self.require(all_refs == self.reference["field_hashes"], "field references differ from reference field_hashes")

    def check_reference_arrays(self, owner):
        for field in ("refs", "n_refs", "historical_refs"):
            refs = owner.get(field, [])
            keys = [(ref.get("input_id"), ref.get("pointer")) for ref in refs]
            self.require(keys == sorted(keys), field + " are not sorted")
            self.require(len(keys) == len(set(keys)), field + " contain duplicate addresses")
            for ref in refs:
                self.require_ref(ref)

    def check_ranges(self, refs, sources):
        source_by_id = {source["id"]: source for source in sources.values()}
        previous = None
        for ref in refs:
            self.require(set(ref) == {"source_id", "line_start", "line_end"}, "source/test reference shape mismatch")
            source = source_by_id.get(ref["source_id"])
            self.require(source is not None, "source reference ID is unknown")
            self.require(isinstance(ref["line_start"], int) and isinstance(ref["line_end"], int)
                         and 1 <= ref["line_start"] <= ref["line_end"] <= source["line_count"], "source/test line range invalid")
            key = (ref["source_id"], ref["line_start"], ref["line_end"])
            self.require(previous is None or previous <= key, "source/test references are not sorted")
            previous = key

    def test_published_manifest_and_two_cli_outputs_are_identical(self):
        self.validate_manifest(self.published)
        with tempfile.TemporaryDirectory(prefix="extensions-manifest-") as temp:
            outputs = [Path(temp) / "run-a" / "manifest.json.gz", Path(temp) / "run-b" / "manifest.json.gz"]
            for output in outputs:
                output.parent.mkdir()
                result = subprocess.run(["python3", "generate.py", "--output", str(output)], cwd=self.root,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, check=False)
                self.assertEqual(result.returncode, 0, "public generator CLI did not exit successfully")
                generated = output.read_bytes()
                self.assertEqual(generated, self.published_bytes, "generated publication differs from manifest")
                self.validate_manifest(self.decode_manifest(generated))
            self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes(), "generator outputs are not deterministic")

    def test_public_contract_rejects_mutated_copies(self):
        self.validate_manifest(self.published)
        mutations = []

        for collection in ("operations", "bindings", "cases", "groups", "gaps"):
            candidate = copy.deepcopy(self.published)
            candidate[collection].pop()
            mutations.append(candidate)

            candidate = copy.deepcopy(self.published)
            extra = copy.deepcopy(candidate[collection][0])
            extra["id"] += ".extra"
            candidate[collection].append(extra)
            candidate[collection].sort(key=lambda row: row["id"])
            mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        case_id = candidate["cases"][0]["id"]
        candidate["cases"] = [case for case in candidate["cases"] if case["id"] != case_id]
        for operation in candidate["operations"]:
            operation["case_ids"] = [value for value in operation["case_ids"] if value != case_id]
        for group in candidate["groups"]:
            group["case_ids"] = [value for value in group["case_ids"] if value != case_id]
        removed_gap_ids = {gap["id"] for gap in candidate["gaps"] if gap["case_id"] == case_id}
        candidate["gaps"] = [gap for gap in candidate["gaps"] if gap["case_id"] != case_id]
        for group in candidate["groups"]:
            group["gap_ids"] = [gap_id for gap_id in group["gap_ids"] if gap_id not in removed_gap_ids]
        candidate["counts"]["cases"] = len(candidate["cases"])
        candidate["counts"]["gaps"] = len(candidate["gaps"])
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        removed_gap = candidate["gaps"].pop()
        for group in candidate["groups"]:
            group["gap_ids"] = [gap_id for gap_id in group["gap_ids"] if gap_id != removed_gap["id"]]
        candidate["counts"]["gaps"] = len(candidate["gaps"])
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["operations"][0]["case_ids"].append("wrong.case")
        candidate["operations"][0]["case_ids"].sort()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        binding_with_ref = next(binding for binding in candidate["bindings"] if binding["refs"])
        binding_with_ref["refs"][0]["sha256"] = "0" * 64
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["schema_version"] = 2
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["baseline"]["version"] = "2.3.3"
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["task"] = "M5.20.r999"
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["cases"][0]["kind"] = "unknown-category"
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["cases"][0]["group_kinds"] = []
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["gaps"].pop()
        mutations.append(candidate)

        for index, candidate in enumerate(mutations):
            with self.subTest(mutation=index):
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    self.validate_manifest(candidate)


if __name__ == "__main__":
    unittest.main()
