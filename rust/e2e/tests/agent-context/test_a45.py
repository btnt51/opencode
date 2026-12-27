from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a41.ts").resolve()


class AgentContextA45(unittest.TestCase):
    def test_promise_transform_order_survives_repeated_disposal(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a45-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a41-marker"
            executed = workspace / "a41-executed"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a41",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    self.assertFalse(executed.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                names = {"dc-command", "dc-b"}
                self.assertTrue(names.isdisjoint(entry["name"] for entry in baseline["data"]))

                def reload_and_read(active, commands):
                    replay = invoke("reload")
                    self.assertIs(replay["isUndefined"], True)
                    self.assertEqual(replay["calls"], active)
                    catalog = invoke("read")
                    self.assertEqual(catalog["location"], baseline["location"])
                    self.assertEqual(
                        [entry for entry in catalog["data"] if entry["name"] not in names], baseline["data"],
                    )
                    self.assertCountEqual(
                        [entry for entry in catalog["data"] if entry["name"] in names], commands,
                    )
                    self.assertEqual(invoke("read"), catalog)
                    self.assertEqual(invoke("calls"), active)
                    return catalog

                first = {"name": "dc-command", "description": "fixture command v1"}
                reload_and_read(["A", "B"], [first, {"name": "dc-b", "description": "second command v1"}])
                remaining = invoke("disposeB")
                self.assertCountEqual(remaining["data"], [*baseline["data"], first])
                self.assertEqual(invoke("disposeB"), remaining)
                reload_and_read(["A"], [{"name": "dc-command", "description": "fixture command v2"}])
                self.assertEqual(invoke("disposeA"), baseline)
                self.assertEqual(reload_and_read([], []), baseline)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
                self.assertFalse(executed.exists())
