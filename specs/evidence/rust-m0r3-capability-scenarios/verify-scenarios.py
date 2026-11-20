#!/usr/bin/env python3
"""Verify or regenerate bounded scenarios from immutable accepted evidence."""
import argparse
from collections import Counter
from functools import cache
import hashlib
import json
from pathlib import Path
import runpy
import sys

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parents[2]
PINS = {'specs/rust-m0r2-capability-ownership-qualification.json': '2eedf030cb9033ec27b51744a39a291711db0dffca08bb91f23d3250acd375d7', 'specs/evidence/rust-m0r2-capability-ownership/projection.json': '76b636c504070d2df93e0e9e8fcedc7dd301d3497881565f6ef86d87c1f4a711', 'specs/evidence/rust-m0r2-capability-ownership/verify-ownership.py': '733bdbcf6c8a804091898f31797555d9c3709b7c7092f4eb511cdb8f2401fdb1', 'specs/rust-m0r5-cli-completeness-qualification.json': '4b6d8d373623351a5904c2d272e59b556507748416c0ff2ab3e4c9ef215f8cc7', 'specs/evidence/rust-m0r5-cli-completeness/projection.json': '563ca4215e6d82ea68f0155b8b8efa23fa5b092ddca53e84a1eb5a86a9955b82', 'specs/evidence/rust-m0r5-cli-completeness/verify-classification.py': 'd6bf8ee489659983b991c7f5995ea10d98e802c08681f6cd1c21a84274ed0710', 'specs/rust-m0r1-http-success-witness-qualification.json': 'b6b9120a9a270049726676b6fe819e18eead74ac00674cc353f6bc8f55fc38bb', 'specs/rust-m0r3-http-auth-cors-location-qualification.json': 'c9772e45443c941c8374ce2f4b77d08765f30cfbb24d0227f9a5f47a66d9634c', 'specs/rust-m0r4-cli-platform-applicability-qualification.json': '42b5f975df574b9ea4375de9d0507d4416110b0bce1de4de1b6e8719083ce3a1'}
OWNERSHIP = "specs/evidence/rust-m0r2-capability-ownership/projection.json"
IDENTITY = "specs/evidence/rust-m0r1-capability-identities/projection.json"
CLI = "specs/evidence/rust-m0r5-cli-completeness/projection.json"
MATRIX = "specs/rust-m0r1-cli-profile-matrix.json"
SUCCESS = "specs/evidence/rust-m0r1-http-success-witness/candidate1.json"
CATALOG = "specs/evidence/rust-m0r3-http-auth-cors-location/catalog.json"
NAMES = "acp api auth debug mcp mini models pair plugin reload run serve service session stats uninstall upgrade".split()
ERRORS = "api mini pair run serve stats upgrade".split()


@cache
def load(path):
    return json.loads((ROOT / path).read_bytes())


def resolve(value, pointer):
    if pointer == "":
        return value
    if not pointer.startswith("/"):
        raise ValueError("invalid JSON pointer")
    for token in pointer[1:].split("/"):
        key = token.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def artifact(path, expected=None):
    raw = (ROOT / path).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if expected is not None and sha != expected:
        raise ValueError("artifact digest mismatch: " + path)
    return {"path": path, "sha256": sha, "bytes": len(raw)}


def verify_refs(value):
    if isinstance(value, dict):
        if "path" in value and "sha256" in value:
            artifact(value["path"], value["sha256"])
            if "pointer" in value and value["path"].endswith(".json"):
                resolve(load(value["path"]), value["pointer"])
        for child in value.values():
            verify_refs(child)
    if isinstance(value, list):
        for child in value:
            verify_refs(child)


def ref(path, pointer=""):
    resolve(load(path), pointer)
    return {"path": path, "pointer": pointer}


def projection():
    sources = {path: artifact(path, sha) for path, sha in PINS.items()}
    for path in PINS:
        if path.endswith("qualification.json"):
            qualification = load(path)
            if qualification["status"] != "accepted":
                raise ValueError("unaccepted authority: " + path)
            if path == "specs/rust-m0r4-cli-platform-applicability-qualification.json" and qualification["task"] != "M0.30.r04":
                raise ValueError("platform applicability task mismatch")
    ownership = load(OWNERSHIP)
    verifier = runpy.run_path(str(ROOT / "specs/evidence/rust-m0r2-capability-ownership/verify-ownership.py"))
    if verifier["projection"]() != ownership:
        raise ValueError("ownership canonical mismatch")
    classifier = runpy.run_path(str(ROOT / "specs/evidence/rust-m0r5-cli-completeness/verify-classification.py"))
    cli = load(CLI)
    if classifier["build_projection"]() != cli:
        raise ValueError("CLI canonical mismatch")
    for path in ["specs/rust-m0r1-http-success-witness-qualification.json", "specs/rust-m0r3-http-auth-cors-location-qualification.json"]:
        verify_refs(load(path))
    manifest = load("specs/evidence/rust-m0r3-http-auth-cors-location/manifest.json")
    verify_refs(manifest)
    matrix = load(MATRIX)
    identity = load(IDENTITY)
    mappings = {}
    for name in NAMES:
        for facet, kind in [("scenario", "help"), ("errors", "parser_rejection")]:
            if facet == "errors" and name not in ERRORS:
                continue
            matches = [(i, case) for i, case in enumerate(matrix["cases"])
                       if case["status"] == "accepted" and case["coverage_kind"] == kind
                       and case["command_id"] == "cli:" + name
                       and case["operation"]["argv"]
                       and case["operation"]["argv"][0] == name
                       and (facet != "scenario" or case["operation"]["argv"] == [name, "--help"])]
            if not matches:
                raise ValueError("missing exact CLI witness: " + name + "::" + facet)
            mappings["cli:" + name + "::" + facet] = {
                "kind": "accepted-help" if facet == "scenario" else "accepted-parser-rejection",
                "witnesses": [{"matrix": ref(MATRIX, f"/cases/{i}"),
                               "classified": ref(CLI, f"/cells/{i}"),
                               "caseId": case["id"], "argv": case["operation"]["argv"],
                               "inputConditions": case["operation"]["input_conditions"],
                               "references": case["references"]} for i, case in matches],
                "limits": "Exact retained argv, input conditions, stdout/stderr/exit witness only; no handler, alias, root, parameter, platform or whole-facet promotion."}
    http = [o for o in ownership["operations"] if o["family"] == "http" and o["path"].endswith("#server.info GET /api/info")]
    if len(http) != 1 or load(SUCCESS)["operation"] != {"id": "server.info", "method": "GET", "path": "/api/info"}:
        raise ValueError("server.info identity mismatch")
    mappings[http[0]["id"] + "::scenario"] = {"kind": "accepted-http-success", "witness": ref(SUCCESS, "/observation"), "contract": ref(SUCCESS, "/contract"), "qualification": ref("specs/rust-m0r1-http-success-witness-qualification.json"), "limits": load(SUCCESS)["limits"]}
    catalog = load(CATALOG)
    errors = [(i, row) for i, row in enumerate(catalog["observations"]) if row["id"] in ["HC.N02", "HC.N03"]]
    if [(row["request"]["authMode"], row["response"]["status"]) for _, row in errors] != [("missing", 401), ("wrong", 401)]:
        raise ValueError("HTTP auth witness mismatch")
    mappings[http[0]["id"] + "::errors"] = {"kind": "accepted-http-auth-rejection", "witnesses": [ref(CATALOG, f"/observations/{i}") for i, _ in errors], "qualification": ref("specs/rust-m0r3-http-auth-cors-location-qualification.json"), "limits": "Only HC.N02/HC.N03 exact requests and responses under retained fixture conditions; no other HTTP operation or whole error facet qualification."}
    records = []
    missing = {"scenario": "reviewed public invocation with typed inputs and observable result", "errors": "public rejection inputs and exact observable error result", "lifecycle": "runtime start, restart and cleanup observations", "ordering": "runtime ordering observations across relevant boundaries", "side_effects": "runtime persisted/external effects and cleanup observations", "parameterized_return": "caller-supplied RPC request/response contract and representative typed result witnesses"}
    for assignment in ownership["assignments"]:
        original = resolve(identity, assignment["identityPointer"])
        operation = resolve(ownership, assignment["operationPointer"])
        row = {"id": assignment["id"], "facet": original["field"], "identity": ref(IDENTITY, assignment["identityPointer"]), "operation": ref(OWNERSHIP, assignment["operationPointer"]), "assignedOwner": ref(OWNERSHIP, operation["ownershipPointer"])}
        if row["id"] in mappings:
            row.update(disposition="bounded-public-scenario", mapping=mappings[row["id"]])
        else:
            category = ("caller-supplied-rpc-contract" if original["field"] == "parameterized_return" else
                        "ambiguous-historical-cli-token" if operation["family"] == "cli" and operation["id"][4:] not in NAMES else
                        "package-rule" if operation["family"] == "package" else
                        "platform-facet-unreconciled" if operation["family"] == "platform" else "exact-operation-facet")
            row.update(disposition="explicit-blocker", blocker={"category": category,
                "missingProof": f"For {operation['id']} facet {original['field']}: {missing[original['field']]} is not supplied by this bounded mapping.",
                "closureCondition": f"Assigned owner must bind accepted evidence for this exact operation and {original['field']} facet, with explicit inputs, expected outputs and limits; retain other facets independently."})
        if operation["family"] == "platform":
            row["blocker"]["platformApplicability"] = {
                "qualification": ref("specs/rust-m0r4-cli-platform-applicability-qualification.json"),
                "limits": "Active or deferred platform applicability is established separately by the accepted platform applicability evidence; this facet blocker does not classify a platform as deferred."}
        records.append(row)
    counts = dict(Counter(row["disposition"] for row in records))
    if len(records) != 4773 or counts != {"bounded-public-scenario": 26, "explicit-blocker": 4747}:
        raise ValueError("scenario disposition count mismatch")
    return {"schema_version": 1, "task": "M0.37.r03", "story": "1-112", "baseline": ownership["baseline"], "sources": sources,
            "records": records, "counts": {"records": 4773, **counts, "scenario": 18, "errors": 8},
            "enumeration_complete": False, "wholeFacetQualified": False, "nativeParity": False,
            "limits": "Bounded evidence reuse only. Blockers identify missing proof in this mapping, not absence of evidence throughout the repository. Archived statuses remain unchanged."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, default=DIRECTORY / "projection.json")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    try:
        expected = projection()
        if args.write:
            args.projection.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n")
        if load_path(args.projection) != expected:
            raise ValueError("projection differs from deterministic accepted scenario mapping")
    except (OSError, ValueError, KeyError, TypeError, IndexError, EOFError) as error:
        print("FAIL: " + str(error), file=sys.stderr)
        return 1
    print("OK: 4773 ordered identities; 26 bounded mappings (18 scenario, 8 errors); 4747 explicit blockers; accepted hashes and pointers verified")
    return 0


def load_path(path):
    return json.loads(path.read_bytes())


if __name__ == "__main__":
    sys.exit(main())
