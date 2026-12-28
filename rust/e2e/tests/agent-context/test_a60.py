from pathlib import Path
import tempfile
import time
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
HEALTHY = {"id": "dc-good", "name": "DC Good", "path": "/tmp/dc-good/SKILL.md", "content": "first"}
BROKEN = {"id": "dc-broken", "name": "DC Broken", "path": "/tmp/dc-broken/SKILL.md", "content": "broken"}
CALL_FAILED = r"public bridge operation rpc\.call failed with code CALL_FAILED\b"


class AgentContextA60(unittest.TestCase):
    def test_effect_skill_reload_finalizes_only_failed_owner_after_success(self):
        broken = "fixture.agent-context.a56.broken"
        healthy = "fixture.agent-context.a56.healthy"
        active = {"id": healthy, "status": "active"}
        failed = {
            "id": broken,
            "status": "failed",
            "error": "Plugin disabled after skill.transform failed. Check server logs for details.",
        }
        after_failure = [failed, active]
        plugins = [str(Path(__file__).with_name(f"a56-{name}.ts").resolve()) for name in ("broken", "healthy")]
        with tempfile.TemporaryDirectory(prefix="agent-context-a60-") as temp:
            workspace = Path(temp).resolve()
            broken_marker = workspace / "a56-broken-marker"
            healthy_marker = workspace / "a56-healthy-marker"
            trace = workspace / "a56-failure-trace"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=plugins,
                )
                instance = opened["instance"]
                self.assertIsInstance(instance, str)

                def invoke(method, rpc=healthy, *, deadline=None):
                    timeout_ms = 10000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                    self.assertGreater(timeout_ms, 0, f"a60 deadline expired waiting for {method}")
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID=rpc, method=method, input={},
                        timeoutMs=timeout_ms, timeout=timeout_ms / 1000,
                    )

                def assert_single_failure():
                    self.assertEqual(trace.read_text(), "entered\nadded\n")

                self.assertEqual(invoke("ping", broken), "pong")
                self.assertEqual(invoke("ping"), "pong")
                initial = invoke("read")
                self.assertEqual(initial["location"]["directory"], str(workspace))
                self.assertIsInstance(initial["data"], list)
                ids = {HEALTHY["id"], BROKEN["id"], "dc-partial"}
                self.assertEqual(
                    [entry for entry in initial["data"] if entry["id"] in ids], [BROKEN, HEALTHY],
                )
                self.assertFalse(broken_marker.exists())
                self.assertFalse(healthy_marker.exists())
                self.assertCountEqual(invoke("plugins"), [active, {"id": broken, "status": "active"}])
                self.assertFalse(trace.exists())

                before = invoke("calls", broken)
                self.assertIs(invoke("reload"), True)
                replayed = invoke("calls", broken)
                self.assertEqual(replayed, before + 1)
                self.assertEqual(invoke("read"), initial)
                self.assertEqual(invoke("read"), initial)
                self.assertEqual(invoke("calls", broken), replayed)
                self.assertEqual(invoke("ping", broken), "pong")
                self.assertEqual(invoke("ping"), "pong")
                self.assertCountEqual(invoke("plugins"), [active, {"id": broken, "status": "active"}])
                self.assertFalse(trace.exists())
                self.assertFalse(broken_marker.exists())
                self.assertFalse(healthy_marker.exists())

                recovered = {
                    "location": initial["location"],
                    "data": [entry for entry in initial["data"] if entry["id"] != BROKEN["id"]],
                }
                self.assertEqual(invoke("fail", broken), "armed")
                self.assertIs(invoke("reload"), True)
                self.assertEqual(invoke("read"), recovered)

                deadline = time.monotonic() + 5
                while True:
                    status = invoke("plugins", deadline=deadline)
                    self.assertLessEqual(time.monotonic(), deadline, "a60 failed state took over 5 seconds")
                    if any(plugin["status"] == "failed" for plugin in status):
                        break
                    time.sleep(min(0.02, max(0, deadline - time.monotonic())))
                self.assertCountEqual(status, after_failure)
                assert_single_failure()
                deadline = time.monotonic() + 5
                with self.assertRaisesRegex(AssertionError, CALL_FAILED):
                    while True:
                        self.assertEqual(invoke("ping", broken, deadline=deadline), "pong")
                        time.sleep(min(0.02, max(0, deadline - time.monotonic())))
                self.assertLessEqual(time.monotonic(), deadline, "a60 RPC removal took over 5 seconds")

                wait_for_single_marker(broken_marker)
                self.assertFalse(healthy_marker.exists())
                self.assertEqual(invoke("ping"), "pong")
                self.assertEqual(invoke("read"), recovered)
                self.assertEqual(invoke("read"), recovered)
                self.assertEqual(invoke("refresh"), "ready")
                self.assertIs(invoke("reload"), True)
                recovered["data"] = [
                    {**HEALTHY, "content": "second"} if entry["id"] == HEALTHY["id"] else entry
                    for entry in recovered["data"]
                ]
                self.assertEqual(invoke("read"), recovered)
                self.assertCountEqual(invoke("plugins"), after_failure)
                self.assertEqual(invoke("ping"), "pong")
                with self.assertRaisesRegex(AssertionError, CALL_FAILED):
                    invoke("ping", broken)
                assert_single_failure()
                assert_single_marker(self, broken_marker)
                self.assertFalse(healthy_marker.exists())

                bridge.dispose(instance)
                wait_for_single_marker(healthy_marker)
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)
                bridge.close()
                assert_single_failure()
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)
