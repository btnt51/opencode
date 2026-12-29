from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d102.ts").resolve()


class ModelContextD102(unittest.TestCase):
    def test_promise_generate_text_errors(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d102-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d102-marker"
            stage = workspace / "d102-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(marker.exists())
                for method, expected in [
                    ("missing", "world"),
                    ("image", "c|after-image"),
                    ("video", "c|after-video"),
                    ("decision", "c|after-decision"),
                ]:
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d102",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError:
                        step = stage.read_text() if stage.exists() else "setup"
                        raise AssertionError(f"D102 {method} failed at {step}") from None
                    self.assertEqual(result, {"text": expected}, method)
                    self.assertFalse(marker.exists())
                bridge.dispose(instance)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
