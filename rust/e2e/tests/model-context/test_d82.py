import json
from pathlib import Path
import tempfile
import time
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = "fixture.model-context.d82.broken"
HEALTHY = "fixture.model-context.d82.healthy"
CALL_FAILED = r"\Apublic bridge operation rpc\.call failed with code CALL_FAILED\Z"


class ModelContextD82(unittest.TestCase):
    def test_default_get_fallbacks(self):
        plugin = Path(__file__).with_name("d82-matrix.ts").resolve()
        with tempfile.TemporaryDirectory(prefix="model-context-d82-matrix-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d82-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(plugin)],
                )["instance"]
                self.assertFalse(marker.exists())
                result = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.model-context.d82",
                    method="matrix", input={}, timeoutMs=5000,
                )
                self.assertEqual(result, {"directory": str(workspace)})
                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)

    def test_default_get_selections_rolled_back_after_transform_failure(self):
        plugins = [str(Path(__file__).with_name(f"d82-{name}.ts").resolve()) for name in ("broken", "healthy")]
        with tempfile.TemporaryDirectory(prefix="model-context-d82-") as temp:
            workspace = Path(temp).resolve()
            broken = workspace / "d82-broken-marker"
            healthy = workspace / "d82-healthy-marker"
            trace = workspace / "d82-broken-trace"
            pings = workspace / "d82-broken-pings"
            starts = workspace / "d82-broken-starts"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=plugins,
                )["instance"]

                def invoke(method, rpc=HEALTHY, deadline=None):
                    timeout = 5000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                    self.assertGreater(timeout, 0, f"deadline expired waiting for {method}")
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID=rpc, method=method, input={},
                            timeoutMs=timeout, timeout=timeout / 1000,
                        )
                    except AssertionError as error:
                        raise AssertionError(f"{rpc}.{method}: {error}") from None
                    self.assertFalse(healthy.exists())
                    return result

                def check_disabled_rpc(deadline=None):
                    while True:
                        timeout = 5000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                        self.assertGreater(timeout, 0, "deadline expired waiting for RPC removal")
                        before = pings.read_bytes()
                        try:
                            bridge.call(
                                "rpc.call", instance=instance, rpcID=BROKEN, method="ping", input={},
                                timeoutMs=timeout, timeout=timeout / 1000,
                            )
                        except AssertionError as error:
                            self.assertRegex(str(error), CALL_FAILED)
                            self.assertEqual(pings.read_bytes(), before)
                            return before
                        if deadline is None:
                            self.fail("disabled plugin RPC succeeded")
                        time.sleep(min(0.02, max(0, deadline - time.monotonic())))

                def check_catalog(result, name):
                    self.assertEqual(result["cleanInputs"], [True] * (result["afterDefault"] - calls))
                    self.assertIs(result["sourceMatches"], True, result)
                    self.assertIs(result["baselineMatches"], True, result)
                    self.assertEqual(result["chat"], ["f", "z", "W-z"], result)
                    self.assertEqual(result["chosen"], name, result)
                    self.assertIs(result["defaultMatches"], True, result)
                    self.assertEqual(result["image"], ["i"], result)
                    self.assertIs(result["chatMatches"], True, result)
                    self.assertIs(result["imageMatches"], True, result)

                def check_reads(count, name):
                    for _ in range(2):
                        result = invoke("read")
                        check_catalog(result, name)
                        for key in ("beforeList", "afterList", "afterImage", "afterDefault"):
                            self.assertEqual(result[key], count, result)
                    self.assertEqual(invoke("ping"), count)

                def check_failure():
                    self.assertEqual(pings.read_bytes(), frozen)
                    self.assertEqual(starts.read_text().splitlines(), ["A", "B"])
                    self.assertEqual(json.loads(trace.read_text()), {"providerID": "fixture-d82", "modelID": "i"})
                    assert_single_marker(self, broken)

                initial = invoke("read")
                calls = initial["afterList"]
                self.assertEqual(initial["afterImage"], calls)
                self.assertEqual(initial["afterDefault"], calls)
                check_catalog(initial, "W-z")

                def ping_broken():
                    before = pings.read_bytes() if pings.exists() else b""
                    result = invoke("ping", BROKEN)
                    self.assertEqual(pings.read_bytes(), before + b"ping\n")
                    return result

                original = ping_broken()
                self.assertEqual(invoke("ping"), calls)
                self.assertGreater(original, 0)
                self.assertGreater(calls, 0)
                check_reads(calls, "W-z")
                self.assertEqual(ping_broken(), original)
                self.assertEqual(pings.read_text().splitlines(), ["ping", "ping"])
                self.assertIs(invoke("arm", BROKEN), True)
                self.assertFalse(starts.exists())
                self.assertFalse(trace.exists())
                self.assertFalse(broken.exists())
                self.assertFalse(healthy.exists())

                first = invoke("reload")
                deadline = time.monotonic() + 5
                self.assertIs(first["isUndefined"], True, first)
                self.assertEqual(first["before"], calls, first)
                self.assertLessEqual(calls + 1, first["after"], first)
                self.assertLessEqual(first["after"], first["beforeList"], first)
                self.assertLessEqual(first["beforeList"], first["afterList"], first)
                self.assertLessEqual(first["afterList"], first["afterImage"], first)
                self.assertLessEqual(first["afterImage"], first["afterDefault"], first)
                self.assertLessEqual(first["afterDefault"], calls + 2, first)
                check_catalog(first, "z")
                while True:
                    state = invoke("status", deadline=deadline)
                    if state["status"] == "failed":
                        break
                    self.assertLess(time.monotonic(), deadline, state)
                    time.sleep(min(0.02, max(0, deadline - time.monotonic())))
                self.assertEqual(state["error"], "Plugin disabled after model.transform failed. Check server logs for details.")
                self.assertNotIn("D82 model transform failure", state["error"])
                self.assertRegex(state["ref"], r"\Aerr_[0-9a-f]{8}\Z")
                self.assertEqual(state["healthy"], "active")
                frozen = check_disabled_rpc(deadline)
                wait_for_single_marker(broken, timeout=deadline - time.monotonic())
                self.assertLessEqual(time.monotonic(), deadline)
                check_failure()
                self.assertEqual(invoke("ping"), calls + 2)
                check_reads(calls + 2, "z")
                self.assertEqual(invoke("status"), state)
                self.assertEqual(check_disabled_rpc(), frozen)
                self.assertEqual(pings.read_bytes(), frozen)

                second = invoke("reload")
                self.assertIs(second["isUndefined"], True, second)
                self.assertEqual(second["before"], calls + 2, second)
                for key in ("after", "beforeList", "afterList", "afterImage", "afterDefault"):
                    self.assertEqual(second[key], calls + 3, second)
                check_catalog(second, "z")
                self.assertEqual(check_disabled_rpc(), frozen)
                self.assertEqual(pings.read_bytes(), frozen)
                self.assertEqual(invoke("status"), state)
                check_reads(calls + 3, "z")
                self.assertEqual(invoke("restore"), {"directory": str(workspace)})
                check_failure()
                self.assertFalse(healthy.exists())

                bridge.dispose(instance)
                assert_single_marker(self, broken)
                assert_single_marker(self, healthy)
                self.assertEqual(pings.read_bytes(), frozen)
                bridge.close()
                assert_single_marker(self, broken)
                assert_single_marker(self, healthy)
                self.assertEqual(starts.read_text().splitlines(), ["A", "B"])
                self.assertEqual(json.loads(trace.read_text()), {"providerID": "fixture-d82", "modelID": "i"})
                self.assertEqual(pings.read_bytes(), frozen)
