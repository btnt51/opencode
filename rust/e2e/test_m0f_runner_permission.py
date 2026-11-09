"""Public evidence assertions for the M0F03 runner permission clause."""

import hashlib
import json
import os
import re
import unittest
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "m0f-runner-permission" / "AGENTS.md"
FIXTURE_BYTES = b"M0F03 runner permission fixture.\n"
MARKER = "M0F03 runner permission fixture."


def _operation_index(operations):
    return {operation["id"]: operation for operation in operations}


def _text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, (list, dict)):
        values = value if isinstance(value, list) else value.values()
        return "\n".join(_text(item) for item in values)
    return ""


def _phase(report, phase_name):
    return next(
        operation
        for operation in report["operations"]
        if operation["case_id"] == "M0F03"
        and operation["kind"] == "lifecycle"
        and operation["request"].get("operation") == "runner-phase"
        and operation["request"].get("phase") == phase_name
    )


def assert_unsupported_aggregation_if_genuine_control(test, report, result, *, full):
    control_path = os.environ.get("OPENCODE_M0F_PERMISSION_CONTROL")
    test.assertTrue(control_path)
    external_control = json.loads(Path(control_path).read_text())
    test.assertIsInstance(external_control.get("supported"), bool)
    controls = [
        operation for operation in report["operations"]
        if operation["case_id"] == "M0F03"
        and operation["kind"] == "lifecycle"
        and operation["request"].get("operation") == "project-permission-control"
    ]
    test.assertEqual(len(controls), 1)
    test.assertIs(controls[0]["response"].get("supported"), external_control["supported"])
    if external_control["supported"]:
        return False

    control = controls[0]["response"]
    test.assertIn(control.get("unsupported_reason"), {"PLATFORM", "IDENTITY", "CHMOD_UNAVAILABLE", "DENIAL_INEFFECTIVE"})
    clause = next(item for item in report["clauses"] if item["id"] == "M0F03.runner-gap")
    test.assertEqual(clause["status"], "unproven")
    test.assertEqual(clause["reason"], "PROJECT_PERMISSION_DENIAL_UNSUPPORTED")
    test.assertIn(controls[0]["id"], clause["operation_ids"])
    expected_counts = (
        {"cases": {"total": 7, "pass": 6, "fail": 0, "unproven": 1}, "clauses": {"total": 30, "pass": 29, "fail": 0, "unproven": 1}}
        if full
        else {"cases": {"total": 1, "pass": 0, "fail": 0, "unproven": 1}, "clauses": {"total": 6, "pass": 5, "fail": 0, "unproven": 1}}
    )
    test.assertEqual(report["summary"], expected_counts)
    test.assertEqual(report["status"], "unproven")
    test.assertEqual(result.returncode, 3)
    test.assertEqual(report["errors"], [])
    test.assertEqual(report["coverage"][-1]["status"], "unproven")
    test.assertTrue(report["cleanup"]["scopes_closed"])
    test.assertTrue(report["cleanup"]["processes_stopped"])
    test.assertTrue(report["cleanup"]["resources_closed"])
    test.assertTrue(report["cleanup"]["state_removed"])
    test.assertTrue(all(item["status"] == "pass" for item in report["clauses"] if item["id"] != "M0F03.runner-gap"))
    return True


def assert_supported_runner_evidence(test, report, clause):
    """Check supported denial and recovery using only public report records."""
    operations = [item for item in report["operations"] if item["case_id"] == "M0F03"]
    by_id = _operation_index(operations)
    controls = [
        operation
        for operation in operations
        if operation["kind"] == "lifecycle"
        and operation["request"].get("operation") == "project-permission-control"
    ]
    restores = [
        operation
        for operation in operations
        if operation["kind"] == "lifecycle"
        and operation["request"].get("operation") == "project-permission-restore"
    ]
    reopens = [
        operation
        for operation in operations
        if operation["kind"] == "lifecycle"
        and operation["request"].get("operation") == "open"
    ]
    test.assertEqual(len(controls), 1)
    test.assertEqual(len(restores), 1)
    control = controls[0]["response"]
    expected_hash = hashlib.sha256(FIXTURE_BYTES).hexdigest()
    test.assertEqual(control["platform"], "linux")
    test.assertIsInstance(control["euid"], int)
    test.assertGreater(control["euid"], 0)
    test.assertTrue(control["path"].endswith("/project/AGENTS.md"))
    test.assertEqual(control["readable"]["sha256"], expected_hash)
    test.assertEqual(control["denied"]["mode"], 0)
    test.assertIn(control["denied"]["read_error"], {"EACCES", "EPERM"})
    test.assertIs(control["supported"], True)
    test.assertIsNone(control["unsupported_reason"])
    test.assertEqual(restores[0]["response"]["path"], control["path"])
    test.assertEqual(restores[0]["response"]["mode"], 420)
    test.assertEqual(restores[0]["response"]["sha256"], expected_hash)
    test.assertIs(restores[0]["response"]["restored"], True)
    initial_open = next(operation for operation in reopens if operation["request"].get("mode") == "sdk")

    phases = {name: _phase(report, name) for name in ("blocked", "recovered")}
    for phase_name, operation in phases.items():
        request = operation["request"]
        response = operation["response"]
        test.assertEqual(operation["lane"], "sdk-http")
        test.assertIs(response["settled"], True)
        test.assertIsNone(operation["error"])
        test.assertIsNone(operation["raw"]["request"])
        test.assertIsNone(operation["raw"]["response"])
        references = response["operation_ids"]
        test.assertEqual(
            set(references),
            {"prompt", "wait", "inbox", "messages", "context", "events", "context_hooks", "model_hooks", "http_hooks", "provider"},
        )
        for reference_ids in references.values():
            for reference_id in reference_ids if isinstance(reference_ids, list) else [reference_ids]:
                test.assertIn(reference_id, by_id)
                test.assertLess(by_id[reference_id]["ordinal"], operation["ordinal"])
        test.assertEqual(request["sessionID"], by_id[references["prompt"]]["request"]["input"]["sessionID"])
        test.assertEqual(request["messageID"], by_id[references["prompt"]]["request"]["input"]["id"])
        test.assertEqual(by_id[references["prompt"]]["request"]["method"], "session.prompt")
        test.assertEqual(by_id[references["wait"]]["request"]["method"], "session.wait")
        test.assertEqual(by_id[references["inbox"]]["request"]["method"], "session.inbox.list")
        test.assertEqual(by_id[references["messages"]]["request"]["method"], "message.list")
        test.assertEqual(by_id[references["context"]]["request"]["method"], "session.context")
        referenced_events = [by_id[event_id] for event_id in references["events"]]
        referenced_markers = [item for item in referenced_events if item["response"].get("type") == "log.synced"]
        referenced_durable = [item for item in referenced_events if "durable" in item["response"] and "id" in item["response"]]
        test.assertTrue(referenced_markers)
        for marker in referenced_markers:
            test.assertEqual(marker["response"].get("aggregateID"), request["sessionID"])
            test.assertNotIn("id", marker["response"])
            test.assertNotIn("durable", marker["response"])
            test.assertIsInstance(marker["response"].get("seq"), int)
        marker_seq = max(item["response"]["seq"] for item in referenced_markers)
        test.assertTrue(all(item["response"]["seq"] == marker_seq for item in referenced_markers))
        expected_events = [
            item["id"] for item in operations
            if item["kind"] == "event"
            and item["request"].get("method") == "session.log"
            and item["request"].get("sessionID") == request["sessionID"]
            and item["ordinal"] < operation["ordinal"]
            and (
                ("durable" in item["response"] and "id" in item["response"] and item["response"]["durable"]["seq"] <= marker_seq)
                or (item["response"].get("type") == "log.synced" and item["response"].get("aggregateID") == request["sessionID"] and item["response"].get("seq") == marker_seq)
            )
        ]
        test.assertEqual(references["events"], expected_events)
        terminal_type = "session.execution.failed" if phase_name == "blocked" else "session.execution.succeeded"
        test.assertTrue(any(item["response"].get("type") == terminal_type and item["response"].get("durable", {}).get("seq") == marker_seq for item in referenced_durable))
        test.assertTrue(all(item["response"]["durable"]["seq"] <= marker_seq for item in referenced_durable))
        prompt_ordinal = by_id[references["prompt"]]["ordinal"]
        wait_ordinal = by_id[references["wait"]]["ordinal"]
        expected_refs = {
            "context_hooks": [item["id"] for item in operations if item["kind"] == "hook" and item["request"].get("hook") == "context" and item["request"].get("sessionID") == request["sessionID"] and prompt_ordinal < item["ordinal"] < wait_ordinal],
            "model_hooks": [item["id"] for item in operations if item["kind"] == "hook" and item["request"].get("hook") == "model.request" and item["request"].get("sessionID") == request["sessionID"] and prompt_ordinal < item["ordinal"] < wait_ordinal],
            "http_hooks": [item["id"] for item in operations if item["kind"] == "hook" and item["request"].get("hook") == "http.request" and item["request"].get("sessionID") == request["sessionID"] and prompt_ordinal < item["ordinal"] < wait_ordinal],
            "provider": [item["id"] for item in operations if item["kind"] == "provider" and item["request"].get("headers", {}).get("x-opencode-session") == request["sessionID"] and prompt_ordinal < item["ordinal"] < wait_ordinal],
        }
        for name, expected_ids in expected_refs.items():
            test.assertEqual(references[name], expected_ids)
        if phase_name == "blocked":
            test.assertEqual(references["context_hooks"], [])
            test.assertEqual(references["model_hooks"], [])
            test.assertEqual(references["http_hooks"], [])
            test.assertEqual(references["provider"], [])
        else:
            for name in ("context_hooks", "model_hooks", "http_hooks", "provider"):
                test.assertTrue(references[name])

    blocked = phases["blocked"]["response"]["operation_ids"]
    recovered = phases["recovered"]["response"]["operation_ids"]
    blocked_prompt = by_id[blocked["prompt"]]
    blocked_wait = by_id[blocked["wait"]]
    test.assertIsNotNone(blocked_prompt["response"])
    test.assertIsNone(blocked_wait["response"])
    test.assertIsNone(blocked_prompt["error"])
    test.assertIsNone(blocked_wait["error"])
    blocked_inbox = by_id[blocked["inbox"]]["response"]
    test.assertEqual(len(blocked_inbox), 1)
    test.assertTrue(any(item.get("id") == phases["blocked"]["request"]["messageID"] for item in blocked_inbox))
    blocked_messages = by_id[blocked["messages"]]["response"]
    test.assertEqual(blocked_messages["data"], [])
    test.assertEqual(blocked_messages["cursor"], {"previous": None, "next": None})
    test.assertFalse(any(item.get("type") == "user" and item.get("id") == phases["blocked"]["request"]["messageID"] for item in by_id[blocked["context"]]["response"]))
    blocked_events = [by_id[event_id]["response"] for event_id in blocked["events"]]
    durable_events = [event for event in blocked_events if "durable" in event and "id" in event]
    test.assertEqual(
        [event["durable"]["seq"] for event in durable_events],
        sorted(event["durable"]["seq"] for event in durable_events),
    )
    unique_events = {event["id"]: event for event in durable_events}
    ordered_events = sorted(unique_events.values(), key=lambda event: event["durable"]["seq"])
    markers = [event for event in blocked_events if event.get("type") == "log.synced"]
    test.assertTrue(markers)
    test.assertTrue(all("id" not in event and "durable" not in event and "seq" in event for event in markers))
    test.assertTrue(any(event["type"] == "session.execution.failed" for event in ordered_events))
    failures = [event for event in ordered_events if event["type"] == "session.execution.failed"]
    test.assertTrue(
        any(
            event["data"].get("sessionID") == phases["blocked"]["request"]["sessionID"]
            and
            event["data"].get("error")
            == {"type": "unknown", "message": "Instruction initialization blocked by unavailable sources: core/instructions"}
            for event in failures
        )
    )
    test.assertTrue(all(event["type"] != "session.inbox.delivered" for event in ordered_events))
    test.assertTrue(all(event["type"] != "session.instructions.updated" for event in ordered_events))
    original_id = phases["blocked"]["request"]["messageID"]
    blocked_enqueued = [event for event in ordered_events if event["type"] == "session.inbox.enqueued"]
    test.assertEqual(len(blocked_enqueued), 1)
    test.assertEqual(blocked_enqueued[0]["data"].get("sessionID"), phases["blocked"]["request"]["sessionID"])
    test.assertEqual(blocked_enqueued[0]["data"].get("inboxID"), original_id)

    recovery_prompt = by_id[recovered["prompt"]]
    test.assertEqual(recovery_prompt["request"]["input"]["sessionID"], blocked_prompt["request"]["input"]["sessionID"])
    test.assertEqual(recovery_prompt["request"]["input"]["id"], blocked_prompt["request"]["input"]["id"])
    test.assertEqual(recovery_prompt["request"]["input"]["text"], blocked_prompt["request"]["input"]["text"])
    test.assertIs(recovery_prompt["request"]["input"]["resume"], True)
    test.assertIsNone(by_id[recovered["wait"]]["error"])
    test.assertEqual(by_id[recovered["inbox"]]["response"], [])
    visible_users = by_id[recovered["messages"]]["response"]["data"]
    test.assertEqual(len(visible_users), 1)
    test.assertEqual(visible_users[0]["id"], recovery_prompt["request"]["input"]["id"])
    test.assertEqual(visible_users[0]["text"], recovery_prompt["request"]["input"]["text"])
    test.assertEqual(visible_users[0]["type"], "user")
    test.assertIsInstance(visible_users[0]["time"]["created"], int)
    recovered_events = [by_id[event_id]["response"] for event_id in recovered["events"]]
    recovered_durable = [event for event in recovered_events if "durable" in event and "id" in event]
    test.assertEqual(
        [event["durable"]["seq"] for event in recovered_durable],
        sorted(event["durable"]["seq"] for event in recovered_durable),
    )
    recovered_unique = {event["id"]: event for event in recovered_durable}
    recovered_order = sorted(recovered_unique.values(), key=lambda event: event["durable"]["seq"])
    recovered_markers = [event for event in recovered_events if event.get("type") == "log.synced"]
    test.assertTrue(recovered_markers)
    test.assertTrue(all("id" not in event and "durable" not in event and "seq" in event for event in recovered_markers))
    enqueued = [event for event in recovered_order if event["type"] == "session.inbox.enqueued" and event["data"].get("inboxID") == original_id]
    delivered = [event for event in recovered_order if event["type"] == "session.inbox.delivered" and event["data"].get("inboxID") == original_id]
    test.assertEqual(len(enqueued), 1)
    test.assertEqual(len(delivered), 1)
    test.assertEqual(enqueued[0]["data"].get("sessionID"), phases["recovered"]["request"]["sessionID"])
    test.assertEqual(delivered[0]["data"].get("sessionID"), phases["recovered"]["request"]["sessionID"])
    test.assertTrue(any(event["type"] == "session.execution.succeeded" for event in recovered_order))
    initial_updates = [
        event for event in recovered_order
        if event["type"] == "session.instructions.updated"
        and event["data"].get("text") is None
        and "core/instructions" in event["data"].get("delta", {})
    ]
    test.assertTrue(initial_updates)
    test.assertRegex(initial_updates[0]["data"]["delta"]["core/instructions"], re.compile(r"^[0-9a-f]{64}$"))

    restored_reopens = [
        item for item in reopens
        if restores[0]["ordinal"] < item["ordinal"] < recovery_prompt["ordinal"]
        and item["request"].get("mode") == "sdk"
    ]
    test.assertEqual(len(restored_reopens), 1)
    test.assertEqual(restored_reopens[0]["request"]["options"], initial_open["request"]["options"])
    test.assertLess(restores[0]["ordinal"], restored_reopens[0]["ordinal"])
    test.assertLess(restored_reopens[0]["ordinal"], recovery_prompt["ordinal"])
    test.assertIn(restored_reopens[0]["id"], clause["operation_ids"])
    sdk_closes = [item for item in operations if item["kind"] == "lifecycle" and item["request"].get("operation") == "close" and restores[0]["ordinal"] < item["ordinal"] < restored_reopens[0]["ordinal"]]
    test.assertEqual(len(sdk_closes), 1)
    test.assertIs(sdk_closes[0]["response"].get("scopes_closed"), True)

    context_hooks = [by_id[operation_id] for operation_id in recovered["context_hooks"]]
    test.assertEqual(len(context_hooks), 1)
    primary_model_hooks = [by_id[operation_id] for operation_id in recovered["model_hooks"] if by_id[operation_id]["request"].get("kind") == "primary"]
    title_hooks = [by_id[operation_id] for operation_id in recovered["model_hooks"] if by_id[operation_id]["request"].get("kind") == "title"]
    test.assertEqual(len(primary_model_hooks), 1)
    test.assertEqual(len(title_hooks), 1)
    primary_context = context_hooks[0]
    primary_model = primary_model_hooks[0]
    test.assertEqual(primary_context["request"].get("sessionID"), primary_model["request"].get("sessionID"))
    test.assertEqual(primary_context["request"].get("agent"), primary_model["request"].get("agent"))
    test.assertEqual(primary_context["request"].get("model"), primary_model["request"].get("model"))
    test.assertLess(primary_context["ordinal"], primary_model["ordinal"])
    test.assertIn(MARKER, _text(primary_context["response"].get("system")))
    provider = [by_id[operation_id] for operation_id in recovered["provider"]]
    primary = [
        operation for operation in provider
        if operation["request"].get("url", "").endswith("/v1/responses")
        and MARKER in _text(operation["request"].get("body", {}).get("instructions"))
    ]
    test.assertEqual(len(primary), 1)
    http_hooks = [by_id[operation_id] for operation_id in recovered["http_hooks"]]
    title_http_hooks = [operation for operation in http_hooks if operation["request"].get("kind") == "title"]
    test.assertEqual(len(title_http_hooks), 1)
    primary_http_hooks = [operation for operation in http_hooks if operation["request"].get("kind") == "primary"]
    test.assertEqual(len(primary_http_hooks), 1)
    test.assertEqual(len(provider), 2)
    for hook, model_hook in ((primary_http_hooks[0], primary_model), (title_http_hooks[0], title_hooks[0])):
        test.assertEqual(hook["request"].get("sessionID"), model_hook["request"].get("sessionID"))
        test.assertEqual(hook["request"].get("agent"), model_hook["request"].get("agent"))
        test.assertEqual(hook["request"].get("model"), model_hook["request"].get("model"))
        candidates = [operation for operation in provider if operation["ordinal"] > hook["ordinal"]]
        candidates = [operation for operation in candidates if _wire_matches_hook(hook, operation, phases["recovered"]["request"]["sessionID"], model_hook["request"]["model"], model_hook["request"].get("kind"))]
        test.assertEqual(len(candidates), 1)
        test.assertLess(model_hook["ordinal"], hook["ordinal"])
    primary_http = primary_http_hooks[0]
    primary_wire = next(operation for operation in provider if _wire_matches_hook(primary_http, operation, phases["recovered"]["request"]["sessionID"], primary_model["request"]["model"], "primary"))
    test.assertIn(MARKER, _text(primary_wire["request"].get("body", {}).get("instructions")))

    test.assertTrue(set(clause["operation_ids"]).issubset(by_id))
    referenced = set()
    for phase in phases.values():
        referenced.add(phase["id"])
        for value in phase["response"]["operation_ids"].values():
            referenced.update(value if isinstance(value, list) else [value])
    for required in [controls[0]["id"], restores[0]["id"], restored_reopens[0]["id"], *[item["id"] for item in phases.values()], *referenced]:
        test.assertIn(required, clause["operation_ids"])


def _wire_matches_hook(hook, wire, session_id, model, expected_kind):
    captured = hook["response"].get("request") or {}
    actual = wire["request"]
    if hook["request"].get("sessionID") != session_id:
        return False
    if hook["request"].get("model") != model:
        return False
    if hook["request"].get("kind") != expected_kind:
        return False
    if captured.get("method") != actual.get("method") or captured.get("url") != actual.get("url"):
        return False
    if captured.get("body") != actual.get("body"):
        return False
    shared_headers = {key: value for key, value in captured.get("headers", {}).items() if key in actual.get("headers", {})}
    if not shared_headers or not all(actual["headers"][key] == value for key, value in shared_headers.items()):
        return False
    return actual.get("body", {}).get("model") == model.get("id") and actual.get("headers", {}).get("x-opencode-session") == session_id


class RunnerPermissionFixture(unittest.TestCase):
    def test_fixture_bytes_match_public_contract(self):
        self.assertEqual(FIXTURE.read_bytes(), FIXTURE_BYTES)
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(), hashlib.sha256(FIXTURE_BYTES).hexdigest())


if __name__ == "__main__":
    unittest.main()
