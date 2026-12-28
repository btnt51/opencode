from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d15.ts").resolve()


class ModelContextD15(unittest.TestCase):
    def test_scoped_provider_transform_restores_outer_registration_on_exit(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d15-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d15-marker"
            scope = workspace / "d15-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d15",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                self.assertNotIn("d15-x", [item["id"] for item in baseline["data"]])

                def check_read(result, name, calls):
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["after"], calls)
                    expected = {"id": "d15-x", "name": name, "activation": "enabled", "package": ""}
                    self.assertEqual(result["get"], {"location": location, "data": expected})
                    self.assertEqual(set(result["list"]), {"location", "data"})
                    self.assertEqual(result["list"]["location"], location)
                    self.assertCountEqual(result["list"]["data"], [*baseline["data"], expected])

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

                scoped = invoke("scope")
                assert_single_marker(self, scope)
                self.assertEqual(scoped["before"], calls)
                registered = scoped["first"]["before"]
                self.assertEqual(registered[:len(calls)], calls)
                self.assertIn("B", registered[len(calls):])
                check_read(scoped["first"], "AB", registered)
                check_read(scoped["second"], "AB", registered)
                inside = check_reload(scoped["reload"], registered, "AB")
                check_read(scoped["inside"], "AB", inside)
                restored = [*inside, "A"]
                self.assertEqual(scoped["after"], restored)
                check_read(scoped["restored"], "A", restored)
                for _ in range(2):
                    check_read(invoke("read"), "A", restored)
                after = check_reload(invoke("reload"), restored, "A")
                for _ in range(2):
                    check_read(invoke("read"), "A", after)
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
