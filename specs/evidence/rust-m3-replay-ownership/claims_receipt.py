"""Read the actual native execution-claim record from a closed test profile."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

profile = Path(sys.argv[1]).resolve(strict=True)
session = sys.argv[2]
if not profile.is_relative_to(Path(tempfile.gettempdir()).resolve()):
    raise ValueError("expected an owned temporary profile")
with closing(sqlite3.connect(profile.as_uri()+"?mode=ro",uri=True)) as db:
    if db.execute("PRAGMA application_id").fetchone() != (1295139121,):
        raise ValueError("expected a native Session profile")
    row = db.execute("SELECT session, state FROM claims WHERE session=?",(session,)).fetchone()
result = dict(sessionID=session,present=row is not None,sha256=hashlib.sha256(json.dumps(row,separators=(",",":")).encode()).hexdigest())
if destination := os.environ.get("OPENCODE_M3_EXECUTION_CLAIM_RECEIPTS"):
    out = Path(destination).resolve()
    if not out.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("expected a temporary receipt log")
    with out.open("a") as stream:
        stream.write(json.dumps(result) + "\n")
print(json.dumps(result))
