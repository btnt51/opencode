import json
from pathlib import Path
import unittest

from driver import session, settings


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a33.ts").resolve()
IDS = ["a33-z", "a33-m", "a33-a", "build", "a33-missing"]


def expand_snapshots(result):
    records = [json.loads(value) for value in result["records"]]

    def expand(state):
        for field in ("entries", "list"):
            state[field] = [records[index] if index is not None else None for index in state[field]]

    for call in result["calls"]:
        expand(call["before"])
        for step in call["steps"]:
            expand(step["state"])
        if "selected" in call:
            expand(call["cleared"]["state"])
            expand(call["selected"])


class AgentContextA33(unittest.TestCase):
    def assert_visible(self, agent, key):
        self.assertEqual(agent["id"], key)
        self.assertEqual(agent["description"], f"A33 {key}")
        self.assertEqual(agent["mode"], "primary")
        self.assertIs(agent["hidden"], False)

    def assert_editor(self, state, expected):
        by_id = {agent["id"]: agent for agent in expected}
        self.assertIs(state["array"], True)
        self.assertEqual(state["missing"], [key not in by_id for key in IDS])
        self.assertEqual(state["entries"], [by_id.get(key) for key in IDS])
        self.assertEqual(state["list"], expected)
        if "a33-z" in by_id and "build" in by_id:
            order = [agent["id"] for agent in state["list"]]
            self.assertLess(order.index("a33-z"), order.index("build"))

    def assert_creation(self, call):
        self.assertEqual(call["name"], "A")
        expected = call["before"]["list"]
        self.assertTrue((set(IDS) - {"build"}).isdisjoint(agent["id"] for agent in expected))
        self.assert_editor(call["before"], expected)
        expected = [agent for agent in expected if agent["id"] != "build"]
        self.assertIs(call["cleared"]["returnedUndefined"], True)
        self.assert_editor(call["cleared"]["state"], expected)
        self.assertEqual([step["id"] for step in call["steps"]], IDS[:4])
        for i, step in enumerate(call["steps"]):
            self.assertIs(step["returnedUndefined"], True)
            agent = step["state"]["entries"][i]
            self.assert_visible(agent, IDS[i])
            expected = [*expected, agent]
            self.assert_editor(step["state"], expected)
        self.assert_editor(call["selected"], expected)

    def assert_removals(self, call, selected):
        self.assertEqual(call["name"], "B")
        self.assertEqual(call["before"], selected)
        self.assertEqual([step["id"] for step in call["steps"]], ["a33-m", "a33-m", "a33-missing"])
        remaining = [entry for entry in selected["list"] if entry["id"] != "a33-m"]
        for step in call["steps"]:
            self.assertIs(step["returnedUndefined"], True)
            self.assert_editor(step["state"], remaining)

    def assert_public(self, result, workspace, removed):
        location = result["list"]["location"]
        self.assertEqual(location["directory"], workspace)
        agents = result["list"]["data"]
        self.assertEqual(agents[0]["id"], "build" if removed else "a33-m")
        if removed:
            order = [agent["id"] for agent in agents]
            self.assertLess(order.index("build"), order.index("a33-z"))
        self.assertEqual(len(result["gets"]), len(IDS))
        for key, lookup in zip(IDS, result["gets"]):
            matches = [agent for agent in agents if agent["id"] == key]
            if key == "a33-missing" or (removed and key == "a33-m"):
                self.assertEqual(lookup, {"error": f"Agent not found: {key}"})
                self.assertEqual(matches, [])
                continue
            response = lookup["response"]
            self.assertEqual(response["location"], location)
            self.assert_visible(response["data"], key)
            self.assertEqual(matches, [response["data"]])

    def test_removing_the_selected_agent_uses_build_until_the_transform_is_disposed(self):
        with session(RUST_BIN, BUN, HOST, ROOT, "promise", PLUGIN) as (bridge, workspace, instance):
            def invoke(method):
                result = bridge.call(
                    "rpc.call", instance=instance, rpcID="fixture.agent-context.a33",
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
            self.assert_public(initial, workspace, False)

            early = invoke("removeMissing")
            self.assertTrue(early["calls"])
            self.assertEqual(len(early["calls"]) % 2, 0)
            for index in range(0, len(early["calls"]), 2):
                first, second = early["calls"][index:index + 2]
                self.assertEqual(first, creation)
                self.assertEqual(second["name"], "B")
                self.assertEqual(second["before"], creation["selected"])
                self.assertEqual(len(second["steps"]), 1)
                step = second["steps"][0]
                self.assertEqual(step["id"], "a33-missing")
                self.assertIs(step["returnedUndefined"], True)
                self.assertEqual(step["state"], second["before"])
            restored = invoke("disposeB")
            self.assertTrue(restored["calls"])
            for call in restored["calls"]:
                self.assertEqual(call, creation)
            for result in (early, restored):
                self.assert_public(result, workspace, False)
                self.assertEqual(result["list"], initial["list"])
                self.assertEqual(result["gets"], initial["gets"])

            agents = initial["list"]["data"]
            fallback = [
                initial["gets"][IDS.index("build")]["response"]["data"],
                *[agent for agent in agents if agent["id"] not in ("build", "a33-m")],
            ]

            for method, removed in (("registerB", True), ("reload", True), ("disposeB", False), ("reload", False)):
                with self.subTest(method=method, removed=removed):
                    result = invoke(method)
                    order = ["A", "B"] if removed else ["A"]
                    calls = result["calls"]
                    self.assertTrue(calls)
                    cycles = 1 if method == "reload" else len(calls) // len(order)
                    self.assertEqual([call["name"] for call in calls], order * cycles)
                    for call in calls:
                        if call["name"] == "A":
                            self.assertEqual(call, creation)
                        else:
                            self.assert_removals(call, creation["selected"])
                    self.assert_public(result, workspace, removed)
                    self.assertEqual(result["list"]["location"], initial["list"]["location"])
                    self.assertEqual(result["list"]["data"], fallback if removed else agents)


if __name__ == "__main__":
    unittest.main()
