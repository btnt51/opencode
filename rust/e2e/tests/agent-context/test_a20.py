from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a20.ts").resolve()


class AgentContextA20(unittest.TestCase):
    def test_scope_finalizers_survive_error_interruption_reload_and_owner_close(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a20-") as temp:
            workspace = str(Path(temp).resolve())
            error_marker = Path(workspace) / "a20-error-scope-marker"
            interrupt_marker = Path(workspace) / "a20-interrupt-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                try:
                    opened = bridge.call(
                        "instance.open",
                        timeout=70,
                        mode="effect",
                        directory=workspace,
                        plugins=[str(PLUGIN)],
                    )
                    instance = opened.get("instance")
                    self.assertIsInstance(instance, str)

                    def read(method):
                        return bridge.call(
                            "rpc.call",
                            instance=instance,
                            rpcID="fixture.agent-context.a20",
                            method=method,
                            input={},
                            timeoutMs=10000,
                        )

                    def assert_primary_agents(result):
                        agents = {item["id"]: item for item in result["list"]["data"]}
                        for agent_id in ("a20-first", "a20-second"):
                            self.assertEqual(agents[agent_id]["mode"], "primary")
                            self.assertIs(agents[agent_id]["hidden"], False)

                    initial = read("read")
                    self.assertEqual(initial["list"]["data"][0]["id"], "a20-first")
                    self.assertEqual(initial["get"]["data"]["description"], "A20 first agent")
                    assert_primary_agents(initial)

                    failed = read("failScope")
                    self.assertEqual(failed["message"], "A20 scope failure")
                    self.assertIs(failed["secondFirst"], True)
                    self.assertEqual(failed["list"]["data"][0]["id"], "a20-first")
                    self.assertEqual(failed["get"]["data"]["description"], "A20 first agent")
                    assert_primary_agents(failed)
                    wait_for_single_marker(error_marker)

                    reloaded_after_failure = read("reload")
                    self.assertIs(reloaded_after_failure["isUndefined"], True)
                    self.assertEqual(reloaded_after_failure["list"]["data"][0]["id"], "a20-first")
                    assert_primary_agents(reloaded_after_failure)
                    assert_single_marker(self, error_marker)

                    interrupted = read("interruptScope")
                    self.assertIs(interrupted["secondFirst"], True)
                    self.assertEqual(interrupted["list"]["data"][0]["id"], "a20-first")
                    self.assertEqual(interrupted["get"]["data"]["description"], "A20 first agent")
                    assert_primary_agents(interrupted)
                    wait_for_single_marker(interrupt_marker)

                    reloaded_after_interrupt = read("reload")
                    self.assertIs(reloaded_after_interrupt["isUndefined"], True)
                    self.assertEqual(reloaded_after_interrupt["list"]["data"][0]["id"], "a20-first")
                    assert_primary_agents(reloaded_after_interrupt)
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)

                    bridge.dispose(instance)
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)
                    bridge.close()
                    assert_single_marker(self, error_marker)
                    assert_single_marker(self, interrupt_marker)
                except BaseException:
                    bridge.abort()
                    raise


if __name__ == "__main__":
    unittest.main()
