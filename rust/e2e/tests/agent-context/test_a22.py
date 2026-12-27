import json
from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_failed_plugin, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = Path(__file__).with_name("a22-broken.ts").resolve()
HEALTHY = Path(__file__).with_name("a22-healthy.ts").resolve()


class AgentContextA22(unittest.TestCase):
    def test_editor_get_during_transform_failure_isolates_the_failed_plugin(self):
        broken = "fixture.agent-context.a22.broken"
        healthy = "fixture.agent-context.a22.healthy"
        with tempfile.TemporaryDirectory(prefix="agent-context-a22-") as temp:
            workspace = Path(temp).resolve()
            reads = workspace / "a22-reads.jsonl"
            broken_marker = workspace / "a22-broken-marker"
            healthy_marker = workspace / "a22-healthy-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, mode="promise", directory=str(workspace),
                    plugins=[str(HEALTHY), str(BROKEN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(rpc, method):
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID=rpc, method=method,
                        input={}, timeoutMs=10000,
                    )

                def assert_healthy(result):
                    self.assertEqual(result["agent"]["location"]["directory"], str(workspace))
                    self.assertEqual(result["list"]["location"], result["agent"]["location"])
                    self.assertEqual(result["agent"]["data"]["id"], "a22-healthy-agent")
                    self.assertEqual(result["agent"]["data"]["description"], "A22 healthy agent")
                    self.assertIn(result["agent"]["data"], result["list"]["data"])
                    self.assertFalse(healthy_marker.exists())

                before = invoke(broken, "read")
                self.assertTrue(before["checks"])
                for check in before["checks"]:
                    self.assertIs(check["missing"], True)
                    self.assertEqual(check["before"], "a22-removed")
                    self.assertIs(check["removed"], True)
                self.assertEqual(before["agent"]["location"]["directory"], str(workspace))
                self.assertEqual(before["agent"]["data"]["id"], "a22-broken-agent")
                self.assertEqual(before["agent"]["data"]["description"], "A22 broken agent")
                self.assertEqual(invoke(broken, "ping"), "pong")
                initial = invoke(healthy, "read")
                assert_healthy(initial)
                self.assertEqual(initial["missing"], [False, True])
                self.assertIn(before["agent"]["data"], initial["list"]["data"])
                self.assertNotIn("a22-removed", [item["id"] for item in initial["list"]["data"]])
                self.assertFalse(broken_marker.exists())
                self.assertFalse(reads.exists())

                self.assertEqual(invoke(broken, "fail"), "failure enabled")
                self.assertIs(invoke(healthy, "reload")["voidResult"], True)
                failed = wait_for_failed_plugin(bridge, instance, healthy, broken)
                self.assertEqual(failed["status"], "failed")
                self.assertEqual(
                    failed["error"],
                    "Plugin disabled after agent.transform failed. Check server logs for details.",
                )
                self.assertRegex(failed["ref"], r"^err_[0-9a-f]{8}$")
                wait_for_single_marker(broken_marker)

                def assert_isolated():
                    self.assertEqual(
                        [json.loads(line) for line in reads.read_text().splitlines()],
                        [{"id": "a22-partial-agent", "mode": "primary", "description": "A22 partial agent"}],
                    )
                    self.assertEqual(invoke(healthy, "plugins"), [failed])
                    with self.assertRaisesRegex(AssertionError, r"public bridge operation rpc\.call failed with code CALL_FAILED$"):
                        invoke(broken, "ping")
                    result = invoke(healthy, "read")
                    assert_healthy(result)
                    self.assertEqual(result["missing"], [True, True])
                    ids = [item["id"] for item in result["list"]["data"]]
                    self.assertNotIn("a22-broken-agent", ids)
                    self.assertNotIn("a22-partial-agent", ids)
                    assert_single_marker(self, broken_marker)

                assert_isolated()
                self.assertIs(invoke(healthy, "reload")["voidResult"], True)
                assert_isolated()
                bridge.dispose(instance)
                wait_for_single_marker(healthy_marker)
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)
                bridge.close()
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)


if __name__ == "__main__":
    unittest.main()
