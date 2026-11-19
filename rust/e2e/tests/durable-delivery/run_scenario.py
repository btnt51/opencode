#!/usr/bin/env python3
"""Validate the public durable delivery fixture receipt."""

import argparse
import hashlib
import json
import os
import tempfile
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def fail(message):
    raise ValueError(message)


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def verify_file(path, expected_hash, expected_bytes, label):
    if not path.is_file():
        fail(f"{label} missing")
    if path.stat().st_size != expected_bytes or digest(path) != expected_hash:
        fail(f"{label} binding mismatch")


def parse_time(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        fail("host-scope timestamp must be ISO UTC Z")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00").timestamp()
    except ValueError:
        fail("host-scope timestamp is invalid")


def same(actual, expected, label):
    if actual != expected:
        fail(f"{label} mismatch")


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
    data = event.get("data")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            fail("event data JSON invalid")
    return event.get("type"), event.get("seq"), data


def validate(binding, receipt, records, cleanup_cap):
    if receipt.get("probe") != "delivery-transaction":
        fail("unexpected probe")
    pid = receipt.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        fail("receipt pid invalid")
    same(receipt.get("wakes"), 0, "wakes")
    same(receipt.get("resumes"), 0, "resumes")
    same(receipt.get("triggersRemaining"), 0, "triggersRemaining")
    cases = binding.get("cases")
    outcomes = receipt.get("outcomes")
    if not isinstance(cases, list) or not isinstance(outcomes, list) or len(cases) != 2 or len(outcomes) != 2:
        fail("expected exactly two bound outcomes")

    event_ids = []
    for case, outcome in zip(cases, outcomes):
        same(outcome.get("case"), case["type"], "case")
        same(outcome.get("id"), case["id"], "id")
        same(outcome.get("sessionID"), case["sessionID"], "sessionID")
        before = outcome.get("before")
        validate_snapshot(before, "before")
        same(len(before["inbox"]), 1, "before inbox count")
        same(len(before["messages"]), 0, "before messages count")
        same(outcome.get("publicBefore"), None, "publicBefore")
        same(len(before["events"]), 2, "before event count")
        first_type, first_seq, _ = event_parts(before["events"][0])
        second_type, second_seq, enqueue_data = event_parts(before["events"][1])
        same(first_type, "session.created.1", "created event type")
        same(first_seq, 0, "created event sequence")
        same(second_type, "session.inbox.enqueued.1", "enqueue event type")
        same(second_seq, 1, "enqueue event sequence")
        payload_expected = {"text": case["text"], "metadata": case["metadata"]}
        if case["type"] == "synthetic":
            payload_expected["description"] = case["description"]
        same(enqueue_data, {"sessionID": case["sessionID"], "inboxID": case["id"], "item": {"type": case["type"], "delivery": "steer", "payload": payload_expected}}, "enqueue data")
        before_mark = before["watermark"][0]
        same(before_mark.get("seq"), 1, "before watermark")
        same(before_mark.get("aggregate_id"), before["events"][0].get("aggregate_id"), "before watermark aggregate")
        same(before_mark.get("owner_id"), before["events"][0].get("owner_id"), "before watermark owner")
        inbox = before["inbox"][0]
        same(inbox.get("id"), case["id"], "inbox id")
        same(inbox.get("session_id"), case["sessionID"], "inbox session")
        same(inbox.get("type"), case["type"], "inbox type")
        same(inbox.get("delivery"), "steer", "inbox delivery")
        payload = inbox.get("payload")
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError:
                fail("inbox payload JSON invalid")
        same(payload.get("text"), case["text"], "inbox payload text")
        same(payload.get("metadata"), case["metadata"], "inbox payload metadata")
        if case["type"] == "synthetic":
            same(payload.get("description"), case["description"], "synthetic description")
        same(inbox.get("enqueued_seq"), 1, "inbox enqueued_seq")
        same(inbox.get("time_created"), before["events"][1].get("created"), "enqueue timestamp")
        same(outcome.get("admitted"), {"id": case["id"], "sessionID": case["sessionID"], "type": case["type"], "delivery": "steer", "payload": payload_expected, "time": {"created": inbox.get("time_created")}}, "admitted")
        same(outcome.get("rejected"), {"failed": True, "matched": True}, "rejected")
        same(outcome.get("rolledBack"), before, "rollback snapshot")
        same(outcome.get("promoted"), 1, "promoted")

        after = outcome.get("after")
        validate_snapshot(after, "after")
        same(after["inbox"], [], "after inbox")
        same(len(after["messages"]), 1, "after message count")
        row = after["messages"][0]
        same(row.get("id"), case["id"], "message id")
        same(row.get("session_id"), case["sessionID"], "message session")
        same(row.get("type"), case["type"], "message type")
        same(row.get("seq"), 2, "message sequence")
        public = outcome.get("publicMessage")
        if not isinstance(public, dict):
            fail("publicMessage missing")
        row_data = row.get("data")
        if isinstance(row_data, str):
            try:
                row_data = json.loads(row_data)
            except json.JSONDecodeError:
                fail("message row data JSON invalid")
        if not isinstance(row_data, dict):
            fail("message row data missing")
        public_data = dict(public)
        for key in ("id", "type"):
            public_data.pop(key, None)
        same(row_data, public_data, "message public data")
        same(public.get("text"), case["text"], "public message text")
        same(public.get("metadata"), case["metadata"], "public message metadata")
        same(public.get("type"), case["type"], "public message type")
        if case["type"] == "synthetic":
            same(public.get("description"), case["description"], "public synthetic description")
        same(row.get("time_created"), public.get("time", {}).get("created"), "public message timestamp")
        same(outcome.get("publicMessages"), [public], "publicMessages")
        same(len(after["events"]), len(before["events"]) + 1, "after event count")
        same(after["events"][:2], before["events"], "event prefix")
        delivered = after["events"][-1]
        etype, seq, data = event_parts(delivered)
        same(etype, "session.inbox.delivered.1", "delivery event type")
        same(seq, 2, "delivery event sequence")
        same(data, {"sessionID": case["sessionID"], "inboxID": case["id"]}, "delivery event data")
        event_ids.extend(event.get("id") for event in after["events"])
        same(row.get("time_created"), delivered.get("created"), "delivery event timestamp")
        after_mark = after["watermark"][0]
        same(after_mark.get("seq"), 2, "after watermark")
        same(after_mark.get("aggregate_id"), before_mark.get("aggregate_id"), "watermark aggregate")
        same(after_mark.get("owner_id"), before_mark.get("owner_id"), "watermark owner")
        same([event.get("aggregate_id") for event in after["events"]], [before_mark.get("aggregate_id")] * 3, "event aggregates")
        same([event.get("owner_id") for event in after["events"]], [before_mark.get("owner_id")] * 3, "event owners")

    if any(not isinstance(item, str) or not item for item in event_ids) or len(event_ids) != len(set(event_ids)):
        fail("event IDs must be distinct and nonempty")
    same(len(records), 2, "host-scope record count")
    for record in records:
        same(set(record), {"event", "pid", "at"}, "host-scope record fields")
    same([item.get("event") for item in records], ["before-app-disposal", "after-app-disposal"], "host-scope events")
    for record in records:
        same(record.get("pid"), pid, "host-scope pid")
        parse_time(record.get("at"))
    elapsed = parse_time(records[1]["at"]) - parse_time(records[0]["at"])
    if elapsed < 0 or elapsed > cleanup_cap:
        fail("application disposal exceeded bound")
    return pid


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
        binary = binding["binary"]
        entrypoint = binding["entrypoint"]
        verify_file(args.binary, binary["sha256"], binary["bytes"], "binary")
        verify_file(args.server_entrypoint, entrypoint["sha256"], entrypoint["bytes"], "entrypoint")
        version = subprocess.run([str(args.binary), "--version"], capture_output=True, text=True, timeout=5, check=True)
        same(version.stdout, binding["bunVersion"] + "\n", "Bun version stdout")
        same(version.stderr, "", "Bun version stderr")
        env = os.environ.copy()
        env["OPENCODE_TEST_ROOT"] = str(args.owned_root)
        if not env.get("OPENCODE_PASSWORD"):
            fail("synthetic OPENCODE_PASSWORD missing")
        with tempfile.TemporaryFile(mode="w+t", dir=args.owned_root) as stdout_file, tempfile.TemporaryFile(mode="w+t", dir=args.owned_root) as stderr_file:
            process = subprocess.Popen(
                [str(args.binary), "--no-env-file", "run", str(args.server_entrypoint)],
                cwd=args.owned_root,
                env=env,
                stdout=stdout_file,
                stderr=stderr_file,
            )
            try:
                process.wait(timeout=binding["outerCapSeconds"])
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                report["observations"] = {"stdout": "", "stderr": "diagnostics filtered", "exitCode": process.returncode, "reaped": True, "timedOut": True}
                fail("fixture exceeded runtime bound")
            stdout_file.seek(0, os.SEEK_END)
            stdout_size = stdout_file.tell()
            stderr_file.seek(0, os.SEEK_END)
            stderr_size = stderr_file.tell()
            if stdout_size > 4 * 1024 * 1024 or stderr_size > 4 * 1024 * 1024:
                fail("fixture output exceeded bounded capture")
            stdout_file.seek(0)
            stderr_file.seek(0)
            stdout = stdout_file.read()
            stderr_file.read()
        report["observations"] = {"stdout": "", "stderr": "diagnostics filtered", "exitCode": process.returncode, "reaped": process.poll() is not None, "timedOut": False}
        if process.returncode != 0:
            fail("fixture exited nonzero")
        candidates = []
        for line in stdout.splitlines():
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and obj.get("probe") == "delivery-transaction":
                candidates.append(obj)
        same(len(candidates), 1, "receipt count")
        scope_path = args.owned_root / "host-scope.jsonl"
        records = [json.loads(line) for line in scope_path.read_text().splitlines() if line.strip()]
        same(records[0].get("pid"), process.pid, "before scope child pid")
        same(records[1].get("pid"), process.pid, "after scope child pid")
        report["observations"]["receipt"] = candidates[0]
        report["observations"]["hostScope"] = records
        same(candidates[0].get("pid"), process.pid, "receipt child pid")
        report["cleanup"]["pid"] = validate(binding, candidates[0], records, binding["disposalCapSeconds"])
        if time.monotonic() - started > binding["outerCapSeconds"]:
            fail("scenario exceeded outer bound")
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["failure"] = str(error)
    finally:
        result_path.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    if report["status"] != "passed":
        print("durable delivery scenario failed; see owned result.json", file=sys.stderr)
        return 1
    print("durable delivery scenario passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
