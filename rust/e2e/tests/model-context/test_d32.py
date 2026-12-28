from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d32.ts").resolve()


class ModelContextD32(unittest.TestCase):
    def test_scoped_provider_update_restores_snapshot_after_failure(self):
        self.check_scope("failScope", "D32 scope failure")

    def test_scoped_provider_update_restores_snapshot_after_interruption(self):
        self.check_scope("interruptScope", "interrupted")

    def check_scope(self, method, outcome):
        with tempfile.TemporaryDirectory(prefix="model-context-d32-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d32-marker"
            scope = workspace / "d32-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d32",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {"zz-x", "aa-y", "mm-z"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                y = {"id": "aa-y", "name": "Y", "activation": "enabled", "package": ""}
                x = {
                    "id": "zz-x", "name": "X", "activation": "enabled", "package": "",
                    "headers": {"x-fixture": "before"},
                }

                updated = {
                    **x, "name": "Updated X", "package": "@opencode/ai/providers/anthropic",
                    "headers": {"x-fixture": "after"},
                }

                def check_read(result, active, calls):
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["after"], calls)
                    visible = x if active == "A" else updated
                    hidden = y if active == "A" else {**y, "name": "Updated Y"}
                    self.assertEqual(result["x"], {"location": location, "data": visible})
                    self.assertEqual(result["y"], {"location": location, "data": hidden})
                    self.assertEqual(set(result["list"]), {"location", "data"})
                    self.assertEqual(result["list"]["location"], location)
                    self.assertCountEqual(result["list"]["data"], [*baseline["data"], visible])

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
                check_read(scoped["snapshot"], "AB", inside)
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
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
