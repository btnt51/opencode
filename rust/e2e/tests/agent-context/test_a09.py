import os
from pathlib import Path
import unittest

from driver import session


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = Path(__file__).with_name("a09.ts").resolve()
RUST_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ROOT / "target" / "release" / "opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT / "bridge-host" / "main.ts"))


class AgentContextA09(unittest.TestCase):
    def test_promise_agent_transform_reload_and_disposal(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            def read(method):
                try:
                    return bridge.call(
                        "rpc.call",
                        instance=instance,
                        rpcID="fixture.agent-context.a09",
                        method=method,
                        input={},
                        timeoutMs=5000,
                    )
                except AssertionError:
                    self.fail(f"A09 public {method} RPC failed")

            initial = read("read")
            self.assertIsInstance(initial["calls"], int, "A09 callback count was not reported")
            self.assertEqual(initial["get"]["location"]["directory"], workspace)
            self.assertEqual(initial["list"]["location"]["directory"], workspace)
            self.assertEqual(initial["get"]["location"], initial["list"]["location"])
            self.assertEqual(initial["get"]["data"]["description"], "SC seeded agent")
            self.assertIn(initial["get"]["data"], initial["list"]["data"])

            previous_calls = initial["calls"]
            for _ in range(2):
                reloaded = read("reload")
                self.assertIs(reloaded["isUndefined"], True, "A09 reload() did not return strictly undefined")
                self.assertEqual(reloaded["calls"], previous_calls + 1, "A09 active callback did not run exactly once")
                self.assertEqual(reloaded["get"], initial["get"], "A09 get result changed during active reload")
                self.assertEqual(reloaded["list"], initial["list"], "A09 list result changed during active reload")
                previous_calls = reloaded["calls"]

            disposed = read("disposeTransform")
            self.assertEqual(disposed["calls"], previous_calls, "A09 callback count changed during dispose")
            self.assertEqual(disposed["get"], initial["get"], "A09 get result changed during callback dispose")
            self.assertEqual(disposed["list"], initial["list"], "A09 list result changed during callback dispose")

            after_dispose = read("reload")
            self.assertIs(after_dispose["isUndefined"], True, "A09 reload() after dispose did not return strictly undefined")
            self.assertEqual(after_dispose["calls"], previous_calls, "A09 disposed callback ran again")
            self.assertEqual(after_dispose["get"], initial["get"], "A09 get result changed after callback dispose")
            self.assertEqual(after_dispose["list"], initial["list"], "A09 list result changed after callback dispose")


if __name__ == "__main__":
    unittest.main()
