"""Render final schema DDL from the static endpoint model; never executes SQL."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
snapshots = json.loads((ROOT / "structural-snapshots-draft.json").read_text())

def quote(identifier):
    return '"' + identifier.replace('"', '""') + '"'

def has_inline(sql, phrase):
    return re.search(r"\b" + phrase + r"\b", sql, re.IGNORECASE) is not None

def patch_foreign_constraint(sql, foreign_key):
    tokens=re.findall(r"`(?:``|[^`])*`|\"(?:\"\"|[^\"])*\"|'(?:''|[^'])*'|[A-Za-z_][A-Za-z0-9_]*|[^\s]",sql)
    foreign=next(i for i in range(len(tokens)-1) if tokens[i].upper()=='FOREIGN' and tokens[i+1].upper()=='KEY')
    key=next(i for i in range(foreign+1,len(tokens)) if tokens[i].upper()=='KEY')
    local_open=next(i for i in range(key+1,len(tokens)) if tokens[i]=='(')
    local_close=next(i for i in range(local_open+1,len(tokens)) if tokens[i]==')')
    reference=next(i for i in range(local_close+1,len(tokens)) if tokens[i].upper()=='REFERENCES')
    ref_open=next(i for i in range(reference+1,len(tokens)) if tokens[i]=='(')
    ref_close=next(i for i in range(ref_open+1,len(tokens)) if tokens[i]==')')
    prefix=tokens[:local_open]
    suffix=tokens[ref_close+1:]
    rendered=prefix+['(']
    rendered.extend(token for position,name in enumerate(foreign_key['columns']) for token in (([','] if position else [])+[quote(name)]))
    rendered+=[')','REFERENCES',quote(foreign_key['references_table']),'(']
    rendered.extend(token for position,name in enumerate(foreign_key['references_columns']) for token in (([','] if position else [])+[quote(name)]))
    rendered+=[')']+suffix
    return ' '.join(rendered)

def render(table):
    definitions = [column["definition_sql"] for column in table["columns"]]
    constraints = list(table.get("constraints", []))
    foreign_constraints = [i for i, value in enumerate(constraints) if has_inline(value, r"FOREIGN\s+KEY")]
    foreign_keys = [value for value in table.get("foreign_keys", []) if not value.get("inline")]
    for index, constraint_index in enumerate(foreign_constraints):
        if index < len(foreign_keys):
            constraints[constraint_index] = patch_foreign_constraint(constraints[constraint_index], foreign_keys[index])
    for foreign_key in foreign_keys[len(foreign_constraints):]:
        constraints.append(patch_foreign_constraint(foreign_key["definition_sql"], foreign_key))

    has_primary = any(has_inline(value, r"PRIMARY\s+KEY") for value in constraints)
    has_primary = has_primary or any(has_inline(value, r"PRIMARY\s+KEY") for value in definitions)
    if table.get("primary_key") and not has_primary:
        constraints.append("PRIMARY KEY (" + ", ".join(quote(name) for name in table["primary_key"]) + ")")

    create = "CREATE TABLE " + quote(table["name"]) + " (\n  " + ",\n  ".join(definitions + constraints) + "\n);"
    indexes = []
    for index in table.get("indexes", []):
        sql = "CREATE " + ("UNIQUE " if index.get("unique") else "") + "INDEX " + quote(index["name"])
        terms = index.get("terms_sql") or [quote(name) for name in index.get("columns", [])]
        sql += " ON " + quote(table["name"]) + " (" + ", ".join(terms) + ")"
        if index.get("where_sql"):
            sql += " WHERE " + index["where_sql"]
        indexes.append({"sql": sql + ";", "evidence": index.get("evidence"), "name": index["name"]})
    return {"name": table["name"], "create_table_sql": create, "create_table_evidence": table.get("evidence"), "create_index_sql": indexes}

endpoints = []
for snapshot in snapshots:
    endpoints.append({
        "schema_id": snapshot["schema_id"],
        "lineage": snapshot["lineage"],
        "revision": snapshot.get("revision"),
        "tables": [render(table) for table in snapshot["tables"]],
        "unresolved_structural_facts": snapshot.get("unresolved_structural_facts", []),
        "construction_order": "Create all tables before indexes and fixture rows.",
        "qualification": "Static final DDL rendered from normalized endpoint model and authoritative source constraints; in-memory DDL validation required; not migration/application evidence.",
    })

(ROOT / "executable-endpoints-draft.json").write_text(json.dumps({
    "evidence_kind": "K",
    "runtime_executed": False,
    "source": "structural-snapshots-draft.json normalized endpoint models with original named/inline constraints retained",
    "rendering_policy": "Keep source column definitions and named table constraints exactly once. Normalize renamed FK target table from folded foreign-key model while preserving original constraint name, actions and suffix. Synthesize normalized PK/FK only if the original/inline form is absent. Preserve explicit indexes as separate statements.",
    "endpoints": endpoints,
}, indent=2) + "\n")
