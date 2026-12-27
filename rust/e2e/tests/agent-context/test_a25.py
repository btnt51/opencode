from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a25.ts").resolve()


class AgentContextA25(unittest.TestCase):
    def test_editor_list_order_is_preserved_across_default_update_and_reload(self):
        x = {"id": "a25-z-x", "mode": "primary", "description": "A25 original x"}
        y = {"id": "a25-a-y", "mode": "primary", "description": "A25 default y"}
        self.assertGreater(x["id"], y["id"], "Insertion order must differ from lexical order")
        updated_x = {**x, "description": "A25 updated x"}
        call_a = {"name": "A", "array": True, "after": [x, y]}
        call_b = {"name": "B", "before": [x, y], "updated": [updated_x, y], "after": [y]}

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
                self.assertEqual(result["y"]["location"], result["list"]["location"])
                self.assertEqual({key: result["y"]["data"][key] for key in y}, y)
                self.assertEqual([agent for agent in agents if agent["id"] == y["id"]], [result["y"]["data"]])
                self.assertIs(result["x"]["present"], x_present)
                matches = [agent for agent in agents if agent["id"] == x["id"]]
                if not x_present:
                    self.assertEqual(matches, [])
                    return
                response = result["x"]["response"]
                self.assertEqual(response["location"], result["list"]["location"])
                self.assertEqual({key: response["data"][key] for key in x}, x)
                self.assertEqual(matches, [response["data"]])

            initial = invoke("read")
            self.assertTrue(initial["calls"])
            for entry in initial["calls"]:
                self.assertEqual(entry, call_a)
            assert_public(initial, x_present=True)

            registered = invoke("registerB")
            self.assertIn(call_b, registered["calls"])
            assert_public(registered, x_present=False)

            reloaded = invoke("reload")
            self.assertEqual(reloaded["calls"], [call_a, call_b])
            assert_public(reloaded, x_present=False)

            assert_public(invoke("disposeB"), x_present=True)
            restored = invoke("reload")
            self.assertEqual(restored["calls"], [call_a])
            assert_public(restored, x_present=True)


if __name__ == "__main__":
    unittest.main()
