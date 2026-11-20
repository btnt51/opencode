#!/usr/bin/env python3
"""Verify or regenerate the pinned capability ownership projection."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parents[2]
IDENTITY = "specs/evidence/rust-m0r1-capability-identities/projection.json"
QUALIFICATION = "specs/rust-m0r1-capability-identities-qualification.json"
RULES = "specs/evidence/rust-m0r2-capability-ownership/ownership-rules.json"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
QUALIFICATION_HASH = "d8b801e09ea7b7ebf4a529debd5dc17ff3b0139f318327a286f6fbfd6194add4"
RULES_HASH = "239daba981dde128e11e5300f9628513c208fc0e58bc0ef6898c06e2c7408371"
ARCHIVE_HASH = "53f59cf7bfa0ec17a968b5fa12a4d5235c8a46524f69084fdf0db57593661c09"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def artifact(path, expected=None):
    raw = (ROOT / path).read_bytes()
    if expected is not None and digest(raw) != expected:
        raise ValueError("artifact digest mismatch: " + path)
    return {"path": path, "sha256": digest(raw), "bytes": len(raw)}


def pointer(value, path):
    if not path.startswith("/"):
        raise ValueError("invalid JSON pointer")
    for token in path[1:].split("/"):
        key = token.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def escape(value):
    return value.replace("~", "~0").replace("/", "~1")


def projection():
    qualification_ref = artifact(QUALIFICATION, QUALIFICATION_HASH)
    qualification = json.loads((ROOT / QUALIFICATION).read_bytes())
    if (qualification["status"], qualification["task"], qualification["baseline"]) != (
        "accepted", "M0.37.r01", BASELINE
    ):
        raise ValueError("identity qualification is not the accepted baseline")
    bindings = [entry for entry in qualification["evidence"] if entry["path"] == IDENTITY]
    if len(bindings) != 1 or artifact(IDENTITY, bindings[0]["sha256"]) != bindings[0]:
        raise ValueError("identity qualification binding mismatch")
    identity = json.loads((ROOT / IDENTITY).read_bytes())
    if identity["baseline"] != BASELINE or identity["enumeration_complete"] is not False:
        raise ValueError("identity baseline or enumeration mismatch")
    archive_path = str(Path(IDENTITY).parent / identity["source"]["archive"])
    archive_ref = artifact(archive_path, ARCHIVE_HASH)
    raw = gzip.decompress((ROOT / archive_path).read_bytes())
    if digest(raw) != identity["source"]["sha256"]:
        raise ValueError("decoded source digest mismatch")
    source = json.loads(raw)
    if source["baseline"]["commit"] != BASELINE:
        raise ValueError("source baseline mismatch")
    rules_ref = artifact(RULES, RULES_HASH)
    rules = json.loads((ROOT / RULES).read_bytes())
    architecture_ref = artifact(rules["authority"]["path"], rules["authority"]["sha256"])
    line_count = len((ROOT / architecture_ref["path"]).read_text().splitlines())
    for table in (rules["families"], rules["packages"]):
        for rule in table.values():
            if not rule["phases"] or len(set(rule["phases"])) != len(rule["phases"]) or any(
                phase not in {f"M{index}" for index in range(1, 9)} for phase in rule["phases"]
            ):
                raise ValueError("invalid ownership phases")
            start, end = rule["architectureLines"]
            if not 1 <= start <= end <= line_count:
                raise ValueError("invalid architecture line range")
    features = source["features"]
    records = identity["records"]
    parents = {feature["id"]: index for index, feature in enumerate(features)}
    if len(features) != 954 or len(parents) != 954 or len(records) != 4773:
        raise ValueError("invalid parent or identity count")
    if len({record["id"] for record in records}) != 4773:
        raise ValueError("duplicate identity")
    if {record["feature_id"] for record in records} != set(parents):
        raise ValueError("incomplete parent coverage")
    if len(source["unresolved"]) != len(records):
        raise ValueError("source record count mismatch")
    for index, record in enumerate(records):
        if record["id"] != record["feature_id"] + "::" + record["field"]:
            raise ValueError("identity does not match its parent and field")
        if record["sourcePointer"] != f"/unresolved/{index}" or record["featurePointer"] != f"/features/{parents[record['feature_id']]}":
            raise ValueError("identity source pointer mismatch")
        original = {key: value for key, value in record.items() if key not in {"id", "sourcePointer", "featurePointer"}}
        if pointer(source, record["sourcePointer"]) != original or pointer(source, record["featurePointer"])["id"] != record["feature_id"]:
            raise ValueError("identity source lookup mismatch")
    package_ids = {feature["id"] for feature in features if feature["family"] == "package"}
    families = {feature["family"] for feature in features if feature["family"] != "package"}
    if len(package_ids) != 41 or package_ids != set(rules["packages"]) or families != set(rules["families"]):
        raise ValueError("missing or extra ownership rules")
    operations = []
    for feature in features:
        table = "packages" if feature["family"] == "package" else "families"
        key = feature["id"] if table == "packages" else feature["family"]
        rule = rules[table][key]
        if table == "packages" and rule["packageDeclaration"] != feature["source"]:
            raise ValueError("package declaration differs from pinned source")
        operations.append({**{key: feature[key] for key in ("id", "family", "path", "kind", "signatures", "owner")},
                           "ownershipPointer": f"/ownership/{table}/{escape(key)}"})
    result = {
        "schema_version": 1, "task": "M0.37.r02", "story": "1-097", "baseline": BASELINE,
        "source": {"identityQualification": qualification_ref, "identityInventory": bindings[0],
                   "archive": {**archive_ref, "decodedSha256": digest(raw),
                               "git_commit": identity["source"]["git_commit"], "git_path": identity["source"]["git_path"]},
                   "ownershipRules": rules_ref, "architecture": architecture_ref},
        "ownership": rules,
        "operations": operations,
        "assignments": [{"id": record["id"], "identityPointer": f"/records/{index}",
                         "operationPointer": f"/operations/{parents[record['feature_id']]}"}
                        for index, record in enumerate(records)],
        "counts": {"records": len(records), "parents": len(features), "packageParents": len(package_ids),
                   "families": dict(sorted(Counter(feature["family"] for feature in features).items()))},
        "enumeration_complete": False,
        "qualification_statuses": "unchanged in archived source; ownership projection does not qualify behavior",
    }
    for operation in operations:
        pointer(result, operation["ownershipPointer"])
    for assignment in result["assignments"]:
        if pointer(identity, assignment["identityPointer"])["id"] != assignment["id"]:
            raise ValueError("dangling identity pointer")
        pointer(result, assignment["operationPointer"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, default=DIRECTORY / "projection.json")
    parser.add_argument("--write", action="store_true", help="regenerate from pinned accepted inputs")
    args = parser.parse_args()
    try:
        expected = projection()
        if args.write:
            args.projection.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        actual = json.loads(args.projection.read_text(encoding="utf-8"))
        if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError("projection differs from exact pinned ownership projection")
    except (OSError, ValueError, KeyError, TypeError, IndexError, EOFError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("OK: 4773 ordered identities, 954 operations, 41 package parents; accepted inventory, source links and ownership verified; enumeration_complete=false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
