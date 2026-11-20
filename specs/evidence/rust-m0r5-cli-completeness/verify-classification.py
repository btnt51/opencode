"""Build and verify the current-scope classification of the frozen CLI matrix."""

import argparse
from collections import Counter
from functools import cache
import gzip
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[3]
MATRIX = "specs/rust-m0r1-cli-profile-matrix.json"
MATRIX_HASH = "c216911b1cf0a6fdf69abb0dc0d3f26dd6a6d8db89ba186da1a97abc48c3a450"
AUTHORITIES = {
    "M0.30.r01": "rust-m0r1-command-reconciliation",
    "M0.30.r02": "rust-m0r1-option-reconciliation",
    "M0.30.r03": "rust-m0r1-combination-reconciliation",
    "M0.30.r04": "rust-m0r4-cli-platform-applicability",
    "M0.36.r04": "rust-m0r4-platform-availability",
}


def require(condition, description):
    if not condition:
        raise ValueError(description)


@cache
def identity(path):
    resolved = (ROOT / path).resolve()
    require(resolved.is_relative_to(ROOT), f"Artifact outside repository: {path}")
    raw = resolved.read_bytes()
    return {"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


@cache
def document(path, member=None):
    if member:
        with tarfile.open(ROOT / path) as archive:
            with archive.extractfile(member) as report:
                return json.load(report)
    if path.endswith(".gz"):
        with gzip.open(ROOT / path) as report:
            return json.load(report)
    return json.loads((ROOT / path).read_bytes())


def resolve(value, pointer):
    require(pointer.startswith("/"), f"Invalid JSON pointer: {pointer}")
    for token in pointer[1:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            require(token.isascii() and token.isdigit() and str(int(token)) == token,
                    f"Invalid array index in JSON pointer: {pointer}")
            value = value[int(token)]
        else:
            value = value[token]
    return value


def build_projection():
    require(identity(MATRIX)["sha256"] == MATRIX_HASH, "Frozen matrix checksum changed")
    matrix = document(MATRIX)
    catalog = {record["artifact"]: record for record in matrix["evidence_catalog"]}
    for path, record in catalog.items():
        require(identity(path)["sha256"] == record["sha256"], f"Catalog digest mismatch: {path}")

    authorities = {}
    platforms = {}
    for task, name in AUTHORITIES.items():
        path = f"specs/{name}-qualification.json"
        qualification = document(path)
        require(qualification["task"] == task and qualification["status"] == "accepted"
                and qualification["baseline"] == matrix["baseline_commit"],
                f"Qualification unavailable for {task}")
        authorities[task] = identity(path)
        if task in ("M0.30.r04", "M0.36.r04"):
            evidence = qualification["evidence"][0]
            require(identity(evidence["path"]) == evidence, f"Projection digest mismatch for {task}")
            platforms[task] = (evidence["path"], document(evidence["path"]))

    applicability_path, applicability = platforms["M0.30.r04"]
    availability_path, availability = platforms["M0.36.r04"]
    rows = availability["rows"]
    dispositions = Counter(row["availability"] for row in rows)
    require(len({row["tupleId"] for row in rows}) == len(rows) == 24, "Platform identity mismatch")
    require(dispositions == availability["counts"] == {
        "observed-available": 3,
        "observed-available-with-restriction": 1,
        "deferred-unqualified": 19,
        "separate-unqualified": 1,
    }, "Platform disposition mismatch")
    active = {row["tupleId"] for row in rows if row["scopeClass"] == "active-native"}
    require(active == {"B01", "B04", "N01", "D06"}, "Active tuple scope changed")
    require([row["tupleId"] for row in rows if row["availability"] == "separate-unqualified"] == ["W01"],
            "Managed tuple must remain separate")
    require([row["tupleId"] for row in rows if row["availability"] ==
             "observed-available-with-restriction" and row["restrictions"]] == ["B04"],
            "Expected B04 restriction is missing")

    targets = applicability["releaseTargets"]
    require({row["targetId"] for row in targets} == {row["id"] for row in matrix["release_targets"]}
            and len({row["tupleId"] for row in targets}) == len(targets) == 12,
            "Bun release target identity mismatch")
    availability_by_id = {row["tupleId"]: row["availability"] for row in rows}
    require(all(row["availability"] == availability_by_id[row["tupleId"]] for row in targets)
            and {row["tupleId"] for row in targets if row["availability"] != "deferred-unqualified"}
            == {"B01", "B04"}, "Bun target applicability mismatch")
    overlay = applicability["platformGap"]
    require(overlay["case"] == {**identity(MATRIX), "pointer": "/cases/967"}
            and overlay["availableWithRestriction"] == ["B04"]
            and set(overlay["activeBunTargets"]) ==
            {row["targetId"] for row in targets if row["tupleId"] in active}
            and overlay["deferredTargetCount"] == 10,
            "Platform overlay does not match the frozen gap and accepted targets")
    require(availability["currentArm64Complete"] and not availability["wholeInventorySupportAccepted"]
            and not applicability["wholeCliComplete"], "Qualification claims exceed current scope")

    artifact_pool = {}
    classifications = []

    def reference(path, pointer):
        member = catalog.get(path, {}).get("archive_member")
        if path not in artifact_pool:
            artifact_pool[path] = (len(artifact_pool), {**identity(path), "archiveMember": member})
        if pointer:
            resolve(document(path, member), pointer)
        return {"artifact": artifact_pool[path][0], "pointer": pointer}

    cases = matrix["cases"]
    kinds = Counter(case["coverage_kind"] for case in cases)
    require(len({case["id"] for case in cases}) == len(cases) == 969, "Matrix cell ID mismatch")
    require(kinds == {
        "handler_observation": 698, "parameter_residual": 121, "help": 46,
        "handler_residual": 45, "parser_rejection": 44, "cross_cutting_profile": 10,
        "framework_global": 5,
    }, "Matrix category count mismatch")
    require(Counter(case["status"] for case in cases) == {"accepted": 968, "missing": 1},
            "Unexpected matrix disposition counts")
    require(cases[967]["id"] == "profile:platforms" and cases[967]["status"] == "missing",
            "The only permitted overlay must classify the platform gap")

    retained_references = 0
    for index, case in enumerate(cases):
        if case["status"] == "accepted":
            disposition = "retained-accepted"
            refs = [
                reference(ref["artifact"], ref["pointer"])
                for key in ("references", "evidence_references")
                for ref in case.get(key, ())
            ]
            require(refs, f"Accepted cell without references: {case['id']}")
            retained_references += len(refs)
        else:
            disposition = "classified-current-scope-with-restriction"
            refs = [
                reference(authorities["M0.30.r04"]["path"], ""),
                reference(applicability_path, "/platformGap"),
                reference(authorities["M0.36.r04"]["path"], ""),
                reference(availability_path, "/rows"),
            ]
        classifications.append({
            "id": case["id"], "matrixPointer": f"/cases/{index}",
            "classification": disposition, "references": refs,
        })
    require(retained_references == 1834 and len(artifact_pool) == 89,
            "Retained reference or artifact count mismatch")
    return {
        "task": "M0.30.r05", "story": "1-065", "baseline": matrix["baseline_commit"],
        "matrix": identity(MATRIX), "authorities": authorities,
        "coverageKinds": dict(sorted(kinds.items())), "classifiedCells": len(classifications),
        "retainedReferences": retained_references, "platformDispositions": dict(sorted(dispositions.items())),
        "activeTuples": sorted(active), "activeBunTargets": overlay["activeBunTargets"],
        "restrictedTuples": ["B04"], "allCellsClassifiedForCurrentScope": True,
        "allPlatformRuntimeQualified": False, "wholeCliComplete": False,
        "cleanInstallQualified": False, "epicComplete": False,
        "artifacts": [record for _, record in artifact_pool.values()], "cells": classifications,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate the adjacent projection")
    options = parser.parse_args()
    projection = Path(__file__).with_name("projection.json")
    actual = json.dumps(build_projection(), ensure_ascii=False, indent=2) + "\n"
    if options.write:
        projection.write_text(actual, encoding="utf-8")
    require(projection.read_text(encoding="utf-8") == actual, "Projection differs from verified inputs")
    print("969 CLI cells classified, 1834 retained references verified, 24 platform dispositions preserved")


if __name__ == "__main__":
    main()
