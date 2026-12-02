"""Read the normalized instruction snapshot from a closed synthetic 4-012 profile."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from contextlib import closing

db_path = Path(sys.argv[1]).resolve(strict=True)
session = sys.argv[2]
key = "api/m3.state"
with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
    state = json.loads(db.execute("SELECT state FROM instruction_state WHERE session=?", (session,)).fetchone()[0])
    history = json.loads(db.execute("SELECT history FROM sessions WHERE id=?", (session,)).fetchone()[0])

    def selected(hashes):
        if key not in hashes:
            return {"present": False}
        digest = hashes[key]
        value = json.loads(db.execute("SELECT value FROM instruction_blobs WHERE hash=?", (digest,)).fetchone()[0])
        return {"present": True, "hash": digest, "value": value}

    known = {}
    for value in ["M3_STATE_A", "M3_STATE_B", "M3_STATE_C", None]:
        canonical = json.dumps(value, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode()).hexdigest()
        row = db.execute("SELECT value FROM instruction_blobs WHERE hash=?", (digest,)).fetchone()
        if row is not None:
            assert json.loads(row[0]) == value
            known[digest] = value
    receipt = {"schema": 1, "session": session, "key": "m3.state", "epoch": state["epoch"],
               "revision": state["revision"], "initial": selected(state["initial"]),
               "current": selected(state["current"]), "storedValues": known,
               "instructionRevisions": [m["instructionRevision"] for m in history if m.get("type") == "instructions"]}
print(json.dumps(receipt, sort_keys=True))
