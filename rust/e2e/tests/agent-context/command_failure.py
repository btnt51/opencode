from pathlib import Path
import tempfile
import time

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
HEALTHY = {"name": "dc-command", "description": "fixture command"}
BROKEN = {"name": "dc-broken", "description": "broken command"}
CALL_FAILED = r"public bridge operation rpc\.call failed with code CALL_FAILED\b"


def assert_command_failure(case, row, mode, *, repeat_before_failure=False, reload_before_failure=False):
    broken = f"fixture.agent-context.{row}.broken"
    healthy = f"fixture.agent-context.{row}.healthy"
    observe_replay = row == "a38"
    active = {"id": healthy, "status": "active"}
    failed = {
        "id": broken,
        "status": "failed",
        "error": "Plugin disabled after command.transform failed. Check server logs for details.",
    }
    after_failure = [failed, active] if observe_replay else [failed]
    plugins = [str(Path(__file__).with_name(f"{row}-{name}.ts").resolve()) for name in ("broken", "healthy")]
    with tempfile.TemporaryDirectory(prefix=f"agent-context-{row}-") as temp:
        workspace = Path(temp).resolve()
        broken_marker = workspace / f"{row}-broken-marker"
        healthy_marker = workspace / f"{row}-healthy-marker"
        trace = workspace / f"{row}-failure-trace"
        executed = workspace / f"{row}-executed"
        with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
            opened = bridge.call(
                "instance.open", timeout=70, directory=str(workspace), mode=mode, plugins=plugins,
            )
            instance = opened["instance"]
            case.assertIsInstance(instance, str)

            def invoke(method, rpc=healthy, *, deadline=None):
                timeout_ms = 10000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                case.assertGreater(timeout_ms, 0, f"{row} deadline expired waiting for {method}")
                return bridge.call(
                    "rpc.call", instance=instance, rpcID=rpc, method=method, input={},
                    timeoutMs=timeout_ms, timeout=timeout_ms / 1000,
                )

            def assert_single_failure():
                if observe_replay:
                    case.assertEqual(trace.read_text(), "entered\nadded\n")
                    case.assertFalse(executed.exists())

            case.assertEqual(invoke("ping", broken), "pong")
            initial = invoke("read")
            case.assertEqual(initial["location"]["directory"], str(workspace))
            case.assertIsInstance(initial["data"], list)
            names = {HEALTHY["name"], BROKEN["name"], "dc-partial"}
            case.assertCountEqual(
                [entry for entry in initial["data"] if entry["name"] in names], [HEALTHY, BROKEN],
            )
            case.assertFalse(broken_marker.exists())
            case.assertFalse(healthy_marker.exists())
            if reload_before_failure:
                case.assertIs(invoke("reload"), True)
                case.assertEqual(invoke("ping", broken), "pong")
            if repeat_before_failure or reload_before_failure:
                case.assertEqual(invoke("read"), initial)
                case.assertFalse(broken_marker.exists())
                case.assertFalse(healthy_marker.exists())
            if observe_replay:
                case.assertCountEqual(invoke("plugins"), [active, {"id": broken, "status": "active"}])
                case.assertFalse(trace.exists())
                case.assertFalse(executed.exists())
            case.assertEqual(invoke("fail", broken), "armed")
            case.assertIs(invoke("reload"), True)

            deadline = time.monotonic() + 5
            while True:
                status = invoke("plugins", deadline=deadline)
                case.assertLessEqual(time.monotonic(), deadline, f"{row} failed state took over 5 seconds")
                if any(plugin["status"] == "failed" for plugin in status):
                    break
                time.sleep(min(0.02, max(0, deadline - time.monotonic())))
            case.assertCountEqual(status, after_failure)
            assert_single_failure()
            wait_for_single_marker(broken_marker)
            case.assertFalse(healthy_marker.exists())
            deadline = time.monotonic() + 5
            with case.assertRaisesRegex(AssertionError, CALL_FAILED):
                while True:
                    case.assertEqual(invoke("ping", broken, deadline=deadline), "pong")
                    time.sleep(min(0.02, max(0, deadline - time.monotonic())))
            case.assertLessEqual(time.monotonic(), deadline, f"{row} RPC removal took over 5 seconds")

            recovered = {
                "location": initial["location"],
                "data": [entry for entry in initial["data"] if entry["name"] != BROKEN["name"]],
            }
            case.assertEqual(invoke("read"), recovered)
            case.assertEqual(invoke("read"), recovered)
            if observe_replay:
                case.assertEqual(invoke("refresh"), "ready")
            case.assertIs(invoke("reload"), True)
            if observe_replay:
                case.assertEqual(invoke("calls"), 1)
                recovered["data"] = [
                    {**HEALTHY, "description": "refreshed command"} if entry["name"] == HEALTHY["name"] else entry
                    for entry in recovered["data"]
                ]
            case.assertEqual(invoke("read"), recovered)
            case.assertCountEqual(invoke("plugins"), after_failure)
            with case.assertRaisesRegex(AssertionError, CALL_FAILED):
                invoke("ping", broken)
            assert_single_failure()
            assert_single_marker(case, broken_marker)
            case.assertFalse(healthy_marker.exists())

            bridge.dispose(instance)
            wait_for_single_marker(healthy_marker)
            assert_single_marker(case, broken_marker)
            assert_single_marker(case, healthy_marker)
            bridge.close()
            assert_single_failure()
            assert_single_marker(case, broken_marker)
            assert_single_marker(case, healthy_marker)
