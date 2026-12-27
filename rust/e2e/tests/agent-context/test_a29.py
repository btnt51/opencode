import json
from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a29.ts").resolve()
IDS = ["a29-z", "a29-m", "a29-a"]
PHASES = ("registerB", "append", "replace", "copyRules", "singleRule", "editFirst", "insertSecond")
ASK = {"action": "external_directory", "resource": "*", "effect": "ask"}
DENY = {"action": "external_directory", "resource": "fixture/*", "effect": "deny"}


def expected_z(agent, operation):
    if operation == "registerB":
        return {**agent, "description": "B a29-z"}
    if operation == "append":
        return {**agent, "permissions": [*agent["permissions"], ASK, DENY]}
    if operation == "replace":
        return {**agent, "permissions": [DENY, ASK, DENY]}
    if operation == "singleRule":
        return {**agent, "permissions": [{"action": "*", "resource": "*", "effect": "allow"}]}
    if operation == "editFirst":
        first, *rest = agent["permissions"]
        return {**agent, "permissions": [{**first, "effect": "deny"}, *rest]}
    if operation == "insertSecond":
        first, *rest = agent["permissions"]
        return {**agent, "permissions": [first, {**DENY, "resource": "*"}, *rest]}
    return agent


def expand_snapshots(result):
    records = [json.loads(value) for value in result["records"]]

    def expand(state):
        for field in ("entries", "list"):
            state[field] = [records[index] if index is not None else None for index in state[field]]

    for call in result["calls"]:
        expand(call["before"])
        if "updates" in call:
            expand(call["after"])
        for update in call.get("updates", [call]):
            for inside in update["inside"] + update.get("changed", []):
                inside["agent"] = records[inside["agent"]]
                expand(inside["state"])
            expand(update["after"])


class AgentContextA29(unittest.TestCase):
    def assert_agent(self, agent, key, operation=None):
        self.assertEqual(agent["id"], key)
        self.assertEqual(agent["name"], key)
        self.assertEqual(agent["mode"], "primary")
        self.assertIs(agent["hidden"], False)
        for field in ("settings", "headers", "body"):
            self.assertEqual(agent["request"][field], {})
        expected = [
            ("*", "*", "allow"),
            ("read", "*.env", "ask"),
            ("read", "*.env.*", "ask"),
            ("read", "*.env.example", "allow"),
        ]
        if operation == "append":
            expected.extend([("external_directory", "*", "ask"), ("external_directory", "fixture/*", "deny")])
        if operation == "replace":
            expected = [
                ("external_directory", "fixture/*", "deny"),
                ("external_directory", "*", "ask"),
                ("external_directory", "fixture/*", "deny"),
            ]
        if operation == "singleRule":
            expected = [("*", "*", "allow")]
        if operation == "editFirst":
            expected[0] = ("*", "*", "deny")
        if operation == "insertSecond":
            expected.insert(1, ("external_directory", "*", "deny"))
        self.assertEqual(
            [(rule["action"], rule["resource"], rule["effect"]) for rule in agent["permissions"]],
            expected,
        )

    def assert_editor(self, state, others, entries):
        self.assertIs(state["array"], True)
        self.assertIs(state["alternateMissing"], True)
        self.assertEqual(state["missing"], [key not in IDS[:len(entries)] for key in IDS])
        self.assertEqual(state["entries"], entries + [None] * (len(IDS) - len(entries)))
        self.assertEqual(state["list"], others + entries)

    def assert_creation(self, call):
        self.assertEqual(call["name"], "A")
        others = call["before"]["list"]
        self.assertTrue(set(IDS + ["a29-false"]).isdisjoint(agent["id"] for agent in others))
        self.assert_editor(call["before"], others, [])
        entries = []
        self.assertEqual(len(call["updates"]), len(IDS))
        for key, update in zip(IDS, call["updates"]):
            self.assertIs(update["returnedUndefined"], True)
            self.assertEqual(len(update["inside"]), 1)
            inside = update["inside"][0]
            self.assert_agent(inside["agent"], key)
            self.assert_editor(inside["state"], others, entries + [inside["agent"]])
            entries.append({**inside["agent"], "description": f"A {key}"})
            self.assert_editor(update["after"], others, entries)
        self.assert_editor(call["after"], others, entries)

    def assert_update(self, call, creation, operation):
        self.assertEqual(call["name"], "B")
        self.assertIs(call["returnedUndefined"], True)
        original = creation["after"]
        self.assertEqual(call["before"], original)
        z, m, a = original["entries"]
        self.assertEqual(call["inside"], [{"agent": z, "state": original}])
        changed = expected_z(z, operation)
        self.assert_editor(call["after"], creation["before"]["list"], [changed, m, a])
        if operation != "registerB":
            self.assertEqual(call["changed"], [{"agent": changed, "state": call["after"]}])

    def assert_public(self, result, workspace, operation):
        self.assertNotIn("failure", result["list"], f"agent.list failed: {result['list'].get('failure')}")
        location = result["list"]["location"]
        self.assertEqual(location["directory"], workspace)
        agents = result["list"]["data"]
        self.assertEqual(agents[0]["id"], "a29-m")
        self.assertNotIn("a29-false", [agent["id"] for agent in agents])
        self.assertEqual(result["alternateError"], "Agent not found: a29-false")
        self.assertEqual(len(result["gets"]), len(IDS))
        for key, response in zip(IDS, result["gets"]):
            self.assertNotIn("failure", response, f"agent.get({key}) failed: {response.get('failure')}")
            self.assertEqual(response["location"], location)
            agent = response["data"]
            self.assert_agent(agent, key, operation if key == "a29-z" else None)
            edited = operation == "registerB" and key == "a29-z"
            self.assertEqual(agent["description"], "B a29-z" if edited else f"A {key}")
            self.assertEqual([item for item in agents if item["id"] == key], [agent])

    def test_update_observes_creation_and_replays_in_registration_order(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            def invoke(method):
                result = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a29",
                    method=method, input={}, timeoutMs=10000,
                )
                expand_snapshots(result)
                return result

            initial = invoke("read")
            self.assertTrue(initial["calls"])
            creation = initial["calls"][0]
            self.assert_creation(creation)
            for call in initial["calls"]:
                self.assertEqual(call, creation)
            self.assert_public(initial, workspace, None)

            for phase in PHASES:
                for method, operation in ((phase, phase), ("reload", phase), ("disposeB", None), ("reload", None)):
                    with self.subTest(phase=phase, method=method, active=operation is not None):
                        result = invoke(method)
                        calls = result["calls"]
                        order = ["A", "B"] if operation else ["A"]
                        self.assertTrue(calls)
                        cycles = 1 if method == "reload" else len(calls) // len(order)
                        self.assertEqual([call["name"] for call in calls], order * cycles)
                        for call in calls:
                            if call["name"] == "A":
                                self.assertEqual(call, creation)
                            else:
                                self.assert_update(call, creation, operation)
                        self.assert_public(result, workspace, operation)
                        self.assertEqual(result["list"]["location"], initial["list"]["location"])
                        self.assertEqual(result["list"]["data"], [
                            expected_z(agent, operation) if agent["id"] == "a29-z" else agent
                            for agent in initial["list"]["data"]
                        ])


if __name__ == "__main__":
    unittest.main()
