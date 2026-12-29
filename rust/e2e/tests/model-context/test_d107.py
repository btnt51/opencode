from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d107.ts").resolve()


class ModelContextD107(unittest.TestCase):
    def test_effect_experimental_generate_text_scope(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d107-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d107-marker"
            scope = workspace / "d107-scope-marker"
            stage = workspace / "d107-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                try:
                    records = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d107",
                        method="scope", input={}, timeoutMs=5000,
                    )
                except AssertionError:
                    step = stage.read_text() if stage.exists() else "setup"
                    raise AssertionError(f"D107 scope failed at {step}") from None
                self.assertEqual(records, ["mapped|first", "world", "default|choose", "m|repeat"])
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                bridge.dispose(instance)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
