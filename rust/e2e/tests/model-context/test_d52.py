from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d52.ts").resolve()


class ModelContextD52(unittest.TestCase):
    def test_model_list_scope_failure(self):
        self.check_scope("failScope", "failed")

    def test_model_list_scope_interruption(self):
        self.check_scope("interruptScope", "interrupted")

    def check_scope(self, method, outcome):
        with tempfile.TemporaryDirectory(prefix="model-context-d52-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d52-marker"
            scope = workspace / "d52-scope-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d52",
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
                self.assertEqual(invoke(method), [outcome, "ABC", "AC", "AC", "A", "", str(workspace)])
                assert_single_marker(self, scope)
                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
                bridge.close()
                assert_single_marker(self, marker)
                assert_single_marker(self, scope)
