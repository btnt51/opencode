from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a15.ts").resolve()


class AgentContextA15(unittest.TestCase):
    def test_effect_registration_dispose_and_scoped_transform(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a15-") as temp:
            workspace = str(Path(temp).resolve())
            marker = Path(workspace) / "a15-finalizer-marker"
            rpc_id = "fixture.agent-context.a15"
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
                            timeoutMs=5000,
                        )

                    initial = read("read")
                    self.assertGreaterEqual(initial["calls"], 1)
                    self.assertEqual(initial["get"]["location"]["directory"], workspace)
                    self.assertEqual(initial["get"]["data"]["description"], "A15 primary agent")
                    self.assertEqual(initial["list"]["location"]["directory"], workspace)
                    self.assertTrue(initial["temporaryInside"])
                    self.assertIn(initial["get"]["data"], initial["list"]["data"])
                    self.assertTrue(any(
                        item.get("id") == "a15-registered-agent"
                        and item.get("description") == "A15 registered agent"
                        for item in initial["list"]["data"]
                    ))
                    self.assertFalse(any(
                        item.get("id") == "a15-temporary-agent"
                        for item in initial["list"]["data"]
                    ))
                    registered = read("getRegistered")
                    self.assertEqual(registered["location"]["directory"], workspace)
                    self.assertEqual(registered["data"]["description"], "A15 registered agent")
                    repeated_read = read("read")
                    self.assertEqual(repeated_read["calls"], initial["calls"])
                    self.assertEqual(repeated_read["get"], initial["get"])
                    self.assertEqual(repeated_read["list"], initial["list"])

                    self.assertIs(read("dispose"), True)
                    after_dispose = read("read")
                    self.assertFalse(any(
                        item.get("id") == "a15-registered-agent"
                        for item in after_dispose["list"]["data"]
                    ))
                    self.assertFalse(any(
                        item.get("id") == "a15-temporary-agent"
                        for item in after_dispose["list"]["data"]
                    ))
                    self.assertIn(after_dispose["get"]["data"], after_dispose["list"]["data"])
                    self.assertIs(read("disposeAgain"), True)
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
