#!/usr/bin/env python3
"""Inventory immutable accepted fixtures without executing application code."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3


ROOT = Path(__file__).resolve().parents[3]
R01 = "specs/evidence/rust-m0r1-source-schema-fixtures/"
R02 = "specs/evidence/rust-m0r2-fixture-order/"
R03 = "specs/evidence/rust-m0r3-fixture-state/"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def escape(value):
    return str(value).replace("~", "~0").replace("/", "~1")


def quote(value):
    return '"' + value.replace('"', '""') + '"'


def sensitivity(column):
    if column in {"password", "secret", "token", "access_token", "refresh_token", "api_key", "credential", "credentials"}:
        return "credential"
    if column in {"account_id", "accountID", "email", "username"}:
        return "account-identity"
    if column in {"share_url", "share_id", "shareID"}:
        return "sharing"
    if column in {"directory", "worktree", "path", "sandboxes"}:
        return "filesystem-location"
    if column in {"data", "value", "content", "text", "title", "name", "baseline", "snapshot", "permission", "metadata", "model", "agent", "revert", "summary_diffs", "commands"}:
        return "potentially-sensitive-content"
    return "structural-metadata"


def leaves(value, pointer=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from leaves(child, pointer + "/" + escape(key))
        return
    if isinstance(value, list):
        for index, child in enumerate(value):
            yield from leaves(child, pointer + "/" + str(index))
        return
    yield pointer, value


def build():
    dependencies = {}
    documents = {}
    digests = {}
    findings = []

    def ref(path, pointer=""):
        if path not in digests:
            digests[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        digest = digests[path]
        result = {"path": path, "sha256": digest, "pointer": pointer}
        dependencies[(path, pointer)] = result
        return result

    def load(path):
        if path not in documents:
            ref(path)
            documents[path] = json.loads((ROOT / path).read_text())
        return documents[path]

    def bind(value):
        if isinstance(value, list):
            for item in value:
                bind(item)
            return
        if not isinstance(value, dict):
            return
        if isinstance(value.get("path"), str) and isinstance(value.get("sha256"), str):
            reference = ref(value["path"], value.get("pointer", ""))
            if reference["sha256"] != value["sha256"]:
                raise ValueError("Accepted dependency hash differs: " + value["path"])
            if reference["pointer"]:
                selected = load(value["path"])
                for token in reference["pointer"].split("/")[1:]:
                    key = token.replace("~1", "/").replace("~0", "~")
                    selected = selected[int(key)] if isinstance(selected, list) else selected[key]
        for item in value.values():
            bind(item)

    def index(path, key, member=None):
        data = load(path)
        rows = data[member] if member else data
        result = {}
        for position, row in enumerate(rows):
            identity = row[key]
            if identity in result:
                raise ValueError("Duplicate schema identity: " + identity)
            result[identity] = (row, ref(path, ("/" + member if member else "") + "/" + str(position)))
        return result

    originals = index(R01 + "readback27-corpus.json", "schema_id", "cases")
    seeds = index(R01 + "public-phase-b/construct.json", "schema_id", "cases")
    endpoints = seeds
    orders = index(R02 + "derivations.json", "schemaID", "cases")
    order_receipts = index(R02 + "structural-result-attempt3.json", "schemaID", "receipts")
    states = index(R03 + "catalog.json", "schemaID", "cases")
    state_receipts = load(R03 + "structural-attempt3.json")["cases"]
    native = load(R02 + "verification-attempt3.json")["runtimeSelectedCase"]
    bind(load(R02 + "verification-attempt3.json"))
    journal = ref(R01 + "phase-a/journal-envelopes-draft.json", "/envelopes/0")
    load(journal["path"])
    identities = set(originals)
    for name, mapping in [("seeds", seeds), ("endpoints", endpoints), ("r02", orders), ("r02 receipts", order_receipts), ("r03", states), ("r03 receipts", state_receipts)]:
        if set(mapping) != identities:
            raise ValueError("Schema identity set differs: " + name)
    if len(identities) != 117:
        raise ValueError("Expected exactly 117 immutable masters")

    cases = {}
    for identity in sorted(identities):
        original, original_ref = originals[identity]
        seed, seed_ref = seeds[identity]
        endpoint, endpoint_ref = endpoints[identity]
        order, order_ref = orders[identity]
        state, state_ref = states[identity]
        bind(original)
        bind(order)
        bind(state)
        actual_master = ref(original["master"]["path"])
        if actual_master["sha256"] != original["master"]["sha256"]:
            raise ValueError("Master hash differs from accepted input: " + identity)
        for recipe in (order, state):
            if recipe["master"]["sha256"] != actual_master["sha256"] or recipe["master"]["path"] != actual_master["path"]:
                raise ValueError("Derivative master binding differs: " + identity)
        if order_receipts[identity][0]["sourceSHA256"] != actual_master["sha256"] or state_receipts[identity]["masterHashBefore"] != actual_master["sha256"]:
            raise ValueError("Structural receipt master binding differs: " + identity)
        tables = {}
        provenance = []
        seed_tables = {}
        for position, record in enumerate(seed["records"]):
            seed_tables.setdefault(record["table"], []).append((record["record"], position))
        expected_names = {table["name"] for table in endpoint["tables"]}
        autoincrement = next((position for position, table in enumerate(endpoint["tables"]) if "AUTOINCREMENT" in table["create_sql"].upper()), None)
        if autoincrement is not None:
            expected_names.add("sqlite_sequence")
        if seed["journal"]:
            expected_names.add("migration")
        with sqlite3.connect((ROOT / actual_master["path"]).as_uri() + "?mode=ro&immutable=1", uri=True) as connection:
            names = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            for name in names:
                columns = [row[1] for row in connection.execute("PRAGMA table_info(" + quote(name) + ")")]
                rows = sorted((dict(zip(columns, row)) for row in connection.execute("SELECT * FROM " + quote(name))), key=canonical)
                tables[name] = {"columns": columns, "rows": rows}
                if name not in expected_names:
                    findings.append({"schemaID": identity, "pointer": "/tables/" + escape(name), "reason": "table absent from independent endpoint and journal metadata"})
                expected_rows = [row for row, _ in seed_tables.get(name, [])]
                if name == "migration":
                    expected_rows = [{"id": value, "time_completed": seed["journal"]["time_completed"]} for value in seed["journal"]["completed_ids"]]
                if sorted(expected_rows, key=canonical) != rows:
                    findings.append({"schemaID": identity, "pointer": "/tables/" + escape(name) + "/rows", "reason": "actual rows differ from independent seed/journal rows"})
                for row_index, row in enumerate(rows):
                    matched = next(((record, position) for record, position in seed_tables.get(name, []) if record == row), None)
                    for column, value in row.items():
                        pointer = "/tables/" + escape(name) + "/rows/" + str(row_index) + "/" + escape(column)
                        origin = None
                        classification = "unknown"
                        if matched:
                            origin = ref(seed_ref["path"], seed_ref["pointer"] + "/records/" + str(matched[1]) + "/record/" + escape(column))
                            classification = "synthetic"
                        if name == "migration" and row in expected_rows:
                            origin = ref(seed_ref["path"], seed_ref["pointer"] + ("/journal/completed_ids/" + str(seed["journal"]["completed_ids"].index(row["id"])) if column == "id" else "/journal/time_completed"))
                            classification = "journal-metadata"
                        provenance.append({"scope": "master", "pointer": pointer, "classification": classification, "sensitivity": sensitivity(column), "origin": origin, "derivation": "exact accepted scalar" if origin else "unresolved"})
                        if not origin:
                            findings.append({"schemaID": identity, "pointer": pointer, "reason": "unknown scalar provenance"})
                if not rows:
                    implicit = name == "sqlite_sequence" and autoincrement is not None
                    provenance.append({"scope": "master", "pointer": "/tables/" + escape(name) + "/rows", "classification": "journal-metadata" if implicit else "empty-sensitive-table" if name in {"credential", "credentials", "account", "accounts", "share", "session_share"} else "synthetic", "origin": ref(endpoint_ref["path"], endpoint_ref["pointer"] + "/tables/" + str(autoincrement) + "/create_sql") if implicit else endpoint_ref, "derivation": "SQLite implicitly creates sqlite_sequence for AUTOINCREMENT; no seeded rows allocate sequence values" if implicit else "endpoint table has no independent seed rows"})
            for missing in sorted(expected_names - set(names)):
                findings.append({"schemaID": identity, "pointer": "/tables/" + escape(missing), "reason": "independent endpoint/journal table absent from master"})
        for scope, recipe, source in [("r02", order, order_ref), ("r03", state, state_ref)]:
            for pointer, value in leaves(recipe):
                provenance.append({"scope": scope, "pointer": "/derivatives/" + scope + pointer, "classification": "synthetic", "sensitivity": sensitivity(pointer.rsplit("/", 1)[-1]), "origin": ref(source["path"], source["pointer"] + pointer), "derivation": "exact accepted independent derivative recipe scalar"})
        after = hashlib.sha256((ROOT / actual_master["path"]).read_bytes()).hexdigest()
        if after != actual_master["sha256"]:
            raise ValueError("Master changed during read-only inventory: " + identity)
        cases[identity] = {
            "lineage": original["lineage"], "master": actual_master, "outcome": original["outcome"],
            "runtime": {"r01": original["outcome"], "r02": "selected-native-observation" if identity == native else "structural", "r03": "structural-storage"},
            "bindings": {"r01": original_ref, "r02Recipe": order_ref, "r02Receipt": order_receipts[identity][1], "r03Recipe": state_ref, "r03Receipt": ref(R03 + "structural-attempt3.json", "/cases/" + escape(identity)), "seed": seed_ref, "endpoint": endpoint_ref, "journal": journal},
            "tables": tables, "derivatives": {"r02": order, "r03": state}, "provenance": provenance,
            "masterHashAfter": after,
            "sqliteSequence": "present; inventoried with all tables" if "sqlite_sequence" in tables else "absent; sqlite_master contains no sqlite_sequence table",
        }
    return {
        "version": 1, "task": "M0.49.r04", "dependencies": [dependencies[key] for key in sorted(dependencies)],
        "counts": {"masters": len(cases), "lineages": dict(sorted(Counter(case["lineage"] for case in cases.values()).items())), "outcomes": dict(sorted(Counter(case["outcome"] for case in cases.values()).items()))},
        "cases": cases, "findings": findings,
        "limits": ["Candidate inventory only; acceptance requires a separately frozen independent oracle and independent tests.", "r02 and r03 are separate derivative recipes, never a merged database.", "No new Original or native application execution; r02 native observation is confined to " + native + ".", "r03 supports structural storage only; r01 preserves previously accepted immutable-input readback outcomes.", "Sensitive content is accepted only through exact independent origins; lexical appearance is not provenance."],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise ValueError("Output already exists; choose a fresh candidate path")
    result = build()
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"output": str(output), "cases": len(result["cases"]), "findings": len(result["findings"])}))


if __name__ == "__main__":
    main()
