from pathlib import Path
import tempfile
import unittest

from agent_transform_failure import run_agent_transform_failure
from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a12.ts").resolve()


class AgentContextA12(unittest.TestCase):
    def test_effect_reload_keeps_registration_until_explicit_dispose_and_owner_close(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a12-") as temp:
            workspace = str(Path(temp).resolve())
            marker = Path(workspace) / "a12-finalizer-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call("instance.open", timeout=70, mode="effect", directory=workspace, plugins=[str(PLUGIN)])
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def read(method):
                    return bridge.call(
                        "rpc.call",
                        instance=instance,
                        rpcID="fixture.agent-context.a12",
                        method=method,
                        input={},
                        timeoutMs=5000,
                    )

                initial = read("read")
                self.assertEqual(initial["get"]["location"], initial["list"]["location"])
                self.assertEqual(initial["get"]["location"]["directory"], workspace)
                self.assertEqual(initial["get"]["data"]["description"], "SC seeded agent")
                self.assertIn(initial["get"]["data"], initial["list"]["data"])
                self.assertIsInstance(initial["calls"], int)

                reloaded = read("reload")
                self.assertIs(reloaded["isUndefined"], True)
                self.assertEqual(reloaded["calls"], initial["calls"] + 1)
                self.assertEqual(reloaded["get"], initial["get"])
                self.assertEqual(reloaded["list"], initial["list"])
                self.assertFalse(marker.exists())

                disposed = read("disposeTransform")
                self.assertEqual(disposed["calls"], reloaded["calls"])
                self.assertEqual(disposed["get"], initial["get"])
                self.assertEqual(disposed["list"], initial["list"])
                self.assertFalse(marker.exists(), "registration disposal finalized the plugin owner")

                after_dispose = read("reload")
                self.assertIs(after_dispose["isUndefined"], True)
                self.assertEqual(after_dispose["calls"], reloaded["calls"])
                self.assertEqual(after_dispose["get"], initial["get"])
                self.assertEqual(after_dispose["list"], initial["list"])
                self.assertFalse(marker.exists(), "reload finalized the plugin owner")

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)

    def test_agent_transform_failure_matches_a08_public_scenario(self):
        run_agent_transform_failure(
            self,
            ROOT,
            RUST_BIN,
            BUN,
            HOST,
            "effect",
            Path(__file__).with_name("broken-effect.ts").resolve(),
            Path(__file__).with_name("healthy-effect.ts").resolve(),
            "a08",
        )


if __name__ == "__main__":
    unittest.main()
