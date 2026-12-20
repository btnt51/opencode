from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a03.ts").resolve()


class AgentContextA03(unittest.TestCase):
    def test_effect_get_and_list_match_for_current_location(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "effect", PLUGIN) as (bridge, workspace, instance):
            def call_stage(name, method):
                try:
                    return bridge.call(
                        "rpc.call",
                        instance=instance,
                        rpcID="fixture.agent-context.a03",
                        method=method,
                        input={},
                        timeoutMs=5000,
                    )
                except AssertionError:
                    self.fail(f"A03 {name} stage failed")

            self.assertTrue(call_stage("RPC availability", "ready") == {"ready": True}, "A03 RPC availability stage failed")
            self.assertTrue(call_stage("get execution", "get") == {"completed": True}, "A03 get execution stage failed")
            self.assertTrue(call_stage("list execution", "list") == {"completed": True}, "A03 list execution stage failed")
            result = call_stage("full result transfer", "read")
            agent = result.get("get")
            catalog = result.get("list")
            self.assertTrue(isinstance(agent, dict), "A03 get result shape stage failed")
            self.assertTrue(isinstance(catalog, dict), "A03 list result shape stage failed")
            self.assertTrue(agent.get("location") == catalog.get("location"), "A03 get/list location match stage failed")
            self.assertTrue(agent.get("location", {}).get("directory") == workspace, "A03 get location directory stage failed")
            self.assertTrue(catalog.get("location", {}).get("directory") == workspace, "A03 list location directory stage failed")
            self.assertTrue(agent.get("data", {}).get("description") == "SC seeded agent", "A03 transformed description stage failed")

            listed = catalog.get("data")
            self.assertTrue(isinstance(listed, list), "A03 list data shape stage failed")
            match = next((item for item in listed if item.get("id") == "sc-agent"), None)
            self.assertTrue(match is not None, "A03 catalog ID stage failed")
            self.assertTrue(agent.get("data") == match, "A03 full Agent.Info match stage failed")


if __name__ == "__main__":
    unittest.main()
