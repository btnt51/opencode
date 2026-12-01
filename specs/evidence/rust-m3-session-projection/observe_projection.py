"""Inspect a stopped fixture database; perform declared projection losses on disposable copies."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


def quoted(name):
    return '"' + name.replace('"', '""') + '"'


def snapshot(db, manifest, selected):
    session = manifest["session"]
    authoritative = {}
    tables = db.execute("SELECT name FROM main.sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    for (name,) in tables.fetchall():
        sql = "SELECT * FROM main." + quoted(name)
        params = ()
        if name == "items":
            sql += " WHERE NOT(session=? AND id IN (" + ",".join("?" for _ in selected) + "))"
            params = (session, *selected)
        rows = [json.dumps(row, ensure_ascii=False, separators=(",", ":"), default=lambda blob: {"hex": blob.hex()})
                for row in db.execute(sql, params)]
        authoritative[name] = sorted(rows)
    # Untouched projections include legacy users, assistants, updated inputs,
    # Session metadata and the pre-existing event watermark.
    holes = ",".join("?" for _ in selected)
    for name in ("tui_sessions", "tui_sequence", "tui_items", "tui_messages"):
        sql = "SELECT * FROM tui." + quoted(name)
        params = ()
        if name in ("tui_items","tui_messages"):
            user = " AND json_extract(data,'$.type')='user'" if name == "tui_messages" else ""
            sql += " WHERE NOT(session=? AND id IN (" + holes + ")" + user + ")"
            params = (session,*selected)
        authoritative["tui."+name] = sorted(
            json.dumps(row,ensure_ascii=False,separators=(",",":")) for row in db.execute(sql,params)
        )
    checksum = hashlib.sha256(json.dumps(authoritative, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    facts = db.execute(
        "SELECT seq,event FROM main.admission_events WHERE session=? "
        "UNION ALL SELECT seq,event FROM main.inbox_events WHERE session=? ORDER BY seq", (session, session)
    ).fetchall()
    events = [json.loads(raw) for _, raw in facts]
    assert all(event["durable"]["seq"] == seq for (seq, _), event in zip(facts, events))
    present = {row[0] for row in db.execute("SELECT id FROM main.items WHERE session=?", (session,))}
    messages = {id_ for id_, raw in db.execute("SELECT id,data FROM tui.tui_messages WHERE session=?", (session,))
                if json.loads(raw)["type"] == "user"}
    observed = [*selected, *(manifest[key] for key in ("updated","legacy") if manifest.get(key))]
    modes = {item: mode for item, mode in db.execute(
        "SELECT a.item,g.mode FROM admission_events a JOIN inbox_generations g ON g.enqueue_id=json_extract(a.event,'$.id') AND a.item=g.item AND a.session=g.session WHERE a.session=?", (session,)
    )}
    return dict(authoritative_sha256=checksum, events=events, baseline_modes={k:modes.get(k) for k in observed}, rows={k: k in present for k in observed},
                user_projections={k: k in messages for k in observed})


def run(operation, path, manifest_path):
    base = Path(tempfile.gettempdir()).resolve()
    path = Path(path).resolve(strict=True)
    spec = Path(manifest_path).resolve(strict=True)
    if not all(p.is_relative_to(base) for p in (path,spec)):
        raise ValueError("expected closed temporary test profiles")
    if operation not in {"snapshot", "loss", "corrupt"}:
        raise ValueError("unknown fixture operation")
    profile = json.loads(spec.read_bytes())
    selected = [profile["pending"], profile["cancelled"], *profile["delivered"]]
    if not selected or len(selected) != len(set(selected)) or not all(isinstance(s,str) and s for s in selected):
        raise ValueError("expected unique fixture identities")
    session = profile["session"]
    mode = "?mode=ro" if operation == "snapshot" else "?mode=rw"
    sidecar = Path(str(path) + ".tui.sqlite").resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + mode, uri=True, timeout=1)) as db:
        if db.execute("PRAGMA main.application_id").fetchone() != (1295139121,):
            raise ValueError("not a native Session fixture")
        db.execute("ATTACH DATABASE ? AS tui", (sidecar.as_uri()+mode,))
        if operation == "snapshot":
            return snapshot(db,profile,selected)
        db.execute("BEGIN EXCLUSIVE")
        if operation == "corrupt":
            changed = db.execute("DELETE FROM main.admission_events WHERE session=? AND item=?",
                                 (session, profile["pending"])).rowcount
            assert changed == 1
            db.commit()
            return {"corrupted":changed}
        before = snapshot(db,profile,selected)
        placeholders = ",".join("?" for _ in selected)
        condition = " WHERE session=? AND id IN (" + placeholders + ")"
        inputs = (session, *selected)
        rows = db.execute("DELETE FROM main.items" + condition, inputs).rowcount
        # Both adapter caches must be absent. A cached admission cannot substitute for its durable source.
        db.execute("DELETE FROM tui.tui_items" + condition, inputs)
        users = db.execute("DELETE FROM tui.tui_messages" + condition + " AND json_extract(data,'$.type')='user'", inputs).rowcount
        after = snapshot(db,profile,selected)
        assert before["authoritative_sha256"] == after["authoritative_sha256"]
        assert rows > 0 and all(not after["rows"][k] and not after["user_projections"][k] for k in selected)
        db.commit()
        return dict(before=before["authoritative_sha256"],after=after["authoritative_sha256"],
                    rows_removed=rows,user_projections_removed=users)


if __name__ == "__main__":
    result = run(*sys.argv[1:])
    if destination := os.environ.get("OPENCODE_M3_PROJECTION_RECEIPTS"):
        dest = Path(destination).resolve()
        if not dest.is_relative_to(Path(tempfile.gettempdir()).resolve()):
            raise ValueError("expected a temporary receipt log")
        with dest.open("a") as out:
            out.write(json.dumps({"operation":sys.argv[1],**result})+"\n")
    print(json.dumps(result))
