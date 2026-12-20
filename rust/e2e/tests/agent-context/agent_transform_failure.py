from pathlib import Path
import tempfile

from driver import Bridge
from finalizer_markers import assert_single_marker, wait_for_failed_plugin, wait_for_single_marker


def run_agent_transform_failure(testcase, root, rust_bin, bun, host, mode, broken, healthy, prefix):
    with tempfile.TemporaryDirectory(prefix=f"agent-context-{prefix}-") as temp:
        workspace = str(Path(temp).resolve())
        broken_marker = Path(workspace) / f"{prefix}-broken-marker"
        healthy_marker = Path(workspace) / f"{prefix}-healthy-marker"
        broken_rpc = f"fixture.agent-context.{prefix}.broken"
        healthy_rpc = f"fixture.agent-context.{prefix}.healthy"
        broken_agent = f"{prefix}-broken-agent"
        healthy_agent = f"{prefix}-healthy-agent"
        partial_agent = f"{prefix}-partial-agent"
        broken_description = f"{prefix.upper()} broken agent"
        healthy_description = f"{prefix.upper()} healthy agent"
        with Bridge(rust_bin, bun, host, root) as bridge:
            opened = bridge.call(
                "instance.open", timeout=70, mode=mode, directory=workspace,
                plugins=[str(Path(broken).resolve()), str(Path(healthy).resolve())],
            )
            instance = opened.get("instance")
            testcase.assertIsInstance(instance, str)

            for _ in range(2):
                catalog = bridge.call(
                    "rpc.call", instance=instance, rpcID=healthy_rpc,
                    method="healthyRead", input={}, timeoutMs=5000,
                )
                testcase.assertEqual(catalog["healthy"]["location"]["directory"], workspace)
                testcase.assertTrue(any(item.get("id") == healthy_agent for item in catalog["list"]["data"]))
                testcase.assertFalse(broken_marker.exists())
                testcase.assertFalse(healthy_marker.exists())
            initial = bridge.call(
                "rpc.call", instance=instance, rpcID=healthy_rpc,
                method="read", input={}, timeoutMs=5000,
            )
            testcase.assertEqual(initial["broken"]["data"]["description"], broken_description)
            testcase.assertEqual(initial["healthy"]["data"]["description"], healthy_description)
            testcase.assertEqual(initial["broken"]["location"], initial["healthy"]["location"])
            testcase.assertEqual(initial["broken"]["location"]["directory"], workspace)
            testcase.assertEqual(initial["list"]["location"]["directory"], workspace)
            testcase.assertTrue(any(item.get("id") == broken_agent for item in initial["list"]["data"]))
            testcase.assertTrue(any(item.get("id") == healthy_agent for item in initial["list"]["data"]))
            broken_read = bridge.call(
                "rpc.call", instance=instance, rpcID=broken_rpc,
                method="read", input={}, timeoutMs=5000,
            )
            testcase.assertEqual(broken_read["agent"]["data"]["description"], broken_description)
            testcase.assertEqual(broken_read["agent"]["location"]["directory"], workspace)
            testcase.assertEqual(bridge.call(
                "rpc.call", instance=instance, rpcID=broken_rpc,
                method="ping", input={}, timeoutMs=5000,
            ), "pong")

            bridge.call(
                "rpc.call", instance=instance, rpcID=broken_rpc,
                method="fail", input={}, timeoutMs=5000,
            )
            testcase.assertEqual(bridge.call(
                "rpc.call", instance=instance, rpcID=healthy_rpc,
                method="reload", input={}, timeoutMs=10000,
            ), {"voidResult": True})

            wait_for_single_marker(broken_marker)
            broken_plugin = wait_for_failed_plugin(bridge, instance, healthy_rpc, broken_rpc)
            testcase.assertIn("agent.transform", broken_plugin["error"])
            post_failure = bridge.call(
                "rpc.call", instance=instance, rpcID=healthy_rpc,
                method="healthyRead", input={}, timeoutMs=5000,
            )
            testcase.assertEqual(post_failure["healthy"]["data"]["description"], healthy_description)
            testcase.assertTrue(any(item.get("id") == healthy_agent for item in post_failure["list"]["data"]))
            testcase.assertFalse(any(item.get("id") in {broken_agent, partial_agent} for item in post_failure["list"]["data"]))

            with testcase.assertRaisesRegex(AssertionError, "public bridge operation rpc.call failed with code CALL_FAILED"):
                bridge.call(
                    "rpc.call", instance=instance, rpcID=broken_rpc,
                    method="ping", input={}, timeoutMs=5000,
                )
            assert_single_marker(testcase, broken_marker)
            testcase.assertFalse(healthy_marker.exists(), "healthy plugin finalized before owner disposal")

            testcase.assertEqual(bridge.call(
                "rpc.call", instance=instance, rpcID=healthy_rpc,
                method="reload", input={}, timeoutMs=10000,
            ), {"voidResult": True})
            still_healthy = bridge.call(
                "rpc.call", instance=instance, rpcID=healthy_rpc,
                method="healthyRead", input={}, timeoutMs=5000,
            )
            testcase.assertEqual(still_healthy["healthy"]["data"]["description"], healthy_description)
            testcase.assertFalse(healthy_marker.exists(), "healthy plugin finalized during reload")

            bridge.dispose(instance)
            testcase.assertTrue(healthy_marker.exists(), "healthy plugin finalizer did not run at disposal")
            wait_for_single_marker(healthy_marker)
            assert_single_marker(testcase, broken_marker)
            assert_single_marker(testcase, healthy_marker)
            bridge.close()
            assert_single_marker(testcase, broken_marker)
            assert_single_marker(testcase, healthy_marker)
