"""Run real Legacy plugin initialization, raw event publication, and disposal."""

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


def validate(observed, root, trace_file):
    trace = observed.get("trace", [])
    publications = observed.get("publications", [])
    source = observed.get("pluginSource", {})
    directory = Path(observed.get("directory", "/invalid")).resolve()
    other_directory = Path(observed.get("otherDirectory", "/invalid")).resolve()
    expected_trace = [
        {"hook": "config", "model": "fixture/model"},
        {
            "hook": "event",
            "id": publications[0].get("id") if publications else None,
            "type": "test.legacy.lifecycle",
            "properties": {"text": "MATCH"},
        },
        {"hook": "dispose", "marker": "complete"},
    ]
    publication_texts = [item.get("data", {}).get("text") for item in publications]
    publication_locations = [item.get("location") for item in publications]
    source_text = observed.get("pluginSourceText", "").encode()
    trace_bytes = trace_file.read_bytes()
    jsonl_lines = [json.loads(line) for line in trace_bytes.decode().splitlines()]
    checks = {
        "pluginInitCalls": observed.get("pluginInitCalls") == 2,
        "pluginSource": source.get("path", "") == str(directory / "plugin.ts")
        and source.get("bytes") == len(source_text)
        and source.get("sha256") == hashlib.sha256(source_text).hexdigest(),
        "directories": root in directory.parents
        and root in other_directory.parents
        and directory != other_directory
        and observed.get("worktree")
        and root in Path(observed["worktree"]).resolve().parents,
        "publications": len(publications) == 4
        and len({item.get("id") for item in publications}) == 4
        and all(str(item.get("id", "")).startswith("evt_") for item in publications)
        and all(item.get("type") == "test.legacy.lifecycle" for item in publications)
        and publication_texts == ["MATCH", "OTHER", "GLOBAL", "AFTER"]
        and [item.get("directory") if isinstance(item, dict) else None for item in publication_locations]
        == [str(directory), str(other_directory), None, str(directory)],
        "callbacks": trace == expected_trace
        and observed.get("afterFirstDispose") == expected_trace
        and observed.get("afterRepeatedDispose") == expected_trace,
        "jsonl": observed.get("traceFile") == str(trace_file)
        and observed.get("traceJSONL") == trace_bytes.decode()
        and jsonl_lines == expected_trace,
    }
    return checks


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
        raise ValueError("Unexpected pinned Legacy Original profile")
    expected_case = "legacy plugin lifecycle > observes loaded legacy plugin config event scoping and disposal"
    if len(binding["cases"]) != 1 or binding["cases"][0]["name"] != expected_case:
        raise ValueError("Unexpected bound natural lifecycle case")
    bound_paths = [Path(ref["path"]).as_posix() for ref in binding["pinnedSources"]]
    required_sources = (
        "test/plugin/trigger.test.ts",
        "packages/opencode/bunfig.toml",
        "packages/opencode/test/preload.ts",
        "src/plugin/index.ts",
        "src/plugin/loader.ts",
        "src/plugin/shared.ts",
        "src/event-v2-bridge.ts",
        "src/project/instance-store.ts",
        "src/project/bootstrap-service.ts",
        "src/effect/instance-state.ts",
        "src/effect/instance-registry.ts",
        "src/effect/instance-ref.ts",
        "test/fixture/fixture.ts",
        "test/lib/effect.ts",
        "packages/plugin/src/index.ts",
        "packages/opencode/node_modules/@opencode-ai/core/src/event.ts",
        "packages/opencode/node_modules/@opencode-ai/core/src/schema.ts",
    )
    if any(not any(path.endswith(suffix) for path in bound_paths) for suffix in required_sources):
        raise ValueError("Required plugin lifecycle source identities are not bound")
    package = Path(binding["cwd"]).resolve(strict=True)
    fixture = Path(__file__).with_name("natural-lifecycle-v1.1.fragment.ts").resolve(strict=True)
    source = fixture.read_text()
    imports = (
        ("@opencode-ai/core/cross-spawn-spawner", package / "node_modules/@opencode-ai/core/src/cross-spawn-spawner.ts"),
        ("@opencode-ai/core/event", package / "node_modules/@opencode-ai/core/src/event.ts"),
        ("@opencode-ai/core/schema", package / "node_modules/@opencode-ai/core/src/schema.ts"),
        ("@opencode-ai/core/npm", package / "node_modules/@opencode-ai/core/src/npm.ts"),
        ("@opencode-ai/core/effect/app-node-builder", package / "node_modules/@opencode-ai/core/src/effect/app-node-builder.ts"),
        ("@opencode-ai/core/effect/layer-node", package / "node_modules/@opencode-ai/core/src/effect/layer-node.ts"),
        ("../../src/account/account", package / "src/account/account.ts"),
        ("../../src/auth", package / "src/auth/index.ts"),
        ("../../src/effect/instance-ref", package / "src/effect/instance-ref.ts"),
        ("../../src/effect/runtime-flags", package / "src/effect/runtime-flags.ts"),
        ("../../src/project/bootstrap-service", package / "src/project/bootstrap-service.ts"),
        ("../../src/project/instance-store", package / "src/project/instance-store.ts"),
        ("../../src/plugin/index", package / "src/plugin/index.ts"),
        ("../fixture/fixture", package / "test/fixture/fixture.ts"),
        ("../lib/effect", package / "test/lib/effect.ts"),
        ("../fake/account", package / "test/fake/account.ts"),
        ("../fake/auth", package / "test/fake/auth.ts"),
        ("../fake/npm", package / "test/fake/npm.ts"),
    )
    for module, target in imports:
        if not target.is_file():
            raise ValueError("Pinned Original import target is missing")
        specifier = f'"{module}"'
        if specifier not in source:
            raise ValueError("Owned lifecycle fragment import differs from frozen content")
        source = source.replace(specifier, json.dumps(target.resolve().as_uri()))
    dependency_link = root / "node_modules"
    if dependency_link.exists() or dependency_link.is_symlink():
        raise ValueError("Owned root already contains a dependency path")
    dependency_link.symlink_to(package / "node_modules", target_is_directory=True)
    generated = root / "natural-lifecycle-v1.1.test.ts"
    generated.write_text(source)
    result_path = root / "result.json"
    observation_path = root / "natural-lifecycle-v1.1-observation.json"
    trace_path = root / "natural-lifecycle-v1.1.jsonl"
    trace_path.write_text("")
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
        "generatedTest": {"path": str(generated), **identity(generated)},
        "observations": None,
        "validated": None,
        "summary": {"passed": None, "failed": None, "caseResults": []},
        "process": {},
        "diagnostics": {},
        "cleanup": {"owner": "isolated launcher", "receipt": "launch-exit.json"},
    }
    for ref in [binding["binary"], *binding["pinnedSources"]]:
        path = Path(ref["path"])
        if not path.is_absolute():
            path = repo / path
        observed = identity(path)
        if observed != {"bytes": ref["bytes"], "sha256": ref["sha256"]}:
            raise ValueError("Pinned input changed before lifecycle test")
        report["inputIdentities"][str(path)] = observed
    for path in (fixture, Path(__file__).resolve(), generated):
        report["inputIdentities"][str(path)] = identity(path)
    version = subprocess.run([str(args.binary), "--version"], capture_output=True, timeout=5, check=True)
    if version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
        raise ValueError("Pinned Bun version mismatch")
    if Path(os.environ["TMPDIR"]).resolve() != (root / "tmp").resolve():
        raise ValueError("Legacy test temporary directory is outside owned root")
    if any(not root in path.parents for path in (generated, result_path, observation_path, trace_path)):
        raise ValueError("Generated lifecycle evidence escaped owned root")
    env = {
        **os.environ,
        "NL_RESULT": str(observation_path),
        "NL_TRACE_FILE": str(trace_path),
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
    }
    env.pop("OPENCODE_CONFIG_CONTENT", None)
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
        report["traceJSONL"] = {**identity(trace_path), "text": trace_path.read_text()}
        report["validated"] = validate(report["observations"], root, trace_path)
    report["inputsUnchanged"] = all(identity(Path(name)) == expected for name, expected in report["inputIdentities"].items())
    if (
        report["validated"]
        and all(report["validated"].values())
        and report["inputsUnchanged"]
        and report["summary"]["caseResults"] == [{"status": "pass", "name": expected_case}]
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
