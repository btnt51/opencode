from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a16.ts").resolve()


class AgentContextA16(unittest.TestCase):
    def test_scope_finalizers_remove_transforms_after_failure_and_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a16-") as temp:
            workspace = str(Path(temp).resolve())
            error_marker = Path(workspace) / "a16-error-scope-marker"
            interrupt_marker = Path(workspace) / "a16-interrupt-scope-marker"
            owner_marker = Path(workspace) / "a16-owner-marker"
            rpc_id = "fixture.agent-context.a16"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                try:
                    opened = bridge.call(
                        "instance.open",
                        timeout=70,
                        mode="effect",
                        directory=workspace,
                        plugins=[str(PLUGIN)],
                    )
                    instance = opened.get("instance")
                    self.assertIsInstance(instance, str)

                    def read(method):
                        return bridge.call(
                            "rpc.call",
                            instance=instance,
                            rpcID=rpc_id,
                            method=method,
                            input={},
                            timeoutMs=10000,
                        )

                    initial = read("read")
                    self.assertEqual(initial["get"]["location"]["directory"], workspace)
                    self.assertEqual(initial["get"]["data"]["description"], "A16 primary agent")
                    self.assertIn(initial["get"]["data"], initial["list"]["data"])

                    failed = read("failScope")
                    self.assertEqual(failed["message"], "A16 scope failure")
                    self.assertTrue(failed["visibleInside"])
                    self.assertFalse(failed["presentAfter"])
                    self.assertGreaterEqual(failed["calls"], 1)
                    wait_for_single_marker(error_marker)

                    after_failure = read("read")
                    self.assertEqual(after_failure["get"]["data"]["description"], "A16 primary agent")
                    self.assertFalse(any(
                        item.get("id") == "a16-error-temporary"
                        for item in after_failure["list"]["data"]
                    ))
                    reloaded_after_failure = read("reload")
                    self.assertIs(reloaded_after_failure["isUndefined"], True)
                    self.assertEqual(reloaded_after_failure["failCalls"], failed["calls"])
                    assert_single_marker(self, error_marker)

                    interrupted = read("interruptScope")
                    self.assertTrue(interrupted["visibleInside"])
                    self.assertFalse(interrupted["presentAfter"])
                    self.assertGreaterEqual(interrupted["calls"], 1)
                    wait_for_single_marker(interrupt_marker)

                    after_interruption = read("read")
                    self.assertEqual(after_interruption["get"]["data"]["description"], "A16 primary agent")
                    self.assertFalse(any(
                        item.get("id") == "a16-interrupt-temporary"
                        for item in after_interruption["list"]["data"]
                    ))
                    reloaded_after_interruption = read("reload")
                    self.assertIs(reloaded_after_interruption["isUndefined"], True)
                    self.assertEqual(reloaded_after_interruption["failCalls"], failed["calls"])
                    self.assertEqual(reloaded_after_interruption["interruptCalls"], interrupted["calls"])
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)
                    self.assertFalse(owner_marker.exists())

                    bridge.dispose(instance)
                    wait_for_single_marker(owner_marker)
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)
                    assert_single_marker(self, owner_marker)
                    bridge.close()
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)
                    assert_single_marker(self, owner_marker)
                except BaseException:
                    bridge.abort()
                    raise


if __name__ == "__main__":
    unittest.main()
