import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUST_DIR = ROOT / "rust"
CLI = RUST_DIR / "tools" / "run-session-corpus.ts"
BENCHMARK = RUST_DIR / "tools" / "benchmark-baseline.ts"
FIXTURE = RUST_DIR / "e2e" / "fixtures" / "m0e" / "corpus.json"
COMMIT = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"


def required_path(name):
    value = os.environ.get(name)
    if not value:
        raise AssertionError(f"required public test input {name} is unavailable")
    path = Path(value)
    if not path.is_absolute() or not path.exists():
        raise AssertionError(f"required public test input {name} is unavailable")
    return path


def invoke(args, timeout=210):
    return subprocess.run(
        [str(BUN), "--no-env-file", str(CLI), *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


class M0ECorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path in (CLI, BENCHMARK, FIXTURE):
            if not path.is_file():
                raise AssertionError("required public test input path is unavailable")
        cls.bun = required_path("OPENCODE_BUN")
        cls.rust = required_path("OPENCODE_RUST_BIN")
        cls.host = required_path("OPENCODE_BRIDGE_HOST")
        cls.baseline = required_path("OPENCODE_BASELINE_ROOT")
        cls.dirty = required_path("OPENCODE_M0E_DIRTY_ROOT")
        cls.extra = required_path("OPENCODE_M0E_EXTRA_ROOT")
        cls.escape = required_path("OPENCODE_M0E_ESCAPE_ROOT")
        cls.spec = json.loads(FIXTURE.read_text())
        cls.tmp = tempfile.TemporaryDirectory(prefix="m0e-public-")
        cls.tmpdir = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tmp"):
            cls.tmp.cleanup()

    def common(self, target, baseline=None):
        return ["--target", target, "--baseline-root", baseline or self.baseline,
                "--bun", self.bun]

    def with_rust(self, args):
        return [*args, "--rust-bin", self.rust, "--host", self.host]

    def assert_no_report(self, result, code, category=None):
        self.assertEqual(result.returncode, code)
        self.assertEqual(result.stdout, b"")
        if category:
            self.assertEqual(result.stderr.count(category.encode()), 1)
            self.assertTrue(result.stderr.startswith((category + ": ").encode()))
        else:
            self.assertTrue(result.stderr)

    def validate_report(self, result, target, expected_cases):
        self.assertIn(result.returncode, (0, 1, 3))
        self.assertFalse(result.stderr)
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertEqual(result.stdout.count(b"\n"), 1)
        report = json.loads(result.stdout)
        self.assertEqual((report["schema_version"], report["task"], report["target"]),
                         (1, "M0E", target))
        self.assertEqual(report["baseline_commit"], COMMIT)
        provenance = report["provenance"]
        self.assertEqual(provenance["source_identity"], "verified_pinned_workspace")
        self.assertTrue(provenance["baseline_root_explicit"])
        self.assertEqual(Path(provenance["baseline_root"]), self.baseline.resolve())
        self.assertRegex(provenance["baseline_tree_sha"], r"^[0-9a-f]{40}$")
        for artifact in (provenance["bun"],):
            self.assertTrue(Path(artifact["path"]).is_absolute())
            self.assertTrue(artifact["version"])
            self.assertRegex(artifact["sha256"], r"^[0-9a-f]{64}$")
        for artifact in (provenance["rust"], provenance["host"]):
            if target == "baseline":
                self.assertIsNone(artifact)
            else:
                self.assertTrue(Path(artifact["path"]).is_absolute())
                self.assertRegex(artifact["sha256"], r"^[0-9a-f]{64}$")
        imports = provenance["workspace_imports"]
        self.assertTrue(imports)
        for item in imports:
            path = Path(item["path"])
            self.assertTrue(path.is_absolute())
            self.assertEqual(path, Path(item["realpath"]))
            self.assertTrue(path.is_relative_to(self.baseline.resolve()))
            self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")

        cases = report["cases"]
        self.assertEqual([case["id"] for case in cases], expected_cases)
        expected_total = sum(len(clauses) for _, clauses in self.spec["cases"])
        self.assertEqual(expected_total, 34)
        self.assertEqual(report["summary"]["cases"]["total"], len(expected_cases))
        self.assertEqual(report["summary"]["clauses"]["total"], expected_total)
        self.assertEqual(report["cleanup"], {
            "workers_stopped": True, "streams_closed": True, "temp_removed": True
        })
        self.assertTrue(report["limitations"])
        limitation_text = " ".join(report["limitations"]).lower()
        for phrase in ("partial", "api", "cli", "plugins", "media", "execution",
                       "instructions", "compaction", "controls", "jobs", "platform",
                       "performance"):
            self.assertIn(phrase, limitation_text)
        self.assertTrue(all(isinstance(op["index"], int) for op in report["operations"]))
        self.assertEqual([op["index"] for op in report["operations"]],
                         list(range(len(report["operations"]))))
        for op in report["operations"]:
            self.assertIn(op["target"], ("baseline", "rust"))
            self.assertIn(op["kind"], ("http", "jsonl", "lifecycle"))
            self.assertIsInstance(op["request"], dict)
            self.assertTrue(op["case_id"])
            if op["kind"] != "lifecycle":
                self.assertTrue(op["response"] is None or isinstance(op["response"], dict))

        clause_statuses = []
        for case, (case_id, suffixes) in zip(cases, self.spec["cases"]):
            expected_ids = [case_id + "." + suffix for suffix in suffixes]
            self.assertEqual([clause["id"] for clause in case["clauses"]], expected_ids)
            self.assertEqual(len(case["clauses"]), len(suffixes))
            for clause in case["clauses"]:
                clause_statuses.append(clause["status"])
                for side in ("baseline", "rust"):
                    observation = clause[side]
                    should_execute = (side == "baseline" or
                                      side == "rust" and clause["id"] not in self.spec["rust_blocked"])
                    if side == "rust" and target == "baseline":
                        should_execute = False
                    if side == "baseline" and target == "rust":
                        should_execute = False
                    if not should_execute:
                        self.assertIsNone(observation)
                        continue
                    if clause["status"] == "blocked" and side == "rust":
                        self.assertIsNone(observation)
                        continue
                    self.assertIsInstance(observation, dict)
                    self.assertTrue(observation["raw_operation_indexes"])
                    self.assertTrue(all(isinstance(i, int) and 0 <= i < len(report["operations"])
                                        for i in observation["raw_operation_indexes"]))
                    self.assertIsInstance(observation["normalized"], (dict, list, str, int, bool))
                    for index in observation["raw_operation_indexes"]:
                        operation = report["operations"][index]
                        self.assertEqual(operation["case_id"], case_id)
                        self.assertEqual(operation["target"], side)
                        if operation["kind"] == "http":
                            self.assertIn(operation["request"].get("method"),
                                          ("GET", "POST", "PATCH", "DELETE"))
                            self.assertTrue(operation["request"].get("path", "").startswith("/"))
                            if operation["response"] is not None:
                                self.assertIn(operation["response"].get("status"),
                                              (200, 204, 409))
                if clause["status"] == "blocked":
                    self.assertTrue(clause["reason"])
                else:
                    self.assertIsNone(clause["reason"])

        summary = report["summary"]["clauses"]
        self.assertEqual(sum(summary[key] for key in ("pass", "fail", "blocked")), expected_total)
        self.assertEqual(summary["pass"], clause_statuses.count("pass"))
        self.assertEqual(summary["fail"], clause_statuses.count("fail"))
        self.assertEqual(summary["blocked"], clause_statuses.count("blocked"))
        expected_exit = 1 if summary["fail"] or not all(report["cleanup"].values()) else (
            3 if summary["blocked"] else 0)
        self.assertEqual(result.returncode, expected_exit)
        self.assertEqual(report["status"], {0: "pass", 1: "fail", 3: "blocked"}[result.returncode])
        return report

    def test_describe_is_artifact_free_public_schema(self):
        result = invoke(["--describe"])
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertEqual(result.stdout.count(b"\n"), 1)
        doc = json.loads(result.stdout)
        self.assertEqual(doc["schema_version"], 1)
        self.assertEqual(doc["task"], "M0E")
        self.assertEqual(doc["requirements"], [f"M0E0{i}" for i in range(1, 8)])
        self.assertEqual(doc["baseline_commit"], COMMIT)
        self.assertEqual([case["id"] for case in doc["cases"]],
                         [case_id for case_id, _ in self.spec["cases"]])
        for described, (case_id, suffixes) in zip(doc["cases"], self.spec["cases"]):
            clauses = described["clauses"]
            self.assertEqual([clause["id"] for clause in clauses],
                             [case_id + "." + suffix for suffix in suffixes])
            self.assertTrue(all(clause["expectation"] for clause in clauses))
            self.assertTrue(all(clause["baseline"] == "execute" for clause in clauses))
        self.assertEqual(doc["exit_codes"], {"pass": 0, "fail": 1, "blocked": 3})
        rust_blocked = self.spec["rust_blocked"]
        for case in doc["cases"]:
            for clause in case["clauses"]:
                expected_reason = rust_blocked.get(
                    clause["id"], rust_blocked.get(clause["id"].rsplit(".", 1)[0] + ".*")
                )
                if expected_reason:
                    self.assertEqual(clause["rust"], {"status": "blocked", "reason": expected_reason})
                else:
                    if clause["id"] == "C09-reopen.sigkill":
                        self.assertIn(clause["rust"], (
                            {"status": "execute", "reason": None},
                            {"status": "blocked", "reason": "UNSUPPORTED_SIGKILL_PLATFORM"},
                        ))
                    else:
                        self.assertEqual(clause["rust"], {"status": "execute", "reason": None})

    def test_argument_and_input_failures_do_not_publish(self):
        output = self.tmpdir / "preserved.json"
        output.write_bytes(b"previous-report\n")
        for args in (["--unknown"], ["--target", "baseline"],
                     ["--target", "bogus", "--baseline-root", self.baseline, "--bun", self.bun],
                     ["--target", "baseline", "--baseline-root", "relative", "--bun", self.bun]):
            result = invoke([*args, "--output", output])
            self.assert_no_report(result, 2, "USAGE")
            self.assertEqual(output.read_bytes(), b"previous-report\n")
        missing = self.tmpdir / "absent-baseline"
        result = invoke(["--target", "baseline", "--baseline-root", missing,
                         "--bun", self.bun, "--output", output])
        self.assert_no_report(result, 1, "INPUT_UNAVAILABLE")
        self.assertEqual(output.read_bytes(), b"previous-report\n")
        parent_file = self.tmpdir / "not-a-directory"
        parent_file.write_bytes(b"parent-sentinel")
        failed_publish = invoke([*self.common("baseline"), "--output", parent_file / "report.json"])
        self.assert_no_report(failed_publish, 1, "OUTPUT_PUBLICATION")
        self.assertEqual(parent_file.read_bytes(), b"parent-sentinel")

    def test_clean_baseline_provenance_and_opaque_rejection_categories(self):
        args = self.common("baseline")
        result = invoke(args)
        self.validate_report(result, "baseline", [case_id for case_id, _ in self.spec["cases"]])
        variants = ((self.dirty, "BASELINE_DIRTY"),
                    (self.extra, "BASELINE_EXTRA_RUNTIME"),
                    (self.escape, "BASELINE_IMPORT_ESCAPE"))
        for root, category in variants:
            output = self.tmpdir / (category + ".json")
            output.write_bytes(b"old\n")
            rejected = invoke([*self.common("baseline", root), "--output", output])
            self.assert_no_report(rejected, 1, category)
            self.assertEqual(output.read_bytes(), b"old\n")

    def test_baseline_executes_all_public_cases_and_clauses(self):
        cases = [case_id for case_id, _ in self.spec["cases"]]
        report = self.validate_report(invoke(self.common("baseline")), "baseline", cases)
        self.assertEqual(report["summary"]["clauses"]["total"], 34)
        self.assertTrue(all(clause["baseline"] is not None
                            for case in report["cases"] for clause in case["clauses"]))
        self.assertTrue(all(clause["rust"] is None
                            for case in report["cases"] for clause in case["clauses"]))

    def test_rust_and_compare_run_full_corpus_with_supported_split(self):
        cases = [case_id for case_id, _ in self.spec["cases"]]
        rust_args = self.with_rust(self.common("rust"))
        rust_report = self.validate_report(invoke(rust_args), "rust", cases)
        self.assertFalse(any(op["target"] == "baseline" for op in rust_report["operations"]))
        blocked = [clause for case in rust_report["cases"] for clause in case["clauses"]
                   if clause["status"] == "blocked"]
        sigkill_platform_block = any(
            clause["id"] == "C09-reopen.sigkill" and
            clause["reason"] == "UNSUPPORTED_SIGKILL_PLATFORM"
            for clause in blocked
        )
        self.assertEqual(len(blocked), 14 + int(sigkill_platform_block))
        for clause in blocked:
            self.assertEqual(clause["reason"], self.spec["rust_blocked"].get(clause["id"],
                             self.spec["rust_blocked"].get(clause["id"].rsplit(".", 1)[0] + ".*")))
        executed = sum(1 for case in rust_report["cases"] for clause in case["clauses"]
                       if clause["rust"] is not None)
        self.assertEqual(executed, 20 - int(sigkill_platform_block))
        compare = invoke(self.with_rust(self.common("compare")))
        self.validate_report(compare, "compare", cases)

    def test_case_selection_and_atomic_stdout_publication(self):
        output = self.tmpdir / "one-case.json"
        args = self.common("baseline") + ["--case", "C06-cancel-batch", "--output", output]
        result = invoke(args)
        report = self.validate_report(result, "baseline", ["C06-cancel-batch"])
        self.assertEqual(len(report["cases"]), 1)
        self.assertEqual(output.read_bytes(), result.stdout)

    def test_benchmark_explicit_baseline_identity_fields(self):
        output = self.tmpdir / "benchmark-explicit.json"
        result = subprocess.run(
            [str(self.bun), "--no-env-file", str(BENCHMARK), "--baseline-root",
             str(self.baseline), "--bun", str(self.bun), "--rust-bin", str(self.rust),
             "--host", str(self.host), "--samples", "1", "--warmups", "0",
             "--output", str(output)],
            cwd=ROOT, capture_output=True, timeout=360, check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.stderr)
        report = json.loads(result.stdout)
        environment = report["environment"]
        self.assertRegex(environment["baseline_tree_sha"], r"^[0-9a-f]{40}$")
        self.assertTrue(environment["baseline_root_explicit"])
        self.assertEqual(output.read_bytes(), result.stdout)


if __name__ == "__main__":
    unittest.main()
