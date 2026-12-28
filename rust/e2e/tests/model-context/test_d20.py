from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d20.ts").resolve()


class ModelContextD20(unittest.TestCase):
    def test_scoped_provider_add_restored_on_failure(self):
        self.check_scope("failScope", "D20 scope failure")

    def test_scoped_provider_add_restored_on_interruption(self):
        self.check_scope("interruptScope", "interrupted")

    def check_scope(self, method, outcome):
        with tempfile.TemporaryDirectory(prefix="model-context-d20-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d20-owner-marker"
            scope = workspace / "d20-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(operation):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d20",
                        method=operation, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {"d20-zz-x", "d20-aa-y"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                y = {"id": "d20-aa-y", "name": "Y", "activation": "enabled", "package": ""}
                x = {
                    "id": "d20-zz-x", "name": "X", "activation": "enabled", "package": "",
                    "headers": {"x-fixture": "before"}, "body": {"legacy": True},
                }

                def check_read(result, calls):
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["after"], calls)
                    self.assertEqual(result["bound"], {"location": location, "data": x})
                    self.assertEqual(result["unbound"], {"location": location, "data": y})
                    self.assertEqual(set(result["list"]), {"location", "data"})
                    self.assertEqual(result["list"]["location"], location)
                    self.assertCountEqual(result["list"]["data"], [*baseline["data"], y])

                first = invoke("read")
                calls = first["before"]
                self.assertEqual(set(calls), {"A"})
                check_read(first, calls)
                check_read(invoke("read"), calls)
                self.assertFalse(scope.exists())

                result = invoke(method)
                assert_single_marker(self, scope)
                self.assertEqual(result["outcome"], outcome)
                self.assertEqual(result["before"], calls)
                inside = result["inside"]
                before_c = result["beforeC"]
                self.assertEqual(before_c[:len(calls)], calls)
                self.assertIn("B", before_c[len(calls):])
                self.assertEqual(inside[:len(before_c)], before_c)
                self.assertIn("C", inside[len(before_c):])
                restored = [*inside, "A", "C"]
                self.assertEqual(result["after"], restored)
                check_read(result["restored"], restored)
                for _ in range(2):
                    check_read(invoke("read"), restored)

                replay = invoke("reload")
                self.assertIs(replay["isUndefined"], True)
                self.assertEqual(replay["before"], restored)
                after = [*restored, "A", "C"]
                self.assertEqual(replay["after"], after)
                for _ in range(2):
                    check_read(invoke("read"), after)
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
