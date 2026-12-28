from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d53.ts").resolve()


class ModelContextD53(unittest.TestCase):
    def test_promise_model_reload_replays_only_active_transforms_from_original(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d53-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d53-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(marker.exists())

                def invoke(method):
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d53",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError as error:
                        raise AssertionError(f"{method}: {error}") from None
                    self.assertFalse(marker.exists(), method)
                    return result

                for method, journal, name in (
                    ("baseline", "", "A1-B"),
                    ("select", "", "A1-B"),
                    ("reload", "ABC", "A2-B"),
                    ("reload", "ABC", "A2-B"),
                    ("disposeB", "AC", "A2"),
                    ("disposeB", "", "A2"),
                    ("reload", "AC", "A2"),
                    ("disposeC", "A", "A2"),
                    ("reload", "A", "A2"),
                    ("disposeA", "", "z"),
                    ("reload", "", "z"),
                ):
                    self.assertEqual(invoke(method), {"journal": journal, "name": name}, method)

                self.assertEqual(invoke("restore"), {"directory": str(workspace)})
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
