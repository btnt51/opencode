import json
from pathlib import Path
import tempfile
import time
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = "fixture.model-context.d08.broken"
HEALTHY = "fixture.model-context.d08.healthy"
CALL_FAILED = r"\Apublic bridge operation rpc\.call failed with code CALL_FAILED\Z"


class ModelContextD08(unittest.TestCase):
    def test_effect_list_survives_transform_failure_and_finalizes_only_failed_owner(self):
        plugins = [str(Path(__file__).with_name(f"d08-{name}.ts").resolve()) for name in ("broken", "healthy")]
        with tempfile.TemporaryDirectory(prefix="model-context-d08-") as temp:
            workspace = Path(temp).resolve()
            broken = workspace / "d08-broken-marker"
            healthy = workspace / "d08-healthy-marker"
            trace = workspace / "d08-broken-trace"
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
                ids = {"d08-enabled", "d08-disabled", "d08-broken", "d08-partial"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                enabled = {"id": "d08-enabled", "name": "D08 enabled", "activation": "enabled", "package": ""}
                disabled = {"id": "d08-disabled", "name": "D08 disabled", "activation": "disabled", "package": ""}
                prior = {"id": "d08-broken", "name": "D08 broken", "activation": "enabled", "package": ""}
                partial = {"id": "d08-partial", "name": "D08 partial", "activation": "enabled", "package": ""}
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
