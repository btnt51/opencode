import json
import os
import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUST_DIR = ROOT / "rust"
REGISTRY = RUST_DIR / "baseline.behavior.json"
EVIDENCE = RUST_DIR / "baseline.evidence.json"
HTTP = RUST_DIR / "baseline.http.json"
PREVIOUS_REGISTRY = Path(os.environ.get(
    "OPENCODE_M0I_PREVIOUS_REGISTRY",
    "/home/btnt51/ai/opencode/rust/target/qualification/m0i-previous-public-registry.json",
))
PREVIOUS_EVIDENCE = Path(os.environ.get(
    "OPENCODE_M0I_PREVIOUS_EVIDENCE",
    "/home/btnt51/ai/opencode/rust/target/qualification/m0i-previous-public-evidence.json",
))
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
BUN = Path(os.environ["OPENCODE_BUN"]).resolve()
INVENTORY_GENERATOR = RUST_DIR / "tools" / "generate-inventory.ts"

EXPECTED_HTTP_FEATURES = {
    "http:packages/protocol/src/groups/project.ts#line-11": ("project.list", "GET", "/api/project"),
    "http:packages/protocol/src/groups/project.ts#line-22": ("project.update", "PATCH", "/api/project/:projectID"),
    "http:packages/protocol/src/groups/worktree.ts#line-22": ("worktree.list", "GET", "/api/worktree"),
    "http:packages/protocol/src/groups/worktree.ts#line-36": ("worktree.create", "POST", "/api/worktree"),
    "http:packages/protocol/src/groups/worktree.ts#line-50": ("worktree.remove", "DELETE", "/api/worktree"),
    "http:packages/protocol/src/groups/worktree.ts#line-64": ("worktree.refresh", "POST", "/api/worktree/refresh"),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_path(path):
    return re.sub(r":([A-Za-z][A-Za-z0-9_]*)", r"{\1}", path)


def signature_routes(feature):
    for signature in feature["signatures"]:
        try:
            parsed = json.loads(signature)
        except (TypeError, json.JSONDecodeError):
            continue
        identity = parsed.get("operation_identity") if isinstance(parsed, dict) else None
        if isinstance(identity, dict) and isinstance(identity.get("id"), str):
            yield parsed["method"], normalize_path(parsed["path"]), identity["id"]


class M0IExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = read_json(REGISTRY)
        cls.evidence = read_json(EVIDENCE)
        cls.http = read_json(HTTP)
        cls.previous_registry = read_json(PREVIOUS_REGISTRY)
        cls.previous_evidence = read_json(PREVIOUS_EVIDENCE)

    def test_profile_counts_and_feature_inventory_stay_pinned(self):
        registry = self.registry
        self.assertEqual(registry["schema_version"], 1)
        self.assertEqual(registry["baseline"], {
            "commit": PIN, "version": "2.0.16", "package_manager": "bun@1.4.2",
        })
        self.assertEqual(registry["summary"]["features_total"], 954)
        self.assertEqual(registry["summary"]["by_family"]["http"], 136)
        self.assertEqual(registry["summary"]["unresolved_total"], 4773)
        self.assertFalse(registry["summary"]["enumeration_complete"])
        self.assertEqual(
            {feature["id"] for feature in registry["features"]},
            {feature["id"] for feature in self.previous_registry["features"]},
        )
        self.assertEqual(registry["summary"]["qualification_counts"]["baseline_ts"], {
            "planned": 954, "referenced_unrun": 0, "qualified": 0, "blocked": 0,
        })
        self.assertEqual(registry["summary"]["qualification_counts"]["rust_bridge"], {
            "planned": 0, "referenced_unrun": 0, "qualified": 0, "blocked": 954,
        })
        self.assertEqual(sum(
            qualification["status"] == "qualified"
            for feature in registry["features"]
            for qualification in feature["qualification"]
        ), 0)

    def test_six_stable_http_features_are_resolved(self):
        features = {feature["id"]: feature for feature in self.registry["features"]}
        for feature_id, (operation_id, method, path) in EXPECTED_HTTP_FEATURES.items():
            with self.subTest(feature_id=feature_id):
                feature = features[feature_id]
                self.assertEqual(feature["family"], "http")
                self.assertTrue(any(
                    route == (method, normalize_path(path), operation_id)
                    for route in signature_routes(feature)
                ))

    def test_all_claim_routes_match_registry_effective_id(self):
        features = self.registry["features"]
        registry_routes = [
            route
            for feature in features
            if feature["family"] == "http"
            for route in signature_routes(feature)
        ]
        public_routes = self.http["matched"] + self.http["openapi_only"]
        self.assertEqual(len(public_routes), 136)
        for route in public_routes:
            key = (route["method"], normalize_path(route["path"]), route["operation_id"])
            self.assertEqual(registry_routes.count(key), 1, key)

    def test_evidence_overlay_keeps_claims_and_historical_record(self):
        evidence = self.evidence
        previous = self.previous_evidence
        previous_claims = {claim["id"]: claim for claim in previous["claims"]}
        claims = {claim["id"]: claim for claim in evidence["claims"]}
        self.assertEqual(set(claims), set(previous_claims))
        self.assertEqual(len(claims), 348)
        for claim_id, claim in claims.items():
            old = previous_claims[claim_id]
            for field in ("contract", "acceptance", "report", "scope", "remaining_gap", "route"):
                self.assertEqual(claim[field], old[field], (claim_id, field))
            self.assertTrue(set(map(json.dumps, old["mappings"])).issubset(
                set(map(json.dumps, claim["mappings"])),
            ), claim_id)
            if claim["route"] is None:
                self.assertEqual(claim["mappings"], old["mappings"], claim_id)
        summary = evidence["summary"]
        self.assertEqual(summary["claims_total"], 348)
        self.assertEqual(summary["mapped_claims"], 314)
        self.assertEqual(summary["unmapped_claims"], 34)
        self.assertEqual(summary["linked_features"], 136)
        self.assertEqual(summary["unlinked_features"], 818)
        self.assertEqual(summary["registry_unresolved_total"], 4773)
        self.assertEqual(evidence["historical"], previous["historical"])
        self.assertEqual(sum(claim_id.startswith("M0F") for claim_id in claims), 30)
        old_f = next(item for item in evidence["historical"] if item["id"] == "M0F.v1.2")
        self.assertIn("1 required unproven", old_f["outcome"])

    def test_inventory_generator_public_cli(self):
        def invoke(*args):
            return subprocess.run(
                [str(BUN), "--no-env-file", str(INVENTORY_GENERATOR), *map(str, args)],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        checked = invoke("--check")
        self.assertEqual((checked.returncode, checked.stdout, checked.stderr), (0, b"", b""))

        invalid = invoke("--unknown")
        self.assertEqual(invalid.returncode, 1)
        self.assertEqual(invalid.stdout, b"")
        self.assertEqual(len(invalid.stderr.splitlines()), 1)
        for args in (("--stdout",), ("--output", "/tmp/m0i-unsupported.json")):
            with self.subTest(args=args):
                unsupported = invoke(*args)
                self.assertEqual(unsupported.returncode, 1)
                self.assertEqual(unsupported.stdout, b"")
                self.assertEqual(len(unsupported.stderr.splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
