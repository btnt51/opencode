"""Execute endpoint DDL only in fresh SQLite memory databases; no rows or migrations."""
import json
import hashlib
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
endpoints = json.loads((ROOT / "executable-endpoints-draft.json").read_text())["endpoints"]
snapshots = json.loads((ROOT / "structural-snapshots-draft.json").read_text())
envelopes = json.loads((ROOT / "journal-envelopes-draft.json").read_text())["envelopes"]
by_state = {snapshot["schema_id"]: snapshot for snapshot in snapshots}
report_path = ROOT / "structural-validation-attempt7.json"
if report_path.exists():
    raise SystemExit("attempt7 report already exists; refusing to overwrite immutable evidence")
report = {"evidence_kind": "K", "runtime_executed": False, "sqlite_ddl_executed": True, "operation": "fresh SQLite :memory: connections; foreign_keys on; final DDL only; no records, migration replay, attached DB, or application", "sqlite_version": sqlite3.sqlite_version, "input_tool_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in ["source-index.json", "revision-operations.json", "structural-snapshots-draft.json", "executable-endpoints-draft.json", "journal-envelopes-draft.json", "render-endpoints.py", "model.py", "validate-endpoints.py"]}, "cases": [], "status": "in_progress"}

def save_report():
    report_path.write_text(json.dumps(report, indent=2) + "\n")

def tokens(sql):
    return re.findall(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|[A-Za-z_][A-Za-z_0-9]*|\d+|[^\s]", sql)

def norm_default(value):
    if value is None:
        return None
    return tuple(token.upper() if token[:1] not in "'\"`" else token for token in tokens(value))

def action(sql, kind):
    match = re.search(r"\bON\s+" + kind + r"\s+(NO\s+ACTION|SET\s+NULL|SET\s+DEFAULT|CASCADE|RESTRICT)", sql, re.IGNORECASE)
    return re.sub(r"\s+", " ", match.group(1).upper()) if match else "NO ACTION"

def expected_fk_groups(table):
    result = [];constraints = [value for value in table.get("constraints", []) if re.search(r"\bFOREIGN\s+KEY\b", value, re.IGNORECASE)];constraint_index=0
    for fk in table.get("foreign_keys", []):
        if fk.get("inline"):
            source=fk["definition_sql"]
        else:
            source=constraints[constraint_index] if constraint_index<len(constraints) else fk["definition_sql"]
            constraint_index+=1
        result.append(tuple((fk["references_table"], local, fk["references_columns"][position], action(source, "UPDATE"), action(source, "DELETE"), "NONE") for position, local in enumerate(fk["columns"])))
    return sorted(result)

def actual_fk_groups(connection, table_name):
    rows = connection.execute(f"PRAGMA foreign_key_list({quote(table_name)})").fetchall()
    grouped = {}
    for row in rows:
        grouped.setdefault(row[0], []).append(row)
    return sorted(tuple((row[2], row[3], row[4], row[5].upper(), row[6].upper(), row[7].upper()) for row in sorted(group, key=lambda item: item[1])) for group in grouped.values())

def quote(identifier):
    return '"' + identifier.replace('"', '""') + '"'

def execute(connection, sql, record):
    record["outcome"] = "pending"
    try:
        connection.execute(sql)
    except Exception:
        record["outcome"] = "failed"
        raise
    record["outcome"] = "success"

def validate(case):
    saved=case["report_case"]
    connection = sqlite3.connect(":memory:")
    try:
        pragma={"kind":"pragma","name":"foreign_keys","sql":"PRAGMA foreign_keys = ON"}
        case["statements"].append(pragma);execute(connection,pragma["sql"],pragma)
        if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise ValueError("foreign_keys pragma did not enable")
        if case["endpoint"].get("unresolved_structural_facts"):
            raise ValueError("endpoint has unresolved structural facts")
        for table in case["endpoint"]["tables"]:
            record={"kind":"table","name":table["name"],"source_evidence":table.get("create_table_evidence"),"sql":table["create_table_sql"]}
            case["statements"].append(record);execute(connection,table["create_table_sql"],record)
        record={"kind":"journal_envelope","name":case["envelope"]["id"],"source_evidence":case["envelope"].get("evidence"),"sql":case["envelope"]["ddl"]}
        case["statements"].append(record);execute(connection,case["envelope"]["ddl"],record)
        for table in case["endpoint"]["tables"]:
            for index in table["create_index_sql"]:
                record={"kind":"index","name":index["name"],"source_evidence":index.get("evidence"),"sql":index["sql"]}
                case["statements"].append(record);execute(connection,index["sql"],record)

        expected_snapshot = by_state[case["endpoint"]["schema_id"]]
        saved["schema_metadata"]=[]
        for table in expected_snapshot["tables"]:
            name = table["name"]
            columns = connection.execute(f"PRAGMA table_info({quote(name)})").fetchall()
            expected_columns = table["columns"]
            if len(columns) != len(expected_columns):
                raise ValueError(f"{name}: column count mismatch")
            for actual, expected in zip(columns, expected_columns):
                expected_pk_rank = table["primary_key"].index(expected["name"]) + 1 if expected["name"] in table["primary_key"] else 0
                if (actual[1], actual[2].lower(), actual[3], norm_default(actual[4]), actual[5]) != (expected["name"], expected["type"].lower(), int(expected["not_null"]), norm_default(expected["default_sql"]), expected_pk_rank):
                    raise ValueError(f"{name}.{expected['name']}: column metadata mismatch")
            if actual_fk_groups(connection, name) != expected_fk_groups(table):
                raise ValueError(f"{name}: foreign-key metadata mismatch")
            listed = connection.execute(f"PRAGMA index_list({quote(name)})").fetchall()
            explicit = {index["name"]: index for index in table["indexes"]}
            actual_explicit = {row[1]: row for row in listed if row[3] == "c"}
            index_metadata=[]
            for row in listed:
                index_metadata.append({"index_list":list(row),"index_info":[list(value) for value in connection.execute(f"PRAGMA index_info({quote(row[1])})").fetchall()],"index_xinfo":[list(value) for value in connection.execute(f"PRAGMA index_xinfo({quote(row[1])})").fetchall()]})
            metadata={"table":name,"columns":[list(row) for row in columns],"foreign_keys":[list(row) for row in connection.execute(f"PRAGMA foreign_key_list({quote(name)})").fetchall()],"indexes":index_metadata}
            saved["schema_metadata"].append(metadata)
            if set(actual_explicit) != set(explicit):
                raise ValueError(f"{name}: explicit index names mismatch")
            for index_name, expected in explicit.items():
                actual = actual_explicit[index_name]
                cols = [row[2] for row in connection.execute(f"PRAGMA index_info({quote(index_name)})").fetchall()]
                xinfo=[row for row in connection.execute(f"PRAGMA index_xinfo({quote(index_name)})").fetchall() if row[5]]
                terms=expected.get("terms_sql",[])
                expected_order=[]
                for term in terms:
                    collate=re.search(r"\bCOLLATE\s+(`[^`]+`|\"[^\"]+\"|[A-Za-z_][A-Za-z0-9_]*)",term,re.IGNORECASE)
                    descending=bool(re.search(r"\bDESC\s*$",term,re.IGNORECASE))
                    expected_order.append((int(descending),collate.group(1).strip('`\"').upper() if collate else "BINARY"))
                actual_order=[(row[3],row[4].upper()) for row in xinfo]
                if bool(actual[2]) != bool(expected["unique"]) or bool(actual[4]) != bool(expected["where_sql"]) or cols != expected["columns"] or actual_order!=expected_order:
                    raise ValueError(f"{name}.{index_name}: index metadata mismatch")
            unique_constraints = sum(bool(re.search(r"\bUNIQUE\b", value, re.IGNORECASE)) for value in table.get("constraints", []))
            unique_constraints += sum(bool(re.search(r"\bUNIQUE\b", value["definition_sql"], re.IGNORECASE)) for value in table["columns"])
            if sum(row[3] == "u" for row in listed) != unique_constraints:
                raise ValueError(f"{name}: constraint-created unique index count mismatch")
        saved["journal_metadata"]=[list(row) for row in connection.execute(f"PRAGMA table_info({quote(case['envelope']['id'] if case['envelope']['id']=='modern' else '__drizzle_migrations')})").fetchall()]
        return {"outcome": "success", "sqlite_master_tables": [list(row) for row in connection.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table','index') ORDER BY type, name").fetchall()]}
    finally:
        connection.close()

for endpoint in endpoints:
    for envelope in envelopes:
        case = {"schema_id": endpoint["schema_id"], "envelope_id": envelope["id"], "statements": [], "endpoint_source": endpoint["schema_id"], "journal_source": envelope.get("evidence")}
        report["cases"].append(case)
        try:
            case["result"] = validate({"endpoint": endpoint, "envelope": envelope, "statements": case["statements"], "report_case":case})
        except Exception as error:
            case["outcome"] = "failed"
            case["error"] = str(error)
            report["status"] = "failed"
            save_report()
            raise SystemExit(1)
        case["outcome"] = "success"
        save_report()
report["status"] = "structural_ddl_only_pass"
report["interpretation"] = "SQLite structural DDL observation only. No records were inserted; no populated FK behavior, migration, preservation, or application readback is established."
save_report()
