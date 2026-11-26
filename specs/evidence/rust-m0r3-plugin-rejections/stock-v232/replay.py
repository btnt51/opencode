"""Replay selected unchanged release tests for SDK and plugin failure semantics."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REV = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
CASES = {
    "client": ("client", ["test/promise.test.ts", "test/effect.test.ts"],
               "declared errors|worktree errors|client errors|malformed|above the size limit|middleware errors|"
               "SessionNotFoundError|protocol decode failures|cancel only their listener|pre-aborted"),
    "registry": ("core", ["test/state.test.ts"],
                 "disposes a transform once|without keeping its partial edits|preserves both batch and observer failures|"
                 "recovers on the next reload"),
    "rpc-core": ("core", ["test/rpc-handler-errors.test.ts"], "typed rpc.internal"),
    "rpc-server": ("server", ["test/rpc-handler-errors.test.ts"], "returns HTTP 500"),
    "parallel-hooks": ("core", ["test/session-runner.test.ts"], "preserves each parallel Promise hook failure"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=CASES)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("supply a new output path")
    checkout = ROOT / "rust/target/v2-base-upgrade"
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() == REV
    assert not subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=checkout)
    name, files, pattern = CASES[args.group]
    package = checkout / "packages" / name
    hashes = {str((package / f).relative_to(checkout)): hashlib.sha256((package / f).read_bytes()).hexdigest()
              for f in files}
    bun = ROOT / "rust/target/opencode-231-tools/bun"
    assert subprocess.check_output([bun, "--version"], text=True).strip() == "1.4.4"
    with tempfile.TemporaryDirectory(prefix="opencode-plugin-contract-") as temp:
        env = dict(PATH=os.pathsep.join([str(bun.parent), "/usr/sbin", "/usr/bin", "/sbin", "/bin"]),
                   HOME=temp, TMPDIR=temp, LANG="C.UTF-8", XDG_DATA_HOME=temp + "/data",
                   XDG_CONFIG_HOME=temp + "/config", XDG_STATE_HOME=temp + "/state", XDG_CACHE_HOME=temp + "/cache",
                   OPENCODE_TEST_HOME=temp, OPENCODE_DISABLE_MODELS_FETCH="1", GIT_CONFIG_GLOBAL="/dev/null")
        argv = ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGTERM",
                "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "pinned-test",
                str(bun), "test", "--timeout", "45000", "--test-name-pattern", pattern, *["./" + f for f in files]]
        child = subprocess.run(argv, cwd=package, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=180)
    log = child.stdout
    titles = re.findall(r"^\(pass\) (.+?)(?: \[[\d.]+ms\])?$", log, re.MULTILINE)
    totals = re.findall(r"^\s*(\d+) pass\s*$", log, re.MULTILINE)
    ok = child.returncode == 0 and titles and totals == [str(len(titles))] and re.search(r"^\s*0 fail\s*$", log, re.MULTILINE)
    result = dict(story="1-038", revision=REV, selector=pattern, hashes=hashes, package=name,
                  runnerSHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), passed=titles,
                  exitCode=child.returncode, rootRemoved=not Path(temp).exists(), status="passed" if ok else "failed", log=log)
    with args.output.open("xb") as output:
        output.write(gzip.compress(json.dumps(result).encode(), mtime=0))
    print(args.group, result["status"], len(titles))
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
