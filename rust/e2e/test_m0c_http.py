import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
BUN_FALLBACK = "/home/btnt51/.bun/bin/bun"
SCRIPT = REPO / "rust/tools/reconcile-http.ts"
SUMMARY = {
    "openapi_operations": 136,
    "openapi_paths": 113,
    "audit_declared_endpoints": 139,
    "audit_rows": 140,
    "audit_route_rows": 136,
    "audit_non_route_rows": 4,
    "matched": 134,
    "openapi_only": 2,
    "audit_only": 2,
}


def run_cli(*args, cwd=None, bun=None):
    configured_bun = bun if bun is not None else os.environ.get("OPENCODE_BUN", BUN_FALLBACK)
    return subprocess.run(
        [configured_bun, "--no-env-file", str(SCRIPT), *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "NO_COLOR": "1"},
    )


class ReconcileHttpTests(unittest.TestCase):
    def test_artifact_contract_and_deterministic_stdout(self):
        first = run_cli("--stdout", cwd=REPO)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stderr, "")
        self.assertTrue(first.stdout.endswith("\n"))
        self.assertEqual(first.stdout, json.dumps(json.loads(first.stdout), indent=2, ensure_ascii=False) + "\n")
        artifact = json.loads(first.stdout)
        self.assertTrue(
            {
                "schema_version", "baseline", "sources", "summary", "matched",
                "openapi_only", "audit_only", "audit_non_routes", "limitations",
            } <= set(artifact)
        )
        self.assertEqual(artifact["schema_version"], 1)
        self.assertEqual(artifact["baseline"], {"commit": "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"})
        self.assertIn("commit", artifact["baseline"])
        self.assertEqual(
            {key: artifact["summary"][key] for key in SUMMARY},
            SUMMARY,
        )
        self.assertEqual(len(artifact["sources"]), 2)
        self.assertEqual(len(artifact["matched"]), 134)
        self.assertEqual(len(artifact["openapi_only"]), 2)
        self.assertEqual(len(artifact["audit_only"]), 2)
        self.assertEqual(len(artifact["audit_non_routes"]), 4)
        self.assertEqual(
            {source["path"] for source in artifact["sources"]},
            {"packages/protocol/openapi.json", "V2_HTTP_API_AUDIT.md"},
        )
        for source in artifact["sources"]:
            self.assertTrue({"path", "blob"} <= set(source))
            self.assertRegex(source["blob"], r"^[0-9a-f]{40}$")

        for key in ("matched", "openapi_only", "audit_only"):
            rows = artifact[key]
            required = {"method", "path", "operation_id"}
            if key != "openapi_only":
                required |= {"audit_label", "decision"}
            for row in rows:
                self.assertTrue(required <= set(row))
            self.assertEqual(
                rows,
                sorted(rows, key=lambda row: (row["method"], row["path"], row["operation_id"])),
            )
        self.assertEqual(
            {(row["method"], row["path"], row["operation_id"]) for row in artifact["openapi_only"]},
            {
                ("POST", "/api/experimental/fs/write", "experimental.fs.write"),
                ("POST", "/api/location/reload", "location.reload"),
            },
        )
        self.assertEqual(
            {(row["method"], row["path"], row["operation_id"]) for row in artifact["audit_only"]},
            {
                ("GET", "/api/config/preferences", "config.preferences"),
                ("PATCH", "/api/config/preferences", "config.updatePreferences"),
            },
        )
        self.assertEqual(
            [(row["audit_label"], row["decision"]) for row in artifact["audit_non_routes"]],
            [(label, "Remove") for label in ("086", "091", "101", "136")],
        )
        self.assertTrue(all(row["notes"] for row in artifact["audit_non_routes"]))
        self.assertTrue(all({"audit_label", "decision", "notes"} <= set(row) for row in artifact["audit_non_routes"]))
        self.assertTrue(artifact["limitations"])
        self.assertTrue(all(isinstance(item, str) and item for item in artifact["limitations"]))
        limitations = " ".join(artifact["limitations"]).lower()
        for concept in ("declared", "assembled", "live", "consumer", "rust", "parity", "full m0", "open"):
            self.assertIn(concept, limitations)
        for row in artifact["matched"]:
            self.assertTrue(row["audit_label"])
            self.assertTrue(row["decision"])

        with tempfile.TemporaryDirectory(prefix="m0c cwd ") as temporary:
            second = run_cli("--stdout", cwd=temporary)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(second.stdout, first.stdout)

    def test_output_check_and_drift_behavior(self):
        with tempfile.TemporaryDirectory(prefix="m0c output ") as temporary:
            output = Path(temporary) / "baseline with spaces.json"
            generated = run_cli("--output", output, cwd=temporary)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            self.assertEqual(generated.stdout, "")
            self.assertEqual(generated.stderr, "")
            original = output.read_bytes()
            timestamp = output.stat().st_mtime_ns

            checked = run_cli("--output", output, "--check", cwd=temporary)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertEqual(checked.stdout, "")
            self.assertEqual(checked.stderr, "")
            self.assertEqual(output.read_bytes(), original)
            self.assertEqual(output.stat().st_mtime_ns, timestamp)

            output.write_text("drift\n")
            drift = run_cli("--output", output, "--check", cwd=temporary)
            self.assertEqual(drift.returncode, 1)
            self.assertEqual(drift.stdout, "")
            self.assertTrue(drift.stderr.strip())
            self.assertEqual(output.read_text(), "drift\n")

            output.unlink()
            missing = run_cli("--output", output, "--check", cwd=temporary)
            self.assertEqual(missing.returncode, 1)
            self.assertEqual(missing.stdout, "")
            self.assertTrue(missing.stderr.strip())
            self.assertFalse(output.exists())

    def test_argument_errors_do_not_write_or_print(self):
        with tempfile.TemporaryDirectory(prefix="m0c args ") as temporary:
            output = Path(temporary) / "untouched.json"
            invalid = (
                ("--unknown",),
                ("--stdout", "--check"),
                ("--output",),
                ("--output", "relative.json"),
                ("--check", "--check"),
                ("--stdout", "--stdout"),
                ("--output", output, "--output", output),
            )
            for args in invalid:
                with self.subTest(args=args):
                    result = run_cli(*args, cwd=temporary)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertTrue(result.stderr.strip())
                    self.assertFalse(output.exists())

    def test_failed_output_preserves_existing_destination(self):
        with tempfile.TemporaryDirectory(prefix="m0c failed output ") as temporary:
            destination = Path(temporary) / "existing.json"
            destination.write_bytes(b"keep this content\n")
            before = destination.read_bytes()
            # A directory cannot be replaced by the generated artifact.
            result = run_cli("--output", destination / "child.json", cwd=temporary)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr.strip())
            self.assertEqual(destination.read_bytes(), before)

    def test_invalid_configured_bun_does_not_fall_back(self):
        with tempfile.TemporaryDirectory(prefix="m0c invalid bun ") as temporary:
            missing_bun = str(Path(temporary) / "missing-bun")
            with self.assertRaises(FileNotFoundError):
                run_cli("--stdout", cwd=temporary, bun=missing_bun)


if __name__ == "__main__":
    unittest.main()
