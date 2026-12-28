from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a80.ts").resolve()


class AgentContextA80(unittest.TestCase):
    def test_effect_skill_update_on_scope_failure_and_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a80-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a80-owner-marker"
            failed = workspace / "a80-error-marker"
            interrupted = workspace / "a80-interrupt-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a80",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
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
                self.assertFalse(failed.exists())
                self.assertFalse(interrupted.exists())

                def check_cleanup(marker, scope, calls):
                    for _ in range(2):
                        self.assertEqual(invoke("read"), {"result": original, "calls": calls})
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    before = replay["before"]
                    self.assertEqual(before, calls)
                    self.assertGreaterEqual(before["primary"], 1)
                    self.assertGreaterEqual(before[scope], 1)
                    self.assertEqual(replay["after"], {**before, "primary": before["primary"] + 1})
                    self.assertEqual(invoke("read"), {"result": original, "calls": replay["after"]})
                    self.assertEqual(invoke("status"), "active")
                    assert_single_marker(self, marker)

                error = invoke("failScope")
                assert_single_marker(self, failed)
                self.assertEqual(error["inside"], updated)
                self.assertEqual(error["message"], "A80 scope failure")
                check_cleanup(failed, "error", error["calls"])
                self.assertFalse(interrupted.exists())
                stopped = invoke("interruptScope")
                assert_single_marker(self, interrupted)
                self.assertEqual(stopped["inside"], updated)
                check_cleanup(interrupted, "interrupt", stopped["calls"])
                assert_single_marker(self, failed)

                self.assertFalse(owner.exists())
                bridge.dispose(instance)
                wait_for_single_marker(owner)
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
                bridge.close()
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
