"""Inject one temporary acknowledgement failure for an already registered fixture Job."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile


def run(action, filename, notification):
    profile = Path(filename).resolve(strict=True)
    job_store = Path(str(profile) + ".jobs.sqlite").resolve(strict=True)
    if not profile.is_relative_to(Path(tempfile.gettempdir()).resolve()) or job_store.parent != profile.parent:
        raise ValueError("expected an isolated temporary Job profile")
    if action in ("admit-on","admit-off"):
        with closing(sqlite3.connect(profile.as_uri() + "?mode=rw", uri=True, timeout=3)) as db:
            if db.execute("PRAGMA application_id").fetchone() != (1295139121,):
                raise ValueError("not a native Session fixture")
            with db:
                if action == "admit-off":
                    db.execute("DROP TRIGGER m3_job_recovery_admit_fault")
                else:
                    (literal,) = db.execute("SELECT quote(?)",(notification,)).fetchone()
                    db.execute(
                        "CREATE TRIGGER m3_job_recovery_admit_fault BEFORE INSERT ON admission_events "
                        f"WHEN NEW.item={literal} BEGIN SELECT RAISE(FAIL,'temporary admission failure'); END"
                    )
        return
    with closing(sqlite3.connect(job_store.as_uri() + "?mode=rw", uri=True, timeout=3)) as db:
        with db:
            if action == "off":
                db.execute("DROP TRIGGER m3_job_recovery_ack_fault")
                return
            if action != "on":
                raise ValueError("expected on or off")
            [(literal,)] = db.execute(
                "SELECT quote(notification_id) FROM job_records WHERE notification_id=? AND outstanding=1",
                (notification,),
            )
            db.execute(
                "CREATE TRIGGER m3_job_recovery_ack_fault BEFORE DELETE ON job_records "
                f"WHEN OLD.notification_id={literal} BEGIN SELECT RAISE(FAIL,'temporary acknowledgement failure'); END"
            )


if __name__ == "__main__":
    run(*sys.argv[1:])
