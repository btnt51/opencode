import json
import tempfile
import time
import unittest
from pathlib import Path

from launcher import finalize_root_cleanup, route_allowed, run_case


class FinalizeRootCleanupTest(unittest.TestCase):
    def test_removes_owned_root_and_preserves_prior_failure_in_evidence(self):
        with tempfile.TemporaryDirectory() as parent_name:
            parent = Path(parent_name)
            root = parent / "owned-root"
            root.mkdir()
            (root / "marker").write_text("owned", encoding="utf-8")
            evidence = parent / "cleanup-evidence.json"
            prior = {"stage": "receiver-cleanup", "detail": "prior"}

            result = finalize_root_cleanup(root, prior, evidence, deadline=time.monotonic() + 10)

            self.assertFalse(root.exists())
            self.assertTrue(result["rootRemoved"])
            self.assertIsNone(result["rootFailure"])
            self.assertTrue(result["rootRemoverReaped"])
            self.assertEqual(result["cleanupFailure"], prior)
            self.assertEqual(json.loads(evidence.read_text(encoding="utf-8")), result)


class CaseSetupCollisionTest(unittest.TestCase):
    def test_regular_file_collision_fails_before_child_and_finalizes_owned_root(self):
        with tempfile.TemporaryDirectory() as parent_name:
            parent = Path(parent_name)
            evidence = parent / "evidence"
            evidence.mkdir()
            root = parent / "owned-root"
            root.mkdir()
            (root / "inputs").write_text("collision", encoding="utf-8")

            started = time.monotonic()
            result = run_case(
                "BD_STATIC",
                evidence,
                started + 8,
                started + 10,
                owned_root=root,
            )

            self.assertEqual(result["operationFailure"]["stage"], "case-setup")
            self.assertIsNone(result["childPID"])
            self.assertTrue(result["rootRemoved"])
            self.assertIsNone(result["rootFailure"])
            self.assertIsNone(result["cleanupFailure"])
            self.assertTrue(result["rootRemoverReaped"])
            self.assertFalse(root.exists())
            self.assertLess(time.monotonic() - started, 10)
            persisted = json.loads((evidence / "BD_STATIC-parent.json").read_text(encoding="utf-8"))
            self.assertEqual(persisted["operationFailure"], result["operationFailure"])
            cleanup = json.loads((evidence / "BD_STATIC-cleanup.json").read_text(encoding="utf-8"))
            self.assertTrue(cleanup["rootRemoved"])
            self.assertIsNone(cleanup["rootFailure"])
            self.assertIsNone(cleanup["cleanupFailure"])
            self.assertTrue(cleanup["rootRemoverReaped"])
            self.assertFalse((root / "BD_STATIC.json").exists())


class RouteRecordTest(unittest.TestCase):
    def test_public_route_records(self):
        accepted = (
            ({"dst": "127.0.0.0/8", "dev": "lo"}, "inet"),
            ({"dst": "127.0.0.1/32", "dev": "lo"}, "inet"),
            ({"dst": "127.255.255.255/32", "dev": "lo"}, "inet"),
            ({"dst": "::1/128", "dev": "lo"}, "inet6"),
        )
        rejected = (
            ({"dst": "10.0.0.0/8", "dev": "lo"}, "inet"),
            ({"dst": "0.0.0.0/0", "dev": "lo"}, "inet"),
            ({"dst": "default", "dev": "lo"}, "inet"),
            ({"dst": "::/0", "dev": "lo"}, "inet6"),
            ({"dst": "ff00::/8", "dev": "lo"}, "inet6"),
            ({"dst": "127.0.0.1/32", "dev": "eth0"}, "inet"),
            ({"dst": "malformed", "dev": "lo"}, "inet"),
            ({"dst": "127.0.0.1/32", "dev": "lo", "family": "inet6"}, "inet"),
        )
        for route, family in accepted:
            with self.subTest(route=route, family=family):
                self.assertTrue(route_allowed(route, family))
        for route, family in rejected:
            with self.subTest(route=route, family=family):
                self.assertFalse(route_allowed(route, family))


if __name__ == "__main__":
    unittest.main()
