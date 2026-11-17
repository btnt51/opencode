#!/usr/bin/env python3
"""Validate a public initial-discovery closeout JSON against its frozen oracle."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


REQUIREMENTS = ("CL01", "CL02", "CL03", "CL04", "CL05", "CL06")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
STATUSES = {"covered_N", "covered_K", "covered_K_N", "owned_elsewhere"}
CLASSIFICATIONS = {"source", "literal", "composed", "owned"}


class Invalid(ValueError):
    pass


def keys(value, expected, where):
    if not isinstance(value, dict):
        raise Invalid(f"{where} must be an object")
    missing = expected - value.keys()
    unknown = value.keys() - expected
    if missing or unknown:
        raise Invalid(f"{where} keys invalid; missing={sorted(missing)}, unknown={sorted(unknown)}")


def string(value, where):
    if not isinstance(value, str):
        raise Invalid(f"{where} must be a string")


def positive(value, where):
    if type(value) is not int or value <= 0:
        raise Invalid(f"{where} must be a positive integer")


def string_array(value, where, unique=True):
    if not isinstance(value, list):
        raise Invalid(f"{where} must be an array")
    for item in value:
        string(item, where)
    if unique and len(value) != len(set(value)):
        raise Invalid(f"{where} contains duplicates")


def identified(records, field, where):
    if not isinstance(records, list):
        raise Invalid(f"{where} must be an array")
    ids = []
    for i, record in enumerate(records):
        if not isinstance(record, dict) or field not in record:
            raise Invalid(f"{where}[{i}] must have {field}")
        string(record[field], f"{where}[{i}].{field}")
        ids.append(record[field])
    if len(ids) != len(set(ids)):
        raise Invalid(f"{where} contains duplicate {field}")


def validate_schema(obj, candidate):
    if not isinstance(obj, dict):
        raise Invalid("document must be an object")
    common = {"schemaVersion", "baseline", "authorities", "historicalCoverage", "broaderOwners", "applicability", "counts"}
    expected = common | ({"task", "claims", "newOriginalRuns", "whole_r02_accepted", "whole_M032_accepted", "whole_epic_accepted"} if candidate else {"expectedClaims"})
    keys(obj, expected, "document")
    if type(obj["schemaVersion"]) is not int or obj["schemaVersion"] != 1:
        raise Invalid("schemaVersion must be 1")
    string(obj["baseline"], "baseline")
    if candidate and obj["task"] != "M0.32.r02.closeout":
        raise Invalid("task must be M0.32.r02.closeout")
    claims_key = "claims" if candidate else "expectedClaims"
    for name, field, items, keys_expected in (
        ("authorities", "id", obj["authorities"], {"id", "path", "sha256", "baseline", "accepted", "acceptanceAttempt", "references"}),
        (claims_key, "id", obj[claims_key], {"id", "status", "owner", "limits", "classification", "bindings"}),
        ("broaderOwners", "id", obj["broaderOwners"], {"id", "owner"}),
    ):
        identified(items, field, name)
        for i, item in enumerate(items):
            keys(item, keys_expected, f"{name}[{i}]")
    for i, auth in enumerate(obj["authorities"]):
        string(auth["path"], f"authorities[{i}].path")
        if not isinstance(auth["sha256"], str) or not HEX64.fullmatch(auth["sha256"]):
            raise Invalid(f"authorities[{i}].sha256 must be lowercase SHA-256 hex")
        string(auth["baseline"], f"authorities[{i}].baseline")
        if auth["accepted"] is not True:
            raise Invalid(f"authorities[{i}].accepted must be true")
        positive(auth["acceptanceAttempt"], f"authorities[{i}].acceptanceAttempt")
        identified(auth["references"], "id", f"authorities[{i}].references")
        for j, ref in enumerate(auth["references"]):
            where = f"authorities[{i}].references[{j}]"
            keys(ref, {"id", "kind", "scope", "classification", "runtimeAttempts", "caseIDs"}, where)
            string(ref["scope"], where + ".scope")
            if not isinstance(ref["kind"], str) or ref["kind"] not in {"K", "N"} or not isinstance(ref["classification"], str) or ref["classification"] not in {"source", "literal", "composed"}:
                raise Invalid(where + " has invalid kind or classification")
            if not isinstance(ref["runtimeAttempts"], list):
                raise Invalid(where + ".runtimeAttempts must be an array")
            for attempt in ref["runtimeAttempts"]:
                positive(attempt, where + ".runtimeAttempts")
            if len(ref["runtimeAttempts"]) != len(set(ref["runtimeAttempts"])):
                raise Invalid(where + ".runtimeAttempts contains duplicates")
            string_array(ref["caseIDs"], where + ".caseIDs")
            if ref["kind"] == "K" and (ref["runtimeAttempts"] or ref["caseIDs"]):
                raise Invalid(where + " K reference must have empty runtimeAttempts and caseIDs")
            if ref["kind"] == "N" and (not ref["runtimeAttempts"] or not ref["caseIDs"]):
                raise Invalid(where + " N reference must have runtimeAttempts and caseIDs")
            ref["runtimeAttempts"].sort()
            ref["caseIDs"].sort()
    for i, claim in enumerate(obj[claims_key]):
        where = f"{claims_key}[{i}]"
        for field in ("owner", "limits"):
            string(claim[field], where + "." + field)
        if not isinstance(claim["status"], str) or claim["status"] not in STATUSES or not isinstance(claim["classification"], str) or claim["classification"] not in CLASSIFICATIONS:
            raise Invalid(where + " has invalid status or classification")
        if not isinstance(claim["bindings"], list):
            raise Invalid(where + ".bindings must be an array")
        binding_ids = []
        for j, binding in enumerate(claim["bindings"]):
            keys(binding, {"authorityID", "referenceID"}, f"{where}.bindings[{j}]")
            string(binding["authorityID"], where + ".bindings.authorityID")
            string(binding["referenceID"], where + ".bindings.referenceID")
            binding_ids.append((binding["authorityID"], binding["referenceID"]))
        if len(binding_ids) != len(set(binding_ids)):
            raise Invalid(where + ".bindings contains duplicates")
    coverage = obj["historicalCoverage"]
    keys(coverage, {"path", "sha256"}, "historicalCoverage")
    string(coverage["path"], "historicalCoverage.path")
    if not isinstance(coverage["sha256"], str) or not HEX64.fullmatch(coverage["sha256"]):
        raise Invalid("historicalCoverage.sha256 must be lowercase SHA-256 hex")
    keys(obj["applicability"], {"namespaces", "providerIDs", "paths", "boundaries", "pluginDeclarations"}, "applicability")
    for name, value in obj["applicability"].items():
        positive(value, "applicability." + name)
    counts = obj["counts"]
    keys(counts, {"M0", "parents", "CLI_matrix"}, "counts")
    string(counts["M0"], "counts.M0")
    string(counts["CLI_matrix"], "counts.CLI_matrix")
    keys(counts["parents"], {"accepted", "partial", "open"}, "counts.parents")
    for name, value in counts["parents"].items():
        positive(value, "counts.parents." + name)
    if candidate:
        if type(obj["newOriginalRuns"]) is not int or obj["newOriginalRuns"] < 0:
            raise Invalid("newOriginalRuns must be a nonnegative integer")
        for name in ("whole_r02_accepted", "whole_M032_accepted", "whole_epic_accepted"):
            if type(obj[name]) is not bool:
                raise Invalid(name + " must be boolean")


def canonical_records(items):
    normalized = []
    for item in items:
        item = dict(item)
        if "references" in item:
            item["references"] = sorted(item["references"], key=lambda ref: ref["id"])
        if "bindings" in item:
            item["bindings"] = sorted(item["bindings"], key=lambda binding: (binding["authorityID"], binding["referenceID"]))
        normalized.append(json.dumps(item, sort_keys=True, separators=(",", ":")))
    return sorted(normalized)


def check(errors, condition, message):
    if not condition:
        errors.append(message)


def compare_records(left, right):
    return canonical_records(left) == canonical_records(right)


def run_checks(candidate, oracle):
    checks = {name: [] for name in REQUIREMENTS}
    a, o = candidate, oracle
    check(checks["CL01"], len(a["authorities"]) == 12 and compare_records(a["authorities"], o["authorities"]), "authority cards differ from the twelve accepted oracle cards")
    check(checks["CL02"], len(a["claims"]) == 18 and compare_records(a["claims"], o["expectedClaims"]), "claim projection differs from the eighteen oracle claims")
    # Keep reference sets and composed/literal rules explicit and attributable.
    reference_index = {auth["id"]: {ref["id"]: ref for ref in auth["references"]} for auth in o["authorities"]}
    for claim in a["claims"]:
        allowed = set()
        for binding in claim["bindings"]:
            ref = reference_index.get(binding["authorityID"], {}).get(binding["referenceID"])
            check(checks["CL03"], ref is not None, f"{claim['id']}: unknown binding {binding['authorityID']}:{binding['referenceID']}")
            if ref is not None:
                allowed.add((binding["authorityID"], binding["referenceID"]))
                check(checks["CL03"], ref["kind"] == "N" or (not ref["runtimeAttempts"] and not ref["caseIDs"]), f"{claim['id']}: invalid runtime origin for K reference")
                check(checks["CL03"], not (ref["classification"] == "composed" and claim["classification"] == "literal"), f"{claim['id']}: composed reference cannot be relabeled literal")
        expected_claim = next((x for x in o["expectedClaims"] if x["id"] == claim["id"]), None)
        check(checks["CL03"], expected_claim is not None and compare_records(claim["bindings"], expected_claim["bindings"]), f"{claim['id']}: bindings do not match the permitted exact set")
        if expected_claim:
            check(checks["CL03"], claim["classification"] == expected_claim["classification"], f"{claim['id']}: classification differs from oracle")
    check(checks["CL04"], len(a["broaderOwners"]) == 20 and compare_records(a["broaderOwners"], o["broaderOwners"]), "broader owner set differs from the twenty oracle owners")
    check(checks["CL04"], a["applicability"] == o["applicability"] and a["counts"] == o["counts"], "applicability or aggregate counts differ from oracle")
    check(checks["CL05"], a["whole_r02_accepted"] is True and a["whole_M032_accepted"] is False and a["whole_epic_accepted"] is False, "whole-scope acceptance flags are invalid")
    check(checks["CL05"], a["newOriginalRuns"] == 0, "newOriginalRuns must be zero")
    check(checks["CL05"], a["baseline"] == o["baseline"] and a["historicalCoverage"] == o["historicalCoverage"], "baseline or historical coverage differs from oracle")
    check(checks["CL06"], a["schemaVersion"] == o["schemaVersion"] == 1, "schema version is invalid")
    return [{"requirement": req, "pass": not checks[req], "errors": checks[req]} for req in REQUIREMENTS]


def digest(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise Invalid(f"unable to read valid JSON: {exc.__class__.__name__}") from None


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--oracle", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    report = {"schemaVersion": 1, "verdict": "FAIL", "inputHashes": {"candidate": digest(args.input), "oracle": digest(args.oracle)}, "checks": []}
    try:
        candidate = read_json(args.input)
        oracle = read_json(args.oracle)
        validate_schema(candidate, True)
        validate_schema(oracle, False)
        report["checks"] = run_checks(candidate, oracle)
        report["verdict"] = "PASS" if all(item["pass"] for item in report["checks"]) else "FAIL"
    except Invalid as exc:
        report["checks"] = [{"requirement": req, "pass": False, "errors": [str(exc)] if req == "CL06" else []} for req in REQUIREMENTS]
    Path(args.output).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
