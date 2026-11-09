import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "rust" / "baseline.evidence.json"
REGISTRY = ROOT / "rust" / "baseline.behavior.json"
HTTP = ROOT / "rust" / "baseline.http.json"
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"

E_SUFFIXES = {
    "C01-user-first": "text identity",
    "C02-user-options": "metadata delivery text",
    "C03-synthetic-first": "text description metadata delivery identity",
    "C04-cross-session": "user synthetic",
    "C05-cross-type": "user-synthetic synthetic-user",
    "C06-cancel-batch": "order middle repeat missing",
    "C07-delivery-default": "default queue pending invisible",
    "C08-requeue": "delivery identity payload order",
    "C09-reopen": "graceful sigkill invisible",
    "C10-log-replay": "enqueued ordered synced exclusive reopen",
}
F_SUFFIXES = {
    "M0F01": "crud order isolation reopen key bytes",
    "M0F02": "initial changed removed unchanged reopen request-order",
    "M0F03": "initial-blocked retain removed hash-order recovery runner-gap",
    "M0F04": "trigger endpoint epoch-success epoch-failure hook-summary",
    "M0F05": "latest-cutoff isolation",
    "M0F06": "epoch destination reopen",
    "M0F07": "stage-clear commit-reset",
}
G_CLAUSES = {
    "G01.admission", "G01.completion", "G01.reopen", "G02.requests",
    "G02.step", "G02.ordering", "G03.kill", "G03.recovery",
    "G03.identity", "G03.terminal",
}


def read_json(path):
    return json.loads(path.read_text())


def expected_e_clauses():
    return {f"{case}.{suffix}" for case, suffixes in E_SUFFIXES.items()
            for suffix in suffixes.split()}


def expected_f_clauses():
    return {f"{case}.{suffix}" for case, suffixes in F_SUFFIXES.items()
            for suffix in suffixes.split()}


def normalize_path(path):
    return re.sub(r":([A-Za-z][A-Za-z0-9_]*)", r"{\1}", path)


class M0HEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = read_json(EVIDENCE)
        cls.registry = read_json(REGISTRY)
        cls.http = read_json(HTTP)

    def test_pin_registry_counts_and_nonqualification(self):
        evidence = self.evidence
        self.assertEqual(evidence["baseline_commit"], PIN)
        self.assertEqual(evidence["registry"], {
            "path": "rust/baseline.behavior.json",
            "features_total": 954,
            "unresolved_total": 4773,
            "enumeration_complete": False,
        })
        registry = self.registry
        self.assertEqual(registry["summary"]["features_total"], 954)
        self.assertEqual(registry["summary"]["unresolved_total"], 4773)
        self.assertFalse(registry["summary"]["enumeration_complete"])
        self.assertEqual(registry["baseline"]["commit"], PIN)
        self.assertTrue(all(claim["target"] == "baseline_ts" for claim in evidence["claims"]))
        self.assertTrue(all(claim["outcome"] == "accepted" for claim in evidence["claims"]))

    def test_exact_claim_and_route_sets(self):
        claims = self.evidence["claims"]
        claim_ids = [claim["id"] for claim in claims]
        self.assertEqual(claim_ids, sorted(set(claim_ids)))
        routes = self.http["matched"] + self.http["openapi_only"]
        route_keys = {(route["method"], normalize_path(route["path"]), route["operation_id"])
                      for route in routes}
        self.assertEqual(len(route_keys), 136)
        declaration = {f"M0C.declaration:{route['operation_id']}" for route in routes}
        auth = {f"M0D.auth:{route['operation_id']}" for route in routes}
        expected = declaration | auth | {"M0D.info", "M0D.event"} | expected_e_clauses() | expected_f_clauses() | G_CLAUSES
        self.assertEqual(len(expected), 348)
        self.assertEqual(len(claim_ids), 348)
        self.assertEqual(len(set(claim_ids)), 348)
        self.assertEqual(set(claim_ids), expected)
        for claim in claims:
            if claim["id"].startswith(("M0C.declaration:", "M0D.auth:")):
                route = claim["route"]
                self.assertIsNotNone(route)
                operation_id = claim["id"].split(":", 1)[1]
                self.assertEqual(route["operation_id"], operation_id)
                self.assertIn((route["method"], normalize_path(route["path"]), route["operation_id"]), route_keys)
            elif claim["id"] in {"M0D.info", "M0D.event"}:
                route = claim["route"]
                if route is not None:
                    expected_route = {
                        "M0D.info": ("GET", "/api/info", "server.info"),
                        "M0D.event": ("GET", "/api/event", "event.subscribe"),
                    }[claim["id"]]
                    observed = (route["method"], normalize_path(route["path"]), route["operation_id"])
                    self.assertEqual(observed, expected_route)
                    self.assertIn(observed, route_keys)
            else:
                self.assertIsNone(claim["route"])

    def test_schema_references_mappings_and_summary(self):
        evidence = self.evidence
        self.assertEqual(evidence["schema_version"], 1)
        self.assertEqual(evidence["task"], "M0H")
        self.assertEqual(set(evidence), {"schema_version", "task", "baseline_commit", "registry", "claims", "historical", "summary", "next_gaps"})
        registry = self.registry
        feature_ids = {feature["id"] for feature in registry["features"]}
        self.assertEqual(len(feature_ids), 954)
        mapped = 0
        linked = set()
        for claim in evidence["claims"]:
            self.assertTrue(claim["scope"])
            self.assertTrue(claim["remaining_gap"])
            for ref_key in ("contract", "acceptance", "report"):
                ref = claim[ref_key]
                self.assertTrue(ref["path"])
                self.assertFalse(Path(ref["path"]).is_absolute())
                self.assertTrue(ref["locator"])
            self.assertIn(claim["report"]["availability"], {"external_retained", "repository"})
            mappings = claim["mappings"]
            mapping_ids = [item["feature_id"] for item in mappings]
            self.assertEqual(mapping_ids, sorted(set(mapping_ids)))
            for item in mappings:
                self.assertIn(item["feature_id"], feature_ids)
                self.assertIn(item["relationship"], {"observed_interface", "related_surface"})
                if claim["route"] is not None and item["relationship"] == "observed_interface":
                    feature = next(feature for feature in registry["features"] if feature["id"] == item["feature_id"])
                    matching_signatures = []
                    for signature in feature["signatures"]:
                        try:
                            parsed = json.loads(signature)
                        except (TypeError, json.JSONDecodeError):
                            continue
                        if isinstance(parsed, dict) and all(key in parsed for key in ("method", "path", "operation_id")):
                            identity = parsed.get("operation_identity")
                            if isinstance(identity, dict) and isinstance(identity.get("id"), str):
                                matching_signatures.append((parsed["method"], normalize_path(parsed["path"]), identity["id"]))
                    expected_route = (claim["route"]["method"], normalize_path(claim["route"]["path"]), claim["route"]["operation_id"])
                    self.assertIn(expected_route, matching_signatures)
                linked.add(item["feature_id"])
            self.assertEqual(bool(mappings), claim["unmapped_reason"] is None)
            mapped += bool(mappings)
        summary = evidence["summary"]
        self.assertEqual(summary["claims_total"], 348)
        self.assertEqual(summary["mapped_claims"], 314)
        self.assertEqual(summary["unmapped_claims"], 34)
        self.assertEqual(mapped, 314)
        self.assertEqual(summary["linked_features"], 136)
        self.assertEqual(len(linked), 136)
        self.assertEqual(summary["unlinked_features"], 818)
        self.assertEqual(summary["registry_unresolved_total"], 4773)

    def test_historical_f_results_and_ledger_stays_open(self):
        evidence = self.evidence
        historical_items = evidence["historical"]
        historical_ids = [item["id"] for item in historical_items]
        self.assertEqual(historical_ids, sorted(set(historical_ids)))
        old_f = next(item for item in historical_items if "v1.2" in item["id"])
        old_f_text = json.dumps(old_f).lower()
        self.assertRegex(old_f_text, r"29\s*pass")
        self.assertRegex(old_f_text, r"0\s*fail")
        self.assertRegex(old_f_text, r"1\s*(required\s*)?unproven")
        self.assertRegex(old_f_text, r"exit\s*3")
        self.assertEqual(len([claim for claim in evidence["claims"] if claim["id"].startswith("M0F")]), 30)
        current_f = [claim for claim in evidence["claims"] if claim["id"].startswith("M0F")]
        for claim in current_f:
            self.assertIn("m0f-runner-closure", claim["acceptance"]["path"].lower())
        for item in historical_items:
            for ref_key in ("contract", "acceptance", "report"):
                self.assertTrue(item[ref_key]["path"])
                self.assertTrue(item[ref_key]["locator"])
        ledger = (ROOT / "specs" / "rust-m0-closure-ledger.md").read_text().lower()
        self.assertIn("full m0 remains open", ledger)
        self.assertIn("provider/media inventory", ledger)
        self.assertIn("domain results/errors", ledger)
        self.assertIn("complete execution/retry/restart matrix", ledger)
        self.assertIn("native20pass/14blocked", ledger)
        self.assertIn("unresolved registry entries and unenumerated public surfaces remain open", ledger)
        self.assertTrue(evidence["next_gaps"])
        self.assertTrue(all(item["requirement"] and item["scope"] and item["reason"] for item in evidence["next_gaps"]))

    def test_json_is_deterministic_two_space_lf(self):
        expected = (json.dumps(self.evidence, indent=2) + "\n").encode()
        self.assertEqual(EVIDENCE.read_bytes(), expected)


if __name__ == "__main__":
    unittest.main()
