from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d93.ts").resolve()


class ModelContextD93(unittest.TestCase):
    def test_promise_model_remove_transform_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d93-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d93-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(marker.exists())

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d93",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                self.assertEqual(invoke("matrix"), {"directory": str(workspace)})
                self.assertEqual(invoke("reload"), "ABC")
                self.assertEqual(invoke("reload"), "ABC")
                self.assertEqual(invoke("disposeB"), "AC")
                self.assertEqual(invoke("repeatB"), "")
                self.assertEqual(invoke("reload"), "AC")
                self.assertEqual(invoke("disposeC"), "A")
                self.assertEqual(invoke("disposeA"), "")
                self.assertEqual(invoke("restore"), {"directory": str(workspace)})

                bridge.dispose(instance)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
