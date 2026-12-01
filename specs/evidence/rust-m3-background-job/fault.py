"""Temporarily reject one owned job's terminal update in an isolated test profile."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile


def main(action, filename, job_id):
    profile = Path(filename).resolve(strict=True)
    if not profile.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError("expected a temporary qualification profile")
    path = Path(str(profile) + ".jobs.sqlite").resolve(strict=True)
    if path.parent != profile.parent:
        raise ValueError("unexpected companion location")
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=3)) as db:
        with db:
            if action == "off":
                db.execute("DROP TRIGGER m3_job_terminal_fault")
                return
            if action != "on":
                raise ValueError("expected on or off")
            [(state, literal)] = db.execute(
                "SELECT json_extract(info,'$.status'), quote(id) FROM job_records "
                "WHERE id=? AND outstanding=1",
                (job_id,),
            )
            if state != "running":
                raise ValueError("expected a committed running record")
            db.execute(
                "CREATE TRIGGER m3_job_terminal_fault BEFORE UPDATE OF info ON job_records "
                f"WHEN OLD.id={literal} AND json_extract(NEW.info,'$.status') <> 'running' "
                "BEGIN SELECT RAISE(FAIL,'temporary terminal storage failure'); END"
            )


if __name__ == "__main__":
    main(*sys.argv[1:])
