from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d49.ts").resolve()


class ModelContextD49(unittest.TestCase):
    def test_promise_model_list_and_transform_order(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d49-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d49-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.model-context.d49",
                        method=method, input={}, timeoutMs=5000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                chat = ["a", "b", "z"]
                image = ["j", "i"]
                self.assertEqual(invoke("groups"), [chat, chat, chat, image + chat, chat + image, []])
                priority = [
                    "big-pickle", "deepseek-v4.1-flash-free", "glm-5.3-flash-free",
                    "muse-spark-1.3-contributor-free",
                ]
                self.assertEqual(invoke("free"), priority + ["newer", "older"])
                self.assertEqual(invoke("mixed"), ["newer", "outside", "older", *reversed(priority)])
                costs = invoke("costs")
                cases = ("output only", "input only", "second tier")
                failures = [f"{case}: {row}" for case, row in zip(cases, costs) if isinstance(row, dict)]
                if failures:
                    self.fail("\n".join(failures))
                self.assertEqual(costs, [
                    ["big-pickle", "newer"],
                    ["newer", "big-pickle"],
                    ["newer", "big-pickle"],
                ])
                self.assertEqual(invoke("reload"), "ABC")
                self.assertEqual(invoke("disposeB"), "AC")
                self.assertEqual(invoke("repeatB"), "")
                self.assertEqual(invoke("restore"), {"directory": str(workspace)})

                self.assertFalse(marker.exists())
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
