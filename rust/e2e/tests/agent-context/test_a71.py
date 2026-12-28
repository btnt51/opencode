from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a71.ts").resolve()


class AgentContextA71(unittest.TestCase):
    def test_effect_skill_get_inside_scope_and_in_new_callback_after_exit(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a71-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a71-owner-marker"
            scope = workspace / "a71-scope-marker"
            probe = workspace / "a71-probe-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a71",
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
                self.assertFalse(probe.exists())
                observed = invoke("probe")
                self.assertGreaterEqual(observed["calls"], 1)
                self.assertEqual(observed["result"], original)
                self.assertEqual(invoke("read"), original)
                assert_single_marker(self, probe)
                replay = invoke("reload")
                self.assertIs(replay["isUndefined"], True)
                before = replay["before"]
                self.assertEqual(before["probe"], observed["calls"])
                self.assertGreaterEqual(before["primary"], 1)
                self.assertGreaterEqual(before["temporary"], 1)
                self.assertEqual(replay["after"], {**before, "primary": before["primary"] + 1})
                self.assertEqual(invoke("read"), original)
                assert_single_marker(self, scope)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                assert_single_marker(self, probe)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, marker)
                assert_single_marker(self, probe)
                assert_single_marker(self, scope)
