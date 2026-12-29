from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d98.ts").resolve()


class ModelContextD98(unittest.TestCase):
    def test_promise_aisdk_hook_errors(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d98-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d98-marker"
            stage = workspace / "d98-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(marker.exists())
                for method, expected in [("sdk", "AB-AC"), ("language", "AB-AC"), ("baseline", "world")]:
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d98",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError:
                        step = stage.read_text() if stage.exists() else "setup"
                        raise AssertionError(f"D98 {method} failed at {step}") from None
                    self.assertEqual(result, expected, method)
                    self.assertFalse(marker.exists())
                bridge.dispose(instance)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
