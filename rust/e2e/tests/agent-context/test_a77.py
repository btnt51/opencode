from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a77.ts").resolve()


class AgentContextA77(unittest.TestCase):
    def test_promise_skill_update_in_place_and_transform_order(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a77-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a77-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a77",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                self.assertTrue({"zz-x", "aa-y", "new-id", "missing"}.isdisjoint(entry["id"] for entry in baseline["data"]))
                x = {"id": "zz-x", "name": "X", "path": "/tmp/zz-x/SKILL.md"}
                first = {**x, "content": "first", "description": "initial", "autoinvoke": False}
                second = {**first, "content": "second", "description": "changed"}
                y = {"id": "aa-y", "name": "Y", "path": "/tmp/aa-y/SKILL.md", "content": "other"}

                def check_reads(calls, *added):
                    expected = {"location": baseline["location"], "data": [*baseline["data"], *added]}
                    for _ in range(2):
                        result = invoke("read")
                        self.assertEqual(result, expected)
                        self.assertEqual(len({entry["id"] for entry in result["data"]}), len(result["data"]))
                        self.assertEqual(invoke("calls"), calls)

                def check_reload(calls, *added):
                    before = invoke("calls")
                    result = invoke("reload")
                    self.assertIs(result["isUndefined"], True)
                    self.assertEqual(result["calls"], before + calls)
                    check_reads(before + calls, *added)

                check_reads(invoke("calls"), second, y)
                check_reload(["A", "B"], second, y)
                before = invoke("calls")
                after = invoke("disposeB")
                self.assertEqual(after, before + ["A"])
                check_reads(after, first, y)
                self.assertEqual(invoke("disposeB"), after)
                check_reads(after, first, y)
                check_reload(["A"], first, y)
                check_reads(invoke("disposeA"))
                check_reload([])

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
