"""Replay existing 2.3.2 tests for the GUI plugin build preset and reactive helpers."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[4]
REVISION = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
CASES = {
    "primitives": ("app", "test-browser/plugin-primitives.test.ts", ["--conditions=browser", "--isolate", "--preload", "../ui/test/solid-jsx.ts", "--preload", "./happydom.ts"]),
    "preset": ("plugin", "test/gui-vite.test.ts", []),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("supply a new output file")
    checkout = ROOT / "rust/target/v2-base-upgrade"
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() != REVISION:
        raise ValueError("Wrong reference checkout")
    if subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=checkout):
        raise ValueError("Reference contains tracked changes")
    package, test, options = CASES[args.case]
    cwd = checkout / "packages" / package
    bun = ROOT / "rust/target/opencode-231-tools/bun"
    assert subprocess.check_output([bun, "--version"], text=True).strip() == "1.4.4"
    command = ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGKILL",
               "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "fixture",
               str(bun), "test", "--timeout", "60000", *options, "./" + test]
    with tempfile.TemporaryDirectory(prefix="oc-plugin-helpers-") as directory:
        env = {"HOME": directory, "TMPDIR": directory, "PATH": os.pathsep.join([str(bun.parent), "/usr/sbin", "/usr/bin", "/bin"]),
               "LANG": "C.UTF-8", "OPENCODE_DISABLE_MODELS_FETCH": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
        child = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, timeout=150)
    log = child.stdout + child.stderr
    titles = re.findall(r"^\(pass\) (.+?)(?: \[\d+[.\d]*ms\])?$", log, re.MULTILINE)
    totals = re.findall(r"^\s*(\d+) pass\s*$", log, re.MULTILINE)
    ok = child.returncode == 0 and bool(titles) and totals == [str(len(titles))] and re.search(r"^\s*0 fail\s*$", log, re.MULTILINE)
    data = dict(baseline=REVISION, test=str((cwd / test).relative_to(checkout)), command=command,
                fixtureSHA256=hashlib.sha256((cwd / test).read_bytes()).hexdigest(), tests=titles,
                exitCode=child.returncode, rootRemoved=not Path(directory).exists(), log=log, status="passed" if ok else "failed")
    with args.output.open("xb") as file:
        file.write(gzip.compress(json.dumps(data).encode(), mtime=0))
    print(data["status"], len(titles), "passed")
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
