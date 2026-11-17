import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from launcher import cleanup_root, run_case, supervised_cleanup


class CleanupContract(unittest.TestCase):
    def test_removes_allocated_root_and_preserves_prior_cleanup_error(self):
        with tempfile.TemporaryDirectory(prefix="local-discovery-cleanup-") as parent:
            root = Path(parent) / "allocated"
            root.mkdir()
            (root / "fixture").write_text("temporary", encoding="utf-8")
            prior_error = None
            try:
                (root / "missing").unlink()
            except FileNotFoundError as error:
                prior_error = f"{type(error).__name__}: {error}"

            result = cleanup_root(root, prior_error)

            self.assertTrue(result["allocated"])
            self.assertTrue(result["removed"])
            self.assertIn("FileNotFoundError", result["cleanup_error"])
            self.assertFalse(root.exists())

    def test_reports_unallocated_root_as_not_removed(self):
        with tempfile.TemporaryDirectory(prefix="local-discovery-unallocated-") as parent:
            root = Path(parent) / "never-allocated"

            result = cleanup_root(root)

            self.assertFalse(result["allocated"])
            self.assertFalse(result["removed"])
            self.assertIsNone(result["cleanup_error"])

    def test_expired_absolute_deadline_retains_allocated_root(self):
        with tempfile.TemporaryDirectory(prefix="local-discovery-deadline-") as parent:
            root = Path(parent) / "allocated"
            root.mkdir()
            fixture = root / "fixture"
            fixture.write_text("temporary", encoding="utf-8")

            result = supervised_cleanup(root, deadline=time.monotonic() - 1)

            self.assertIsNotNone(result["cleanup_error"])
            self.assertTrue(result["allocated"])
            self.assertFalse(result["removed"])
            self.assertTrue(root.is_dir())
            self.assertTrue(fixture.is_file())
            self.assertIsNone(result["remover"])

            cleanup = supervised_cleanup(root, deadline=time.monotonic() + 5)
            self.assertTrue(cleanup["allocated"])
            self.assertTrue(cleanup["removed"])
            self.assertTrue(cleanup["remover"]["reaped"])

    def test_cleanup_only_rejects_mixed_mode_without_deleting_root(self):
        with tempfile.TemporaryDirectory(prefix="local-discovery-mode-") as parent:
            root = Path(parent) / "allocated"
            root.mkdir()
            command = [sys.executable, str(Path(__file__).with_name("launcher.py")), "--remove-root", str(root), "--attempt6"]

            result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=10)

            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(root.is_dir())
            self.assertTrue(cleanup_root(root)["removed"])

    def test_run_case_setup_collision_records_zero_children_and_removes_root(self):
        with tempfile.TemporaryDirectory(prefix="local-discovery-evidence-") as evidence_dir:
            root = Path(tempfile.mkdtemp(prefix="opencode-local-collision-", dir="/tmp"))
            collision = root / "LOCAL_SUCCESS"
            collision.write_text("protected", encoding="utf-8")
            sentinel = Path(evidence_dir) / "child-ran"
            child_script = "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('ran')"

            result = run_case(Path(evidence_dir), "LOCAL_SUCCESS", time.monotonic() + 10, 1, owned_root=root, child_argv=[sys.executable, "-c", child_script, str(sentinel)])

            self.assertEqual(result["childrenStarted"], 0)
            self.assertIsNone(result["child"])
            self.assertIsNotNone(result["operationError"])
            self.assertIsNone(result["cleanupError"])
            self.assertEqual(result["schemaVersion"], 1)
            self.assertIsNone(result["childResultPath"])
            self.assertIsNotNone(result["evidenceCopiedAt"])
            self.assertTrue(result["rootCleanup"]["allocated"])
            self.assertTrue(result["rootCleanup"]["removed"])
            self.assertFalse(sentinel.exists())
            self.assertTrue((Path(evidence_dir) / "LOCAL_SUCCESS.parent.json").is_file())
            self.assertFalse(root.exists())

    def test_run_case_preserves_setup_and_expired_cleanup_errors_separately(self):
        with tempfile.TemporaryDirectory(prefix="local-discovery-evidence-") as evidence_dir:
            root = Path(tempfile.mkdtemp(prefix="opencode-local-collision-", dir="/tmp"))
            (root / "LOCAL_SUCCESS").write_text("protected", encoding="utf-8")

            result = run_case(Path(evidence_dir), "LOCAL_SUCCESS", time.monotonic() - 1, 1, owned_root=root, child_argv=[sys.executable, "-c", "raise SystemExit(91)"])

            self.assertEqual(result["childrenStarted"], 0)
            self.assertIsNotNone(result["operationError"])
            self.assertIsNotNone(result["cleanupError"])
            self.assertEqual(result["cleanupError"]["stage"], "root-cleanup")
            self.assertNotEqual(result["operationError"]["stage"], result["cleanupError"]["stage"])
            self.assertTrue(result["rootCleanup"]["allocated"])
            self.assertFalse(result["rootCleanup"]["removed"])
            self.assertTrue(root.exists())
            self.assertTrue((Path(evidence_dir) / "LOCAL_SUCCESS.parent.json").is_file())

            cleanup = supervised_cleanup(root, deadline=time.monotonic() + 5)
            self.assertTrue(cleanup["allocated"])
            self.assertTrue(cleanup["removed"])

    def test_parent_signals_finalize_owned_child_group_and_persist_records(self):
        for signal_name, sent_signal, expected_exit in (("SIGTERM", signal.SIGTERM, 143), ("SIGINT", signal.SIGINT, 130)):
            with self.subTest(signal=signal_name), tempfile.TemporaryDirectory(prefix="local-discovery-signal-") as parent:
                base = Path(parent)
                evidence = base / "evidence"
                evidence.mkdir()
                root = base / "opencode-local-signal-root"
                ready = base / "child-ready.json"
                child_script = "from pathlib import Path; import json,os,sys,time; Path(sys.argv[1]).write_text(json.dumps({'pid':os.getpid()})); time.sleep(60)"
                harness = (
                    "import sys,time\n"
                    "from pathlib import Path\n"
                    "from launcher import run_case\n"
                    "evidence=Path(sys.argv[1]); root=Path(sys.argv[2]); ready=Path(sys.argv[3]); root.mkdir()\n"
                    f"child_script={child_script!r}\n"
                    "result=run_case(evidence,'LOCAL_SUCCESS',time.monotonic()+10,1,owned_root=root,child_argv=[sys.executable,'-c',child_script,str(ready)])\n"
                    "raise SystemExit(143 if result['receivedSignal']=='SIGTERM' else 130 if result['receivedSignal']=='SIGINT' else 1)\n"
                )
                process = subprocess.Popen([sys.executable, "-c", harness, str(evidence), str(root), str(ready)], cwd=Path(__file__).parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
                deadline = time.monotonic() + 5
                while not ready.exists() and time.monotonic() < deadline and process.poll() is None:
                    time.sleep(0.02)
                self.assertTrue(ready.is_file(), f"owned child did not publish readiness for {signal_name}")
                os.kill(process.pid, sent_signal)
                stdout, stderr = process.communicate(timeout=15)

                self.assertEqual(process.returncode, expected_exit, f"{stdout}\n{stderr}")
                parent_result = json.loads((evidence / "LOCAL_SUCCESS.parent.json").read_text(encoding="utf-8"))
                self.assertEqual(parent_result["receivedSignal"], signal_name)
                self.assertEqual(parent_result["childrenStarted"], 1)
                self.assertIsNotNone(parent_result["operationError"])
                self.assertEqual(parent_result["child"]["pid"], json.loads(ready.read_text(encoding="utf-8"))["pid"])
                self.assertTrue(parent_result["child"]["reaped"])
                self.assertIsNotNone(parent_result["child"]["exitSignal"])
                self.assertTrue(parent_result["child"]["signalsSent"])
                self.assertTrue(parent_result["rootCleanup"]["removed"])
                self.assertIsNotNone(parent_result["evidenceCopiedAt"])
                self.assertTrue((evidence / "LOCAL_SUCCESS.parent.json").is_file())


if __name__ == "__main__":
    unittest.main()
