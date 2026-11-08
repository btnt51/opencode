import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUST_DIR = ROOT / "rust"
BUN = Path(os.environ["OPENCODE_BUN"])
RUST = Path(os.environ["OPENCODE_RUST_BIN"])
HOST = Path(os.environ["OPENCODE_BRIDGE_HOST"])
GENERATOR = RUST_DIR / "tools" / "generate-behavior.ts"
BENCHMARK = RUST_DIR / "tools" / "benchmark-baseline.ts"
SCHEMA = ROOT / "specs" / "rust-m0b-public-schema.md"
MANIFEST_PATH = ROOT / "specs" / "rust-m0b-public-methods.json"
COMMIT = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"


def invoke(args, timeout=360):
    return subprocess.run(
        [str(BUN), "--no-env-file", *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


class M0BBaseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path in (GENERATOR, BENCHMARK, SCHEMA, MANIFEST_PATH):
            if not path.is_file():
                raise AssertionError("required public test input path is unavailable")
        cls.tmp = tempfile.TemporaryDirectory(prefix="m0b-public-")
        cls.tmpdir = Path(cls.tmp.name)
        cls.registry_result = invoke([GENERATOR, "--stdout"])
        if cls.registry_result.returncode != 0 or not cls.registry_result.stdout:
            raise AssertionError("generator public stdout operation did not succeed")
        cls.registry = json.loads(cls.registry_result.stdout)
        cls.manifest = json.loads(MANIFEST_PATH.read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_registry_schema_and_independent_callable_manifest(self):
        result = self.registry_result
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertFalse(result.stderr)
        doc = self.registry
        self.assertEqual(doc["schema_version"], 1)
        self.assertEqual(doc["baseline"], {
            "commit": COMMIT, "version": "2.0.16", "package_manager": "bun@1.4.2"
        })
        features = doc["features"]
        ids = [x["id"] for x in features]
        self.assertEqual(ids, sorted(set(ids)))
        self.assertEqual(doc["summary"]["features_total"], len(features))
        self.assertEqual(doc["summary"]["unresolved_total"], len(doc["unresolved"]))
        kinds = {"method", "value", "editor", "registration", "declaration", "opaque"}
        statuses = {"planned", "referenced_unrun", "qualified", "blocked"}
        targets = {"baseline_ts", "rust_bridge"}
        unresolved_keys = set()
        for item in doc["unresolved"]:
            unresolved_keys.add((item["feature_id"], item["field"]))
            self.assertTrue(all(item[k] for k in ("feature_id", "field", "reason", "owner", "stage")))
        for feature in features:
            self.assertTrue(all(feature[k] for k in ("id", "family", "path")))
            self.assertIn(feature["kind"], kinds)
            self.assertIsInstance(feature["signatures"], list)
            self.assertIsInstance(feature["type_refs"], list)
            source = feature["source"]
            self.assertTrue(source["path"])
            self.assertTrue(source["line"] is None or (isinstance(source["line"], int) and source["line"] > 0))
            self.assertTrue(source["blob"] is None or source["blob"])
            self.assertTrue(all(feature["owner"][k] for k in ("current", "target", "stage")))
            self.assertTrue(feature["scenario"]["id"] and feature["scenario"]["description"])
            for field in ("side_effects", "errors", "ordering", "lifecycle"):
                semantic = feature["semantics"][field]
                if semantic["status"] == "documented":
                    self.assertTrue(semantic["text"] and semantic["refs"])
                else:
                    self.assertEqual(semantic["status"], "unresolved")
                    self.assertTrue(all(semantic[k] for k in ("reason", "owner", "stage")))
                    self.assertIn((feature["id"], field), unresolved_keys)
            for qualification in feature["qualification"]:
                self.assertIn(qualification["target"], targets)
                self.assertIn(qualification["status"], statuses)
                self.assertTrue(qualification["scenario"])
                if qualification["status"] == "qualified":
                    self.assertTrue(qualification["report"] and qualification["refs"])
                if qualification["status"] == "referenced_unrun":
                    self.assertNotEqual(qualification["status"], "qualified")
        summary = doc["summary"]
        self.assertEqual(summary["by_family"], dict(sorted({k: sum(x["family"] == k for x in features) for k in {x["family"] for x in features}}.items())))
        self.assertEqual(summary["by_kind"], {k: sum(x["kind"] == k for x in features) for k in sorted(kinds)})
        for target in targets:
            counts = {s: sum(q["target"] == target and q["status"] == s for x in features for q in x["qualification"]) for s in sorted(statuses)}
            self.assertEqual(summary["qualification_counts"][target], counts)

        # Manifest IDs are opaque; compare only the contract's family/path pairs.
        actual = {(x["family"], x["path"]) for x in features}
        for family in ("promise", "effect"):
            for group, members in self.manifest["server_callable_groups"].items():
                expected_paths = {group if member == "$call" else f"{group}.{member}" for member in members}
                self.assertTrue({(family, path) for path in expected_paths}.issubset(actual), "server callable manifest has missing public members")
        for group, members in self.manifest["tui_callable_groups"].items():
            expected_paths = {group if member == "$call" else f"{group}.{member}" for member in members}
            self.assertTrue({("tui", path) for path in expected_paths}.issubset(actual), "TUI callable manifest has missing public members")
        required = ("agent.get", "agent.list", "agent.reload", "agent.transform", "storage.get", "storage.set", "storage.remove", "storage.scan", "generate.text", "experimental.terminal.read", "rpc.register", "integration.connection.resolve", "integration.oauth.complete", "vcs.branch.list", "session.prompt", "session.interrupt", "session.wait")
        for family in ("promise", "effect"):
            self.assertTrue({(family, path) for path in required}.issubset(actual))
        self.assertTrue({("tui", path) for path in ("keymap.layer", "ui.slot")}.issubset(actual))
        editor_groups = self.manifest["editor_callable_groups_both_server_families"]
        for family in ("promise", "effect"):
            self.assertGreaterEqual(sum(x["family"] == family and x["kind"] == "editor" for x in features), len(editor_groups))
        self.assertGreaterEqual(sum(x["kind"] == "registration" for x in features), len(self.manifest["registration_operations"]) * 2)

    def test_stdout_is_deterministic(self):
        second = invoke([GENERATOR, "--stdout"])
        self.assertEqual(second.returncode, 0)
        self.assertEqual(second.stdout, self.registry_result.stdout)

    def test_generator_output_check_drift_and_argument_errors(self):
        output = self.tmpdir / "registry.json"
        generated = invoke([GENERATOR, "--output", output])
        self.assertEqual(generated.returncode, 0)
        canonical = output.read_bytes()
        checked = invoke([GENERATOR, "--check", "--output", output])
        self.assertEqual((checked.returncode, checked.stdout, checked.stderr), (0, b"", b""))
        self.assertEqual(output.read_bytes(), canonical)
        output.write_bytes(canonical + b" ")
        drift = invoke([GENERATOR, "--check", "--output", output])
        self.assertEqual(drift.returncode, 1)
        self.assertEqual(output.read_bytes(), canonical + b" ")
        missing = self.tmpdir / "missing.json"
        absent = invoke([GENERATOR, "--check", "--output", missing])
        self.assertEqual(absent.returncode, 1)
        self.assertFalse(missing.exists())
        parent_file = self.tmpdir / "not-a-directory"
        parent_file.write_bytes(b"parent-sentinel")
        failed_write = invoke([GENERATOR, "--output", parent_file / "registry.json"])
        self.assertEqual(failed_write.returncode, 1)
        self.assertEqual(failed_write.stdout, b"")
        self.assertTrue(failed_write.stderr)
        self.assertEqual(parent_file.read_bytes(), b"parent-sentinel")
        for args in (["--stdout", "--output", output], ["--stdout", "--check"], ["--output", output, "--output", output], ["--unknown"], ["--output", "relative.json"]):
            failed = invoke([GENERATOR, *args])
            self.assertEqual(failed.returncode, 2)
            self.assertEqual(failed.stdout, b"")
            self.assertTrue(failed.stderr)

    def test_default_artifact_check_is_read_only(self):
        canonical = RUST_DIR / "baseline.behavior.json"
        before = canonical.read_bytes()
        result = invoke([GENERATOR, "--check"])
        self.assertEqual(result.returncode, 0)
        self.assertEqual((result.stdout, result.stderr), (b"", b""))
        self.assertEqual(canonical.read_bytes(), before)

    def test_benchmark_real_single_sample_public_report(self):
        output = self.tmpdir / "benchmark.json"
        args = [BENCHMARK, "--baseline-root", Path(os.environ["OPENCODE_BASELINE_ROOT"]), "--bun", BUN, "--rust-bin", RUST, "--host", HOST, "--samples", "1", "--warmups", "0", "--output", output]
        result = invoke(args, timeout=360)
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["baseline"], self.registry["baseline"])
        self.assertEqual((report["samples"], report["warmups"]), (1, 0))
        self.assertEqual(report["environment"]["source_identity"], "verified_pinned_workspace")
        self.assertEqual(report["environment"]["clock"], "performance.now")
        for key in ("platform", "arch", "bun_version", "rust_cli_version"):
            self.assertTrue(report["environment"][key])
        for key in ("bun_lock_sha256", "cargo_lock_sha256"):
            self.assertRegex(report["environment"][key], r"^[0-9a-f]{64}$")
        lanes = {lane["id"]: lane for lane in report["lanes"]}
        expected_lanes = {"ts_cli_version", "rust_cli_version", "ts_sdk_agent_list", "rust_bridge_agent_list"}
        self.assertEqual(set(lanes), expected_lanes)
        for lane in lanes.values():
            self.assertEqual(lane["status"], "pass")
            self.assertEqual(len(lane["samples"]), 1)
            sample = lane["samples"][0]
            self.assertEqual(sample["index"], 0)
            self.assertEqual(sample["exit_code"], 0)
            self.assertTrue(math.isfinite(sample["total_ms"]) and sample["total_ms"] >= 0)
            if "agent" in lane["id"]:
                for key in ("open_ms", "list_ms", "close_ms"):
                    self.assertTrue(math.isfinite(sample[key]) and sample[key] >= 0)
                self.assertIsInstance(sample["agent_count"], int)
                self.assertGreaterEqual(sample["agent_count"], 0)
            else:
                self.assertTrue(sample["version_output"])
            totals = lane["totals"]
            self.assertEqual(totals, {k: sample["total_ms"] for k in ("min_ms", "median_ms", "p95_ms", "max_ms")})
        self.assertEqual(output.read_bytes(), result.stdout)

    def test_benchmark_invalid_arguments_fail_before_output_change(self):
        output = self.tmpdir / "preserve.json"
        output.write_bytes(b"previous-result\n")
        base = [BENCHMARK, "--bun", BUN, "--rust-bin", RUST, "--host", HOST, "--output", output]
        matrix = [base + ["--samples", "0"], base + ["--warmups", "4"], base + ["--samples", "1", "--samples", "2"], [BENCHMARK, "--bun", BUN, "--rust-bin", RUST, "--host", HOST, "--samples"]]
        for args in matrix:
            result = invoke(args)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr)
            self.assertEqual(output.read_bytes(), b"previous-result\n")

    def test_benchmark_missing_rust_executable_preserves_output(self):
        output = self.tmpdir / "failed-lane.json"
        output.write_bytes(b"previous-result\n")
        absent_rust = self.tmpdir / "absent-rust-binary"
        result = invoke([BENCHMARK, "--bun", BUN, "--rust-bin", absent_rust, "--host", HOST, "--samples", "1", "--warmups", "0", "--output", output], timeout=120)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr)
        self.assertEqual(output.read_bytes(), b"previous-result\n")


if __name__ == "__main__":
    unittest.main()
