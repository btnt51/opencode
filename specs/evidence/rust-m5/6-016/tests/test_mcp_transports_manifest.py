"""Public-contract checks for the 6-016 MCP transport manifest."""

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


REFERENCE_SHA256 = "983b7ddc5ed30a76394b7486926279c8ef25038378865035732231eba918de86"
TOP_KEYS = {"schema_version", "task", "baseline", "resolution", "inputs", "sources", "transports", "groups", "gaps", "counts"}
INPUT_KEYS = {"id", "path", "sha256"}
SOURCE_KEYS = {"id", "revision", "path", "sha256", "line_count"}
SOURCE_REF_KEYS = {"source_id", "line_start", "line_end"}
FIELD_REF_KEYS = {"input_id", "pointer", "sha256"}
TRANSPORT_KEYS = {"id", "selector", "direction", "endpoint", "source_refs", "group_ids"}
GROUP_KEYS = {"id", "transport_id", "operation", "runtime_status", "source_refs", "test_refs", "n_refs", "historical_refs", "gap_ids", "deadline_ms"}
GAP_KEYS = {"id", "group_id", "reason"}
GROUP_OPERATIONS = {"connect-list", "call", "cancel-disconnect"}
GAP_REASONS = {
    "http-cancel": "missing-whole-operation-deadline",
    "other": "missing-current-runtime-witness",
}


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


class McpTransportManifestTests(unittest.TestCase):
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
            raise AssertionError("JSON must end in exactly one LF")
        try:
            value = json.loads(payload[:-1].decode("utf-8"), object_pairs_hook=unique_object)
            encoded = canonical(value)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
            raise AssertionError("manifest is not canonical UTF-8 JSON") from None
        if encoded != payload[:-1]:
            raise AssertionError("manifest JSON differs from canonical encoding")
        return value

    def require(self, condition, message):
        if not condition:
            raise AssertionError(message)

    def require_source_ref(self, ref, sources):
        self.require(isinstance(ref, dict) and set(ref) == SOURCE_REF_KEYS, "source line reference shape mismatch")
        self.require(ref["source_id"] in sources, "source line reference is dangling")
        source = sources[ref["source_id"]]
        self.require(type(ref["line_start"]) is int and type(ref["line_end"]) is int
                     and 1 <= ref["line_start"] <= ref["line_end"] <= source["line_count"], "source line bounds mismatch")

    def require_field_ref(self, ref):
        self.require(isinstance(ref, dict) and set(ref) == FIELD_REF_KEYS, "JSON field reference shape mismatch")
        self.require(isinstance(ref["input_id"], str) and isinstance(ref["pointer"], str), "JSON field reference address type mismatch")
        self.require(ref["input_id"] in {item["id"] for item in self.reference["inputs"]}, "JSON field ref points outside inputs")
        key = ref["input_id"] + "#" + ref["pointer"]
        self.require(key in self.reference["field_hashes"], "JSON field reference is dangling")
        self.require(ref["sha256"] == self.reference["field_hashes"][key], "JSON field reference hash mismatch")

    def require_source_refs(self, refs, sources):
        self.require(isinstance(refs, list), "source_refs must be an array")
        keys = [(ref.get("source_id"), ref.get("line_start"), ref.get("line_end")) for ref in refs]
        self.require(keys == sorted(keys), "source refs are not sorted")
        self.require(len(keys) == len(set(keys)), "duplicate source ref within owner")
        for ref in refs:
            self.require_source_ref(ref, sources)

    def require_field_refs(self, refs):
        self.require(isinstance(refs, list), "n_refs must be an array")
        keys = [(ref.get("input_id"), ref.get("pointer")) for ref in refs]
        self.require(keys == sorted(keys), "JSON field refs are not sorted")
        self.require(len(keys) == len(set(keys)), "duplicate JSON ref within owner")
        for ref in refs:
            self.require_field_ref(ref)

    def require_collection(self, manifest, name, keys):
        records = manifest[name]
        self.require(all(isinstance(record, dict) and set(record) == keys for record in records), name + " record shape mismatch")
        ids = [record["id"] for record in records]
        self.require(all(isinstance(value, str) and value for value in ids), name + " has invalid IDs")
        self.require(ids == sorted(ids), name + " is not sorted by ID")
        self.require(len(ids) == len(set(ids)), name + " contains duplicate IDs")
        expected = self.reference["record_hashes"][name]
        self.require(set(ids) == set(expected), name + " IDs differ from reference")
        for record in records:
            self.require(digest(record) == expected[record["id"]], name + " record hash mismatch")

    def validate_manifest(self, manifest):
        self.require(set(manifest) == TOP_KEYS, "top-level keys mismatch")
        for key in ("schema_version", "task", "baseline", "resolution", "inputs"):
            self.require(manifest[key] == self.reference[key], "header/input mismatch: " + key)
        self.require(manifest["schema_version"] == 1 and manifest["task"] == "M5.15.r000", "schema/task mismatch")
        self.require(manifest["baseline"] == {"version": "2.3.2", "revision": "0cb1d0f04eade50562487292f53f5146cb07734d"},
                     "current baseline mismatch")
        self.require(manifest["resolution"] == {"declared_dependencies": ["M0.31", "M0.34"], "route": "documented-mcp-fallback"},
                     "documented resolution mismatch")
        self.require(manifest["counts"] == self.reference["expected_counts"], "counts mismatch")
        self.require(manifest["counts"] == {"gaps": 7, "groups": 9, "inputs": 8, "sources": 15, "transports": 3},
                     "count values differ from contract")

        self.require_collection(manifest, "transports", TRANSPORT_KEYS)
        self.require_collection(manifest, "groups", GROUP_KEYS)
        self.require_collection(manifest, "gaps", GAP_KEYS)
        inputs = manifest["inputs"]
        self.require(all(isinstance(item, dict) and set(item) == INPUT_KEYS and item["id"] == item["path"] for item in inputs),
                     "input shape or id/path mismatch")
        self.require(len(inputs) == 8 and len({item["id"] for item in inputs}) == 8, "input count/uniqueness mismatch")
        self.require(inputs == self.reference["inputs"], "input identities or hashes differ from reference")
        sources = manifest["sources"]
        self.require(all(isinstance(source, dict) and set(source) == SOURCE_KEYS for source in sources), "source record shape mismatch")
        source_ids = [source["id"] for source in sources]
        self.require(source_ids == sorted(source_ids) and len(source_ids) == len(set(source_ids)), "source IDs are not unique/sorted")
        expected_sources = self.reference["record_hashes"]["sources"]
        self.require(set(source_ids) == set(expected_sources) and len(sources) == 15, "source IDs/count mismatch")
        source_map = {source["id"]: source for source in sources}
        for source in sources:
            self.require(digest(source) == expected_sources[source["id"]], "source record hash mismatch")
            self.require(isinstance(source["path"], str) and isinstance(source["sha256"], str)
                         and len(source["sha256"]) == 64
                         and all(char in "0123456789abcdef" for char in source["sha256"]), "source file identity/hash mismatch")
            self.require(source["revision"] is None if source["id"] == "m3-profile" else isinstance(source["revision"], str),
                         "source revision mismatch")
            self.require(type(source["line_count"]) is int and source["line_count"] > 0, "source line_count mismatch")

        transport_map = {transport["id"]: transport for transport in manifest["transports"]}
        self.require(set(transport_map) == {"stdio", "streamable-http", "client-websocket"}, "transport IDs mismatch")
        expected_transport = {
            "stdio": ("local", "host-to-server", None),
            "streamable-http": ("remote", "host-to-server", None),
            "client-websocket": ("client-websocket", "client-hosted-server", "/api/experimental/client-mcp"),
        }
        groups_by_transport = {transport_id: [] for transport_id in transport_map}
        for transport_id, transport in transport_map.items():
            selector, direction, endpoint = expected_transport[transport_id]
            self.require(transport["selector"] == selector and transport["direction"] == direction
                         and transport["endpoint"] == endpoint, "transport metadata mismatch: " + transport_id)
            self.require(transport["group_ids"] == sorted(set(transport["group_ids"])), "transport group IDs are not unique/sorted")
            self.require(all(group_id in {group["id"] for group in manifest["groups"]} for group_id in transport["group_ids"]),
                         "transport has dangling group ID")

        group_map = {group["id"]: group for group in manifest["groups"]}
        expected_operations = {"connect-list", "call", "cancel-disconnect"}
        all_source_refs = {}
        for group in manifest["groups"]:
            self.require(group["id"] == "M5.15.r." + group["transport_id"] + "." + group["operation"], "group ID formula mismatch")
            self.require(group["transport_id"] in transport_map, "group has unknown transport")
            self.require(group["operation"] in expected_operations, "unknown group operation")
            self.require(group["deadline_ms"] is None, "no total deadline is specified for group")
            self.require(group["gap_ids"] == sorted(set(group["gap_ids"])), "group gap IDs are not unique/sorted")
            self.require_source_refs(group["source_refs"], source_map)
            self.require_source_refs(group["test_refs"], source_map)
            self.require_field_refs(group["n_refs"])
            self.require_field_refs(group["historical_refs"])
            all_source_refs[group["id"]] = {(ref["source_id"], ref["line_start"], ref["line_end"]) for ref in group["source_refs"]}
            if group["transport_id"] == "streamable-http":
                expected_status = "partial-observation" if group["operation"] == "cancel-disconnect" else "scoped-observation"
            else:
                expected_status = "source-only"
            self.require(group["runtime_status"] == expected_status, "runtime status mismatch: " + group["id"])
            should_have_history = group["transport_id"] == "stdio" and group["operation"] == "connect-list"
            self.require(bool(group["historical_refs"]) is should_have_history, "historical/current evidence placement mismatch")
            if should_have_history:
                self.require(all(ref["input_id"] == "specs/rust-m0r1-mcp-list-qualification.json" for ref in group["historical_refs"]),
                             "historical stdio refs are not from M0.06")
            self.require(all(ref["input_id"] != "specs/rust-m0r1-mcp-list-qualification.json" for ref in group["n_refs"]),
                         "historical M0.06 ref is presented as current evidence")

        http_list = group_map["M5.15.r.streamable-http.connect-list"]
        m3_profile_refs = [ref for ref in http_list["source_refs"] if ref["source_id"] == "m3-profile"]
        self.require(len(m3_profile_refs) == 1, "m3-profile range is missing from HTTP connect-list")
        http_current_inputs = {ref["input_id"] for ref in http_list["n_refs"]}
        self.require(any(input_id.startswith("specs/evidence/rust-m3-mcp-guidance/") for input_id in http_current_inputs),
                     "current M3 observations are missing from HTTP n_refs")

        for transport_id, transport in transport_map.items():
            expected_group_ids = sorted(group_id for group_id, group in group_map.items() if group["transport_id"] == transport_id)
            self.require(transport["group_ids"] == expected_group_ids, "transport/group relation mismatch")
            self.require({group_map[group_id]["operation"] for group_id in expected_group_ids} == expected_operations
                         and len(expected_group_ids) == 3, "transport operation coverage mismatch")
            expected_refs = sorted(set().union(*(all_source_refs[group_id] for group_id in expected_group_ids)))
            actual_refs = [(ref["source_id"], ref["line_start"], ref["line_end"]) for ref in transport["source_refs"]]
            self.require(actual_refs == expected_refs, "transport source_refs are not the union of group source_refs")
            self.require_source_refs(transport["source_refs"], source_map)
            if transport_id == "streamable-http":
                transport_m3_refs = [(ref["source_id"], ref["line_start"], ref["line_end"])
                                     for ref in transport["source_refs"] if ref["source_id"] == "m3-profile"]
                self.require(transport_m3_refs == [(ref["source_id"], ref["line_start"], ref["line_end"])
                                                   for ref in m3_profile_refs],
                             "HTTP transport does not retain the m3-profile range union")

        gap_map = {gap["id"]: gap for gap in manifest["gaps"]}
        self.require(len(gap_map) == 7, "gap count mismatch")
        expected_gap_ids = set()
        for group in manifest["groups"]:
            needs_gap = group["transport_id"] != "streamable-http" or group["operation"] == "cancel-disconnect"
            if not needs_gap:
                self.require(group["gap_ids"] == [], "scoped HTTP operation has an unexpected gap")
                continue
            reason = GAP_REASONS["http-cancel"] if group["transport_id"] == "streamable-http" else GAP_REASONS["other"]
            expected_gap_id = group["id"] + "#" + reason
            expected_gap_ids.add(expected_gap_id)
            self.require(group["gap_ids"] == [expected_gap_id], "group gap relation/reason mismatch")
            gap = gap_map.get(expected_gap_id)
            self.require(gap is not None and gap["group_id"] == group["id"] and gap["reason"] == reason,
                         "gap record relation mismatch")
        self.require(set(gap_map) == expected_gap_ids, "open-question gap set mismatch")

        field_refs = []
        for value in (manifest["inputs"], manifest["transports"], manifest["groups"], manifest["gaps"]):
            field_refs.extend(self.collect_field_refs(value))
        self.require(set(field_refs).issubset(self.reference["field_hashes"]), "manifest contains a dangling field-hash reference")

    def collect_field_refs(self, value):
        if isinstance(value, dict):
            if "input_id" in value or "pointer" in value:
                self.require_field_ref(value)
                return [value["input_id"] + "#" + value["pointer"]]
            return [address for child in value.values() for address in self.collect_field_refs(child)]
        if isinstance(value, list):
            return [address for child in value for address in self.collect_field_refs(child)]
        return []

    def test_published_manifest_and_two_cli_generations(self):
        self.validate_manifest(self.published)
        with tempfile.TemporaryDirectory(prefix="mcp-transport-manifest-") as temp:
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
            self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes(), "generator outputs are not deterministic")

    def test_public_mutations_are_rejected(self):
        self.validate_manifest(self.published)
        mutations = []

        value = copy.deepcopy(self.published)
        value["inputs"] = []
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["sources"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["groups"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        stdio_group = next(group for group in value["groups"] if group["transport_id"] == "stdio" and group["operation"] == "connect-list")
        historical_ref = stdio_group["historical_refs"].pop()
        stdio_group["n_refs"].append(historical_ref)
        stdio_group["n_refs"].sort(key=lambda ref: (ref["input_id"], ref["pointer"]))
        mutations.append(value)

        value = copy.deepcopy(self.published)
        client_group = next(group for group in value["groups"] if group["transport_id"] == "client-websocket")
        client_group["runtime_status"] = "scoped-observation"
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["gaps"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["transports"] = []
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["transports"].pop()
        mutations.append(value)

        value = copy.deepcopy(self.published)
        removed_transport = "client-websocket"
        removed_groups = {group["id"] for group in value["groups"] if group["transport_id"] == removed_transport}
        removed_gaps = {gap["id"] for gap in value["gaps"] if gap["group_id"] in removed_groups}
        value["transports"] = [transport for transport in value["transports"] if transport["id"] != removed_transport]
        value["groups"] = [group for group in value["groups"] if group["id"] not in removed_groups]
        value["gaps"] = [gap for gap in value["gaps"] if gap["id"] not in removed_gaps]
        value["counts"].update({"transports": 2, "groups": 6, "gaps": 4})
        mutations.append(value)

        value = copy.deepcopy(self.published)
        value["sources"][0]["sha256"] = "0" * 64
        mutations.append(value)

        for index, value in enumerate(mutations):
            with self.subTest(mutation=index):
                with self.assertRaises((AssertionError, KeyError, TypeError, ValueError)):
                    self.validate_manifest(value)


if __name__ == "__main__":
    unittest.main()
