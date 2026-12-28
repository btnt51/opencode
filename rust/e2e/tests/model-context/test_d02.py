from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d02.ts").resolve()


class ModelContextD02(unittest.TestCase):
    def test_promise_missing_provider_error_preserves_list_and_get(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d02-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d02-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d02",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {"d02-enabled", "d02-disabled", "d02-missing"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                enabled = {"id": "d02-enabled", "name": "D02 enabled", "activation": "enabled", "package": ""}
                disabled = {"id": "d02-disabled", "name": "D02 disabled", "activation": "disabled", "package": ""}
                calls = None
                for _ in range(2):
                    result = invoke("read")
                    self.assertEqual(result["error"], "Provider not found: d02-missing")
                    if calls is None:
                        calls = result["before"]
                        self.assertGreater(calls, 0)
                    self.assertEqual(result["before"], calls)
                    self.assertEqual(result["afterMissing"], calls)
                    self.assertEqual(result["afterEnabled"], calls)
                    self.assertEqual(result["afterDisabled"], calls)
                    self.assertEqual(result["afterList"], calls)
                    self.assertEqual(result["enabled"], {"location": location, "data": enabled})
                    self.assertEqual(result["disabled"], {"location": location, "data": disabled})
                    catalog = result["list"]
                    self.assertEqual(set(catalog), {"location", "data"})
                    self.assertEqual(catalog["location"], location)
                    self.assertIsInstance(catalog["data"], list)
                    self.assertCountEqual(catalog["data"], [*baseline["data"], enabled])

                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
