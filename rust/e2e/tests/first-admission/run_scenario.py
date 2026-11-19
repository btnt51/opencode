#!/usr/bin/env python3
"""Validate the public first-admission-wins fixture receipt."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path


def fail(message):
    raise ValueError(message)


def same(actual, expected, label):
    if actual != expected:
        fail(f"{label} mismatch")


def verify_file(path, expected_hash, expected_bytes, label):
    if not path.is_file():
        fail(f"{label} missing")
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    if path.stat().st_size != expected_bytes or hasher.hexdigest() != expected_hash:
        fail(f"{label} binding mismatch")


def parse_time(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        fail("host-scope timestamp must be ISO UTC Z")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00").timestamp()
    except ValueError:
        fail("host-scope timestamp is invalid")


def json_value(value, label):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            fail(f"{label} JSON invalid")
    return value


def validate_snapshot(snapshot, label):
    if not isinstance(snapshot, dict):
        fail(f"{label} snapshot missing")
    for key in ("inbox", "messages", "events"):
        if not isinstance(snapshot.get(key), list):
            fail(f"{label}.{key} must be an array")
    if not isinstance(snapshot.get("watermark"), list) or len(snapshot["watermark"]) != 1:
        fail(f"{label}.watermark must contain one aggregate")


def event_parts(event):
    if not isinstance(event, dict):
        fail("event must be an object")
    return event.get("type"), event.get("seq"), json_value(event.get("data"), "event data")


def item_payload(case, input_key):
    item = case[input_key]
    return {key: value for key, value in item.items() if key not in ("delivery", "resume")}


def assert_first_response(response, case, label):
    expected = {
        "id": case["id"],
        "sessionID": case["sessionID"],
        "type": case["case"],
        "delivery": case["firstInput"]["delivery"],
        "payload": item_payload(case, "firstInput"),
    }
    if not isinstance(response, dict):
        fail(f"{label} response missing")
    for key, value in expected.items():
        same(response.get(key), value, f"{label}.{key}")
    created = response.get("time", {}).get("created")
    if isinstance(created, bool) or not isinstance(created, (int, float)):
        fail(f"{label} created time must be numeric")
    return created


def validate_case(binding, outcome):
    same(outcome.get("case"), binding["case"], "case")
    same(outcome.get("sessionID"), binding["sessionID"], "sessionID")
    same(outcome.get("id"), binding["id"], "id")
    same(outcome.get("caseIDs"), binding["caseIDs"], "caseIDs")

    first_time = assert_first_response(outcome.get("first"), binding, "first")
    same(outcome.get("pendingRetry"), outcome.get("first"), "pending retry first-wins response")
    before = outcome.get("pendingBefore")
    after = outcome.get("pendingAfter")
    validate_snapshot(before, "pendingBefore")
    validate_snapshot(after, "pendingAfter")
    same(after, before, "pending snapshots")
    same(len(before["inbox"]), 1, "pending inbox count")
    same(before["messages"], [], "pending messages")
    row = before["inbox"][0]
    same(row.get("id"), binding["id"], "pending row id")
    same(row.get("session_id"), binding["sessionID"], "pending row session")
    same(row.get("type"), binding["case"], "pending row type")
    same(row.get("delivery"), binding["firstInput"]["delivery"], "pending row delivery")
    same(json_value(row.get("payload"), "pending row payload"), item_payload(binding, "firstInput"), "pending row payload")
    same(row.get("enqueued_seq"), 1, "pending enqueued sequence")
    same(row.get("time_created"), first_time, "pending created time")
    same(len(before["events"]), 2, "pending events")
    first_type, first_seq, _ = event_parts(before["events"][0])
    second_type, second_seq, enqueue_data = event_parts(before["events"][1])
    same((first_type, first_seq), ("session.created.1", 0), "created event")
    same((second_type, second_seq), ("session.inbox.enqueued.1", 1), "enqueue event")
    same(enqueue_data, {"sessionID": binding["sessionID"], "inboxID": binding["id"], "item": {"type": binding["case"], "delivery": binding["firstInput"]["delivery"], "payload": item_payload(binding, "firstInput")}}, "enqueue data")
    same(before["watermark"][0].get("seq"), 1, "pending watermark")
    same(outcome.get("promoted"), 1, "promoted")

    purge = outcome.get("beforePurge")
    validate_snapshot(purge, "beforePurge")
    same(purge["inbox"], [], "promoted inbox")
    same(len(purge["messages"]), 1, "promoted message count")
    same(len(purge["events"]), 3, "promoted event count")
    same(purge["events"][:2], before["events"], "promoted event prefix")
    same([event_parts(event)[:2] for event in purge["events"]], [("session.created.1", 0), ("session.inbox.enqueued.1", 1), ("session.inbox.delivered.1", 2)], "promoted event sequence")
    delivered_data = event_parts(purge["events"][2])[2]
    same(delivered_data, {"sessionID": binding["sessionID"], "inboxID": binding["id"]}, "delivered event data")
    same(purge["watermark"][0].get("seq"), 2, "promoted watermark")
    same(outcome.get("purgedEnqueues"), 1, "purged enqueues")

    post = outcome.get("afterPurge")
    validate_snapshot(post, "afterPurge")
    expected_events = [event for event in purge["events"] if not (event.get("type") == "session.inbox.enqueued.1" and event_parts(event)[2] == {"sessionID": binding["sessionID"], "inboxID": binding["id"], "item": {"type": binding["case"], "delivery": binding["firstInput"]["delivery"], "payload": item_payload(binding, "firstInput")}})]
    expected_purge = dict(purge)
    expected_purge["events"] = expected_events
    same(post, expected_purge, "post-purge snapshot")
    same(outcome.get("deliveredAfter"), post, "delivered after purge snapshot")

    retry = outcome.get("deliveredRetry")
    if not isinstance(retry, dict):
        fail("delivered retry response missing")
    same(retry.get("id"), binding["id"], "delivered retry id")
    same(retry.get("sessionID"), binding["sessionID"], "delivered retry session")
    same(retry.get("type"), binding["case"], "delivered retry type")
    same(retry.get("delivery"), binding["deliveredInput"]["delivery"], "delivered retry mode")
    same(retry.get("payload"), item_payload(binding, "firstInput"), "delivered retry original payload")
    message = post["messages"][0]
    same(message.get("id"), binding["id"], "delivered message row id")
    same(message.get("session_id"), binding["sessionID"], "delivered message row session")
    same(message.get("type"), binding["case"], "delivered message row type")
    same(message.get("seq"), 2, "delivered message row sequence")
    delivered_event = next(event for event in purge["events"] if event.get("type") == "session.inbox.delivered.1")
    same(retry.get("time", {}).get("created"), message.get("time_created"), "retry and message timestamp")
    same(message.get("time_created"), delivered_event.get("created"), "message and delivered timestamp")
    public_messages = outcome.get("publicMessages")
    if not isinstance(public_messages, list) or len(public_messages) != 1:
        fail("publicMessages must contain exactly one message")
    public = public_messages[0]
    same(public.get("id"), binding["id"], "public message id")
    same(public.get("type"), binding["case"], "public message type")
    same(public.get("text"), binding["firstInput"]["text"], "public message first text")
    same(public.get("metadata"), binding["firstInput"]["metadata"], "public message first metadata")
    if binding["case"] == "synthetic":
        same(public.get("description"), binding["firstInput"]["description"], "public message first description")
    same(public.get("time", {}).get("created"), message.get("time_created"), "public message timestamp")
    same(json_value(message.get("data"), "message data"), {key: value for key, value in public.items() if key not in ("id", "type")}, "message data")


def validate(binding, receipt, records, process_pid):
    same(receipt.get("probe"), "first-admission", "probe")
    same(receipt.get("pid"), process_pid, "receipt pid")
    outcomes = receipt.get("outcomes")
    if not isinstance(outcomes, list) or len(outcomes) != 2:
        fail("expected exactly two outcomes")
    cases = binding.get("cases")
    if not isinstance(cases, list) or len(cases) != 2:
        fail("binding must contain exactly two cases")
    for case, outcome in zip(cases, outcomes):
        validate_case(case, outcome)
    expected_wakes = [{"sessionID": case["sessionID"]} for case in cases for _ in range(2)]
    same(receipt.get("wakes"), expected_wakes, "wakes")
    same(receipt.get("resumes"), 0, "resumes")
    if len(records) != 2:
        fail("host-scope record count")
    for record in records:
        same(set(record), {"event", "pid", "at"}, "host-scope fields")
        same(record.get("pid"), process_pid, "host-scope pid")
        parse_time(record.get("at"))
    same([record.get("event") for record in records], ["before-app-disposal", "after-app-disposal"], "host-scope order")
    elapsed = parse_time(records[1]["at"]) - parse_time(records[0]["at"])
    if elapsed < 0 or elapsed > binding["disposalCapSeconds"]:
        fail("application disposal exceeded bound")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    parser.add_argument("--server-entrypoint", required=True, type=Path)
    args = parser.parse_args()
    binding = json.loads(args.binding.read_text())
    args.owned_root.mkdir(parents=True, exist_ok=True)
    result_path = args.owned_root / "result.json"
    report = {"binding": binding, "observations": {}, "cleanup": {"pid": None}}
    started = time.monotonic()
    try:
        verify_file(args.binary, binding["binary"]["sha256"], binding["binary"]["bytes"], "binary")
        verify_file(args.server_entrypoint, binding["entrypoint"]["sha256"], binding["entrypoint"]["bytes"], "entrypoint")
        version = subprocess.run([str(args.binary), "--version"], capture_output=True, text=True, timeout=5, check=True)
        same(version.stdout, binding["bunVersion"] + "\n", "Bun version stdout")
        same(version.stderr, "", "Bun version stderr")
        env = os.environ.copy()
        env["OPENCODE_TEST_ROOT"] = str(args.owned_root)
        if not env.get("OPENCODE_PASSWORD"):
            fail("synthetic OPENCODE_PASSWORD missing")
        with tempfile.TemporaryFile(mode="w+t", dir=args.owned_root) as stdout_file, tempfile.TemporaryFile(mode="w+t", dir=args.owned_root) as stderr_file:
            operation_started = time.monotonic()
            process = subprocess.Popen([str(args.binary), "--no-env-file", "run", str(args.server_entrypoint)], cwd=args.owned_root / "workspace", env=env, stdout=stdout_file, stderr=stderr_file)
            try:
                process.wait(timeout=binding["outerCapSeconds"])
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                report["observations"] = {"stdout": "omitted", "stderr": {"bytes": None, "lines": None, "content": "omitted"}, "exitCode": process.returncode, "reaped": True, "timedOut": True}
                fail("fixture exceeded runtime bound")
            report["cleanup"]["pid"] = process.pid
            stdout_file.seek(0, os.SEEK_END)
            stdout_size = stdout_file.tell()
            stderr_file.seek(0, os.SEEK_END)
            stderr_size = stderr_file.tell()
            if stdout_size > 4 * 1024 * 1024 or stderr_size > 4 * 1024 * 1024:
                fail("fixture output exceeded bounded capture")
            stdout_file.seek(0)
            stderr_file.seek(0)
            stdout = stdout_file.read()
            stderr = stderr_file.read()
        stderr_lines = sum(1 for line in stderr.splitlines() if line.strip())
        report["observations"] = {"stdout": "omitted", "stderr": {"bytes": stderr_size, "lines": stderr_lines, "content": "omitted"}, "exitCode": process.returncode, "reaped": process.poll() is not None, "timedOut": False}
        if process.returncode != 0:
            fail("fixture exited nonzero")
        receipts = []
        for line in stdout.splitlines():
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and value.get("probe") == "first-admission":
                receipts.append(value)
        same(len(receipts), 1, "receipt count")
        records = [json.loads(line) for line in (args.owned_root / "host-scope.jsonl").read_text().splitlines() if line.strip()]
        report["observations"]["receipt"] = receipts[0]
        report["observations"]["hostScope"] = records
        before_disposal = parse_time(records[0].get("at"))
        operation_seconds = before_disposal - (time.time() - (time.monotonic() - operation_started))
        if operation_seconds < 0 or operation_seconds > binding["operationCapSeconds"]:
            fail("scenario operation exceeded bound")
        validate(binding, receipts[0], records, process.pid)
        if report["observations"].get("reaped") is not True:
            fail("fixture child was not reaped")
        if time.monotonic() - started > binding["outerCapSeconds"]:
            fail("scenario exceeded outer bound")
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["failure"] = str(error)
    finally:
        result_path.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    if report["status"] != "passed":
        print("first-admission scenario failed; see owned result.json", file=sys.stderr)
        return 1
    print("first-admission scenario passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
