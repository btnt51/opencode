from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d04.ts").resolve()


class ModelContextD04(unittest.TestCase):
    def test_effect_missing_provider_preserves_reads_until_owner_disposal(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d04-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d04-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d04",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                location = baseline["location"]
                self.assertEqual(location["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                ids = {"d04-enabled", "d04-disabled", "d04-missing"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                enabled = {"id": "d04-enabled", "name": "D04 enabled", "activation": "enabled", "package": ""}
                disabled = {"id": "d04-disabled", "name": "D04 disabled", "activation": "disabled", "package": ""}
                first = invoke("read")
                calls = first["before"]
                self.assertGreater(calls, 0)

                def check_read(result):
                    self.assertEqual(result["before"], calls)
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

                check_read(first)
                self.assertEqual(invoke("missing"), {
                    "before": calls, "message": "Provider not found: d04-missing", "after": calls,
                })
                check_read(invoke("read"))
                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
