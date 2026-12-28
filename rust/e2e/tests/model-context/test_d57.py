from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d57.ts").resolve()


class ModelContextD57(unittest.TestCase):
    def test_promise_default_selection_fallback_and_transform_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d57-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d57-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d57",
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
                    if case in ("missing", "disabled", "hidden", "image"):
                        self.assertIs(row.pop("applied"), True, case)
                    self.assertEqual(row, {
                        "ids": ids, "chosen": chosen, "hasData": True,
                        "listMatches": True, "defaultMatches": True,
                    }, case)

                for method, journal, chosen in (
                    ("reload", "ABC", "opaque"),
                    ("disposeB", "AC", "old"),
                    ("repeatB", "", "old"),
                    ("disposeC", "A", "old"),
                    ("disposeA", "", "text"),
                ):
                    result = invoke(method)
                    self.assertEqual(result["journal"], journal, result)
                    self.assertTrue(result["selectionsMatch"], result)
                    self.assertIs(result["stable"], True, result)
                    if method == "reload":
                        self.assertIs(result["isUndefined"], True, result)
                    self.assertEqual(result["reads"], [{
                        "ids": normal, "chosen": chosen, "hasData": True,
                        "listMatches": True, "defaultMatches": True,
                    }] * 2, method)

                self.assertIs(invoke("restore"), True)
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
