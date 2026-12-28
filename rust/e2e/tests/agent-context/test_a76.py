from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a76.ts").resolve()


class AgentContextA76(unittest.TestCase):
    def test_effect_skill_list_snapshots_on_scope_failure_and_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a76-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a76-owner-marker"
            failed = workspace / "a76-error-marker"
            interrupted = workspace / "a76-interrupt-marker"
            probes = {scope: workspace / f"a76-probe-{scope}-marker" for scope in ("error", "interrupt")}
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a76",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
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
                self.assertFalse(failed.exists())
                self.assertFalse(interrupted.exists())

                def check_cleanup(marker, scope):
                    self.assertEqual(invoke("read"), original)
                    assert_single_marker(self, marker)
                    self.assertFalse(probes[scope].exists())
                    observed = invoke("probe" + scope.capitalize())
                    self.assertGreater(observed["after"], observed["before"])
                    self.assertEqual(observed["result"], original)
                    assert_single_marker(self, probes[scope])
                    self.assertEqual(invoke("read"), original)
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    before = replay["before"]
                    self.assertEqual(before["probe"], observed["after"])
                    self.assertGreaterEqual(before["primary"], 1)
                    self.assertGreaterEqual(before[scope], 1)
                    self.assertEqual(replay["after"], {**before, "primary": before["primary"] + 1})
                    self.assertEqual(invoke("read"), original)
                    self.assertEqual(invoke("status"), "active")
                    assert_single_marker(self, marker)

                error = invoke("failScope")
                self.assertEqual(error["inside"], replaced)
                self.assertEqual(error["message"], "A76 scope failure")
                check_cleanup(failed, "error")
                self.assertFalse(interrupted.exists())
                self.assertEqual(invoke("interruptScope"), replaced)
                check_cleanup(interrupted, "interrupt")
                assert_single_marker(self, failed)

                self.assertFalse(owner.exists())
                bridge.dispose(instance)
                wait_for_single_marker(owner)
                for marker in (failed, interrupted, owner, *probes.values()):
                    assert_single_marker(self, marker)
                bridge.close()
                for marker in (failed, interrupted, owner, *probes.values()):
                    assert_single_marker(self, marker)
