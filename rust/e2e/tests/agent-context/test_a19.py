from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a19.ts").resolve()


class AgentContextA19(unittest.TestCase):
    def test_scoped_default_restores_persistent_default(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a19-") as temp:
            workspace = str(Path(temp).resolve())
            marker = Path(workspace) / "a19-finalizer-marker"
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
                    result = bridge.call(
                        "rpc.call",
                        instance=instance,
                        rpcID="fixture.agent-context.a19",
                        method="read",
                        input={},
                        timeoutMs=5000,
                    )

                    self.assertIs(result["persistentDefaultUndefined"], True)
                    self.assertIs(result["scopedDefaultUndefined"], True)
                    self.assertIs(result["scopedSelectedSecond"], True)
                    self.assertEqual(result["get"]["location"]["directory"], workspace)
                    self.assertEqual(result["get"]["data"]["description"], "A19 first agent")
                    self.assertEqual(result["list"]["location"]["directory"], workspace)
                    self.assertEqual(result["list"]["data"][0]["id"], "a19-first")
                    agents = {item["id"]: item for item in result["list"]["data"]}
                    self.assertEqual(agents["a19-first"]["description"], "A19 first agent")
                    self.assertEqual(agents["a19-second"]["description"], "A19 second agent")
                    self.assertIs(agents["a19-first"]["hidden"], False)
                    self.assertIs(agents["a19-second"]["hidden"], False)
                    self.assertFalse(marker.exists())

                    bridge.dispose(instance)
                    wait_for_single_marker(marker)
                    assert_single_marker(self, marker)
                    bridge.close()
                    assert_single_marker(self, marker)
                except BaseException:
                    bridge.abort()
                    raise


if __name__ == "__main__":
    unittest.main()
