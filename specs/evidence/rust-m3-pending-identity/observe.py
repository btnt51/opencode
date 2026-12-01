"""Операторская сверка подтверждённого V2 inbox с остановленной основной БД."""
import json
import sqlite3
import unittest
from test_tui_mvp import App

app = App(unittest.TestCase())
try:
    sid = app.create()["id"]
    path = "/api/session/" + sid + "/prompt"
    first = {"id":"pending-receipt", "text":"first", "metadata":{"source":"first","tags":[1,True]}, "delivery":"steer", "resume":False}
    retry = dict(first, text="later", metadata={"source":"retry"},delivery="queue",resume=True)
    s1, r1 = app.call("POST", path, first)
    s2, r2 = app.call("POST", path, retry)
    s3, inbox = app.call("GET", "/api/session/" + sid + "/inbox")
    assert s1 == s2 == s3 == 200 and r1 == r2 and inbox["data"] == [r1["data"]]
    app.stop()
    with sqlite3.connect(app.db.as_uri() + "?mode=ro", uri=True) as db:
        [(raw,)] = db.execute("SELECT event FROM admission_events WHERE session=? AND item=?", (sid, first["id"])).fetchall()
    event = json.loads(raw)
    item = event["data"]["item"]
    assert item["payload"] == {"text":first["text"], "metadata":first["metadata"]} and item["delivery"] == "steer"
    assert item["payload"] == r1["data"]["payload"] and not app.provider.requests
    print(json.dumps({"session":sid, "event":event["id"], "committedEvents":1, "providerRequests":0, "observed":r1["data"], "persisted":item},ensure_ascii=False))
finally:
    app.close()
