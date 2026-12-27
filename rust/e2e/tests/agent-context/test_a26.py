import json
from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_failed_plugin, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = Path(__file__).with_name("a26-broken.ts").resolve()
HEALTHY = Path(__file__).with_name("a26-healthy.ts").resolve()


class AgentContextA26(unittest.TestCase):
    def test_editor_list_during_transform_failure_isolates_the_failed_plugin(self):
        broken = "fixture.agent-context.a26.broken"
        healthy = "fixture.agent-context.a26.healthy"
        with tempfile.TemporaryDirectory(prefix="agent-context-a26-") as temp:
            workspace = Path(temp).resolve()
            reads = workspace / "a26-reads.jsonl"
            broken_marker = workspace / "a26-broken-marker"
            healthy_marker = workspace / "a26-healthy-marker"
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
                    self.assertEqual(result["agent"]["data"]["id"], "a26-healthy-agent")
                    self.assertEqual(result["agent"]["data"]["description"], "A26 healthy agent")
                    self.assertIn(result["agent"]["data"], result["list"]["data"])
                    self.assertFalse(healthy_marker.exists())

                before = invoke(broken, "read")
                self.assertTrue(before["checks"])
                for check in before["checks"]:
                    for stage in ("before", "added", "removed"):
                        self.assertIs(check[stage]["array"], True)
                        self.assertIsInstance(check[stage]["ids"], list)
                        self.assertNotIn("a26-broken-agent", check[stage]["ids"])
                        self.assertNotIn("a26-partial-agent", check[stage]["ids"])
                    self.assertNotIn("a26-removed", check["before"]["ids"])
                    self.assertIn("a26-removed", check["added"]["ids"])
                    self.assertNotIn("a26-removed", check["removed"]["ids"])
                self.assertEqual(before["agent"]["location"]["directory"], str(workspace))
                self.assertEqual(before["agent"]["data"]["id"], "a26-broken-agent")
                self.assertEqual(before["agent"]["data"]["description"], "A26 broken agent")
                self.assertEqual(invoke(broken, "ping"), "pong")
                initial = invoke(healthy, "read")
                assert_healthy(initial)
                self.assertEqual(initial["missing"], [False, True])
                self.assertIn(before["agent"]["data"], initial["list"]["data"])
                self.assertNotIn("a26-removed", [item["id"] for item in initial["list"]["data"]])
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
                    snapshots = [json.loads(line) for line in reads.read_text().splitlines()]
                    self.assertEqual(len(snapshots), 1)
                    self.assertIs(snapshots[0]["array"], True)
                    self.assertIn(
                        {"id": "a26-partial-agent", "mode": "primary", "description": "A26 partial agent"},
                        snapshots[0]["agents"],
                    )
                    self.assertEqual(invoke(healthy, "plugins"), [failed])
                    with self.assertRaisesRegex(AssertionError, r"public bridge operation rpc\.call failed with code CALL_FAILED$"):
                        invoke(broken, "ping")
                    result = invoke(healthy, "read")
                    assert_healthy(result)
                    self.assertEqual(result["missing"], [True, True])
                    ids = [item["id"] for item in result["list"]["data"]]
                    self.assertNotIn("a26-broken-agent", ids)
                    self.assertNotIn("a26-partial-agent", ids)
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
