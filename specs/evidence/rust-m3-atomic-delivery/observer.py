#!/usr/bin/env python3
"""Inject a single delivery fault and observe an offline, owned qualification profile."""
from pathlib import Path
import json
import sqlite3
import sys
import tempfile


def main(action, filename, session, item):
    path = Path(filename).resolve(strict=True)
    if not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("qualification profile must be temporary")
    if action not in ("receipt", "fail-on", "fail-off"):
        raise ValueError("unexpected operator action")
    with sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=1) as db:
        # The owner is stopped. An ordinary SQLite open permits rollback-journal
        # recovery if the failed owner exited with an unfinished write.
        db.execute("BEGIN")
        if db.execute("PRAGMA application_id").fetchone()[0] != 1295139121:
            raise ValueError("unexpected profile")
        data = db.execute("SELECT text,pending FROM items WHERE session=? AND id=?",
                          (session, item)).fetchone()
        if data is None:
            raise ValueError("missing admitted item")
        if action == "fail-on":
            if data[1] <= 0:
                raise ValueError("input must still be pending")
            sid, iid = db.execute("SELECT quote(?),quote(?)", (session, item)).fetchone()
            # This update follows the visible-message append inside one delivery.
            db.execute(f"""CREATE TRIGGER delivery_qualification_fault
                BEFORE UPDATE OF pending ON items
                WHEN OLD.session={sid} AND OLD.id={iid} AND OLD.pending>0 AND NEW.pending=0
                BEGIN SELECT RAISE(FAIL,'qualification delivery write failure'); END""")
            print('{}')
            return
        if action == "fail-off":
            db.execute("DROP TRIGGER IF EXISTS delivery_qualification_fault")
            print('{}')
            return
        events = db.execute("SELECT event FROM admission_events WHERE session=? AND item=?",
                            (session, item)).fetchall()
        history = json.loads(db.execute("SELECT history FROM sessions WHERE id=?",
                                        (session,)).fetchone()[0])
        messages = [m for m in history if m.get("role")=="user" and m.get("itemID")==item]
        if len(events) != 1 or any(m["content"] != data[0] for m in messages):
            raise ValueError("admission or visible payload mismatch")
        event = json.loads(events[0][0])
        if (event["data"]["inboxID"], event["data"]["sessionID"],
            event["data"]["item"]["payload"]["text"]) != (item, session, data[0]):
            raise ValueError("unexpected authoritative event")
        receipt = dict(sessionID=session,itemID=item,text=data[0],pendingCount=int(data[1]>0),
                       messageCount=len(messages),admissionCount=len(events),eventID=event["id"])
        print(json.dumps(receipt))


if __name__ == "__main__":
    main(*sys.argv[1:])
