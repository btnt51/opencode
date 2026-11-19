"""Run the owned Legacy ToolContext case against its pinned Original host."""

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
    if binding["baseline"] != "e51fc3232e41bfaa73e7d324f0d40112337b04a0" or binding["runtimeProfile"] != "core-focused-bun-test":
        raise ValueError("Unexpected Original Legacy profile")
    if len(binding["cases"]) != 1 or binding["cases"][0]["name"] != "legacy plugin ToolContext metadata and ask > keeps plugin tool context across allow, deny, and allow again":
        raise ValueError("Unexpected Legacy ToolContext test binding")
    package = Path(binding["cwd"]).resolve(strict=True)
    fixture = Path(__file__).with_name("tool-context.fragment.ts").resolve(strict=True)
    source = fixture.read_text()
    imports = (
        ("@opencode-ai/core/effect/layer-node", package / "node_modules/@opencode-ai/core/src/effect/layer-node.ts"),
        ("@/tool/registry", package / "src/tool/registry.ts"),
        ("@/tool/tool", package / "src/tool/tool.ts"),
        ("../fixture/fixture", package / "test/fixture/fixture.ts"),
        ("../lib/effect", package / "test/lib/effect.ts"),
        ("../fixture/config", package / "test/fixture/config.ts"),
        ("@/config/config", package / "src/config/config.ts"),
        ("@/agent/agent", package / "src/agent/agent.ts"),
        ("@/effect/instance-state", package / "src/effect/instance-state.ts"),
        ("@/session/schema", package / "src/session/schema.ts"),
        ("@/effect/runtime-flags", package / "src/effect/runtime-flags.ts"),
    )
    for module, target in imports:
        if not target.is_file():
            raise ValueError("Bound Original import target is missing")
        specifier = f'"{module}"'
        if specifier not in source:
            raise ValueError("Owned fragment import does not match its frozen content")
        source = source.replace(specifier, json.dumps(target.resolve().as_uri()))
    dependency_link = root / "node_modules"
    if dependency_link.exists() or dependency_link.is_symlink():
        raise ValueError("Owned root already contains a dependency path")
    dependency_link.symlink_to(package / "node_modules", target_is_directory=True)
    generated = root / "tool-context.test.ts"
    generated.write_text(source)
    result_path = root / "result.json"
    observation_path = root / "tool-context-observation.json"
    helper = (package.parent / "plugin/src/tool.ts").resolve(strict=True)
    argv = [str(args.binary), "test", "--timeout", str(binding["testTimeoutMilliseconds"]), str(generated)]
    report = {
        "schemaVersion": 1,
        "task": binding["task"],
        "status": "failed",
        "case": binding["cases"][0],
        "argv": argv,
        "cwd": str(package),
        "runtimeProfile": binding["runtimeProfile"],
        "inputIdentities": {},
        "generatedTest": None,
        "observations": None,
        "validated": None,
        "summary": {"passed": None, "failed": None, "caseResults": []},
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
    for path in (fixture, Path(__file__).resolve(), helper):
        report["inputIdentities"][str(path)] = identity(path)
    report["generatedTest"] = {"path": str(generated), **identity(generated)}
    version = subprocess.run([str(args.binary), "--version"], capture_output=True, timeout=5, check=True)
    if version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
        raise ValueError("Bound Bun version mismatch")
    if Path(os.environ["TMPDIR"]).resolve() != (root / "tmp").resolve():
        raise ValueError("Test temporary directory is outside the owned root")
    if not root in generated.parents or not root in result_path.parents or not root in observation_path.parents:
        raise ValueError("Generated evidence escaped the owned root")
    env = {
        **os.environ,
        "LC_RESULT": str(observation_path),
        "LC_TOOL_CONTEXT": str(root / "tool-context-plugin-observation.json"),
        "LC_PLUGIN_TOOL_HELPER": helper.as_uri(),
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
        entry = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if len(data) <= 65536:
            entry["tail"] = data.decode("utf-8", "replace")[-8000:]
        report["diagnostics"][name] = entry
    output = (stdout + b"\n" + stderr).decode("utf-8", "replace")
    cases = re.findall(r"(?m)^\s*\((pass|fail)\)\s+(.+?)(?:\s+\[[^\]]+\])?\s*$", output)
    pass_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) pass\s*$", output)]
    fail_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) fail\s*$", output)]
    report["summary"] = {
        "passed": pass_counts[-1] if pass_counts else None,
        "failed": fail_counts[-1] if fail_counts else None,
        "caseResults": [{"status": status, "name": name.strip()} for status, name in cases],
    }
    if report["process"]["exitCode"] == 0 and report["process"]["reaped"] and not timed_out and observation_path.is_file():
        report["observations"] = json.loads(observation_path.read_text())
        observed = report["observations"]
        phases = ["allow", "deny", "allow-again"]
        root_path = root.resolve()
        contexts = observed.get("contexts", [])
        asks = observed.get("asks", [])
        metadata = observed.get("metadataCalls", [])
        outputs = observed.get("outputs", [])
        report["validated"] = {
            "outputs": outputs == ["LC_OK:allow", "LC_DENIED:deny", "LC_OK:allow-again"],
            "metadataInvocations": [item.get("metadata") for item in metadata] == [{"phase": phase} for phase in phases]
            and [item.get("title") for item in metadata] == [f"LC:{phase}" for phase in phases],
            "metadataEffectsNotRun": observed.get("metadataEffects") == [],
            "asks": len(asks) == 3
            and all(
                item.get("permission") == "lc.probe"
                and item.get("patterns") == ["owned/*"]
                and item.get("always") == ["owned/*"]
                and item.get("metadata") == {"phase": phase}
                for item, phase in zip(asks, phases, strict=True)
            ),
            "context": len(contexts) == 3
            and [item.get("phase") for item in contexts] == phases
            and [item.get("ask") for item in contexts] == ["fulfilled", "LC_DENIED:deny", "fulfilled"]
            and all(
                item.get("sessionID") == "ses_lc_tool_context"
                and item.get("messageID") == f"msg_lc_{phase}"
                and bool(item.get("agent"))
                and not item.get("aborted")
                and Path(item.get("directory", "/invalid")).resolve().is_relative_to(root_path)
                and Path(item.get("worktree", "/invalid")).resolve().is_relative_to(root_path)
                for item, phase in zip(contexts, phases, strict=True)
            ),
        }
    unchanged = all(identity(Path(name)) == expected for name, expected in report["inputIdentities"].items())
    report["inputsUnchanged"] = unchanged
    expected_case = binding["cases"][0]["name"]
    exact_case = report["summary"]["caseResults"] == [{"status": "pass", "name": expected_case}]
    if (
        report["validated"]
        and all(report["validated"].values())
        and unchanged
        and exact_case
        and report["summary"]["passed"] == 1
        and report["summary"]["failed"] == 0
        and report["process"]["exitCode"] == 0
        and report["process"]["reaped"]
    ):
        report["status"] = "passed"
    result_path.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
