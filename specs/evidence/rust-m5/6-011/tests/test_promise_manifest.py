"""Public-contract checks for the 6-011 promise manifest generator."""

import copy
import gzip
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path


REFERENCE_SHA256 = "8ffadaefcca1fc5818d1a1242ef3c768d00778a462ad2d9200e1cd81f88f6c79"
TOP_KEYS = {
    "schema_version", "task", "baseline", "historical", "inputs", "callables", "helpers",
    "mechanisms", "controls", "scenarios", "tasks", "counts",
}
REF_KEYS = {"input_id", "pointer", "sha256"}
CASE_KEYS = {"id", "kind", "ref"}
CALLABLE_KEYS = {"id", "domain", "method", "refs", "applicability", "ordering_status", "error_status", "cases"}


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


class PromiseManifestTests(unittest.TestCase):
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
        if len(data) < 18 or data[:2] != b"\x1f\x8b" or data[2] != 8:
            raise AssertionError("manifest is not a gzip stream")
        if data[3] & 0x08 or data[3] & 0xE0:
            raise AssertionError("gzip filename or reserved flags are invalid")
        if data[4:8] != b"\x00\x00\x00\x00" or data[8] != 2:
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
        self.require(isinstance(ref, dict) and set(ref) == REF_KEYS, "reference shape mismatch")
        key = ref["input_id"] + "#" + ref["pointer"]
        self.require(key in self.reference["field_hashes"], "reference address is unresolved")
        self.require(ref["sha256"] == self.reference["field_hashes"][key], "reference field hash mismatch")

    def require_refs_recursive(self, value):
        if isinstance(value, dict):
            if "input_id" in value or "pointer" in value:
                self.require_ref(value)
                return
            for child in value.values():
                self.require_refs_recursive(child)
        elif isinstance(value, list):
            if value and all(isinstance(item, dict) and set(item) == REF_KEYS for item in value):
                pairs = [(item["input_id"], item["pointer"]) for item in value]
                self.require(pairs == sorted(pairs), "reference array is not sorted")
            for child in value:
                self.require_refs_recursive(child)

    def collect_refs(self, value):
        if isinstance(value, dict):
            if "input_id" in value or "pointer" in value:
                return [value["input_id"] + "#" + value["pointer"]]
            return [address for child in value.values() for address in self.collect_refs(child)]
        if isinstance(value, list):
            return [address for child in value for address in self.collect_refs(child)]
        return []

    def require_unique_owner_refs(self, owner):
        addresses = self.collect_refs(owner)
        self.require(len(addresses) == len(set(addresses)), "duplicate field reference within owner")

    def require_cases(self, owner, expected_kind=None):
        cases = owner["cases"]
        ids = [case.get("id") for case in cases]
        self.require(ids == sorted(ids), "cases are not sorted by ID")
        self.require(len(ids) == len(set(ids)), "duplicate case ID within owner")
        for case in cases:
            self.require(set(case) == CASE_KEYS, "case keys mismatch")
            self.require(case["kind"] in {"normal", "effect", "mechanism", "control", "scenario"}, "unknown case kind")
            if expected_kind is not None:
                self.require(case["kind"] == expected_kind, "nested case kind does not match owner")
            self.require_ref(case["ref"])
            self.require(case["id"] == case["ref"]["input_id"] + "#" + case["ref"]["pointer"], "case ID/address mismatch")

    def require_collection(self, manifest, name):
        records = manifest[name]
        ids = [record.get("id") for record in records]
        self.require(all(isinstance(value, str) and value for value in ids), name + " has invalid IDs")
        self.require(ids == sorted(ids), name + " is not sorted by ID")
        self.require(len(ids) == len(set(ids)), name + " has duplicate IDs")
        expected_hashes = self.reference["record_hashes"][name]
        self.require(set(ids) == set(expected_hashes), name + " IDs differ from reference")
        for record in records:
            self.require(record_hash(record) == expected_hashes[record["id"]], name + " record hash mismatch")

    def validate_manifest(self, manifest):
        self.require(set(manifest) == TOP_KEYS, "top-level keys mismatch")
        for key in ("schema_version", "task", "baseline", "historical", "inputs"):
            self.require(manifest[key] == self.reference[key], "header/input mismatch: " + key)
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts mismatch")
        self.require(manifest["counts"] == {
            "callable_cases": 886, "callables": 164, "context": 104, "controls": 3,
            "editor": 60, "helpers": 1, "mechanisms": 5, "scenarios": 1,
            "shared_cases": 36, "tasks": 328,
        }, "count values differ from contract")
        self.require(all(set(item) == {"id", "path", "sha256"} for item in manifest["inputs"]), "input record shape mismatch")
        self.require(len({item["id"] for item in manifest["inputs"]}) == len(manifest["inputs"]), "duplicate input IDs")
        for name in ("callables", "helpers", "mechanisms", "controls", "scenarios", "tasks"):
            self.require_collection(manifest, name)

        callable_ids = set()
        context_count = 0
        editor_count = 0
        callable_cases = []
        for record in manifest["callables"]:
            self.require(set(record) == CALLABLE_KEYS, "callable record shape mismatch")
            callable_id = record["id"]
            callable_ids.add(callable_id)
            if callable_id.startswith("context:promise."):
                category = "context"
                suffix = callable_id.removeprefix("context:promise.")
                context_count += 1
            elif callable_id.startswith("callback-editor:promise."):
                category = "editor"
                suffix = callable_id.removeprefix("callback-editor:promise.")
                editor_count += 1
            else:
                self.require(False, "callable ID has unsupported namespace")
            path_segments = suffix.split(".")
            first = path_segments[0]
            if category == "editor":
                expected_domain = "editor." + first
            else:
                expected_domain = first
            if len(path_segments) > 1:
                expected_method = ".".join(path_segments[1:])
            else:
                self.require(category == "context" and first == "rpc", "callable path has no method suffix")
                expected_method = "$call"
            self.require(record["domain"] == expected_domain, "callable domain mismatch")
            self.require(record["method"] == expected_method, "callable method mismatch")
            if isinstance(record["applicability"], list):
                self.require(record["applicability"] == sorted(record["applicability"]), "applicability values are not sorted")
            self.require_refs_recursive(record["refs"])
            self.require_cases(record)
            kinds = [case["kind"] for case in record["cases"]]
            if category == "editor" or expected_method.split(".")[-1] in {"transform", "reload", "hook"} or suffix in {"rpc", "rpc.register", "event.subscribe"}:
                self.require("control" in kinds, "required control case is missing")
            if category == "context" and expected_method.split(".")[-1] == "hook":
                self.require("scenario" in kinds, "context hook lacks scenario case")
            self.require_unique_owner_refs(record)
            callable_cases.extend(record["cases"])
        self.require(context_count == 104 and editor_count == 60, "callable category counts mismatch")
        self.require(len(callable_ids) == 164, "callable count mismatch")

        mechanism_ids = {record["id"] for record in manifest["mechanisms"]}
        self.require(mechanism_ids == set(self.reference["record_hashes"]["mechanisms"]), "mechanism key set mismatch")
        for name, kind in (("mechanisms", "mechanism"), ("controls", "control"), ("scenarios", "scenario")):
            for record in manifest[name]:
                self.require(set(record) == {"id", "ref", "cases"}, name + " record shape mismatch")
                self.require_ref(record["ref"])
                self.require_cases(record, kind)
                self.require_unique_owner_refs(record)
        hook_callables = [record for record in manifest["callables"]
                          if record["id"].startswith("context:promise.") and record["method"].split(".")[-1] == "hook"]
        self.require(len(hook_callables) == 5 and all("scenario" in [case["kind"] for case in record["cases"]] for record in hook_callables),
                     "context hook scenario links mismatch")

        helpers = manifest["helpers"]
        self.require(len(helpers) == 1, "helper count mismatch")
        helper = helpers[0]
        self.require(set(helper) == {"id", "alias_refs", "effects_ref", "normal_ref"}, "helper shape mismatch")
        self.require(helper["id"] == "@opencode/plugin:Plugin.define", "helper ID mismatch")
        self.require(len(helper["alias_refs"]) == 3, "helper must contain three alias references")
        aliases = [(ref["input_id"], ref["pointer"]) for ref in helper["alias_refs"]]
        self.require(aliases == sorted(aliases), "helper aliases are not sorted")
        self.require_refs_recursive(helper)
        self.require_unique_owner_refs(helper)

        tasks = manifest["tasks"]
        self.require(all(set(task) == {"id", "callable_id"} for task in tasks), "task record shape mismatch")
        expected_tasks = {
            ("M5.09.r." + record["domain"] + "." + record["method"] + "." + task_suffix, record["id"])
            for record in manifest["callables"] for task_suffix in ("transform-order", "error")
        }
        self.require({(task["id"], task["callable_id"]) for task in tasks} == expected_tasks, "task/method relation mismatch")

        case_counts = {}
        for case in callable_cases:
            case_counts[case["kind"]] = case_counts.get(case["kind"], 0) + 1
        self.require(case_counts == self.reference["callable_case_counts"], "callable case-kind distribution mismatch")
        self.require(sum(case_counts.values()) == 886, "case binding count mismatch")
        shared_cases = [case for name in ("mechanisms", "controls", "scenarios") for record in manifest[name] for case in record["cases"]]
        self.require(len(shared_cases) == 36, "shared nested case count mismatch")
        self.require_refs_recursive(manifest)
        addresses = self.collect_refs(manifest)
        self.require(set(addresses) == set(self.reference["field_hashes"]), "field references differ from reference field_hashes")

    def test_generator_matches_published_manifest_twice(self):
        self.validate_manifest(self.published)
        with tempfile.TemporaryDirectory(prefix="promise-manifest-") as temp:
            env = {
                "PATH": os.environ.get("PATH", ""),
                "HOME": temp,
                "TMPDIR": temp,
                "PYTHONNOUSERSITE": "1",
            }
            outputs = [Path(temp) / "first.json.gz", Path(temp) / "second.json.gz"]
            for output in outputs:
                result = subprocess.run(["python3", "generate.py", "--output", str(output)], cwd=self.root,
                                        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        timeout=180, check=False)
                self.assertEqual(result.returncode, 0, "public generator CLI did not exit successfully")
                self.assertEqual(output.read_bytes(), self.published_bytes, "generated file differs from publication")
                self.validate_manifest(self.decode_manifest(output.read_bytes()))
            self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes(), "generator outputs are not deterministic")

    def test_contract_validator_rejects_public_mutations(self):
        self.validate_manifest(self.published)
        mutations = []

        candidate = copy.deepcopy(self.published)
        candidate["callables"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["callables"][0]["cases"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["helpers"][0]["alias_refs"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["mechanisms"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["callables"][0]["ordering_status"] = "changed"
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["callables"][0]["cases"][0]["ref"]["sha256"] = "0" * 64
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["tasks"].append({"id": "M5.09.r.extra.error", "callable_id": candidate["callables"][0]["id"]})
        candidate["tasks"].sort(key=lambda item: item["id"])
        mutations.append(candidate)

        for index, candidate in enumerate(mutations):
            with self.subTest(mutation=index):
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    self.validate_manifest(candidate)


if __name__ == "__main__":
    unittest.main()
