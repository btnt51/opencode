import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
VALIDATOR = HERE / "validate.py"
ORACLE_PATH = ROOT / "specs/evidence/rust-m0r2-initial-closeout/oracle1.json"
CANDIDATE_PATH = ROOT / "specs/evidence/rust-m0r2-initial-closeout/candidate1.json"


class PublicValidatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.oracle = json.loads(ORACLE_PATH.read_text())
        self.candidate = json.loads(CANDIDATE_PATH.read_text())

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, candidate=None, oracle=None, raw_candidate=None):
        candidate_path = self.directory / "candidate.json"
        oracle_path = self.directory / "oracle.json"
        report_path = self.directory / "report.json"
        if raw_candidate is not None:
            candidate_path.write_bytes(raw_candidate)
        else:
            candidate_path.write_text(json.dumps(candidate if candidate is not None else self.candidate))
        oracle_path.write_text(json.dumps(oracle if oracle is not None else self.oracle))
        result = subprocess.run(
            ["python3", str(VALIDATOR), "--input", str(candidate_path), "--oracle", str(oracle_path), "--output", str(report_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        report = json.loads(report_path.read_text())
        self.assertEqual([item["requirement"] for item in report["checks"]], [f"CL0{i}" for i in range(1, 7)])
        return result.returncode, report

    def assert_requirement_fails(self, mutation, requirement):
        candidate = copy.deepcopy(self.candidate)
        mutation(candidate)
        code, report = self.invoke(candidate)
        self.assertEqual(code, 1)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertFalse(next(item["pass"] for item in report["checks"] if item["requirement"] == requirement))

    def test_frozen_candidate_passes(self):
        code, report = self.invoke()
        self.assertEqual(code, 0)
        self.assertEqual(report["verdict"], "PASS")

    def test_identified_arrays_are_order_independent(self):
        candidate = copy.deepcopy(self.candidate)
        candidate["authorities"].reverse()
        candidate["claims"].reverse()
        candidate["broaderOwners"].reverse()
        for authority in candidate["authorities"]:
            authority["references"].reverse()
        for claim in candidate["claims"]:
            claim["bindings"].reverse()
        code, report = self.invoke(candidate)
        self.assertEqual((code, report["verdict"]), (0, "PASS"))

    def test_missing_authority_fails_cl01(self):
        self.assert_requirement_fails(lambda c: c["authorities"].pop(), "CL01")

    def test_unaccepted_authority_fails(self):
        self.assert_requirement_fails(lambda c: c["authorities"][0].update(accepted=False), "CL06")

    def test_wrong_baseline_fails_cl05(self):
        self.assert_requirement_fails(lambda c: c.update(baseline="wrong"), "CL05")

    def test_wrong_authority_hash_fails_cl01(self):
        self.assert_requirement_fails(lambda c: c["authorities"][0].update(sha256="0" * 64), "CL01")

    def test_duplicate_claim_fails_schema(self):
        self.assert_requirement_fails(lambda c: c["claims"].append(copy.deepcopy(c["claims"][0])), "CL06")

    def test_missing_claim_fails_cl02(self):
        self.assert_requirement_fails(lambda c: c["claims"].pop(), "CL02")

    def test_wrong_status_fails_cl02(self):
        self.assert_requirement_fails(lambda c: c["claims"][0].update(status="covered_N"), "CL02")

    def test_wrong_status_type_fails_with_report(self):
        self.assert_requirement_fails(lambda c: c["claims"][0].update(status=[]), "CL06")

    def test_omitted_binding_fails_cl03(self):
        self.assert_requirement_fails(lambda c: c["claims"][0]["bindings"].pop(), "CL03")

    def test_unknown_binding_fails_cl03(self):
        self.assert_requirement_fails(lambda c: c["claims"][0]["bindings"][0].update(referenceID="UNKNOWN"), "CL03")

    def test_changed_cases_fail_cl01(self):
        def mutate(candidate):
            ref = next(ref for auth in candidate["authorities"] for ref in auth["references"] if ref["kind"] == "N")
            ref["caseIDs"][0] = "CHANGED"
        self.assert_requirement_fails(mutate, "CL01")

    def test_changed_runtime_origin_fails_cl01(self):
        def mutate(candidate):
            ref = next(ref for auth in candidate["authorities"] for ref in auth["references"] if ref["kind"] == "N")
            ref["runtimeAttempts"][0] += 1
        self.assert_requirement_fails(mutate, "CL01")

    def test_composed_to_literal_fails_cl03(self):
        def mutate(candidate):
            claim = next(item for item in candidate["claims"] if item["classification"] == "composed")
            claim["classification"] = "literal"
        self.assert_requirement_fails(mutate, "CL03")

    def test_changed_owner_or_limit_fails_cl02(self):
        self.assert_requirement_fails(lambda c: c["claims"][0].update(owner="other"), "CL02")
        self.assert_requirement_fails(lambda c: c["claims"][0].update(limits="broader"), "CL02")

    def test_missing_broader_owner_fails_cl04(self):
        self.assert_requirement_fails(lambda c: c["broaderOwners"].pop(), "CL04")

    def test_wrong_counts_fail_cl04(self):
        self.assert_requirement_fails(lambda c: c["applicability"].update(namespaces=42), "CL04")
        self.assert_requirement_fails(lambda c: c["counts"].update(M0="31/65"), "CL04")

    def test_whole_m032_true_fails_cl05(self):
        self.assert_requirement_fails(lambda c: c.update(whole_M032_accepted=True), "CL05")

    def test_malformed_json_fails_with_report_and_raw_hash(self):
        raw = b'{"broken":'
        code, report = self.invoke(raw_candidate=raw)
        self.assertEqual(code, 1)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertIsNotNone(report["inputHashes"]["candidate"])

    def test_unknown_key_fails(self):
        self.assert_requirement_fails(lambda c: c.update(unexpected=True), "CL06")


if __name__ == "__main__":
    unittest.main()
