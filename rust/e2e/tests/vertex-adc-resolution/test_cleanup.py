import json
from pathlib import Path
import tempfile
import unittest

import launcher


class FinalizeRootCleanupTest(unittest.TestCase):
    def test_prior_cleanup_failure_does_not_skip_root_removal(self):
        with tempfile.TemporaryDirectory(prefix="vertex-adc-cleanup-test-") as parent_name:
            parent = Path(parent_name)
            root = parent / "vertex-adc-attempt-cleanup-test-root"
            root.mkdir()
            (root / "marker.txt").write_text("owned")
            evidence_path = parent / "cleanup-evidence.jsonl"
            prior_failure = {"stage": "receiver-cleanup", "detail": "prior"}

            result = launcher.finalize_root_cleanup(root, prior_failure, evidence_path)

            self.assertFalse(root.exists())
            self.assertEqual(
                result,
                {"rootRemoved": True, "cleanupFailure": prior_failure, "rootFailure": None},
            )
            evidence = json.loads(evidence_path.read_text().splitlines()[-1])
            self.assertEqual(evidence["result"], result)
