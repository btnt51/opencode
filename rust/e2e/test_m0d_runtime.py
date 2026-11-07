import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "rust" / "tools" / "probe-http-runtime.ts"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
EXPECTED_OPERATIONS = 136
EXPECTED_PATHS = 113
REQUIRED_ROUTES = {
    ("POST", "/api/experimental/fs/write", "experimental.fs.write"),
    ("POST", "/api/location/reload", "location.reload"),
    ("GET", "/api/pty/{ptyID}/connect", "pty.connect"),
    (
        "GET",
        "/api/experimental/persistent-pty/{ptyID}/connect",
        "persistentPty.connect",
    ),
}


def bun_executable():
    configured = os.environ.get("OPENCODE_BUN")
    if configured:
        path = Path(configured)
        if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
            raise AssertionError("configured OPENCODE_BUN must be an executable absolute path")
        return str(path)

    discovered = shutil.which("bun")
    if discovered:
        return discovered
    local = Path.home() / ".bun" / "bin" / "bun"
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    raise AssertionError("Bun executable was not found")


def isolated_environment(root):
    env = os.environ.copy()
    for key, name in (
        ("XDG_CONFIG_HOME", "config"),
        ("XDG_DATA_HOME", "data"),
        ("XDG_CACHE_HOME", "cache"),
        ("TMPDIR", "tmp"),
    ):
        path = root / name
        path.mkdir()
        env[key] = str(path)
    return env


def invoke(args, cwd):
    with tempfile.TemporaryDirectory(prefix="m0d-http-probe-") as temp:
        root = Path(temp)
        env = isolated_environment(root)
        result = subprocess.run(
            [bun_executable(), "--no-env-file", str(SCRIPT), *args],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=150,
            check=False,
        )
        return result, temp


class M0DRuntimeProbeTest(unittest.TestCase):
    def test_run_reports_pinned_runtime_and_auth_boundary_from_two_working_directories(self):
        with tempfile.TemporaryDirectory(prefix="m0d-unrelated-cwd-") as unrelated:
            for cwd in (REPO / "rust", Path(unrelated)):
                with self.subTest(cwd="rust" if cwd == REPO / "rust" else "unrelated"):
                    result, temp = invoke(["--run"], cwd)
                    self.assertEqual(result.returncode, 0, "probe command must succeed")
                    self.assertTrue(result.stdout.endswith("\n"), "JSON report must end in LF")
                    self.assertEqual(result.stdout.count("\n"), 1, "stdout must contain one JSON line")
                    report = json.loads(result.stdout)
                    self.assertEqual(
                        set(report),
                        {
                            "schema_version",
                            "baseline",
                            "status",
                            "runtime",
                            "differences",
                            "route_auth",
                            "checks",
                            "cleanup",
                            "limitations",
                        },
                    )
                    self.assertEqual(report["schema_version"], 1)
                    self.assertEqual(report["baseline"], {"commit": BASELINE})
                    self.assertEqual(report["status"], "pass")

                    runtime = report["runtime"]
                    self.assertEqual(runtime["operations"], EXPECTED_OPERATIONS)
                    self.assertEqual(runtime["paths"], EXPECTED_PATHS)
                    routes = runtime["routes"]
                    self.assertEqual(len(routes), EXPECTED_OPERATIONS)
                    tuples = [(route["method"], route["path"], route["operation_id"]) for route in routes]
                    self.assertEqual(tuples, sorted(tuples))
                    self.assertEqual(len(tuples), len(set(tuples)))
                    self.assertTrue(REQUIRED_ROUTES.issubset(set(tuples)))
                    for route in routes:
                        self.assertEqual(set(route), {"method", "path", "operation_id"})

                    self.assertEqual(
                        report["differences"], {"baseline_only": [], "runtime_only": []}
                    )
                    self.assertEqual(
                        report["route_auth"],
                        {
                            "checked": EXPECTED_OPERATIONS,
                            "unauthorized": EXPECTED_OPERATIONS,
                            "unknown_status": 404,
                            "qualified": True,
                        },
                    )
                    checks = {item["name"]: item for item in report["checks"]}
                    self.assertEqual(set(checks), {"info", "unknown_authenticated", "event"})
                    self.assertEqual(
                        {name: item["status"] for name, item in checks.items()},
                        {"info": "pass", "unknown_authenticated": "pass", "event": "pass"},
                    )
                    self.assertEqual(
                        {name: item["http_status"] for name, item in checks.items()},
                        {"info": 200, "unknown_authenticated": 404, "event": 200},
                    )
                    self.assertEqual(report["cleanup"], {"scope_closed": True, "temp_removed": True})
                    self.assertIsInstance(report["limitations"], list)
                    limitations = " ".join(report["limitations"]).lower()
                    for phrase in (
                        "auth",
                        "domain semantics",
                        "websocket",
                        "consumers",
                        "rust parity",
                        "full m0",
                    ):
                        self.assertIn(phrase, limitations)
                    self.assertTrue(
                        all(isinstance(item, str) and item for item in report["limitations"])
                    )
                    self.assertNotIn(temp, result.stdout)
                    self.assertNotIn("server.connected", result.stdout)

    def test_invalid_arguments_exit_two_without_stdout(self):
        invalid_arguments = ([], ["--unknown"], ["--run", "--run"])
        for args in invalid_arguments:
            with self.subTest(args=args):
                result, _ = invoke(args, REPO / "rust")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.strip(), "argument errors should explain usage")
                self.assertLessEqual(len(result.stderr), 1000, "argument diagnostic should be concise")


if __name__ == "__main__":
    unittest.main()
