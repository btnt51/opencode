from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d13.ts").resolve()


class ModelContextD13(unittest.TestCase):
    def test_promise_provider_transforms_compose_in_registration_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d13-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d13-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d13",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                self.assertEqual(baseline["location"], {"directory": str(workspace)})
                self.assertIsInstance(baseline["data"], list)
                calls = invoke("calls")
                self.assertIsInstance(calls, list)

                def check_reads(name):
                    entries = list(baseline["data"])
                    expected = None
                    if name:
                        provider = {"id": "d13-x", "name": name, "activation": "enabled", "package": ""}
                        entries.append(provider)
                        expected = {"location": baseline["location"], "data": provider}
                    for _ in range(2):
                        read = invoke("read")
                        self.assertEqual(read["before"], calls)
                        self.assertEqual(read["after"], calls)
                        self.assertEqual(read["get"], expected)
                        self.assertEqual(read["list"]["location"], baseline["location"])
                        self.assertCountEqual(read["list"]["data"], entries)

                def check_reload(name):
                    result = invoke("reload")
                    self.assertIs(result["isUndefined"], True)
                    self.assertEqual(result["before"], calls)
                    calls.extend(name)
                    self.assertEqual(result["after"], calls)
                    check_reads(name)

                check_reads("ABC")
                check_reload("ABC")
                for method, name in (("disposeB", "AC"), ("disposeC", "A"), ("disposeA", "")):
                    with self.subTest(method=method):
                        removed = invoke(method)
                        self.assertEqual(removed["before"], calls)
                        calls.extend(name)
                        self.assertEqual(removed["after"], calls)
                        check_reads(name)
                        check_reload(name)
                        self.assertEqual(invoke(method), {"before": calls, "after": calls})
                        check_reads(name)
                        check_reload(name)

                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
