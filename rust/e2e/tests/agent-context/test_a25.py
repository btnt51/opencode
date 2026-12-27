from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a25.ts").resolve()


class AgentContextA25(unittest.TestCase):
    def test_editor_list_order_is_preserved_across_default_update_and_reload(self):
        visible = {"mode": "primary", "hidden": False}
        x = {**visible, "id": "a25-z-x", "description": "A25 original x"}
        y = {**visible, "id": "a25-m-y", "description": "A25 default y"}
        z = {**visible, "id": "a25-a-z", "description": "A25 lexical first z"}
        self.assertGreater(x["id"], y["id"], "Insertion order must differ from lexical order")
        self.assertGreater(y["id"], z["id"], "The default must differ from the first lexical ID")
        updated_x = {**x, "description": "A25 updated x"}
        inserted = {"array": True, "entries": [x, y, z]}
        call_a = {"name": "A", "array": True, "inserted": inserted, "after": inserted}
        call_b = {
            "name": "B",
            "before": inserted,
            "updated": {"array": True, "entries": [updated_x, y, z]},
            "after": {"array": True, "entries": [y, z]},
        }

        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            def invoke(method):
                return bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a25",
                    method=method, input={}, timeoutMs=5000,
                )

            def assert_public(result, x_present):
                self.assertEqual(result["list"]["location"]["directory"], workspace)
                agents = result["list"]["data"]
                self.assertEqual(agents[0]["id"], y["id"])
                for name, expected in (("y", y), ("z", z)):
                    self.assertEqual(result[name]["location"], result["list"]["location"])
                    actual = result[name]["data"]
                    self.assertEqual({key: actual[key] for key in expected}, expected)
                    self.assertEqual([agent for agent in agents if agent["id"] == expected["id"]], [actual])
                self.assertIs(result["x"]["present"], x_present)
                matches = [agent for agent in agents if agent["id"] == x["id"]]
                if not x_present:
                    self.assertEqual(result["x"]["error"], "Agent not found: a25-z-x")
                    self.assertEqual(matches, [])
                    return
                response = result["x"]["response"]
                self.assertEqual(response["location"], result["list"]["location"])
                self.assertEqual({key: response["data"][key] for key in x}, x)
                self.assertEqual(matches, [response["data"]])

            def assert_a_only(result):
                self.assertTrue(result["calls"])
                for entry in result["calls"]:
                    self.assertEqual(entry, call_a)
                assert_public(result, x_present=True)

            assert_a_only(invoke("read"))
            registered = invoke("registerB")
            self.assertTrue(registered["calls"])
            for offset in range(0, len(registered["calls"]), 2):
                self.assertEqual(registered["calls"][offset:offset + 2], [call_a, call_b])
            assert_public(registered, x_present=False)

            reloaded = invoke("reload")
            self.assertEqual(reloaded["calls"], [call_a, call_b])
            assert_public(reloaded, x_present=False)

            assert_a_only(invoke("disposeB"))
            restored = invoke("reload")
            self.assertEqual(restored["calls"], [call_a])
            assert_public(restored, x_present=True)


if __name__ == "__main__":
    unittest.main()
