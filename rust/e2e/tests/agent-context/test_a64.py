from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a64.ts").resolve()


class AgentContextA64(unittest.TestCase):
    def test_effect_skill_transforms_are_finalized_on_failure_and_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a64-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a64-owner-marker"
            failed = workspace / "a64-error-marker"
            interrupted = workspace / "a64-interrupt-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a64",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                ids = {"a64-primary", "a64-error-temporary", "a64-interrupt-temporary"}
                self.assertIsInstance(baseline["data"], list)
                self.assertTrue(ids.isdisjoint(entry["id"] for entry in baseline["data"]))
                primary = {
                    "id": "a64-primary", "name": "Primary", "path": "/tmp/a64-primary/SKILL.md", "content": "persistent",
                }
                initial = {"location": baseline["location"], "data": [*baseline["data"], primary]}
                self.assertEqual(invoke("read"), initial)
                self.assertFalse(failed.exists())
                self.assertFalse(interrupted.exists())

                def check_inside(catalog, scope):
                    skill_id = f"a64-{scope}-temporary"
                    temporary = {
                        "id": skill_id, "name": "Temporary", "path": f"/tmp/{skill_id}/SKILL.md", "content": scope,
                    }
                    self.assertEqual(catalog, {"location": baseline["location"], "data": [*initial["data"], temporary]})

                def check_cleanup(marker):
                    wait_for_single_marker(marker)
                    self.assertEqual(invoke("read"), initial)
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    before = replay["before"]
                    self.assertEqual(replay["after"], {**before, "primary": before["primary"] + 1})
                    self.assertEqual(invoke("read"), initial)
                    self.assertEqual(invoke("status"), "active")
                    assert_single_marker(self, marker)

                error = invoke("failScope")
                check_inside(error["inside"], "error")
                self.assertEqual(error["message"], "A64 scope failure")
                check_cleanup(failed)
                self.assertFalse(interrupted.exists())
                check_inside(invoke("interruptScope"), "interrupt")
                check_cleanup(interrupted)
                assert_single_marker(self, failed)

                self.assertFalse(owner.exists())
                bridge.dispose(instance)
                wait_for_single_marker(owner)
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
                bridge.close()
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
