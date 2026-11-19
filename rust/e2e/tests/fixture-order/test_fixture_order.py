#!/usr/bin/env python3
"""Structural-only validation for the public fixture-order derivative oracle."""

import argparse
import hashlib
import json
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path


class CheckFailure(Exception):
    def __init__(self, requirement, message, case_id=None):
        self.requirement = requirement
        self.message = message
        self.case_id = case_id
        super().__init__(message)


def require(condition, requirement, message, case_id=None):
    if not condition:
        raise CheckFailure(requirement, message, case_id)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def identifier(value, requirement, case_id):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value) is not None,
            requirement, "invalid SQL identifier in public oracle", case_id)
    return '"' + value.replace('"', '""') + '"'


def pointer(document, pointer_value):
    current = document
    if pointer_value == "":
        return current
    for segment in pointer_value.lstrip("/").split("/"):
        segment = segment.replace("~1", "/").replace("~0", "~")
        current = current[int(segment)] if isinstance(current, list) else current[segment]
    return current


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_relation(connection, case_id, category, rows):
    for expected in rows:
        default_table = {"events": "event", "parts": "part"}.get(category)
        table = expected.get("table", default_table)
        require(table is not None, "EO02", f"{category}: missing table", case_id)
        quoted_table = identifier(table, "EO02", case_id)
        columns = {
            key: value
            for key, value in expected.items()
            if key not in ("table",)
        }
        key_columns = {
            "id": "id",
            "projectID": "project_id",
            "childID": "id",
            "parentID": "parent_id",
            "sessionID": "session_id",
            "messageID": "message_id",
            "aggregateID": "aggregate_id",
        }
        if category == "events":
            key_columns["sessionID"] = "aggregate_id"
        where = []
        values = []
        for key, value in columns.items():
            column_name = key_columns.get(key)
            require(column_name is not None, "EO02", f"{category}: unsupported public relation field", case_id)
            where.append(f"{identifier(column_name, 'EO02', case_id)} = ?")
            values.append(value)
        found = connection.execute(
            f"SELECT 1 FROM {quoted_table} WHERE {' AND '.join(where)} LIMIT 1", values
        ).fetchone()
        require(found is not None, "EO02", f"{category}: expected relation row missing", case_id)


def validate_order(connection, case_id, section, entries, approved_columns):
    for expected in entries:
        table = expected["table"]
        group_column = expected["groupColumn"]
        sort_columns = expected["sort"]
        require(table in approved_columns, "EO03", f"{section}: table is not approved", case_id)
        table_columns = approved_columns[table]
        require(group_column in table_columns and "id" in table_columns,
                "EO03", f"{section}: group/id column is not approved", case_id)
        require(all(column in table_columns for column in sort_columns),
                "EO03", f"{section}: sort column is not approved", case_id)
        order_sql = ", ".join(identifier(column, "EO03", case_id) for column in sort_columns)
        found = [row[0] for row in connection.execute(
            f"SELECT {identifier('id', 'EO03', case_id)} FROM {identifier(table, 'EO03', case_id)} "
            f"WHERE {identifier(group_column, 'EO03', case_id)} = ? ORDER BY {order_sql}",
            (expected["group"],),
        )]
        require(found == expected["ids"], "EO03", f"{section}: ordered IDs differ", case_id)


def check_case(case, applicability, repository_root, temporary_root):
    case_id = case["schemaID"]
    app = applicability["baseRelations"]
    master = repository_root / case["master"]["path"]
    require(master.is_file(), "EO01", "approved hash-only input is missing", case_id)
    actual_root_hash = sha256(master)
    require(actual_root_hash == case["master"]["sha256"], "EO01", "approved input hash differs", case_id)
    workcopy = temporary_root / f"{len(list(temporary_root.iterdir())):03d}.db"
    shutil.copyfile(master, workcopy)
    copied_hash = sha256(workcopy)
    require(copied_hash == case["master"]["sha256"], "EO01", "opaque workcopy hash differs", case_id)

    with sqlite3.connect(workcopy) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        require(connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1,
                "EO02", "foreign key enforcement is unavailable", case_id)
        table_names = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )}
        approved_columns = {}
        for table, oracle in app.items():
            approved_columns[table] = set(oracle["columns"])
            require(table in table_names, "EO01", f"approved table is absent: {table}", case_id)
            actual_columns = {row[1] for row in connection.execute(
                f"PRAGMA table_info({identifier(table, 'EO01', case_id)})"
            )}
            require(actual_columns == set(oracle["columns"]),
                    "EO01", f"approved table columns differ: {table}", case_id)
            actual_fks = {
                (row[3], row[2], row[4])
                for row in connection.execute(f"PRAGMA foreign_key_list({identifier(table, 'EO02', case_id)})")
            }
            expected_fks = {
                (fk["column"], fk["table"], fk["targetColumn"])
                for fk in oracle["foreignKeys"]
            }
            require(actual_fks == expected_fks, "EO02", f"foreign key declarations differ: {table}", case_id)

        event_status = case["eventStore"]["status"]
        if event_status == "absent":
            require("event" not in table_names, "EO01", "event table unexpectedly exists", case_id)
        else:
            require("event" in table_names, "EO01", "event table is missing", case_id)
            require(set(case["eventStore"]["declaredColumns"]).issubset(approved_columns["event"]),
                    "EO01", "event columns differ from declared event shape", case_id)

        for insert in case["inserts"]:
            table = insert["table"]
            record = insert["record"]
            require(table in approved_columns, "EO02", f"insert table is not approved: {table}", case_id)
            columns = list(record)
            require(set(columns).issubset(approved_columns[table]),
                    "EO02", f"insert contains an unapproved column: {table}", case_id)
            column_sql = ", ".join(identifier(column, "EO02", case_id) for column in columns)
            placeholders = ", ".join("?" for _ in columns)
            connection.execute(
                f"INSERT INTO {identifier(table, 'EO02', case_id)} ({column_sql}) VALUES ({placeholders})",
                [record[column] for column in columns],
            )

        require(connection.execute("PRAGMA quick_check").fetchone()[0] == "ok",
                "EO02", "SQLite quick_check failed", case_id)
        require(connection.execute("PRAGMA foreign_key_check").fetchone() is None,
                "EO02", "SQLite foreign_key_check found a violation", case_id)

        relations = case["relations"]
        for category in ("projectSessions", "parents", "messages", "parts", "events"):
            validate_relation(connection, case_id, category, relations[category])

        validate_order(connection, case_id, "application", case["order"]["application"], approved_columns)
        validate_order(connection, case_id, "fixtureOnly", case["order"]["fixtureOnly"], approved_columns)

        events = case["eventStore"].get("ordered", [])
        if event_status != "absent":
            require(len(events) == 2, "EO04", "event oracle must contain two ordered rows", case_id)
            require([event["seq"] for event in events] == [3, 4],
                    "EO04", "event sequence must be 3 then 4", case_id)
            event_inserts = [item["record"] for item in case["inserts"] if item["table"] == "event"]
            require([item["id"] for item in event_inserts] == [event["id"] for event in reversed(events)],
                    "EO04", "event insertion recipe is not reverse chronological", case_id)
            for expected in events:
                actual = connection.execute(
                    f"SELECT {identifier('type', 'EO04', case_id)}, {identifier('seq', 'EO04', case_id)}, "
                    f"{identifier('data', 'EO04', case_id)} FROM {identifier('event', 'EO04', case_id)} "
                    f"WHERE {identifier('id', 'EO04', case_id)} = ?",
                    (expected["id"],),
                ).fetchone()
                require(actual is not None, "EO04", "expected event row is missing", case_id)
                require(actual[0] == case["eventStore"]["storedType"] and actual[1] == expected["seq"],
                        "EO04", "stored event type or sequence differs", case_id)
                require(json.loads(actual[2]) == expected["payload"],
                        "EO04", "stored event payload differs", case_id)
            if "event_sequence" in table_names and "event_sequence" in approved_columns:
                watermark = connection.execute(
                    f"SELECT {identifier('seq', 'EO04', case_id)} FROM {identifier('event_sequence', 'EO04', case_id)} "
                    f"WHERE {identifier('aggregate_id', 'EO04', case_id)} = ?",
                    (events[0]["payload"]["sessionID"],),
                ).fetchone()
                require(watermark is not None and watermark[0] == case["eventStore"]["watermark"],
                        "EO04", "event covered watermark differs", case_id)

    require(sha256(master) == case["master"]["sha256"], "EO01", "source root hash changed", case_id)
    return {
        "schemaID": case_id,
        "sourceSHA256": actual_root_hash,
        "workcopySHA256BeforeInserts": copied_hash,
        "workcopySHA256AfterInserts": sha256(workcopy),
        "eventStatus": event_status,
        "observedEventIDs": [event["id"] for event in events],
    }


def run(manifest_path, report_path):
    repository_root = Path(__file__).resolve().parents[4]
    manifest_path = manifest_path.resolve()
    report_path = report_path.resolve()
    report = {"suite": "fixture-order-structural", "status": "failed", "passedCases": 0, "receipts": []}
    temporary_root = None
    try:
        manifest = load_json(manifest_path)
        require(manifest.get("story") == "1-035" and manifest.get("stage") == "structural derivative",
                "EO01", "unexpected public manifest identity")
        decoded = {}
        for entry in manifest["decode"]:
            path = repository_root / entry["path"]
            require(sha256(path) == entry["sha256"], "EO01", "approved public entry hash differs")
            decoded[entry["path"]] = load_json(path)
        derivations_path = "specs/evidence/rust-m0r2-fixture-order/derivations.json"
        applicability_path = "specs/evidence/rust-m0r2-fixture-order/applicability-attempt1.json"
        writers_path = "specs/evidence/rust-m0r2-fixture-order/event-writer-authorities.json"
        derivations = decoded[derivations_path]
        applicability_doc = decoded[applicability_path]
        writers = decoded[writers_path]
        cases = derivations["cases"]
        app_cases = {case["schemaID"]: case for case in applicability_doc["cases"]}
        require(len(cases) == 117 and len(app_cases) == 117 and len(manifest["hashOnly"]) == 117,
                "EO01", "public case count is not 117")
        outcomes = {}
        event_statuses = {"absent": 0, "populated": 0}
        for case in cases:
            outcome = case["acceptedOriginal"]["outcome"]
            outcomes[outcome] = outcomes.get(outcome, 0) + 1
            status = case["eventStore"]["status"]
            require(status in event_statuses, "EO01", "unknown event-store status", case["schemaID"])
            event_statuses[status] += 1
        require(outcomes == {"positive_readback": 101, "expected_rejection": 16},
                "EO01", "accepted Original outcome counts differ")
        require(event_statuses == {"absent": 20, "populated": 97},
                "EO01", "event-bearing/absent case counts differ")
        require(applicability_doc["counts"]["eventApplicable"] == 97 and
                applicability_doc["counts"]["eventAbsent"] == 20,
                "EO01", "public event applicability counts differ")
        require(len(writers["eventWriterBindings"]) == 5, "EO04", "writer authority set differs")
        for case in cases:
            if case["eventStore"]["status"] == "absent":
                continue
            writer = case["eventStore"]["writer"]
            authority = writers["eventWriterBindings"].get(writer)
            require(authority is not None and authority["storedType"] == case["eventStore"]["storedType"],
                    "EO04", "stored event type differs from public writer authority", case["schemaID"])

        manifest_roots = {entry["path"]: entry["sha256"] for entry in manifest["hashOnly"]}
        case_roots = {case["master"]["path"]: case["master"]["sha256"] for case in cases}
        require(manifest_roots == case_roots, "EO01", "manifest and derivative root hashes differ")
        initial_root_hashes = {
            path: sha256(repository_root / path) for path in manifest_roots
        }
        for path, expected in manifest_roots.items():
            require(initial_root_hashes[path] == expected, "EO01", "approved root hash differs")

        with tempfile.TemporaryDirectory(prefix="fixture-order-structural-") as temp_dir:
            temporary_root = Path(temp_dir)
            for case in cases:
                case_id = case["schemaID"]
                require(case_id in app_cases, "EO01", "case missing public applicability", case_id)
                app_case = app_cases[case_id]
                require(app_case["master"] == case["master"], "EO01", "case master identity differs", case_id)
                expected_events = 0 if case["eventStore"]["status"] == "absent" else 2
                require(len(case["relations"]["events"]) == expected_events,
                        "EO04", "event relation count differs", case_id)
                receipt = check_case(case, app_case, repository_root, temporary_root)
                report["receipts"].append(receipt)
                report["passedCases"] += 1
        require(not temporary_root.exists(), "EO01", "owned temporary directory was not cleaned")

        for path, expected in manifest_roots.items():
            require(sha256(repository_root / path) == expected == initial_root_hashes[path],
                    "EO01", "approved root hash changed after run")
        report["status"] = "passed"
        report["summary"] = "117/117 structural derivative cases passed"
    except CheckFailure as failure:
        report["failure"] = {
            "requirement": failure.requirement,
            "caseID": failure.case_id,
            "message": failure.message,
        }
    except Exception as failure:
        report["failure"] = {"requirement": "EO00", "caseID": None,
                             "message": f"sanitized runner failure ({type(failure).__name__})"}
    finally:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("suite", "status", "passedCases", "failure") if key in report},
                     ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.manifest, args.report))


if __name__ == "__main__":
    main()
