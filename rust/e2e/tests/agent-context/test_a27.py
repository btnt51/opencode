from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a27.ts").resolve()


class AgentContextA27(unittest.TestCase):
    def test_editor_list_insertion_order_and_automatic_scope_cleanup(self):
        visible = {"mode": "primary", "hidden": False}
        persistent = {**visible, "id": "a27-z-persistent", "description": "A27 persistent agent"}
        temporary = {**visible, "id": "a27-m-temporary", "description": "A27 temporary agent"}
        lexical = {**visible, "id": "a27-a-lexical", "description": "A27 lexical first agent"}
        self.assertGreater(persistent["id"], temporary["id"], "Insertion order must differ from lexical order")
        self.assertGreater(temporary["id"], lexical["id"], "The default must differ from the first lexical ID")
        with tempfile.TemporaryDirectory(prefix="agent-context-a27-") as temp:
            workspace = str(Path(temp).resolve())
            marker = Path(workspace) / "a27-marker"
            scope_marker = Path(workspace) / "a27-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, mode="effect", directory=workspace, plugins=[str(PLUGIN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(method):
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a27",
                        method=method, input={}, timeoutMs=5000,
                    )

                def assert_catalog(result, inside=False):
                    self.assertFalse(marker.exists())
                    self.assertEqual(result["list"]["location"]["directory"], workspace)
                    agents = result["list"]["data"]
                    self.assertEqual(agents[0]["id"], temporary["id"] if inside else persistent["id"])
                    for name, expected in (("persistent", persistent), ("temporary", temporary), ("lexical", lexical)):
                        matches = [agent for agent in agents if agent["id"] == expected["id"]]
                        if name != "persistent" and not inside:
                            self.assertEqual(result[name]["error"], f"Agent not found: {expected['id']}")
                            self.assertIsNone(result[name]["response"])
                            self.assertEqual(matches, [])
                            continue
                        self.assertIsNone(result[name]["error"])
                        response = result[name]["response"]
                        self.assertEqual(response["location"], result["list"]["location"])
                        agent = response["data"]
                        self.assertEqual({key: agent[key] for key in expected}, expected)
                        self.assertEqual(matches, [agent])

                initial = invoke("read")
                assert_catalog(initial)
                self.assertEqual(initial["calls"], [])
                self.assertFalse(scope_marker.exists())
                scoped = invoke("scoped")
                assert_catalog(scoped["inside"], inside=True)
                calls = scoped["inside"]["calls"]
                self.assertTrue(calls)
                for call in calls:
                    self.assertIs(call["before"]["array"], True)
                    self.assertEqual(call["before"]["entries"], [persistent])
                    for stage in ("inserted", "after"):
                        self.assertIs(call[stage]["array"], True)
                        self.assertEqual(call[stage]["entries"], [persistent, temporary, lexical])
                wait_for_single_marker(scope_marker)
                assert_single_marker(self, scope_marker)
                assert_catalog(scoped["after"])
                self.assertEqual(scoped["after"]["calls"], calls)
                reloaded = invoke("reload")
                self.assertGreater(reloaded["after"], reloaded["before"])
                for result in (reloaded["current"], invoke("read")):
                    assert_catalog(result)
                    self.assertEqual(result["calls"], calls)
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
