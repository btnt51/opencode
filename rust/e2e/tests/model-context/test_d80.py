from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d80.ts").resolve()


class ModelContextD80(unittest.TestCase):
    def test_provider_list_scope_failure(self):
        self.check_scope("failScope")

    def test_provider_list_scope_interruption(self):
        self.check_scope("interruptScope")

    def check_scope(self, method):
        with tempfile.TemporaryDirectory(prefix="model-context-d80-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d80-marker"
            scope = workspace / "d80-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                records = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.model-context.d80",
                    method=method, input={}, timeoutMs=5000,
                )
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                expected = [
                    ("baseline", "", "B"),
                    ("reload", "ABC", "B"),
                    ("exit B scope", "AC", "A"),
                    ("reload AC", "AC", "A"),
                    ("dispose C", "A", "A"),
                    ("dispose A", "", "z"),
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
