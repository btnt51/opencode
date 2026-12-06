"""Public JSONL coverage for instruction state across move, revert, and fork."""

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
import uuid


RUST_DIR = Path(__file__).resolve().parents[3]
FIXTURE_PATH = RUST_DIR / "e2e/test_native_instructions.py"
SPEC = importlib.util.spec_from_file_location("native_instructions_fixture", FIXTURE_PATH)
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)
LOCATION_SPEC = importlib.util.spec_from_file_location(
    "m3_location_host_fixture", RUST_DIR / "e2e/tests/m3-location-host/test_location_host.py"
)
location_fixture = importlib.util.module_from_spec(LOCATION_SPEC)
LOCATION_SPEC.loader.exec_module(location_fixture)


class InstructionTransitions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-instruction-transitions-")
        self.root = Path(self.temp.name).resolve()
        self.a = self.root / "A"
        self.b = self.root / "B"
        self.a.mkdir()
        self.b.mkdir()
        self.provider = fixture.NativeGateProvider(mode="normal")
        self.agent = None
        self.serial = 0

    def tearDown(self):
        if getattr(self, "location_server", None) is not None:
            self.location_server.close()
        if self.agent is not None and self.agent.process.poll() is None:
            self.agent.close()
        self.provider.close()
        self.temp.cleanup()

    def start(self, db_name="state.db", directory=None, reuse=False):
        if self.agent is not None and self.agent.process.poll() is None:
            self.agent.close()
        self.agent = fixture.NativeAgent(
            self.provider, self.root, db_name=db_name, instructions="v2", reuse=reuse,
            directory=directory or self.a,
        )

    def call(self, operation, **fields):
        self.serial += 1
        receipt = self.agent.command(operation, **fields)
        self.assertIn("id", receipt)
        if receipt.get("ok"):
            self.assertIn("result", receipt)
        return receipt

    def result(self, operation, **fields):
        receipt = self.call(operation, **fields)
        self.assertTrue(receipt.get("ok"), receipt)
        return receipt["result"]

    def create(self, session_id=None, directory=None):
        session_id = session_id or "m3-" + uuid.uuid4().hex
        self.result("session.create", sessionID=session_id, **({"location": {"directory": str(directory)}} if directory else {}))
        return session_id

    def put(self, session_id, key, value):
        self.result("session.instructions.entry.put", sessionID=session_id, key=key, value=value)

    def entries(self, session_id):
        return self.result("session.instructions.entry.list", sessionID=session_id)

    def prompt(self, session_id, text):
        item_id = "item-" + uuid.uuid4().hex
        self.result("session.prompt", sessionID=session_id, itemID=item_id, text=text)
        self.result("session.awaitIdle", sessionID=session_id)
        return self.result("session.history", sessionID=session_id)

    def request_body(self, index=-1):
        request = self.provider.requests[index]
        self.assertEqual(request["method"], "POST")
        return json.loads(request["body"])

    def public_text(self, value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, list):
            for item in value:
                yield from self.public_text(item)
        elif isinstance(value, dict):
            for item in value.values():
                yield from self.public_text(item)

    def contains_once(self, value, needle):
        return "\n".join(self.public_text(value)).count(needle)

    def role_text(self, body, roles=("system", "developer", "user", "assistant", "tool")):
        return "\n".join(
            text
            for role in roles
            for text in fixture.chat_message_contents(body, role)
        )

    def capture(self, requirement, data):
        target = os.environ.get("OPENCODE_M3_INSTRUCTION_EVIDENCE")
        if not target:
            return
        path = Path(target)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{requirement}.json").write_text(
            json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )

    def test_ep_move_01_keeps_baseline_and_observes_moved_change_once(self):
        source_baseline = "OWNED_SOURCE_BASELINE_" + uuid.uuid4().hex
        source_update = "OWNED_SOURCE_UPDATE_" + uuid.uuid4().hex
        destination = "OWNED_DESTINATION_" + uuid.uuid4().hex
        (self.a / "AGENTS.md").write_text(source_baseline, encoding="utf-8")
        (self.b / "AGENTS.md").write_text(destination, encoding="utf-8")
        config = self.root / "instruction-config"
        config.mkdir()
        profile = self.root / "profile"
        for directory in (profile / "home", profile / "config", profile / "data", profile / "state"):
            directory.mkdir(parents=True, exist_ok=True)
        manifest = location_fixture.manifest(self.root / "locations.json", [
            {"directory": str(self.a), "model": "fixture-A", "toolPolicy": "none"},
            {"directory": str(self.b), "model": "fixture-B", "toolPolicy": "none"},
        ])
        self.provider.url = self.provider.base_url
        self.location_server = location_fixture.LocationServer(
            self.root, self.provider, manifest=manifest,
            extra=("--restart-recovery", "off", "--instructions", "v2", "--instruction-config", str(config)),
            directory=self.a, profile=profile,
        )

        def command(operation, **fields):
            ident = "move-instructions-" + uuid.uuid4().hex
            status, response = self.location_server.command(operation, ident, **fields)
            self.assertEqual(status, 200, response)
            self.assertEqual(response.get("id"), ident)
            self.assertTrue(response.get("ok"), response)
            return response["result"]

        sid = "move-instructions-" + uuid.uuid4().hex
        command("session.create", sessionID=sid, location={"directory": str(self.a)})
        command("session.prompt", sessionID=sid, itemID="first-" + uuid.uuid4().hex, text="First source observation")
        command("session.awaitIdle", sessionID=sid)
        (self.a / "AGENTS.md").write_text(source_update, encoding="utf-8")
        command("session.prompt", sessionID=sid, itemID="second-" + uuid.uuid4().hex, text="Second source update")
        command("session.awaitIdle", sessionID=sid)
        command("session.move", sessionID=sid, directory=str(self.b))
        command("session.awaitIdle", sessionID=sid)
        command("session.prompt", sessionID=sid, itemID="target-" + uuid.uuid4().hex, text="Target prompt after move")
        command("session.awaitIdle", sessionID=sid)
        target_request = self.provider.wait_request(3, timeout=10)
        target_body = json.loads(target_request["body"])
        target_wire = target_request["body"]
        self.assertEqual(target_wire.count(source_baseline), 1)
        self.assertEqual(target_wire.count(source_update), 1)
        self.assertEqual(target_wire.count(destination), 1)
        self.assertLess(target_wire.index(source_baseline), target_wire.index(source_update))
        self.assertLess(target_wire.index(source_update), target_wire.index(destination))
        self.assertLess(target_wire.index(destination), target_wire.index("Target prompt after move"))

        command("session.prompt", sessionID=sid, itemID="followup-" + uuid.uuid4().hex, text="Unchanged destination follow-up")
        command("session.awaitIdle", sessionID=sid)
        followup = self.provider.wait_request(4, timeout=10)["body"]
        self.assertEqual(followup.count(destination), 1)

        saved_db = self.location_server.db
        self.location_server.close()
        self.location_server = location_fixture.LocationServer(
            self.root, self.provider, manifest=manifest,
            extra=("--restart-recovery", "off", "--instructions", "v2", "--instruction-config", str(config)),
            directory=self.a, db=saved_db, profile=profile,
        )
        reopened = command("session.history", sessionID=sid)
        self.assertEqual(reopened["location"]["directory"], str(self.b))
        self.assertEqual(self.contains_once(reopened, "First source observation"), 1)
        self.assertEqual(self.contains_once(reopened, "Second source update"), 1)
        self.assertEqual(self.contains_once(reopened, "Target prompt after move"), 1)
        self.capture("EP-MOVE-01", {"history": reopened, "request": target_body})

    def test_ep_revert_01_staged_clear_then_commit_updates_baseline(self):
        self.start()
        sid = self.create()
        self.put(sid, "phase", "INSTRUCTION_A")
        first = self.prompt(sid, "First")
        self.put(sid, "phase", "INSTRUCTION_B")
        second = self.prompt(sid, "Second")
        third = self.prompt(sid, "Third")
        self.put(sid, "phase", "INSTRUCTION_C")
        fourth = self.prompt(sid, "Fourth")
        messages = fourth["messages"]
        third_message = next(item for item in messages if item.get("content") == "Third")
        third_id = third_message.get("id") or third_message.get("itemID")
        self.result("session.revert.stage", sessionID=sid, messageID=third_id, files=False)
        staged = self.result("session.history", sessionID=sid)
        self.result("session.revert.clear", sessionID=sid)
        cleared = self.result("session.history", sessionID=sid)
        self.assertEqual(staged, cleared)
        self.assertEqual(self.entries(sid), [{"key": "phase", "value": "INSTRUCTION_C"}])
        self.result("session.revert.stage", sessionID=sid, messageID=third_id, files=False)
        self.assertIsNone(self.result("session.revert.commit", sessionID=sid))
        after = self.result("session.history", sessionID=sid)
        self.assertEqual(self.contains_once(after, "First"), 1)
        self.assertEqual(self.contains_once(after, "Second"), 1)
        self.assertEqual(self.contains_once(after, "Third"), 0)
        self.assertEqual(self.contains_once(after, "Fourth"), 0)
        self.assertEqual(self.entries(sid), [{"key": "phase", "value": "INSTRUCTION_C"}])
        before = len(self.provider.requests)
        self.prompt(sid, "After commit")
        body = self.request_body(before)
        system_text = self.role_text(body, roles=("system", "developer"))
        self.assertIn("INSTRUCTION_C", system_text)
        self.assertNotIn("INSTRUCTION_B", self.role_text(body))
        self.assertIn("First", self.role_text(body))
        self.assertIn("Second", self.role_text(body))
        event_count = len(fixture.instruction_updates([
            event for event in self.agent.events if fixture.event_session(event) == sid
        ]))
        before = len(self.provider.requests)
        self.prompt(sid, "No new instruction change")
        after_updates = fixture.instruction_updates([
            event for event in self.agent.events if fixture.event_session(event) == sid
        ])
        self.assertEqual(len(after_updates), event_count)
        before = len(self.provider.requests)
        self.start(db_name=self.agent.database.name, directory=self.a, reuse=True)
        reopened = self.result("session.history", sessionID=sid)
        self.assertEqual(self.contains_once(reopened, "First"), 1)
        self.assertEqual(self.contains_once(reopened, "Second"), 1)
        self.assertEqual(self.contains_once(reopened, "Third"), 0)
        self.assertEqual(self.contains_once(reopened, "Fourth"), 0)
        reopened_event_count = len(fixture.instruction_updates([
            event for event in self.agent.events if fixture.event_session(event) == sid
        ]))
        self.prompt(sid, "After reopen")
        reopened_body = self.request_body(before)
        self.assertIn("INSTRUCTION_C", self.role_text(reopened_body, roles=("system", "developer")))
        self.assertNotIn("INSTRUCTION_B", self.role_text(reopened_body))
        reopened_updates = fixture.instruction_updates([
            event for event in self.agent.events if fixture.event_session(event) == sid
        ])
        self.assertEqual(len(reopened_updates), reopened_event_count)
        self.assertEqual(self.contains_once(after, "Second"), 1)
        self.capture("EP-REVERT-01-a", {"first": first, "second": second, "staged": staged, "cleared": cleared, "after": reopened, "request": body, "reopenedRequest": reopened_body})

    def test_ep_revert_01_unchanged_value_preserves_earlier_delta_and_unstaged_noop(self):
        self.start()
        sid = self.create()
        self.put(sid, "phase", "INSTRUCTION_A")
        first = self.prompt(sid, "First")
        self.put(sid, "phase", "INSTRUCTION_B")
        second = self.prompt(sid, "Second")
        third = self.prompt(sid, "Third")
        fourth = self.prompt(sid, "Fourth")
        third_message = next(item for item in third["messages"] if item.get("content") == "Third")
        third_id = third_message.get("id") or third_message.get("itemID")
        before = self.result("session.history", sessionID=sid)
        self.result("session.revert.clear", sessionID=sid)
        self.assertEqual(self.result("session.history", sessionID=sid), before)
        self.assertIsNone(self.result("session.revert.commit", sessionID=sid))
        self.assertEqual(self.result("session.history", sessionID=sid), before)
        self.result("session.revert.stage", sessionID=sid, messageID=third_id, files=False)
        self.assertIsNone(self.result("session.revert.commit", sessionID=sid))
        after = self.result("session.history", sessionID=sid)
        self.assertEqual(self.contains_once(after, "Second"), 1)
        self.assertEqual(self.contains_once(after, "Third"), 0)
        self.assertEqual(self.contains_once(after, "Fourth"), 0)
        self.assertEqual(self.entries(sid), [{"key": "phase", "value": "INSTRUCTION_B"}])
        before = len(self.provider.requests)
        self.prompt(sid, "Steady state after commit")
        steady_body = self.request_body(before)
        steady_text = self.role_text(steady_body)
        self.assertIn("INSTRUCTION_A", steady_text)
        self.assertEqual(steady_text.count("INSTRUCTION_B"), 1)
        self.assertLess(steady_text.index("INSTRUCTION_A"), steady_text.index("INSTRUCTION_B"))
        self.assertLess(steady_text.index("INSTRUCTION_B"), steady_text.index("Steady state after commit"))
        self.start(db_name=self.agent.database.name, directory=self.a, reuse=True)
        reopened = self.result("session.history", sessionID=sid)
        self.assertEqual(self.contains_once(reopened, "Second"), 1)
        self.assertEqual(self.contains_once(reopened, "Third"), 0)
        self.assertEqual(self.contains_once(reopened, "Fourth"), 0)
        self.assertEqual(self.entries(sid), [{"key": "phase", "value": "INSTRUCTION_B"}])
        request_index = len(self.provider.requests)
        self.prompt(sid, "Steady state after reopen")
        reopened_body = self.request_body(request_index)
        reopened_text = self.role_text(reopened_body)
        self.assertIn("INSTRUCTION_A", reopened_text)
        self.assertEqual(reopened_text.count("INSTRUCTION_B"), 1)
        self.assertLess(reopened_text.index("INSTRUCTION_A"), reopened_text.index("INSTRUCTION_B"))
        self.assertLess(reopened_text.index("INSTRUCTION_B"), reopened_text.index("Steady state after reopen"))
        self.capture("EP-REVERT-01-b", {"first": first, "second": second, "fourth": fourth, "before": before, "after": reopened, "request": steady_body, "reopenedRequest": reopened_body})

    def test_ep_fork_01_cutoff_copies_history_but_uses_current_baseline(self):
        self.start()
        sid = self.create()
        self.put(sid, "phase", "Initial")
        self.prompt(sid, "First")
        self.put(sid, "phase", "Changed")
        second = self.prompt(sid, "Second")
        self.prompt(sid, "Third")
        second_message = next(item for item in second["messages"] if item.get("content") == "Second")
        second_id = second_message.get("id") or second_message.get("itemID")
        self.put(sid, "phase", "Latest")
        parent_before = self.result("session.history", sessionID=sid)
        fork_id = self.result("session.fork", sessionID=sid, before=second_id)["id"]
        child = self.result("session.history", sessionID=fork_id)
        self.assertEqual(self.contains_once(child, "First"), 1)
        self.assertEqual(self.contains_once(child, "Second"), 0)
        self.assertEqual(self.contains_once(child, "Third"), 0)
        before = len(self.provider.requests)
        self.prompt(fork_id, "Fork continuation")
        body = self.request_body(before)
        text = "\n".join(self.public_text(body))
        self.assertIn("<context key=\"phase\">\nLatest\n</context>", text)
        system_text = self.role_text(body, roles=("system", "developer"))
        self.assertIn("Latest", system_text)
        self.assertIn("Changed", self.role_text(body))
        self.put(sid, "parent-only", "PARENT_ENTRY_ONLY")
        self.put(fork_id, "child-only", "CHILD_ENTRY_ONLY")
        self.assertIn({"key": "parent-only", "value": "PARENT_ENTRY_ONLY"}, self.entries(sid))
        self.assertNotIn("child-only", [item["key"] for item in self.entries(sid)])
        self.assertIn({"key": "child-only", "value": "CHILD_ENTRY_ONLY"}, self.entries(fork_id))
        self.start(db_name=self.agent.database.name, directory=self.a, reuse=True)
        self.assertEqual(self.result("session.history", sessionID=sid), parent_before)
        child_reopened = self.result("session.history", sessionID=fork_id)
        self.assertEqual(self.contains_once(child_reopened, "Fork continuation"), 1)
        self.assertIn({"key": "parent-only", "value": "PARENT_ENTRY_ONLY"}, self.entries(sid))
        self.assertNotIn("child-only", [item["key"] for item in self.entries(sid)])
        self.assertIn({"key": "child-only", "value": "CHILD_ENTRY_ONLY"}, self.entries(fork_id))
        before = len(self.provider.requests)
        self.prompt(sid, "Parent independent continuation")
        parent_request = self.request_body(before)
        parent_text = self.role_text(parent_request)
        self.assertIn("PARENT_ENTRY_ONLY", parent_text)
        self.assertNotIn("CHILD_ENTRY_ONLY", parent_text)
        before = len(self.provider.requests)
        self.prompt(fork_id, "Child independent continuation")
        child_request = self.request_body(before)
        child_text = self.role_text(child_request)
        self.assertIn("CHILD_ENTRY_ONLY", child_text)
        self.assertNotIn("PARENT_ENTRY_ONLY", child_text)
        self.capture("EP-FORK-01-cutoff", {"parent": parent_before, "child": child_reopened, "request": body, "parentRequest": parent_request, "childRequest": child_request})

    def test_ep_fork_01_no_cutoff_and_earliest_cutoff(self):
        self.start()
        sid = self.create()
        self.put(sid, "phase", "Initial")
        first = self.prompt(sid, "Earliest")
        self.put(sid, "phase", "Changed")
        self.prompt(sid, "Later")
        earliest = next(item for item in first["messages"] if item.get("content") == "Earliest")
        earliest_id = earliest.get("id") or earliest.get("itemID")
        full_fork = self.result("session.fork", sessionID=sid)["id"]
        earliest_fork = self.result("session.fork", sessionID=sid, before=earliest_id)["id"]
        self.assertEqual(self.contains_once(self.result("session.history", sessionID=full_fork), "Later"), 1)
        early_history = self.result("session.history", sessionID=earliest_fork)
        self.assertEqual(self.contains_once(early_history, "Earliest"), 0)
        self.assertEqual(self.contains_once(early_history, "Later"), 0)

    def test_ep_fork_01_full_fork_suffix_revert_preserves_instruction_fold(self):
        self.start()
        sid = self.create()
        self.put(sid, "phase", "INSTRUCTION_A")
        self.prompt(sid, "First")
        self.put(sid, "phase", "INSTRUCTION_B")
        self.prompt(sid, "Second")
        parent_history = self.prompt(sid, "Third")
        child_id = self.result("session.fork", sessionID=sid)["id"]
        child_history = self.result("session.history", sessionID=child_id)
        third = next(message for message in child_history["messages"] if message.get("content") == "Third")
        third_id = third.get("id") or third.get("itemID")
        self.result("session.revert.stage", sessionID=child_id, messageID=third_id, files=False)
        self.assertIsNone(self.result("session.revert.commit", sessionID=child_id))
        child_after = self.result("session.history", sessionID=child_id)
        self.assertEqual(self.contains_once(child_after, "First"), 1)
        self.assertEqual(self.contains_once(child_after, "Second"), 1)
        self.assertEqual(self.contains_once(child_after, "Third"), 0)
        self.assertEqual(self.result("session.history", sessionID=sid), parent_history)
        before = len(self.provider.requests)
        self.prompt(child_id, "Child after suffix revert")
        body = self.request_body(before)
        text = self.role_text(body)
        self.assertGreaterEqual(text.count("INSTRUCTION_B"), 2)
        self.assertLess(text.index("INSTRUCTION_B"), text.index("Child after suffix revert"))
        self.start(db_name=self.agent.database.name, directory=self.a, reuse=True)
        reopened = self.result("session.history", sessionID=child_id)
        self.assertEqual(self.contains_once(reopened, "Second"), 1)
        self.assertEqual(self.contains_once(reopened, "Third"), 0)
        before = len(self.provider.requests)
        self.prompt(child_id, "Child after suffix reopen")
        reopened_body = self.request_body(before)
        reopened_text = self.role_text(reopened_body)
        self.assertGreaterEqual(reopened_text.count("INSTRUCTION_B"), 2)
        self.assertLess(reopened_text.index("INSTRUCTION_B"), reopened_text.index("Child after suffix reopen"))

    def assert_error_unchanged(self, operation, expected, **fields):
        sid = self.create()
        self.put(sid, "guard", "preserved")
        before = self.result("session.history", sessionID=sid)
        entries = self.entries(sid)
        call_fields = {key: value(sid) if callable(value) else value for key, value in fields.items()}
        receipt = self.call(operation, **call_fields)
        self.assertFalse(receipt.get("ok"), receipt)
        self.assertEqual(receipt["error"]["code"], expected)
        self.assertEqual(self.result("session.history", sessionID=sid), before)
        self.assertEqual(self.entries(sid), entries)

    def test_ep_guard_01_unknown_session_and_message_are_not_found(self):
        self.start()
        sid = "unknown-" + uuid.uuid4().hex
        unknown_session = self.call("session.history", sessionID=sid)
        self.assertFalse(unknown_session["ok"])
        self.assertEqual(unknown_session["error"]["code"], "NOT_FOUND")
        existing = self.create()
        self.put(existing, "guard", "preserved")
        before = self.result("session.history", sessionID=existing)
        entries = self.entries(existing)
        missing_message = self.call(
            "session.revert.stage", sessionID=existing, messageID="missing-" + uuid.uuid4().hex, files=False
        )
        self.assertFalse(missing_message["ok"])
        self.assertEqual(missing_message["error"]["code"], "NOT_FOUND")
        self.assertEqual(self.result("session.history", sessionID=existing), before)
        self.assertEqual(self.entries(existing), entries)

    def test_ep_guard_01_empty_fork_and_invalid_arguments(self):
        self.start()
        sid = self.create()
        empty = self.call("session.fork", sessionID=sid)
        self.assertFalse(empty["ok"])
        self.assertEqual(empty["error"]["code"], "FORK_EMPTY")
        bad = self.call("session.revert.stage", sessionID=sid, messageID=17, files=False)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["error"]["code"], "INVALID_REQUEST")

    def test_ep_guard_01_missing_files_is_unsupported_and_non_mutating(self):
        self.start()
        sid = self.create()
        self.put(sid, "guard", "preserved")
        history = self.prompt(sid, "revert boundary")
        boundary = next(message for message in history["messages"] if message.get("content") == "revert boundary")
        message_id = boundary.get("id") or boundary.get("itemID")
        history = self.result("session.history", sessionID=sid)
        entries = self.entries(sid)
        reply = self.call("session.revert.stage", sessionID=sid, messageID=message_id)
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"]["code"], "UNSUPPORTED_FILES")
        self.assertEqual(self.result("session.history", sessionID=sid), history)
        self.assertEqual(self.entries(sid), entries)

    def test_ep_guard_01_true_files_is_unsupported_and_non_mutating(self):
        self.start()
        sid = self.create()
        self.put(sid, "guard", "preserved")
        history = self.prompt(sid, "revert boundary")
        boundary = next(message for message in history["messages"] if message.get("content") == "revert boundary")
        message_id = boundary.get("id") or boundary.get("itemID")
        before = self.result("session.history", sessionID=sid)
        entries = self.entries(sid)
        reply = self.call("session.revert.stage", sessionID=sid, messageID=message_id, files=True)
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"]["code"], "UNSUPPORTED_FILES")
        self.assertEqual(self.result("session.history", sessionID=sid), before)
        self.assertEqual(self.entries(sid), entries)

    def test_ep_guard_01_invalid_files_type_is_invalid_request_and_non_mutating(self):
        self.start()
        sid = self.create()
        self.put(sid, "guard", "preserved")
        history = self.prompt(sid, "revert boundary")
        boundary = next(message for message in history["messages"] if message.get("content") == "revert boundary")
        message_id = boundary.get("id") or boundary.get("itemID")
        before = self.result("session.history", sessionID=sid)
        entries = self.entries(sid)
        reply = self.call("session.revert.stage", sessionID=sid, messageID=message_id, files="false")
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")
        self.assertEqual(self.result("session.history", sessionID=sid), before)
        self.assertEqual(self.entries(sid), entries)

    def test_ep_guard_01_busy_revert_is_non_mutating(self):
        self.start()
        sid = self.create()
        self.put(sid, "guard", "preserved")
        history = self.result("session.history", sessionID=sid)
        entries = self.entries(sid)
        self.provider.mode = "crash"
        self.provider.release_gate.clear()
        prompt = self.agent.command("session.prompt", sessionID=sid, itemID="busy-" + uuid.uuid4().hex, text="busy request")
        self.assertTrue(prompt.get("ok"), prompt)
        self.provider.wait_request(1, timeout=10)
        self.assertFalse(self.provider.release_gate.is_set())
        active_history = self.result("session.history", sessionID=sid)
        try:
            reply = self.call("session.revert.commit", sessionID=sid)
            self.assertFalse(reply["ok"])
            self.assertEqual(reply["error"]["code"], "BUSY")
            self.assertEqual(self.result("session.history", sessionID=sid), active_history)
            self.assertEqual(self.entries(sid), entries)
        finally:
            self.provider.release_gate.set()
        self.result("session.awaitIdle", sessionID=sid)
        self.assertEqual(self.result("session.history", sessionID=sid)["location"], history["location"])
        self.assertEqual(self.entries(sid), entries)


if __name__ == "__main__":
    unittest.main()
