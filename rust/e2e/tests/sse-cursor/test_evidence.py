#!/usr/bin/env python3
"""Validate the public, hash-bound SSE cursor evidence bundle."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


EXPECTED_CONTRACTS = [
    "SC01.SURFACES",
    "SC02.OMITTED",
    "SC02.EXCLUSIVE",
    "SC02.ASCENDING",
    "SC03.WATERMARK",
    "SC03.AT_OR_BEYOND",
    "SC03.EMPTY",
    "SC03.GAPS",
    "SC04.WIRE_IDENTITY",
]
EXPECTED_EXCLUSIONS = [
    "replay-to-live",
    "unicode/framing-bytes",
    "reconnect/cancellation/backpressure",
    "retry reconciliation",
]
REF_KEYS = {"path", "sha256"}


class CheckFailure(Exception):
    def __init__(self, case, field):
        self.case = case
        self.field = field


def require(condition, case, field):
    if not condition:
        raise CheckFailure(case, field)


def load_json(path, case, field):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise CheckFailure(case, field) from None


def valid_ref(ref, case, field):
    require(isinstance(ref, dict) and set(ref) == REF_KEYS, case, field + ".shape")
    require(isinstance(ref["path"], str) and ref["path"] and not Path(ref["path"]).is_absolute(), case, field + ".path")
    require(isinstance(ref["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]), case, field + ".sha256")


def verify_hash(root, ref, case, field):
    valid_ref(ref, case, field)
    path = (root / ref["path"]).resolve()
    require(path.is_relative_to(root), case, field + ".path")
    try:
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        raise CheckFailure(case, field + ".read") from None
    require(actual == ref["sha256"], case, field + ".sha256")
    return path


def resolve_pointer(value, pointer, case, field):
    require(isinstance(pointer, str) and (pointer == "" or pointer.startswith("/")), case, field + ".selector")
    current = value
    for raw in pointer.split("/")[1:]:
        key = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            require(key.isdigit(), case, field + ".selector")
            index = int(key)
            require(index < len(current), case, field + ".selector")
            current = current[index]
            continue
        require(isinstance(current, dict) and key in current, case, field + ".selector")
        current = current[key]
    return current


def run(manifest_path, report_path):
    root = Path(__file__).resolve().parents[4]
    manifest_path = manifest_path.resolve()
    require(manifest_path.is_relative_to(root), "MANIFEST", "path")
    manifest = load_json(manifest_path, "MANIFEST", "json")
    require(isinstance(manifest, dict) and manifest.get("version") == 1 and manifest.get("task") == "M0.39.r01", "MANIFEST", "identity")
    require(set(manifest) == {"version", "task", "documents", "hashOnly"}, "MANIFEST", "shape")
    documents = manifest.get("documents")
    expected_names = {"candidate", "expectations", "sourceAnchors", "qualification", "verification", "runtime", "binding", "namespace", "parent", "launch", "scope"}
    require(isinstance(documents, dict) and set(documents) == expected_names, "MANIFEST", "documents")
    require(isinstance(manifest.get("hashOnly"), list), "MANIFEST", "hashOnly")

    decoded = {}
    for name, ref in documents.items():
        path = verify_hash(root, ref, "MANIFEST", "documents." + name)
        decoded[name] = load_json(path, "MANIFEST", "documents." + name + ".json")
    for index, ref in enumerate(manifest["hashOnly"]):
        verify_hash(root, ref, "MANIFEST", "hashOnly." + str(index))

    candidate = decoded["candidate"]
    expectations = decoded["expectations"]
    require(candidate.get("task") == "M0.39.r01", "SC01", "candidate.task")
    require(candidate.get("baseline") == expectations.get("baseline") == "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "SC01", "baseline")
    require(candidate.get("newOriginalRuns") == 0, "SC01", "newOriginalRuns")
    require(candidate.get("excludedRuntimeClaims") == EXPECTED_EXCLUSIONS, "SC06", "excludedRuntimeClaims")

    routes = candidate.get("routes")
    require(isinstance(routes, list) and len(routes) == 2 and expectations.get("routeCount") == 2, "SC01", "routes.count")
    durable, volatile = routes
    require(durable == {
        "id": "session.log",
        "method": "GET",
        "path": "/api/experimental/session/:sessionID/log",
        "delivery": "durable",
        "query": {
            "after": {"optional": True, "type": "nonnegative-integer"},
            "follow": {"optional": True, "type": "boolean"},
        },
    }, "SC01", "routes.sessionLog")
    require(volatile == {
        "id": "event.subscribe",
        "method": "GET",
        "path": "/api/event",
        "delivery": "volatile",
        "query": {},
    }, "SC01", "routes.event")
    contracts = candidate.get("contracts")
    require(isinstance(contracts, list) and [item.get("id") for item in contracts] == EXPECTED_CONTRACTS, "SC01", "contracts.ids")
    require(all(item.get("classification") == "K" for item in contracts), "SC01", "contracts.classification")
    require(expectations.get("contractIDs") == EXPECTED_CONTRACTS, "SC01", "expectations.contractIDs")

    expected_rules = {
        "SC01.SURFACES": "Two pinned public SSE endpoints; only session.log declares replay query.",
        "SC02.OMITTED": "Omitted after starts before sequence zero. Omitted follow selects snapshot replay.",
        "SC02.EXCLUSIVE": "Records have sequence strictly greater than the cursor.",
        "SC02.ASCENDING": "Rows use ascending aggregate sequence independent of timestamps.",
        "SC03.WATERMARK": "One log.synced marker records the captured aggregate sequence watermark.",
        "SC03.AT_OR_BEYOND": "No replay rows at or beyond the watermark; the captured watermark is still emitted.",
        "SC03.EMPTY": "An empty aggregate log emits log.synced without seq.",
        "SC03.GAPS": "Unrecognized durable payload types may leave visible sequence gaps.",
        "SC04.WIRE_IDENTITY": "Data-coded SSE uses event message without an SSE id. Application JSON id and durable.seq remain separate.",
    }
    require({item.get("id"): item.get("rule") for item in contracts} == expected_rules, "SC01", "contracts.rules")
    require(expectations.get("nativeClaims") == ["SC05.REPLAY", "SC05.EXCLUSIVE"], "SC05", "nativeClaims")

    expected_literals = {
        "appVersion": "2.0.16",
        "schemaCase": "current:20260923013825_project_time_active",
        "sessionID": "ses_sf_v2",
        "sequences": [3, 4],
        "ids": ["evt_fixture_order_3", "evt_fixture_order_4"],
        "timestamps": [130, 120],
        "eventType": "session.renamed",
        "synced": {"type": "log.synced", "aggregateID": "ses_sf_v2", "seq": 4},
        "snapshotPath": "/api/experimental/session/ses_sf_v2/log?follow=false",
        "cursorPath": "/api/experimental/session/ses_sf_v2/log?after=3&follow=false",
        "processes": 2,
    }
    for key, expected in expected_literals.items():
        require(expectations.get(key) == expected, "SC05", "expectations." + key)

    require(candidate.get("observations") == [
        {"id": "SC05.REPLAY", "classification": "N", "selector": "/phases/restart/ordered", "query": "?follow=false"},
        {"id": "SC05.EXCLUSIVE", "classification": "N", "selector": "/phases/restart/after", "query": "?after=3&follow=false"},
    ], "SC05", "observations")
    runtime = decoded["runtime"]
    ordered = resolve_pointer(runtime, candidate["observations"][0]["selector"], "SC05", "ordered.selector")
    after = resolve_pointer(runtime, candidate["observations"][1]["selector"], "SC05", "after.selector")
    require([row.get("durable", {}).get("seq") for row in ordered[:-1]] == [3, 4], "SC05", "ordered.sequences")
    require([row.get("created") for row in ordered[:-1]] == [130, 120], "SC05", "ordered.timestamps")
    require([row.get("id") for row in ordered[:-1]] == expectations["ids"], "SC05", "ordered.ids")
    require(all(row.get("type") == "session.renamed" for row in ordered[:-1]), "SC05", "ordered.eventType")
    require(ordered[-1] == expectations["synced"], "SC05", "ordered.watermark")
    require([row.get("durable", {}).get("seq") for row in after[:-1]] == [4], "SC05", "after.sequences")
    require([row.get("id") for row in after[:-1]] == ["evt_fixture_order_4"], "SC05", "after.ids")
    require(after[-1] == expectations["synced"], "SC05", "after.watermark")
    require(runtime.get("status") == "passed" and runtime.get("task") == "M0.49.r02", "SC05", "runtime.status")
    require(runtime.get("caseID") == expectations["schemaCase"], "SC05", "runtime.caseID")

    binding = decoded["binding"]
    require(binding.get("baseline") == expectations["baseline"], "SC05", "binding.baseline")
    require(binding.get("applicationVersion") == expectations["appVersion"], "SC05", "binding.applicationVersion")
    require(binding.get("caseID") == expectations["schemaCase"] and binding.get("sessionID") == expectations["sessionID"], "SC05", "binding.caseSession")
    require(binding.get("paths", {}).get("first") == expectations["snapshotPath"], "SC05", "binding.snapshotPath")
    require(binding.get("paths", {}).get("second") == expectations["cursorPath"], "SC05", "binding.cursorPath")
    require(binding.get("watermark") == 4, "SC05", "binding.watermark")
    require(decoded["qualification"].get("runtime_scope") == "Application migration and persisted event reads were executed for the named modern derivative only.", "SC06", "qualification.runtime_scope")
    require(decoded["qualification"].get("verification") == manifest["documents"]["verification"], "SC06", "qualification.verification")
    verification = decoded["verification"]
    for name in ("runtime", "binding", "parent", "scope", "namespace"):
        require(verification.get(name) == manifest["documents"][name], "SC06", "verification." + name)
    require(verification.get("launch") == {"path": "specs/evidence/rust-m0r2-fixture-order/runtime-attempt3/launch-intent.json", "sha256": "a82b0c2b2170fe6ce98ae78510af8c11c28cce9d74505d3e20d4a647738f9a36"}, "SC06", "verification.launch")
    require(verification.get("bindingVerification") == "PASS" and verification.get("runtimeSelectedCase") == expectations["schemaCase"], "SC06", "verification.binding")

    processes = runtime.get("processes")
    require(isinstance(processes, list) and len(processes) == expectations["processes"], "SC06", "runtime.processes.count")
    require(all(p.get("exit") == 0 and p.get("reaped") is True and p.get("portClosed") is True for p in processes), "SC06", "runtime.processes.lifecycle")
    parent = decoded["parent"]
    require(parent.get("child", {}).get("exitCode") == 0 and parent.get("child", {}).get("reaped") is True, "SC06", "parent.child")
    require(parent.get("rootCleanup", {}).get("removed") is True, "SC06", "parent.rootCleanup")
    require(decoded["launch"].get("exit_code") == 0, "SC06", "launch.exit_code")
    require(decoded["namespace"].get("link_address_acceptance") is True and decoded["namespace"].get("route_acceptance") is True, "SC06", "namespace.acceptance")
    scope = decoded["scope"]
    require(scope.get("signalsSent") == [] and scope.get("error") is None, "SC06", "scope.watch")

    report = {"overall": "PASS", "cases": [{"id": f"SC{i:02d}", "status": "PASS"} for i in range(1, 7)]}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, separators=(",", ":")) + "\n", encoding="utf-8")
    print("PASS SC01 SC02 SC03 SC04 SC05 SC06")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    try:
        run(args.manifest, args.report)
    except CheckFailure as failure:
        report = {
            "overall": "FAIL",
            "cases": [{"id": failure.case, "status": "FAIL", "field": failure.field}],
        }
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"FAIL {failure.case} {failure.field}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
