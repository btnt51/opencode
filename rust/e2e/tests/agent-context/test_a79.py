from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a79.ts").resolve()


class AgentContextA79(unittest.TestCase):
    def test_effect_skill_update_restores_original_after_scope_exit(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a79-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a79-owner-marker"
            scope = workspace / "a79-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a79",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                self.assertEqual(len({entry["id"] for entry in baseline["data"]}), len(baseline["data"]))
                self.assertTrue({"zz-x", "aa-y", "new-id", "missing"}.isdisjoint(entry["id"] for entry in baseline["data"]))
                x = {"id": "zz-x", "name": "X", "path": "/tmp/zz-x/SKILL.md"}
                first = {**x, "content": "first", "description": "initial", "autoinvoke": False}
                second = {**first, "content": "second", "description": "changed"}
                y = {"id": "aa-y", "name": "Y", "path": "/tmp/aa-y/SKILL.md", "content": "other"}

                original = {"location": baseline["location"], "data": [*baseline["data"], first, y]}
                updated = {"location": baseline["location"], "data": [*baseline["data"], second, y]}
                self.assertEqual(invoke("read")["result"], original)
                self.assertFalse(scope.exists())
                exited = invoke("scoped")
                assert_single_marker(self, scope)
                self.assertEqual(exited["result"], updated)
                for _ in range(2):
                    self.assertEqual(invoke("read"), {"result": original, "calls": exited["calls"]})
                replay = invoke("reload")
                self.assertIs(replay["isUndefined"], True)
                before = replay["before"]
                self.assertEqual(before, exited["calls"])
                self.assertGreaterEqual(before["primary"], 1)
                self.assertGreaterEqual(before["temporary"], 1)
                self.assertEqual(replay["after"], {**before, "primary": before["primary"] + 1})
                self.assertEqual(invoke("read"), {"result": original, "calls": replay["after"]})
                assert_single_marker(self, scope)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
