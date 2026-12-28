import json
from pathlib import Path
import tempfile
import time
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
BROKEN = "fixture.model-context.d34.broken"
HEALTHY = "fixture.model-context.d34.healthy"
CALL_FAILED = r"\Apublic bridge operation rpc\.call failed with code CALL_FAILED\Z"


class ModelContextD34(unittest.TestCase):
    def test_promise_failure_after_editor_remove_rolls_back_both_registrations(self):
        plugins = [str(Path(__file__).with_name(f"d34-{name}.ts").resolve()) for name in ("broken", "healthy")]
        with tempfile.TemporaryDirectory(prefix="model-context-d34-") as temp:
            workspace = Path(temp).resolve()
            broken = workspace / "d34-broken-marker"
            healthy = workspace / "d34-healthy-marker"
            trace = workspace / "d34-broken-trace"
            journal = workspace / "d34-broken-journal"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=plugins,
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
                            ping = bridge.call(
                                "rpc.call", instance=instance, rpcID=BROKEN, method="ping", input={},
                                timeoutMs=timeout, timeout=timeout / 1000,
                            )
                        except AssertionError as error:
                            self.assertRegex(str(error), CALL_FAILED)
                            return
                        self.assertEqual(ping, {key: n + 2 for key, n in original.items()})
                        if deadline is None:
                            self.fail("disabled plugin RPC succeeded after second reload")
                        time.sleep(min(0.02, max(0, deadline - time.monotonic())))

                baseline = invoke("baseline", BROKEN)
                location = {"directory": str(workspace)}
                self.assertEqual(set(baseline), {"location", "data"})
                self.assertEqual(baseline["location"], location)
                self.assertIsInstance(baseline["data"], list)
                ids = {"d34-healthy", "d34-broken", "d34-partial", "d34-temporary", "d34-unknown"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                active = {"id": "d34-healthy", "name": "D34 healthy", "activation": "enabled", "package": ""}
                prior = {
                    "id": "d34-broken", "name": "X", "activation": "enabled", "package": "",
                    "headers": {"x-fixture": "before"},
                }
                partial = {"id": "d34-partial", "name": "Y", "activation": "enabled", "package": ""}

                def check_read(result, minimum, maximum, include_prior):
                    self.assertLessEqual(minimum, result["before"])
                    self.assertLessEqual(result["before"], result["afterList"])
                    self.assertLessEqual(result["afterList"], result["after"])
                    self.assertLessEqual(result["after"], maximum)
                    self.assertEqual(result["get"], {"location": location, "data": active})
                    catalog = result["list"]
                    self.assertEqual(set(catalog), {"location", "data"})
                    self.assertEqual(catalog["location"], location)
                    entries = [*baseline["data"], active]
                    if include_prior:
                        entries.append(prior)
                    self.assertCountEqual(catalog["data"], entries)

                def check_reads(calls, include_prior):
                    for _ in range(2):
                        check_read(invoke("read"), calls, calls, include_prior)
                    self.assertEqual(invoke("ping"), calls)

                def check_active():
                    status = invoke("status")
                    self.assertEqual(status["healthy"], "active")
                    self.assertEqual(status["broken"]["status"], "active")
                    self.assertFalse(trace.exists())
                    self.assertFalse(journal.exists())
                    self.assertFalse(broken.exists())

                check_active()
                original = invoke("ping", BROKEN)
                self.assertEqual(set(original), {"first", "second"})
                self.assertGreater(min(original.values()), 0)
                initial = invoke("ping")
                self.assertGreater(initial, 0)
                check_reads(initial, True)
                self.assertEqual(invoke("ping", BROKEN), original)
                replay = invoke("replay")
                self.assertEqual(replay["before"], initial)
                calls = initial + 1
                check_read(replay["read"], calls, calls, True)
                check_reads(calls, True)
                self.assertEqual(invoke("ping", BROKEN), {key: n + 1 for key, n in original.items()})
                self.assertIs(invoke("arm", BROKEN), True)
                check_active()

                deadline = time.monotonic() + 5
                first = invoke("fail", deadline=deadline)
                self.assertEqual(first["before"], calls)
                check_read(first["read"], calls + 1, calls + 2, False)
                while True:
                    state = invoke("status", deadline=deadline)
                    self.assertEqual(state["healthy"], "active")
                    if state["broken"]["status"] == "failed":
                        break
                    time.sleep(min(0.02, max(0, deadline - time.monotonic())))
                self.assertEqual(
                    state["broken"]["error"],
                    "Plugin disabled after provider.transform failed. Check server logs for details.",
                )
                self.assertRegex(state["broken"]["ref"], r"\Aerr_[0-9a-f]{8}\Z")
                check_disabled_rpc(deadline)
                wait_for_single_marker(broken, timeout=deadline - time.monotonic())
                self.assertLessEqual(time.monotonic(), deadline)

                def check_failure():
                    self.assertEqual(journal.read_text().splitlines(), ["first", "second"])
                    expected = {key: n + 2 for key, n in original.items()}
                    expected["markers"] = {"broken": False, "healthy": False}
                    expected["prior"] = prior
                    expected["removed"] = {
                        "id": "d34-temporary", "name": "Z", "activation": "enabled", "package": "",
                        "headers": {"z-fixture": "intact"},
                    }
                    expected["absent"] = True
                    expected["partial"] = partial
                    expected["models"] = [
                        ["z", "z", "d34-broken"],
                        ["a", "a", "d34-broken"],
                        ["hidden", "hidden", "d34-partial"],
                    ]
                    self.assertTrue(trace.is_file(), "missing successful checks before the deliberate failure")
                    self.assertEqual([json.loads(line) for line in trace.read_text().splitlines()], [expected])
                    assert_single_marker(self, broken)

                check_failure()
                self.assertEqual(invoke("ping"), calls + 2)
                check_reads(calls + 2, False)
                second = invoke("recover")
                active["name"] = "D34 recovered"
                self.assertEqual(second["before"], calls + 2)
                self.assertEqual(second["checkedAt"], calls + 3)
                check_read(second["read"], calls + 3, calls + 3, False)
                self.assertEqual(invoke("status"), state)
                check_disabled_rpc()
                check_reads(calls + 3, False)
                check_failure()
                self.assertFalse(healthy.exists())

                bridge.dispose(instance)
                wait_for_single_marker(healthy)
                check_failure()
                assert_single_marker(self, healthy)
                bridge.close()
                check_failure()
                assert_single_marker(self, healthy)
