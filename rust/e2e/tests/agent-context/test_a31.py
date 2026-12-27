import json
from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a31.ts").resolve()
IDS = ["a31-z", "a31-m", "a31-a", "a31-false"]
PHASES = (
    "edit", "append", "replace", "copyRules", "singleRule", "editFirst", "insertSecond",
    "prependDeny", "copiedInsert", "duplicateAsk",
)
NESTED = ("append", "duplicateAsk", "singleRule")
ASK = {"action": "external_directory", "resource": "*", "effect": "ask"}
DENY = {"action": "external_directory", "resource": "fixture/*", "effect": "deny"}


def expected_z(agent, phase):
    first, *rest = agent["permissions"]
    if phase == "edit":
        return {**agent, "description": "edited z"}
    if phase == "append":
        return {**agent, "permissions": [*agent["permissions"], ASK, DENY]}
    if phase == "replace":
        return {**agent, "permissions": [DENY, ASK, DENY]}
    if phase == "singleRule":
        return {**agent, "permissions": [{"action": "*", "resource": "*", "effect": "allow"}]}
    if phase == "editFirst":
        return {**agent, "permissions": [{**first, "effect": "deny"}, *rest]}
    if phase in ("insertSecond", "copiedInsert"):
        return {**agent, "permissions": [first, {**DENY, "resource": "*"}, *rest]}
    if phase == "prependDeny":
        return {**agent, "permissions": [{"action": "*", "resource": "*", "effect": "deny"}, *agent["permissions"]]}
    if phase == "duplicateAsk":
        return {**agent, "permissions": [*agent["permissions"], ASK, ASK]}
    if phase == "recreated":
        return {**agent, "description": "recreated z"}
    return agent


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


class AgentContextA31(unittest.TestCase):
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
        by_id = {agent["id"]: agent for agent in entries}
        self.assertEqual(event["missing"], [key not in by_id for key in IDS])
        self.assertEqual(event["entries"], [by_id.get(key) for key in IDS])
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
        self.assert_add(events[1], events[2], others, entries, IDS[1], "temporary a31-m")
        self.assert_add(events[3], events[4], others, entries, IDS[2], "temporary a31-a")
        self.assert_editor(events[5], "existing", others, entries)
        self.assertEqual(events[5]["value"], entries[0])
        entries[0] = expected_z(entries[0], phase)
        if phase != "edit":
            self.assert_editor(events[6], "changed", others, entries)
            self.assertEqual(events[6]["value"], entries[0])
        self.assertIs(events[-2]["value"], True)
        self.assert_editor(events[-2], "updated", others, entries)
        self.assert_editor(events[-1], "default-m", others, entries)

    def assert_third(self, events, persistent, phase, prior):
        others = persistent[0]["list"]
        z, m, a = prior["entries"][:3]
        self.assert_editor(events[0], "third", others, [z, m, a])
        if phase != "singleRule":
            self.assertEqual(len(events), 1)
            self.assertEqual(len(z["permissions"]), 6)
            return
        self.assertEqual(z["permissions"], [{"action": "*", "resource": "*", "effect": "allow"}])
        self.assertIs(events[1]["value"], True)
        self.assert_editor(events[1], "removed", others, [m, a])
        self.assertEqual(events[2]["value"], persistent[1]["value"])
        self.assert_add(events[2], events[3], others, [m, a], IDS[0], "recreated z")

    def assert_callbacks(self, events, persistent, phase=None, reload=False, third=None, closing=False):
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
            if stage == "third":
                self.assertIsNotNone(third, "third registration survived its scope")
                size = 4 if phase == "singleRule" else 1
                self.assert_third(events[index:index + size], persistent, phase, third)
                index += size
                continue
            self.assertEqual(stage, "temporary")
            size = 8 if phase == "edit" else 9
            self.assert_temporary(events[index:index + size], persistent, phase)
            index += size
        if third is not None:
            self.assertIn("third", seen)
        elif phase and not closing:
            self.assertIn("temporary", seen)
        if reload:
            order = ["persistent", "temporary"] if phase else ["persistent"]
            if third is not None:
                order.append("third")
            self.assertEqual(seen, order)

    def assert_catalog(self, catalog, workspace, phase=None, baseline=None):
        location = catalog["list"]["location"]
        self.assertEqual(location["directory"], str(workspace))
        agents = catalog["list"]["data"]
        self.assertEqual(agents[0]["id"], "a31-m" if phase else "a31-z")
        self.assertEqual(len(catalog["gets"]), len(IDS))
        for key, lookup in zip(IDS, catalog["gets"]):
            matches = [agent for agent in agents if agent["id"] == key]
            if key == "a31-false" or (not phase and key != "a31-z"):
                self.assertEqual(lookup, {"response": None, "error": f"Agent not found: {key}"})
                self.assertEqual(matches, [])
                continue
            self.assertIsNone(lookup["error"])
            self.assertEqual(lookup["response"]["location"], location)
            agent = lookup["response"]["data"]
            self.assertEqual(matches, [agent])
            if phase and key == "a31-z":
                self.assertEqual(agent, expected_z(baseline["gets"][0]["response"]["data"], phase))
                continue
            self.assert_defaults(agent, key)
            self.assertEqual(agent["description"], f"temporary {key}" if phase else "persistent z")
        if phase:
            self.assertEqual(location, baseline["list"]["location"])
            self.assertEqual(
                [agent for agent in agents if agent["id"] not in IDS],
                [agent for agent in baseline["list"]["data"] if agent["id"] not in IDS],
            )

    def test_scoped_updates_replay_and_restore_the_persistent_agent(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a31-") as temp:
            workspace = Path(temp).resolve()
            owner = workspace / "a31-owner-marker"
            markers = []
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )
                instance = opened.get("instance")
                self.assertIsInstance(instance, str)

                def invoke(method):
                    result = bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a31",
                        method=method, input={}, timeoutMs=10000,
                    )
                    self.assertFalse(owner.exists())
                    return result

                reads = 0

                def check_read(catalog):
                    nonlocal reads
                    self.assertEqual(len(catalog["unchanged"]), reads)
                    for index, unchanged in enumerate(catalog["unchanged"]):
                        self.assertIs(unchanged, True, f"earlier get/list response {index} changed on read {reads}")
                    reads += 1
                    return unpack(catalog)

                events, baseline = check_read(invoke("read"))
                persistent = events[:4]
                self.assert_persistent(persistent)
                self.assert_callbacks(events, persistent)
                self.assert_catalog(baseline, workspace)

                for phase in PHASES:
                    with self.subTest(phase=phase):
                        marker = workspace / f"a31-{phase}-marker"
                        third_marker = workspace / f"a31-{phase}-third-marker"
                        self.assertFalse(marker.exists())
                        self.assertFalse(third_marker.exists())
                        result = invoke(phase)
                        events, inside = check_read(result["inside"])
                        self.assert_callbacks(events, persistent, phase)
                        self.assert_catalog(inside, workspace, phase, baseline)
                        events, replay = check_read(result["replay"])
                        self.assert_callbacks(events, persistent, phase, reload=True)
                        self.assertEqual(replay, inside)

                        third = result["third"]
                        if phase in NESTED:
                            self.assertIsNotNone(third)
                            prior = events[-1]
                            events, nested = check_read(third["inside"])
                            self.assert_callbacks(events, persistent, phase, third=prior)
                            if phase == "singleRule":
                                self.assert_catalog(nested, workspace, "recreated", baseline)
                                self.assertEqual(nested["gets"][1:], inside["gets"][1:])
                                self.assertEqual(
                                    [agent for agent in nested["list"]["data"] if agent["id"] != IDS[0]],
                                    [agent for agent in inside["list"]["data"] if agent["id"] != IDS[0]],
                                )
                            else:
                                self.assertEqual(nested, inside)
                            events, nested_replay = check_read(third["replay"])
                            self.assert_callbacks(events, persistent, phase, reload=True, third=prior)
                            self.assertEqual(nested_replay, nested)
                            events, restored = check_read(third["after"])
                            self.assert_callbacks(events, persistent, phase, closing=True)
                            self.assertEqual(restored, inside)
                            events, restored_replay = check_read(third["restored"])
                            self.assert_callbacks(events, persistent, phase, reload=True)
                            self.assertEqual(restored_replay, inside)
                            wait_for_single_marker(third_marker)
                            markers.append(third_marker)
                        else:
                            self.assertIsNone(third)
                            self.assertFalse(third_marker.exists())

                        events, after = check_read(result["after"])
                        self.assert_callbacks(events, persistent)
                        self.assertEqual(after, baseline)
                        wait_for_single_marker(marker)
                        markers.append(marker)
                        for method in ("reload", "read"):
                            events, current = check_read(invoke(method))
                            self.assert_callbacks(events, persistent, reload=method == "reload")
                            self.assertEqual(current, baseline)
                            assert_single_marker(self, marker)
                            if phase in NESTED:
                                assert_single_marker(self, third_marker)

                bridge.dispose(instance)
                wait_for_single_marker(owner)
                for marker in [owner, *markers]:
                    assert_single_marker(self, marker)
                bridge.close()
                for marker in [owner, *markers]:
                    assert_single_marker(self, marker)


if __name__ == "__main__":
    unittest.main()
