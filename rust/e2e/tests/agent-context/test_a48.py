from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a48.ts").resolve()


class AgentContextA48(unittest.TestCase):
    def test_effect_command_transforms_are_finalized_on_failure_and_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a48-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a48-owner-marker"
            failed = workspace / "a48-error-marker"
            interrupted = workspace / "a48-interrupt-marker"
            executed = workspace / "a48-executed"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a48",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
                    self.assertFalse(executed.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                names = {"a48-primary", "a48-error-temporary", "a48-interrupt-temporary"}
                self.assertTrue(names.isdisjoint(entry["name"] for entry in baseline["data"]))
                initial = invoke("read")
                self.assertEqual(initial["location"], baseline["location"])
                self.assertCountEqual(
                    initial["data"], [*baseline["data"], {"name": "a48-primary", "description": "Primary"}],
                )

                def check_inside(catalog, name):
                    self.assertEqual(catalog["location"], baseline["location"])
                    self.assertCountEqual(
                        catalog["data"], [*initial["data"], {"name": name, "description": "Temporary"}],
                    )

                def check_cleanup(marker):
                    wait_for_single_marker(marker)
                    self.assertEqual(invoke("read"), initial)
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    self.assertEqual(replay["temporaryCalls"], [])
                    self.assertEqual(invoke("read"), initial)
                    assert_single_marker(self, marker)

                error = invoke("failScope")
                check_inside(error["inside"], "a48-error-temporary")
                self.assertEqual(error["message"], "A48 scope failure")
                check_cleanup(failed)
                self.assertFalse(interrupted.exists())
                check_inside(invoke("interruptScope"), "a48-interrupt-temporary")
                check_cleanup(interrupted)
                assert_single_marker(self, failed)

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
                bridge.close()
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
                self.assertFalse(executed.exists())
