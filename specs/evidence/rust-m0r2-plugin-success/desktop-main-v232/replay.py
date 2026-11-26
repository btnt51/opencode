"""Run the pinned Electron main plugin on an owned X display with loopback-only networking."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASELINE = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, default=ROOT / "rust/target/v2-base-upgrade")
    parser.add_argument("--electron", type=Path, default=ROOT / "rust/target/epic1-electron-4491/dist/electron")
    parser.add_argument("--xvfb", type=Path, default=shutil.which("Xvfb"))
    parser.add_argument("--inside", type=Path)
    args = parser.parse_args()
    if not args.xvfb or not args.xvfb.is_file():
        parser.error("supply --xvfb with the installed Xvfb binary")
    if args.output.exists():
        parser.error("use a new output path")
    checkout = args.checkout.resolve()
    if args.inside:
        display_helpers = runpy.run_path(str(ROOT / "specs/evidence/rust-m0r3-desktop-consumer/run-desktop.py"))
        server, display, authority, _ = display_helpers["start_xvfb"](args.xvfb, Path(shutil.which("xauth")), args.inside)
        try:
            env = dict(os.environ, DISPLAY=display, XAUTHORITY=str(authority))
            child = subprocess.run([shutil.which("node"), str(HERE / "run.mjs"), str(checkout),
                                    str(ROOT / "rust/e2e/tests/plugin-desktop-main/tests"), str(args.output)],
                                   env=env, cwd=checkout, timeout=155)
            return child.returncode
        finally:
            display_helpers["safe_process_stop"](server, 5)
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() != BASELINE:
        parser.error("wrong reference checkout")
    if subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=checkout):
        parser.error("the reference checkout has tracked modifications")
    node = shutil.which("node")
    runner = HERE / "run.mjs"
    tests = ROOT / "rust/e2e/tests/plugin-desktop-main/tests"
    with tempfile.TemporaryDirectory(prefix="opencode-main-plugin-") as directory:
        root = Path(directory)
        for folder in ["runtime", "tmp", "home"]:
            (root / folder).mkdir(mode=0o700)
        result = root / "report.json"
        env = dict(HOME=str(root / "home"), TMPDIR=str(root / "tmp"), XDG_RUNTIME_DIR=str(root / "runtime"),
                   XDG_CONFIG_HOME=str(root / "config"), XDG_CACHE_HOME=str(root / "cache"),
                   XDG_DATA_HOME=str(root / "data"), LANG="C.UTF-8", ELECTRON_BIN=str(args.electron.resolve()),
                   OPENCODE_DISABLE_MODELS_FETCH="1", GIT_CONFIG_GLOBAL="/dev/null",
                   BUN_BIN=str(ROOT / "rust/target/opencode-231-tools/bun"),
                   PATH=os.pathsep.join([str(ROOT / "rust/target/opencode-231-tools"), str(Path(node).parent),
                                         str(args.xvfb.resolve().parent), "/usr/sbin", "/sbin", "/usr/bin", "/bin"]))
        command = ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGKILL",
                   "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "fixture",
                   sys.executable, "-B", str(Path(__file__).resolve()), "--inside", str(root), "--checkout", str(checkout),
                   "--xvfb", str(args.xvfb.resolve()), "--output", str(result)]
        files = [runner, tests / "plugin.ts", HERE.parent / "http-complete-v232/public-cases.json",
                 HERE.parent / "http-complete-v232/sdk-projections.json"]
        hashes = {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        try:
            child = subprocess.run(command, env=env, cwd=checkout, capture_output=True, timeout=210)
            code, logs = child.returncode, child.stdout + child.stderr
        except subprocess.TimeoutExpired as exc:
            code, logs = 124, (exc.stdout or b"") + (exc.stderr or b"")
        report = json.loads(result.read_bytes()) if result.is_file() else {"status": "failed"}
    report.update(baseline=BASELINE, exitCode=code, inputHashes=hashes, rootRemoved=not root.exists(),
                  diagnostic=logs[-12000:].decode(errors="replace"))
    with args.output.open("xb") as file:
        file.write(gzip.compress(json.dumps(report, ensure_ascii=False).encode(), mtime=0))
    print(json.dumps({key: report.get(key) for key in ["status", "exitCode", "electron", "failure", "rootRemoved"]}))
    return code or int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
