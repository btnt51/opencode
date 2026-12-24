from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a17.ts").resolve()


class AgentContextA17(unittest.TestCase):
    def test_default_transform_order_and_undefined_reset(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            def read(method):
                return bridge.call(
                    "rpc.call",
                    instance=instance,
                    rpcID="fixture.agent-context.a17",
                    method=method,
                    input={},
                    timeoutMs=5000,
                )

            def assert_defaults(result):
                self.assertTrue(result["defaults"])
                self.assertTrue(all(result["defaults"]))

            def assert_primary_agents(result):
                agents = {item["id"]: item for item in result["list"]["data"]}
                self.assertEqual(agents["build"]["description"], "A17 build agent")
                self.assertEqual(agents["a17-first"]["description"], "A17 first agent")
                self.assertEqual(agents["a17-second"]["description"], "A17 second agent")
                for agent_id in ("build", "a17-first", "a17-second"):
                    self.assertEqual(agents[agent_id]["mode"], "primary")
                    self.assertIs(agents[agent_id]["hidden"], False)

            initial = read("read")
            self.assertEqual(initial["get"]["location"]["directory"], workspace)
            self.assertEqual(initial["get"]["data"]["description"], "A17 build agent")
            self.assertEqual(initial["list"]["location"]["directory"], workspace)
            self.assertEqual(initial["list"]["data"][0]["id"], "a17-first")
            assert_defaults(initial)
            assert_primary_agents(initial)

            after_second = read("registerSecond")
            self.assertEqual(after_second["list"]["data"][0]["id"], "a17-second")
            assert_defaults(after_second)
            assert_primary_agents(after_second)

            reset = read("reset")
            self.assertTrue(reset["defaults"])
            self.assertTrue(all(reset["defaults"]))
            reloaded = read("reload")
            self.assertEqual(reloaded["calls"], ["first", "second"])
            assert_defaults(reloaded)
            self.assertEqual(reloaded["list"]["data"][0]["id"], "a17-second")
            assert_primary_agents(reloaded)

            after_dispose = read("disposeSecond")
            self.assertEqual(after_dispose["list"]["data"][0]["id"], "a17-first")
            assert_defaults(after_dispose)
            assert_primary_agents(after_dispose)

            default_build = read("defaultBuild")
            self.assertEqual(default_build["list"]["data"][0]["id"], "build")
            assert_defaults(default_build)
            assert_primary_agents(default_build)


if __name__ == "__main__":
    unittest.main()
