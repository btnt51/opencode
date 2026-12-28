from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d55.ts").resolve()


class ModelContextD55(unittest.TestCase):
    def test_effect_reload_replays_only_transforms_in_open_scopes(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d55-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "d55-marker"
            scope = workspace / "d55-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(owner.exists())
                self.assertFalse(scope.exists())
                records = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.model-context.d55",
                    method="scope", input={}, timeoutMs=5000,
                )
                assert_single_marker(self, scope)
                self.assertFalse(owner.exists())
                expected = [
                    ("baseline", "", "A1-B"),
                    ("select A2", "", "A1-B"),
                    ("reload", "ABC", "A2-B"),
                    ("repeat reload", "ABC", "A2-B"),
                    ("exit B scope", "AC", "A2"),
                    ("dispose B again", "", "A2"),
                    ("reload AC", "AC", "A2"),
                    ("dispose C", "A", "A2"),
                    ("reload A", "A", "A2"),
                    ("dispose A", "", "z"),
                    ("reload original", "", "z"),
                ]
                self.assertEqual(len(records), len(expected))
                for record, (step, journal, name) in zip(records, expected):
                    self.assertEqual(record, {"journal": journal, "name": name}, step)

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, owner)
                assert_single_marker(self, scope)
