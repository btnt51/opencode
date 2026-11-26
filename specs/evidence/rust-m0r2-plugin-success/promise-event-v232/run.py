"""Run the single frozen Promise-bus fixture in the isolated Core package."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess


ROOT = Path(__file__).resolve().parents[4]
REVISION = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def verify(item):
    path = (ROOT / item["path"]).resolve(strict=True)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != item["sha256"] or path.stat().st_size != item["bytes"]:
        raise ValueError(f"Bound input changed: {path}")
    return path


def main():
    parser = argparse.ArgumentParser()
    for name in ["owned-root", "binding", "binary"]:
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    root = args.owned_root.resolve(strict=True)
    binding = json.loads(args.binding.read_bytes())
    report = {"task": binding["task"], "baseline": REVISION, "status": "failed"}
    try:
        checkout = Path(binding["checkout"])
        if binding["baseline"] != REVISION or subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip() != REVISION:
            raise ValueError("Reference checkout differs from bound baseline")
        if subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=checkout):
            raise ValueError("Reference checkout has modified tracked files")
        binary = verify(binding["binary"])
        if binary != args.binary.resolve() or subprocess.check_output([binary, "--version"], text=True).strip() != binding["bunVersion"]:
            raise ValueError("Bun binary differs from binding")
        for item in binding["pinnedSources"]:
            verify(item)
        fixture = verify(binding["test"])
        stage = runpy.run_path(str(verify(binding["stage"])))["stage"]
        package = checkout / "packages/core"
        test = stage(fixture, root / "workspace", package).resolve()
        if not test.is_relative_to(root) or test.read_bytes() != fixture.read_bytes():
            raise ValueError("Staged test differs from bound fixture")
        title, = binding["caseNames"]
        command = [str(binary), "test", "--timeout", "30000", "--test-name-pattern", "^" + re.escape(title) + "$", str(test)]
        child = subprocess.run(command, cwd=package, timeout=60, capture_output=True, text=True)
        lines = child.stderr.splitlines()
        passed = [line for line in lines if line.startswith("(pass) ")]
        report.update(title=title, command=command, exitCode=child.returncode, stderr=child.stderr[-16000:],
                      selected=len(passed), fixtureSHA256=binding["test"]["sha256"])
        expected = r"\(pass\) " + re.escape(title) + r"(?: \[[^\]]+\])?"
        if child.returncode or len(passed) != 1 or not re.fullmatch(expected, passed[0]) or "1 pass" not in [s.strip() for s in lines]:
            raise ValueError("Expected exactly the bound passing case")
        if test.read_bytes() != fixture.read_bytes():
            raise ValueError("Test inputs changed during execution")
        report["status"] = "passed"
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        report["failure"] = str(error)
    (root / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
