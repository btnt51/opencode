import json
from pathlib import Path
import tempfile
import time
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = "fixture.model-context.d12.broken"
HEALTHY = "fixture.model-context.d12.healthy"
CALL_FAILED = r"\Apublic bridge operation rpc\.call failed with code CALL_FAILED\Z"
PLUGIN = Path(__file__).with_name("d12.ts").resolve()


class ModelContextD12(unittest.TestCase):
    def test_effect_controlled_reload_replays_registered_transforms_in_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d12-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d12-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d12",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                initial = invoke("read")
                self.assertEqual(initial["list"], baseline)
                calls = initial["before"]
                self.assertIsInstance(calls, list)
                self.assertEqual(initial["after"], calls)

                def check_reload(before, expected):
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    self.assertEqual(replay["before"], before)
                    after = [*before, *expected]
                    self.assertEqual(replay["after"], after)
                    self.assertEqual(invoke("read"), {"before": after, "list": baseline, "after": after})
                    return after

                calls = check_reload(calls, ["A", "B"])
                for dispose, expected in (("disposeA", ["B"]), ("disposeB", [])):
                    removed = invoke(dispose)
                    self.assertEqual(removed["before"], calls)
                    calls = [*calls, *expected]
                    self.assertEqual(removed["after"], calls)
                    self.assertEqual(invoke("read"), {"before": calls, "list": baseline, "after": calls})
                    calls = check_reload(calls, expected)
                    self.assertEqual(invoke(dispose), {"before": calls, "after": calls})
                    self.assertEqual(invoke("read"), {"before": calls, "list": baseline, "after": calls})
                    calls = check_reload(calls, expected)

                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)

    def test_effect_reload_finalizes_only_failed_owner_until_disposal(self):
        plugins = [str(Path(__file__).with_name(f"d12-{name}.ts").resolve()) for name in ("broken", "healthy")]
        with tempfile.TemporaryDirectory(prefix="model-context-d12-") as temp:
            workspace = Path(temp).resolve()
            broken = workspace / "d12-broken-marker"
            healthy = workspace / "d12-healthy-marker"
            trace = workspace / "d12-broken-trace"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=plugins,
                )["instance"]

                def invoke(method, rpc=HEALTHY, deadline=None):
                    timeout = 5000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                    self.assertGreater(timeout, 0, f"deadline expired waiting for {method}")
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID=rpc, method=method, input={},
                        timeoutMs=timeout, timeout=timeout / 1000,
                    )
                    self.assertFalse(healthy.exists())
                    return result

                def check_disabled_rpc(deadline=None):
                    while True:
                        timeout = 5000 if deadline is None else int((deadline - time.monotonic()) * 1000)
                        self.assertGreater(timeout, 0, "deadline expired waiting for RPC removal")
                        try:
                            bridge.call(
                                "rpc.call", instance=instance, rpcID=BROKEN, method="ping", input={},
                                timeoutMs=timeout, timeout=timeout / 1000,
                            )
                        except AssertionError as error:
                            self.assertRegex(str(error), CALL_FAILED)
                            return
                        if deadline is None:
                            self.fail("disabled plugin RPC succeeded after second reload")
                        time.sleep(min(0.02, max(0, deadline - time.monotonic())))

                baseline = invoke("baseline", BROKEN)
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {"d12-enabled", "d12-disabled", "d12-broken", "d12-partial"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                enabled = {"id": "d12-enabled", "name": "D12 enabled", "activation": "enabled", "package": ""}
                disabled = {"id": "d12-disabled", "name": "D12 disabled", "activation": "disabled", "package": ""}
                prior = {"id": "d12-broken", "name": "D12 broken", "activation": "enabled", "package": ""}
                partial = {"id": "d12-partial", "name": "D12 partial", "activation": "enabled", "package": ""}
                recovered = [*baseline["data"], enabled]

                def check_catalog(catalog, entries):
                    self.assertEqual(set(catalog), {"location", "data"})
                    self.assertEqual(catalog["location"], location)
                    self.assertIsInstance(catalog["data"], list)
                    self.assertCountEqual(catalog["data"], entries)

                def check_reads(calls, entries):
                    for _ in range(2):
                        result = invoke("read")
                        for key in ("before", "afterList", "afterEnabled", "afterDisabled"):
                            self.assertEqual(result[key], calls)
                        check_catalog(result["list"], entries)
                        self.assertEqual(result["enabled"], {"location": location, "data": enabled})
                        self.assertEqual(result["disabled"], {"location": location, "data": disabled})
                    self.assertEqual(invoke("ping"), calls)

                def check_failure():
                    self.assertEqual([json.loads(line) for line in trace.read_text().splitlines()], [partial])
                    assert_single_marker(self, broken)

                original = invoke("ping", BROKEN)
                calls = invoke("ping")
                self.assertGreater(original, 0)
                self.assertGreater(calls, 0)
                check_reads(calls, [*recovered, prior])
                self.assertEqual(invoke("ping", BROKEN), original)
                self.assertIs(invoke("arm", BROKEN), True)
                self.assertFalse(trace.exists())
                self.assertFalse(broken.exists())
                self.assertFalse(healthy.exists())

                first = invoke("reload")
                deadline = time.monotonic() + 5
                self.assertIs(first["isUndefined"], True)
                self.assertEqual(first["before"], calls)
                self.assertLessEqual(calls + 1, first["after"])
                self.assertLessEqual(first["after"], first["afterList"])
                self.assertLessEqual(first["afterList"], calls + 2)
                check_catalog(first["list"], recovered)
                while True:
                    state = invoke("status", deadline=deadline)
                    if state["status"] == "failed":
                        break
                    time.sleep(min(0.02, max(0, deadline - time.monotonic())))
                self.assertIn("provider.transform", state["error"])
                check_disabled_rpc(deadline)
                wait_for_single_marker(broken, timeout=deadline - time.monotonic())
                self.assertLessEqual(time.monotonic(), deadline)
                check_failure()
                self.assertEqual(invoke("ping"), calls + 2)
                check_reads(calls + 2, recovered)

                second = invoke("reload")
                self.assertIs(second["isUndefined"], True)
                self.assertEqual(second["before"], calls + 2)
                self.assertEqual(second["after"], calls + 3)
                self.assertEqual(second["afterList"], calls + 3)
                check_catalog(second["list"], recovered)
                state = invoke("status")
                self.assertEqual(state["status"], "failed")
                self.assertIn("provider.transform", state["error"])
                check_disabled_rpc()
                check_reads(calls + 3, recovered)
                check_failure()
                self.assertFalse(healthy.exists())

                bridge.dispose(instance)
                wait_for_single_marker(healthy)
                check_failure()
                assert_single_marker(self, healthy)
                bridge.close()
                check_failure()
                assert_single_marker(self, healthy)
