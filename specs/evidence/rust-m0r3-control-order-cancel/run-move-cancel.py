"""Run the isolated queued-move cancellation case against pinned Core."""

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


def input_path(repo, value):
    path = Path(value)
    return path if path.is_absolute() else repo / path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()

    binding_path = args.binding.resolve(strict=True)
    repo = binding_path.parents[3]
    binding = json.loads(binding_path.read_text())
    root = args.owned_root.resolve(strict=True)
    core = input_path(repo, binding["cwd"]).resolve(strict=True)
    original_test = core / "test/session-move.test.ts"
    fragment = input_path(repo, binding["moveCancelFragment"]).resolve(strict=True)
    test_name = binding["moveCancelTestName"]
    package_manifest = core / "package.json"
    owned_core = root / "packages/core"
    owned_test_dir = owned_core / "test"
    owned_test_dir.mkdir(parents=True)
    generated_test = owned_test_dir / "session-move-cancel.test.ts"
    owned_manifest = owned_core / "package.json"
    source_link = owned_core / "src"
    dependency_link = owned_core / "node_modules"
    test_lib_link = owned_test_dir / "lib"
    test_fixture_link = owned_test_dir / "fixture"
    result_path = root / "result.json"
    observation_path = root / "move-cancel-observation.json"

    report = {
        "schemaVersion": 1,
        "task": binding["task"],
        "caseId": "OC-SAME-SESSION-MOVE-CANCEL",
        "status": "failed",
        "profile": binding["runtimeProfile"],
        "cwd": str(owned_core),
        "pinnedSourceDirectory": str(core),
        "generatedTest": str(generated_test),
        "inputs": {},
        "summary": {"passed": 0, "failed": 0, "caseResults": []},
        "observed": None,
        "process": {},
        "cleanup": {"ownedRoot": str(root), "outerLauncher": "launch-exit.json"},
    }

    try:
        if binding.get("task") != "M0.48.r03":
            raise ValueError("Bound task differs from the public case")
        if Path(os.environ["TMPDIR"]).resolve() != (root / "tmp").resolve():
            raise ValueError("Temporary directory is outside the owned root")
        projected_paths = (owned_manifest, source_link, dependency_link, test_lib_link, test_fixture_link)
        if any(path.exists() or path.is_symlink() for path in projected_paths):
            raise ValueError("Owned test import paths already exist")

        manifest_reference = next(
            (
                reference
                for reference in binding["pinnedSources"]
                if input_path(repo, reference["path"]).resolve() == package_manifest.resolve()
            ),
            None,
        )
        if manifest_reference is None:
            raise ValueError("Pinned Core package manifest is missing from the binding")
        manifest_identity = identity(package_manifest)
        if manifest_identity != {"bytes": manifest_reference["bytes"], "sha256": manifest_reference["sha256"]}:
            raise ValueError("Pinned Core package manifest identity did not match")
        owned_manifest.write_bytes(package_manifest.read_bytes())
        source_link.symlink_to(core / "src", target_is_directory=True)

        source = original_test.read_text()
        if not source.endswith("\n})\n"):
            raise ValueError("Pinned source test no longer has its expected suite terminator")
        import_patch = (
            ('import path from "path"\n', 'import path from "path"\nimport { eq } from "drizzle-orm"\n'),
            ('import { SessionEvent } from "@opencode/core/session/event"\n',
             'import { SessionEvent } from "@opencode/core/session/event"\n'
             'import { EventTable } from "@opencode/core/event/sql"\n'),
        )
        for before, after in import_patch:
            if source.count(before) != 1:
                raise ValueError("Pinned move test imports no longer match")
            source = source.replace(before, after, 1)
        generated = source.removesuffix("\n})\n") + "\n" + fragment.read_text() + "\n})\n"
        generated_test.write_text(generated)

        dependency_link.symlink_to(core / "node_modules", target_is_directory=True)
        test_lib_link.symlink_to(core / "test/lib", target_is_directory=True)
        test_fixture_link.symlink_to(core / "test/fixture", target_is_directory=True)
        report["ownedProjections"] = {
            "packageManifest": {
                "source": str(package_manifest),
                "owned": str(owned_manifest),
                "sourceBefore": manifest_identity,
                "ownedBefore": identity(owned_manifest),
            },
            "symlinks": {
                str(path): {"target": str(path.readlink()), "resolved": str(path.resolve(strict=True))}
                for path in (source_link, dependency_link, test_lib_link, test_fixture_link)
            },
            "actualOwnedCwd": str(owned_core.resolve(strict=True)),
            "pinnedSourceDirectory": str(core),
        }

        references = [binding["binary"], *binding["pinnedSources"]]
        for reference in references:
            path = input_path(repo, reference["path"]).resolve(strict=True)
            current = identity(path)
            expected = {"bytes": reference["bytes"], "sha256": reference["sha256"]}
            if current != expected:
                raise ValueError("A pinned input identity did not match")
            report["inputs"][str(path)] = current
        for path in (binding_path, original_test, fragment, package_manifest, Path(__file__).resolve(), generated_test):
            report["inputs"][str(path)] = identity(path)
        report["generatedTestIdentity"] = identity(generated_test)

        binary = args.binary.resolve(strict=True)
        if binary != input_path(repo, binding["binary"]["path"]).resolve(strict=True):
            raise ValueError("Bun path does not match the binding")
        version = subprocess.run([str(binary), "--version"], capture_output=True, check=True, timeout=5)
        if version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
            raise ValueError("Bun version did not match the binding")
        report["bunVersion"] = binding["bunVersion"]
        report["argv"] = [
            str(binary),
            "test",
            "--preload",
            str(core / "test/preload.ts"),
            "--timeout",
            str(binding["testTimeoutMilliseconds"]),
            "--test-name-pattern",
            test_name,
            str(generated_test),
        ]

        environment = dict(os.environ)
        environment["OC_RESULT"] = str(observation_path)
        environment["NO_COLOR"] = "1"
        environment.pop("OPENCODE_PASSWORD", None)
        started = time.monotonic()
        child = subprocess.Popen(
            report["argv"],
            cwd=owned_core,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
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
            report.setdefault("logs", {})[name] = {
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "tail": data.decode("utf-8", "replace")[-8000:],
            }
        output = (stdout + b"\n" + stderr).decode("utf-8", "replace")
        cases = re.findall(r"(?m)^\s*\((pass|fail)\)\s+(.+?)(?:\s+\[[^\]]+\])?\s*$", output)
        pass_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) pass\s*$", output)]
        fail_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) fail\s*$", output)]
        report["summary"] = {
            "passed": pass_counts[-1] if pass_counts else None,
            "failed": fail_counts[-1] if fail_counts else None,
            "caseResults": [{"status": status, "name": title.strip()} for status, title in cases],
        }
        if observation_path.is_file():
            report["observed"] = json.loads(observation_path.read_text())

        report["ownedProjections"]["packageManifest"]["ownedAfter"] = identity(owned_manifest)
        report["generatedTestIdentityAfter"] = identity(generated_test)
        projections_unchanged = (
            report["ownedProjections"]["packageManifest"]["ownedAfter"] == manifest_identity
            and report["generatedTestIdentityAfter"] == report["generatedTestIdentity"]
            and source_link.resolve(strict=True) == (core / "src").resolve(strict=True)
            and dependency_link.resolve(strict=True) == (core / "node_modules").resolve(strict=True)
            and test_lib_link.resolve(strict=True) == (core / "test/lib").resolve(strict=True)
            and test_fixture_link.resolve(strict=True) == (core / "test/fixture").resolve(strict=True)
        )
        report["ownedProjections"]["unchanged"] = projections_unchanged

        input_unchanged = all(identity(Path(path)) == expected for path, expected in report["inputs"].items())
        report["inputsUnchanged"] = input_unchanged
        expected_name = f"Session.move > {test_name}"
        valid_case = report["summary"]["caseResults"] == [{"status": "pass", "name": expected_name}]
        valid_summary = report["summary"]["passed"] == 1 and report["summary"]["failed"] == 0
        if (
            report["observed"]
            and report["observed"].get("caseId") == "OC-SAME-SESSION-MOVE-CANCEL"
            and report["observed"].get("status") == "passed"
            and report["process"].get("exitCode") == 0
            and report["process"].get("reaped")
            and not timed_out
            and valid_case
            and valid_summary
            and input_unchanged
            and projections_unchanged
        ):
            report["status"] = "passed"
        else:
            report["failure"] = "Selected test result, observation, natural exit or pinned input check did not pass."
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        report["failure"] = f"{type(error).__name__}: {str(error)[:400]}"
    finally:
        result_path.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
