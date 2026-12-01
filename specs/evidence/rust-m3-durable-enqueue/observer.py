#!/usr/bin/env python3
"""Independent SQLite receipt/fault operator for idle, test-owned M3 profiles."""

import json
from pathlib import Path
import sqlite3
import sys
import tempfile


def main(action, filename, session, item):
    path = Path(filename).resolve(strict=True)
    if not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("the operator requires a temporary qualification profile")
    # The native owner holds an exclusive lock. The test stops all operations
    # before requesting a receipt; snapshot the flushed rollback-mode database
    # without changing its locks. Before/after bytes detect an overlapping write.
    if action == "receipt":
        data = path.read_bytes()
        with sqlite3.connect(":memory:") as db:
            db.deserialize(data)
            if db.execute("PRAGMA application_id").fetchone()[0] != 1295139121:
                raise ValueError("unexpected profile")
            events = db.execute(
                "SELECT seq,event FROM admission_events WHERE session=? AND item=?",
                (session, item),
            ).fetchall()
            items = db.execute(
                "SELECT text FROM items WHERE session=? AND id=?", (session, item)
            ).fetchall()
        if path.read_bytes() != data:
            raise RuntimeError("profile changed during observation")
        if len(items) != len(events):
            raise ValueError("partial admission")
        event = json.loads(events[0][1]) if events else {}
        if events and (
            event["type"] != "session.inbox.enqueued"
            or event["data"]["sessionID"] != session
            or event["data"]["inboxID"] != item
            or event["data"]["item"]["payload"]["text"] != items[0][0]
            or event["durable"]["seq"] != events[0][0]
        ):
            raise ValueError("inconsistent durable event")
        receipt = dict(sessionID=session, itemID=item, committed=bool(events),
                       enqueueCount=len(events), eventID=event.get("id"),
                       seq=events[0][0] if events else None,
                       text=items[0][0] if items else None)
        print(json.dumps(receipt))
        return
    if action not in ("fail-on", "fail-off", "projection-fail-on", "projection-fail-off"):
        raise ValueError("unknown action")
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1) as db:
        if db.execute("PRAGMA application_id").fetchone()[0] != 1295139121:
            raise ValueError("unexpected profile")
    table, key = "admission_events", "item"
    if action.startswith("projection-"):
        path = Path(str(path) + ".tui.sqlite").resolve(strict=True)
        if not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
            raise ValueError("unexpected projection location")
        table, key = "tui_items", "id"
    with sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=1) as db:
        if action.endswith("-on"):
            sid, iid = db.execute("SELECT quote(?),quote(?)", (session, item)).fetchone()
            db.execute(f"""CREATE TRIGGER m3_qualification_fault
                BEFORE INSERT ON {table}
                WHEN NEW.session={sid} AND NEW.{key}={iid}
                BEGIN SELECT RAISE(FAIL, 'qualification write failure'); END""")
        else:
            db.execute("DROP TRIGGER IF EXISTS m3_qualification_fault")


if __name__ == "__main__":
    main(*sys.argv[1:])
