from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d50.ts").resolve()


class ModelContextD50(unittest.TestCase):
    def test_promise_model_list_rejects_invalid_types_without_replaying_transforms(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d50-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d50-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(marker.exists())
                for method in ("baseline", "invalidItem", "nullTypes", "restore"):
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d50",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError as error:
                        raise AssertionError(f"{method}: {error}") from None
                    if isinstance(result, dict) and "paths" in result:
                        self.fail(f"{method}: tag={result['tag']!r} message={result['message']!r} paths={result['paths']!r}")
                    self.assertEqual(result, {"directory": str(workspace)}, method)
                    self.assertFalse(marker.exists(), method)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
