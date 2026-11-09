#!/usr/bin/env python3
"""Transparent Bun fixture template; root substitutes the three ABS_* markers."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

REAL_BUN = "ABS_REAL_BUN"
LEDGER = "ABS_LEDGER"
MODE = "MODE"
RUN_ID = os.environ.get("OPENCODE_M0G_RUN_ID")
TOKEN = f"{RUN_ID or 'm0g'}:{uuid.uuid4().hex}"
child = None
auxiliary = None


def identity(pid: int) -> dict:
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    stat = Path(f"/proc/{pid}/stat").read_text()
    fields = stat[stat.rfind(")") + 2 :].split()
    return {"boot_id": boot, "start_ticks": fields[19]}


def record(event: str, role: str, **details) -> None:
    row = {
        "event": event,
        "token": TOKEN,
        "run_id": RUN_ID,
        "state_path": os.environ.get("OPENCODE_TEST_HOME"),
        "role": role,
        "pid": os.getpid(),
        "start_identity": identity(os.getpid()),
        "monotonic_ns": time.monotonic_ns(),
        **details,
    }
    descriptor = os.open(LEDGER, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, (json.dumps(row, separators=(",", ":")) + "\n").encode())
    finally:
        os.close(descriptor)


def descendant() -> None:
    code = """import json,os,time,pathlib
ledger=pathlib.Path(__LEDGER__); token=__TOKEN__; pid=os.getpid(); boot=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip(); stat=pathlib.Path('/proc/%d/stat'%pid).read_text(); ticks=stat[stat.rfind(')')+2:].split()[19]
row={'event':'start','token':token,'role':'hang-descendant','pid':pid,'start_identity':{'boot_id':boot,'start_ticks':ticks},'monotonic_ns':time.monotonic_ns()}
f=os.open(str(ledger),os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600); os.write(f,(json.dumps(row,separators=(',',':'))+'\\n').encode()); os.close(f)
while True: time.sleep(1)
""".replace("__LEDGER__", repr(LEDGER)).replace("__TOKEN__", repr(TOKEN))
    return subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.DEVNULL)


def forward(arguments: list[str]) -> int:
    global child
    child = subprocess.Popen([REAL_BUN, *arguments], env=os.environ.copy())
    record("spawn", "bun-child", child_pid=child.pid, child_start_identity=identity(child.pid))
    code = child.wait()
    record("exit", "bun-child", exit_code=code, signal=None)
    record("exit", "fixture", exit_code=code, signal=None)
    return code


def on_signal(signum, _frame) -> None:
    global child, auxiliary
    record("signal", "fixture", signal=signal.Signals(signum).name)
    if child is not None and child.poll() is None:
        child.kill()
        code = child.wait()
        record("exit", "bun-child", exit_code=code, signal="SIGKILL")
    if auxiliary is not None and auxiliary.poll() is None:
        auxiliary.kill()
        code = auxiliary.wait()
        record("exit", "hang-descendant", exit_code=code, signal="SIGKILL")
    raise SystemExit(128 + signum)


for number in (signal.SIGTERM, signal.SIGINT):
    signal.signal(number, on_signal)

arguments = sys.argv[1:]
version = arguments == ["--no-env-file", "--version"]
record("start", "fixture", argv=arguments)

if MODE == "hang" and version:
    child = subprocess.Popen([REAL_BUN, *arguments], env=os.environ.copy())
    record("spawn", "bun-version-child", child_pid=child.pid, child_start_identity=identity(child.pid))
    code = child.wait()
    record("exit", "bun-version-child", exit_code=code, signal=None)
    auxiliary = descendant()
    record("spawn", "hang-descendant", child_pid=auxiliary.pid, child_start_identity=identity(auxiliary.pid))
    while True:
        time.sleep(1)

if MODE == "interrupted" and not version:
    prior = Path(LEDGER).read_text() if Path(LEDGER).exists() else ""
    if '"role":"interrupted-child"' not in prior:
        record("start", "interrupted-child")
        child = subprocess.Popen([REAL_BUN, *arguments], env=os.environ.copy())
        record("spawn", "interrupted-child", child_pid=child.pid, child_start_identity=identity(child.pid))
        child.kill()
        code = child.wait()
        record("exit", "interrupted-child", exit_code=code, signal="SIGKILL")
        record("exit", "fixture", exit_code=70, signal=None)
        raise SystemExit(70)

code = forward(arguments)
if MODE == "cleanup" and not version:
    state = Path(os.environ["OPENCODE_TEST_HOME"])
    canonical = state.resolve(strict=True)
    output = Path(next((arguments[i + 1] for i, arg in enumerate(arguments[:-1]) if arg == "--output"), "" )).resolve() if "--output" in arguments else None
    root = Path("/tmp").resolve()
    owned_roots = [parent for parent in canonical.parents if parent.parent == root and parent.name.startswith("execution-corpus-")]
    if not state.is_absolute() or state.is_symlink() or not canonical.is_dir():
        raise SystemExit("invalid OPENCODE_TEST_HOME fixture input")
    if state.stat().st_uid != os.getuid() or canonical.parent.resolve() == canonical:
        raise SystemExit("unowned OPENCODE_TEST_HOME fixture input")
    if not owned_roots:
        raise SystemExit("OPENCODE_TEST_HOME outside owned temporary root")
    ledger = Path(LEDGER).resolve()
    if ledger == canonical or canonical in ledger.parents or (output is not None and (canonical == output or canonical in output.parents)):
        raise SystemExit("OPENCODE_TEST_HOME overlaps fixture evidence")
    mode = canonical.stat().st_mode & 0o777
    record("chmod", "cleanup-state", path=str(canonical), original_mode=mode)
    os.chmod(canonical, 0)
raise SystemExit(code)
