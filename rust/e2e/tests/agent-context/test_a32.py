import json
from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a32.ts").resolve()
IDS = ["a32-z", "a32-m", "a32-a", "a32-false"]
PHASES = ("failScope", "interruptScope")


def expected_z(agent, phase):
    first, *rest = agent["permissions"]
    return {
        **agent,
        "description": f"{phase} a32-z",
        "permissions": [{**first, "effect": "deny"}, *rest],
    }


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


class AgentContextA32(unittest.TestCase):
    def assert_defaults(self, agent, key):
        self.assertEqual(agent["id"], key)
        self.assertEqual(agent["name"], key)
        self.assertEqual(agent["mode"], "primary")
        self.assertIs(agent["hidden"], False)
        for field in ("settings", "headers", "body"):
            self.assertEqual(agent["request"][field], {})
        self.assertEqual(
            [(rule["action"], rule["resource"], rule["effect"]) for rule in agent["permissions"]],
            [
                ("*", "*", "allow"),
                ("read", "*.env", "ask"),
                ("read", "*.env.*", "ask"),
                ("read", "*.env.example", "allow"),
            ],
        )

    def assert_editor(self, event, stage, others, entries):
        self.assertEqual(event["stage"], stage)
        self.assertIs(event["array"], True)
        self.assertEqual(event["missing"], [i >= len(entries) for i in range(len(IDS))])
        self.assertEqual(event["entries"], entries + [None] * (len(IDS) - len(entries)))
        self.assertEqual(event["list"], others + entries)

    def assert_add(self, inside, after, others, entries, key, description):
        agent = inside["value"]
        self.assert_defaults(agent, key)
        self.assert_editor(inside, "new", others, entries + [agent])
        entries.append({**agent, "description": description})
        self.assertIs(after["value"], True)
        self.assert_editor(after, "created", others, entries)

    def assert_persistent(self, events):
        before, inside, after, default = events
        others = before["list"]
        self.assertTrue(set(IDS).isdisjoint(agent["id"] for agent in others))
        self.assert_editor(before, "persistent", others, [])
        entries = []
        self.assert_add(inside, after, others, entries, IDS[0], "persistent z")
        self.assert_editor(default, "default-z", others, entries)

    def assert_temporary(self, events, persistent, phase):
        others = persistent[0]["list"]
        entries = [persistent[-1]["entries"][0]]
        self.assert_editor(events[0], "temporary", others, entries)
        self.assert_add(events[1], events[2], others, entries, IDS[1], f"{phase} a32-m")
        self.assert_add(events[3], events[4], others, entries, IDS[2], f"{phase} a32-a")
        self.assert_editor(events[5], "existing", others, entries)
        self.assertEqual(events[5]["value"], entries[0])
        entries[0] = expected_z(entries[0], phase)
        self.assert_editor(events[6], "changed", others, entries)
        self.assertEqual(events[6]["value"], entries[0])
        self.assertIs(events[7]["value"], True)
        self.assert_editor(events[7], "updated", others, entries)
        self.assert_editor(events[8], "default-m", others, entries)

    def assert_callbacks(self, events, persistent, phase=None, reload=False):
        seen = []
        index = 0
        while index < len(events):
            stage = events[index]["stage"]
            seen.append(stage)
            if stage == "persistent":
                self.assertEqual(events[index:index + 4], persistent)
                index += 4
                continue
            self.assertIsNotNone(phase, "temporary callback survived scope closure")
            self.assertEqual(stage, "temporary")
            self.assert_temporary(events[index:index + 9], persistent, phase)
            index += 9
        if phase:
            self.assertIn("temporary", seen)
        if reload:
            self.assertEqual(seen, ["persistent"])

    def assert_catalog(self, catalog, workspace, phase=None, baseline=None):
        location = catalog["list"]["location"]
        self.assertEqual(location["directory"], str(workspace))
        agents = catalog["list"]["data"]
        self.assertEqual(agents[0]["id"], "a32-m" if phase else "a32-z")
        self.assertEqual(len(catalog["gets"]), len(IDS))
        for key, lookup in zip(IDS, catalog["gets"]):
            matches = [agent for agent in agents if agent["id"] == key]
            if key == "a32-false" or (not phase and key != "a32-z"):
                self.assertEqual(lookup, {"response": None, "error": f"Agent not found: {key}"})
                self.assertEqual(matches, [])
                continue
            self.assertIsNone(lookup["error"])
            self.assertEqual(lookup["response"]["location"], location)
            agent = lookup["response"]["data"]
            self.assertEqual(matches, [agent])
            if phase and key == "a32-z":
                self.assertEqual(agent, expected_z(baseline["gets"][0]["response"]["data"], phase))
                continue
            self.assert_defaults(agent, key)
            self.assertEqual(agent["description"], f"{phase} {key}" if phase else "persistent z")
        if phase:
            self.assertEqual(location, baseline["list"]["location"])
            self.assertEqual(
                [agent for agent in agents if agent["id"] not in IDS],
                [agent for agent in baseline["list"]["data"] if agent["id"] not in IDS],
            )

    def test_scoped_updates_restore_after_error_and_fiber_interruption(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a32-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a32-owner-marker"
            markers = []
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a32",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                events, baseline = unpack(invoke("read"))
                persistent = events[:4]
                self.assert_persistent(persistent)
                self.assert_callbacks(events, persistent)
                self.assert_catalog(baseline, workspace)

                for phase in PHASES:
                    with self.subTest(phase=phase):
                        marker = workspace / f"a32-{phase}-marker"
                        self.assertFalse(marker.exists())
                        result = invoke(phase)
                        self.assertIsNone(result["readyError"], f"{phase} preparation failed: {result['readyError']}")
                        if phase == "failScope":
                            self.assertEqual(result["message"], "A32 scope failure")
                        else:
                            self.assertIs(result["interrupted"], True)
                        self.assertEqual(len(result["inside"]), 1)
                        events, inside = unpack(result["inside"][0])
                        self.assert_callbacks(events, persistent, phase)
                        self.assert_catalog(inside, workspace, phase, baseline)
                        events, after = unpack(result["after"])
                        self.assert_callbacks(events, persistent)
                        self.assertEqual(after, baseline)
                        wait_for_single_marker(marker)
                        markers.append(marker)
                        for method in ("reload", "read"):
                            events, current = unpack(invoke(method))
                            self.assert_callbacks(events, persistent, reload=method == "reload")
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
