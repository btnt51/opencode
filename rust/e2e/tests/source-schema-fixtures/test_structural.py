import collections
import hashlib
import json
import sqlite3
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[4]
INPUTS = REPO / "specs/evidence/rust-m0r1-source-schema-fixtures/public-phase-b"
OWNED = Path(__file__).resolve().parent
MASTERS = OWNED / "masters"
RESULTS = OWNED / "structural-results.json"
EXPECTED_MANIFEST_SHA256 = "ae41e010236a72a25de420e766aec3aafac215d805fff8122effddc815ce5db7"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_inputs():
    manifest_path = INPUTS / "manifest.json"
    manifest_hash = sha256(manifest_path)
    if manifest_hash != EXPECTED_MANIFEST_SHA256:
        raise AssertionError("public fixture manifest hash mismatch")
    manifest = json.loads(manifest_path.read_text())
    documents = {}
    for artifact in manifest["artifacts"]:
        path = INPUTS / artifact["name"]
        payload = path.read_bytes()
        actual_hash = hashlib.sha256(payload).hexdigest()
        if len(payload) != artifact["bytes"] or actual_hash != artifact["sha256"]:
            raise AssertionError("public fixture artifact does not match manifest")
        documents[artifact["name"]] = json.loads(payload)
    return manifest_hash, documents


def master_name(schema_id):
    return schema_id.replace(":", "_").replace("/", "_") + ".db"


def expected_tables(case):
    tables = {table["name"]: table for table in case["tables"]}
    if case.get("journal") is not None:
        tables["migration"] = {"name": "migration", "create_sql": "CREATE TABLE migration (id TEXT PRIMARY KEY, time_completed INTEGER NOT NULL)", "indexes_sql": []}
    return tables


def expected_rows(case):
    rows = collections.defaultdict(list)
    for item in case["records"]:
        rows[item["table"]].append(item["record"])
    journal = case.get("journal")
    if journal is not None:
        rows["migration"].extend(
            {"id": migration_id, "time_completed": journal["time_completed"]}
            for migration_id in journal["completed_ids"]
        )
    return rows


def insert_record(connection, table, record):
    columns = list(record)
    quoted_table = '"' + table.replace('"', '""') + '"'
    quoted_columns = ", ".join('"' + column.replace('"', '""') + '"' for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    connection.execute(
        f"INSERT INTO {quoted_table} ({quoted_columns}) VALUES ({placeholders})",
        [record[column] for column in columns],
    )


def verify_master(path, case):
    tables = expected_tables(case)
    rows = expected_rows(case)
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        actual_tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if actual_tables != set(tables):
            raise AssertionError("database table membership differs from fixture")

        for table_name, table in tables.items():
            actual_indexes = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = ? AND sql IS NOT NULL",
                    (table_name,),
                )
            }
            expected_indexes = {index["name"] for index in table.get("indexes_sql", [])}
            if actual_indexes != expected_indexes:
                raise AssertionError("database index membership differs from fixture")

            columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{table_name}")')]
            actual_records = []
            for row in connection.execute(f'SELECT * FROM "{table_name}"'):
                actual_records.append(dict(zip(columns, row)))
            if len(actual_records) != len(rows[table_name]):
                raise AssertionError("database rows differ from fixture")
            unmatched = list(actual_records)
            for expected_record in rows[table_name]:
                match = next(
                    (
                        index
                        for index, actual_record in enumerate(unmatched)
                        if all(actual_record[column] == value for column, value in expected_record.items())
                    ),
                    None,
                )
                if match is None:
                    raise AssertionError("database rows differ from fixture")
                unmatched.pop(match)

        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise AssertionError("SQLite integrity check failed")
        foreign_key_violations = list(connection.execute("PRAGMA foreign_key_check"))
        if foreign_key_violations:
            raise AssertionError("SQLite foreign key check failed")
        return {"tables": len(tables), "rows": sum(map(len, rows.values())), "integrity": "ok", "foreign_keys": "ok"}
    finally:
        connection.close()


def create_master(path, case):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    tables = expected_tables(case)
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        for table in case["tables"]:
            connection.execute(table["create_sql"])
        if case.get("journal") is not None:
            connection.execute("CREATE TABLE migration (id TEXT PRIMARY KEY, time_completed INTEGER NOT NULL)")
        for table in case["tables"]:
            for index in table.get("indexes_sql", []):
                connection.execute(index["sql"])
        for item in case["records"]:
            insert_record(connection, item["table"], item["record"])
        journal = case.get("journal")
        if journal is not None:
            for migration_id in journal["completed_ids"]:
                insert_record(connection, "migration", {"id": migration_id, "time_completed": journal["time_completed"]})
        connection.commit()
    finally:
        connection.close()
    if len(tables) != len(case["tables"]) + (case.get("journal") is not None):
        raise AssertionError("fixture table construction mismatch")


class StructuralFixtureTests(unittest.TestCase):
    def test_build_and_verify_all_closed_master_databases(self):
        manifest_hash, documents = load_inputs()
        construct = documents["construct.json"]
        cases = construct["cases"]
        self.assertEqual(117, len(cases))
        self.assertEqual(117, construct["fixture_count"])

        results = {
            "manifest_sha256": manifest_hash,
            "input_hashes": {item["name"]: item["sha256"] for item in json.loads((INPUTS / "manifest.json").read_text())["artifacts"]},
            "case_count": len(cases),
            "cases": [],
            "terminal": "running",
        }
        MASTERS.mkdir(parents=True, exist_ok=True)
        try:
            for case in cases:
                path = MASTERS / master_name(case["schema_id"])
                create_master(path, case)
                verified = verify_master(path, case)
                results["cases"].append(
                    {
                        "schema_id": case["schema_id"],
                        "fixture_id": case["fixture_id"],
                        "master": path.name,
                        "sha256": sha256(path),
                        **verified,
                        "terminal": "passed",
                    }
                )
        except Exception as error:
            results["terminal"] = "failed"
            results["failure"] = {"type": type(error).__name__, "message": str(error)}
            RESULTS.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
            raise

        results["terminal"] = "passed"
        RESULTS.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
        self.assertEqual(117, len(results["cases"]))
        self.assertTrue(all(len(item["sha256"]) == 64 for item in results["cases"]))


if __name__ == "__main__":
    unittest.main()
