"""Account for immutable historical IDs without promoting relationship evidence."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
REVISION = "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3"
TRACE = "specs/evidence/rust-m0r1-epic-traceability/map.json.gz"
FEATURES = "specs/evidence/rust-m0r2-epic-unmapped/features.json.gz"
SUPPLEMENT = "specs/evidence/rust-m0r2-epic-unmapped/supplement.json.gz"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ids(rows, key="id"):
    result = {row[key] for row in rows}
    require(len(result) == len(rows), "duplicate " + key)
    return result


def main():
    bindings = []

    def historical(path):
        raw = subprocess.check_output(["git", "show", REVISION + ":" + path], cwd=ROOT)
        bindings.append({"path": path, "revision": REVISION, "sha256": sha(raw)})
        return json.loads(raw)

    def artifact(path):
        raw = (ROOT / path).read_bytes()
        bindings.append({"path": path, "sha256": sha(raw)})
        return json.loads(gzip.decompress(raw))

    evidence = historical("rust/baseline.evidence.json")
    behavior = historical("rust/baseline.behavior.json")
    trace, features, supplement = artifact(TRACE), artifact(FEATURES), artifact(SUPPLEMENT)
    claims, declarations = evidence["claims"], behavior["features"]
    claim_ids, feature_ids = ids(claims), ids(declarations)
    require(len(claim_ids) == 348 and len(feature_ids) == 954, "original corpus counts")
    mapped_claims = {c["id"] for c in claims if c["mappings"]}
    unmapped_claims = claim_ids - mapped_claims
    edges = [{"claim_id": c["id"], **m} for c in claims for m in c["mappings"]]
    linked_features = {edge["feature_id"] for edge in edges}
    unlinked_features = feature_ids - linked_features
    require(len(mapped_claims) == 314 and len(unmapped_claims) == 34, "claim partition")
    require(linked_features <= feature_ids and len(linked_features) == 136 and len(unlinked_features) == 818, "feature partition")
    require({e["relationship"] for e in edges} <= {"observed_interface", "related_surface"}, "unknown relationship")
    require(ids(features["rows"]) == unlinked_features, "unlinked declaration identity")
    require(ids(supplement["rows"], "key") == {
        "supplement:" + ("m0g" if name.startswith("G") else "m0f") + ":" + name
        for name in unmapped_claims
    }, "supplement identities")
    original_by_id = {c["id"]: c for c in claims}
    for row in supplement["rows"]:
        require(row["original_claim"] == original_by_id[row["original_claim"]["id"]], "changed original supplemental claim")
        require(row["runtime_parity"] is False and row["relationship"] == "exact_accepted_clause_only", "supplement promotion")
        require(row["receipt"]["id"] == row["original_claim"]["id"] and row["receipt"]["status"] == "pass", "supplement receipt identity/outcome")
    for row in features["rows"]:
        require(row["currentAssessment"]["historicalRuntimeTransfer"] is False, "historical runtime transfer")
        require(row["status"] in {"source-only", "non-callable declaration/container", "scoped blocker", "relationship-only", "deferred platform"}, "declaration runtime promotion")
    require(ids(trace["originalCorpus"]["claims"]) == claim_ids, "trace claim identity")
    require(ids(trace["originalCorpus"]["features"]) == feature_ids, "trace feature identity")
    for item in trace["originalCorpus"]["claims"]:
        require(item["mapped"] == (item["id"] in mapped_claims), "trace claim relationship")
    facets = []
    for index, row in enumerate(behavior["unresolved"]):
        require(row["feature_id"] in feature_ids, "unknown facet feature")
        facets.append({"id": row["feature_id"] + "#" + row["field"],
                       "pointer": "/unresolved/" + str(index), **row})
    require(len(facets) == 4773 and len(ids(facets)) == 4773, "historical facet identities")
    unlinked_facet_ids = {f["id"] for f in facets if f["feature_id"] in unlinked_features}
    require(len(unlinked_facet_ids) == 4093, "unlinked historical facets")
    classified_facets = []
    for row in features["rows"]:
        classified_facets.extend(row["id"] + "#" + f["facet"] for f in row["historicalUnknownFacets"])
    require(set(classified_facets) == unlinked_facet_ids and len(classified_facets) == 4093, "classified facet identities")
    stories = trace["stories"]
    story_ids = ids(stories, "story")
    require(story_ids == {"1-" + str(i).zfill(3) for i in range(1, 168)}, "trace story identities")
    memberships = [story for members in trace["groups"].values() for story in members]
    require(set(memberships) == story_ids and len(memberships) == len(story_ids), "group partition")
    require(all(row["story"] in trace["groups"][row["group"]] for row in stories), "group identity")
    relationship_counts = dict(Counter(edge["relationship"] for edge in edges))
    relation_only = sorted(c["id"] for c in claims if c["mappings"] and all(m["relationship"] == "related_surface" for m in c["mappings"]))
    return {
        "schema_version": 1, "requirement": "TR04", "task": "M0.64.r03", "story": "1-170",
        "status": "reconciled-with-retained-gaps", "inputs": bindings,
        "claims": {"total": 348, "original_linked_ids": sorted(mapped_claims), "original_unmapped_ids": sorted(unmapped_claims),
                   "supplemental_exact_clause_keys": sorted(row["key"] for row in supplement["rows"]),
                   "relation_only_claim_ids": relation_only},
        "features": {"total": 954, "original_linked_ids": sorted(linked_features), "original_unlinked_ids": sorted(unlinked_features),
                     "unlinked_dispositions": dict(Counter(r["status"] for r in features["rows"])),
                     "current_assessments": dict(Counter(r["currentAssessment"]["status"] for r in features["rows"]))},
        "original_relationships": {"edge_count": len(edges), "counts": relationship_counts, "edges": edges,
                                   "counting": "Edges may be many-to-one; distinct claim and feature partitions are counted separately. related_surface does not establish runtime qualification."},
        "historical_facets": {"total": 4773, "unlinked_feature_facets": 4093, "linked_feature_facets": 680, "rows": facets,
                              "status": "Historical unresolved facts retained, not passing runtime observations"},
        "groups": {group: {"count": len(members), "stories": members} for group, members in trace["groups"].items()},
        "independent_story_scopes": [{key: row[key] for key in ["story", "group", "scopeKind", "scopeExplanation", "versionBinding", "limits", "qualification"]} for row in stories],
        "independent_current_scopes": [{"id": row["id"], "assessment": row["currentAssessment"]} for row in features["rows"]],
        "supplement_profiles": supplement["historical_profiles"],
        "known_gaps": {"historical_facet_count": len(facets), "original_registry_enumeration_complete": evidence["registry"]["enumeration_complete"],
                       "classification_join_blockers": features["classificationJoinBlockers"],
                       "reported_current_mandatory_gaps": features["currentMandatoryGaps"],
                       "current_gap_audit": features["currentGapAudit"],
                       "supplement_remaining_gaps": sorted({r["original_claim"]["remaining_gap"] for r in supplement["rows"]}),
                       "story_limits": [{"story": row["story"], "limits": row["limits"]} for row in stories if row["limits"]]},
        "assertions": {"disjoint_exhaustive_claims": True, "disjoint_exhaustive_features": True,
                       "all_historical_facet_ids_retained": True, "related_surface_runtime_promotions": 0,
                       "unlinked_declarations_runtime_promotions": 0, "automatic_cross_version_transfers": 0},
        "limits": ["No assertion that all mandatory behavior is complete.", "M0.37 parent obligation is a later deliverable.",
                   "Observed-interface edges retain original profile scope; exact supplemental clauses are separate from original feature links.",
                   "Current evidence remains at its own version, platform, boundary and accepted limits."],
    }


if __name__ == "__main__":
    try:
        output = main()
    except (OSError, ValueError, KeyError, IndexError, subprocess.CalledProcessError) as error:
        print("accounting failed: " + str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(output, ensure_ascii=False, separators=(",", ":")))
