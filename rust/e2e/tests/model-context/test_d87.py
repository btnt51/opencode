from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d87.ts").resolve()


class ModelContextD87(unittest.TestCase):
    def test_effect_model_default_set_scope_removes_only_b(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d87-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d87-marker"
            scope = workspace / "d87-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                records = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.model-context.d87",
                    method="scope", input={}, timeoutMs=5000,
                )
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                expected = [
                    ("baseline", "", "W-z"),
                    ("reload", "ABC", "W-z"),
                    ("exit B scope", "AC", "z"),
                    ("reload AC", "AC", "z"),
                    ("dispose C", "A", "z"),
                    ("dispose A", "", "f"),
                ]
                self.assertEqual(len(records), len(expected))
                for record, (step, journal, name) in zip(records, expected):
                    self.assertEqual(record, {"journal": journal, "name": name}, step)

                bridge.dispose(instance)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
