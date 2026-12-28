from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d09.ts").resolve()


class ModelContextD09(unittest.TestCase):
    def test_promise_reload_replays_registered_transforms_in_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d09-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d09-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d09",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(set(baseline), {"location", "data"})
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                initial = invoke("read")
                self.assertEqual(initial["list"], baseline)
                calls = initial["before"]
                self.assertIsInstance(calls, list)
                self.assertEqual(initial["after"], calls)

                def check_reload(before, expected):
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    self.assertEqual(replay["before"], before)
                    after = [*before, *expected]
                    self.assertEqual(replay["after"], after)
                    self.assertEqual(invoke("read"), {"before": after, "list": baseline, "after": after})
                    return after

                calls = check_reload(calls, ["A", "B"])
                for dispose, expected in (("disposeA", ["B"]), ("disposeB", [])):
                    removed = invoke(dispose)
                    self.assertEqual(removed["before"], calls)
                    self.assertEqual(removed["after"][:len(calls)], calls)
                    calls = removed["after"]
                    self.assertEqual(invoke("read"), {"before": calls, "list": baseline, "after": calls})
                    calls = check_reload(calls, expected)
                    self.assertEqual(invoke(dispose), {"before": calls, "after": calls})
                    self.assertEqual(invoke("read"), {"before": calls, "list": baseline, "after": calls})
                    calls = check_reload(calls, expected)

                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
