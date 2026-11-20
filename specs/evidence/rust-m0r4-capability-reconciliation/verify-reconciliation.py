"""Reconcile accepted capability projections against their exact shared registry."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
QUALIFICATIONS = {
    "M0.37.r01": "specs/rust-m0r1-capability-identities-qualification.json",
    "M0.37.r02": "specs/rust-m0r2-capability-ownership-qualification.json",
    "M0.37.r03": "specs/rust-m0r3-capability-scenarios-qualification.json",
}
ARCHIVE = "specs/evidence/rust-m0r1-capability-identities/source.json.gz"


def require(condition, description):
    if not condition:
        raise ValueError(description)


def reference(path):
    raw = (ROOT / path).read_bytes()
    return {"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    return json.loads((ROOT / path).read_bytes())


def resolve(document, pointer):
    require(pointer.startswith("/"), f"Invalid pointer {pointer}")
    for part in pointer[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        document = document[int(part)] if isinstance(document, list) else document[part]
    return document


def reconcile():
    sources = {}
    projections = {}
    for task, path in QUALIFICATIONS.items():
        qualification = read(path)
        require(qualification["task"] == task and qualification["status"] == "accepted",
                f"Unaccepted prerequisite {task}")
        evidence = qualification["evidence"][0]
        require(reference(evidence["path"]) == evidence, f"Digest mismatch for {task}")
        sources[task] = {"qualification": reference(path), "projection": evidence}
        projections[task] = read(evidence["path"])

    identities, ownership, scenarios = projections.values()
    raw = gzip.decompress((ROOT / ARCHIVE).read_bytes())
    require(hashlib.sha256(raw).hexdigest() == identities["source"]["sha256"], "Registry checksum mismatch")
    registry = json.loads(raw)
    baseline = registry["baseline"]["commit"]
    require(all(p["baseline"] == baseline and p["enumeration_complete"] is False for p in projections.values()),
            "Unexpected baseline or enumeration state")

    features = registry["features"]
    operations = ownership["operations"]
    require(len(features) == len(operations) == 954, "Operation count mismatch")
    for feature, operation in zip(features, operations):
        keys = ("id", "family", "path", "kind", "signatures", "owner")
        require(all(operation[k] == feature[k] for k in keys), f"Operation differs: {feature['id']}")
        rule = resolve(ownership, operation["ownershipPointer"])
        require(bool(rule["phases"]) and bool(rule["currentOwner"]) and bool(rule["targetOwner"]),
                f"Ownership absent: {feature['id']}")
        if feature["family"] == "package":
            require(rule["packageDeclaration"] == feature["source"], f"Package differs: {feature['id']}")

    archived = registry["unresolved"]
    identity_rows = identities["records"]
    assignments = ownership["assignments"]
    dispositions = scenarios["records"]
    require(len(archived) == len(identity_rows) == len(assignments) == len(dispositions) == 4773,
            "Record count mismatch")
    require(len({row["id"] for row in dispositions}) == 4773, "Duplicate stable identity")
    expected_source_paths = {
        "identity": sources["M0.37.r01"]["projection"]["path"],
        "operation": sources["M0.37.r02"]["projection"]["path"],
        "assignedOwner": sources["M0.37.r02"]["projection"]["path"],
    }

    for index, (source, identity, assignment, row) in enumerate(
        zip(archived, identity_rows, assignments, dispositions)
    ):
        expected_id = source["feature_id"] + "::" + source["field"]
        require(identity["id"] == assignment["id"] == row["id"] == expected_id
                and row["facet"] == source["field"]
                and all(identity[k] == value for k, value in source.items()), f"Identity differs at {index}")
        require(identity["sourcePointer"] == f"/unresolved/{index}"
                and assignment["identityPointer"] == f"/records/{index}", f"Source link differs at {index}")
        require(resolve(registry, identity["featurePointer"])["id"] == source["feature_id"],
                f"Registry parent differs at {index}")
        operation = resolve(ownership, assignment["operationPointer"])
        require(operation["id"] == source["feature_id"]
                and row["identity"]["pointer"] == assignment["identityPointer"]
                and row["operation"]["pointer"] == assignment["operationPointer"]
                and row["assignedOwner"]["pointer"] == operation["ownershipPointer"]
                and all(row[k]["path"] == path for k, path in expected_source_paths.items()),
                f"Cross-projection link differs at {index}")
        if row["disposition"] == "explicit-blocker":
            blocker = row["blocker"]
            require(expected_id.split("::", 1)[0] in blocker["missingProof"] and blocker["closureCondition"],
                    f"Blocker lacks exact operation at {index}")
        else:
            require(row["disposition"] == "bounded-public-scenario" and row["mapping"]["limits"],
                    f"Unbounded or unknown disposition at {index}")

    counts = Counter(r["disposition"] for r in dispositions)
    mapped = Counter(r["facet"] for r in dispositions if r["disposition"] == "bounded-public-scenario")
    reasons = Counter(r["blocker"]["category"] for r in dispositions if r["disposition"] == "explicit-blocker")
    require(counts == {"bounded-public-scenario": 26, "explicit-blocker": 4747}
            and mapped == {"scenario": 18, "errors": 8}
            and reasons["caller-supplied-rpc-contract"] == 3
            and reasons["platform-facet-unreconciled"] == 60
            and len(ownership["ownership"]["packages"]) == 41
            and scenarios["wholeFacetQualified"] is False and scenarios["nativeParity"] is False,
            "Disposition counts or claims differ")
    return {
        "task": "M0.37.r04", "story": "1-119", "baseline": baseline, "sources": sources,
        "registry": reference(ARCHIVE),
        "observed": {"stableIDs": 4773, "operationDescriptors": 954, "packageRules": 41,
                     "dispositions": dict(sorted(counts.items())), "boundedFacets": dict(sorted(mapped.items())),
                     "explicitBlockerCategories": dict(sorted(reasons.items()))},
        "allIdentitiesReconciled": True, "enumerationComplete": False, "runtimeParityQualified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate the adjacent reconciliation receipt")
    args = parser.parse_args()
    output = Path(__file__).with_name("projection.json")
    expected = json.dumps(reconcile(), ensure_ascii=False, indent=2) + "\n"
    if args.write:
        output.write_text(expected, encoding="utf-8")
    require(output.read_text(encoding="utf-8") == expected, "Reconciliation receipt differs")
    print("4773 identities and 954 operations reconciled; 26 bounded cases and 4747 explicit blockers")


if __name__ == "__main__":
    main()
