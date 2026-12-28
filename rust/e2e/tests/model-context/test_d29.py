from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d29.ts").resolve()


class ModelContextD29(unittest.TestCase):
    def test_promise_provider_update_mutates_in_place_and_replays_in_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d29-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d29-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d29",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                location = {"directory": str(workspace)}
                self.assertEqual(set(baseline), {"location", "data"})
                self.assertEqual(baseline["location"], location)
                self.assertIsInstance(baseline["data"], list)
                ids = {"zz-x", "aa-y", "mm-z"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                calls = invoke("calls")
                self.assertIsInstance(calls, list)
                self.assertEqual(set(calls), set("ABC"))
                y = {"id": "aa-y", "name": "Y", "activation": "enabled", "package": ""}
                x = {
                    "id": "zz-x", "name": "X", "activation": "enabled", "package": "",
                    "headers": {"x-fixture": "before"},
                }

                updated = {
                    **x, "name": "Updated X", "package": "@opencode/ai/providers/anthropic",
                    "headers": {"x-fixture": "after"},
                }

                def check_reads(active):
                    visible = updated if active == "ABC" else x
                    hidden = {**y, "name": "Updated Y"} if active == "ABC" else y
                    entries = [*baseline["data"], visible] if active else baseline["data"]
                    for _ in range(2):
                        read = invoke("read")
                        self.assertEqual(read["before"], calls)
                        self.assertEqual(read["after"], calls)
                        self.assertEqual(read["x"], {"location": location, "data": visible} if active else None)
                        self.assertEqual(read["y"], {"location": location, "data": hidden} if active else None)
                        self.assertEqual(set(read["list"]), {"location", "data"})
                        self.assertEqual(read["list"]["location"], location)
                        self.assertCountEqual(read["list"]["data"], entries)

                def check_reload(active):
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    self.assertEqual(replay["before"], calls)
                    calls.extend(active)
                    self.assertEqual(replay["after"], calls)
                    check_reads(active)

                check_reads("ABC")
                check_reload("ABC")
                for method, active in (("disposeB", "AC"), ("disposeC", "A"), ("disposeA", "")):
                    removed = invoke(method)
                    self.assertEqual(removed["before"], calls)
                    calls.extend(active)
                    self.assertEqual(removed["after"], calls)
                    check_reads(active)
                    if method == "disposeB":
                        check_reload(active)
                        self.assertEqual(invoke(method), {"before": calls, "after": calls})
                        check_reads(active)

                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
