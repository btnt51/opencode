from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a63.ts").resolve()
SKILLS = {
    "A": {"id": "zz-first", "name": "ZZ First", "path": "/tmp/zz-first/SKILL.md", "content": "first"},
    "B": {"id": "aa-second", "name": "AA Second", "path": "/tmp/aa-second/SKILL.md", "content": "second"},
    "temporary": {"id": "temporary", "name": "Temporary", "path": "/tmp/temporary/SKILL.md", "content": "scoped"},
}


class AgentContextA63(unittest.TestCase):
    def test_effect_skill_transform_scope_and_repeated_disposal(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a63-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a63-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a63",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {skill["id"] for skill in SKILLS.values()}
                self.assertTrue(ids.isdisjoint(entry["id"] for entry in baseline["data"]))

                def catalog(active):
                    return {
                        "location": baseline["location"],
                        "data": baseline["data"] + [SKILLS[key] for key in active],
                    }

                before = invoke("calls")
                self.assertEqual(invoke("read"), catalog(["A", "B"]))
                self.assertEqual(invoke("calls"), before)
                self.assertEqual(invoke("scoped"), catalog(["A", "B", "temporary"]))

                def check_reload(before, active):
                    self.assertEqual(invoke("read"), catalog(active))
                    self.assertEqual(invoke("calls"), before)
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    self.assertEqual(replay["calls"], active)
                    self.assertEqual(invoke("read"), catalog(active))
                    self.assertEqual(invoke("read"), catalog(active))
                    self.assertEqual(invoke("calls"), active)
                    self.assertEqual(invoke("status"), "active")

                check_reload(invoke("calls"), ["A", "B"])
                check_reload(invoke("disposeB"), ["A"])

                previous_list = invoke("read")
                previous_calls = invoke("calls")
                after = invoke("disposeB")
                self.assertEqual(after, previous_calls)
                self.assertEqual(invoke("read"), previous_list)
                check_reload(after, ["A"])
                check_reload(invoke("disposeA"), [])

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
