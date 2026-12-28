from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d21.ts").resolve()


class ModelContextD21(unittest.TestCase):
    def test_promise_provider_get_tracks_mutations_and_replays_in_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d21-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d21-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                try:
                    instance = bridge.call(
                        "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                    )["instance"]
                except AssertionError as error:
                    progress = workspace / "d21-progress"
                    summary = progress.read_text() if progress.is_file() else "no stage recorded"
                    raise AssertionError(f"{error} ({summary})") from None

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d21",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                location = {"directory": str(workspace)}
                self.assertEqual(set(baseline), {"location", "data"})
                self.assertEqual(baseline["location"], location)
                self.assertIsInstance(baseline["data"], list)
                ids = {"d21-zz-x", "d21-aa-y"}
                self.assertTrue(ids.isdisjoint(p["id"] for p in baseline["data"]))
                calls = invoke("calls")
                self.assertIsInstance(calls, list)
                self.assertEqual(set(calls), set("ABC"))
                y = {"id": "d21-aa-y", "name": "Y", "activation": "enabled", "package": ""}
                x = {
                    "id": "d21-zz-x", "name": "updated", "activation": "enabled", "package": "",
                    "headers": {"x-fixture": "before"},
                }

                def check_reads(active):
                    visible = active in ("AC", "A")
                    entries = [*baseline["data"], x] if visible else baseline["data"]
                    for _ in range(2):
                        read = invoke("read")
                        self.assertEqual(read["before"], calls)
                        self.assertEqual(read["after"], calls)
                        self.assertEqual(read["x"], {"location": location, "data": x} if visible else None)
                        self.assertEqual(read["y"], {"location": location, "data": y} if active else None)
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
                    check_reload(active)
                    self.assertEqual(invoke(method), {"before": calls, "after": calls})
                    check_reads(active)
                    check_reload(active)

                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
