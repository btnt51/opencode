from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a13.ts").resolve()


class AgentContextA13(unittest.TestCase):
    def test_transform_registration_order_reload_and_disposal(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            def read(method):
                return bridge.call(
                    "rpc.call",
                    instance=instance,
                    rpcID="fixture.agent-context.a13",
                    method=method,
                    input={},
                    timeoutMs=5000,
                )

            def assert_description(result, expected):
                self.assertEqual(result["get"]["location"]["directory"], workspace)
                self.assertEqual(result["list"]["location"]["directory"], workspace)
                self.assertEqual(result["get"]["location"], result["list"]["location"])
                self.assertEqual(result["get"]["data"]["description"], expected)
                match = next(
                    item for item in result["list"]["data"] if item["id"] == "a13-agent"
                )
                self.assertEqual(match["description"], expected)

            initial = read("read")
            assert_description(initial, "ABC")

            read("reset")
            reloaded = read("reload")
            self.assertEqual(reloaded["calls"], ["A", "B", "C"])
            assert_description(reloaded, "ABC")

            disposed = read("disposeB")
            assert_description(disposed, "AC")

            disposed_again = read("disposeB")
            assert_description(disposed_again, "AC")

            read("reset")
            after_disposal_reload = read("reload")
            self.assertEqual(after_disposal_reload["calls"], ["A", "C"])
            assert_description(after_disposal_reload, "AC")


if __name__ == "__main__":
    unittest.main()
