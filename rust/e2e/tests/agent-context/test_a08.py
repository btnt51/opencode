import os
from pathlib import Path
import tempfile
import unittest

from driver import Bridge
from finalizer_markers import assert_single_marker, wait_for_failed_plugin, wait_for_single_marker


ROOT = Path(__file__).resolve().parents[2]
BROKEN = Path(__file__).with_name("broken-effect.ts").resolve()
HEALTHY = Path(__file__).with_name("healthy-effect.ts").resolve()
RUST_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ROOT / "target" / "release" / "opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT / "bridge-host" / "main.ts"))


class AgentContextA08(unittest.TestCase):
    def test_failed_agent_transform_closes_only_its_plugin(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a08-") as temp:
            workspace = str(Path(temp).resolve())
            broken_marker = Path(workspace) / "a08-broken-marker"
            healthy_marker = Path(workspace) / "a08-healthy-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, mode="effect", directory=workspace,
                    plugins=[str(BROKEN), str(HEALTHY)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                for _ in range(2):
                    catalog = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.healthy",
                        method="healthyRead", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(catalog["healthy"]["location"]["directory"], workspace)
                    self.assertTrue(any(item.get("id") == "a08-healthy-agent" for item in catalog["list"]["data"]))
                    self.assertFalse(broken_marker.exists())
                    self.assertFalse(healthy_marker.exists())
                initial = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.healthy",
                    method="read", input={}, timeoutMs=5000,
                )
                self.assertEqual(initial["broken"]["data"]["description"], "A08 broken agent")
                self.assertEqual(initial["healthy"]["data"]["description"], "A08 healthy agent")
                self.assertEqual(initial["broken"]["location"], initial["healthy"]["location"])
                self.assertEqual(initial["broken"]["location"]["directory"], workspace)
                self.assertEqual(initial["list"]["location"]["directory"], workspace)
                self.assertTrue(any(item.get("id") == "a08-broken-agent" for item in initial["list"]["data"]))
                self.assertTrue(any(item.get("id") == "a08-healthy-agent" for item in initial["list"]["data"]))
                broken_read = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.broken",
                    method="read", input={}, timeoutMs=5000,
                )
                self.assertEqual(broken_read["agent"]["data"]["description"], "A08 broken agent")
                self.assertEqual(broken_read["agent"]["location"]["directory"], workspace)
                self.assertEqual(bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.broken",
                    method="ping", input={}, timeoutMs=5000,
                ), "pong")

                bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.broken",
                    method="fail", input={}, timeoutMs=5000,
                )
                reload_result = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.healthy",
                    method="reload", input={}, timeoutMs=10000,
                )
                self.assertEqual(reload_result, {"voidResult": True})

                wait_for_single_marker(broken_marker)
                broken_plugin = wait_for_failed_plugin(
                    bridge, instance, "fixture.agent-context.a08.healthy", "fixture.agent-context.a08.broken",
                )
                self.assertIn("agent.transform", broken_plugin["error"])
                post_failure = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.healthy",
                    method="healthyRead", input={}, timeoutMs=5000,
                )
                self.assertEqual(post_failure["healthy"]["data"]["description"], "A08 healthy agent")
                self.assertTrue(any(item.get("id") == "a08-healthy-agent" for item in post_failure["list"]["data"]))
                self.assertFalse(any(item.get("id") in {"a08-broken-agent", "a08-partial-agent"} for item in post_failure["list"]["data"]))

                with self.assertRaisesRegex(AssertionError, "public bridge operation rpc.call failed with code CALL_FAILED"):
                    bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.broken",
                        method="ping", input={}, timeoutMs=5000,
                    )
                assert_single_marker(self, broken_marker)
                self.assertFalse(healthy_marker.exists(), "healthy plugin finalized before owner disposal")

                self.assertEqual(bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.healthy",
                    method="reload", input={}, timeoutMs=10000,
                ), {"voidResult": True})
                still_healthy = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a08.healthy",
                    method="healthyRead", input={}, timeoutMs=5000,
                )
                self.assertEqual(still_healthy["healthy"]["data"]["description"], "A08 healthy agent")
                self.assertFalse(healthy_marker.exists(), "healthy plugin finalized during reload")

                bridge.dispose(instance)
                self.assertTrue(healthy_marker.exists(), "healthy plugin finalizer did not run at disposal")
                wait_for_single_marker(healthy_marker)
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)
                bridge.close()
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)


if __name__ == "__main__":
    unittest.main()
