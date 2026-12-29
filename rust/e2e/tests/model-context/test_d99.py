from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d99.ts").resolve()


class ModelContextD99(unittest.TestCase):
    def test_effect_aisdk_scope_removes_only_b(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d99-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d99-marker"
            scope = workspace / "d99-scope-marker"
            stage = workspace / "d99-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                try:
                    records = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d99",
                        method="scope", input={}, timeoutMs=5000,
                    )
                except AssertionError:
                    step = stage.read_text() if stage.exists() else "setup"
                    raise AssertionError(f"D99 scope failed at {step}") from None
                self.assertEqual(records, ["first|pABCabc", "second|pACac", "repeat|pACac", "single|pAa", "world"])
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                bridge.dispose(instance)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
