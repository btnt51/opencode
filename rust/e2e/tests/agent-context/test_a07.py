import os
from pathlib import Path
import unittest

from driver import session


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = Path(__file__).with_name("a03.ts").resolve()
RUST_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ROOT / "target" / "release" / "opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT / "bridge-host" / "main.ts"))


class AgentContextA07(unittest.TestCase):
    def test_effect_list_without_call_scope_returns_changed_agent_and_location(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "effect", PLUGIN) as (bridge, workspace, instance):
            try:
                listed = bridge.call(
                    "rpc.call",
                    instance=instance,
                    rpcID="fixture.agent-context.a03",
                    method="list",
                    input={},
                    timeoutMs=5000,
                )
            except AssertionError:
                self.fail("A07 direct list call failed")
            self.assertTrue(listed == {"completed": True}, "A07 direct list marker was not returned")

            try:
                result = bridge.call(
                    "rpc.call",
                    instance=instance,
                    rpcID="fixture.agent-context.a03",
                    method="read",
                    input={},
                    timeoutMs=5000,
                )
            except AssertionError:
                self.fail("A07 full list read failed")
            catalog = result.get("list")
            self.assertTrue(isinstance(catalog, dict), "A07 list response shape failed")
            self.assertTrue(catalog.get("location", {}).get("directory") == workspace, "A07 current location failed")
            agents = catalog.get("data")
            self.assertTrue(isinstance(agents, list), "A07 list data shape failed")
            agent = next((item for item in agents if item.get("id") == "sc-agent"), None)
            self.assertTrue(agent is not None, "A07 sc-agent was absent from list")
            self.assertTrue(agent.get("description") == "SC seeded agent", "A07 transformed description failed")


if __name__ == "__main__":
    unittest.main()
