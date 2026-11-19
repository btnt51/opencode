"""Freeze independent expectations without opening any SQLite master."""

from collections import Counter
import json
from pathlib import Path
import sqlite3


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent


def read(name):
    return json.loads((EVIDENCE / name).read_text())


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def materialize(construction, journal_ddl):
    db = sqlite3.connect(":memory:")
    try:
        for table in construction["tables"]:
            db.execute(table["create_sql"])
        journal = construction["journal"]
        if journal is not None:
            assert journal["envelope"] == "modern"
            db.execute(journal_ddl)
            db.executemany("INSERT INTO migration (id, time_completed) VALUES (?, ?)",
                           ((key, journal["time_completed"]) for key in journal["completed_ids"]))
        for item in construction["records"]:
            row = item["record"]
            columns = ", ".join(identifier(name) for name in row)
            placeholders = ", ".join("?" for _ in row)
            db.execute(f"INSERT INTO {identifier(item['table'])} ({columns}) VALUES ({placeholders})",
                       tuple(row.values()))
        expected = {}
        for (name,) in db.execute("SELECT name FROM sqlite_schema WHERE type = 'table' ORDER BY name"):
            cursor = db.execute(f"SELECT * FROM {identifier(name)}")
            columns = [column[0] for column in cursor.description]
            rows = [dict(zip(columns, values, strict=True)) for values in cursor]
            rows.sort(key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")))
            expected[name] = {"columns": columns, "rows": rows}
        return expected
    finally:
        db.close()


def freeze():
    fixture = "rust-m0r1-source-schema-fixtures"
    corpus = read(f"{fixture}/readback27-corpus.json")
    specification = read(f"{fixture}/phase-a/fixture-specifications-draft.json")
    construct = read(f"{fixture}/public-phase-b/construct.json")
    order = read("rust-m0r2-fixture-order/derivations.json")
    state = read("rust-m0r3-fixture-state/catalog.json")
    selected = read("rust-m0r2-fixture-order/verification-attempt3.json")["runtimeSelectedCase"]
    original = {row["schema_id"]: row for row in corpus["cases"]}
    construction = {row["schema_id"]: row for row in construct["cases"]}
    seeds = {row["schema_id"]: row for row in specification}
    order_cases = {row["schemaID"]: row for row in order["cases"]}
    state_cases = {row["schemaID"]: row for row in state["cases"]}
    assert len(original) == len(corpus["cases"]) == len(construct["cases"]) == len(specification) == len(order["cases"]) == len(state["cases"]) == 117
    assert original.keys() == construction.keys() == seeds.keys() == order_cases.keys() == state_cases.keys()
    results = {}
    for case in sorted(original):
        original_case = original[case]
        source = construction[case]
        seed = seeds[case]
        assert source["lineage"] == original_case["lineage"]
        assert source["records"] == seed["records"], case
        journal = source["journal"]
        if journal is None:
            assert not seed["journal_ids"], case
        else:
            assert journal["completed_ids"] == seed["journal_ids"], case
            assert journal["time_completed"] == seed["journal_time_completed"], case
        outcome = original_case["outcome"]
        results[case] = {
            "lineage": original_case["lineage"],
            "master": {**original_case["master"], "pointer": ""},
            "outcome": outcome,
            "tables": materialize(source, construct["modern_journal_ddl"]),
            "derivatives": {"r02": order_cases[case], "r03": state_cases[case]},
            "runtime": {
                "r01": outcome,
                "r02": "selected-native-observation" if case == selected else "structural",
                "r03": "structural-storage",
            },
        }
    assert Counter(c["lineage"] for c in results.values()) == {"current": 48, "historical": 57, "bridge": 10, "next": 2}
    assert Counter(c["outcome"] for c in results.values()) == {"positive_readback": 101, "expected_rejection": 16}
    return {"version": 1, "task": "M0.49.r04", "cases": results}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        oracle = freeze()
        json.dump(oracle, stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
