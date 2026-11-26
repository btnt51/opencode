"""Run the public SDK error cases from a clean 2.3.2 checkout."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REVISION = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", choices=["errors", "malformed", "body"], default="errors")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("supply a new output path")
    checkout = ROOT / "rust/target/v2-base-upgrade"
    package = checkout / "packages/client"
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() != REVISION:
        parser.error("incorrect reference revision")
    if subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=checkout):
        parser.error("tracked reference files have changed")
    cards = HERE / "cards.json"
    suite = ROOT / "rust/e2e/tests/plugin-http-errors"
    files = [cards, suite / f"{args.suite}.test.ts", suite / "stage.py", Path(__file__).resolve()]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    approved = json.loads((ROOT / "specs/evidence/rust-m0r2-plugin-success/http-complete-v232/public-cases.json").read_text())
    assert approved["requestCardsSha256"] == hashes[str(cards.relative_to(ROOT))]
    manifest = json.loads(cards.read_text())
    assert manifest["baseline"] == REVISION and not manifest["issues"]
    names = {f"{card['sdkPath']} {case}" for card in manifest["cases"] for case in ("unauthorized", "unexpected", "transport")}
    assert len(names) == 501
    if args.suite == "malformed":
        names = {f"server.info malformed JSON at {status}" for status in (200, 401)}
    if args.suite == "body":
        names = set(re.findall(r'^it\("([^"]+)"', files[1].read_text(), re.MULTILINE))
        if len(names) != 4:
            parser.error("expected four named body read and cancellation cases")
    bun = ROOT / "rust/target/opencode-231-tools/bun"
    assert subprocess.check_output([bun, "--version"], text=True).strip() == "1.4.4"
    with tempfile.TemporaryDirectory(prefix="opencode-sdk-errors-") as temp:
        root = Path(temp)
        staged = runpy.run_path(str(files[2]))["stage"](files[1], root / "fixture", package)
        assert staged.read_bytes() == files[1].read_bytes()
        env = dict(HOME=temp, TMPDIR=temp, TC_CARDS=str(cards), LANG="C.UTF-8",
                   PATH=os.pathsep.join([str(bun.parent), "/usr/bin", "/bin"]), OPENCODE_DISABLE_MODELS_FETCH="1")
        command = ["unshare", "--user", "--map-root-user", "--net", str(bun), "test", str(staged)]
        child = subprocess.run(command, cwd=package, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, timeout=150)
    log = child.stdout
    passes = re.findall(r"^\(pass\) (.+?)(?: \[[\d.]+ms\])?$", log, re.MULTILINE)
    # Bun repeats failed test names in its closing summary.
    failed = sorted(set(re.findall(r"^\(fail\) (.+?)(?: \[[\d.]+ms\])?$", log, re.MULTILINE)))
    ok = child.returncode == 0 and len(passes) == len(names) and set(passes) == names and not failed
    report = dict(story="1-038", revision=REVISION, status="passed" if ok else "failed",
                  hashes=hashes, passed=passes, failed=failed, planned=len(names), exitCode=child.returncode,
                  rootRemoved=not root.exists(), log=log)
    with args.output.open("xb") as output:
        output.write(gzip.compress(json.dumps(report).encode(), mtime=0))
    print(report["status"], len(passes), "passed,", len(failed), "failed")
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
