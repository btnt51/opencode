"""Сверить V2 cancel/readmit с основной БД при устаревшей проекции в тестовом профиле."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from test_tui_mvp import App


def observe():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case = unittest.TestCase()
        app = App(case, root=root)
        try:
            session = app.create()["id"]
            prefix = f"/api/session/{session}"
            first = {"id": "cancel-check", "text": "old", "delivery": "queue", "resume": False}
            second = dict(first, text="new", metadata={"generation": 2})
            case.assertEqual(app.call("POST", prefix + "/prompt", first)[0], 200)
        finally:
            app.close()

        projection = root / "state.db.tui.sqlite"
        with closing(sqlite3.connect(projection.as_uri() + "?mode=rw", uri=True)) as db:
            for operation in ("INSERT", "UPDATE", "DELETE"):
                db.execute(
                    f"CREATE TRIGGER freeze_{operation} BEFORE {operation} ON tui_items "
                    "BEGIN SELECT RAISE(FAIL, 'test profile stale projection'); END"
                )
        app = App(case, root=root)
        try:
            for _ in range(2):
                case.assertEqual(app.call("DELETE", prefix + "/inbox/cancel-check"), (204, None))
            case.assertEqual(app.call("GET", prefix + "/inbox"), (200, {"data": []}))
            status, received = app.call("POST", prefix + "/prompt", second)
            case.assertEqual(status, 200)
            case.assertEqual(received["data"]["payload"], {"text": "new", "metadata": {"generation": 2}})
            case.assertEqual(app.call("GET", prefix + "/inbox"), (200, {"data": [received["data"]]}))
            case.assertEqual(app.call("DELETE", prefix + "/inbox/cancel-check"), (204, None))
            case.assertEqual(app.provider.requests, [])
        finally:
            app.close()

        with closing(sqlite3.connect(projection.as_uri() + "?mode=ro", uri=True)) as db:
            [(old,)] = db.execute("SELECT data FROM tui_items WHERE id=?", (first["id"],))
            case.assertEqual(json.loads(old)["payload"]["text"], "old")
        with closing(sqlite3.connect((root / "state.db").as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute(
                "SELECT seq,event FROM admission_events WHERE session=?1 AND item=?2 "
                "UNION ALL SELECT seq,event FROM inbox_events WHERE session=?1 AND item=?2 ORDER BY seq",
                (session, first["id"]),
            ).fetchall()
        events = [json.loads(raw) for _, raw in rows]
        expected = ["session.inbox.enqueued", "session.inbox.cancelled"] * 2
        case.assertEqual([event["type"] for event in events], expected)
        case.assertEqual(len({event["id"] for event in events}), 4)
        case.assertEqual(len({seq for seq, _ in rows}), 4)
        case.assertEqual([events[i]["data"]["item"]["payload"]["text"] for i in (0, 2)], ["old", "new"])
        return {
            "session": session, "id": first["id"], "staleProjectionText": "old",
            "committed": [{"seq": seq, "id": event["id"], "type": event["type"]}
                          for (seq, _), event in zip(rows, events)],
            "readmitted": received["data"], "providerRequests": 0,
        }


if __name__ == "__main__":
    print(json.dumps(observe(), ensure_ascii=False))
