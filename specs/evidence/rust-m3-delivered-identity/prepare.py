"""Prepare the public paired upgrade fixture from a closed, disposable native profile."""

import json
from pathlib import Path
import sqlite3
import sys
import tempfile


def private_fixture_path(value):
    path = Path(value).resolve(strict=True)
    root = Path(tempfile.gettempdir()).resolve()
    if not path.relative_to(root).parts[0].startswith("epic4-023-"):
        raise ValueError("expected an epic4-023 temporary fixture")
    return path


def sidecar(path):
    return path.with_name(path.name + ".tui.sqlite")


def clone(source, target):
    # Exclusive name reservation ensures an existing profile cannot be overwritten.
    with target.open("xb"):
        pass
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as src, sqlite3.connect(target) as dst:
        src.backup(dst)


def inspect(database, sid, item):
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "admission_events" not in tables
        text, pending = db.execute("SELECT text,pending FROM items WHERE session=? AND id=?", (sid, item)).fetchone()
        assert pending == 0
    with sqlite3.connect(sidecar(database).as_uri() + "?mode=ro", uri=True) as db:
        user = json.loads(db.execute("SELECT data FROM tui_messages WHERE session=? AND id=?", (sid, item)).fetchone()[0])
        assert user["type"] == "user" and user["text"] == text and user["id"] == item and user["time"]["created"] > 0
        cached = db.execute("SELECT count(*) FROM tui_items WHERE session=? AND id=?", (sid, item)).fetchone()[0]
        return user, {"retainedEnqueue": False, "cachedAdmission": bool(cached)}


def main():
    source, destination, sid, item = sys.argv[1:]
    source = private_fixture_path(source)
    target = Path(destination)
    parent = private_fixture_path(target.parent)
    target = parent / target.name
    assert source != target and source.is_file() and private_fixture_path(sidecar(source)).is_file()
    assert not target.exists() and not sidecar(target).exists()
    user, left = inspect(source, sid, item)
    assert left["cachedAdmission"]
    clone(source, target)
    clone(sidecar(source), sidecar(target))
    with sqlite3.connect(sidecar(target)) as db:
        assert db.execute("DELETE FROM tui_items WHERE session=? AND id=?", (sid, item)).rowcount == 1
    copied, right = inspect(target, sid, item)
    assert copied == user and not right["cachedAdmission"] and inspect(source, sid, item) == (user, left)
    print(json.dumps({"schema": 1, "session": sid, "id": item, "user": user, "L": left, "P": right}))


if __name__ == "__main__":
    main()
