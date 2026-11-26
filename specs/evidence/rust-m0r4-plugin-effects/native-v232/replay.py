"""Execute the native terminal and plugin restart scenario in an owned Linux namespace."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CHECKOUT = ROOT / "rust/target/v2-base-upgrade"
REVISION = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", choices=["published", "fork"])
    parser.add_argument("--cli", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a new evidence path")
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=CHECKOUT, text=True).strip() == REVISION
    assert not subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=CHECKOUT)
    suite = ROOT / "rust/e2e/tests/plugin-native-effects"
    daemon = CHECKOUT / "node_modules/.bun/@opencode+pty-linux-arm64-gnu@0.6.0/node_modules/@opencode/pty-linux-arm64-gnu/bin/opencode-pty"
    cli = args.cli.resolve(strict=True)
    with cli.open("rb") as f:
        cli_hash = hashlib.file_digest(f, "sha256").hexdigest()
    if args.label == "published":
        release = json.loads((ROOT / "specs/evidence/rust-epic1-v232-reference/published-arm64-2.3.2.json").read_text())
        assert cli_hash == release["binary"]["sha256"]
    inputs = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
              [suite / "run.py", suite / "plugin-a.mjs", suite / "plugin-b.mjs", Path(__file__).resolve(), daemon]}
    with tempfile.TemporaryDirectory(prefix="opencode-native-effects-") as directory:
        sandbox = Path(directory)
        result = sandbox / "result.json"
        argv = ["unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork", "--kill-child=SIGKILL",
                "--net", "--mount-proc", "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "fixture",
                sys.executable, "-B", str(suite / "run.py"), "--cli", str(cli), "--daemon", str(daemon),
                "--owned-root", str(sandbox / "profile"), "--result", str(result), "--build-label", args.label,
                "--plugin-package", str(CHECKOUT / "packages/plugin")]
        env = dict(HOME=directory, TMPDIR=directory, PATH=os.pathsep.join([str(ROOT / "rust/target/opencode-231-tools"),
                   "/usr/sbin", "/usr/bin", "/sbin", "/bin"]), LANG="C.UTF-8", GIT_CONFIG_GLOBAL="/dev/null")
        try:
            process = subprocess.run(argv, env=env, cwd=ROOT, capture_output=True, timeout=330)
            status, diagnostic = process.returncode, process.stderr
        except subprocess.TimeoutExpired as exc:
            status, diagnostic = 124, exc.stderr or b""
        report = json.loads(result.read_text()) if result.exists() else {"outcome": "fail"}
    report.update(profile=args.label, forkRevision=REVISION, cliSHA256=cli_hash, inputs=inputs,
                  rootRemoved=not sandbox.exists(), exitCode=status, diagnostic=diagnostic[-4000:].decode(errors="replace"))
    with args.output.open("xb") as f:
        f.write(gzip.compress(json.dumps(report, sort_keys=True).encode(), mtime=0))
    print(args.label, report["outcome"], report.get("failure", ""))
    return status or int(report["outcome"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
