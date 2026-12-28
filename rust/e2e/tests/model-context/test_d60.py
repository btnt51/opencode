from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d60.ts").resolve()


class ModelContextD60(unittest.TestCase):
    def test_default_scope_failure(self):
        self.check_scope("failScope")

    def test_default_scope_interruption(self):
        self.check_scope("interruptScope")

    def check_scope(self, method):
        with tempfile.TemporaryDirectory(prefix="model-context-d60-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d60-marker"
            scope = workspace / "d60-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d60",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError as error:
                        raise AssertionError(f"{method}: {error}") from None
                    self.assertFalse(marker.exists())
                    return result

                normal = ["bad-input", "bad-output", "text", "empty", "old", "opaque"]
                expected = [
                    ("empty catalog", [], None),
                    ("no text", normal[:2], None),
                    ("empty arrays", ["empty"], "empty"),
                    ("empty input, image output", ["empty-input-image", "old"], "old"),
                    ("image input, empty output", ["empty-output-image", "old"], "old"),
                    ("empty input, text output", ["empty-input-text", "old"], "empty-input-text"),
                    ("text input, empty output", ["empty-output-text", "old"], "empty-output-text"),
                    ("free priority", ["big-pickle", "newer"], "big-pickle"),
                    ("fallback", normal, "text"),
                    ("missing", normal, "text"),
                    ("disabled", normal, "text"),
                    ("hidden", normal, "text"),
                    ("image", normal, "text"),
                ]
                rows = invoke("matrix")
                self.assertEqual(len(rows), len(expected))
                for row, (case, ids, chosen) in zip(rows, expected):
                    self.assertEqual(row, [chosen or "", *ids], case)

                self.assertFalse(scope.exists())
                records = invoke(method)
                assert_single_marker(self, scope)
                self.assertEqual(records, [
                    ["ABC", "opaque", *normal],
                    ["AC", "old", *normal],
                    ["", "old", *normal],
                    ["A", "old", *normal],
                    ["", "text", *normal],
                ])
                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
