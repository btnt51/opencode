import os
from pathlib import Path
import tempfile
import unittest

from driver import Bridge


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = Path(__file__).with_name("a02.ts").resolve()
RUST_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ROOT / "target" / "release" / "opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT / "bridge-host" / "main.ts"))


class AgentContextA02(unittest.TestCase):
    def test_missing_agent_get_rejects_with_public_message_and_plugin_remains_usable(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a02-") as temp:
            workspace = str(Path(temp).resolve())
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call("instance.open", timeout=70, mode="promise", directory=workspace, plugins=[str(PLUGIN)])
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)
                result = bridge.call(
                    "rpc.call",
                    instance=instance,
                    rpcID="fixture.agent-context.a02",
                    method="probe",
                    input={},
                    timeoutMs=5000,
                )
                self.assertEqual(result.get("error"), "Agent not found: sc-missing-agent")
                agent = result.get("get")
                catalog = result.get("list")
                self.assertIsInstance(agent, dict)
                self.assertIsInstance(catalog, dict)
                self.assertEqual(agent.get("location"), catalog.get("location"))
                self.assertEqual(agent.get("location", {}).get("directory"), workspace)
                self.assertEqual(catalog.get("location", {}).get("directory"), workspace)
                self.assertEqual(agent.get("data", {}).get("description"), "SC seeded agent")
                listed = catalog.get("data")
                self.assertIsInstance(listed, list)
                match = next((item for item in listed if item.get("id") == "sc-agent"), None)
                self.assertEqual(agent.get("data"), match)
                bridge.dispose(instance)
                bridge.close()


if __name__ == "__main__":
    unittest.main()
