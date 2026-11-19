"""Run the exported Form consumer test with owned, pinned module bindings."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import time


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
TEST = REPO / "rust/e2e/tests/form-terminal/run_consumer.ts"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(ref):
    path = REPO / ref["path"]
    if path.stat().st_size != ref["bytes"] or digest(path) != ref["sha256"]:
        raise RuntimeError("Pinned consumer input was modified")
    return path


def run(args):
    root = args.owned_root.resolve(strict=True)
    binding = json.loads(args.binding.read_text())
    bun = verify(binding["binary"])
    if args.binary.resolve(strict=True) != bun.resolve(strict=True):
        raise RuntimeError("Unexpected consumer runtime executable")
    version = subprocess.run([str(bun), "--version"], capture_output=True, timeout=10)
    expected_version = (binding["bunVersion"] + "\n").encode()
    if version.returncode != 0 or version.stdout != expected_version or version.stderr:
        raise RuntimeError("Unexpected native Bun version receipt")
    for ref in binding["pinnedSources"]:
        verify(ref)
    modules = root / "node_modules"
    (modules / "@opencode").mkdir(parents=True)
    for name, value in binding["modules"].items():
        verify(value["manifest"])
        (modules / name).symlink_to(REPO / value["directory"], target_is_directory=True)
    copied = root / "run_consumer.ts"
    shutil.copyfile(TEST, copied)
    runner_hash = digest(TEST)
    if digest(copied) != runner_hash:
        raise RuntimeError("Owned consumer runner copy changed")
    output = root / "consumer-result.json"
    argv = [str(bun), "--no-env-file", "run", str(copied), str(args.binding), str(output)]
    started = time.monotonic()
    result = {
        "profile": binding["profile"], "baseline": binding["baseline"], "runnerSHA256": runner_hash,
        "bindingSHA256": digest(args.binding), "argv": argv, "timedOut": False, "exitCode": None,
    }
    try:
        child = subprocess.run(argv, cwd=root / "workspace", stdin=subprocess.DEVNULL, capture_output=True,
                               timeout=binding["operationCapSeconds"])
        result.update(exitCode=child.returncode, reaped=True,
                      stdoutSHA256=hashlib.sha256(child.stdout).hexdigest(),
                      stderrSHA256=hashlib.sha256(child.stderr).hexdigest())
        if child.returncode != 0 and binding.get("privateDiagnosticDirectory"):
            parent = REPO / "rust/target/qualification"
            diagnostics = (REPO / binding["privateDiagnosticDirectory"]).resolve()
            if not diagnostics.is_relative_to(parent.resolve()):
                raise RuntimeError("Consumer diagnostic destination was outside owned qualification data")
            diagnostics.mkdir(parents=True, exist_ok=False)
            for channel, content in (("stdout", child.stdout), ("stderr", child.stderr)):
                with (diagnostics / channel).open("xb") as out:
                    out.write(content[-65536:])
            result["privateDiagnosticsCaptured"] = True
    except subprocess.TimeoutExpired:
        result.update(timedOut=True, reaped=True)
    if output.is_file() and output.stat().st_size <= 200_000:
        result["consumer"] = json.loads(output.read_text())
    for ref in binding["pinnedSources"]:
        verify(ref)
    result.update(elapsedSeconds=time.monotonic() - started, runnerUnchanged=digest(TEST) == digest(copied) == runner_hash)
    passed = result["exitCode"] == 0 and result["runnerUnchanged"] and isinstance(result.get("consumer"), dict)
    result["status"] = "passed" if passed else "failed"
    (root / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("binding", "binary", "owned-root"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
