from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d51.ts").resolve()


class ModelContextD51(unittest.TestCase):
    def test_effect_model_list_and_transform_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d51-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d51-marker"
            scope = workspace / "d51-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d51",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                chat = ["a", "b", "z"]
                image = ["j", "i"]
                self.assertEqual(invoke("groups"), [chat, chat, chat, image, image + chat, chat + image, []])
                priority = [
                    "big-pickle", "deepseek-v4.1-flash-free", "glm-5.3-flash-free",
                    "muse-spark-1.3-contributor-free",
                ]
                self.assertEqual(invoke("free"), priority + ["newer", "older"])
                self.assertEqual(invoke("mixed"), ["newer", "outside", "older", *reversed(priority)])
                self.assertEqual(invoke("compatibility"), ["inherited", "overridden"])
                self.assertFalse(scope.exists())
                self.assertEqual(invoke("scope"), ["ABC", "AC", "AC", "A", "", str(workspace)])
                assert_single_marker(self, scope)
                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
