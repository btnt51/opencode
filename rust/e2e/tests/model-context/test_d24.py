from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d24.ts").resolve()


class ModelContextD24(unittest.TestCase):
    def test_scoped_provider_get_restores_record_after_failure(self):
        self.check_scope("failScope", "D24 scope failure")

    def test_scoped_provider_get_restores_record_after_interruption(self):
        self.check_scope("interruptScope", "interrupted")

    def check_scope(self, method, outcome):
        with tempfile.TemporaryDirectory(prefix="model-context-d24-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d24-marker"
            scope = workspace / "d24-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d24",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                steps = invoke("steps")
                self.assertTrue(steps)
                for log in steps:
                    self.assertEqual(log, [
                        "missing", "add X", "models.set", "models.update", "models.remove", "update X", "add Y",
                    ])
                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {"d24-zz-x", "d24-aa-y"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                y = {"id": "d24-aa-y", "name": "Y", "activation": "enabled", "package": ""}
                x = {
                    "id": "d24-zz-x", "name": "updated", "activation": "enabled", "package": "",
                    "headers": {"x-fixture": "before"},
                }

                def check_read(result, active, calls):
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["after"], calls)
                    visible = active == "A"
                    self.assertEqual(result["x"], {"location": location, "data": x} if visible else None)
                    self.assertEqual(result["y"], {"location": location, "data": y})
                    self.assertEqual(set(result["list"]), {"location", "data"})
                    self.assertEqual(result["list"]["location"], location)
                    self.assertCountEqual(result["list"]["data"], [*baseline["data"], x] if visible else baseline["data"])

                def check_reload(result, before, names):
                    self.assertIs(result["isUndefined"], True)
                    self.assertEqual(result["before"], before)
                    after = [*before, *names]
                    self.assertEqual(result["after"], after)
                    return after

                initial = invoke("read")
                calls = initial["before"]
                self.assertGreater(len(calls), 0)
                self.assertEqual(set(calls), {"A"})
                check_read(initial, "A", calls)
                check_read(invoke("read"), "A", calls)
                self.assertFalse(scope.exists())

                scoped = invoke(method)
                self.assertEqual(scoped["outcome"], outcome)
                assert_single_marker(self, scope)
                self.assertEqual(scoped["before"], calls)
                registered = scoped["reload"]["before"]
                before_c = scoped["beforeC"]
                self.assertEqual(before_c[:len(calls)], calls)
                self.assertIn("B", before_c[len(calls):])
                self.assertEqual(registered[:len(before_c)], before_c)
                self.assertIn("C", registered[len(before_c):])
                inside = check_reload(scoped["reload"], registered, "ABC")
                self.assertEqual(scoped["inside"], inside)
                restored = [*inside, "A", "C"]
                self.assertEqual(scoped["after"], restored)
                check_read(scoped["restored"], "A", restored)
                for _ in range(2):
                    check_read(invoke("read"), "A", restored)
                after = check_reload(invoke("reload"), restored, "AC")
                for _ in range(2):
                    check_read(invoke("read"), "A", after)
                cleanup = invoke("cleanup")
                self.assertEqual(cleanup["before"], after)
                self.assertEqual(cleanup["afterC"], [*after, "A"])
                self.assertEqual(cleanup["afterA"], cleanup["afterC"])
                self.assertEqual(cleanup["list"], baseline)
                self.assertEqual(invoke("steps"), steps)
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
