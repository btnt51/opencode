import json
from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a36.ts").resolve()
IDS = ["a36-z", "a36-m", "a36-a", "build", "a36-missing"]


def unpack(catalog):
    records = [json.loads(value) for value in catalog["records"]]

    def expand(index):
        return records[index] if index is not None else None

    events = catalog["events"]
    for event in events:
        event["value"] = expand(event["value"])
        for field in ("entries", "list"):
            event[field] = [expand(index) for index in event[field]]
    return events, {"gets": catalog["gets"], "list": catalog["list"]}


class AgentContextA36(unittest.TestCase):
    def assert_visible(self, agent, key):
        self.assertEqual(agent["id"], key)
        self.assertEqual(agent["mode"], "primary")
        self.assertIs(agent["hidden"], False)
        self.assertEqual(agent["description"], f"A36 {key}")

    def assert_editor(self, event, stage, expected):
        self.assertEqual(event["stage"], stage)
        self.assertIs(event["array"], True)
        by_id = {agent["id"]: agent for agent in expected}
        self.assertEqual(event["missing"], [key not in by_id for key in IDS])
        self.assertEqual(event["entries"], [by_id.get(key) for key in IDS])
        self.assertEqual(event["list"], expected)
        if "a36-z" in by_id and "build" in by_id:
            order = [agent["id"] for agent in event["list"]]
            self.assertLess(order.index("a36-z"), order.index("build"))

    def assert_persistent(self, events):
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

    def assert_temporary(self, events, selected):
        before, first, repeated, unknown = events
        self.assert_editor(before, "temporary", selected)
        remaining = [entry for entry in selected if entry["id"] != "a36-m"]
        for event, key in ((first, "a36-m"), (repeated, "a36-m"), (unknown, "a36-missing")):
            self.assertIs(event["value"], True)
            self.assert_editor(event, f"removed {key}", remaining)

    def assert_callbacks(self, events, persistent, removed=False, replay=False):
        seen = []
        index = 0
        while index < len(events):
            stage = events[index]["stage"]
            seen.append(stage)
            if stage == "before":
                self.assertEqual(events[index:index + 7], persistent)
                index += 7
                continue
            self.assertTrue(removed, "temporary callback survived scope closure")
            self.assert_temporary(events[index:index + 4], persistent[-1]["list"])
            index += 4
        if removed:
            self.assertIn("temporary", seen)
        if replay:
            self.assertEqual(seen, ["before"])

    def assert_catalog(self, catalog, workspace, removed=False):
        location = catalog["list"]["location"]
        self.assertEqual(location["directory"], str(workspace))
        agents = catalog["list"]["data"]
        self.assertEqual(agents[0]["id"], "build" if removed else "a36-m")
        if removed:
            order = [agent["id"] for agent in agents]
            self.assertLess(order.index("build"), order.index("a36-z"))
        self.assertEqual(len(catalog["gets"]), len(IDS))
        for key, lookup in zip(IDS, catalog["gets"]):
            matches = [agent for agent in agents if agent["id"] == key]
            if key == "a36-missing" or (removed and key == "a36-m"):
                self.assertEqual(lookup, {"response": None, "error": f"Agent not found: {key}"})
                self.assertEqual(matches, [])
                continue
            self.assertIsNone(lookup["error"])
            response = lookup["response"]
            self.assertEqual(response["location"], location)
            self.assert_visible(response["data"], key)
            self.assertEqual(matches, [response["data"]])

    def test_scoped_removal_restores_selection_after_error_and_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a36-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a36-owner-marker"
            markers = []
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a36",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                events, baseline = unpack(invoke("read"))
                persistent = events[:7]
                self.assert_persistent(persistent)
                self.assert_callbacks(events, persistent)
                self.assert_catalog(baseline, workspace)

                expected = [baseline["gets"][IDS.index("build")]["response"]["data"]]
                expected.extend(agent for agent in baseline["list"]["data"] if agent["id"] not in ("build", "a36-m"))
                for phase in ("failScope", "interruptScope"):
                    with self.subTest(phase=phase):
                        marker = workspace / f"a36-{phase}-marker"
                        self.assertFalse(marker.exists())
                        result = invoke(phase)
                        self.assertIsNone(result["readyError"], f"{phase} preparation failed: {result['readyError']}")
                        if phase == "failScope":
                            self.assertEqual(result["message"], "A36 scope failure")
                        else:
                            self.assertIs(result["interrupted"], True)
                        self.assertEqual(len(result["inside"]), 1)
                        events, inside = unpack(result["inside"][0])
                        self.assert_callbacks(events, persistent, removed=True)
                        self.assert_catalog(inside, workspace, removed=True)
                        self.assertEqual(inside["list"]["location"], baseline["list"]["location"])
                        self.assertEqual(inside["list"]["data"], expected)
                        events, after = unpack(result["after"])
                        self.assert_callbacks(events, persistent)
                        self.assertEqual(after, baseline)
                        wait_for_single_marker(marker)
                        markers.append(marker)
                        for method in ("reload", "read"):
                            events, current = unpack(invoke(method))
                            self.assert_callbacks(events, persistent, replay=method == "reload")
                            self.assertEqual(current, baseline)
                            assert_single_marker(self, marker)

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                for marker in [owner, *markers]:
                    assert_single_marker(self, marker)
                bridge.close()
                for marker in [owner, *markers]:
                    assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
