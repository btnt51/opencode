"""Внешний аудит тестового профиля. Содержимое SQLite не читается."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

out = Path(sys.argv[1])
tmp = Path(os.environ["TMPDIR"])
binary = os.environ["OPENCODE_RUST_BIN"]
names = [name + ".sqlite" + suffix for name in ("logout", "isolated")
         for suffix in ("", "-journal", "-wal", "-shm")]
report = {"umask": "022", "named": {}, "open": {}, "after_refresh": {}, "by_owner": {}, "busy": None}
assert os.geteuid() == 0 and not json.loads(subprocess.check_output(["ip", "-j", "route", "show", "default"]))


def remember(table, name, info):
    if not stat.S_ISREG(info.st_mode):
        return
    mode = oct(stat.S_IMODE(info.st_mode))
    values = report[table].setdefault(name, [])
    if not values or values[-1] != mode:
        values.append(mode)


def observe(profile):
    control = profile / "control"
    for name in names:
        try:
            remember("named", name, (control / name).lstat())
        except FileNotFoundError:
            pass
    marker = profile / "ROOT/refresh-events.jsonl"
    try:
        events = marker.read_bytes().count(b"\n")
    except FileNotFoundError:
        events = 0
    for exe in Path("/proc").glob("[0-9]*/exe"):
        try:
            if os.readlink(exe) != binary:
                continue
            for fd in (exe.parent / "fd").iterdir():
                try:
                    target = Path(os.readlink(fd).removesuffix(" (deleted)"))
                    if target.parent != control or target.name not in names:
                        continue
                    info = fd.stat()
                except OSError:
                    continue
                remember("open", target.name, info)
                by_file = report["by_owner"].setdefault(exe.parent.name, {})
                samples = by_file.setdefault(target.name, [])
                sample = {"mode": oct(stat.S_IMODE(info.st_mode)), "markers": events}
                if not samples or samples[-1] != sample:
                    samples.append(sample)
                if events >= 5:
                    remember("after_refresh", target.name, info)
        except OSError:
            continue
    if report["busy"] is None and events >= 2 and report["named"].get("logout.sqlite", [None])[-1] == "0o600":
        args = [binary, "agent", "--db", str(control / "logout.sqlite"), "--directory", str(profile / "ROOT"),
                "--model", "fixture-unused", "--base-url", "http://127.0.0.1:49377/v1",
                "--bun", os.environ["OPENCODE_BUN"], "--host", os.environ["OPENCODE_BRIDGE_HOST"]]
        probe = subprocess.run(args, cwd=profile / "ROOT", stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        report["busy"] = {"code": probe.returncode, "empty_output": not probe.stdout, "db_busy": b"DB_BUSY" in probe.stderr}


os.umask(0o022)
with subprocess.Popen(sys.argv[2:]) as child:
    while child.poll() is None:
        for directory in tmp.glob("opencode-provider-logout-*"):
            try:
                observe(directory)
            except FileNotFoundError:
                continue
        time.sleep(0.035)
(out / "logout-modes.json").write_text(json.dumps(report, indent=2) + "\n")
sys.exit(child.returncode)
