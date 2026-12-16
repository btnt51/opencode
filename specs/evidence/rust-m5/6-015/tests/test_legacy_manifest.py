"""Public-contract checks for the 6-015 legacy plugin manifest."""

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


REFERENCE_SHA256 = "3dbbedeefe0c21445b3d7fd7994cc6b37f1cc0fd0fb388218dadb6dd23ea84e2"
TOP_KEYS = {
    "schema_version", "task", "baseline", "profile", "inputs", "scenarios", "entrypoints",
    "exports", "packages", "lanes", "pins", "witnesses", "groups", "operations",
    "exclusions", "counts",
}
REF_KEYS = {"input_id", "pointer", "sha256"}
COUNT_KEYS = {"entrypoints", "exclusions", "exports", "groups", "inputs", "lanes", "operations", "packages", "pins", "scenarios", "witnesses"}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


class LegacyManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.reference_bytes = (cls.root / "reference.json").read_bytes()
        if hashlib.sha256(cls.reference_bytes).hexdigest() != REFERENCE_SHA256:
            raise AssertionError("public reference SHA-256 mismatch")
        cls.reference = json.loads(cls.reference_bytes.decode("utf-8"), object_pairs_hook=unique_object)
        cls.published_bytes = (cls.root / "manifest.json.gz").read_bytes()
        cls.published = cls.decode_manifest(cls.published_bytes)

    @classmethod
    def decode_manifest(cls, data):
        if len(data) < 18 or data[:2] != b"\x1f\x8b" or data[2] != 8:
            raise AssertionError("publication is not gzip")
        if data[3] & 0x08 or data[3] & 0xE0:
            raise AssertionError("gzip filename or reserved flags are invalid")
        if data[4:8] != b"\0\0\0\0" or data[8] != 2:
            raise AssertionError("gzip metadata mismatch")
        try:
            payload = gzip.decompress(data)
        except (OSError, EOFError, zlib.error):
            raise AssertionError("invalid gzip stream") from None
        if not payload.endswith(b"\n") or payload.endswith(b"\n\n"):
            raise AssertionError("JSON document must have exactly one final LF")
        try:
            value = json.loads(payload[:-1].decode("utf-8"), object_pairs_hook=unique_object)
            encoded = canonical(value)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
            raise AssertionError("document is not canonical UTF-8 JSON") from None
        if encoded != payload[:-1]:
            raise AssertionError("document differs from canonical JSON")
        return value

    def require(self, condition, message):
        if not condition:
            raise AssertionError(message)

    def require_ref(self, ref):
        self.require(isinstance(ref, dict) and set(ref) == REF_KEYS, "reference shape mismatch")
        self.require(isinstance(ref["input_id"], str) and isinstance(ref["pointer"], str), "reference address type mismatch")
        key = ref["input_id"] + "#" + ref["pointer"]
        self.require(key in self.reference["field_hashes"], "reference address is unresolved")
        self.require(ref["sha256"] == self.reference["field_hashes"][key], "reference field hash mismatch")

    def refs_in(self, value):
        if isinstance(value, dict):
            if "input_id" in value or "pointer" in value:
                self.require_ref(value)
                return [value["input_id"] + "#" + value["pointer"]]
            return [address for child in value.values() for address in self.refs_in(child)]
        if isinstance(value, list):
            if value and all(isinstance(item, dict) and set(item) == REF_KEYS for item in value):
                pairs = [(item["input_id"], item["pointer"]) for item in value]
                self.require(pairs == sorted(pairs), "references are not sorted by input_id and pointer")
            return [address for child in value for address in self.refs_in(child)]
        return []

    def require_owner_refs_unique(self, owner):
        refs = self.refs_in(owner)
        self.require(len(refs) == len(set(refs)), "duplicate reference inside owner")

    def require_collection(self, manifest, name, fields):
        records = manifest[name]
        self.require(all(isinstance(record, dict) and set(record) == fields for record in records), name + " record shape mismatch")
        ids = [record["id"] for record in records]
        self.require(all(isinstance(value, str) and value for value in ids), name + " has invalid IDs")
        self.require(ids == sorted(ids), name + " is not sorted by ID")
        self.require(len(ids) == len(set(ids)), name + " contains duplicate IDs")
        expected = self.reference["record_hashes"][name]
        self.require(set(ids) == set(expected), name + " IDs differ from reference")
        for record in records:
            self.require(digest(record) == expected[record["id"]], name + " record hash mismatch")
            self.require_owner_refs_unique(record)

    def validate_manifest(self, manifest):
        self.require(set(manifest) == TOP_KEYS, "top-level keys mismatch")
        self.require(manifest["schema_version"] == 1, "schema_version mismatch")
        self.require(manifest["task"] == "M5.14.r000", "task mismatch")
        self.require(manifest["schema_version"] == self.reference["schema_version"] and manifest["task"] == self.reference["task"],
                     "reference schema/task mismatch")
        self.require(manifest["baseline"] == self.reference["baseline"], "baseline mismatch")
        self.require(manifest["profile"] == self.reference["profile"], "profile mismatch")
        self.require(manifest["baseline"] == {
            "revision": "e51fc3232e41bfaa73e7d324f0d40112337b04a0",
            "package": "@opencode-ai/plugin", "version": "1.18.31",
        }, "legacy baseline identity mismatch")
        self.require(manifest["profile"].get("scope") == "historical-lock-only", "profile scope mismatch")
        self.require(manifest["profile"].get("bun") == "1.3.14" and manifest["profile"].get("undici") == "7.26.0", "historical profile versions mismatch")
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts mismatch")
        self.require(manifest["counts"] == {
            "entrypoints": 7, "exclusions": 1, "exports": 7, "groups": 41, "inputs": 130,
            "lanes": 4, "operations": 146, "packages": 2, "pins": 543,
            "scenarios": 35, "witnesses": 20,
        }, "count values differ from contract")
        self.require(set(manifest["counts"]) == COUNT_KEYS, "count keys mismatch")
        self.require(manifest["inputs"] == self.reference["inputs"], "inputs differ from reference")
        self.require(all(set(item) == {"id", "path", "sha256"} and item["id"] == item["path"] for item in manifest["inputs"]), "input record shape or ID mismatch")

        shapes = {
            "scenarios": {"id", "category", "refs"},
            "entrypoints": {"id", "refs"},
            "exports": {"id", "refs"},
            "packages": {"id", "name", "version", "command", "root_path", "root_sha256", "archive_sha256", "refs"},
            "lanes": {"id", "refs"},
            "witnesses": {"id", "refs"},
            "groups": {"id", "fixture_id", "template", "operation_ids"},
            "operations": {"id", "group_id", "kind", "disposition", "refs", "witness_ids"},
            "exclusions": {"id", "refs"},
            "pins": {"id", "kind", "path", "bytes", "sha256", "refs"},
        }
        for name, fields in shapes.items():
            self.require_collection(manifest, name, fields)

        scenario_categories = {}
        for scenario in manifest["scenarios"]:
            scenario_categories[scenario["id"]] = scenario["category"]
        self.require({category: list(scenario_categories.values()).count(category) for category in set(scenario_categories.values())}
                     == {"hook": 21, "option": 2, "entrypoint": 7, "tool": 5}, "scenario categories mismatch")
        self.require(len(manifest["entrypoints"]) == 7 and len(manifest["exports"]) == 7, "entrypoints/exports count mismatch")

        package_by_id = {record["id"]: record for record in manifest["packages"]}
        identities = {record["id"]: record for record in self.reference["package_identities"]}
        self.require(set(package_by_id) == set(identities), "package identity set mismatch")
        for package_id, package in package_by_id.items():
            for field in ("name", "version", "command", "root_path", "root_sha256", "archive_sha256"):
                self.require(package[field] == identities[package_id][field], "package " + field + " mismatch")
        self.require(package_by_id["package:@cortexkit/aft-opencode@0.66.0"]["root_path"] == "package/dist/index.js", "AFT package root mismatch")
        self.require(package_by_id["package:@cortexkit/opencode-magic-context@0.49.68"]["root_path"] == "package/dist/index.js", "Magic Context package root mismatch")

        witness_ids = {record["id"] for record in manifest["witnesses"]}
        scenario_ids = set(scenario_categories)
        lane_ids = {record["id"] for record in manifest["lanes"]}
        self.require(lane_ids == {"SDK", "TUI", "auth", "shell"}, "lane ID set mismatch")
        lane_fixtures = {"lane:" + lane_id: lane_id for lane_id in lane_ids}
        group_by_id = {record["id"]: record for record in manifest["groups"]}
        operation_by_id = {record["id"]: record for record in manifest["operations"]}
        groups_by_fixture = {}
        for group in manifest["groups"]:
            fixture_id = group["fixture_id"]
            self.require(group["id"] == "M5.14.r." + fixture_id + "." + group["template"], "group ID formula mismatch")
            self.require(group["operation_ids"] == sorted(set(group["operation_ids"])), "group operation IDs are not unique/sorted")
            groups_by_fixture.setdefault(fixture_id, []).append(group)
            self.require(all(operation_id in operation_by_id for operation_id in group["operation_ids"]), "group has dangling operation ID")
            expected_template = None
            if fixture_id in scenario_ids:
                category = scenario_categories[fixture_id]
                expected_template = {"entrypoint": "entrypoint", "hook": "hooks-options", "option": "hooks-options", "tool": "tools-bunshell"}[category]
            elif fixture_id in lane_fixtures:
                lane_name = lane_fixtures[fixture_id]
                expected_template = {"SDK": "auth-sdk", "auth": "auth-sdk", "TUI": "entrypoint", "shell": "tools-bunshell"}.get(lane_name)
            elif fixture_id.startswith("package:"):
                expected_template = "entrypoint"
                self.require(fixture_id in package_by_id, "group references unknown package")
            self.require(expected_template is not None and group["template"] == expected_template, "fixture template mismatch")

        self.require(set(groups_by_fixture) == scenario_ids | set(lane_fixtures) | set(package_by_id), "group fixture coverage mismatch")
        self.require(len(manifest["groups"]) == 41 and len(group_by_id) == 41, "group count mismatch")
        for scenario_id in scenario_ids:
            scenario_groups = groups_by_fixture[scenario_id]
            self.require(len(scenario_groups) == 1, "scenario must map to one group")
            operations = [operation_by_id[item] for item in scenario_groups[0]["operation_ids"]]
            kinds = [operation["kind"] for operation in operations]
            self.require(set(kinds) == {"normal", "errors", "order", "dispose"} and len(kinds) == 4,
                         "scenario operation kinds mismatch")
        for fixture_id in set(lane_fixtures) | set(package_by_id):
            self.require(len(groups_by_fixture[fixture_id]) == 1 and len(groups_by_fixture[fixture_id][0]["operation_ids"]) == 1,
                         "lane/package fixture must have one operation")

        dispositions = {"execute": 0, "contract-only": 0, "excluded": 0}
        aspect_counts = {"execute": 0, "contract-only": 0, "excluded": 0}
        for operation in manifest["operations"]:
            group = group_by_id[operation["group_id"]]
            self.require(operation["id"] == operation["group_id"] + "#" + operation["kind"], "operation ID formula mismatch")
            self.require(operation["id"] in group["operation_ids"], "operation is not linked from its group")
            self.require(all(witness_id in witness_ids for witness_id in operation["witness_ids"]), "operation has dangling witness ID")
            self.require(operation["witness_ids"] == sorted(set(operation["witness_ids"])), "operation witness IDs are not unique/sorted")
            self.require(operation["disposition"] in dispositions, "unknown operation disposition")
            dispositions[operation["disposition"]] += 1
            fixture_id = group["fixture_id"]
            if fixture_id in scenario_ids and operation["kind"] != "normal":
                aspect_counts[operation["disposition"]] += 1
            if operation["kind"] == "normal" or fixture_id in lane_fixtures or fixture_id in package_by_id:
                self.require(operation["disposition"] == "execute", "normal/lane/package operation must be execute")
        self.require(dispositions == {"execute": 67, "contract-only": 77, "excluded": 2}, "operation disposition totals mismatch")
        self.require(aspect_counts == {"execute": 26, "contract-only": 77, "excluded": 2}, "aspect disposition totals mismatch")

        pin_kinds = {kind: sum(pin["kind"] == kind for pin in manifest["pins"]) for kind in {pin["kind"] for pin in manifest["pins"]}}
        self.require(pin_kinds == {"bound-file": 539, "package-archive": 2, "plugin-file": 2}, "pin kind counts mismatch")
        self.require([record["id"] for record in manifest["exclusions"]] == ["direnv"], "V2 direnv exclusion mismatch")
        for pin in manifest["pins"]:
            self.require(isinstance(pin["path"], str), "pin path type mismatch")
            self.require(pin["bytes"] is None or (type(pin["bytes"]) is int and pin["bytes"] >= 0), "pin byte count mismatch")
            self.require(pin["sha256"] is None or (isinstance(pin["sha256"], str) and len(pin["sha256"]) == 64
                                                    and all(char in "0123456789abcdef" for char in pin["sha256"])),
                         "pin hash shape mismatch")
            self.require(len(pin["refs"]) == 1, "pin must contain exactly one reference")
            ref = pin["refs"][0]
            self.require(pin["id"] == ref["input_id"] + "#" + ref["pointer"], "pin ID/address mismatch")

        all_refs = self.refs_in(manifest)
        self.require(set(all_refs).issubset(self.reference["field_hashes"]), "manifest contains a dangling field reference")

    def test_published_manifest_and_two_cli_generations(self):
        self.validate_manifest(self.published)
        with tempfile.TemporaryDirectory(prefix="legacy-manifest-") as temp:
            env = {"PATH": os.environ.get("PATH", ""), "HOME": temp, "TMPDIR": temp, "PYTHONNOUSERSITE": "1"}
            outputs = [Path(temp) / "first.json.gz", Path(temp) / "second.json.gz"]
            for output in outputs:
                result = subprocess.run(["python3", "generate.py", "--output", str(output)], cwd=self.root,
                                        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        timeout=240, check=False)
                self.assertEqual(result.returncode, 0, "public generator CLI failed")
                generated = output.read_bytes()
                self.assertEqual(generated, self.published_bytes, "generated file differs from publication")
                self.validate_manifest(self.decode_manifest(generated))
            self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes(), "generator output is not deterministic")

    def test_public_mutations_are_rejected(self):
        self.validate_manifest(self.published)
        mutations = []

        value = copy.deepcopy(self.published)
        del value["packages"][0]["root_path"]
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["pins"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["scenarios"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        scenario_group = next(group for group in value["groups"] if group["fixture_id"] in {item["id"] for item in value["scenarios"]})
        scenario_group["operation_ids"].remove(next(item for item in scenario_group["operation_ids"] if item.endswith("#errors")))
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["witnesses"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["groups"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["packages"][0]["version"] = "0.0.0"
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["packages"][0]["root_sha256"] = "0" * 64
        mutations.append(value)

        value = copy.deepcopy(self.published)
        contract_only = next(operation for operation in value["operations"] if operation["disposition"] == "contract-only")
        contract_only["disposition"] = "execute"
        mutations.append(value)

        for index, value in enumerate(mutations):
            with self.subTest(mutation=index):
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    self.validate_manifest(value)


if __name__ == "__main__":
    unittest.main()
