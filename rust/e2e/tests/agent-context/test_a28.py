from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a28.ts").resolve()


class AgentContextA28(unittest.TestCase):
    def test_editor_list_order_and_scope_cleanup_on_error_and_interruption(self):
        visible = {"mode": "primary", "hidden": False}
        persistent = {**visible, "id": "a28-z-persistent", "description": "A28 persistent agent"}
        error = {**visible, "id": "a28-a-error", "description": "A28 error agent"}
        interrupt = {**visible, "id": "a28-b-interrupt", "description": "A28 interrupt agent"}
        lexical = {**visible, "id": "a28-0-lexical", "description": "A28 lexical first agent"}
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
                    self.assertEqual(result["errorLookup"], "Agent not found: a28-a-error")
                    self.assertEqual(result["interruptLookup"], "Agent not found: a28-b-interrupt")
                    self.assertEqual(result["lexicalLookup"], "Agent not found: a28-0-lexical")
                    ids = [item["id"] for item in result["list"]["data"]]
                    self.assertEqual(ids[0], persistent["id"])
                    self.assertNotIn(error["id"], ids)
                    self.assertNotIn(interrupt["id"], ids)
                    self.assertNotIn(lexical["id"], ids)

                def assert_reads(calls, temporary, observation):
                    self.assertGreater(persistent["id"], temporary["id"], "Insertion order must differ from lexical order")
                    self.assertGreater(temporary["id"], lexical["id"], "The default must differ from the first lexical ID")
                    self.assertTrue(calls)
                    inserted = [persistent, temporary, lexical]
                    for call in calls:
                        self.assertIs(call["before"]["array"], True)
                        self.assertEqual(call["before"]["entries"], [persistent])
                        for stage in ("inserted", "after"):
                            self.assertIs(call[stage]["array"], True)
                            self.assertEqual(call[stage]["entries"], inserted)
                    self.assertEqual(observation["first"], temporary["id"])
                    self.assertIs(observation["list"]["array"], True)
                    self.assertCountEqual(observation["list"]["entries"], inserted)
                    self.assertEqual(observation["reads"]["entries"], inserted)

                def assert_reload(previous):
                    result = invoke("reload")
                    self.assertGreater(result["after"], result["before"])
                    assert_persistent(result["current"])
                    self.assertEqual(result["current"]["calls"], previous["calls"])
                    self.assertEqual(result["current"]["observations"], previous["observations"])

                initial = invoke("read")
                assert_persistent(initial)
                self.assertEqual(initial["calls"], [])
                self.assertEqual(initial["observations"], [])
                self.assertFalse(error_marker.exists())
                self.assertFalse(interrupt_marker.exists())

                failed = invoke("failScope")
                self.assertIs(failed["visible"], True)
                self.assertEqual(failed["message"], "A28 scope failure")
                assert_persistent(failed["after"])
                error_calls = failed["after"]["calls"]
                self.assertEqual(len(failed["after"]["observations"]), 1)
                assert_reads(error_calls, error, failed["after"]["observations"][0])
                wait_for_single_marker(error_marker)
                assert_reload(failed["after"])
                assert_single_marker(self, error_marker)
                self.assertFalse(interrupt_marker.exists())

                interrupted = invoke("interruptScope")
                self.assertIs(interrupted["visible"], True)
                assert_persistent(interrupted["after"])
                calls = interrupted["after"]["calls"]
                self.assertEqual(calls[:len(error_calls)], error_calls)
                observations = interrupted["after"]["observations"]
                self.assertEqual(len(observations), 2)
                self.assertEqual(observations[0], failed["after"]["observations"][0])
                assert_reads(calls[len(error_calls):], interrupt, observations[1])
                wait_for_single_marker(interrupt_marker)

                def assert_finalized_once():
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)

                assert_finalized_once()
                assert_reload(interrupted["after"])
                assert_finalized_once()
                current = invoke("read")
                assert_persistent(current)
                self.assertEqual(current["calls"], calls)
                self.assertEqual(current["observations"], observations)
                assert_finalized_once()
                bridge.dispose(instance)
                assert_finalized_once()
                bridge.close()
                assert_finalized_once()


if __name__ == "__main__":
    unittest.main()
