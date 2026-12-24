from pathlib import Path
import re
import tempfile
import time
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = Path(__file__).with_name("a14-broken.ts").resolve()
HEALTHY = Path(__file__).with_name("a14-healthy.ts").resolve()


class AgentContextA14(unittest.TestCase):
    def test_failed_agent_transform_is_isolated_and_redacted(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a14-") as temp:
            workspace = str(Path(temp).resolve())
            broken_marker = Path(workspace) / "a14-broken-marker"
            healthy_marker = Path(workspace) / "a14-healthy-marker"
            broken_rpc = "fixture.agent-context.a14.broken"
            healthy_rpc = "fixture.agent-context.a14.healthy"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                try:
                    opened = bridge.call(
                        "instance.open",
                        timeout=70,
                        mode="promise",
                        directory=workspace,
                        plugins=[str(BROKEN), str(HEALTHY)],
                    )
                    instance = opened.get("instance")
                    self.assertIsInstance(instance, str)

                    broken_initial = bridge.call(
                        "rpc.call", instance=instance, rpcID=broken_rpc,
                        method="read", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(broken_initial["agent"]["location"]["directory"], workspace)
                    self.assertEqual(broken_initial["agent"]["data"]["description"], "A14 broken agent")
                    self.assertEqual(bridge.call(
                        "rpc.call", instance=instance, rpcID=broken_rpc,
                        method="ping", input={}, timeoutMs=5000,
                    ), "pong")
                    healthy_initial = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="read", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(healthy_initial["agent"]["location"]["directory"], workspace)
                    self.assertEqual(healthy_initial["agent"]["data"]["description"], "A14 healthy agent")
                    self.assertEqual(healthy_initial["list"]["location"]["directory"], workspace)
                    self.assertTrue(any(
                        item.get("id") == "a14-broken-agent" for item in healthy_initial["list"]["data"]
                    ))
                    self.assertTrue(any(
                        item.get("id") == "a14-healthy-agent" for item in healthy_initial["list"]["data"]
                    ))

                    bridge.call(
                        "rpc.call", instance=instance, rpcID=broken_rpc,
                        method="fail", input={}, timeoutMs=5000,
                    )
                    reloaded = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="reload", input={}, timeoutMs=10000,
                    )
                    self.assertEqual(reloaded, {"voidResult": True})

                    deadline = time.monotonic() + 5
                    while True:
                        plugins = bridge.call(
                            "rpc.call", instance=instance, rpcID=healthy_rpc,
                            method="plugins", input={}, timeoutMs=5000,
                        )
                        failed = next((item for item in plugins if item["id"] == broken_rpc), None)
                        if failed and failed["status"] == "failed":
                            break
                        if time.monotonic() >= deadline:
                            self.fail("A14 broken plugin did not reach failed state")
                        time.sleep(0.02)
                    self.assertEqual(
                        failed["error"],
                        "Plugin disabled after agent.transform failed. Check server logs for details.",
                    )
                    self.assertRegex(failed["ref"], re.compile(r"^err_[0-9a-f]{8}$"))
                    self.assertNotIn("A14 private callback failure", failed["error"])

                    wait_for_single_marker(broken_marker)
                    missing = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="missing", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(missing["missing"], [True, True])
                    self.assertFalse(any(
                        item.get("id") in {"a14-broken-agent", "a14-partial-agent"}
                        for item in missing["list"]["data"]
                    ))
                    self.assertTrue(any(
                        item.get("id") == "a14-healthy-agent" for item in missing["list"]["data"]
                    ))
                    with self.assertRaisesRegex(
                        AssertionError,
                        "public bridge operation rpc.call failed with code CALL_FAILED",
                    ):
                        bridge.call(
                            "rpc.call", instance=instance, rpcID=broken_rpc,
                            method="ping", input={}, timeoutMs=5000,
                        )
                    healthy_after_failure = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="read", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(
                        healthy_after_failure["agent"]["data"],
                        healthy_initial["agent"]["data"],
                    )

                    second_reload = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="reload", input={}, timeoutMs=10000,
                    )
                    self.assertEqual(second_reload, {"voidResult": True})
                    still_failed = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="plugins", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(still_failed, [failed])
                    assert_single_marker(self, broken_marker)
                    self.assertFalse(healthy_marker.exists())

                    bridge.dispose(instance)
                    wait_for_single_marker(healthy_marker)
                    assert_single_marker(self, broken_marker)
                    assert_single_marker(self, healthy_marker)
                    bridge.close()
                    assert_single_marker(self, broken_marker)
                    assert_single_marker(self, healthy_marker)
                except BaseException:
                    bridge.abort()
                    raise


if __name__ == "__main__":
    unittest.main()
