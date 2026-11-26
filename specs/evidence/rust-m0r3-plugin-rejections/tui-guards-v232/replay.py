"""Run the loaded TUI plugin in three separate processes sharing one storage directory."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CHECKOUT = ROOT / "rust/target/v2-base-upgrade"
REV = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
SUITE = ROOT / "rust/e2e/tests/plugin-tui-guards"
STAGE = ROOT / "rust/e2e/tests/plugin-tui-controls/stage.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inside", type=Path)
    args = parser.parse_args()
    pkg = CHECKOUT / "packages/tui"
    bun = ROOT / "rust/target/opencode-231-tools/bun"
    test = SUITE / "guards.test.ts"
    plugin = SUITE / "plugin/tui.tsx"
    if args.inside:
        shared = args.inside / "state"
        shared.mkdir()
        staged = runpy.run_path(str(STAGE))["stage"](test, args.inside / "stage", pkg)
        assert staged.read_bytes() == test.read_bytes()
        assert (staged.parent / "plugin/tui.tsx").read_bytes() == plugin.read_bytes()
        report = {"status": "failed", "boots": []}
        for mode in "ABC":
            with subprocess.Popen([str(bun), "test", "--timeout", "90000", str(staged)], cwd=pkg,
                                  env=dict(os.environ, TG_BOOT=mode, TG_STATE=str(shared)), stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True) as child:
                try:
                    log, _ = child.communicate(timeout=100)
                except subprocess.TimeoutExpired:
                    child.kill()
                    log, _ = child.communicate()
                ok = child.returncode == 0 and bool(re.search(r"^\s*1 pass\s*$", log, re.M))
                observations = shared / "results.json"
                row = dict(boot=mode, pid=child.pid, exitCode=child.returncode, reaped=child.poll() is not None,
                           log=log, observations=json.loads(observations.read_text()) if observations.exists() else None)
                report["boots"].append(row)
                if not ok:
                    break
        if len(report["boots"]) == 3 and all(r["exitCode"] == 0 for r in report["boots"]):
            report["status"] = "passed"
        args.output.write_text(json.dumps(report))
        return int(report["status"] != "passed")
    if args.output.exists():
        parser.error("use a fresh output file")
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=CHECKOUT, text=True).strip() == REV
    assert not subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=CHECKOUT)
    assert subprocess.check_output([bun, "--version"], text=True).strip() == "1.4.4"
    inputs = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [test, plugin, STAGE, Path(__file__).resolve()]}
    with tempfile.TemporaryDirectory(prefix="oc-tui-guards-") as directory:
        root = Path(directory)
        report_path = root / "result.json"
        env = dict(HOME=directory, TMPDIR=directory, XDG_CACHE_HOME=str(root / "cache"),
                   XDG_STATE_HOME=str(root / "xdg-state"), XDG_DATA_HOME=str(root / "data"),
                   XDG_CONFIG_HOME=str(root / "config"), XDG_RUNTIME_DIR=directory, LANG="C.UTF-8",
                   OPENCODE_TEST_HOME=directory, OPENCODE_DISABLE_MODELS_FETCH="1", GIT_CONFIG_GLOBAL="/dev/null",
                   PATH=os.pathsep.join([str(bun.parent), "/usr/sbin", "/usr/bin", "/sbin", "/bin"]))
        cmd = ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGKILL",
               "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "tui-test",
               sys.executable, "-B", str(Path(__file__).resolve()), str(report_path), "--inside", str(root)]
        child = subprocess.run(cmd, env=env, cwd=pkg, capture_output=True, timeout=330)
        report = json.loads(report_path.read_text()) if report_path.exists() else {"status": "failed"}
    report.update(revision=REV, inputHashes=inputs, rootRemoved=not root.exists(), exitCode=child.returncode,
                  diagnostics=child.stderr[-4000:].decode(errors="replace"))
    with args.output.open("xb") as output:
        output.write(gzip.compress(json.dumps(report, ensure_ascii=False).encode(), mtime=0))
    print(report["status"], len(report.get("boots", [])), "boots")
    return child.returncode or int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
