from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a49.ts").resolve()


class AgentContextA49(unittest.TestCase):
    def test_promise_command_add_replaces_in_place_and_returns_map(self):
        for options in ({}, {"storage": True}):
            with self.subTest(options=options), tempfile.TemporaryDirectory(prefix="agent-context-a49-") as temp:
                self.check_instance(Path(temp).resolve(), options)

    def check_instance(self, workspace, options):
        marker = workspace / "a49-marker"
        executed = workspace / "a49-executed"
        with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
            instance = bridge.call(
                "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                **options,
            )["instance"]

            def invoke(method):
                result = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a49",
                    method=method, input={}, timeoutMs=10000,
                )
                self.assertFalse(marker.exists())
                self.assertFalse(executed.exists())
                return result

            baseline = invoke("baseline")
            self.assertEqual(baseline["location"]["directory"], str(workspace))
            names = {"a49-x", "a49-y"}
            self.assertTrue(names.isdisjoint(entry["name"] for entry in baseline["data"]))

            def check_catalog(method, description):
                catalog = invoke(method)
                self.assertEqual(catalog["location"], baseline["location"])
                self.assertEqual(
                    [entry for entry in catalog["data"] if entry["name"] not in names], baseline["data"],
                )
                self.assertEqual(
                    [entry for entry in catalog["data"] if entry["name"] in names],
                    [{"name": "a49-x", "description": description}, {"name": "a49-y", "description": "other"}],
                )

            check_catalog("read", "second")
            setup = invoke("checks")
            self.assertGreaterEqual(len(setup), 3)
            self.assertTrue(all(result is True for result in setup))
            replay = invoke("reload")
            self.assertIs(replay["isUndefined"], True)
            self.assertEqual(replay["calls"], ["A", "B"])
            self.assertEqual(replay["checks"], [True, True, True])
            check_catalog("read", "second")
            check_catalog("disposeB", "first")
            self.assertEqual(invoke("disposeA"), baseline)
            self.assertTrue(all(result is True for result in invoke("checks")))

            bridge.dispose(instance)
            wait_for_single_marker(marker)
            assert_single_marker(self, marker)
            bridge.close()
            assert_single_marker(self, marker)
            self.assertFalse(executed.exists())
