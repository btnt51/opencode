"""Derive the remaining reference unknowns from accepted, scoped evidence."""
from collections import Counter
from functools import cache
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import protocols

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = "a4bdf6583a49a2e213a241e9f8d7e075ffe45ad3"
SNAPSHOT = "26050b1681c12884db5b47384d98b9c59fc0cfad"
CURRENT = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
ACCEPTED_OVERLAY = "0c053f9844"
OLD = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
PARENT = "specs/rust-m0-37-versioned-enumeration-qualification.json"
AUDIT = "specs/rust-m0-65-r01-parent-status-qualification.json"
REPLAY = "specs/rust-m0-65-r02-reference-reproducibility-qualification.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@cache
def git(revision, path):
    result = subprocess.run(["git", "show", revision + ":" + path], cwd=ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


@cache
def raw(path, expected=None, revision=None):
    local = ROOT / path
    if local.is_file():
        data = local.read_bytes()
        if expected is None or sha(data) == expected:
            return data
    for commit in dict.fromkeys([revision, SNAPSHOT, CURRENT, OLD, ARCHIVE]):
        if commit:
            data = git(commit, path)
            if data is not None and (expected is None or sha(data) == expected):
                return data
    raise ValueError("retained binding unavailable or changed: " + path)


@cache
def load(path, expected=None, revision=None):
    data = raw(path, expected, revision)
    return json.loads(gzip.decompress(data) if path.endswith(".gz") else data)


def resolve(value, pointer):
    for token in pointer.removeprefix("/").split("/") if pointer else []:
        token = token.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def reference(item):
    data = raw(item["path"], item.get("sha256"), item.get("revision", item.get("commit")))
    if "bytes" in item:
        require(len(data) == item["bytes"], "binding byte count")
    pointer = item.get("pointer", "")
    if item["path"].endswith((".json", ".json.gz")) and isinstance(pointer, str) and (not pointer or pointer.startswith("/")):
        return resolve(load(item["path"], item.get("sha256"), item.get("revision", item.get("commit"))), pointer)
    return None


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    if isinstance(value, list):
        for child in value:
            yield from walk(child)


def unique(rows, field):
    result = {row[field]: row for row in rows}
    require(len(result) == len(rows), "duplicate " + field)
    return result


def main():
    parent, audit_act, replay_act = load(PARENT), load(AUDIT), load(REPLAY)
    budgets = load("specs/rust-task-attempts.json")
    budget = budgets["tasks"]["M0.37"]
    require(parent["task"] == "M0.37" and parent["status"] == "accepted", "M0.37 independent acceptance pending")
    require(budget["accepted"] is True and budget["state"] == "accepted" and budget["active_attempt"] is None,
            "M0.37 shared budget acceptance pending")
    require(parent["attempt"] == budget["accepted_attempt"], "M0.37 acceptance attempt identity")
    require(replay_act["status"] == audit_act["status"] == "accepted", "audit/reproducibility acceptance")
    require(parent["revision"] == CURRENT and parent["platform"] == "linux-arm64", "accepted enumeration profile")
    evidence = parent["evidence"]
    index = reference(evidence["index"])
    http = reference(evidence["http"])
    surfaces = reference(evidence["surfaces"])
    for item in evidence.values():
        reference(item)
    require(index["revision"] == http["revision"] == surfaces["revision"] == CURRENT, "partition revisions")
    require(index["partitions"]["http"] == evidence["http"] and index["partitions"]["surfaces"] == evidence["surfaces"], "partition bindings")
    original_bytes = git(ARCHIVE, "rust/baseline.behavior.json")
    require(original_bytes is not None and sha(original_bytes) == index["original"]["sha256"], "immutable original registry")
    original = json.loads(original_bytes)
    features = unique(original["features"], "id")
    require(len(features) == 954 and len(original["unresolved"]) == 4773, "immutable original denominator")
    historical = {(row["feature_id"], row["field"]): i for i, row in enumerate(original["unresolved"])}
    require(len(historical) == 4773, "original facet identities")
    slots = {(row["featureID"], row["facet"]): row for row in index["slots"]}
    require(len(slots) == len(index["slots"]) == 4773 and set(slots) == set(historical), "current/original slot coverage")
    live = unique(http["rows"], "id")
    other = unique(surfaces["features"], "id")
    http_old = {row["historicalFeatureID"] for row in http["historicalJoins"]}
    require(len(live) == 173 and len(http_old) == 136 and len(other) == 818, "HTTP/non-HTTP denominators")
    require(not http_old.intersection(other) and http_old.union(other) == set(features), "feature partition")
    require(sum(len(row["historicalFacets"]) for row in http["historicalJoins"]) == 680 and len(surfaces["slots"]) == 4093,
            "facet partition")
    require(index["groupCounts"] == dict(Counter(row["family"] for row in features.values())), "original feature family counts")
    required = []
    dispositions = []
    verified_refs = set()
    for key, position in historical.items():
        slot = slots[key]
        require(slot["historicalPointer"] == "/unresolved/" + str(position), "historical slot pointer identity")
        partition = http if slot["partition"] == "http" else surfaces
        contract = resolve(partition, slot["currentPointer"])
        if slot["partition"] == "http":
            require(key[0] in http_old and contract["K"], "HTTP concrete K contract")
            require(all(isinstance(k, dict) and ("pointer" in k or "symbol" in k) for k in contract["K"]), "HTTP contract source selectors")
            if contract.get("requiredGap"):
                required.append(contract["requiredGap"])
            kind = "K+scoped-N" if contract["N"] else "K-source-rule"
            reason = contract.get("rule", contract.get("scope", contract.get("applicability")))
            require(bool(reason), "HTTP scoped facet rule")
        else:
            owner = other[key[0]]["owner"]
            require(owner.get("currentOwner") and owner.get("targetOwner") and owner.get("phases"), "non-HTTP owner/stage")
            require(contract.get("input") and contract.get("expected") and contract.get("kind") and contract.get("why"), "non-HTTP concrete scenario")
            kind = contract["kind"]
            require(kind.startswith("K"), "unknown source/applicability disposition")
            reason = contract["why"]
        for item in walk(contract):
            if isinstance(item.get("path"), str) and isinstance(item.get("sha256"), str) and len(item["sha256"]) == 64:
                ref_key = (item["path"], item["sha256"], item.get("pointer", ""))
                if ref_key not in verified_refs:
                    reference(item)
                    verified_refs.add(ref_key)
        dispositions.append({"featureID": key[0], "facet": key[1], "historicalPointer": slot["historicalPointer"],
                             "partition": slot["partition"], "currentPointer": slot["currentPointer"], "kind": kind,
                             "reason": reason, "historicalRuntimeTransfer": False})
    for gap in http["requiredGaps"] + surfaces["remainingCurrentMandatoryUnknowns"] + index["remainingMandatoryCatalogQuestions"]:
        if gap not in required:
            required.append(gap)
    ledger_path = "specs/evidence/rust-m0r3-capability-scenarios/projection.json"
    ledger = load(ledger_path)
    records = unique(ledger["records"], "id")
    require(len(records) == 4773 and set(records) == {uid + "::" + facet for uid, facet in historical}, "historical scenario ledger identity")
    historical_blockers = [row for row in ledger["records"] if row["disposition"] == "explicit-blocker"]
    require(len(historical_blockers) == 4747, "historical blockers preserved")
    audit_ref = audit_act["evidence"]["auditAtInputCommit"]
    snapshot = reference(audit_ref)
    require(audit_act["inputCommit"] == SNAPSHOT and len(snapshot["parents"]) == 64, "immutable171 scope")
    prior_gaps = snapshot["remainingConcreteMandatoryParentGaps"]
    require({row["parent"] for row in prior_gaps} == {"M0.37"}, "unexpected earlier mandatory parent unknown")
    replay = reference(replay_act["evidence"]["replay"])
    require(replay["numeric"]["total"] == replay["numeric"]["passed"] == 23 and all(replay["numeric"]["guards"].values()), "accepted23 numeric replay")
    require(len(replay["groupRepresentatives"]) == 7 and replay["numeric"]["rustCandidateMeasured"] is False, "reference/Rust evidence separation")
    numeric = replay["numeric"]["metrics"]
    require(len({metric["metric"] for metric in numeric}) == 23 and all(metric["passed"] for metric in numeric), "numeric gate identities/results")
    table_path = "specs/rust-migration-tasks.md"
    table_bytes = git(ACCEPTED_OVERLAY, table_path)
    require(table_bytes is not None, "accepted parent overlay source table")
    table = table_bytes.decode()
    selected_parents = {"M0." + str(i).zfill(2) for i in range(1, 65)}
    live_rows = {}
    for line_number, line in enumerate(table.splitlines(), 1):
        parts = [part.strip() for part in line.split("|")]
        if len(parts) >= 6 and parts[1] in selected_parents:
            live_rows[parts[1]] = {"status": parts[2], "title": parts[3], "criterion": parts[4],
                                  "source": {"path": table_path, "revision": ACCEPTED_OVERLAY, "line": line_number,
                                             "lineText": line, "sha256": sha(table_bytes)}}
    require(set(live_rows) == selected_parents, "live64 parent rows")
    parents = []
    for frozen in snapshot["parents"]:
        parent_id = frozen["parent"]
        current = live_rows[parent_id]
        changed = current["status"] != frozen["currentTable"]["status"]
        if changed and parent_id != "M0.37":
            required.append({"id": parent_id + ":unreviewed-live-status-change", "owner": parent_id,
                             "reason": "Live status differs from accepted171 snapshot without an enumerated later overlay."})
        disposition = ("accepted-versioned-reference-enumeration" if parent_id == "M0.37" else
                       "accepted-reference-overlay-with-enumeration" if parent_id == "M0.64" else frozen["effectiveStatus"])
        parents.append({"parent": parent_id, "snapshotStatus": frozen["effectiveStatus"], "liveTable": current,
                        "scopedDisposition": disposition, "scope": frozen["completionRule"],
                        "source": frozen["localSource"], "frozenAct": frozen["frozenAct"],
                        "acceptedChildren": frozen["acceptedChildren"], "retainedLimits": frozen["overlapAndLimits"],
                        "overlay": PARENT if parent_id in ["M0.37", "M0.64"] else None})
    require(len(parents) == 64, "scoped parent dispositions")
    availability_act = reference(snapshot["platformScope"]["availability"])
    require(availability_act["status"] == "accepted", "approved platform availability")
    availability_path = "specs/evidence/rust-m0r4-platform-availability/projection.json"
    availability = load(availability_path)
    tuples = []
    for row in availability["rows"]:
        classification = ("approved-deferred-outside-selected-platform" if row["scopeClass"] == "deferred-native" else
                          "separate-managed-Workerd-profile" if row["scopeClass"] == "separate-managed" else
                          "accepted-characterization-with-known-PTY-ABI-restriction" if row["tupleId"] == "B04" else
                          "accepted-active-native-reference-scope")
        tuples.append({"tuple": row["tupleId"], "classification": classification, "source": row,
                       "mandatoryUnknownInSelectedScope": False})
    require(sum(row["classification"] == "approved-deferred-outside-selected-platform" for row in tuples) == 19, "approved19 deferred tuples")
    # These are explicit historical residual universes, separate from catalog slots.
    protocol_component = protocols.main()
    residual_sources = {
        "protocolResiduals": ("specs/evidence/rust-m0r7-protocol-reconciliation/catalog.json", "residuals"),
        "mediaResiduals": ("specs/evidence/rust-m0r5-media-reconciliation/catalog.json", "residuals"),
        "legacyResiduals": ("specs/evidence/rust-m0r6-legacy-reconciliation/catalog.json", "residuals"),
    }
    residual_sets = {}
    for field, (path, key) in residual_sources.items():
        original_residuals = unique(load(path)[key], "id")
        dispositions_by_id = unique(protocol_component[field], "id")
        require(set(dispositions_by_id) == set(original_residuals), "exhaustive original residual ID set: " + field)
        require(all(row["original"] == original_residuals[row["id"]] for row in dispositions_by_id.values()), "unchanged residual content: " + field)
        require(all(row.get("requiredUnknown", row.get("requiredCurrentUnknown")) is None for row in dispositions_by_id.values()), "protocol/media/legacy explicit unknown")
        residual_sets[field] = sorted(original_residuals)
    required.extend(protocol_component["remainingRequiredUnknowns"])
    provider_path = "specs/evidence/rust-m0r3-epic-mandatory/providers.json.gz"
    providers = load(provider_path)
    provider_inventory = reference(providers["inventory"])
    provider_original = unique(provider_inventory["behaviorResiduals"], "id")
    provider_rows = unique(providers["dispositions"], "id")
    require(set(provider_rows) == set(provider_original), "exhaustive576 original provider residual IDs")
    for uid, row in provider_rows.items():
        original_row = reference(row["inventory"])
        require(original_row == provider_original[uid] and row["crossVersionTransfer"] is False,
                "provider exact original ID and scope")
        require(row["disposition"] and row["scope"], "provider substantive disposition")
        for actual in row.get("actualEvidence", []):
            reference(actual)
    provider_groups = {(row["kind"], row["id"]): row for row in providers["groups"]}
    expected_groups = {(kind, row["id"]): row for kind, rows in [
        ("loadingBoundaries", provider_inventory["domains"]["loadingBoundaries"]),
        ("broaderOwners", provider_inventory["broaderOwners"]),
    ] for row in rows}
    require(len(provider_groups) == len(providers["groups"]) == len(expected_groups) == 47, "provider boundary namespace identities")
    require(set(provider_groups) == set(expected_groups), "exhaustive47 provider broader/loading boundary IDs")
    for uid, row in provider_groups.items():
        require(reference(row["inventory"]) == expected_groups[uid] and row["limits"], "provider exact broader boundary contract")
    for item in providers["inputs"]:
        reference(item)
    required.extend(providers["mandatoryUnknowns"])
    absent_providers = sorted(row["inventoryID"] for row in provider_rows.values() if row["disposition"] == "historical-catalog-entry-absent-current")
    require(absent_providers == ["crof", "iflowcn", "llama", "v0"], "specific historical provider absences")
    return {"schema_version": 1, "task": "M0.65.r03", "story": "1-173", "requirements": ["AU03", "AU04"],
            "platform": "linux-arm64", "referenceRevision": CURRENT,
            "acceptedLiveParentOverlayRevision": ACCEPTED_OVERLAY,
            "status": "mandatory-unknowns-empty" if not required else "mandatory-unknowns-remain",
            "remainingMandatoryUnknowns": required,
            "priorMandatoryUnknowns": [{"original": gap, "disposition": "resolved-by-independently-accepted-substantive-enumeration",
                                       "evidence": evidence["index"]} for gap in prior_gaps],
            "authorities": {path: {"sha256": sha(raw(path)), "status": load(path)["status"]} for path in [PARENT, AUDIT, REPLAY]},
            "acceptedParentBudget": {key: budget[key] for key in ["budget_id", "limit", "attempts_used", "accepted_attempt", "accepted", "state"]},
            "catalog": {"original": index["original"], "features": 954, "facets": 4773, "httpFeatures": 136,
                        "nonHTTPFeatures": 818, "httpFacets": 680, "nonHTTPFacets": 4093,
                        "verifiedPublishedPointers": len(verified_refs), "kinds": dict(Counter(row["kind"] for row in dispositions)),
                        "dispositions": dispositions},
            "historicalConstraints": {"sourceEnumerationComplete": original["summary"]["enumeration_complete"],
                "sourceUnresolvedSlots": 4773, "explicitBlockers": 4747,
                "ledger": {"path": ledger_path, "sha256": sha(raw(ledger_path))},
                "preservedBlockerIDs": [row["id"] for row in historical_blockers],
                "scope": "Historical missing-proof facts remain unchanged. Current operation contracts and per-facet applicability are separate versioned evidence, not retroactive runtime passes."},
            "parents": parents, "platformDispositions": tuples,
            "numeric": {"evidence": replay_act["evidence"]["replay"], "gates": numeric, "guards": replay["numeric"]["guards"],
                        "profile": replay["numeric"]["profile"], "limits": replay["numeric"]["limits"], "futureRustPerformanceMeasured": False},
            "authenticatedCLIAndWorkerd": {"profiles": replay["specialObservations"],
                "currentCatalogSupplement": surfaces["verifiedCandidateBoundaries"],
                "scope": "Exact current CLI/auth scenarios retain their named inputs and observations in the catalog. Original Workerd failure, repaired candidate success and authenticated Linux executable are separate profiles."},
            "outsideSelectedReferenceScope": ["Approved19 deferred native tuples", "W01 managed profile beyond its separately accepted characterization",
                "B04 product-created PTY ABI limitation retained as known restriction", "Historical4773 slots and4747 old missing-proof records retain original scope",
                "Future Rust implementation/parity, deployment and measured performance"],
            "additionalHistoricalResidualSets": {**residual_sets, "providerResiduals": sorted(provider_original),
                "providerBoundaryGroups": [kind + ":" + uid for kind, uid in sorted(expected_groups)]},
            "protocolMediaLegacy": protocol_component,
            "providerReference": {"path": provider_path, "sha256": sha(raw(provider_path)),
                "originalResidualIDs": sorted(provider_original), "boundaryIDs": [kind + ":" + uid for kind, uid in sorted(expected_groups)],
                "dispositions": providers["dispositions"], "groups": providers["groups"],
                "absentHistoricalProviderIDs": absent_providers,
                "configuredOverrideScope": providers.get("selectionBoundary"),
                "limits": providers["limits"], "mandatoryUnknowns": providers["mandatoryUnknowns"]},
            "limits": ["No status-only erasure of historical constraints or unknowns.", "K contracts, applicability dispositions and N observations retain exact boundaries.",
                       "This program derives reference mandatory unknowns; it does not independently accept the M0.37 parent or its own final qualification."]}


if __name__ == "__main__":
    try:
        output = main()
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.CalledProcessError) as error:
        print("mandatory-reference verification failed: " + str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(output, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
