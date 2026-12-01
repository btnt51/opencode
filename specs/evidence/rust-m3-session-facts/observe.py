"""Read committed public Session envelopes after the qualification owner has stopped."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


def snapshot(profile, session, item):
    database = Path(profile).resolve(strict=True)
    if not database.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("expected a temporary qualification profile")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA application_id").fetchone() != (1295139121,):
            raise ValueError("not a native Session database")
        rows = db.execute(
            "SELECT seq,event FROM admission_events WHERE session=?1 AND item=?2 "
            "UNION ALL SELECT seq,event FROM inbox_events WHERE session=?1 AND item=?2 ORDER BY seq",
            (session, item),
        ).fetchall()
    events = []
    for seq, raw in rows:
        event = json.loads(raw)
        if event["durable"]["seq"] != seq:
            raise ValueError("storage sequence differs from the event envelope")
        events.append(event)
    return {"sessionID": session, "itemID": item, "events": events}


if __name__ == "__main__":
    result = snapshot(*sys.argv[1:])
    if destination := os.environ.get("OPENCODE_M3_FACT_RECEIPTS"):
        path = Path(destination).resolve()
        if not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
            raise ValueError("expected a temporary receipt log")
        with path.open("a", encoding="utf-8") as receipts:
            receipts.write(json.dumps(result) + "\n")
    print(json.dumps(result))
