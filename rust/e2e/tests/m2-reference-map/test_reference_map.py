"""Public-contract checks for the M2 operation reference map artifact."""

import gzip
import html
import json
import re
import unicodedata
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
MAP_PATH = REPO_ROOT / "specs/rust-m2-operation-reference-map.json"
INVENTORY_PATH = REPO_ROOT / "specs/rust-m2-operation-inventory.json"
REFERENCE_IDS_PATH = (
    REPO_ROOT / "specs/evidence/rust-m2-operations/public-reference-ids.json"
)
BASELINE_REVISION = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
REFERENCE_RELEASE = "2.3.2"


def load_json(path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def load_json_reference(path):
    if path.name.endswith(".json.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as source:
            return json.load(source)
    return load_json(path)


def resolve_json_pointer(document, pointer):
    if pointer == "":
        return document
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise ValueError("JSON Pointer must be empty or begin with '/'")
    current = document
    for raw_token in pointer[1:].split("/"):
        if re.search(r"~(?![01])", raw_token):
            raise ValueError("JSON Pointer contains an invalid escape")
        token = raw_token.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict):
            current = current[token]
        elif isinstance(current, list):
            if not token.isdigit() or (len(token) > 1 and token.startswith("0")):
                raise ValueError("JSON Pointer array index is invalid")
            current = current[int(token)]
        else:
            raise ValueError("JSON Pointer continues past a scalar")
    return current


def heading_slug(text):
    text = re.sub(r"\{\s*#[^}]+\}\s*$", "", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!??\[([^]]+)\]\([^)]*\)", r"\1", text)
    slug_chars = []
    for char in text.strip().lower():
        category = unicodedata.category(char)
        if char.isspace():
            slug_chars.append("-")
        elif char in "-_" or category[0] in {"L", "N", "M"}:
            slug_chars.append(char)
    return re.sub(r"-+", "-", "".join(slug_chars)).strip("-")


def markdown_anchors(text):
    anchors = set(re.findall(r"\bid\s*=\s*['\"]([^'\"]+)['\"]", text, re.IGNORECASE))
    used = set()
    fenced = False
    for line in text.splitlines():
        if re.match(r"^\s{0,3}(```+|~~~+)", line):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not heading:
            continue
        content = heading.group(1)
        explicit = re.search(r"\{\s*#([^}\s]+)\s*\}\s*$", content)
        if explicit:
            anchors.add(explicit.group(1))
        slug = heading_slug(content)
        if not slug:
            continue
        candidate = slug
        suffix = 0
        while candidate in used:
            suffix += 1
            candidate = f"{slug}-{suffix}"
        used.add(candidate)
        anchors.add(candidate)
    return anchors


def markdown_heading_slugs(text):
    slugs = set()
    used = set()
    fenced = False
    for line in text.splitlines():
        if re.match(r"^\s{0,3}(```+|~~~+)", line):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not heading:
            continue
        slug = heading_slug(html.unescape(heading.group(1)))
        if not slug:
            continue
        candidate = slug
        suffix = 0
        while candidate in used:
            suffix += 1
            candidate = f"{slug}-{suffix}"
        used.add(candidate)
        slugs.add(candidate)
    return slugs


class ReferenceMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.map_doc = load_json(MAP_PATH)
        cls.inventory = load_json(INVENTORY_PATH)
        cls.reference_ids = load_json(REFERENCE_IDS_PATH)
        cls.bindings = cls.map_doc["bindings"]
        cls.by_identity = {
            (binding["kind"], binding["identity"]): binding
            for binding in cls.bindings
        }

    def test_candidate_and_binding_inventory_are_complete_and_unique(self):
        candidate = self.map_doc["candidate"]
        native = candidate["native"]
        reference = candidate["reference"]
        inventory_candidate = self.inventory["candidate"]
        self.assertEqual(native["revision"], inventory_candidate["revision"])
        self.assertEqual(native["platform"], inventory_candidate["platform"])
        self.assertEqual(native["binaryPath"], inventory_candidate["binary"]["path"])
        self.assertEqual(native["binarySha256"], inventory_candidate["binary"]["sha256"])
        self.assertEqual(reference["release"], REFERENCE_RELEASE)
        self.assertEqual(reference["revision"], self.reference_ids["revision"])
        self.assertEqual(reference["baselineRevision"], BASELINE_REVISION)
        self.assertEqual(reference["httpEvidence"], self.reference_ids["source"])
        self.assertEqual(reference["scenarioIDPrefix"], "http-v232:")
        self.assertNotIn("revision", candidate, "candidate identity is nested under native/reference")

        expected = {
            *(('command', item['op']) for item in self.inventory['commands']),
            *(('launch', item['command']) for item in self.inventory['launches']),
            *(
                ('route', f"{item['method']} {item['path']}")
                for item in self.inventory['routes']
            ),
        }
        actual = [(binding.get("kind"), binding.get("identity")) for binding in self.bindings]
        self.assertEqual(len(self.bindings), 36)
        self.assertEqual(len(actual), len(set(actual)), "binding identities must be unique")
        self.assertEqual(set(actual), expected)

    def test_bindings_have_public_contract_and_evidence_fields(self):
        for binding in self.bindings:
            with self.subTest(binding=(binding.get("kind"), binding.get("identity"))):
                self.assertIn(binding.get("kind"), {"command", "launch", "route"})
                self.assertIsInstance(binding.get("identity"), str)
                self.assertTrue(binding["identity"].strip())
                self.assertIsInstance(binding.get("referenceVersion"), str)
                self.assertTrue(binding["referenceVersion"].strip())
                self.assertTrue(binding.get("nativeContract"))
                self.assertIsInstance(binding.get("httpScenarios"), list)
                self.assertIsInstance(binding.get("sources"), list)
                self.assertTrue(binding["sources"])
                for source in binding["sources"]:
                    self.assertIsInstance(source, dict)
                    self.assertTrue(source)
                self.assertIsInstance(binding.get("delta"), str)
                self.assertTrue(binding["delta"].strip())
                self.assertIsInstance(binding.get("remaining"), str)
                # Empty remaining is valid when there are no additional obligations.

    def test_http_scenario_ids_exist_in_reference_registry(self):
        valid_ids = {
            entry["scenarioID"] for entry in self.reference_ids["http"].values()
        }
        for binding in self.bindings:
            with self.subTest(binding=(binding.get("kind"), binding.get("identity"))):
                for scenario_id in binding["httpScenarios"]:
                    self.assertIn(scenario_id, valid_ids)

    def test_document_sources_resolve_to_existing_pointer_or_anchor(self):
        for binding in self.bindings:
            for source in binding["sources"]:
                source_path = source.get("path")
                if not isinstance(source_path, str):
                    continue
                suffix_path = source_path.lower()
                if not suffix_path.endswith((".json", ".json.gz", ".md", ".mdx")):
                    # Source-code reference details are reviewed separately.
                    continue
                path = (REPO_ROOT / source_path).resolve()
                with self.subTest(binding=(binding["kind"], binding["identity"]), source=source_path):
                    self.assertTrue(path.is_file(), "referenced evidence document must exist")
                    self.assertIsInstance(source.get("version"), str)
                    self.assertTrue(source["version"].strip())
                    if suffix_path.endswith((".json", ".json.gz")):
                        self.assertIn("pointer", source)
                        document = load_json_reference(path)
                        resolve_json_pointer(document, source["pointer"])
                    else:
                        self.assertIn("anchor", source)
                        self.assertIn(source["anchor"], markdown_anchors(path.read_text(encoding="utf-8")))

    def test_operation_http_mappings_match_public_reference_contract(self):
        exact = {
            ("command", "session.create"): ["http-v232:session.create"],
            ("command", "session.prompt"): ["http-v232:session.prompt"],
            ("command", "session.enqueue"): ["http-v232:session.prompt"],
            ("command", "session.steer"): ["http-v232:session.prompt"],
            ("command", "form.list"): ["http-v232:form.list"],
            ("command", "session.form.list"): ["http-v232:session.form.list"],
            ("command", "session.form.create"): ["http-v232:session.form.create"],
            ("command", "session.form.get"): ["http-v232:session.form.get"],
            ("command", "session.form.reply"): ["http-v232:session.form.reply"],
            ("command", "session.form.cancel"): ["http-v232:session.form.cancel"],
            ("command", "permission.saved.list"): ["http-v232:permission.saved.list"],
            ("command", "permission.saved.remove"): ["http-v232:permission.saved.remove"],
            ("command", "permission.request.list"): ["http-v232:permission.request.list"],
            ("command", "session.permission.list"): ["http-v232:session.permission.list"],
            ("command", "session.permission.create"): ["http-v232:session.permission.create"],
            ("command", "session.permission.get"): ["http-v232:session.permission.get"],
            ("command", "session.permission.reply"): ["http-v232:session.permission.reply"],
            ("command", "session.instructions.entry.list"): [
                "http-v232:experimental.session.instructions.entry.list"
            ],
            ("command", "session.instructions.entry.put"): [
                "http-v232:experimental.session.instructions.entry.put"
            ],
            ("command", "session.instructions.entry.remove"): [
                "http-v232:experimental.session.instructions.entry.remove"
            ],
            ("route", "GET /experimental/m2/events"): ["http-v232:event.subscribe"],
        }
        for key, expected_ids in exact.items():
            with self.subTest(binding=key):
                self.assertEqual(self.by_identity[key]["httpScenarios"], expected_ids)

        for operation in ("session.inbox.list", "session.inbox.cancel", "session.inbox.update"):
            key = ("command", operation)
            with self.subTest(binding=key):
                self.assertEqual(self.by_identity[key]["httpScenarios"], [f"http-v232:{operation}"])

        history = self.by_identity[("command", "session.history")]["httpScenarios"]
        self.assertGreaterEqual(len(history), 2, "history is a composite HTTP mapping")

    def test_operations_without_direct_http_scenario_do_not_claim_one(self):
        for operation in (
            "session.resume",
            "session.wake",
            "session.awaitIdle",
            "session.execution.isActive",
            "session.drain",
            "close",
        ):
            key = ("command", operation)
            with self.subTest(binding=key):
                self.assertEqual(self.by_identity[key]["httpScenarios"], [])

    def test_http_scenario_reference_does_not_claim_backend_transfer(self):
        for binding in self.bindings:
            if binding["httpScenarios"]:
                with self.subTest(binding=(binding["kind"], binding["identity"])):
                    self.assertIsNot(binding.get("httpBackendTransfer"), True)

    def test_scp_consumer_lanes_and_original_references(self):
        consumers = self.map_doc.get("m6Consumers")
        self.assertIsInstance(consumers, list)
        expected_lanes = {"web", "tui", "desktop", "sdk", "acp"}
        lanes = [consumer.get("lane") for consumer in consumers]
        self.assertEqual(len(consumers), 5)
        self.assertEqual(len(lanes), len(set(lanes)))
        self.assertEqual(set(lanes), expected_lanes)

        for consumer in consumers:
            with self.subTest(lane=consumer.get("lane")):
                self.assertEqual(consumer.get("status"), "deferred")
                self.assertIsInstance(consumer.get("originalCoverage"), str)
                self.assertTrue(consumer["originalCoverage"].strip())
                self.assertIsInstance(consumer.get("remainingRust"), str)
                self.assertTrue(consumer["remainingRust"].strip())
                original_sources = consumer.get("originalSources")
                self.assertIsInstance(original_sources, list)
                self.assertTrue(original_sources)
                for source in original_sources:
                    self.assertIsInstance(source, dict)
                    self.assertIsInstance(source.get("path"), str)
                    self.assertTrue(source["path"].strip())
                    self.assertIsInstance(source.get("version"), str)
                    self.assertTrue(source["version"].strip())
                    self.assertNotEqual("pointer" in source, "anchor" in source)
                    path = (REPO_ROOT / source["path"]).resolve()
                    self.assertTrue(path.is_file(), "Original evidence reference must exist")
                    suffix_path = source["path"].lower()
                    if suffix_path.endswith((".json", ".json.gz")):
                        self.assertIn("pointer", source)
                        resolve_json_pointer(load_json_reference(path), source["pointer"])
                    else:
                        self.assertTrue(
                            suffix_path.endswith((".md", ".mdx")),
                            "Original source must be a JSON or Markdown evidence document",
                        )
                        self.assertIn("anchor", source)
                        self.assertIn(
                            source["anchor"].lstrip("#"),
                            markdown_heading_slugs(path.read_text(encoding="utf-8")),
                        )

        sdk = next(consumer for consumer in consumers if consumer["lane"] == "sdk")
        sdk_refs = {
            (source["path"], source.get("pointer"))
            for source in sdk["originalSources"]
        }
        self.assertGreaterEqual(len(sdk_refs), 2)
        sdk_metadata = json.dumps(sdk.get("metadata", {}), ensure_ascii=False).lower()
        source_versions = " ".join(source["version"].lower() for source in sdk["originalSources"])
        self.assertRegex(sdk_metadata + " " + source_versions, r"promise")
        self.assertRegex(sdk_metadata + " " + source_versions, r"effect")


if __name__ == "__main__":
    unittest.main()
