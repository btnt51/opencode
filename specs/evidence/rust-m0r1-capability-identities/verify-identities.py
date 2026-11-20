#!/usr/bin/env python3
"""Verify or regenerate the archived capability identity projection."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys

DIRECTORY = Path(__file__).resolve().parent
SOURCE_SHA256 = "7b794e8a8eec2d7429e2ba7d814f14afb94df85da299597442938642f75b465f"
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
FIELDS = {"scenario": 954, "side_effects": 954, "errors": 954, "ordering": 954, "lifecycle": 954, "parameterized_return": 3}
FAMILIES = {"tui": 1626, "effect": 1006, "promise": 1006, "http": 680, "package": 205, "cli": 190, "platform": 60}


def projection():
    archive = (DIRECTORY / "source.json.gz").read_bytes()
    raw = gzip.decompress(archive)
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("archived source digest mismatch")
    source = json.loads(raw)
    if source["baseline"]["commit"] != BASELINE:
        raise ValueError("baseline mismatch")
    features = source["features"]
    parents = {feature["id"]: index for index, feature in enumerate(features)}
    if len(features) != 954 or len(parents) != 954 or any("::" in key for key in parents):
        raise ValueError("invalid source feature identities")
    records = []
    for index, item in enumerate(source["unresolved"]):
        if set(item) != {"feature_id", "field", "reason", "owner", "stage"}:
            raise ValueError("unexpected source record fields")
        records.append({**item, "id": item["feature_id"] + "::" + item["field"],
                        "sourcePointer": f"/unresolved/{index}",
                        "featurePointer": f"/features/{parents[item['feature_id']]}"})
    if len(records) != 4773 or len({record["id"] for record in records}) != 4773:
        raise ValueError("invalid record count or duplicate identity")
    if {record["feature_id"] for record in records} != set(parents):
        raise ValueError("incomplete parent coverage")
    fields = dict(Counter(record["field"] for record in records))
    families = dict(Counter(features[parents[record["feature_id"]]]["family"] for record in records))
    if fields != FIELDS or families != FAMILIES:
        raise ValueError("field or family totals mismatch")
    for boundary in ("effect:Context.rpc", "promise:Context.rpc", "tui:Context.client.rpc"):
        if boundary not in parents:
            raise ValueError("missing generic boundary: " + boundary)
    return {
        "schema_version": 1,
        "task": "M0.37.r01",
        "story": "1-066",
        "baseline": BASELINE,
        "source": {
            "archive": "source.json.gz",
            "sha256": SOURCE_SHA256,
            "git_commit": "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3",
            "git_path": "rust/baseline.behavior.json",
            "working_copy_profile": {"sha256": "237389576c6f8cdf3d712d6026565481579d6a8ec5979bf3dcc17445a2277440", "note": "Older profile; preserved unchanged and not used as accepted input"},
        },
        "counts": {"features": 954, "records": 4773, "fields": fields, "families": families},
        "enumeration_complete": False,
        "qualification_statuses": "unchanged in archived source; identity projection does not qualify behavior",
        "records": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection", type=Path, default=DIRECTORY / "projection.json")
    parser.add_argument("--write", action="store_true", help="regenerate the projection from the immutable archive")
    args = parser.parse_args()
    try:
        expected = projection()
        if args.write:
            args.projection.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        actual = json.loads(args.projection.read_text(encoding="utf-8"))
        if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError("projection differs from exact archived-source identity projection")
    except (OSError, ValueError, KeyError, TypeError, EOFError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("OK: 4773 unique identities, 954 parents; source digest, links, fields and family totals verified; enumeration_complete=false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
