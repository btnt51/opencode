"""Join separately validated HTTP and non-HTTP contracts to every frozen catalog slot."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
ARCHIVE_REV = "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3"
CURRENT = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def binding(path):
    return {"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def checked_unique(pairs, name):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate {name}: {key}")
        result[key] = value
    return result


def main():
    registry_path = "rust/baseline.behavior.json"
    raw = subprocess.check_output(["git", "-C", str(ROOT), "show", ARCHIVE_REV + ":" + registry_path])
    original = json.loads(raw)
    features = checked_unique(((r["id"], r) for r in original["features"]), "historical feature")
    slots = checked_unique((((r["feature_id"], r["field"]), i) for i, r in enumerate(original["unresolved"])), "historical slot")
    http_path = HERE / "http.json.gz"
    other_path = HERE / "surfaces.json.gz"
    http, other = load(http_path), load(other_path)
    if http["revision"] != CURRENT or other["revision"] != CURRENT:
        raise ValueError("Mismatched release revision")
    live = checked_unique(((r["id"], i) for i, r in enumerate(http["rows"])), "current HTTP operation")
    mapped = []
    owners = set()
    for row in http["historicalJoins"]:
        uid = row["historicalFeatureID"]
        owners.add(uid)
        i = live[row["currentOperationID"]]
        current = http["rows"][i]
        if current["method"] != row["method"] or not current["owner"] or not current["scenario"] or not current["sourceContract"]:
            raise ValueError("Incomplete HTTP contract: " + uid)
        for facet in row["historicalFacets"]:
            key = facet["field"]
            current_facet = "success" if key == "scenario" else key
            contract = current["facets"][current_facet]
            if not contract.get("K") or contract.get("requiredGap"):
                raise ValueError(f"Unresolved HTTP {uid} {key}")
            mapped.append(((uid, key), {"partition": "http", "currentPointer": f"/rows/{i}/facets/{current_facet}"}))
    for i, row in enumerate(other["slots"]):
        uid, facet = row["featureID"], row["facet"]
        owners.add(uid)
        contract = row["currentContract"]
        if not contract.get("input") or not contract.get("expected") or not contract.get("kind"):
            raise ValueError(f"Unresolved non-HTTP {uid} {facet}")
        mapped.append(((uid, facet), {"partition": "surfaces", "currentPointer": f"/slots/{i}/currentContract"}))
    joined = checked_unique(mapped, "joined facet")
    if set(joined) != set(slots) or owners != set(features):
        raise ValueError("Missing or extra original feature/facet")
    if len(live) != 173 or len(features) != 954 or len(joined) != 4773 or http["requiredGaps"] or other["remainingCurrentMandatoryUnknowns"]:
        raise ValueError("Catalog completeness guard failed")
    return {
        "task": "M0.37", "revision": CURRENT, "platform": "Linux ARM64",
        "original": {"revision": ARCHIVE_REV, "path": registry_path, "sha256": hashlib.sha256(raw).hexdigest(), "enumerationFlagAtSource": original["summary"]["enumeration_complete"]},
        "partitions": {"http": binding(http_path), "surfaces": binding(other_path)},
        "currentSupplementaryDenominators": {"HTTP": http["counts"], "nonHTTP": other["counts"]},
        "groupCounts": dict(Counter(r["family"] for r in features.values())),
        "facetCounts": dict(Counter(facet for _, facet in slots)),
        "currentScenarioCatalogComplete": True, "remainingMandatoryCatalogQuestions": [],
        "slots": [{"historicalPointer": f"/unresolved/{index}", "featureID": uid, "facet": facet, **joined[(uid, facet)]}
                  for (uid, facet), index in sorted(slots.items(), key=lambda item: item[1])],
        "scope": "Every archived feature/facet has a versioned current scenario, structural/applicability disposition or documented rollout exclusion. The original data retain their historic unresolved labels. Runtime evidence is credited only at each linked witness boundary.",
    }


if __name__ == "__main__":
    json.dump(main(), sys.stdout, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    sys.stdout.write("\n")
