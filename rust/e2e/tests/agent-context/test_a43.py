from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a43.ts").resolve()
COMMANDS = {
    "A": {"name": "dc-command", "description": "fixture command"},
    "B": {"name": "dc-b", "description": "second command"},
}


class AgentContextA43(unittest.TestCase):
    def test_effect_reload_replays_only_active_transforms_and_preserves_owner_scope(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a43-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a43-marker"
            executed = workspace / "a43-executed"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )
                instance = opened["instance"]
                self.assertIsInstance(instance, str)
                self.assertFalse(marker.exists())

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a43",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    self.assertFalse(executed.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertIsInstance(baseline["data"], list)
                names = {command["name"] for command in COMMANDS.values()}
                self.assertTrue(names.isdisjoint(entry["name"] for entry in baseline["data"]))

                stages = (("read", ["A", "B"]), ("disposeB", ["A"]), ("disposeA", []))
                current = COMMANDS
                for revision, (method, active) in enumerate(stages, start=1):
                    with self.subTest(method=method):
                        before = invoke(method)
                        self.assertEqual(before["location"], baseline["location"])
                        self.assertIsInstance(before["data"], list)
                        self.assertCountEqual(
                            [entry for entry in before["data"] if entry["name"] in names],
                            [current[key] for key in active],
                        )
                        self.assertEqual(
                            [entry for entry in before["data"] if entry["name"] not in names], baseline["data"],
                        )
                        replay = invoke("reload")
                        self.assertIs(replay["isUndefined"], True)
                        self.assertEqual(replay["calls"], active)
                        current = {
                            key: {**COMMANDS[key], "description": f"{COMMANDS[key]['description']} v{revision}"}
                            for key in active
                        }
                        refreshed = {command["name"]: command for command in current.values()}
                        expected = {
                            "location": baseline["location"],
                            "data": [refreshed.get(entry["name"], entry) for entry in before["data"]],
                        }
                        self.assertEqual(invoke("read"), expected)
                        self.assertEqual(invoke("read"), expected)
                        self.assertEqual(invoke("calls"), active)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
                self.assertFalse(executed.exists())


if __name__ == "__main__":
    unittest.main()
