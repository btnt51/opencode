from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a59.ts").resolve()
SKILLS = {
    "A": {"id": "zz-first", "name": "ZZ First", "path": "/tmp/zz-first/SKILL.md", "content": "first"},
    "B": {"id": "aa-second", "name": "AA Second", "path": "/tmp/aa-second/SKILL.md", "content": "second"},
}


class AgentContextA59(unittest.TestCase):
    def test_effect_skill_reload_replays_only_active_transforms_in_registration_order(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a59-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a59-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a59",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {skill["id"] for skill in SKILLS.values()}
                self.assertTrue(ids.isdisjoint(entry["id"] for entry in baseline["data"]))

                for method, active in (("calls", ["A", "B"]), ("disposeB", ["A"]), ("disposeA", [])):
                    with self.subTest(active=active):
                        before = invoke(method)
                        expected = {
                            "location": baseline["location"],
                            "data": baseline["data"] + [SKILLS[key] for key in active],
                        }
                        self.assertEqual(invoke("read"), expected)
                        self.assertEqual(invoke("calls"), before)
                        replay = invoke("reload")
                        self.assertIs(replay["isUndefined"], True)
                        self.assertEqual(replay["calls"], active)
                        self.assertEqual(invoke("read"), expected)
                        self.assertEqual(invoke("read"), expected)
                        self.assertEqual(invoke("calls"), active)
                        self.assertEqual(invoke("status"), "active")

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
