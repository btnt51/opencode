from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a47.ts").resolve()


class AgentContextA47(unittest.TestCase):
    def test_effect_transform_scope_and_repeat_dispose_leave_primary_registered(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a47-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a47-marker"
            scope_marker = workspace / "a47-scope-marker"
            executed = workspace / "a47-executed"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a47",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(marker.exists())
                    self.assertFalse(executed.exists())
                    return result

                baseline = invoke("baseline")
                self.assertEqual(baseline["location"]["directory"], str(workspace))
                primary = {"name": "a47-primary", "description": "Primary"}
                registered = {"name": "a47-registered", "description": "Registered"}
                temporary = {"name": "a47-temporary", "description": "Temporary"}
                names = {command["name"] for command in (primary, registered, temporary)}
                self.assertTrue(names.isdisjoint(entry["name"] for entry in baseline["data"]))

                def check(method, *active):
                    catalog = invoke(method)
                    self.assertEqual(catalog["location"], baseline["location"])
                    self.assertCountEqual(catalog["data"], [*baseline["data"], *active])

                check("inside", primary, registered, temporary)
                scope = invoke("scopeMarker")
                self.assertIs(scope["absentInside"], True)
                self.assertIs(scope["finalizedAfter"], True)
                assert_single_marker(self, scope_marker)
                check("read", primary, registered)
                check("dispose", primary)
                check("dispose", primary)
                self.assertIs(invoke("reload"), True)
                check("read", primary)

                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, scope_marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, scope_marker)
                assert_single_marker(self, marker)
                self.assertFalse(executed.exists())
