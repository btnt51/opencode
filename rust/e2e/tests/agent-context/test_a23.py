from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a23.ts").resolve()


class AgentContextA23(unittest.TestCase):
    def test_editor_get_and_automatic_scoped_transform_cleanup(self):
        persistent = {"id": "a23-persistent", "mode": "primary", "description": "A23 persistent agent"}
        temporary = {"id": "a23-temporary", "mode": "primary", "description": "A23 temporary agent"}
        removed = {"id": "a23-removed", "mode": "primary", "description": "A23 removed agent"}
        with tempfile.TemporaryDirectory(prefix="agent-context-a23-") as temp:
            workspace = str(Path(temp).resolve())
            marker = Path(workspace) / "a23-marker"
            scope_marker = Path(workspace) / "a23-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, mode="effect", directory=workspace, plugins=[str(PLUGIN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(method):
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a23",
                        method=method, input={}, timeoutMs=5000,
                    )

                def assert_catalog(result, inside=False):
                    self.assertFalse(marker.exists())
                    self.assertTrue(result["checks"])
                    for check in result["checks"]:
                        self.assertIs(check["missing"], True)
                        self.assertEqual(check["created"], removed)
                        self.assertIs(check["removed"], True)
                    self.assertEqual(result["list"]["location"]["directory"], workspace)
                    agents = result["list"]["data"]
                    ids = [agent["id"] for agent in agents]
                    self.assertEqual(result["removedError"], "Agent not found: a23-removed")
                    self.assertNotIn(removed["id"], ids)
                    self.assertEqual(result["temporaryError"], None if inside else "Agent not found: a23-temporary")
                    for name, expected in (("persistent", persistent), ("temporary", temporary)):
                        if name == "temporary" and not inside:
                            self.assertIsNone(result[name])
                            self.assertNotIn(expected["id"], ids)
                            continue
                        self.assertEqual(result[name]["location"], result["list"]["location"])
                        agent = result[name]["data"]
                        self.assertEqual({key: agent[key] for key in expected}, expected)
                        self.assertIn(agent, agents)

                initial = invoke("read")
                assert_catalog(initial)
                self.assertEqual(initial["scopedCalls"], [])
                self.assertFalse(scope_marker.exists())
                scoped = invoke("scoped")
                assert_catalog(scoped["inside"], inside=True)
                calls = scoped["inside"]["scopedCalls"]
                self.assertTrue(calls)
                for call in calls:
                    self.assertEqual(call, {"persistent": persistent, "temporary": temporary})
                wait_for_single_marker(scope_marker)
                assert_single_marker(self, scope_marker)
                assert_catalog(scoped["after"])
                self.assertEqual(scoped["after"]["scopedCalls"], calls)
                reloaded = invoke("reload")
                self.assertGreater(reloaded["after"], reloaded["before"])
                for result in (reloaded["current"], invoke("read")):
                    assert_catalog(result)
                    self.assertEqual(result["scopedCalls"], calls)
                    assert_single_marker(self, scope_marker)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, scope_marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, scope_marker)
                assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
