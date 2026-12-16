"""Public-contract checks for the 6-012 Effect manifest generator."""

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


REFERENCE_SHA256 = "5c1076d95fff76833cae5662b9075454b78bd700f5bd756ebf043869a5bdf89d"
EXPECTED_TASK = "M5.10.r000"
TOP_KEYS = {
    "schema_version", "task", "baseline", "historical", "inputs", "callables", "helpers",
    "mechanisms", "controls", "scenarios", "scope_cases", "tasks", "counts",
}
REF_KEYS = {"input_id", "pointer", "sha256"}
CASE_KEYS = {"id", "kind", "ref"}
CALLABLE_KEYS = {"id", "domain", "method", "refs", "applicability", "ordering_status", "error_status", "cases", "lifetime_case_ids", "scope"}
SCOPE_CASE_FIELDS = {
    "SC.TRANSFORM": ("registration-returned", "remove-transform-and-invalidate"),
    "SC.HOOK": ("registration-returned", "remove-hook"),
    "SC.RPC": ("registration-returned", "withdraw-registration"),
    "SC.STREAM": ("stream-consumer-ends", "release-subscription"),
    "SC.EDITOR": ("callback-returns", "enclosing-transform-only"),
    "SC.PLUGIN": ("activation-or-shutdown", "scoped-plugin-cleanup"),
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


class EffectManifestTests(unittest.TestCase):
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

    def validate_task(self, manifest, reference):
        self.require(manifest["task"] == EXPECTED_TASK, "manifest task differs from the public contract")
        self.require(reference["task"] == EXPECTED_TASK, "reference task differs from the public contract")

    def validate_manifest(self, manifest):
        self.require(set(manifest) == TOP_KEYS, "top-level keys mismatch")
        self.validate_task(manifest, self.reference)
        for key in ("schema_version", "task", "baseline", "historical", "inputs"):
            self.require(manifest[key] == self.reference[key], "header/input mismatch: " + key)
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts mismatch")
        self.require(manifest["counts"] == {
                "callable_cases": 890, "callables": 164, "context": 104, "controls": 3,
            "editor": 60, "helpers": 1, "mechanisms": 5, "scenarios": 1,
                "scope_cases": 6, "shared_cases": 36, "tasks": 328,
        }, "count values differ from contract")
        self.require(all(set(item) == {"id", "path", "sha256"} for item in manifest["inputs"]), "input record shape mismatch")
        self.require(len({item["id"] for item in manifest["inputs"]}) == len(manifest["inputs"]), "duplicate input IDs")
        for name in ("callables", "helpers", "mechanisms", "controls", "scenarios", "scope_cases", "tasks"):
            self.require_collection(manifest, name)

        callable_ids = set()
        context_count = 0
        editor_count = 0
        callable_cases = []
        callable_paths = {}
        for record in manifest["callables"]:
            self.require(set(record) == CALLABLE_KEYS, "callable record shape mismatch")
            callable_id = record["id"]
            callable_ids.add(callable_id)
            if callable_id.startswith("context:effect."):
                category = "context"
                suffix = callable_id.removeprefix("context:effect.")
                context_count += 1
            elif callable_id.startswith("callback-editor:effect."):
                category = "editor"
                suffix = callable_id.removeprefix("callback-editor:effect.")
                editor_count += 1
            else:
                self.require(False, "callable ID has unsupported namespace")
            callable_paths[callable_id] = (category, suffix)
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

        transforms = [(suffix.removesuffix(".transform"), callable_id)
                      for callable_id, (category, suffix) in callable_paths.items()
                      if category == "context" and suffix.endswith(".transform")]
        self.require(len(transforms) == 13, "context transform count mismatch")
        registration_scope = {
            **{suffix + ".transform": ("SC.TRANSFORM", "registration") for suffix, _ in transforms},
            **{suffix: ("SC.HOOK", "registration") for _, (category, suffix) in callable_paths.items()
               if category == "context" and suffix.endswith(".hook")},
            "rpc.register": ("SC.RPC", "registration"),
            "event.subscribe": ("SC.STREAM", "stream"),
        }
        registration_count = 0
        stream_count = 0
        editor_scopes = 0
        none_scopes = 0
        for record in manifest["callables"]:
            callable_id = record["id"]
            category, suffix = callable_paths[callable_id]
            self.require(record["lifetime_case_ids"] == ["SC.PLUGIN"], "callable lifetime case mismatch")
            scope = record["scope"]
            self.require(set(scope) == {"kind", "owner_ids", "case_ids"}, "scope object shape mismatch")
            self.require(scope["owner_ids"] == sorted(set(scope["owner_ids"])), "scope owner IDs are not unique and sorted")
            self.require(scope["case_ids"] == sorted(set(scope["case_ids"])), "scope case IDs are not unique and sorted")
            if category == "editor":
                editor_scopes += 1
                candidates = [(len(path.split(".")), path, owner_id) for path, owner_id in transforms
                              if suffix == path or suffix.startswith(path + ".")]
                self.require(candidates, "editor has no matching context transform")
                expected_owner = max(candidates)[2]
                self.require(scope == {"kind": "enclosing-transform", "owner_ids": [expected_owner], "case_ids": ["SC.EDITOR"]},
                             "editor scope owner or case mismatch")
            elif suffix in registration_scope:
                scope_case, scope_kind = registration_scope[suffix]
                expected = {"kind": scope_kind, "owner_ids": [callable_id], "case_ids": [scope_case]}
                self.require(scope == expected, "registration/stream scope relation mismatch")
                registration_count += scope_kind == "registration"
                stream_count += scope_kind == "stream"
            else:
                none_scopes += 1
                self.require(scope == {"kind": "none", "owner_ids": [], "case_ids": []}, "unscoped callable relation mismatch")
        self.require(registration_count == 19 and stream_count == 1, "registration/stream scope counts mismatch")
        self.require(editor_scopes == 60 and none_scopes == 84, "editor/unscoped counts mismatch")

        mechanism_ids = {record["id"] for record in manifest["mechanisms"]}
        self.require(mechanism_ids == set(self.reference["record_hashes"]["mechanisms"]), "mechanism key set mismatch")
        for name, kind in (("mechanisms", "mechanism"), ("controls", "control"), ("scenarios", "scenario")):
            for record in manifest[name]:
                self.require(set(record) == {"id", "ref", "cases"}, name + " record shape mismatch")
                self.require_ref(record["ref"])
                self.require_cases(record, kind)
                self.require_unique_owner_refs(record)
        hook_callables = [record for record in manifest["callables"]
                          if record["id"].startswith("context:effect.") and record["method"].split(".")[-1] == "hook"]
        self.require(len(hook_callables) == 5 and all("scenario" in [case["kind"] for case in record["cases"]] for record in hook_callables),
                     "context hook scenario links mismatch")

        helpers = manifest["helpers"]
        self.require(len(helpers) == 1, "helper count mismatch")
        helper = helpers[0]
        self.require(set(helper) == {"id", "alias_refs", "effects_ref", "normal_ref"}, "helper shape mismatch")
        self.require(helper["id"] == "@opencode/plugin/effect:Plugin.define", "helper ID mismatch")
        self.require(len(helper["alias_refs"]) == 3, "helper must contain three alias references")
        aliases = [(ref["input_id"], ref["pointer"]) for ref in helper["alias_refs"]]
        self.require(aliases == sorted(aliases), "helper aliases are not sorted")
        self.require_refs_recursive(helper)
        self.require_unique_owner_refs(helper)

        scope_cases = manifest["scope_cases"]
        self.require(len(scope_cases) == 6, "scope case count mismatch")
        self.require({record["id"] for record in scope_cases} == set(SCOPE_CASE_FIELDS), "scope case IDs mismatch")
        for scope_case in scope_cases:
            self.require(set(scope_case) == {"id", "completion", "finalizer", "k_refs", "n_refs", "historical_n_refs"},
                         "scope case shape mismatch")
            self.require((scope_case["completion"], scope_case["finalizer"]) == SCOPE_CASE_FIELDS[scope_case["id"]],
                         "scope completion/finalizer mismatch")
            k_refs = scope_case["k_refs"]
            self.require(all(set(ref) == {"revision", "path", "sha256", "line_start", "line_end"} for ref in k_refs),
                         "K-ref shape mismatch")
            for ref in k_refs:
                self.require(isinstance(ref["revision"], str) and isinstance(ref["path"], str), "K-ref identity fields mismatch")
                self.require(len(ref["sha256"]) == 64 and all(char in "0123456789abcdef" for char in ref["sha256"]), "K-ref hash format mismatch")
                self.require(isinstance(ref["line_start"], int) and isinstance(ref["line_end"], int)
                             and 1 <= ref["line_start"] <= ref["line_end"], "K-ref line range mismatch")
            k_order = [(ref["path"], ref["line_start"]) for ref in k_refs]
            self.require(k_order == sorted(k_order), "K-refs are not sorted")
            for field in ("n_refs", "historical_n_refs"):
                refs = scope_case[field]
                self.require(all(isinstance(ref, dict) and set(ref) == REF_KEYS for ref in refs), "scope N-ref shape mismatch")
                self.require([(ref["input_id"], ref["pointer"]) for ref in refs]
                             == sorted((ref["input_id"], ref["pointer"]) for ref in refs), "scope N-refs are not sorted")
                for ref in refs:
                    self.require_ref(ref)
            self.require_unique_owner_refs(scope_case)
            if scope_case["id"] != "SC.PLUGIN":
                self.require(scope_case["historical_n_refs"] == [], "historical N-refs are only permitted for SC.PLUGIN")

        historical_scope_cases = manifest["historical"].get("scope_cases", [])
        for item in historical_scope_cases:
            self.require_unique_owner_refs(item)
        self.require(any(item.get("id") == "SC.WORKTREE" and item.get("facade") == "promise"
                         and item.get("revision") == manifest["historical"]["revision"]
                         for item in historical_scope_cases), "historical SC.WORKTREE entry missing")

        tasks = manifest["tasks"]
        self.require(all(set(task) == {"id", "callable_id"} for task in tasks), "task record shape mismatch")
        expected_tasks = {
            ("M5.10.r." + record["domain"] + "." + record["method"] + "." + task_suffix, record["id"])
            for record in manifest["callables"] for task_suffix in ("scope", "finalizer")
        }
        self.require({(task["id"], task["callable_id"]) for task in tasks} == expected_tasks, "task/method relation mismatch")

        case_counts = {}
        for case in callable_cases:
            case_counts[case["kind"]] = case_counts.get(case["kind"], 0) + 1
        self.require(case_counts == self.reference["callable_case_counts"], "callable case-kind distribution mismatch")
        self.require(sum(case_counts.values()) == 890, "callable case binding count mismatch")
        shared_cases = [case for name in ("mechanisms", "controls", "scenarios") for record in manifest[name] for case in record["cases"]]
        self.require(len(shared_cases) == 36, "shared nested case count mismatch")
        self.require_refs_recursive(manifest)
        addresses = self.collect_refs(manifest)
        self.require(set(addresses) == set(self.reference["field_hashes"]), "field references differ from reference field_hashes")

    def test_generator_matches_published_manifest_twice(self):
        self.validate_manifest(self.published)
        with tempfile.TemporaryDirectory(prefix="effect-manifest-") as temp:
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
        added_method = copy.deepcopy(candidate["callables"][0])
        added_method["id"] = "context:effect.extra.method"
        added_method["domain"] = "extra"
        added_method["method"] = "method"
        candidate["callables"].append(added_method)
        candidate["callables"].sort(key=lambda item: item["id"])
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        callable_with_case = next(record for record in candidate["callables"] if record["cases"])
        callable_with_case["cases"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["helpers"][0]["alias_refs"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["mechanisms"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        scoped_callable = next(record for record in candidate["callables"] if record["scope"]["case_ids"])
        scoped_callable["scope"]["case_ids"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["callables"][0]["ordering_status"] = "changed"
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        callable_with_case = next(record for record in candidate["callables"] if record["cases"])
        callable_with_case["cases"][0]["ref"]["sha256"] = "0" * 64
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["tasks"].pop()
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        candidate["tasks"].append({"id": "M5.10.r.extra.method.scope", "callable_id": candidate["callables"][0]["id"]})
        candidate["tasks"].sort(key=lambda item: item["id"])
        mutations.append(candidate)

        candidate = copy.deepcopy(self.published)
        reference_copy = copy.deepcopy(self.reference)
        candidate["task"] = "M5.09.r000"
        mutations.append((candidate, copy.deepcopy(self.reference)))

        candidate = copy.deepcopy(self.published)
        reference_copy = copy.deepcopy(self.reference)
        reference_copy["task"] = "M5.09.r000"
        mutations.append((candidate, reference_copy))

        candidate = copy.deepcopy(self.published)
        reference_copy = copy.deepcopy(self.reference)
        candidate["task"] = "M5.09.r000"
        reference_copy["task"] = "M5.09.r000"
        mutations.append((candidate, reference_copy))

        for index, mutation in enumerate(mutations):
            with self.subTest(mutation=index):
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    if isinstance(mutation, tuple):
                        self.validate_task(mutation[0], mutation[1])
                    else:
                        self.validate_manifest(mutation)


if __name__ == "__main__":
    unittest.main()
