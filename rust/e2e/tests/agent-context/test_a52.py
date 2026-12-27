from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a52.ts").resolve()


class AgentContextA52(unittest.TestCase):
    def test_scoped_command_replacement_is_undone_on_error_and_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a52-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a52-owner-marker"
            failed = workspace / "a52-error-marker"
            interrupted = workspace / "a52-interrupt-marker"
            executed = workspace / "a52-executed"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a52",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
                    self.assertFalse(executed.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                names = {"a52-x", "a52-y"}
                self.assertTrue(names.isdisjoint(entry["name"] for entry in baseline["data"]))
                initial = invoke("read")
                self.assertEqual(initial["location"], baseline["location"])
                self.assertEqual(
                    [entry for entry in initial["data"] if entry["name"] not in names], baseline["data"],
                )
                self.assertEqual(
                    [entry for entry in initial["data"] if entry["name"] in names],
                    [{"name": "a52-x", "description": "first"}, {"name": "a52-y", "description": "other"}],
                )

                for method, marker in (("failScope", failed), ("interruptScope", interrupted)):
                    before = invoke("checks")
                    self.assertFalse(marker.exists())
                    result = invoke(method)
                    self.assertEqual(result["inside"], {
                        "location": baseline["location"],
                        "data": [
                            {"name": "a52-x", "description": "second"} if entry["name"] == "a52-x" else entry
                            for entry in initial["data"]
                        ],
                    })
                    if method == "failScope":
                        self.assertEqual(result["message"], "A52 scope failure")
                    self.assertEqual(result["after"], initial)
                    wait_for_single_marker(marker)
                    self.assertEqual(invoke("read"), initial)
                    checks = invoke("checks")
                    self.assertGreaterEqual(len(checks["primary"]), 2)
                    self.assertGreater(len(checks["temporary"]), len(before["temporary"]))
                    self.assertTrue(all(value is True for value in checks["primary"] + checks["temporary"]))
                    self.assertIs(invoke("reload"), True)
                    self.assertEqual(invoke("read"), initial)
                    replay = invoke("checks")
                    self.assertEqual(replay["primary"], [*checks["primary"], True, True])
                    self.assertEqual(replay["temporary"], checks["temporary"])
                    assert_single_marker(self, marker)

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
                bridge.close()
                for marker in (failed, interrupted, owner):
                    assert_single_marker(self, marker)
                self.assertFalse(executed.exists())
