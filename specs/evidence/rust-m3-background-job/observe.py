"""Read one committed background record from an isolated test-owned job database."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


def observe(profile, job_id):
    profile = Path(profile).resolve(strict=True)
    if not profile.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("expected a temporary qualification profile")
    companion = Path(str(profile) + ".jobs.sqlite")
    if not companion.exists():
        return {"found": False}
    with closing(sqlite3.connect(companion.as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
        row = db.execute(
            "SELECT info, recovery, notification_id FROM job_records "
            "WHERE id=? AND outstanding=1",
            (job_id,),
        ).fetchone()
    if row is None:
        return {"found": False}
    info = json.loads(row[0])
    recovery = json.loads(row[1])
    if info["id"] != job_id or recovery["kind"] != "shell" or info["notification_id"] != row[2]:
        raise ValueError("inconsistent durable identity")
    result = {
        "found": True,
        "jobID": job_id,
        "sessionID": recovery["sessionID"],
        "shellID": recovery["shellID"],
        "notificationID": row[2],
        "status": info["status"],
        "output": info.get("output"),
    }
    if info.get("error") is not None:
        result["error"] = info["error"]
    return result


if __name__ == "__main__":
    result = observe(*sys.argv[1:])
    if destination := os.environ.get("OPENCODE_M3_JOB_RECEIPTS"):
        path = Path(destination).resolve()
        if not path.is_relative_to(Path(tempfile.gettempdir()).resolve()):
            raise ValueError("expected a temporary receipt log")
        with path.open("a", encoding="utf-8") as receipts:
            receipts.write(json.dumps({"jobID": sys.argv[2], **result}) + "\n")
    print(json.dumps(result))
