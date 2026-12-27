import json
from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_failed_plugin, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
HEALTHY = "fixture.agent-context.a34.healthy"
BROKEN = "fixture.agent-context.a34.broken"
IDS = ["a34-z", "a34-m", "a34-a", "build", "a34-previous", "a34-partial", "a34-missing"]


def snapshots(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


class AgentContextA34(unittest.TestCase):
    def assert_visible(self, agent, key):
        self.assertEqual(agent["id"], key)
        self.assertEqual(agent["mode"], "primary")
        self.assertIs(agent["hidden"], False)
        label = "healthy" if key in IDS[:4] else "contribution"
        self.assertEqual(agent["description"], f"{label} {key}")

    def assert_editor(self, event, stage, expected):
        self.assertEqual(event["stage"], stage)
        self.assertIs(event["array"], True)
        by_id = {agent["id"]: agent for agent in expected}
        self.assertEqual(event["missing"], [key not in by_id for key in IDS])
        self.assertEqual(event["entries"], [by_id.get(key) for key in IDS])
        self.assertEqual(event["list"], expected)
        if "a34-z" in by_id and "build" in by_id:
            order = [agent["id"] for agent in event["list"]]
            self.assertLess(order.index("a34-z"), order.index("build"))

    def assert_healthy_editor(self, events):
        expected = events[0]["list"]
        self.assertTrue((set(IDS) - {"build"}).isdisjoint(agent["id"] for agent in expected))
        self.assert_editor(events[0], "before", expected)
        expected = [agent for agent in expected if agent["id"] != "build"]
        self.assertIs(events[1]["value"], True)
        self.assert_editor(events[1], "cleared", expected)
        for i, key in enumerate(IDS[:4]):
            event = events[i + 2]
            self.assertIs(event["value"], True)
            agent = event["entries"][i]
            self.assert_visible(agent, key)
            expected = [*expected, agent]
            self.assert_editor(event, f"created {key}", expected)
        self.assert_editor(events[6], "default", expected)
        return expected

    def assert_broken_editor(self, events, selected, failing):
        before, contribution, removed, repeated, unknown = events
        self.assert_editor(before, "retry" if failing else "before", selected)
        key = "a34-partial" if failing else "a34-previous"
        agent = contribution["entries"][IDS.index(key)]
        self.assert_visible(agent, key)
        self.assertIs(contribution["value"], True)
        self.assert_editor(contribution, "contribution", [*selected, agent])
        remaining = [entry for entry in selected if entry["id"] != "a34-m"] + [agent]
        for event, key in ((removed, "a34-m"), (repeated, "a34-m"), (unknown, "a34-missing")):
            self.assertIs(event["value"], True)
            self.assert_editor(event, f"removed {key}", remaining)

    def assert_public(self, catalog, workspace, installed=False):
        location = catalog["list"]["location"]
        self.assertEqual(location["directory"], str(workspace))
        agents = catalog["list"]["data"]
        self.assertEqual(agents[0]["id"], "build" if installed else "a34-m")
        self.assertEqual(len(catalog["gets"]), len(IDS))
        visible = set(IDS[:4])
        if installed:
            order = [agent["id"] for agent in agents]
            self.assertLess(order.index("build"), order.index("a34-z"))
            visible.remove("a34-m")
            visible.add("a34-previous")
        for key, lookup in zip(IDS, catalog["gets"]):
            matches = [agent for agent in agents if agent["id"] == key]
            if key not in visible:
                self.assertEqual(lookup, {"error": f"Agent not found: {key}"})
                self.assertEqual(matches, [])
                continue
            response = lookup["response"]
            self.assertEqual(response["location"], location)
            self.assert_visible(response["data"], key)
            self.assertEqual(matches, [response["data"]])

    def test_selected_agent_is_restored_after_a_removing_transform_fails(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a34-") as temp:
            workspace = Path(temp).resolve()
            healthy_log = workspace / "a34-healthy.jsonl"
            broken_log = workspace / "a34-broken.jsonl"
            healthy_marker = workspace / "a34-healthy-marker"
            broken_marker = workspace / "a34-broken-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise",
                    plugins=[str(Path(__file__).with_name(f"a34-{name}.ts").resolve()) for name in ("healthy", "broken")],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(rpc, method):
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID=rpc, method=method, input={}, timeoutMs=10000,
                    )

                self.assertEqual(invoke(BROKEN, "ping"), "pong")
                original = invoke(HEALTHY, "read")
                self.assert_public(original, workspace)
                healthy = snapshots(healthy_log)[:7]
                selected = self.assert_healthy_editor(healthy)

                previous = invoke(BROKEN, "register")
                installed = invoke(HEALTHY, "read")
                self.assert_public(installed, workspace, installed=True)
                self.assertEqual(installed["gets"][IDS.index("a34-previous")], {"response": previous})
                self.assertEqual(installed["list"]["location"], original["list"]["location"])
                fallback = [original["gets"][IDS.index("build")]["response"]["data"]]
                fallback.extend(agent for agent in original["list"]["data"] if agent["id"] not in ("build", "a34-m"))
                self.assertEqual(
                    [agent for agent in installed["list"]["data"] if agent["id"] != "a34-previous"], fallback,
                )
                active = snapshots(broken_log)
                self.assertTrue(active)
                for offset in range(0, len(active), 5):
                    self.assert_broken_editor(active[offset:offset + 5], selected, False)
                self.assertFalse(broken_marker.exists())
                self.assertFalse(healthy_marker.exists())
                self.assertEqual(invoke(BROKEN, "fail"), "armed")

                for attempt in range(2):
                    reload = invoke(HEALTHY, "reload")
                    self.assertIs(reload["voidResult"], True)
                    self.assertGreater(reload["after"], reload["before"])
                    self.assertEqual(snapshots(healthy_log), healthy * reload["after"])
                    if attempt == 0:
                        failed = wait_for_failed_plugin(bridge, instance, HEALTHY, BROKEN)
                        self.assertEqual(failed["status"], "failed")
                        self.assertEqual(
                            failed["error"],
                            "Plugin disabled after agent.transform failed. Check server logs for details.",
                        )
                        self.assertRegex(failed["ref"], r"^err_[0-9a-f]{8}$")
                        wait_for_single_marker(broken_marker)
                    history = snapshots(broken_log)
                    self.assertEqual(history[:len(active)], active)
                    self.assert_broken_editor(history[len(active):], selected, True)
                    self.assertEqual(invoke(HEALTHY, "plugins"), [failed])
                    with self.assertRaisesRegex(AssertionError, r"public bridge operation rpc\.call failed with code CALL_FAILED$"):
                        invoke(BROKEN, "ping")
                    restored = invoke(HEALTHY, "read")
                    self.assert_public(restored, workspace)
                    self.assertEqual(restored, original)
                    assert_single_marker(self, broken_marker)
                    self.assertFalse(healthy_marker.exists())

                bridge.dispose(instance)
                wait_for_single_marker(healthy_marker)
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)
                bridge.close()
                assert_single_marker(self, broken_marker)
                assert_single_marker(self, healthy_marker)


if __name__ == "__main__":
    unittest.main()
