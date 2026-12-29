from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d103.ts").resolve()


class ModelContextD103(unittest.TestCase):
    def test_effect_generate_text_scope(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d103-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d103-marker"
            scope = workspace / "d103-scope-marker"
            stage = workspace / "d103-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                try:
                    records = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d103",
                        method="scope", input={}, timeoutMs=5000,
                    )
                except AssertionError:
                    step = stage.read_text() if stage.exists() else "setup"
                    raise AssertionError(f"D103 scope failed at {step}") from None
                self.assertEqual(records, ["mapped|first", "world", "default|choose", "m|repeat"])
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                bridge.dispose(instance)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
