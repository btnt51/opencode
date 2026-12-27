from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a28.ts").resolve()


class AgentContextA28(unittest.TestCase):
    def test_editor_list_order_and_scope_cleanup_on_error_and_interruption(self):
        persistent = {"id": "a28-z-persistent", "mode": "primary", "description": "A28 persistent agent"}
        error = {"id": "a28-a-error", "mode": "primary", "description": "A28 error agent"}
        interrupt = {"id": "a28-b-interrupt", "mode": "primary", "description": "A28 interrupt agent"}
        with tempfile.TemporaryDirectory(prefix="agent-context-a28-") as temp:
            workspace = str(Path(temp).resolve())
            error_marker = Path(workspace) / "a28-a-error-marker"
            interrupt_marker = Path(workspace) / "a28-b-interrupt-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, mode="effect", directory=workspace, plugins=[str(PLUGIN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(method):
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a28",
                        method=method, input={}, timeoutMs=10000,
                    )

                def assert_persistent(result):
                    self.assertEqual(result["persistent"]["location"]["directory"], workspace)
                    self.assertEqual(result["list"]["location"], result["persistent"]["location"])
                    agent = result["persistent"]["data"]
                    self.assertEqual({key: agent[key] for key in persistent}, persistent)
                    self.assertIn(agent, result["list"]["data"])
                    self.assertIs(result["errorMissing"], True)
                    self.assertIs(result["interruptMissing"], True)
                    ids = [item["id"] for item in result["list"]["data"]]
                    self.assertNotIn(error["id"], ids)
                    self.assertNotIn(interrupt["id"], ids)

                def assert_reads(calls, temporary):
                    self.assertGreater(persistent["id"], temporary["id"], "Insertion order must differ from lexical order")
                    self.assertTrue(calls)
                    for call in calls:
                        self.assertIs(call["before"]["array"], True)
                        self.assertEqual(call["before"]["entries"], [persistent])
                        self.assertIs(call["after"]["array"], True)
                        self.assertEqual(call["after"]["entries"], [persistent, temporary])

                initial = invoke("read")
                assert_persistent(initial)
                self.assertEqual(initial["calls"], [])
                self.assertFalse(error_marker.exists())
                self.assertFalse(interrupt_marker.exists())

                failed = invoke("failScope")
                self.assertIs(failed["visible"], True)
                self.assertEqual(failed["message"], "A28 scope failure")
                assert_persistent(failed["after"])
                error_calls = failed["after"]["calls"]
                assert_reads(error_calls, error)
                wait_for_single_marker(error_marker)
                reloaded = invoke("reload")
                assert_persistent(reloaded)
                self.assertEqual(reloaded["calls"], error_calls)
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
                for method in ("reload", "read"):
                    current = invoke(method)
                    assert_persistent(current)
                    self.assertEqual(current["calls"], calls)
                    assert_finalized_once()
                bridge.dispose(instance)
                assert_finalized_once()
                bridge.close()
                assert_finalized_once()


if __name__ == "__main__":
    unittest.main()
