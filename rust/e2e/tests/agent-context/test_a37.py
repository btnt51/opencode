from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a37.ts").resolve()
COMMAND = {"name": "dc-command", "description": "fixture command"}
PERSISTENT = [
    {"name": "a37-z", "description": "first persistent command"},
    {"name": "a37-a", "description": "second persistent command"},
]


class AgentContextA37(unittest.TestCase):
    def test_promise_command_transform_preserves_order_until_disposed(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a37-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a37-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )
                instance = opened["instance"]
                self.assertIsInstance(instance, str)

                def catalog(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a37",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    self.assertIs(result["executed"], False)
                    response = result["list"]
                    self.assertEqual(response["location"]["directory"], str(workspace))
                    self.assertIsInstance(response["data"], list)
                    for entry in response["data"]:
                        self.assertIsInstance(entry["name"], str)
                        if "description" in entry:
                            self.assertIsInstance(entry["description"], str)
                    for command in PERSISTENT:
                        self.assertEqual(
                            [entry for entry in response["data"] if entry["name"] == command["name"]], [command],
                        )
                    return response

                baseline = catalog("read")
                self.assertNotIn(COMMAND["name"], [entry["name"] for entry in baseline["data"]])
                first = catalog("register")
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

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
