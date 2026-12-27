from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a24.ts").resolve()


class AgentContextA24(unittest.TestCase):
    def test_editor_get_scope_cleanup_on_error_and_interruption(self):
        persistent = {"id": "a24-persistent", "mode": "primary", "description": "A24 persistent agent"}
        error = {"id": "a24-error", "mode": "primary", "description": "A24 error agent"}
        interrupt = {"id": "a24-interrupt", "mode": "primary", "description": "A24 interrupt agent"}
        with tempfile.TemporaryDirectory(prefix="agent-context-a24-") as temp:
            workspace = str(Path(temp).resolve())
            error_marker = Path(workspace) / "a24-error-marker"
            interrupt_marker = Path(workspace) / "a24-interrupt-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, mode="effect", directory=workspace, plugins=[str(PLUGIN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(method):
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a24",
                        method=method, input={}, timeoutMs=10000,
                    )

                def assert_persistent(result):
                    self.assertEqual(result["persistent"]["location"]["directory"], workspace)
                    self.assertEqual(result["list"]["location"], result["persistent"]["location"])
                    agent = result["persistent"]["data"]
                    self.assertEqual({key: agent[key] for key in persistent}, persistent)
                    self.assertIn(agent, result["list"]["data"])
                    self.assertEqual(result["errorLookup"], "Agent not found: a24-error")
                    self.assertEqual(result["interruptLookup"], "Agent not found: a24-interrupt")
                    ids = [item["id"] for item in result["list"]["data"]]
                    self.assertNotIn(error["id"], ids)
                    self.assertNotIn(interrupt["id"], ids)

                def assert_reads(calls, temporary):
                    self.assertTrue(calls)
                    for call in calls:
                        self.assertEqual(call, {"persistent": persistent, "temporary": temporary})

                def assert_reload(calls):
                    result = invoke("reload")
                    self.assertGreater(result["after"], result["before"])
                    assert_persistent(result["current"])
                    self.assertEqual(result["current"]["calls"], calls)

                initial = invoke("read")
                assert_persistent(initial)
                self.assertEqual(initial["calls"], [])
                self.assertFalse(error_marker.exists())
                self.assertFalse(interrupt_marker.exists())

                failed = invoke("failScope")
                self.assertIs(failed["visible"], True)
                self.assertEqual(failed["message"], "A24 scope failure")
                assert_persistent(failed["after"])
                error_calls = failed["after"]["calls"]
                assert_reads(error_calls, error)
                wait_for_single_marker(error_marker)
                assert_reload(error_calls)
                assert_single_marker(self, error_marker)
                self.assertFalse(interrupt_marker.exists())

                interrupted = invoke("interruptScope")
                self.assertIs(interrupted["visible"], True)
                assert_persistent(interrupted["after"])
                calls = interrupted["after"]["calls"]
                self.assertEqual(calls[:len(error_calls)], error_calls)
                assert_reads(calls[len(error_calls):], interrupt)
                wait_for_single_marker(interrupt_marker)

                def assert_finalized_once():
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)

                assert_finalized_once()
                assert_reload(calls)
                assert_finalized_once()
                current = invoke("read")
                assert_persistent(current)
                self.assertEqual(current["calls"], calls)
                assert_finalized_once()
                bridge.dispose(instance)
                assert_finalized_once()
                bridge.close()
                assert_finalized_once()


if __name__ == "__main__":
    unittest.main()
