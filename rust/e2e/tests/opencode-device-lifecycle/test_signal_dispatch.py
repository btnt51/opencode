"""Public subprocess tests for parent receipt signal dispatch."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path


REPO = Path("/home/btnt51/ai/opencode")
EVIDENCE = REPO / "specs/evidence/rust-m0r3-opencode-device"
SCRIPT = "from pathlib import Path; import sys; from launcher import dispatch_parent_receipt; dispatch_parent_receipt(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])); Path(sys.argv[4]).write_text('continued', encoding='utf-8')"


class DispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        raw = os.environ.get("OWN_TEST_ATTEMPT", "")
        if not raw.isdecimal() or int(raw) < 1:
            raise RuntimeError("OWN_TEST_ATTEMPT must be a positive integer")
        cls.attempt = int(raw)
        cls.root = EVIDENCE / f"attempt{cls.attempt}/signal-dispatch"

    def test_sigterm_exits_143_without_continuing(self) -> None:
        self._dispatch("sigterm", "SIGTERM", "exit", 143, False)

    def test_sigint_exits_130_without_continuing(self) -> None:
        self._dispatch("sigint", "SIGINT", "exit", 130, False)

    def test_null_signal_continues(self) -> None:
        self._dispatch("none", None, "continue", None, True)

    def _dispatch(self, case: str, signal: str | None, action: str, exit_code: int | None, continues: bool) -> None:
        directory = self.root / case
        directory.mkdir(parents=True, exist_ok=True)
        parent_path = directory / "parent.json"
        watch_path = directory / "watch.json"
        receipt_path = directory / "dispatch.json"
        output_path = directory / "subprocess.json"
        marker_path = directory / "continued.txt"
        self._write_once(parent_path, {"receivedSignal": signal})
        self._write_once(watch_path, {"error": None, "signalsSent": []})

        started = time.monotonic()
        timed_out = False
        try:
            completed = subprocess.run(
                [sys.executable, "-B", "-c", SCRIPT, str(parent_path), str(watch_path), str(receipt_path), str(marker_path)],
                cwd=Path(__file__).parent,
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
                env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"},
            )
            return_code = completed.returncode
            stdout = completed.stdout
            stderr = completed.stderr
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            return_code = None
            stdout = _text(exc.stdout)
            stderr = _text(exc.stderr)
        elapsed = time.monotonic() - started
        self._write_once(output_path, {"returnCode": return_code, "stdout": stdout, "stderr": stderr, "timedOut": timed_out, "elapsedSeconds": elapsed})

        self.assertFalse(timed_out, "dispatch subprocess exceeded five seconds")
        self.assertLessEqual(elapsed, 5.0)
        self.assertEqual(return_code, 0 if exit_code is None else exit_code)
        self.assertEqual(marker_path.is_file(), continues)

        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(receipt.get("schemaVersion"), 1)
        self.assertEqual(receipt.get("kind"), "console-parent-dispatch")
        self.assertEqual(receipt.get("receivedSignal"), signal)
        self.assertEqual(receipt.get("action"), action)
        self.assertEqual(receipt.get("exitCode"), exit_code)
        self.assertEqual(receipt.get("parent"), {"path": str(parent_path.resolve()), "sha256": _sha256(parent_path)})
        self.assertEqual(receipt.get("watch"), {"path": str(watch_path.resolve()), "sha256": _sha256(watch_path)})
        self.assertTrue(isinstance(receipt.get("completedAt"), str) and receipt["completedAt"].endswith("Z"))

    @staticmethod
    def _write_once(path: Path, value: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(value, separators=(",", ":")) + "\n")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


if __name__ == "__main__":
    unittest.main()
