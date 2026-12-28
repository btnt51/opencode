from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d05.ts").resolve()


class ModelContextD05(unittest.TestCase):
    def test_promise_list_filters_disabled_before_and_after_get(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d05-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d05-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d05",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                self.assertTrue({"d05-enabled", "d05-disabled"}.isdisjoint(p["id"] for p in baseline["data"]))
                enabled = {"id": "d05-enabled", "name": "D05 enabled", "activation": "enabled", "package": ""}
                disabled = {"id": "d05-disabled", "name": "D05 disabled", "activation": "disabled", "package": ""}
                first = invoke("list")
                calls = first["before"]
                self.assertGreater(calls, 0)

                def check_list(result):
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["after"], calls)
                    catalog = result["catalog"]
                    self.assertEqual(set(catalog), {"location", "data"})
                    self.assertEqual(catalog["location"], location)
                    self.assertIsInstance(catalog["data"], list)
                    self.assertCountEqual(catalog["data"], [*baseline["data"], enabled])

                check_list(first)
                check_list(invoke("list"))
                for _ in range(2):
                    result = invoke("get")
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["afterEnabled"], calls)
                    self.assertEqual(result["afterDisabled"], calls)
                    self.assertEqual(result["enabled"], {"location": location, "data": enabled})
                    self.assertEqual(result["disabled"], {"location": location, "data": disabled})
                check_list(invoke("list"))
                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
