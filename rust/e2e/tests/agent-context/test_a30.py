import json
from pathlib import Path
import tempfile
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_failed_plugin, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
HEALTHY = "fixture.agent-context.a30.healthy"
BROKEN = "fixture.agent-context.a30.broken"
IDS = ["a30-z", "a30-m", "a30-a", "a30-previous", "a30-partial", "a30-false"]


def snapshots(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


class AgentContextA30(unittest.TestCase):
    def assert_agent(self, agent, key):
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

    def assert_healthy_editor(self, events):
        others = events[0]["list"]
        self.assertTrue(set(IDS).isdisjoint(agent["id"] for agent in others))
        self.assert_editor(events[0], "before", others, [])
        entries = []
        for i, key in enumerate(IDS[:3]):
            inside, after = events[1 + i * 2:3 + i * 2]
            agent = inside["value"]
            self.assert_agent(agent, key)
            self.assert_editor(inside, "new", others, entries + [agent])
            entries.append({**agent, "description": f"healthy {key}"})
            self.assertIs(after["value"], True)
            self.assert_editor(after, "created", others, entries)
        self.assert_editor(events[7], "default", others, entries)
        return others, entries

    def assert_broken_editor(self, events, others, healthy, failing):
        before, inside, created, existing, after = events
        self.assert_editor(before, "retry" if failing else "before", others, healthy)
        key = "a30-partial" if failing else "a30-previous"
        agent = inside["value"]
        self.assert_agent(agent, key)
        self.assert_editor(inside, "new", others, healthy + [agent])
        entries = healthy + [{**agent, "description": f"contribution {key}"}]
        self.assertIs(created["value"], True)
        self.assert_editor(created, "created", others, entries)
        self.assert_editor(existing, "existing", others, entries)
        self.assertEqual(existing["value"], healthy[0])
        if failing:
            first, *rest = healthy[0]["permissions"]
            entries[0] = {
                **healthy[0], "description": "partial z", "permissions": [{**first, "effect": "deny"}, *rest],
            }
            self.assertEqual(after["value"], entries[0])
            self.assert_editor(after, "partial", others, entries)
            return
        entries[0] = {**healthy[0], "description": "previous z"}
        self.assertIs(after["value"], True)
        self.assert_editor(after, "updated", others, entries)

    def assert_public(self, catalog, workspace, installed=False):
        location = catalog["list"]["location"]
        self.assertEqual(location["directory"], str(workspace))
        agents = catalog["list"]["data"]
        self.assertEqual(agents[0]["id"], "a30-m")
        self.assertEqual(len(catalog["gets"]), len(IDS))
        descriptions = {key: f"healthy {key}" for key in IDS[:3]}
        if installed:
            descriptions.update({"a30-z": "previous z", "a30-previous": "contribution a30-previous"})
        for key, lookup in zip(IDS, catalog["gets"]):
            matches = [agent for agent in agents if agent["id"] == key]
            if key not in descriptions:
                self.assertEqual(lookup, {"error": f"Agent not found: {key}"})
                self.assertEqual(matches, [])
                continue
            response = lookup["response"]
            self.assertEqual(response["location"], location)
            self.assert_agent(response["data"], key)
            self.assertEqual(response["data"]["description"], descriptions[key])
            self.assertEqual(matches, [response["data"]])

    def test_synchronous_update_failure_rolls_back_old_and_partial_contributions(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a30-") as temp:
            workspace = Path(temp).resolve()
            healthy_log = workspace / "a30-healthy.jsonl"
            broken_log = workspace / "a30-broken.jsonl"
            caught = workspace / "a30-caught.jsonl"
            healthy_marker = workspace / "a30-healthy-marker"
            broken_marker = workspace / "a30-broken-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                opened = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise",
                    plugins=[str(Path(__file__).with_name(f"a30-{name}.ts").resolve()) for name in ("healthy", "broken")],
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
                healthy = snapshots(healthy_log)[:8]
                others, entries = self.assert_healthy_editor(healthy)

                previous = invoke(BROKEN, "register")
                installed = invoke(HEALTHY, "read")
                self.assert_public(installed, workspace, installed=True)
                self.assertEqual(installed["gets"][3], {"response": previous})
                self.assertEqual(
                    [agent for agent in installed["list"]["data"] if agent["id"] != "a30-previous"],
                    [
                        {**agent, "description": "previous z"} if agent["id"] == "a30-z" else agent
                        for agent in original["list"]["data"]
                    ],
                )
                active = snapshots(broken_log)
                self.assertTrue(active)
                for offset in range(0, len(active), 5):
                    self.assert_broken_editor(active[offset:offset + 5], others, entries, False)
                self.assertFalse(caught.exists())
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
                    self.assertEqual(caught.read_text(), "true\n")
                    history = snapshots(broken_log)
                    self.assertEqual(history[:len(active)], active)
                    self.assert_broken_editor(history[len(active):], others, entries, True)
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
