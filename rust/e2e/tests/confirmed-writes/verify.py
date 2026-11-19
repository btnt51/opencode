#!/usr/bin/env python3
"""Validate the public confirmed TypeScript writes evidence package."""

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path


MANIFEST_REL = "specs/evidence/rust-m0r2-confirmed-writes/manifest.json"
REFERENCE_PATHS = {
    "specs/rust-m0r1-rollback-seed-qualification.json",
    "specs/evidence/rust-m0r1-rollback-seed/candidate.json",
    "specs/evidence/rust-m0r1-wal-backup/runtime-attempt2/result.json",
    "specs/evidence/rust-m0r3-wal-reconcile/result-attempt2.json",
}
SESSION_ID = "ses_e0c15a512ffeoipQ6O5FSmo2bj"
EVENTS = [
    ["evt_1f3ea5b46001bfBCVSqugOeKn4", "session.created.1", 0],
    ["evt_1f3ea5caf001IeNlDhSPmtJbHi", "session.renamed.1", 1],
]


class InvalidEvidence(Exception):
    pass


def require(condition, message):
    if not condition:
        raise InvalidEvidence(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": digest(data)}


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InvalidEvidence(f"invalid JSON input: {path.name}") from exc


def check_binding(root, binding):
    require(isinstance(binding, dict), "invalid reference binding")
    require(set(binding) == {"path", "sha256", "bytes"}, "invalid reference fields")
    require(isinstance(binding["path"], str), "invalid reference path")
    target = root / binding["path"]
    data = target.read_bytes()
    require(len(data) == binding["bytes"], f"byte length mismatch: {target.name}")
    require(digest(data) == binding["sha256"], f"SHA-256 mismatch: {target.name}")
    return data


def check_operations(manifest, candidate):
    operations = manifest.get("confirmedWrites")
    expected = candidate.get("operations")
    require(isinstance(operations, list) and len(operations) == 2, "expected two confirmed writes")
    require(operations == expected, "confirmed writes differ from seed candidate operations")
    require([op.get("id") for op in operations] == ["TS-CREATE", "TS-RENAME"], "writes missing or reordered")
    create, rename = operations
    require(create.get("method") == "POST" and create.get("path") == "/api/session", "create interface mismatch")
    require(rename.get("method") == "PATCH" and rename.get("path") == f"/api/session/{SESSION_ID}", "rename interface mismatch")
    require(create.get("title") == "WB initial" and rename.get("title") == "WB committed", "write title mismatch")
    for op, title in ((create, "WB initial"), (rename, "WB committed")):
        require(op.get("readback") == {"id": SESSION_ID, "title": title}, "readback mismatch")
        require(op.get("readbackReceipt", {}).get("status") == 200, "readback status mismatch")
        require(op["readbackReceipt"]["submittedAt"] <= op["readbackReceipt"]["completedAt"], "readback receipt time order")
    require(create.get("writeReceipt", {}).get("status") == 200, "create status mismatch")
    require(rename.get("writeReceipt", {}).get("status") == 204, "rename status mismatch")
    require(create["writeReceipt"]["submittedAt"] <= create["writeReceipt"]["completedAt"], "create receipt time order")
    require(create["writeReceipt"]["completedAt"] <= create["readbackReceipt"]["submittedAt"], "initial readback time order")
    require(create["readbackReceipt"]["completedAt"] <= rename["writeReceipt"]["submittedAt"], "rename time order")
    require(rename["writeReceipt"]["completedAt"] <= rename["readbackReceipt"]["submittedAt"], "final readback time order")
    require(rename["readbackReceipt"]["submittedAt"] <= rename["readbackReceipt"]["completedAt"], "final readback receipt time order")
    events = [[op.get("event", {}).get(key) for key in ("id", "type", "seq")] for op in operations]
    require(events == EVENTS, "event identities or order mismatch")
    require(manifest.get("sessionID") == SESSION_ID, "session identity mismatch")


def run(manifest_path, output_path):
    require(manifest_path.is_absolute() and output_path.is_absolute(), "manifest and output paths must be absolute")
    require(not output_path.exists(), "output path must be fresh")
    manifest = read_json(manifest_path)
    require(isinstance(manifest, dict), "manifest root must be a JSON object")
    root = manifest_path.parents[3]
    require(manifest_path == root / MANIFEST_REL, "unexpected manifest location")
    inputs = [manifest_path]
    require(manifest.get("schemaVersion") == 1, "schema version mismatch")
    require(manifest.get("task") == "M0.52.r02" and manifest.get("story") == "1-077", "task identity mismatch")
    require(manifest.get("baseline") == "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "baseline mismatch")

    refs = manifest.get("refs")
    require(isinstance(refs, list), "refs must be a list")
    require([ref.get("path") for ref in refs if isinstance(ref, dict)] and len(refs) == len(REFERENCE_PATHS), "reference count mismatch")
    require({ref.get("path") for ref in refs if isinstance(ref, dict)} == REFERENCE_PATHS, "reference paths mismatch")
    master = manifest.get("master", {})
    backup = manifest.get("afterWriteBackup", {})
    gzip_ref = backup.get("gzip", {})
    inputs.extend(root / ref["path"] for ref in refs)
    inputs.extend((root / master.get("path", ""), root / gzip_ref.get("path", "")))
    before = [identity(path) for path in inputs]
    require(len({item["path"] for item in before}) == len(before), "duplicate input identity")
    for ref in refs:
        check_binding(root, ref)

    qualification = read_json(root / "specs/rust-m0r1-rollback-seed-qualification.json")
    candidate = read_json(root / "specs/evidence/rust-m0r1-rollback-seed/candidate.json")
    reconciliation = read_json(root / "specs/evidence/rust-m0r3-wal-reconcile/result-attempt2.json")
    backup_result = read_json(root / "specs/evidence/rust-m0r1-wal-backup/runtime-attempt2/result.json")
    results = {}
    require(qualification.get("status") == "accepted", "seed qualification is not accepted")
    results["CW01"] = "passed"
    check_operations(manifest, candidate)
    require(backup_result.get("status") == "passed" and backup_result.get("sessionID") == SESSION_ID, "historical backup receipt identity mismatch")
    observed_operations = backup_result.get("observations", {}).get("operations", [])
    observed_by_name = {item.get("name"): item for item in observed_operations if isinstance(item, dict)}
    for name in ("create", "initial-get", "patch", "final-get"):
        require(name in observed_by_name, f"historical receipt operation missing: {name}")
        receipt = observed_by_name[name]
        require(receipt.get("submittedAt", float("inf")) <= receipt.get("completedAt", float("-inf")), f"historical receipt time order: {name}")
    require(observed_by_name["create"].get("status") == 200 and observed_by_name["patch"].get("status") == 204, "historical write statuses mismatch")
    require(observed_by_name["initial-get"].get("status") == 200 and observed_by_name["final-get"].get("status") == 200, "historical readback statuses mismatch")
    results["CW02"] = "passed"

    master_data = check_binding(root, master)
    gzip_data = check_binding(root, gzip_ref)
    raw = gzip.decompress(gzip_data)
    require(len(raw) == backup.get("rawBytes") and digest(raw) == backup.get("rawSHA256"), "decompressed backup identity mismatch")
    require(master == candidate.get("master"), "master binding differs from candidate")
    require(backup == {"gzip": candidate.get("afterWriteBackup", {}).get("gzip"), "rawBytes": candidate.get("afterWriteBackup", {}).get("rawBytes"), "rawSHA256": candidate.get("afterWriteBackup", {}).get("rawSHA256")}, "backup binding differs from candidate")
    results["CW03"] = "passed"

    require(manifest.get("expectedFinalReadback") == {"id": SESSION_ID, "title": "WB committed"}, "final readback mismatch")
    observations = reconciliation.get("observations", {})
    require(observations.get("masterRows") == 56 and observations.get("masterTables") == 25, "preserved master counts mismatch")
    require(observations.get("captureSessionID") == SESSION_ID, "reconciliation session mismatch")
    require(observations.get("eventIDs") == [event[0] for event in EVENTS], "reconciled event IDs mismatch")
    require(observations.get("eventOrder") == [event[1] for event in EVENTS], "reconciled event order mismatch")
    require(reconciliation.get("status") == "passed", "reconciliation receipt did not pass")
    require(manifest.get("scope", {}).get("preservedMasterRows") == 56 and manifest.get("scope", {}).get("preservedMasterTables") == 25, "scope counts mismatch")
    results["CW04"] = "passed"

    scope = manifest.get("scope")
    require(isinstance(scope, dict), "scope must be a JSON object")
    require(scope.get("uncaptured") == "Newly generated event identities were verified in the after-write backup. Equality with pre-backup event identities was not captured.", "uncaptured event identity scope mismatch")
    require(bool(scope.get("included")) and bool(scope.get("separateEffects")), "scope claims missing")
    provenance = manifest.get("provenance", {})
    required_claims = {"confirmedWrites", "afterWriteBackup", "expectedFinalReadback", "trajectoryAndSourceInvariants"}
    require(set(provenance) == required_claims, "provenance claims mismatch")
    require(all(isinstance(item, dict) and item.get("classification") and item.get("refs") and set(item["refs"]).issubset(REFERENCE_PATHS) for item in provenance.values()), "claim provenance incomplete or out of scope")
    downstream = manifest.get("downstream", {})
    require(set(downstream) == {"M0.52.r03", "M0.52.r04", "M7"}, "downstream scope missing")
    require("Rust reverse export remains" in downstream["M7"], "Rust reverse export boundary mismatch")
    require(manifest.get("newOriginalExecutions") == 0, "unexpected Original execution")
    require(manifest.get("parentAccepted") is False and manifest.get("epicComplete") is False, "acceptance scope mismatch")
    require(candidate.get("newOriginalInvocations") == 0, "seed candidate reports Original invocation")
    results["CW05"] = "passed"

    after = [identity(path) for path in inputs]
    require(before == after, "input identities changed during verification")
    results["CW06"] = "passed"
    output = {"status": "passed", "requirements": results, "inputIdentities": {"before": before, "after": after}}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(output, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        run(args.manifest, args.output)
    except (InvalidEvidence, OSError, EOFError, gzip.BadGzipFile, KeyError, TypeError, ValueError, AttributeError) as exc:
        result = {"status": "failed", "error": str(exc), "requirements": {}}
        if args.output.is_absolute() and not args.output.exists():
            try:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                with args.output.open("x", encoding="utf-8") as stream:
                    stream.write(json.dumps(result, sort_keys=True) + "\n")
            except OSError:
                pass
        print(json.dumps(result, sort_keys=True), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
