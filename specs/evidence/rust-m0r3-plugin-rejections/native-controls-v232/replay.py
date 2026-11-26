"""Replay the IPC and embed controls against the pinned desktop implementation."""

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
REVISION = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"
CHECKOUT = ROOT / "rust/target/v2-base-upgrade"
ELECTRON = ROOT / "rust/target/epic1-electron-4491/dist/electron"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xvfb", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inside", type=Path)
    args = parser.parse_args()
    if args.inside:
        helpers = runpy.run_path(str(ROOT / "specs/evidence/rust-m0r3-desktop-consumer/run-desktop.py"))
        server, display, auth, _ = helpers["start_xvfb"](args.xvfb, Path(shutil.which("xauth")), args.inside)
        try:
            env = dict(os.environ, DISPLAY=display, XAUTHORITY=str(auth), FIXTURE_PROFILE=str(args.inside / "profile"),
                       FIXTURE_REPORT=str(args.output.resolve()))
            argv = [str(ELECTRON), "--no-sandbox", "--disable-dev-shm-usage", "--use-gl=angle",
                    "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                    str(args.inside / "stage/main.mjs")]
            return subprocess.run(argv, env=env, cwd=args.inside, timeout=90).returncode
        finally:
            helpers["safe_process_stop"](server, 5)
    if args.output.exists():
        parser.error("choose a new evidence path")
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=CHECKOUT, text=True).strip() == REVISION
    assert not subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=CHECKOUT)
    suite = ROOT / "rust/e2e/tests/plugin-native-controls"
    files = [HERE / "main.ts", suite / "observer.ts", suite / "plugin.ts", HERE / "build.mjs", Path(__file__).resolve()]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    bun = ROOT / "rust/target/opencode-231-tools/bun"
    with tempfile.TemporaryDirectory(prefix="oc-native-controls-") as directory:
        root = Path(directory)
        stage = root / "stage"
        stage.mkdir()
        for file in files[:4]:
            shutil.copyfile(file, stage / file.name)
        (stage / "node_modules").symlink_to(CHECKOUT / "packages/desktop/node_modules")
        for subdir in ["profile", "home", "runtime", "tmp"]:
            (root / subdir).mkdir(mode=0o700)
        env = dict(HOME=str(root / "home"), TMPDIR=str(root / "tmp"), XDG_RUNTIME_DIR=str(root / "runtime"),
                   XDG_CONFIG_HOME=str(root / "config"), XDG_CACHE_HOME=str(root / "cache"), LANG="C.UTF-8",
                   OPENCODE_DISABLE_MODELS_FETCH="1", PATH=os.pathsep.join([str(bun.parent), str(args.xvfb.parent),
                   "/usr/sbin", "/usr/bin", "/sbin", "/bin"]))
        proc = subprocess.run([bun, stage / "build.mjs", CHECKOUT, stage], env=env, cwd=stage, capture_output=True,
                              timeout=90)
        result = root / "result.json"
        if proc.returncode == 0:
            argv = ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGKILL",
                    "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "desktop-test",
                    sys.executable, "-B", str(Path(__file__).resolve()), "--inside", str(root),
                    "--xvfb", str(args.xvfb.resolve()), "--output", str(result)]
            proc = subprocess.run(argv, env=env, cwd=CHECKOUT, capture_output=True, timeout=130)
        report = json.loads(result.read_text()) if result.exists() else {"status": "failed"}
    report.update(revision=REVISION, exitCode=proc.returncode, rootRemoved=not root.exists(), hashes=hashes,
                  diagnostic=(proc.stdout + proc.stderr)[-7500:].decode(errors="replace"))
    with args.output.open("xb") as output:
        output.write(gzip.compress(json.dumps(report).encode(), mtime=0))
    print(report["status"], report.get("failure", ""))
    return proc.returncode or int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
