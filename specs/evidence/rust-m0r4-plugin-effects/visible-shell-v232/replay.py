"""Mount the GUI fixture in the release's normal app and isolate its controlled server."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REV = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--storage", action="store_true")
    args = parser.parse_args()
    output = args.output
    if output.exists():
        raise ValueError("supply a new output file")
    checkout = ROOT / "rust/target/v2-base-upgrade"
    app = checkout / "packages/app"
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() != REV:
        raise ValueError("incorrect release checkout")
    assert not subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=checkout)
    suite = ROOT / "rust/e2e/tests/plugin-visible-shell"
    files = [suite / "plugin.tsx", suite / "actions.mjs", HERE / "run.mjs"]
    if args.storage:
        suite = ROOT / "rust/e2e/tests/plugin-gui-storage"
        files = [suite / "suite.ts", suite / "index.html", HERE / "storage.mjs"]
    files.append(Path(__file__).resolve())
    hashes = {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    node = shutil.which("node")
    bun = ROOT / "rust/target/opencode-231-tools/bun"
    with tempfile.TemporaryDirectory(prefix="oc-visible-shell-") as directory:
        root = Path(directory)
        stage = root / "stage"
        stage.mkdir()
        for f in files[:3]:
            shutil.copyfile(f, stage / f.name)
            assert hashlib.sha256((stage / f.name).read_bytes()).hexdigest() == hashes[str(f.relative_to(ROOT))]
        (stage / "node_modules").symlink_to(app / "node_modules")
        report_path = root / "result.json"
        env = dict(HOME=directory, TMPDIR=directory, LANG="C.UTF-8", XDG_CACHE_HOME=str(root / "cache"),
                   XDG_RUNTIME_DIR=directory, BUN_BIN=str(bun), OPENCODE_DISABLE_MODELS_FETCH="1",
                   PLAYWRIGHT_SERVER_HOST="127.0.0.1", PLAYWRIGHT_SERVER_PORT="4096",
                   VITE_OPENCODE_SERVER_HOST="127.0.0.1", VITE_OPENCODE_SERVER_PORT="4096",
                   PATH=os.pathsep.join([str(bun.parent), str(Path(node).parent), "/usr/sbin", "/usr/bin", "/sbin", "/bin"]))
        argv = ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGKILL",
                "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "app-test",
                node, str(stage / files[2].name), str(checkout), str(stage), str(report_path)]
        try:
            proc = subprocess.run(argv, env=env, cwd=app, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=400)
            code, log = proc.returncode, proc.stdout
        except subprocess.TimeoutExpired as exc:
            code, log = 124, exc.stdout or b""
        report = json.loads(report_path.read_bytes()) if report_path.exists() else {"status": "failed"}
    report.update(revision=REV, exitCode=code, rootRemoved=not root.exists(), diagnostic=log[-7000:].decode(errors="replace"),
                  hashes=hashes)
    with output.open("xb") as f:
        f.write(gzip.compress(json.dumps(report, ensure_ascii=False).encode(), mtime=0))
    print(report["status"], report.get("failure", ""))
    return code or int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
