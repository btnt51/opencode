from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d97.ts").resolve()


class ModelContextD97(unittest.TestCase):
    def test_promise_aisdk_transform_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d97-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d97-marker"
            stage = workspace / "d97-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(marker.exists())
                for method, expected in [("matrix", "ABC"), ("disposeB", "AC"), ("disposeAll", "")]:
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d97",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError:
                        step = stage.read_text() if stage.exists() else "setup"
                        self.fail(f"D97 {method} failed at {step}")
                    self.assertEqual(result, expected, method)
                    self.assertFalse(marker.exists())
                bridge.dispose(instance)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
