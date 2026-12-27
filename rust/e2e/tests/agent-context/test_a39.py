from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a39.ts").resolve()
COMMAND = {"name": "dc-command", "description": "fixture command"}
PERSISTENT = [
    {"name": "a39-z", "description": "first persistent command"},
    {"name": "a39-a", "description": "second persistent command"},
]


class AgentContextA39(unittest.TestCase):
    def test_effect_command_list_preserves_owner_scope_after_transform_disposal(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a39-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a39-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )
                instance = opened["instance"]
                self.assertIsInstance(instance, str)
                self.assertFalse(marker.exists())

                def catalog(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a39",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    self.assertIs(result["executed"], False)
                    response = result["list"]
                    self.assertEqual(response["location"]["directory"], str(workspace))
                    self.assertIsInstance(response["data"], list)
                    for command in PERSISTENT:
                        self.assertEqual(
                            [entry for entry in response["data"] if entry["name"] == command["name"]], [command],
                        )
                    return response

                baseline = catalog("baseline")
                self.assertNotIn(COMMAND["name"], [entry["name"] for entry in baseline["data"]])
                first = catalog("read")
                second = catalog("read")
                for response in (first, second):
                    self.assertEqual(response["location"], baseline["location"])
                    commands = response["data"]
                    self.assertEqual([entry for entry in commands if entry["name"] == COMMAND["name"]], [COMMAND])
                    self.assertEqual(
                        [entry for entry in commands if entry["name"] != COMMAND["name"]], baseline["data"],
                    )
                self.assertEqual(second, first)
                self.assertEqual(catalog("disposeTransform"), baseline)
                self.assertEqual(catalog("read"), baseline)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
