#!/usr/bin/env python3
"""Public, recipe-driven checks for source fixture state."""

import argparse
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path


EXPECTED_COUNTS = {
    "cases": 117,
    "instructionCases": 55,
    "kvCases": 25,
    "modernWriterCases": 20,
    "historicalKVWriterAbsent": 5,
    "claimFields": 29,
    "modern-claim": 20,
    "resumeCounter": 14,
    "historical-suspension": 8,
    "next-import": 1,
    "instructionTables": {
        "session_context_epoch": 21,
        "instruction_blob": 26,
        "instruction_entry": 34,
        "instruction_state": 26,
        "session_context_entry": 5,
        "instruction_checkpoint": 8,
    },
}


class CheckFailure(Exception):
    def __init__(self, requirement, message):
        super().__init__(message)
        self.requirement = requirement


def require(condition, requirement, message):
    if not condition:
        raise CheckFailure(requirement, message)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def quote(name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name), "IS05", "invalid SQL identifier")
    return '"' + name + '"'


def where_clause(where):
    require(isinstance(where, dict) and bool(where), "IS05", "empty or invalid where clause")
    names = list(where)
    return " AND ".join(f"{quote(name)} = ?" for name in names), [where[name] for name in names]


def apply_operation(connection, case, operation):
    table = operation.get("table")
    require(table in case["schema"], "IS05", "operation table is not in the approved schema")
    columns = set(case["schema"][table]["columns"])
    action = operation.get("action")
    if action == "insert":
        record = operation.get("record")
        require(isinstance(record, dict) and set(record) <= columns and bool(record), "IS05", "invalid insert record columns")
        names = list(record)
        connection.execute(
            f"INSERT INTO {quote(table)} ({', '.join(quote(name) for name in names)}) VALUES ({', '.join('?' for _ in names)})",
            [record[name] for name in names],
        )
        return
    if action == "update":
        values = operation.get("values")
        require(isinstance(values, dict) and set(values) <= columns and bool(values), "IS05", "invalid update columns")
        clause, parameters = where_clause(operation.get("where"))
        names = list(values)
        cursor = connection.execute(
            f"UPDATE {quote(table)} SET {', '.join(f'{quote(name)} = ?' for name in names)} WHERE {clause}",
            [values[name] for name in names] + parameters,
        )
        require(cursor.rowcount > 0, "IS05", "update did not match a row")
        return
    raise CheckFailure("IS05", "unsupported operation action")


def readback(connection, case, check):
    table = check.get("table")
    require(table in case["schema"], "IS05", "readback table is not in the approved schema")
    values = check.get("values")
    require(isinstance(values, dict) and set(values) <= set(case["schema"][table]["columns"]), "IS05", "invalid readback columns")
    clause, parameters = where_clause(check.get("where"))
    columns = list(values)
    rows = connection.execute(
        f"SELECT {', '.join(quote(name) for name in columns)} FROM {quote(table)} WHERE {clause}", parameters
    ).fetchall()
    require(len(rows) == 1, "IS05", "readback did not identify exactly one row")
    actual = dict(zip(columns, rows[0]))
    require(actual == values, "IS05", f"readback values differ for {table}")


def check_schema(connection, case):
    for table, expected in case["schema"].items():
        table_info = connection.execute(f"PRAGMA table_info({quote(table)})").fetchall()
        actual_columns = [row[1] for row in table_info]
        require(actual_columns == expected["columns"], "IS01", f"column schema differs for {table}")
        actual_fks = sorted(
            ({"column": row[3], "targetTable": row[2], "targetColumn": row[4]} for row in connection.execute(f"PRAGMA foreign_key_list({quote(table)})")),
            key=lambda item: (item["column"], item["targetTable"], item["targetColumn"]),
        )
        expected_fks = sorted(expected["foreignKeys"], key=lambda item: (item["column"], item["targetTable"], item["targetColumn"]))
        require(actual_fks == expected_fks, "IS01", f"foreign-key schema differs for {table}")


def utf16_namespace(plugin_id):
    return plugin_id.encode("utf-16-be").hex()


def check_logical_relations(connection, case):
    for relation in case["relations"]["instructionSessions"]:
        table = relation["table"]
        require(table in case["schema"], "IS02", "instruction session table is absent from approved schema")
        cursor = connection.execute(
            f"SELECT {quote('session_id')} FROM {quote(table)} WHERE {quote('session_id')} = ?",
            (relation["sessionID"],),
        )
        require(cursor.fetchone() == (relation["sessionID"],), "IS02", "instruction session reference missing")
        session_table = relation["sessionTable"]
        require(session_table in case["schema"], "IS02", "instruction owner session table is absent from approved schema")
        owner = connection.execute(
            f"SELECT {quote('id')} FROM {quote(session_table)} WHERE {quote('id')} = ?", (relation["sessionID"],)
        ).fetchone()
        require(owner == (relation["sessionID"],), "IS02", "instruction owner session is missing")

    for relation in case["relations"]["blobReferences"]:
        state = connection.execute(
            f"SELECT {quote('initial_values')}, {quote('current_values')} FROM {quote('instruction_state')} WHERE {quote('session_id')} = ?",
            (relation["sessionID"],),
        ).fetchone()
        require(state is not None, "IS02", "instruction state missing for blob reference")
        for encoded in state:
            mapping = json.loads(encoded)
            require(mapping.get(relation["sourceKey"]) == relation["hash"], "IS02", "instruction state hash reference differs")
        require(hashlib.sha256(relation["canonicalJSON"].encode("utf-8")).hexdigest() == relation["hash"], "IS02", "canonical instruction blob hash differs")
        blob = connection.execute(
            f"SELECT {quote('value')} FROM {quote('instruction_blob')} WHERE {quote('hash')} = ?",
            (relation["hash"],),
        ).fetchone()
        require(blob == (relation["canonicalJSON"],), "IS02", "instruction blob value differs")

    plugin_keys = []
    for item in case["pluginNamespaces"]:
        namespace = utf16_namespace(item["pluginID"])
        expected_key = f"plugin:{namespace}:{item['localKey']}"
        require(expected_key == item["storedKey"], "IS03", "plugin stored key differs")
        require(expected_key not in plugin_keys, "IS03", "plugin namespace collision")
        plugin_keys.append(expected_key)
        require(connection.execute("SELECT 1 FROM \"kv\" WHERE \"key\" = ?", (expected_key,)).fetchone() is not None, "IS03", "plugin KV entry missing")
    require(len(plugin_keys) == len(set(plugin_keys)), "IS03", "plugin namespaces are not isolated")

    notification = case["relations"]["jobNotification"]
    if notification:
        key = notification["kvKey"]
        marker = connection.execute("SELECT value FROM \"kv\" WHERE \"key\" = ?", (key,)).fetchone()
        require(marker is not None, "IS03", "job KV marker missing")
        marker_data = json.loads(marker[0])
        require(marker_data.get("notificationID") == notification["notificationID"], "IS03", "job notification ID differs")
        message = connection.execute(
            "SELECT session_id, type FROM \"session_message\" WHERE \"id\" = ?", (notification["notificationID"],)
        ).fetchone()
        require(message == (notification["sessionID"], "synthetic"), "IS03", "job notification is not a synthetic message in the same session")


def validate_counts(candidate):
    require(candidate.get("counts") == EXPECTED_COUNTS, "IS01", "candidate counts differ from the public expected counts")
    cases = candidate.get("cases")
    require(isinstance(cases, list) and len(cases) == EXPECTED_COUNTS["cases"], "IS01", "case count differs")
    require(len({case.get("schemaID") for case in cases}) == len(cases), "IS01", "schema IDs are not unique")
    outcomes = {}
    for case in cases:
        outcome = case.get("originalOutcome")
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
    require(outcomes == {"positive_readback": 101, "expected_rejection": 16}, "IS01", "original outcome counts differ")

    actual = {
        "instructionCases": sum(case["applicability"]["instructions"] != "absent" for case in cases),
        "kvCases": sum("kv" in case["schema"] for case in cases),
        "modernWriterCases": sum(bool(case["pluginNamespaces"] or case["relations"]["jobNotification"]) for case in cases),
        "historicalKVWriterAbsent": sum(case["lineage"] == "historical" and "kv" in case["schema"] and not case["pluginNamespaces"] and not case["relations"]["jobNotification"] for case in cases),
        "claimFields": sum("time_suspended" in case.get("schema", {}).get("session", {}).get("columns", []) or "time_suspended" in case.get("schema", {}).get("session_v2", {}).get("columns", []) for case in cases),
        "modern-claim": sum(case["applicability"]["claim"]["applicability"] == "modern-claim" for case in cases),
        "resumeCounter": sum("resume_attempts" in case.get("schema", {}).get("session_v2", {}).get("columns", []) for case in cases),
        "historical-suspension": sum(case["applicability"]["claim"]["applicability"] == "historical-suspension" for case in cases),
        "next-import": sum(case["applicability"]["claim"]["applicability"] == "next-import" for case in cases),
        "instructionTables": {
            table: sum(table in case["schema"] for case in cases)
            for table in EXPECTED_COUNTS["instructionTables"]
        },
    }
    require(actual == {key: EXPECTED_COUNTS[key] for key in actual}, "IS01", "recomputed applicability/schema cohort counts differ")


def inspect_case(root, case, temporary_root, index):
    schema_id = case["schemaID"]
    master = root / case["master"]["path"]
    require(digest(master) == case["master"]["sha256"], "IS05", "master hash differs before copy")
    copy_path = temporary_root / f"{index:03d}.db"
    shutil.copyfile(master, copy_path)
    copy_hash_before = digest(copy_path)
    require(copy_hash_before == case["master"]["sha256"], "IS05", "byte-for-byte copy hash differs")
    try:
        with sqlite3.connect(copy_path) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            require(connection.execute("PRAGMA foreign_keys").fetchone() == (1,), "IS05", "foreign keys are not enabled")
            check_schema(connection, case)
            for operation in case["operations"]:
                apply_operation(connection, case, operation)
            for check in case["readback"]:
                readback(connection, case, check)
            check_logical_relations(connection, case)
            require(connection.execute("PRAGMA quick_check").fetchone() == ("ok",), "IS05", "SQLite quick_check failed")
            require(connection.execute("PRAGMA foreign_key_check").fetchall() == [], "IS05", "SQLite foreign-key check failed")
        require(not copy_path.with_name(copy_path.name + "-journal").exists(), "IS05", "journal remains after close")
        return {"schemaID": schema_id, "status": "passed", "masterHashBefore": case["master"]["sha256"], "copyHashBefore": copy_hash_before, "copyHashAfter": digest(copy_path), "readbackCount": len(case["readback"]), "temporaryCopy": str(copy_path)}
    except CheckFailure:
        raise
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise CheckFailure("IS05", f"safe public operation error ({type(error).__name__})") from None


def run(manifest_path, report_path):
    manifest_path = manifest_path.resolve()
    root = manifest_path.parents[3]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for item in manifest["decode"] + manifest["hashOnly"]:
        require(digest(root / item["path"]) == item["sha256"], "IS01", "manifest-listed public digest differs")
    decoded = {item["role"]: item for item in manifest["decode"]}
    candidate_path = root / decoded["candidate"]["path"]
    require(digest(candidate_path) == decoded["candidate"]["sha256"], "IS01", "candidate digest differs from manifest")
    candidate = json.loads(candidate_path.read_text(encoding="utf-8"))
    validate_counts(candidate)

    statuses = {}
    with tempfile.TemporaryDirectory(prefix="fixture-state-") as temporary:
        temporary_root = Path(temporary)
        for index, case in enumerate(candidate["cases"]):
            try:
                result = inspect_case(root, case, temporary_root, index)
                statuses[case["schemaID"]] = result
            except CheckFailure as failure:
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(json.dumps({"status": "failed", "requirement": f"{case['schemaID']} {failure.requirement}", "error": str(failure), "completedCases": statuses}, indent=2) + "\n", encoding="utf-8")
                raise CheckFailure(f"{case['schemaID']} {failure.requirement}", str(failure)) from None
        require(len(statuses) == 117 and all(value["status"] == "passed" for value in statuses.values()), "IS06", "not all cases passed")

    for result in statuses.values():
        require(not Path(result["temporaryCopy"]).exists(), "IS05", f"temporary copy remains after context: {result['schemaID']}")
        result["temporaryRootAbsent"] = not Path(result["temporaryCopy"]).parent.exists()
        del result["temporaryCopy"]
    require(all(result["temporaryRootAbsent"] for result in statuses.values()), "IS05", "temporary root remains after context")
    for case in candidate["cases"]:
        require(digest(root / case["master"]["path"]) == case["master"]["sha256"], "IS05", f"master hash differs after copy: {case['schemaID']}")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps({"status": "passed", "cases": statuses}, indent=2) + "\n", encoding="utf-8")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    arguments = parser.parse_args()
    try:
        return run(arguments.manifest, arguments.report)
    except CheckFailure as failure:
        report_path = arguments.report
        report_path.parent.mkdir(parents=True, exist_ok=True)
        if not report_path.exists():
            report_path.write_text(json.dumps({"status": "failed", "requirement": failure.requirement, "error": str(failure)}, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "failed", "requirement": failure.requirement, "error": str(failure)}), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as failure:
        print(json.dumps({"status": "failed", "requirement": "IS01", "error": f"safe public input error ({type(failure).__name__})"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
