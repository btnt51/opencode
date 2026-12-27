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
    failed = {
        "id": broken,
        "status": "failed",
        "error": "Plugin disabled after command.transform failed. Check server logs for details.",
    }
    plugins = [str(Path(__file__).with_name(f"{row}-{name}.ts").resolve()) for name in ("broken", "healthy")]
    with tempfile.TemporaryDirectory(prefix=f"agent-context-{row}-") as temp:
        workspace = Path(temp).resolve()
        broken_marker = workspace / f"{row}-broken-marker"
        healthy_marker = workspace / f"{row}-healthy-marker"
        with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
            opened = bridge.call(
                "instance.open", timeout=70, directory=str(workspace), mode=mode, plugins=plugins,
            )
            instance = opened["instance"]
            case.assertIsInstance(instance, str)

            def invoke(method, rpc=healthy):
                return bridge.call(
                    "rpc.call", instance=instance, rpcID=rpc, method=method, input={}, timeoutMs=10000,
                )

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
            case.assertEqual(invoke("fail", broken), "armed")
            case.assertIs(invoke("reload"), True)

            deadline = time.monotonic() + 5
            while True:
                status = invoke("plugins")
                if any(plugin["status"] == "failed" for plugin in status):
                    break
                if time.monotonic() >= deadline:
                    case.fail(f"{row} command transform owner did not reach failed state")
                time.sleep(0.02)
            case.assertEqual(status, [failed])
            wait_for_single_marker(broken_marker)
            case.assertFalse(healthy_marker.exists())
            deadline = time.monotonic() + 5
            with case.assertRaisesRegex(AssertionError, CALL_FAILED):
                while time.monotonic() < deadline:
                    case.assertEqual(invoke("ping", broken), "pong")
                    time.sleep(0.02)

            recovered = {
                "location": initial["location"],
                "data": [entry for entry in initial["data"] if entry["name"] != BROKEN["name"]],
            }
            case.assertEqual(invoke("read"), recovered)
            case.assertEqual(invoke("read"), recovered)
            case.assertIs(invoke("reload"), True)
            case.assertEqual(invoke("read"), recovered)
            case.assertEqual(invoke("plugins"), [failed])
            with case.assertRaisesRegex(AssertionError, CALL_FAILED):
                invoke("ping", broken)
            assert_single_marker(case, broken_marker)
            case.assertFalse(healthy_marker.exists())

            bridge.dispose(instance)
            wait_for_single_marker(healthy_marker)
            assert_single_marker(case, broken_marker)
            assert_single_marker(case, healthy_marker)
            bridge.close()
            assert_single_marker(case, broken_marker)
            assert_single_marker(case, healthy_marker)
