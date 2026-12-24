from pathlib import Path
import re
import tempfile
import time
import unittest

from driver import Bridge, session, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
FALLBACK = Path(__file__).with_name("a18-fallback.ts").resolve()
BROKEN = Path(__file__).with_name("a18-broken.ts").resolve()
HEALTHY = Path(__file__).with_name("a18-healthy.ts").resolve()


class AgentContextA18(unittest.TestCase):
    def test_default_fallbacks_and_ineligible_catalog(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "promise", FALLBACK) as (bridge, workspace, instance):
            def read(method):
                return bridge.call(
                    "rpc.call",
                    instance=instance,
                    rpcID="fixture.agent-context.a18.fallback",
                    method=method,
                    input={},
                    timeoutMs=5000,
                )

            def assert_ids(result, expected):
                self.assertEqual({item["id"] for item in result["list"]["data"]}, set(expected))

            initial = read("read")
            self.assertEqual(initial["list"]["location"]["directory"], workspace)
            self.assertEqual(initial["list"]["data"][0]["id"], "build")
            build_ids = {
                "build",
                "a18-primary-agent",
                "a18-all-agent",
                "a18-hidden-agent",
                "a18-subagent-agent",
            }
            assert_ids(initial, build_ids)
            for method in ("missing", "hidden", "subagent"):
                selected = read(method)
                self.assertEqual(selected["list"]["data"][0]["id"], "build")
                self.assertIs(selected["defaultUndefined"], True)
                assert_ids(selected, build_ids)
                selected_agents = {item["id"]: item for item in selected["list"]["data"]}
                self.assertIs(selected_agents["a18-hidden-agent"]["hidden"], True)
                self.assertEqual(selected_agents["a18-hidden-agent"]["mode"], "primary")
                self.assertIs(selected_agents["a18-subagent-agent"]["hidden"], False)
                self.assertEqual(selected_agents["a18-subagent-agent"]["mode"], "subagent")

            selected_non_build = read("selectNonBuild")
            self.assertEqual(selected_non_build["list"]["data"][0]["id"], "a18-primary-agent")
            self.assertIs(selected_non_build["defaultUndefined"], True)
            assert_ids(selected_non_build, build_ids)

            cleared = read("clear")
            self.assertEqual(cleared["list"]["data"][0]["id"], "build")
            self.assertIs(cleared["defaultUndefined"], True)
            assert_ids(cleared, build_ids)
            cleared_again = read("clear")
            self.assertEqual(cleared_again["list"]["data"][0]["id"], "build")
            self.assertIs(cleared_again["defaultUndefined"], True)
            assert_ids(cleared_again, build_ids)

            without_build = read("removeBuild")
            no_build_ids = {
                "a18-0-hidden-agent",
                "a18-1-subagent-agent",
                "a18-2-primary-agent",
                "a18-3-all-agent",
            }
            assert_ids(without_build, no_build_ids)
            self.assertEqual(without_build["list"]["data"][0]["id"], "a18-2-primary-agent")
            self.assertFalse(any(item.get("id") == "build" for item in without_build["list"]["data"]))
            self.assertIs(without_build["defaultUndefined"], True)
            no_build_agents = {item["id"]: item for item in without_build["list"]["data"]}
            self.assertIs(no_build_agents["a18-0-hidden-agent"]["hidden"], True)
            self.assertEqual(no_build_agents["a18-0-hidden-agent"]["mode"], "primary")
            self.assertIs(no_build_agents["a18-1-subagent-agent"]["hidden"], False)
            self.assertEqual(no_build_agents["a18-1-subagent-agent"]["mode"], "subagent")

            unsuitable = read("unsuitable")
            self.assertIs(unsuitable["defaultUndefined"], True)
            assert_ids(unsuitable, no_build_ids)
            self.assertTrue(all(item["hidden"] is True for item in unsuitable["list"]["data"]))
            self.assertTrue(all(item["mode"] == "subagent" for item in unsuitable["list"]["data"]))
            self.assertFalse(any(
                item["mode"] in {"primary", "all"} and item["hidden"] is False
                for item in unsuitable["list"]["data"]
            ))

    def test_failed_default_change_rolls_back_to_healthy_fallback(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a18-failure-") as temp:
            workspace = str(Path(temp).resolve())
            broken_marker = Path(workspace) / "a18-broken-marker"
            healthy_marker = Path(workspace) / "a18-healthy-marker"
            broken_rpc = "fixture.agent-context.a18.broken"
            healthy_rpc = "fixture.agent-context.a18.healthy"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                try:
                    opened = bridge.call(
                        "instance.open",
                        timeout=70,
                        mode="promise",
                        directory=workspace,
                        plugins=[str(HEALTHY), str(BROKEN)],
                    )
                    instance = opened.get("instance")
                    self.assertIsInstance(instance, str)

                    initial = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="read", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(initial["fallback"]["location"]["directory"], workspace)
                    self.assertEqual(initial["fallback"]["data"]["description"], "A18 healthy fallback")
                    self.assertEqual(initial["target"]["data"]["description"], "A18 healthy target")
                    self.assertEqual(initial["list"]["data"][0]["id"], "a18-healthy-fallback")
                    self.assertEqual(bridge.call(
                        "rpc.call", instance=instance, rpcID=broken_rpc,
                        method="read", input={}, timeoutMs=5000,
                    )["agent"]["data"]["description"], "A18 broken agent")
                    self.assertEqual(bridge.call(
                        "rpc.call", instance=instance, rpcID=broken_rpc,
                        method="ping", input={}, timeoutMs=5000,
                    ), "pong")

                    bridge.call(
                        "rpc.call", instance=instance, rpcID=broken_rpc,
                        method="fail", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="reload", input={}, timeoutMs=10000,
                    ), {"voidResult": True})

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
                            self.fail("A18 broken plugin did not reach failed state")
                        time.sleep(0.02)
                    self.assertEqual(
                        failed["error"],
                        "Plugin disabled after agent.transform failed. Check server logs for details.",
                    )
                    self.assertRegex(failed["ref"], re.compile(r"^err_[0-9a-f]{8}$"))
                    self.assertNotIn("A18 private callback failure", failed["error"])

                    wait_for_single_marker(broken_marker)
                    post_failure = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="missing", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(post_failure["missing"], [True, True])
                    self.assertFalse(any(
                        item.get("id") in {"a18-broken-agent", "a18-partial-agent"}
                        for item in post_failure["list"]["data"]
                    ))
                    self.assertEqual(post_failure["list"]["data"][0]["id"], "a18-healthy-fallback")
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
                    self.assertEqual(healthy_after_failure["fallback"]["data"], initial["fallback"]["data"])
                    self.assertEqual(healthy_after_failure["target"]["data"], initial["target"]["data"])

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
                    after_second_reload = bridge.call(
                        "rpc.call", instance=instance, rpcID=healthy_rpc,
                        method="read", input={}, timeoutMs=5000,
                    )
                    self.assertEqual(after_second_reload["list"]["data"][0]["id"], "a18-healthy-fallback")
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
