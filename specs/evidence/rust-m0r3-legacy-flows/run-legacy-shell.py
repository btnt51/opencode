"""Run the pinned legacy shell case with all generated files in the owned root."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    root = args.owned_root.resolve(strict=True)
    repo = args.binding.resolve().parents[3]
    binding = json.loads(args.binding.read_text())
    package = Path(binding["cwd"]).resolve(strict=True)
    fixture = Path(__file__).with_name("legacy-shell-evidence.ts").resolve(strict=True)
    fixture_bytes = fixture.read_bytes()
    imports = (
        ("../../src/plugin/index", package / "src/plugin/index.ts"),
        ("../../src/effect/runtime-flags", package / "src/effect/runtime-flags.ts"),
        ("../fixture/fixture", package / "test/fixture/fixture.ts"),
        ("../lib/effect", package / "test/lib/effect.ts"),
        ("../../src/account/account", package / "src/account/account.ts"),
        ("../../src/auth", package / "src/auth/index.ts"),
        ("@opencode-ai/core/cross-spawn-spawner", package / "node_modules/@opencode-ai/core/src/cross-spawn-spawner.ts"),
        ("@opencode-ai/core/effect/app-node-builder", package / "node_modules/@opencode-ai/core/src/effect/app-node-builder.ts"),
        ("@opencode-ai/core/effect/layer-node", package / "node_modules/@opencode-ai/core/src/effect/layer-node.ts"),
        ("@opencode-ai/core/npm", package / "node_modules/@opencode-ai/core/src/npm.ts"),
        ("../fake/account", package / "test/fake/account.ts"),
        ("../fake/auth", package / "test/fake/auth.ts"),
        ("../fake/npm", package / "test/fake/npm.ts"),
    )
    source = fixture_bytes.decode("utf-8")
    for module, target in imports:
        if not target.is_file():
            raise ValueError("Bound legacy import target is missing")
        original = f'"{module}"'
        if original not in source:
            raise ValueError("Generated test import does not match the frozen fixture")
        source = source.replace(original, json.dumps(target.as_uri()))
    generated = root / "legacy-shell-evidence.test.ts"
    dependency_link = root / "node_modules"
    if dependency_link.exists() or dependency_link.is_symlink():
        raise ValueError("Owned root already contains a dependency path")
    dependency_link.symlink_to(package / "node_modules", target_is_directory=True)
    result_path = root / "result.json"
    observation_path = root / "shell-observation.json"
    generated.write_text(source)
    argv = [str(args.binary), "test", "--timeout", "30000", str(generated)]
    report = {
        "schemaVersion": 1,
        "task": binding["task"],
        "status": "failed",
        "case": {"id": "LF-SHELL", "name": "legacy plugin host shell tag behavior"},
        "argv": argv,
        "cwd": str(package),
        "runtimeProfile": binding["runtimeProfile"],
        "inputIdentities": {},
        "observations": None,
        "validated": None,
        "summary": {"passed": 0, "failed": 0},
        "process": {},
        "diagnostics": {},
        "cleanup": {"owner": "isolated launcher", "receipt": "launch-exit.json"},
    }
    refs = [binding["binary"], *binding["pinnedSources"]]
    for ref in refs:
        path = Path(ref["path"])
        if not path.is_absolute():
            path = repo / path
        observed = identity(path)
        if observed != {"bytes": ref["bytes"], "sha256": ref["sha256"]}:
            raise ValueError("Pinned input changed before execution")
        report["inputIdentities"][str(path)] = observed
    report["inputIdentities"][str(fixture)] = identity(fixture)
    report["inputIdentities"][str(Path(__file__).resolve())] = identity(Path(__file__).resolve())
    version = subprocess.run([str(args.binary), "--version"], capture_output=True, timeout=5, check=True)
    if version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
        raise ValueError("Bound Bun version mismatch")
    if Path(os.environ["TMPDIR"]).resolve() != (root / "tmp").resolve():
        raise ValueError("Test temporary directory is outside the owned root")
    if not root in generated.parents or not root in result_path.parents or not root in observation_path.parents:
        raise ValueError("Generated artifacts escaped the owned root")
    env = {
        **os.environ,
        "LF_RESULT": str(observation_path),
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "OPENCODE_CONFIG_CONTENT": "{}",
    }
    started = time.monotonic()
    with subprocess.Popen(argv, cwd=package, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            stdout, stderr = child.communicate(timeout=binding["outerCapSeconds"] - 10)
            timed_out = False
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate()
            timed_out = True
        report["process"] = {
            "pid": child.pid,
            "exitCode": child.returncode if child.returncode >= 0 else None,
            "signal": -child.returncode if child.returncode < 0 else None,
            "timedOut": timed_out,
            "reaped": child.poll() is not None,
            "elapsedSeconds": time.monotonic() - started,
        }
    for name, data in (("stdout", stdout), ("stderr", stderr)):
        diagnostic = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if len(data) <= 65536:
            diagnostic["tail"] = data.decode("utf-8", "replace")[-8000:]
        report["diagnostics"][name] = diagnostic
    output = (stdout + b"\n" + stderr).decode("utf-8", "replace")
    cases = [
        (status, title.strip())
        for status, title in re.findall(r"(?m)^\s*\((pass|fail)\)\s+(.+?)(?:\s+\[[^\]]+\])?\s*$", output)
    ]
    pass_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) pass\s*$", output)]
    fail_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) fail\s*$", output)]
    report["summary"] = {
        "passed": pass_counts[-1] if pass_counts else None,
        "failed": fail_counts[-1] if fail_counts else None,
        "caseResults": [{"status": status, "name": title} for status, title in cases],
    }
    if report["process"]["exitCode"] == 0 and report["process"]["reaped"] and not timed_out and observation_path.is_file():
        report["observations"] = json.loads(observation_path.read_text())
        observed = report["observations"]
        report["validated"] = {
            "initCount": observed.get("initCount") == 1,
            "interpolation": observed.get("text") == "LF_SHELL space",
            "ownedDirectory": Path(observed.get("directory", "/invalid")).resolve().is_relative_to(root),
            "pwd": observed.get("pwd") == observed.get("directory", "") + "\n",
            "nothrow": observed.get("failure") == {"exitCode": 7, "stdout": "", "stderr": ""},
        }
    unchanged = True
    for path_text, expected in report["inputIdentities"].items():
        path = Path(path_text)
        unchanged = identity(path) == expected and unchanged
    report["inputsUnchanged"] = unchanged
    expected_case = "legacy plugin shell evidence > uses the host shell tag for interpolation, cwd, and nothrow"
    case_valid = report["summary"]["caseResults"] == [{"status": "pass", "name": expected_case}]
    summary_valid = report["summary"]["passed"] == 1 and report["summary"]["failed"] == 0
    if (
        report["validated"]
        and all(report["validated"].values())
        and unchanged
        and case_valid
        and summary_valid
        and report["process"]["exitCode"] == 0
        and report["process"]["reaped"]
    ):
        report["status"] = "passed"
    result_path.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
