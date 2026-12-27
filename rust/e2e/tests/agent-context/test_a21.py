from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a21.ts").resolve()


class AgentContextA21(unittest.TestCase):
    def test_editor_get_follows_transform_order_reload_disposal_and_removal(self):
        agent_a = {"id": "a21-agent", "mode": "primary", "description": "A"}
        agent_b = {**agent_a, "description": "B"}
        call_a = {"name": "A", "missing": True, "after": agent_a}
        call_b = {"name": "B", "before": agent_a, "after": agent_b}

        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            def invoke(method):
                return bridge.call(
                    "rpc.call",
                    instance=instance,
                    rpcID="fixture.agent-context.a21",
                    method=method,
                    input={},
                    timeoutMs=5000,
                )

            def assert_agent(result, expected):
                self.assertEqual(result["get"]["location"]["directory"], workspace)
                self.assertEqual(result["list"]["location"], result["get"]["location"])
                actual = result["get"]["data"]
                self.assertEqual({key: actual[key] for key in expected}, expected)
                matches = [item for item in result["list"]["data"] if item["id"] == expected["id"]]
                self.assertEqual(matches, [actual])

            def assert_a_only(result):
                self.assertTrue(result["calls"])
                for entry in result["calls"]:
                    self.assertEqual(entry, call_a)
                assert_agent(result, agent_a)

            assert_a_only(invoke("read"))
            registered = invoke("registerB")
            self.assertTrue(registered["calls"])
            for offset in range(0, len(registered["calls"]), 2):
                self.assertEqual(registered["calls"][offset:offset + 2], [call_a, call_b])
            assert_agent(registered, agent_b)

            reloaded = invoke("reload")
            self.assertEqual(reloaded["calls"], [call_a, call_b])
            assert_agent(reloaded, agent_b)

            assert_a_only(invoke("disposeB"))
            after_disposal = invoke("reload")
            self.assertEqual(after_disposal["calls"], [call_a])
            assert_agent(after_disposal, agent_a)

            removed = invoke("remove")
            self.assertTrue(removed["removals"])
            for entry in removed["removals"]:
                self.assertEqual(entry["before"], agent_a)
                self.assertIs(entry["missing"], True)
            self.assertEqual(removed["error"], "Agent not found: a21-agent")
            self.assertEqual(removed["list"]["location"], after_disposal["list"]["location"])
            self.assertNotIn(agent_a["id"], [item["id"] for item in removed["list"]["data"]])


if __name__ == "__main__":
    unittest.main()
