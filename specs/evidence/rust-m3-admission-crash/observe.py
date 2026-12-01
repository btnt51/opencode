"""Cold SQLite admission receipt for a stopped, test-owned native profile."""
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile


def observe(filename, session, item):
    database = Path(filename).resolve(strict=True)
    if not database.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("expected a temporary qualification profile")
    # An interrupted transaction can leave a hot journal. Let SQLite perform
    # normal recovery using the main file and its original journal together.
    with closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=3)) as db:
        if db.execute("PRAGMA application_id").fetchone() != (1295139121,):
            raise ValueError("unexpected profile")
        [(integrity,)] = db.execute("PRAGMA integrity_check")
        items = db.execute("SELECT text FROM items WHERE session=? AND id=?", (session, item)).fetchall()
        events = db.execute(
            "SELECT seq,event FROM admission_events WHERE session=? AND item=?",
            (session, item),
        ).fetchall()
        [(raw_history,)] = db.execute("SELECT history FROM sessions WHERE id=?", (session,))
    seq, raw_event = events[0] if events else (None, None)
    event = json.loads(raw_event) if raw_event else {}
    text = items[0][0] if items else None
    if events and (event["data"]["item"]["payload"]["text"] != text or event["durable"]["seq"] != seq):
        raise ValueError("inconsistent durable event")
    return {
        "sessionID": session, "itemID": item, "integrity": integrity,
        "itemCount": len(items), "enqueueCount": len(events),
        "eventID": event.get("id"), "seq": seq, "text": text,
        "visibleUserCount": sum(m.get("role") == "user" and m.get("itemID") == item for m in json.loads(raw_history)),
    }


if __name__ == "__main__":
    print(json.dumps(observe(*sys.argv[1:]), ensure_ascii=False))
