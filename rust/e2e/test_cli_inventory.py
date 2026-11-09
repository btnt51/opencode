import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
FIXTURE = Path(os.environ.get("OPENCODE_RUST_FIXTURE", ROOT / "fixtures" / "inventory.json"))
BIN = Path(os.environ["OPENCODE_RUST_BIN"]).resolve()
BASELINE = b'{"commit":"3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a","version":"2.0.16","package_manager":"bun@1.4.2"}\n'


def invoke(*args, cwd=None, env=None):
    return subprocess.run(
        [str(BIN), *args],
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


class InventoryCliTests(unittest.TestCase):
    def test_inventory_matches_immutable_fixture_exactly(self):
        result = invoke("inventory")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, FIXTURE.read_bytes())
        self.assertEqual(result.stderr, b"")

    def test_baseline_exact_bytes(self):
        result = invoke("baseline")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, BASELINE)
        self.assertEqual(result.stderr, b"")

    def test_public_inventory_coverage_is_present(self):
        inventory = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(inventory["schema_version"], 1)
        self.assertEqual(inventory["baseline"], {
            "commit": "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
            "version": "2.0.16",
            "package_manager": "bun@1.4.2",
        })
        self.assertEqual(len(inventory["packages"]), 41)
        self.assertEqual([p["path"] for p in inventory["packages"]], sorted(p["path"] for p in inventory["packages"]))
        packages = {p["name"]: p for p in inventory["packages"]}
        for name in ("@opencode/ai", "@opencode/core", "@opencode/plugin", "@opencode/sdk"):
            self.assertIn(name, packages)
        self.assertTrue({".", "./effect", "./host", "./tui"}.issubset(packages["@opencode/plugin"]["exports"]))
        self.assertEqual(inventory["http"]["kind"], "declaration_inventory")
        self.assertEqual(len(inventory["http"]["endpoints"]), 136)
        self.assertEqual(inventory["http"]["unresolved"], [])
        endpoints = inventory["http"]["endpoints"]
        self.assertTrue(all(set(endpoint) == {
            "method", "name", "path", "operation_id", "source", "operation_identity",
        } for endpoint in endpoints))
        self.assertTrue(all(set(endpoint["operation_identity"]) == {"id", "origin", "group"}
                            for endpoint in endpoints))
        explicit = [endpoint for endpoint in endpoints if endpoint["operation_identity"]["origin"] == "explicit"]
        grouped = [endpoint for endpoint in endpoints if endpoint["operation_identity"]["origin"] == "group_endpoint"]
        self.assertEqual(len(explicit), 126)
        self.assertEqual(len(grouped), 10)
        for endpoint in explicit:
            self.assertIsNotNone(endpoint["operation_id"])
            self.assertEqual(endpoint["operation_identity"], {
                "id": endpoint["operation_id"], "origin": "explicit", "group": None,
            })
        group_suffixes = {
            "persistentPty.read", "persistentPty.list", "persistentPty.create",
            "persistentPty.shutdown", "persistentPty.handoff", "persistentPty.get",
            "persistentPty.update", "persistentPty.snapshot", "persistentPty.remove",
            "persistentPty.connectToken",
        }
        self.assertEqual({endpoint["name"] for endpoint in grouped}, group_suffixes)
        for endpoint in grouped:
            self.assertIsNone(endpoint["operation_id"])
            self.assertEqual(endpoint["operation_identity"], {
                "id": f"server.experimental.{endpoint['name']}",
                "origin": "group_endpoint", "group": "server.experimental",
            })
        project_worktree = {
            ("project.list", "GET", "/api/project", "project.list"),
            ("project.update", "PATCH", "/api/project/:projectID", "project.update"),
            ("worktree.list", "GET", "/api/worktree", "worktree.list"),
            ("worktree.create", "POST", "/api/worktree", "worktree.create"),
            ("worktree.remove", "DELETE", "/api/worktree", "worktree.remove"),
            ("worktree.refresh", "POST", "/api/worktree/refresh", "worktree.refresh"),
        }
        self.assertTrue(project_worktree.issubset({
            (endpoint["name"], endpoint["method"], endpoint["path"], endpoint["operation_identity"]["id"])
            for endpoint in endpoints
        }))
        self.assertTrue(any(
            endpoint["method"] == "GET"
            and endpoint["name"] == "server.info"
            and endpoint["path"] == "/api/info"
            and endpoint["operation_id"] == "server.info"
            for endpoint in inventory["http"]["endpoints"]
        ))
        self.assertEqual(len(inventory["cli"]["commands"]), 38)
        self.assertEqual(inventory["cli"]["commands"], sorted(set(inventory["cli"]["commands"])))
        for name in ("run", "serve", "service", "plugin"):
            self.assertIn(name, inventory["cli"]["commands"])
        self.assertEqual(len(inventory["release_targets"]), 12)
        self.assertEqual(len(inventory["evidence"]), 30)
        self.assertTrue({"session", "storage", "plugin", "security", "checks"}.issubset(
            {item["category"] for item in inventory["evidence"]}
        ))
        self.assertTrue(inventory["pending_m1"])

    def test_fixture_endpoints_use_canonical_order_and_key_order(self):
        inventory = json.loads(FIXTURE.read_text(encoding="utf-8"))
        endpoints = inventory["http"]["endpoints"]
        self.assertEqual(endpoints, sorted(endpoints, key=lambda endpoint: (
            endpoint["path"], endpoint["method"], endpoint["name"],
            endpoint["source"]["path"], endpoint["source"]["line"],
        )))
        for endpoint in endpoints:
            self.assertEqual(list(endpoint), [
                "method", "name", "path", "operation_id", "operation_identity", "source",
            ])
            self.assertEqual(list(endpoint["operation_identity"]), ["id", "origin", "group"])
            self.assertEqual(list(endpoint["source"]), ["path", "line"])

    def test_help_and_version(self):
        help_result = invoke("--help")
        self.assertEqual(help_result.returncode, 0)
        self.assertIn(b"inventory", help_result.stdout)
        self.assertIn(b"baseline", help_result.stdout)
        self.assertEqual(help_result.stderr, b"")

        version_result = invoke("--version")
        self.assertEqual(version_result.returncode, 0)
        self.assertIn(b"opencode-rust", version_result.stdout)
        self.assertEqual(version_result.stderr, b"")

    def test_invalid_argument_forms_have_public_error_shape(self):
        for args in ((), ("unknown",), ("inventory", "extra")):
            with self.subTest(args=args):
                result = invoke(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                lines = result.stderr.splitlines()
                self.assertEqual(len(lines), 1)
                self.assertTrue(lines[0].startswith(b"error: "))

    def test_inventory_and_baseline_work_offline_outside_repository(self):
        env = dict(os.environ)
        env["PATH"] = ""
        with tempfile.TemporaryDirectory() as directory:
            inventory = invoke("inventory", cwd=directory, env=env)
            baseline = invoke("baseline", cwd=directory, env=env)
        self.assertEqual(inventory.returncode, 0)
        self.assertEqual(inventory.stdout, FIXTURE.read_bytes())
        self.assertEqual(inventory.stderr, b"")
        self.assertEqual(baseline.returncode, 0)
        self.assertEqual(baseline.stdout, BASELINE)
        self.assertEqual(baseline.stderr, b"")


if __name__ == "__main__":
    unittest.main()
