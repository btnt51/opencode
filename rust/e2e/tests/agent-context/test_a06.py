import os
from pathlib import Path
import unittest

from driver import session


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = Path(__file__).with_name("a06.ts").resolve()
RUST_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ROOT / "target" / "release" / "opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT / "bridge-host" / "main.ts"))


class AgentContextA06(unittest.TestCase):
    def test_promise_agent_get_error_does_not_break_later_reads(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            result = bridge.call(
                "rpc.call",
                instance=instance,
                rpcID="fixture.agent-context.a06",
                method="read",
                input={},
                timeoutMs=5000,
            )

            missing = result.get("missing")
            agent = result.get("get")
            catalog = result.get("list")
            self.assertEqual(missing, "Agent not found: sc-missing-agent")
            self.assertIsInstance(agent, dict)
            self.assertIsInstance(catalog, dict)
            self.assertEqual(agent.get("location"), catalog.get("location"))
            self.assertEqual(agent.get("location", {}).get("directory"), workspace)
            self.assertEqual(catalog.get("location", {}).get("directory"), workspace)
            self.assertEqual(agent.get("data", {}).get("description"), "SC seeded agent")

            listed = catalog.get("data")
            self.assertIsInstance(listed, list)
            match = next((item for item in listed if item.get("id") == "sc-agent"), None)
            self.assertIsNotNone(match, "current agent catalog omitted sc-agent")
            self.assertEqual(agent.get("data"), match)


if __name__ == "__main__":
    unittest.main()
