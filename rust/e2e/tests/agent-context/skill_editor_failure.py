from pathlib import Path
import tempfile
import time

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
HEALTHY = {"id": "dc-good", "name": "DC Good", "path": "/tmp/dc-good/SKILL.md", "content": "first"}
BROKEN = {"id": "dc-broken", "name": "DC Broken", "path": "/tmp/dc-broken/SKILL.md", "content": "broken"}
CALL_FAILED = r"public bridge operation rpc\.call failed with code CALL_FAILED\b"


def check_skill_editor_failure(self, case, mode, confirmed, *, baseline_rpc=False, control=None):
    broken = f"fixture.agent-context.{case}.broken"
    healthy = f"fixture.agent-context.{case}.healthy"
    active = {"id": healthy, "status": "active"}
    failed = {
        "id": broken,
        "status": "failed",
        "error": "Plugin disabled after skill.transform failed. Check server logs for details.",
    }
    after_failure = [failed, active]
    plugins = [str(Path(__file__).with_name(f"{case}-{name}.ts").resolve()) for name in ("broken", "healthy")]
    with tempfile.TemporaryDirectory(prefix=f"agent-context-{case}-") as temp:
        workspace = Path(temp).resolve()
        broken_marker = workspace / f"{case}-broken-marker"
        healthy_marker = workspace / f"{case}-healthy-marker"
        trace = workspace / f"{case}-failure-trace"
        with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
            opened = bridge.call(
                "instance.open", timeout=70, directory=str(workspace), mode=mode, plugins=plugins,
            )
            instance = opened["instance"]
            self.assertIsInstance(instance, str)

            def invoke(method, rpc=healthy, *, deadline=None):
                timeout_ms = 10000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                self.assertGreater(timeout_ms, 0, f"{case} deadline expired waiting for {method}")
                return bridge.call(
                    "rpc.call", instance=instance, rpcID=rpc, method=method, input={},
                    timeoutMs=timeout_ms, timeout=timeout_ms / 1000,
                )

            def assert_single_failure():
                self.assertEqual(trace.read_text(), f"entered\n{confirmed}\n")

            self.assertEqual(invoke("ping", broken), "pong")
            self.assertEqual(invoke("ping"), "pong")
            initial = invoke("read")
            self.assertEqual(initial["location"]["directory"], str(workspace))
            self.assertIsInstance(initial["data"], list)
            contributions = [BROKEN] if control is None else [BROKEN, control]
            contributed_ids = {entry["id"] for entry in contributions}
            ids = {HEALTHY["id"], *contributed_ids, "dc-partial"}
            if baseline_rpc:
                baseline = invoke("baseline", broken)
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                self.assertTrue(ids.isdisjoint(entry["id"] for entry in baseline["data"]))
                self.assertEqual(initial, {**baseline, "data": [*baseline["data"], *contributions, HEALTHY]})
                recovered = {**baseline, "data": [*baseline["data"], HEALTHY]}
            else:
                recovered = {
                    "location": initial["location"],
                    "data": [entry for entry in initial["data"] if entry["id"] not in contributed_ids],
                }
            self.assertEqual(
                [entry for entry in initial["data"] if entry["id"] in ids], [*contributions, HEALTHY],
            )
            self.assertFalse(broken_marker.exists())
            self.assertFalse(healthy_marker.exists())
            self.assertCountEqual(invoke("plugins"), [active, {"id": broken, "status": "active"}])
            self.assertFalse(trace.exists())
            before = invoke("calls", broken)
            self.assertIs(type(before), int)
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

            self.assertEqual(invoke("fail", broken), "armed")
            self.assertFalse(broken_marker.exists())
            self.assertFalse(healthy_marker.exists())
            self.assertFalse(trace.exists())
            self.assertIs(invoke("reload"), True)
            deadline = time.monotonic() + 5
            self.assertEqual(invoke("read", deadline=deadline), recovered)

            while True:
                status = invoke("plugins", deadline=deadline)
                self.assertLessEqual(time.monotonic(), deadline, f"{case} failed state took over 5 seconds")
                if any(plugin["status"] == "failed" for plugin in status):
                    break
                time.sleep(min(0.02, max(0, deadline - time.monotonic())))
            self.assertCountEqual(status, after_failure)
            assert_single_failure()
            with self.assertRaisesRegex(AssertionError, CALL_FAILED):
                while True:
                    self.assertEqual(invoke("ping", broken, deadline=deadline), "pong")
                    time.sleep(min(0.02, max(0, deadline - time.monotonic())))
            self.assertLessEqual(time.monotonic(), deadline, f"{case} RPC removal took over 5 seconds")

            wait_for_single_marker(broken_marker, timeout=deadline - time.monotonic())
            self.assertLessEqual(time.monotonic(), deadline, f"{case} finalization took over 5 seconds")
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
