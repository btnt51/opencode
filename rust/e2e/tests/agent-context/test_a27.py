from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a27.ts").resolve()


class AgentContextA27(unittest.TestCase):
    def test_editor_list_insertion_order_and_automatic_scope_cleanup(self):
        persistent = {"id": "a27-z-persistent", "description": "A27 persistent agent"}
        temporary = {"id": "a27-a-temporary", "description": "A27 temporary agent"}
        self.assertGreater(persistent["id"], temporary["id"], "Insertion order must differ from lexical order")
        with tempfile.TemporaryDirectory(prefix="agent-context-a27-") as temp:
            workspace = str(Path(temp).resolve())
            marker = Path(workspace) / "a27-marker"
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
                    for name, expected in (("persistent", persistent), ("temporary", temporary)):
                        matches = [agent for agent in agents if agent["id"] == expected["id"]]
                        if name == "temporary" and not inside:
                            self.assertIsNone(result[name])
                            self.assertEqual(matches, [])
                            continue
                        self.assertEqual(result[name]["location"], result["list"]["location"])
                        agent = result[name]["data"]
                        self.assertEqual({key: agent[key] for key in expected}, expected)
                        self.assertEqual(matches, [agent])

                initial = invoke("read")
                assert_catalog(initial)
                self.assertEqual(initial["calls"], [])
                scoped = invoke("scoped")
                assert_catalog(scoped["inside"], inside=True)
                calls = scoped["inside"]["calls"]
                self.assertTrue(calls)
                for call in calls:
                    self.assertIs(call["before"]["array"], True)
                    self.assertEqual(call["before"]["entries"], [persistent])
                    self.assertIs(call["after"]["array"], True)
                    self.assertEqual(call["after"]["entries"], [persistent, temporary])
                assert_catalog(scoped["after"])
                self.assertEqual(scoped["after"]["calls"], calls)
                for method in ("reload", "read"):
                    result = invoke(method)
                    assert_catalog(result)
                    self.assertEqual(result["calls"], calls)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
