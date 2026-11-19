#!/usr/bin/env python3
"""Validate the public pending inbox mutation receipt."""

import argparse
import hashlib
import json
import os
import re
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


def stderr_observation(stderr, password):
    raw = stderr.encode("utf-8", errors="replace")
    safe = stderr.replace(password, "[REDACTED]") if password else stderr
    lower = safe.lower()
    if re.search(r"(?:environment|configuration|config)\s*[:=]", lower) or "opencode_" in lower:
        tail = ""
    else:
        lines = []
        for line in safe.splitlines():
            stripped = line.strip()
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", stripped):
                continue
            if any(marker in stripped.lower() for marker in ("environment dump", "configuration dump", "config dump")):
                continue
            lines.append(line)
        tail = "\n".join(lines)[-2400:]
    return {"bytes": len(raw), "lines": sum(1 for line in stderr.splitlines() if line.strip()), "sha256": hashlib.sha256(raw).hexdigest(), "tail": tail}


def public_receipts(stdout):
    found = []
    for line in stdout.splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and value.get("probe") == "pending-mutation":
            found.append(value)
    return found


def public_host_scope(path):
    if not path.is_file():
        return []
    found = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and set(value) == {"event", "pid", "at"}:
            found.append(value)
    return found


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


def payload(item):
    return {key: item[key] for key in ("text", "metadata", "description") if key in item}


def validate_state(state, label):
    if not isinstance(state, dict):
        fail(f"{label} state missing")
    validate_snapshot(state.get("primary"), f"{label}.primary")
    validate_snapshot(state.get("other"), f"{label}.other")


def event(type_, seq, data):
    return {"type": type_, "seq": seq, "data": data}


def enqueue(session_id, item):
    return event(
        "session.inbox.enqueued.1",
        item["seq"],
        {
            "sessionID": session_id,
            "inboxID": item["input"]["id"],
            "item": {"type": item["input"]["type"], "delivery": item["delivery"], "payload": payload(item["input"])},
        },
    )


def check_event(snapshot, index, expected, label):
    if index >= len(snapshot["events"]):
        fail(f"{label} event missing")
    actual = snapshot["events"][index]
    same((actual.get("type"), actual.get("seq"), json_value(actual.get("data"), "event data")), (expected["type"], expected["seq"], expected["data"]), label)
    return actual


def check_base(binding, state, label):
    primary = state["primary"]
    other = state["other"]
    same(len(primary["messages"]), 0, f"{label} primary messages")
    same(len(other["messages"]), 0, f"{label} other messages")
    same(len(primary["events"]), 3, f"{label} primary initial events")
    same(len(other["events"]), 2, f"{label} other initial events")
    same([(e.get("type"), e.get("seq")) for e in primary["events"]], [("session.created.1", 0), ("session.inbox.enqueued.1", 1), ("session.inbox.enqueued.1", 2)], f"{label} primary initial event sequence")
    same([(e.get("type"), e.get("seq")) for e in other["events"]], [("session.created.1", 0), ("session.inbox.enqueued.1", 1)], f"{label} other initial event sequence")
    same(len(primary["inbox"]), 2, f"{label} primary initial inbox")
    same(len(other["inbox"]), 1, f"{label} other initial inbox")
    by_id = {row.get("id"): row for row in primary["inbox"]}
    other_by_id = {row.get("id"): row for row in other["inbox"]}
    for key, seq, delivery in (("user", 1, "steer"), ("synthetic", 2, "queue")):
        item = binding["cases"][key]
        row = by_id.get(item["id"])
        if not isinstance(row, dict):
            fail(f"{label} initial primary inbox item missing")
        same(row.get("session_id"), binding["cases"]["primary"], f"{label} initial inbox session")
        same(row.get("type"), item["type"], f"{label} initial inbox type")
        same(row.get("delivery"), delivery, f"{label} initial inbox delivery")
        same(row.get("enqueued_seq"), seq, f"{label} initial inbox sequence")
        same(json_value(row.get("payload"), "inbox payload"), payload(item), f"{label} initial inbox payload")
        check_event(primary, seq, {"type": "session.inbox.enqueued.1", "seq": seq, "data": {"sessionID": item["sessionID"], "inboxID": item["id"], "item": {"type": item["type"], "delivery": delivery, "payload": payload(item)}}}, f"{label} primary enqueue")
    sentinel = binding["cases"]["sentinel"]
    row = other_by_id.get(sentinel["id"])
    if not isinstance(row, dict):
        fail(f"{label} other inbox item missing")
    same(row.get("session_id"), binding["cases"]["other"], f"{label} other inbox session")
    same(row.get("type"), sentinel["type"], f"{label} other inbox type")
    same(row.get("delivery"), "queue", f"{label} other inbox delivery")
    same(row.get("enqueued_seq"), 1, f"{label} other inbox sequence")
    same(json_value(row.get("payload"), "sentinel payload"), payload(sentinel), f"{label} other inbox payload")


def row(snapshot, inbox_id):
    return next((item for item in snapshot["inbox"] if item.get("id") == inbox_id), None)


def check_result(result, kind, value=None, error=None, phase="phase"):
    if not isinstance(result, dict):
        fail(f"{phase} result missing")
    same(result.get("kind"), kind, f"{phase} result kind")
    if kind == "success":
        same(result.get("value"), value, f"{phase} result value")
    else:
        expected = {"_tag": "Session.InboxConflictError", "sessionID": error[0], "inboxID": error[1]}
        same(result.get("error"), expected, f"{phase} conflict")


def check_delta(before, after, phase_id, binding):
    same(after["other"], before["other"], f"{phase_id} other session")
    old = before["primary"]
    new = after["primary"]
    same(new["events"][:-1], old["events"], f"{phase_id} event prefix")
    same(len(new["events"]), len(old["events"]) + 1, f"{phase_id} event count")
    same(len(new["watermark"]), 1, f"{phase_id} watermark count")
    expected_seq = {"CU-STEER": 3, "CU-QUEUE": 4, "CU-CANCEL": 5, "CU-READMIT": 6, "CU-DELIVER": 7}[phase_id]
    old_mark = old["watermark"][0]
    new_mark = dict(new["watermark"][0])
    same(new_mark.pop("seq", None), expected_seq, f"{phase_id} watermark sequence")
    old_mark_without_seq = dict(old_mark)
    old_mark_without_seq.pop("seq", None)
    same(new_mark, old_mark_without_seq, f"{phase_id} watermark fields")
    event_type, event_seq, event_data = event_parts(new["events"][-1])
    same(event_seq, expected_seq, f"{phase_id} event sequence")
    appended = new["events"][-1]
    event_id = appended.get("id")
    prior_ids = [item.get("id") for item in old["events"]]
    if not isinstance(event_id, str) or not event_id or event_id in prior_ids:
        fail(f"{phase_id} event id invalid or repeated")
    same(appended.get("aggregate_id"), old["events"][0].get("aggregate_id"), f"{phase_id} event aggregate")
    same(appended.get("owner_id"), old["events"][0].get("owner_id"), f"{phase_id} event owner")
    if "created" not in appended:
        fail(f"{phase_id} event timestamp missing")
    primary_id = binding["cases"]["primary"]
    user_id = binding["cases"]["user"]["id"]
    synthetic_id = binding["cases"]["synthetic"]["id"]
    if phase_id in ("CU-STEER", "CU-QUEUE"):
        delivery = "steer" if phase_id == "CU-STEER" else "queue"
        same((event_type, event_data), ("session.inbox.delivery.changed.1", {"sessionID": primary_id, "inboxID": synthetic_id, "delivery": delivery}), f"{phase_id} event")
        expected_inbox = [dict(item, delivery=delivery) if item.get("id") == synthetic_id else item for item in old["inbox"]]
        same(new["inbox"], expected_inbox, f"{phase_id} inbox")
        same(new["messages"], old["messages"], f"{phase_id} messages")
        return
    if phase_id == "CU-CANCEL":
        same((event_type, event_data), ("session.inbox.cancelled.1", {"sessionID": primary_id, "inboxID": user_id}), f"{phase_id} event")
        same(new["inbox"], [item for item in old["inbox"] if item.get("id") != user_id], f"{phase_id} inbox")
        same(new["messages"], old["messages"], f"{phase_id} messages")
        return
    if phase_id == "CU-READMIT":
        item = binding["cases"]["readmit"]
        same((event_type, event_data), ("session.inbox.enqueued.1", {"sessionID": primary_id, "inboxID": user_id, "item": {"type": item["type"], "delivery": "queue", "payload": payload(item)}}), f"{phase_id} event")
        if len(new["inbox"]) != len(old["inbox"]) + 1:
            fail(f"{phase_id} inbox count mismatch")
        readmitted = row(new, user_id)
        if not isinstance(readmitted, dict):
            fail("readmitted user row missing")
        same(readmitted.get("session_id"), primary_id, "readmitted session")
        same(readmitted.get("type"), item["type"], "readmitted type")
        same(readmitted.get("delivery"), "queue", "readmitted delivery")
        same(json_value(readmitted.get("payload"), "readmitted payload"), payload(item), "readmitted payload")
        same(readmitted.get("enqueued_seq"), 6, "readmitted enqueued sequence")
        created = readmitted.get("time_created")
        if isinstance(created, bool) or not isinstance(created, (int, float)):
            fail("readmitted created time must be numeric")
        same(new["events"][-1].get("created"), created, "readmitted event timestamp")
        same(new["inbox"], [*old["inbox"], readmitted], "readmitted inbox preservation")
        same(new["messages"], old["messages"], f"{phase_id} messages")
        return
    if phase_id == "CU-DELIVER":
        same((event_type, event_data), ("session.inbox.delivered.1", {"sessionID": primary_id, "inboxID": synthetic_id}), f"{phase_id} event")
        same(new["inbox"], [item for item in old["inbox"] if item.get("id") != synthetic_id], f"{phase_id} inbox")
        if len(new["messages"]) != len(old["messages"]) + 1:
            fail(f"{phase_id} message count mismatch")
        same(new["messages"][:-1], old["messages"], f"{phase_id} existing messages")
        message = new["messages"][-1]
        same(message.get("time_created"), new["events"][-1].get("created"), "delivered event timestamp")
        return
    fail(f"unexpected successful phase {phase_id}")


def validate_phase(binding, phase, expected_id, before, after, result_kind, value=None, error=None):
    same(phase.get("id"), expected_id, f"{expected_id} id")
    validate_state(phase.get("before"), f"{expected_id}.before")
    validate_state(phase.get("after"), f"{expected_id}.after")
    same(phase["before"], before, f"{expected_id} before chain")
    check_result(phase.get("result"), result_kind, value, error, expected_id)
    check_delta(phase["before"], phase["after"], expected_id, binding) if result_kind == "success" else same(phase["after"], phase["before"], f"{expected_id} unchanged failure state")
    return phase["after"]


def validate(binding, receipt, records, process_pid):
    cases = binding["cases"]
    primary_id = cases["primary"]
    other_id = cases["other"]
    user = cases["user"]
    synthetic = cases["synthetic"]
    sentinel = cases["sentinel"]
    readmit = cases["readmit"]
    same(receipt.get("probe"), "pending-mutation", "probe")
    same(receipt.get("pid"), process_pid, "receipt pid")
    initial = receipt.get("initial")
    validate_state(initial, "initial")
    check_base(binding, initial, "initial")
    same([event_parts(item)[:2] for item in initial["primary"]["events"]], [("session.created.1", 0), ("session.inbox.enqueued.1", 1), ("session.inbox.enqueued.1", 2)], "primary baseline events")
    same([event_parts(item)[:2] for item in initial["other"]["events"]], [("session.created.1", 0), ("session.inbox.enqueued.1", 1)], "other baseline events")

    phases = receipt.get("phases")
    phase_ids = cases["phases"]
    if not isinstance(phases, list) or len(phases) != len(phase_ids) or len(phase_ids) != 9:
        fail("expected nine pending mutation phases")
    state = initial
    original_s = row(state["primary"], synthetic["id"])
    original_s_event = state["primary"]["events"][2]
    original_s_payload = payload(synthetic)

    phase = phases[0]
    after = {"primary": dict(state["primary"]), "other": state["other"]}
    after["primary"] = dict(state["primary"])
    after["primary"]["inbox"] = [dict(item, delivery="steer") if item.get("id") == synthetic["id"] else item for item in state["primary"]["inbox"]]
    after["primary"]["events"] = state["primary"]["events"] + [event("session.inbox.delivery.changed.1", 3, {"sessionID": primary_id, "inboxID": synthetic["id"], "delivery": "steer"})]
    after["primary"]["watermark"] = [dict(state["primary"]["watermark"][0], seq=3)]
    state = validate_phase(binding, phase, phase_ids[0], state, after, "success", None)

    phase = phases[1]
    after = {"primary": dict(state["primary"]), "other": state["other"]}
    after["primary"] = dict(state["primary"])
    after["primary"]["inbox"] = [dict(item, delivery="queue") if item.get("id") == synthetic["id"] else item for item in state["primary"]["inbox"]]
    after["primary"]["events"] = state["primary"]["events"] + [event("session.inbox.delivery.changed.1", 4, {"sessionID": primary_id, "inboxID": synthetic["id"], "delivery": "queue"})]
    after["primary"]["watermark"] = [dict(state["primary"]["watermark"][0], seq=4)]
    state = validate_phase(binding, phase, phase_ids[1], state, after, "success", None)

    for index, phase_id, session_id, item_id in ((2, "CU-SAME", primary_id, synthetic["id"]), (3, "CU-FOREIGN", other_id, synthetic["id"])):
        phase = phases[index]
        state = validate_phase(binding, phase, phase_ids[index], state, state, "failure", error=(session_id, item_id))

    phase = phases[4]
    after = {"primary": dict(state["primary"]), "other": state["other"]}
    after["primary"] = dict(state["primary"])
    after["primary"]["inbox"] = [item for item in state["primary"]["inbox"] if item.get("id") != user["id"]]
    after["primary"]["events"] = state["primary"]["events"] + [event("session.inbox.cancelled.1", 5, {"sessionID": primary_id, "inboxID": user["id"]})]
    after["primary"]["watermark"] = [dict(state["primary"]["watermark"][0], seq=5)]
    state = validate_phase(binding, phase, phase_ids[4], state, after, "success", None)

    phase = phases[5]
    state = validate_phase(binding, phase, phase_ids[5], state, state, "failure", error=(primary_id, user["id"]))

    phase = phases[6]
    readmit_row = row(phase.get("after", {}).get("primary", {}), user["id"])
    if not isinstance(readmit_row, dict):
        fail("readmitted user row missing")
    readmit_result = {"id": user["id"], "sessionID": primary_id, "type": "user", "delivery": "queue", "payload": payload(readmit), "time": {"created": readmit_row.get("time_created")}}
    after = {"primary": dict(state["primary"]), "other": state["other"]}
    after["primary"] = dict(state["primary"])
    after["primary"]["inbox"] = state["primary"]["inbox"] + [{"id": user["id"], "session_id": primary_id, "type": readmit["type"], "delivery": "queue", "payload": payload(readmit), "enqueued_seq": 6, "time_created": phase["after"]["primary"]["inbox"][-1].get("time_created")}]
    after["primary"]["events"] = state["primary"]["events"] + [event("session.inbox.enqueued.1", 6, {"sessionID": primary_id, "inboxID": user["id"], "item": {"type": readmit["type"], "delivery": "queue", "payload": payload(readmit)}})]
    after["primary"]["watermark"] = [dict(state["primary"]["watermark"][0], seq=6)]
    state = validate_phase(binding, phase, phase_ids[6], state, after, "success", readmit_result)
    readmitted = row(state["primary"], user["id"])
    if not isinstance(readmitted, dict):
        fail("readmitted user row missing")
    same(readmitted.get("type"), "user", "readmitted user type")
    same(readmitted.get("delivery"), "queue", "readmitted user delivery")
    same(json_value(readmitted.get("payload"), "readmitted payload"), payload(readmit), "readmitted payload")
    same(readmitted.get("enqueued_seq"), 6, "readmitted enqueue sequence")
    same(readmitted.get("time_created"), state["primary"]["events"][6].get("created"), "readmitted event timestamp")

    phase = phases[7]
    after = {"primary": dict(state["primary"]), "other": state["other"]}
    after["primary"] = dict(state["primary"])
    after["primary"]["inbox"] = [item for item in state["primary"]["inbox"] if item.get("id") != synthetic["id"]]
    delivered_message = phase["after"]["primary"]["messages"][-1]
    after["primary"]["messages"] = state["primary"]["messages"] + [delivered_message]
    after["primary"]["events"] = state["primary"]["events"] + [event("session.inbox.delivered.1", 7, {"sessionID": primary_id, "inboxID": synthetic["id"]})]
    after["primary"]["watermark"] = [dict(state["primary"]["watermark"][0], seq=7)]
    state = validate_phase(binding, phase, phase_ids[7], state, after, "success", 1)
    same(len(state["primary"]["messages"]), 1, "delivered message count")
    same(len(state["primary"]["inbox"]), 1, "post-delivery pending count")
    delivered = state["primary"]["messages"][0]
    same(delivered.get("id"), synthetic["id"], "delivered row id")
    same(delivered.get("session_id"), primary_id, "delivered row session")
    same(delivered.get("type"), "synthetic", "delivered row type")
    same(delivered.get("seq"), 7, "delivered row sequence")
    same(delivered.get("time_created"), state["primary"]["events"][-1].get("created"), "delivered event timestamp")
    public_message = receipt.get("finalPublicMessages", [None])[0]
    same(delivered.get("time_created"), public_message.get("time", {}).get("created"), "public and SQL message timestamp")
    same(public_message.get("id"), synthetic["id"], "public delivered message id")
    same(public_message.get("type"), "synthetic", "public delivered message type")
    same(public_message.get("text"), synthetic["text"], "public delivered message text")
    same(public_message.get("description"), synthetic["description"], "public delivered message description")
    same(public_message.get("metadata"), synthetic["metadata"], "public delivered message metadata")
    same("sessionID" in public_message, False, "public message omits sessionID")
    message_data = json_value(delivered.get("data"), "delivered row data")
    expected_public_data = dict(public_message)
    expected_public_data.pop("id", None)
    expected_public_data.pop("type", None)
    same(message_data, expected_public_data, "public and SQL message data")

    phase = phases[8]
    state = validate_phase(binding, phase, phase_ids[8], state, state, "failure", error=(primary_id, synthetic["id"]))
    same(receipt.get("finalPublicMessages"), [public_message], "final public messages")
    same(receipt.get("wakes"), [{"sessionID": primary_id}], "wakes")
    same(receipt.get("resumes"), 0, "resumes")
    same([event_parts(item)[:2] for item in state["primary"]["events"]], [("session.created.1", 0), ("session.inbox.enqueued.1", 1), ("session.inbox.enqueued.1", 2), ("session.inbox.delivery.changed.1", 3), ("session.inbox.delivery.changed.1", 4), ("session.inbox.cancelled.1", 5), ("session.inbox.enqueued.1", 6), ("session.inbox.delivered.1", 7)], "final primary events")
    same(state["primary"]["watermark"][0].get("seq"), 7, "final primary watermark")
    same(state["other"], initial["other"], "final other unchanged")
    same(len(records), 2, "host-scope record count")
    for record in records:
        same(set(record), {"event", "pid", "at"}, "host-scope fields")
        same(record.get("pid"), process_pid, "host-scope pid")
        parse_time(record.get("at"))
    same([record.get("event") for record in records], ["before-app-disposal", "after-app-disposal"], "host-scope event order")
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
        cases_path = args.binding.parent / binding["casesBinding"]["path"].split("/")[-1]
        verify_file(cases_path, binding["casesBinding"]["sha256"], binding["casesBinding"]["bytes"], "cases")
        same(json.loads(cases_path.read_text()), binding["cases"], "bound cases")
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
                stderr_file.seek(0)
                timeout_stderr = stderr_file.read()
                report["observations"] = {"stdout": "omitted", "stderr": stderr_observation(timeout_stderr, env.get("OPENCODE_PASSWORD", "")), "exitCode": process.returncode, "reaped": True, "timedOut": True}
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
        receipts = public_receipts(stdout)
        records = public_host_scope(args.owned_root / "host-scope.jsonl")
        report["observations"] = {"stdout": "omitted", "stderr": stderr_observation(stderr, env.get("OPENCODE_PASSWORD", "")), "exitCode": process.returncode, "reaped": process.poll() is not None, "timedOut": False, "receiptCount": len(receipts), "hostScope": records}
        if receipts:
            report["observations"]["receipts"] = receipts
        if process.returncode != 0:
            fail("fixture exited nonzero")
        same(len(receipts), 1, "receipt count")
        report["observations"]["receipt"] = receipts[0]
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
        print("pending-mutation scenario failed; see owned result.json", file=sys.stderr)
        return 1
    print("pending-mutation scenario passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
