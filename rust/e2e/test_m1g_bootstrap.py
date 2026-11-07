import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[2]
BOOTSTRAP = REPOSITORY / "rust" / "tools" / "bootstrap.ts"
BUN = os.environ.get("OPENCODE_BUN", shutil.which("bun") or "bun")


class BootstrapContractTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "tree"
        for relative in (
            "packages/sdk/node_modules/effect",
            "packages/plugin/node_modules/zod",
            "rust/legacy-plugin",
        ):
            (self.root / relative).mkdir(parents=True)

    def tearDown(self):
        self.temporary.cleanup()

    def run_cli(self, *arguments):
        return subprocess.run(
            [BUN, "run", str(BOOTSTRAP), *arguments, "--root", str(self.root)],
            cwd=REPOSITORY,
            capture_output=True,
            text=True,
            check=False,
        )

    def links(self):
        return (
            self.root / "rust/e2e/fixtures/node_modules/effect",
            self.root / "rust/e2e/fixtures/m1d/node_modules/@opencode-ai/plugin",
            self.root / "rust/e2e/fixtures/m1e/node_modules/@opencode-ai/plugin",
            self.root / "rust/e2e/fixtures/m1f/node_modules/@opencode-ai/plugin",
            self.root / "rust/legacy-plugin/node_modules/zod",
        )

    def assert_links_resolve(self):
        expected = (
            self.root / "packages/sdk/node_modules/effect",
            self.root / "rust/legacy-plugin",
            self.root / "rust/legacy-plugin",
            self.root / "rust/legacy-plugin",
            self.root / "packages/plugin/node_modules/zod",
        )
        for link, target in zip(self.links(), expected):
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), target.resolve())

    def test_normal_setup_is_idempotent_and_links_relocate(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), '{"ok":true,"changed":5}')
        self.assert_links_resolve()

        repeated = self.run_cli()
        self.assertEqual(repeated.returncode, 0)
        self.assertEqual(repeated.stdout.strip(), '{"ok":true,"changed":0}')

        relocated = Path(self.temporary.name) / "relocated"
        self.root.rename(relocated)
        self.root = relocated
        self.assert_links_resolve()

    def test_check_mode_reports_success_without_writing(self):
        self.assertEqual(self.run_cli().returncode, 0)
        before = tuple((path, os.readlink(path)) for path in self.links())
        result = self.run_cli("--check")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(tuple((path, os.readlink(path)) for path in self.links()), before)

    def test_check_mode_fails_for_missing_or_wrong_link_without_changes(self):
        self.assertEqual(self.run_cli().returncode, 0)
        missing = self.links()[0]
        missing.unlink()
        before = tuple((path, path.is_symlink(), os.readlink(path) if path.is_symlink() else None) for path in self.links())
        result = self.run_cli("--check")
        self.assertEqual(result.returncode, 1)
        after = tuple((path, path.is_symlink(), os.readlink(path) if path.is_symlink() else None) for path in self.links())
        self.assertEqual(after, before)

        missing.parent.mkdir(parents=True, exist_ok=True)
        missing.symlink_to(self.root / "rust/legacy-plugin")
        before = tuple((path, path.is_symlink(), os.readlink(path) if path.is_symlink() else None) for path in self.links())
        result = self.run_cli("--check")
        self.assertEqual(result.returncode, 1)
        after = tuple((path, path.is_symlink(), os.readlink(path) if path.is_symlink() else None) for path in self.links())
        self.assertEqual(after, before)

    def test_prerequisite_and_conflict_failures_do_not_partially_provision(self):
        (self.root / "packages/plugin/node_modules/zod").rmdir()
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stderr.strip())
        self.assertFalse(any(os.path.lexists(path) for path in self.links()))

        (self.root / "packages/plugin/node_modules/zod").mkdir()
        conflict = self.links()[2]
        conflict.parent.mkdir(parents=True)
        conflict.write_text("keep", encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stderr.strip())
        self.assertEqual(conflict.read_text(encoding="utf-8"), "keep")
        self.assertFalse(any(os.path.lexists(path) for path in self.links() if path != conflict))

    def test_argument_errors_have_exit_two_and_no_stdout(self):
        cases = (
            ("--unknown",),
            ("--check", "--check"),
            ("--root",),
            ("--root", "relative"),
        )
        for arguments in cases:
            with self.subTest(arguments=arguments):
                result = subprocess.run(
                    [BUN, "run", str(BOOTSTRAP), *arguments],
                    cwd=REPOSITORY,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.strip())


if __name__ == "__main__":
    unittest.main()
