"""Read-only receipt for a closed, isolated reference-guidance test profile."""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


root = Path(sys.argv[1]).resolve()
files = [p for p in (root / "native.db", root / "state.db") if p.is_file()]
if len(files) != 1:
    raise SystemExit("Expected one closed fixture database")
session = sys.argv[2]
db = sqlite3.connect(files[0].as_uri() + "?mode=ro", uri=True)
try:
    (history,) = db.execute("SELECT history FROM sessions WHERE id=?", (session,)).fetchone()
    (state,) = db.execute("SELECT state FROM instruction_state WHERE session=?", (session,)).fetchone()
    blobs = db.execute("SELECT hash,value FROM instruction_blobs ORDER BY hash").fetchall()
    assert blobs and json.loads(history) and "epoch" in json.loads(state)
    print(json.dumps(dict(history_sha256=digest(history), blobs_sha256=digest(blobs),
                          epoch_sha256=digest(json.loads(state)["epoch"]))))
finally:
    db.close()
