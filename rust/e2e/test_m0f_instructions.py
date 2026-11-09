"""Public CLI contract checks for the M0F instructions corpus.

Runtime execution is owned by the coordinator; authoring validation is syntax-only.
"""

import json
import os
import hashlib
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path
from test_m0f_runner_permission import assert_supported_runner_evidence, assert_unsupported_aggregation_if_genuine_control


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "tools" / "run-instructions-corpus.ts"
BASELINE = os.environ.get("OPENCODE_M0F_BASELINE", "/home/btnt51/ai/opencode/rust/target/v2-baseline")
BUN = os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun")
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
BUN_SHA256 = "616f267a34278ff5ac282df37ffdfba1d7141f4f6926bca99af2cd6ef3ad32b1"
FAILURE_MANIFEST = os.environ.get(
    "OPENCODE_M0F_FAILURE_FIXTURES",
    "/home/btnt51/ai/opencode/rust/target/qualification/m0f-failure-fixtures-r1/manifest.json",
)

CATALOGUE = {
    "M0F01": ["crud", "order", "isolation", "reopen", "key", "bytes"],
    "M0F02": ["initial", "changed", "removed", "unchanged", "reopen", "request-order"],
    "M0F03": ["initial-blocked", "retain", "removed", "hash-order", "recovery", "runner-gap"],
    "M0F04": ["trigger", "endpoint", "epoch-success", "epoch-failure", "hook-summary"],
    "M0F05": ["latest-cutoff", "isolation"],
    "M0F06": ["epoch", "destination", "reopen"],
    "M0F07": ["stage-clear", "commit-reset"],
}


def invoke(*args, timeout=75):
    return run_owned(
        [BUN, "--no-env-file", str(CLI), *args],
        cwd=ROOT.parent,
        env=cli_env(),
        timeout=timeout,
    )


def cli_env():
    names = (
        "OPENCODE_M0F_BASELINE",
        "OPENCODE_BUN",
        "OPENCODE_M0F_FAILURE_FIXTURES",
        "OPENCODE_M0F_PERMISSION_CONTROL",
        "OPENCODE_M0F_DIRTY_BASELINE",
        "OPENCODE_M0F_EXTRA_BASELINE",
        "OPENCODE_M0F_ESCAPE_BASELINE",
    )
    return {"PATH": os.environ.get("PATH", ""), **{name: os.environ[name] for name in names if name in os.environ}}


def run_owned(command, *, cwd, env, timeout):
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            stdout, stderr = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                stdout, stderr = process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                if process.stdout:
                    process.stdout.close()
                if process.stderr:
                    process.stderr.close()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired as error:
                    raise TimeoutError(
                        f"Owned command exceeded its {timeout}s workload deadline; outer process stop is unverified"
                    ) from error
                raise TimeoutError(
                    f"Owned command exceeded its {timeout}s workload deadline; outer process was stopped, descendant stop is unverified"
                )
        raise TimeoutError(
            f"Owned command exceeded its {timeout}s workload deadline; termination was requested, descendant stop is unverified"
        )
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def child_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def fixture_spec(name):
    if not FAILURE_MANIFEST:
        raise unittest.SkipTest("Coordinator failure-fixture manifest is unavailable")
    manifest = json.loads(Path(FAILURE_MANIFEST).read_text())
    if manifest.get("schema_version") != 1:
        raise AssertionError("Unsupported opaque failure-fixture manifest schema")
    fixture = manifest["fixtures"][name]
    actual = hashlib.sha256(Path(fixture["path"]).read_bytes()).hexdigest()
    if actual != fixture["sha256"]:
        raise AssertionError("Opaque failure-fixture artifact identity mismatch")
    if hashlib.sha256(Path(manifest["bun"]["path"]).read_bytes()).hexdigest() != manifest["bun"]["sha256"]:
        raise AssertionError("Fixture Bun artifact identity mismatch")
    ledger = Path(fixture["pid_ledger"])
    rows = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()] if ledger.exists() else []
    pids = {row["pid"] for row in rows if row.get("role") in {"wrapper", "child"}}
    if any(child_alive(pid) for pid in pids):
        raise AssertionError("Refusing to reset fixture with a live recorded process")
    Path(fixture["reset_marker"]).unlink(missing_ok=True)
    ledger.write_text("")
    return manifest, fixture, ledger


def check_report_shape(test, report):
    test.assertEqual(
        set(report),
        {"schema_version", "task", "baseline_commit", "status", "selected_cases", "provenance", "operations", "clauses", "mappings", "coverage", "summary", "cleanup", "errors"},
    )
    test.assertEqual(report["schema_version"], 1)
    test.assertEqual(report["task"], "instructions-corpus")
    test.assertEqual(report["baseline_commit"], PIN)
    test.assertIn(report["status"], {"pass", "fail", "unproven"})
    ids = [operation["id"] for operation in report["operations"]]
    test.assertEqual(len(ids), len(set(ids)))
    ordinals = [operation["ordinal"] for operation in report["operations"]]
    test.assertEqual(ordinals, sorted(ordinals))
    test.assertEqual(len(ordinals), len(set(ordinals)))
    for operation in report["operations"]:
        test.assertEqual(set(operation["raw"]), {"request", "response"})
        test.assertIn(operation["lane"], {"library", "sdk-http", "native-provider"})
        test.assertIn(operation["kind"], {"library", "sdk", "http", "event", "provider", "lifecycle", "hook"})
        test.assertTrue(operation["raw"]["request"] is None or isinstance(operation["raw"]["request"], str))
        test.assertTrue(operation["raw"]["response"] is None or isinstance(operation["raw"]["response"], str))
    for clause in report["clauses"]:
        test.assertTrue(set(clause["operation_ids"]).issubset(set(ids)))
        if clause["status"] == "pass":
            test.assertTrue(clause["operation_ids"] or clause["id"] == "M0F03.runner-gap")
    for error in report["errors"]:
        test.assertIsInstance(error["code"], str)
        test.assertIsInstance(error["message"], str)
    for section in ("cases", "clauses"):
        rows = report["summary"][section]
        test.assertEqual(rows["total"], rows["pass"] + rows["fail"] + rows["unproven"])
    clause_statuses = [clause["status"] for clause in report["clauses"]]
    test.assertEqual(report["summary"]["clauses"]["pass"], clause_statuses.count("pass"))
    test.assertEqual(report["summary"]["clauses"]["fail"], clause_statuses.count("fail"))
    test.assertEqual(report["summary"]["clauses"]["unproven"], clause_statuses.count("unproven"))
    case_statuses = []
    for case_id in report["selected_cases"]:
        case_clauses = [clause["status"] for clause in report["clauses"] if clause["requirement"] == case_id]
        case_statuses.append("fail" if "fail" in case_clauses else "unproven" if "unproven" in case_clauses else "pass")
    test.assertEqual(report["summary"]["cases"]["pass"], case_statuses.count("pass"))
    test.assertEqual(report["summary"]["cases"]["fail"], case_statuses.count("fail"))
    test.assertEqual(report["summary"]["cases"]["unproven"], case_statuses.count("unproven"))
    expected_status = "fail" if "fail" in clause_statuses or report["errors"] else "unproven" if "unproven" in clause_statuses else "pass"
    test.assertEqual(report["status"], expected_status)


def case_operations(report, case_id):
    return [operation for operation in report["operations"] if operation["case_id"] == case_id]


def event_rows(operations, event_type):
    events = {}
    for operation in operations:
        event = operation["response"]
        if operation["kind"] == "event" and event.get("type") == event_type:
            events[event.get("id", f"{event_type}:{event.get('durable', {}).get('seq')}")] = event
    return sorted(events.values(), key=lambda event: event.get("durable", {}).get("seq", 0))


def entry_requests(operations):
    return [
        operation
        for operation in operations
        if operation["kind"] == "http"
        and "/api/experimental/session/" in operation["request"].get("url", "")
        and "/instructions/entries" in operation["request"].get("url", "")
    ]


def entry_session_id(operation):
    return operation["request"]["url"].split("/instructions/entries", 1)[0].rsplit("/", 1)[-1]


def instruction_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(instruction_text(item) for item in value)
    if isinstance(value, dict):
        return "\n".join(instruction_text(item) for item in value.values())
    return ""


def contains_user_text(value, phrase):
    if isinstance(value, dict):
        if value.get("role") == "user" and phrase in json.dumps(value, ensure_ascii=False):
            return True
        return any(contains_user_text(item, phrase) for item in value.values())
    if isinstance(value, list):
        return any(contains_user_text(item, phrase) for item in value)
    return False


def latest_user_text(body):
    texts = []
    for item in body.get("input", []):
        if not isinstance(item, dict) or item.get("role") != "user":
            continue
        content = item.get("content")
        if isinstance(content, str):
            texts.append(content)
            continue
        if isinstance(content, list):
            texts.append("".join(part.get("text", "") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)))
    return texts[-1] if texts else None


def matches_http_hook(operations, provider_operation, session_id, kind):
    request = provider_operation["request"]
    return any(
        operation["kind"] == "hook"
        and operation["request"].get("hook") == "http.request"
        and operation["request"].get("sessionID") == session_id
        and operation["request"].get("kind") == kind
        and (captured := operation["response"].get("request")) is not None
        and captured.get("method") == request.get("method")
        and captured.get("url") == request.get("url")
        and captured.get("body") == request.get("body")
        for operation in operations
    )


def primary_wire_for_prompt(operations, session_id, text):
    prompt = next(
        operation for operation in operations
        if operation["kind"] == "sdk"
        and operation["request"].get("method") == "session.prompt"
        and operation["request"].get("input", {}).get("sessionID") == session_id
        and operation["request"]["input"].get("text") == text
    )
    next_transition = min(
        (operation["ordinal"] for operation in operations
         if operation["kind"] == "sdk"
         and operation["request"].get("method") in {"session.prompt", "session.compact"}
         and operation["request"].get("input", {}).get("sessionID") == session_id
         and operation["ordinal"] > prompt["ordinal"]),
        default=float("inf"),
    )
    wait = next(
        operation for operation in operations
        if operation["kind"] == "sdk"
        and operation["request"].get("method") == "session.wait"
        and operation["request"].get("input", {}).get("sessionID") == session_id
        and prompt["ordinal"] < operation["ordinal"] < next_transition
    )
    wires = [
        operation for operation in operations
        if operation["kind"] == "provider"
        and prompt["ordinal"] < operation["ordinal"] < wait["ordinal"] < next_transition
        and operation["request"].get("headers", {}).get("x-opencode-session") == session_id
        and operation["request"].get("url", "").endswith("/v1/responses")
        and operation["response"].get("status") == 200
        and not any(isinstance(item, dict) and item.get("type") == "compaction_trigger" for item in operation["request"].get("body", {}).get("input", []))
        and latest_user_text(operation["request"].get("body", {})) == text
    ]
    return prompt, wait, wires


def sse_data(text):
    records = []
    for frame in text.split("\n\n"):
        for line in frame.splitlines():
            if line.startswith("data: "):
                records.append(json.loads(line[6:]))
    return records


def assert_lifecycle_evidence(test, report):
    operations = {case_id: case_operations(report, case_id) for case_id in CATALOGUE}

    # Public entry behavior: sorting, isolation, durable reopen, validation, and UTF-8 byte limits.
    entries = entry_requests(operations["M0F01"])
    creates = [op for op in operations["M0F01"] if op["kind"] == "http" and op["request"].get("method") == "POST" and op["request"].get("url", "").endswith("/api/session")]
    test.assertGreaterEqual(len(creates), 2)
    session_ids = [op["response"]["body"]["data"]["id"] for op in creates]
    lists = [op for op in entries if op["request"]["method"] == "GET" and op["request"]["url"].endswith("/instructions/entries") and op["response"].get("status") == 200 and entry_session_id(op) in session_ids]
    decoded_lists = [(op, op["response"]["body"]["data"]) for op in lists]
    test.assertTrue(any([item["key"] for item in rows] == ["a", "test", "z"] for _, rows in decoded_lists))
    test.assertTrue(any(op["response"]["body"]["data"] == [] and entry_session_id(op) == session_ids[1] for op, _ in decoded_lists))
    primary_writes = [op for op in entries if op["request"]["method"] == "PUT" and entry_session_id(op) == session_ids[0] and op["request"]["url"].endswith("/test")]
    for write in primary_writes:
        rereads = [op for op in lists if entry_session_id(op) == session_ids[0] and op["ordinal"] > write["ordinal"]]
        test.assertTrue(rereads)
        persisted = next((item for item in rereads[0]["response"]["body"]["data"] if item["key"] == "test"), None)
        test.assertIsNotNone(persisted)
        test.assertEqual(persisted["value"], write["request"]["body"]["value"])
    reinsert = next(op for op in entries if op["request"]["method"] == "PUT" and op["request"].get("body", {}).get("value") == "reinserted")
    reinsert_reads = [op for op in lists if entry_session_id(op) == session_ids[0] and op["ordinal"] > reinsert["ordinal"]]
    test.assertTrue(any(any(item["key"] == "test" and item["value"] == "reinserted" for item in op["response"]["body"]["data"]) for op in reinsert_reads))
    invalid = [op for op in entries if op["request"]["method"] == "PUT" and op["request"]["url"].endswith("/Bad_key") and op["response"].get("status") == 400]
    missing = [op for op in entries if op["request"]["method"] == "GET" and "ses_m0funknown" in op["request"]["url"] and op["response"].get("status") == 404]
    test.assertTrue(any(op["response"]["status"] == 400 for op in invalid))
    test.assertTrue(any(op["response"]["status"] == 404 for op in missing))
    close_ordinals = [op["ordinal"] for op in operations["M0F01"] if op["kind"] == "lifecycle" and op["request"].get("operation") == "close"]
    reopened = [op for op in operations["M0F01"] if op["kind"] == "lifecycle" and op["request"].get("operation") == "open" and op["ordinal"] > min(close_ordinals, default=float("inf"))]
    test.assertTrue(reopened)
    for open_operation in reopened:
        after_open = [op for op in operations["M0F01"] if op["ordinal"] > open_operation["ordinal"] and ((op["kind"] == "sdk" and op["request"].get("method") == "session.instructions.entry.list" and op["request"]["input"].get("sessionID") == session_ids[0]) or (op["kind"] == "http" and op["request"].get("method") == "GET" and entry_session_id(op) == session_ids[0] and op["response"].get("status") == 200))]
        test.assertTrue(any((op["response"] if op["kind"] == "sdk" else op["response"]["body"]["data"]) for op in after_open))
    byte_puts = [op for op in entries if op["request"]["method"] == "PUT" and op["request"]["url"].endswith("/bytes") and entry_session_id(op) == session_ids[0]]
    accepted = [op for op in byte_puts if len(json.dumps(op["request"]["body"]["value"], separators=(",", ":")).encode("utf-8")) == 262144]
    overflow = [op for op in byte_puts if len(json.dumps(op["request"]["body"]["value"], separators=(",", ":")).encode("utf-8")) == 262145]
    test.assertTrue(any(op["response"]["status"] == 204 for op in accepted))
    test.assertTrue(any(op["response"]["status"] == 413 for op in overflow))
    test.assertTrue(any(op["response"]["body"]["actualBytes"] == 262145 and op["response"]["body"]["maxBytes"] == 262144 for op in overflow))
    for op in overflow:
        following = [item for item in lists if item["ordinal"] > op["ordinal"] and entry_session_id(item) == session_ids[0]]
        test.assertTrue(following)
        test.assertTrue(any(any(entry["key"] == "bytes" and entry["value"] == accepted[0]["request"]["body"]["value"] for entry in item["response"]["body"]["data"]) for item in following))

    # Initial baseline, chronological B update, exact removal, and captured wire lowering.
    m02 = operations["M0F02"]
    updates = event_rows(m02, "session.instructions.updated")
    updates_by_id = {event["id"]: event for event in updates}
    unique_updates = list(updates_by_id.values())
    initial = [event for event in unique_updates if event["data"].get("delta", {}).get("api/test") and event["data"].get("text") is None]
    changed_text = 'The context under "test" changed and supersedes the previous value:\n<context key="test">\nB\n</context>'
    changed = [event for event in unique_updates if event["data"].get("text") == changed_text and event["data"].get("delta", {}).get("api/test")]
    removed_text = 'The context under "test" no longer applies. Disregard it.'
    removed = [event for event in unique_updates if event["data"].get("text") == removed_text and event["data"].get("delta", {}).get("api/test") == "removed"]
    test.assertTrue(initial)
    test.assertTrue(changed)
    test.assertTrue(removed)
    test.assertNotEqual(initial[0]["data"]["delta"]["api/test"], changed[0]["data"]["delta"]["api/test"])
    put_values = [
        op["request"].get("input", {}).get("value") if op["kind"] == "sdk" else op["request"].get("body", {}).get("value")
        for op in m02
        if (op["kind"] == "sdk" and op["request"].get("method") == "session.instructions.entry.put" and op["request"].get("input", {}).get("key") == "test")
        or (op["kind"] == "http" and op["request"].get("method") == "PUT" and op["request"].get("url", "").endswith("/test"))
    ]
    test.assertIn("A", put_values)
    test.assertIn("B", put_values)
    sdk_prompts = [op for op in m02 if op["kind"] == "sdk" and op["request"].get("method") == "session.prompt"]
    unchanged = next(op for op in sdk_prompts if op["request"]["input"].get("text") == "unchanged boundary")
    next_prompt = min((op["ordinal"] for op in sdk_prompts if op["ordinal"] > unchanged["ordinal"]), default=float("inf"))
    unchanged_updates = [
        event for event in updates
        if unchanged["ordinal"] < next((op["ordinal"] for op in m02 if op["kind"] == "event" and op["response"].get("id") == event.get("id")), float("inf")) < next_prompt
        and event["data"].get("delta", {}).get("api/test")
    ]
    test.assertFalse(unchanged_updates)
    context_hooks = [op for op in m02 if op["kind"] == "hook" and op["request"].get("hook") == "context"]
    test.assertTrue(any("<context key=\"test\">\nA\n</context>" in instruction_text(op["response"]) for op in context_hooks))
    opens_m02 = [op for op in m02 if op["kind"] == "lifecycle" and op["request"].get("operation") == "open"]
    test.assertTrue(opens_m02)
    test.assertTrue(all(op["request"]["options"]["config"]["project"] is True for op in opens_m02))
    test.assertTrue(any("Instructions from: " in instruction_text(op["response"]) and "/AGENTS.md" in instruction_text(op["response"]) for op in context_hooks))
    wires = [op["request"].get("body", {}) for op in m02 if op["kind"] == "provider" and op["request"].get("url", "").endswith("/v1/responses")]
    test.assertTrue(any(changed_text in instruction_text(body) for body in wires))
    test.assertTrue(any(
        changed_text in instruction_text(body)
        and next((index for index, item in enumerate(body.get("input", [])) if item.get("role") == "developer" and changed_text in instruction_text(item)), float("inf"))
        < next((index for index, item in enumerate(body.get("input", [])) if item.get("role") == "user" and "second boundary" in instruction_text(item)), float("inf"))
        for body in wires
    ))
    test.assertTrue(all(event["data"].get("text") == changed_text for event in changed))
    test.assertTrue(all(event["data"].get("text") == removed_text for event in removed))

    # Native compaction uses actual recognized provider operations and an installed checkpoint.
    m04 = operations["M0F04"]
    provider = [op for op in m04 if op["kind"] == "provider"]
    trigger = [op for op in provider if any(item.get("type") == "compaction_trigger" for item in op["request"].get("body", {}).get("input", []) if isinstance(item, dict))]
    endpoint = [op for op in provider if op["request"].get("url", "").endswith("/v1/responses/compact")]
    checkpoints = [item for op in provider for item in op["request"].get("body", {}).get("input", []) if isinstance(item, dict) and item.get("type") == "compaction"]
    test.assertTrue(trigger)
    test.assertTrue(endpoint)
    test.assertTrue(any(
        any(item.get("type") == "compaction" and item.get("id") == "cmp_fixture" for item in record.get("response", {}).get("output", []))
        for op in trigger if op["response"].get("status") == 200
        for record in sse_data(op["response"].get("body", ""))
    ))
    test.assertTrue(any(item.get("id") == "cmp_fixture" and item.get("encrypted_content") == "opaque-fixture" for item in checkpoints))
    endpoint_success = [op for op in endpoint if op["response"].get("status") == 200]
    test.assertTrue(endpoint_success)
    endpoint_body = endpoint_success[0]["response"].get("body", {})
    test.assertEqual(endpoint_body.get("object"), "response.compaction")
    test.assertTrue(any(item.get("type") == "compaction" and item.get("id") == "cmp_fixture" for item in endpoint_body.get("output", [])))
    endpoint_checkpoint_followup = [
        op for op in provider
        if op["ordinal"] > endpoint_success[0]["ordinal"]
        and op["request"].get("url", "").endswith("/v1/responses")
        and any(item.get("type") == "compaction" and item.get("id") == "cmp_fixture" for item in op["request"].get("body", {}).get("input", []) if isinstance(item, dict))
    ]
    test.assertTrue(endpoint_checkpoint_followup)
    successful_compactions = [event for event in event_rows(m04, "session.compaction.ended") if event["data"].get("providerContext")]
    test.assertTrue(successful_compactions)
    for event in successful_compactions:
        session_id = event["data"]["sessionID"]
        started = [item for item in event_rows(m04, "session.compaction.started") if item["data"].get("sessionID") == session_id and item["data"].get("reason") == event["data"].get("reason") and item["durable"]["seq"] < event["durable"]["seq"]]
        test.assertTrue(started)
        provider_context = event["data"]["providerContext"]
        test.assertTrue(any(part.get("type") == "compaction" and part.get("id") == "cmp_fixture" and part.get("encrypted") == "opaque-fixture" for message in provider_context.get("messages", []) for part in message.get("content", [])))
        test.assertTrue(any(op["request"].get("headers", {}).get("x-opencode-session") == session_id and op["response"].get("status") == 200 for op in trigger))
        success_prompt, success_wait, session_checkpoint_wires = primary_wire_for_prompt(m04, session_id, "after successful checkpoint")
        success_event_operation = next(op for op in m04 if op["kind"] == "event" and op["response"].get("id") == event["id"])
        test.assertGreater(success_prompt["ordinal"], success_event_operation["ordinal"])
        test.assertIsNone(success_wait["error"])
        test.assertEqual(len(session_checkpoint_wires), 1)
        success_wire = session_checkpoint_wires[0]
        test.assertTrue(matches_http_hook(m04, success_wire, session_id, "primary"))
        test.assertIn("fixture-model", [op["response"].get("model", {}).get("id") for op in m04 if op["kind"] == "hook" and op["request"].get("hook") == "model.request" and op["request"].get("sessionID") == session_id and op["request"].get("kind") == "primary"])
        success_checkpoints = [item for item in success_wire["request"]["body"]["input"] if isinstance(item, dict) and item.get("type") == "compaction"]
        test.assertEqual(success_checkpoints, [{"type": "compaction", "id": "cmp_fixture", "encrypted_content": "opaque-fixture"}])
        test.assertIn('<context key="test">\nB\n</context>', success_wire["request"]["body"].get("instructions", ""))
        test.assertNotIn(changed_text, instruction_text(success_wire["request"]["body"].get("input", [])))
    failed = event_rows(m04, "session.compaction.failed")
    test.assertTrue(failed)
    test.assertTrue(any(event["data"]["error"].get("status") == 400 and event["data"]["error"].get("message") == "fixture invalid request" for event in failed))
    failed_provider = [op for op in trigger if op["response"].get("status") == 400]
    test.assertTrue(failed_provider)
    test.assertTrue(all(op["response"]["headers"].get("x-should-retry") == "false" for op in failed_provider))
    test.assertTrue(all(op["response"]["body"].get("error", {}).get("type") == "invalid_request_error" for op in failed_provider))
    for failure_event in failed:
        session_id = failure_event["data"]["sessionID"]
        failed_start = next(item for item in event_rows(m04, "session.compaction.started") if item["data"].get("sessionID") == session_id and item["durable"]["seq"] < failure_event["durable"]["seq"] and item["data"].get("inputID") == failure_event["data"].get("inputID"))
        failed_event_operation = next(op for op in m04 if op["kind"] == "event" and op["response"].get("id") == failure_event["id"])
        matching_failed_request = [op for op in failed_provider if op["request"].get("headers", {}).get("x-opencode-session") == session_id]
        test.assertTrue(matching_failed_request)
        test.assertLess(matching_failed_request[0]["ordinal"], failed_event_operation["ordinal"])
        test.assertTrue(matches_http_hook(m04, matching_failed_request[0], session_id, "compaction"))
        failed_prompt, failed_wait, retained = primary_wire_for_prompt(m04, session_id, "after failed checkpoint")
        test.assertGreater(failed_prompt["ordinal"], failed_event_operation["ordinal"])
        test.assertIsNone(failed_wait["error"])
        test.assertEqual(len(retained), 1)
        prior_updates = [
            event for event in event_rows(m04, "session.instructions.updated")
            if event["data"].get("sessionID") == session_id
            and event["durable"]["seq"] < failure_event["durable"]["seq"]
            and event["data"].get("delta", {}).get("api/test")
            and event["data"].get("text")
        ]
        test.assertTrue(prior_updates)
        prior_chronology = max(prior_updates, key=lambda event: event["durable"]["seq"])["data"]["text"]
        failed_wire = retained[0]
        test.assertTrue(matches_http_hook(m04, failed_wire, session_id, "primary"))
        failed_checkpoints = [item for item in failed_wire["request"]["body"]["input"] if isinstance(item, dict) and item.get("type") == "compaction"]
        test.assertEqual(failed_checkpoints, [{"type": "compaction", "id": "cmp_fixture", "encrypted_content": "opaque-fixture"}])
        test.assertIn('<context key="test">\nB\n</context>', failed_wire["request"]["body"].get("instructions", ""))
        test.assertIn(prior_chronology, instruction_text(failed_wire["request"]["body"].get("input", [])))
        test.assertFalse(failure_event["data"].get("providerContext"))
        test.assertTrue(all(
            [item for item in op["request"].get("body", {}).get("input", []) if isinstance(item, dict) and item.get("type") == "compaction"]
            == [{"type": "compaction", "id": "cmp_fixture", "encrypted_content": "opaque-fixture"}]
            for op in retained
        ))
    hook_summary = [event for event in event_rows(m04, "session.compaction.ended") if event["data"].get("text") == "M0F labelled hook summary"]
    test.assertTrue(hook_summary)
    summary_hooks = [op for op in m04 if op["kind"] == "hook" and op["request"].get("hook") == "compaction"]
    test.assertTrue(any(op["response"].get("label") == "hook-summary compatibility override" and op["response"].get("result", {}).get("summary") == "M0F labelled hook summary" for op in summary_hooks))

    # Move chronology uses enabled discovery, real source/destination AGENTS, and durable events.
    m06 = operations["M0F06"]
    opens = [op for op in m06 if op["kind"] == "lifecycle" and op["request"].get("operation") == "open"]
    test.assertTrue(opens)
    test.assertTrue(all(op["request"]["options"]["config"]["project"] is True for op in opens))
    move = [op for op in m06 if op["kind"] == "sdk" and op["request"].get("method") == "session.move"]
    test.assertTrue(move)
    destination_updates = [event for event in event_rows(m06, "session.instructions.updated") if "New instructions apply from:" in (event["data"].get("text") or "")]
    test.assertTrue(destination_updates)
    for event in destination_updates:
        text = event["data"]["text"]
        test.assertIn("/AGENTS.md", text)
        test.assertIn("no longer apply", text)
        test.assertTrue(event.get("durable", {}).get("seq", 0) > 0)
    routes = [op["response"].get("baseURL") for op in m06 if op["kind"] == "hook" and op["request"].get("hook") == "model.request"]
    test.assertTrue(routes)
    test.assertEqual(len(set(routes)), 1)

    # A fork captures the newest projected parent value even with an older message cutoff.
    m05 = operations["M0F05"]
    sdk = [op for op in m05 if op["kind"] == "sdk"]
    prompts = [op for op in sdk if op["request"].get("method") == "session.prompt"]
    older = next(op for op in prompts if op["request"]["input"].get("text") == "older fork cutoff")
    fork = next(op for op in sdk if op["request"].get("method") == "session.fork")
    test.assertEqual(fork["request"]["input"].get("before"), older["request"]["input"]["id"])
    child_id = fork["response"]["id"]
    lists_sdk = [op for op in sdk if op["request"].get("method") == "session.instructions.entry.list"]
    child_initial = [op for op in lists_sdk if op["request"]["input"].get("sessionID") == child_id]
    test.assertTrue(any(any(entry.get("value") == "B" for entry in op["response"]) for op in child_initial))
    child_mutations = [op for op in sdk if op["request"].get("method") == "session.instructions.entry.put" and op["request"]["input"].get("sessionID") == child_id]
    parent_mutations = [op for op in sdk if op["request"].get("method") == "session.instructions.entry.put" and op["request"]["input"].get("sessionID") == fork["request"]["input"]["sessionID"]]
    test.assertTrue(child_mutations and parent_mutations)
    final_lists = [op for op in lists_sdk if op["ordinal"] > max(op["ordinal"] for op in child_mutations + parent_mutations)]
    values = {op["request"]["input"]["sessionID"]: op["response"][0]["value"] for op in final_lists if op["response"]}
    test.assertNotEqual(values.get(child_id), values.get(fork["request"]["input"]["sessionID"]))

    # Revert stage/clear remains reversible; commit starts a fresh current-B baseline.
    m07 = operations["M0F07"]
    staged = event_rows(m07, "session.revert.staged")
    cleared = event_rows(m07, "session.revert.cleared")
    committed = event_rows(m07, "session.revert.committed")
    test.assertTrue(staged and cleared and committed)
    test.assertEqual(staged[-1]["data"]["revert"]["messageID"], committed[-1]["data"]["to"])
    stage_requests = [op for op in m07 if op["kind"] == "sdk" and op["request"].get("method") == "session.revert.stage"]
    test.assertTrue(any(op["request"]["input"].get("files") is False and op["request"]["input"].get("messageID") == committed[-1]["data"]["to"] for op in stage_requests))
    contexts = [op for op in m07 if op["kind"] == "sdk" and op["request"].get("method") == "session.context"]
    before_commit_context = next((op["response"] for op in contexts if any(message.get("id") == committed[-1]["data"]["to"] for message in op["response"])), None)
    after_commit_context = next((op["response"] for op in contexts if op["ordinal"] > max(item["ordinal"] for item in m07 if item["kind"] == "sdk" and item["request"].get("method") == "session.revert.commit")), None)
    test.assertIsNotNone(before_commit_context)
    test.assertIsNotNone(after_commit_context)
    prefix = [message["id"] for message in before_commit_context[:next(index for index, message in enumerate(before_commit_context) if message.get("id") == committed[-1]["data"]["to"])]]
    after_ids = [message.get("id") for message in after_commit_context]
    test.assertTrue(all(message_id in after_ids for message_id in prefix))
    prefix_positions = [after_ids.index(message_id) for message_id in prefix]
    test.assertEqual(prefix_positions, sorted(prefix_positions))
    test.assertNotIn(committed[-1]["data"]["to"], after_ids)
    before_ids = [message.get("id") for message in before_commit_context]
    target_position = before_ids.index(committed[-1]["data"]["to"])
    removed_suffix = before_ids[target_position:]
    test.assertTrue(set(removed_suffix).isdisjoint(after_ids))
    test.assertFalse(any(message.get("text") == "after staged revert clear" for message in after_commit_context))
    commit_seq = committed[-1]["durable"]["seq"]
    clear_seq = max(event["durable"]["seq"] for event in cleared)
    precommit_stage_seq = max(event["durable"]["seq"] for event in staged if event["durable"]["seq"] < commit_seq)
    unique_updates_m07 = {event["id"]: event for event in event_rows(m07, "session.instructions.updated")}.values()
    test.assertFalse(any(clear_seq < event["durable"]["seq"] < precommit_stage_seq and "api/test" in event["data"].get("delta", {}) for event in unique_updates_m07))
    post_commit = [event for event in event_rows(m07, "session.instructions.updated") if event.get("durable", {}).get("seq", 0) > commit_seq]
    fresh_b = [event for event in post_commit if event["data"].get("delta", {}).get("api/test") and event["data"]["delta"]["api/test"] != "removed" and event["data"].get("text") is None]
    test.assertTrue(fresh_b)
    prior_b = next(event for event in event_rows(m07, "session.instructions.updated") if event["data"].get("text") == changed_text)
    test.assertTrue(all(event["data"]["delta"].get("api/test") == prior_b["data"]["delta"]["api/test"] for event in fresh_b))
    test.assertFalse(any(event["data"].get("text") == changed_text for event in post_commit))
    after_commit_wires = [
        op["request"].get("body", {}) for op in m07
        if op["kind"] == "provider" and contains_user_text(op["request"].get("body", {}).get("input", []), "after committed revert")
    ]
    test.assertTrue(after_commit_wires)
    test.assertTrue(any('<context key="test">\nB\n</context>' in body.get("instructions", "") and '<context key="test">\nA\n</context>' not in body.get("instructions", "") for body in after_commit_wires))
    test.assertTrue(any(op["request"]["body"].get("model") == "fixture-model" for op in m06 if op["kind"] == "provider"))


class InstructionsCorpusCli(unittest.TestCase):
    def test_describe_is_stable_public_catalogue(self):
        result = invoke("--describe")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertFalse(result.stdout.endswith(b"\n\n"))
        self.assertEqual(result.stdout.count(b"\n"), 1)
        document = json.loads(result.stdout)
        self.assertEqual(set(document), {"schema_version", "task", "baseline_commit", "cases", "evidence_requirement"})
        self.assertEqual(document["schema_version"], 1)
        self.assertEqual(document["task"], "instructions-corpus")
        self.assertEqual(document["baseline_commit"], PIN)
        self.assertEqual(document["evidence_requirement"], "M0F08")
        cases = document["cases"]
        self.assertEqual([case["id"] for case in cases], list(CATALOGUE))
        clauses = []
        for case in cases:
            self.assertEqual(set(case), {"id", "clauses"})
            self.assertTrue(case["clauses"])
            for clause in case["clauses"]:
                self.assertEqual(set(clause), {"id", "requirement", "lane", "expectation"})
                self.assertEqual(clause["requirement"], case["id"])
                self.assertIn(clause["lane"], {"library", "sdk-http", "native-provider"})
                self.assertIsInstance(clause["expectation"], str)
                clauses.append(clause["id"])
        self.assertEqual(len(clauses), 30)
        self.assertEqual(
            clauses,
            [f"{case}.{suffix}" for case, suffixes in CATALOGUE.items() for suffix in suffixes],
        )
        described_text = result.stdout.decode()
        self.assertNotIn(str(ROOT), described_text)
        self.assertNotIn("/tmp/", described_text)

    def test_cli_usage_errors_are_sanitized_and_stdout_empty(self):
        invalid = [
            ("positional",),
            ("--unknown",),
            ("--describe", "--case", "M0F01"),
            ("--case", "M0F01"),
            ("--baseline-root", BASELINE),
            ("--baseline-root", BASELINE, "--bun", BUN, "--case", "M0F08"),
            ("--baseline-root", BASELINE, "--bun", BUN, "--case", "M0F01", "--case", "M0F01"),
            ("--baseline-root", "relative", "--bun", BUN),
        ]
        for arguments in invalid:
            with self.subTest(arguments=arguments):
                result = invoke(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertTrue(result.stderr.decode(errors="replace").startswith("error: USAGE: "))

    def test_unusable_inputs_and_opaque_provenance_roots_fail_preflight(self):
        missing = str(Path(BASELINE).parent / "m0f-public-input-that-does-not-exist")
        cases = [(missing, BUN, "INPUT_UNAVAILABLE"), (BASELINE, str(Path(BUN).parent / "missing-bun"), "INPUT_UNAVAILABLE")]
        roots = (
            ("OPENCODE_M0F_DIRTY_BASELINE", "/home/btnt51/ai/opencode/rust/target/m0e-variants/dirty", "BASELINE_DIRTY"),
            ("OPENCODE_M0F_EXTRA_BASELINE", "/home/btnt51/ai/opencode/rust/target/m0e-variants/extra", "BASELINE_EXTRA_RUNTIME"),
            ("OPENCODE_M0F_ESCAPE_BASELINE", "/home/btnt51/ai/opencode/rust/target/m0e-variants/escape", "BASELINE_IMPORT_ESCAPE"),
        )
        for variable, fallback, code in roots:
            baseline = os.environ.get(variable, fallback)
            cases.append((baseline, BUN, code))
        for baseline, bun, code in cases:
            with self.subTest(code=code, baseline=baseline):
                result = invoke("--baseline-root", baseline, "--bun", bun)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, b"")
                self.assertIn(code, result.stderr.decode(errors="replace"))

    def test_publication_failure_preserves_existing_output_and_stdout(self):
        with tempfile.TemporaryDirectory(prefix="m0f-publication-") as parent:
            destination = Path(parent) / "existing-output"
            destination.mkdir()
            sentinel = destination / "sentinel"
            sentinel.write_bytes(b"prior-artifact\n")
            before = sorted(path.name for path in Path(parent).iterdir())
            result = invoke("--baseline-root", BASELINE, "--bun", BUN, "--case", "M0F03", "--output", str(destination), timeout=435)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(sentinel.read_bytes(), b"prior-artifact\n")
            self.assertEqual(sorted(path.name for path in Path(parent).iterdir()), before)
            self.assertIn("OUTPUT_PUBLICATION", result.stderr.decode(errors="replace"))

    def test_report_contract_for_selected_library_case(self):
        with tempfile.TemporaryDirectory(prefix="m0f-publish-success-") as directory:
            artifact = Path(directory) / "report.json"
            result = invoke("--baseline-root", BASELINE, "--bun", BUN, "--case", "M0F03", "--output", str(artifact), timeout=435)
            self.assertTrue(artifact.is_file())
            self.assertEqual(result.stdout, artifact.read_bytes())
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertEqual(result.stdout.count(b"\n"), 1)
        report = json.loads(result.stdout)
        check_report_shape(self, report)
        if assert_unsupported_aggregation_if_genuine_control(self, report, result, full=False):
            return
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            set(report),
            {"schema_version", "task", "baseline_commit", "status", "selected_cases", "provenance", "operations", "clauses", "mappings", "coverage", "summary", "cleanup", "errors"},
        )
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["task"], "instructions-corpus")
        self.assertEqual(report["baseline_commit"], PIN)
        self.assertEqual(report["selected_cases"], ["M0F03"])
        self.assertIn(report["status"], {"pass", "fail", "unproven"})
        self.assertEqual([item["id"] for item in report["clauses"]], [f"M0F03.{name}" for name in CATALOGUE["M0F03"]])
        described_result = invoke("--describe")
        self.assertEqual(described_result.returncode, 0)
        described = json.loads(described_result.stdout)
        described_case = next(case for case in described["cases"] if case["id"] == "M0F03")
        self.assertEqual(
            [(clause["id"], clause["lane"], clause["expectation"]) for clause in report["clauses"]],
            [(clause["id"], clause["lane"], clause["expectation"]) for clause in described_case["clauses"]],
        )
        self.assertEqual([item["requirement"] for item in report["coverage"]], ["M0F03", "M0F08"])
        self.assertEqual(report["coverage"][1]["clause_ids"], [item["id"] for item in report["clauses"]])
        self.assertEqual(report["summary"]["cases"]["total"], 1)
        self.assertEqual(report["summary"]["clauses"]["total"], 6)
        self.assertEqual(report["summary"]["cases"], {"total": 1, "pass": 1, "fail": 0, "unproven": 0})
        self.assertEqual(report["summary"]["clauses"], {"total": 6, "pass": 6, "fail": 0, "unproven": 0})
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["provenance"]["baseline_root"], BASELINE)
        self.assertEqual(report["provenance"]["bun"]["path"], BUN)
        for operation in report["operations"]:
            self.assertIn(operation["lane"], {"library", "sdk-http", "native-provider"})
            self.assertIsInstance(operation["ordinal"], int)
            self.assertGreaterEqual(operation["ordinal"], 0)
            self.assertIn("raw", operation)
            self.assertEqual(set(operation["raw"]), {"request", "response"})
        provenance = report["provenance"]
        self.assertEqual(provenance["head"], PIN)
        self.assertTrue(provenance["verified"])
        self.assertEqual(len(provenance["bun"]["sha256"]), 64)
        self.assertEqual(provenance["bun"]["sha256"], BUN_SHA256)
        self.assertTrue(all(len(item["sha256"]) == 64 and all(char in "0123456789abcdef" for char in item["sha256"]) for item in provenance["loaded"]))
        self.assertTrue(all(len(item["git_blob"]) == 40 and all(char in "0123456789abcdef" for char in item["git_blob"]) for item in provenance["loaded"]))
        self.assertEqual(report["cleanup"]["scopes_closed"], True)
        self.assertEqual(report["cleanup"]["processes_stopped"], True)
        self.assertEqual(report["cleanup"]["resources_closed"], True)
        self.assertEqual(report["cleanup"]["state_removed"], True)
        self.assertEqual(report["status"], "pass")
        runner_gap = next(item for item in report["clauses"] if item["id"] == "M0F03.runner-gap")
        self.assertEqual(runner_gap["status"], "pass")
        assert_supported_runner_evidence(self, report, runner_gap)

    def test_full_run_proves_runner_gap(self):
        result = invoke("--baseline-root", BASELINE, "--bun", BUN, timeout=2235)
        report = json.loads(result.stdout)
        check_report_shape(self, report)
        if assert_unsupported_aggregation_if_genuine_control(self, report, result, full=True):
            return
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["selected_cases"], list(CATALOGUE))
        described_result = invoke("--describe")
        self.assertEqual(described_result.returncode, 0)
        described = json.loads(described_result.stdout)
        expected_clauses = [clause for case in described["cases"] for clause in case["clauses"]]
        self.assertEqual(
            [(clause["id"], clause["requirement"], clause["lane"], clause["expectation"]) for clause in report["clauses"]],
            [(clause["id"], clause["requirement"], clause["lane"], clause["expectation"]) for clause in expected_clauses],
        )
        operation_ids = {operation["id"] for operation in report["operations"]}
        for clause in report["clauses"]:
            self.assertTrue(set(clause["operation_ids"]).issubset(operation_ids))
            linked = [operation for operation in report["operations"] if operation["id"] in clause["operation_ids"]]
            self.assertTrue(any(operation["lane"] == clause["lane"] for operation in linked))
            if clause["lane"] == "native-provider":
                self.assertTrue(any(operation["lane"] == "native-provider" and operation["kind"] == "provider" for operation in linked))
            if clause["lane"] == "library":
                self.assertTrue(any(operation["lane"] == "library" and operation["kind"] == "library" for operation in linked))
        for operation in report["operations"]:
            if operation["kind"] == "hook":
                self.assertIn(operation["request"].get("hook"), {"context", "compaction", "model.request", "http.request"})
                self.assertNotIn("body", operation["request"])
            if operation["kind"] == "provider":
                self.assertIn(operation["request"].get("method"), {"POST"})
                self.assertIn("/v1/responses", operation["request"].get("url", ""))
        coverage = report["coverage"]
        self.assertEqual([entry["requirement"] for entry in coverage], [*CATALOGUE, "M0F08"])
        self.assertEqual(coverage[-1]["clause_ids"], [clause["id"] for clause in report["clauses"]])
        self.assertEqual(report["summary"]["cases"]["total"], 7)
        self.assertEqual(report["summary"]["clauses"]["total"], 30)
        assert_lifecycle_evidence(self, report)
        self.assertTrue(report["cleanup"]["scopes_closed"])
        self.assertTrue(report["cleanup"]["processes_stopped"])
        self.assertTrue(report["cleanup"]["resources_closed"])
        self.assertTrue(report["cleanup"]["state_removed"])
        runner_gap = next(item for item in report["clauses"] if item["id"] == "M0F03.runner-gap")
        self.assertEqual(runner_gap["status"], "pass")
        self.assertIsNone(runner_gap["reason"])
        assert_supported_runner_evidence(self, report, runner_gap)
        self.assertEqual(sum(item["status"] == "pass" for item in report["clauses"]), 30)
        self.assertEqual(sum(item["status"] == "unproven" for item in report["clauses"]), 0)
        self.assertEqual(sum(item["status"] == "fail" for item in report["clauses"]), 0)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["coverage"][-1]["status"], "pass")

    def test_operational_failure_retains_evidence_and_reaps_owned_processes(self):
        manifest, fixture, ledger = fixture_spec("operational")
        result = run_owned(
            [manifest["bun"]["path"], "--no-env-file", str(CLI), "--baseline-root", BASELINE, "--bun", fixture["path"], "--case", "M0F01"],
            cwd=ROOT.parent,
            env=cli_env(),
            timeout=435,
        )
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        check_report_shape(self, report)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(report["operations"])
        self.assertTrue(report["errors"] or any(clause["status"] == "fail" for clause in report["clauses"]))
        self.assertTrue(Path(fixture["reset_marker"]).exists())
        rows = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
        self.assertTrue(rows)
        self.assertTrue(all(row["role"] in {"wrapper", "child"} and row["phase"] in {"start", "exit"} for row in rows))
        self.assertTrue(all(isinstance(row["pid"], int) and row["pid"] > 0 and (row["exit_code"] is None or isinstance(row["exit_code"], int)) for row in rows))
        for pid in {row["pid"] for row in rows}:
            self.assertFalse(child_alive(pid), f"owned PID {pid} remains alive")
        self.assertTrue(report["cleanup"]["processes_stopped"])
        self.assertTrue(report["cleanup"]["state_removed"])

    def test_explicit_cleanup_failure_remains_failure_with_truthful_flags(self):
        manifest, fixture, ledger = fixture_spec("cleanup")
        result = run_owned(
            [manifest["bun"]["path"], "--no-env-file", str(CLI), "--baseline-root", BASELINE, "--bun", fixture["path"], "--case", "M0F01"],
            cwd=ROOT.parent,
            env=cli_env(),
            timeout=435,
        )
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        check_report_shape(self, report)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["cleanup"]["scopes_closed"], True)
        self.assertEqual(report["cleanup"]["processes_stopped"], True)
        self.assertEqual(report["cleanup"]["resources_closed"], True)
        self.assertEqual(report["cleanup"]["state_removed"], True)
        self.assertTrue(any(error["code"] == "CLEANUP_FAILED" for error in report["errors"]))
        self.assertTrue(all(clause["status"] == "pass" for clause in report["clauses"]))
        self.assertTrue(ledger.exists())
        rows = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
        self.assertTrue(rows)
        for pid in {row["pid"] for row in rows}:
            self.assertFalse(child_alive(pid), f"owned PID {pid} remains alive")


if __name__ == "__main__":
    unittest.main()
