from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a67.ts").resolve()


class AgentContextA67(unittest.TestCase):
    def test_effect_scoped_skill_add_restores_previous_copy(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a67-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a67-owner-marker"
            scope = workspace / "a67-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a67",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                self.assertEqual(len({entry["id"] for entry in baseline["data"]}), len(baseline["data"]))
                self.assertTrue({"zz-x", "aa-y"}.isdisjoint(entry["id"] for entry in baseline["data"]))
                x = {"id": "zz-x", "name": "X", "path": "/tmp/zz-x/SKILL.md"}
                first = {**x, "content": "first", "description": "initial", "autoinvoke": False}
                second = {**x, "content": "second"}
                y = {"id": "aa-y", "name": "Y", "path": "/tmp/aa-y/SKILL.md", "content": "other"}

                original = {"location": baseline["location"], "data": [*baseline["data"], first, y]}
                replaced = {"location": baseline["location"], "data": [*baseline["data"], second, y]}
                self.assertEqual(invoke("read"), original)
                self.assertFalse(scope.exists())
                self.assertEqual(invoke("scoped"), replaced)
                self.assertEqual(invoke("read"), original)
                assert_single_marker(self, scope)
                replay = invoke("reload")
                self.assertIs(replay["isUndefined"], True)
                before = replay["before"]
                self.assertGreaterEqual(before["primary"], 1)
                self.assertGreaterEqual(before["temporary"], 1)
                self.assertEqual(replay["after"], {**before, "primary": before["primary"] + 1})
                self.assertEqual(invoke("read"), original)
                assert_single_marker(self, scope)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
