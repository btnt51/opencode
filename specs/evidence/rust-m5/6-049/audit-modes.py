"""Проверка режимов файлов --db по открытым дескрипторам Rust в отдельном пространстве процессов."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

out = Path(sys.argv[1])
tmp = Path(os.environ["TMPDIR"]).resolve()
binary = os.environ["OPENCODE_RUST_BIN"]
assert os.geteuid() == 0 and not json.loads(subprocess.check_output(["ip", "-j", "route", "show", "default"]))
databases = {}
owners = {}
observed = {"umask": "022", "owners": []}

def observe():
    for exe in Path("/proc").glob("[0-9]*/exe"):
        try:
            if os.readlink(exe) != binary:
                continue
            process = exe.parent
            pid = process.name
            if pid not in owners:
                args = (process / "cmdline").read_bytes().split(b"\0")
                if b"--db" not in args:
                    continue
                database = Path(os.fsdecode(args[args.index(b"--db") + 1])).resolve()
                if not database.is_relative_to(tmp):
                    continue
                owners[pid] = database
                databases.setdefault(database, len(databases) + 1)
        except OSError:
            continue
        database = owners[pid]
        names = {str(database) + suffix: suffix or 'main' for suffix in ('','-journal','-wal','-shm')}
        try:
            for fd in (process / "fd").iterdir():
                try:
                    path = os.readlink(fd).removesuffix(" (deleted)")
                    if path not in names:
                        continue
                    info = fd.stat()
                except OSError:
                    continue
                if not stat.S_ISREG(info.st_mode):
                    continue
                snapshot = next((p for p in observed["owners"] if p["pid"] == pid), None)
                if snapshot is None:
                    snapshot = {"pid":pid,"database":databases[database],"modes":{}}
                    observed["owners"].append(snapshot)
                modes = snapshot["modes"].setdefault(names[path], [])
                mode = oct(stat.S_IMODE(info.st_mode))
                if not modes or modes[-1] != mode:
                    modes.append(mode)
        except OSError:
            continue

os.umask(0o022)
with subprocess.Popen(sys.argv[2:]) as child:
    while child.poll() is None:
        observe()
        time.sleep(0.015)
(out / "mcp-logout-modes.json").write_text(json.dumps(observed, indent=2) + "\n")
sys.exit(child.returncode)
