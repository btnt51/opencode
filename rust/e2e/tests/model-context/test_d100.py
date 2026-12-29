from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d100.ts").resolve()


class ModelContextD100(unittest.TestCase):
    def test_effect_aisdk_scope_failure(self):
        self.check_scope("failScope")

    def test_effect_aisdk_scope_interruption(self):
        self.check_scope("interruptScope")

    def check_scope(self, method):
        with tempfile.TemporaryDirectory(prefix="model-context-d100-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d100-marker"
            scope = workspace / "d100-scope-marker"
            stage = workspace / "d100-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                try:
                    records = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d100",
                        method=method, input={}, timeoutMs=5000,
                    )
                except AssertionError:
                    step = stage.read_text() if stage.exists() else "setup"
                    raise AssertionError(f"D100 {method} failed at {step}") from None
                self.assertEqual(records, ["first|pABCabc", "second|pACac", "repeat|pACac", "single|pAa", "world"])
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                bridge.dispose(instance)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
