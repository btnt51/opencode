"""Replay a 2.3.2 GUI plugin case from the repository on Linux, emitting its JSON result."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVISION = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["client", "window", "remaining", "stream", "helpers"])
    parser.add_argument("--checkout", type=Path, default=ROOT / "rust/target/v2-base-upgrade")
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
    dirty = subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=checkout, text=True)
    if revision != REVISION or dirty:
        parser.error(f"expected a clean reference checkout at {REVISION}")
    node = shutil.which("node")
    if not node:
        parser.error("install Node and add it to PATH")

    suite = "plugin-gui-client-success" if args.case == "client" else f"plugin-gui-{args.case}"
    source = ROOT / "rust/e2e/tests" / suite
    files = [source / "suite.ts", source / "index.html"]
    if args.case == "client":
        cards = HERE / "http-complete-v232"
        files.extend([cards / "public-cases.json", cards / "sdk-projections.json"])
    runner = HERE / f"gui-{args.case}-v232/run.mjs"
    if args.case in ("client", "stream", "helpers"):
        runner = HERE / "run-client-browser.mjs"
    inputs = [*files, runner, Path(__file__).resolve(), checkout / "packages/app/component-tests/plugin-host.fixture.tsx"]
    hashes = {str(file): hashlib.sha256(file.read_bytes()).hexdigest() for file in inputs}
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix=f"opencode-gui-{args.case}-") as directory:
        root = Path(directory)
        stage = root / "stage"
        stage.mkdir()
        for file in files:
            shutil.copyfile(file, stage / file.name)
        (stage / "node_modules").symlink_to(checkout / "packages/app/node_modules", target_is_directory=True)
        (root / "tmp").mkdir()
        result = root / "report.json"
        env = {
            "PATH": os.pathsep.join([str(ROOT / "rust/target/opencode-231-tools"), str(Path(node).parent),
                                     "/usr/sbin", "/sbin", "/usr/bin", "/bin"]),
            "HOME": directory,
            "TMPDIR": str(root / "tmp"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "XDG_RUNTIME_DIR": directory,
            "LANG": "C.UTF-8",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
        }
        child = subprocess.run(
            ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGTERM",
             "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"',
             "fixture", node, str(runner), str(checkout), str(stage), str(result), args.case],
            cwd=checkout / "packages/stories", env=env, timeout=430,
        )
        if not result.exists():
            raise SystemExit(child.returncode or 1)
        report = json.loads(result.read_text())
    report.update(revision=revision, inputHashes=hashes, rootRemoved=not root.exists(),
                  elapsedSeconds=round(time.monotonic() - started, 2), exitCode=child.returncode)
    print(json.dumps(report, ensure_ascii=False))
    return child.returncode or int(report.get("status") != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
