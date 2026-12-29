from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d96.ts").resolve()


class ModelContextD96(unittest.TestCase):
    def test_remove_scope_failure(self):
        self.check_scope("failScope")

    def test_remove_scope_interruption(self):
        self.check_scope("interruptScope")

    def check_scope(self, method):
        with tempfile.TemporaryDirectory(prefix="model-context-d96-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d96-marker"
            scope = workspace / "d96-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                records = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.model-context.d96",
                    method=method, input={}, timeoutMs=5000,
                )
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                expected = [
                    ("baseline", "", "W-z"),
                    ("reload", "ABC", "W-z"),
                    ("exit B scope", "AC", "W-z,i"),
                    ("reload AC", "AC", "W-z,i"),
                    ("dispose C", "A", "W-z,i"),
                    ("dispose A", "", "z,W-z,i"),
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
