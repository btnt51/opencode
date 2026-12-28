from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a55.ts").resolve()
CONTROL = {
    "id": "zz-control",
    "name": "ZZ Control",
    "path": "/tmp/zz-control/SKILL.md",
    "content": "control content",
}
SKILL = {
    "id": "dc-skill",
    "name": "DC Skill",
    "path": "/tmp/dc-skill/SKILL.md",
    "content": "fixture content",
}


class AgentContextA55(unittest.TestCase):
    def test_effect_skill_transform_appends_and_reloads_until_disposed(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a55-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a55-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a55",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    return result

                def catalog(method="read"):
                    result = invoke(method)
                    self.assertIsInstance(result["data"], list)
                    self.assertEqual([entry for entry in result["data"] if entry["id"] == CONTROL["id"]], [CONTROL])
                    return result

                baseline = catalog("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                self.assertEqual(baseline["data"][-1:], [CONTROL])
                self.assertNotIn(SKILL["id"], [entry["id"] for entry in baseline["data"]])
                expected = {"location": baseline["location"], "data": [*baseline["data"], SKILL]}
                initial = invoke("calls")["calls"]
                self.assertEqual(catalog(), expected)
                self.assertEqual(catalog(), expected)
                self.assertEqual(invoke("calls")["calls"], initial)

                replay = invoke("reload")
                self.assertIs(replay["isUndefined"], True)
                self.assertGreater(replay["calls"], initial)
                self.assertEqual(catalog(), expected)
                self.assertEqual(invoke("calls")["calls"], replay["calls"])

                disposed = invoke("disposeTransform")
                restored = invoke("reload")
                self.assertIs(restored["isUndefined"], True)
                self.assertEqual(restored["calls"], disposed["calls"])
                after = catalog()
                self.assertEqual(after["data"][-1:], [CONTROL])
                self.assertEqual(after, baseline)
                self.assertEqual(invoke("calls"), disposed)
                self.assertEqual(invoke("status"), "active")

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
