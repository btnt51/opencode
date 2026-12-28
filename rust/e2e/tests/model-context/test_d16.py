from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d16.ts").resolve()


class ModelContextD16(unittest.TestCase):
    def test_scoped_provider_restored_on_failure(self):
        self.check_scope("failScope", "D16 scope failure")

    def test_scoped_provider_restored_on_interruption(self):
        self.check_scope("interruptScope", "interrupted")

    def check_scope(self, method, outcome):
        with tempfile.TemporaryDirectory(prefix="model-context-d16-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d16-owner-marker"
            scope = workspace / "d16-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(operation):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d16",
                        method=operation, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                self.assertNotIn("d16-x", [item["id"] for item in baseline["data"]])
                expected = {"id": "d16-x", "name": "A", "activation": "enabled", "package": ""}

                def check_read(result, calls):
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["after"], calls)
                    self.assertEqual(result["get"], {"location": location, "data": expected})
                    self.assertEqual(set(result["list"]), {"location", "data"})
                    self.assertEqual(result["list"]["location"], location)
                    self.assertCountEqual(result["list"]["data"], [*baseline["data"], expected])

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
                self.assertEqual(inside[:len(calls)], calls)
                self.assertIn("B", inside[len(calls):])
                restored = [*inside, "A"]
                self.assertEqual(result["after"], restored)
                check_read(result["restored"], restored)
                for _ in range(2):
                    check_read(invoke("read"), restored)

                replay = invoke("reload")
                self.assertIs(replay["isUndefined"], True)
                self.assertEqual(replay["before"], restored)
                after = [*restored, "A"]
                self.assertEqual(replay["after"], after)
                for _ in range(2):
                    check_read(invoke("read"), after)
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
