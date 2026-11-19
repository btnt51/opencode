"""Run the owned two-plugin hook dispatch case on pinned Legacy Original."""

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


def part(label):
    return {"id": f"prt_hd_{label}", "sessionID": "ses_hd", "messageID": "msg_hd", "type": "text", "text": label}


def validate(observation, root):
    hooks = [
        "chat.message",
        "command.execute.before",
        "tool.execute.before",
        "tool.execute.after",
        "experimental.chat.messages.transform",
        "experimental.session.compacting",
        "experimental.text.complete",
        "tool.definition",
    ]
    user = {
        "id": "msg_hd",
        "sessionID": "ses_hd",
        "role": "user",
        "time": {"created": 1},
        "agent": "build",
        "model": {"providerID": "fixture", "modelID": "fixture"},
    }
    expected_inputs = {
        "chat.message": {"sessionID": "ses_hd", "messageID": "msg_hd", "agent": "build"},
        "command.execute.before": {"command": "hd", "sessionID": "ses_hd", "arguments": ""},
        "tool.execute.before": {"tool": "hd", "sessionID": "ses_hd", "callID": "call_hd"},
        "tool.execute.after": {
            "tool": "hd", "sessionID": "ses_hd", "callID": "call_hd", "args": {"trusted": True}
        },
        "experimental.chat.messages.transform": {},
        "experimental.session.compacting": {"sessionID": "ses_hd"},
        "experimental.text.complete": {"sessionID": "ses_hd", "messageID": "msg_hd", "partID": "prt_hd"},
        "tool.definition": {"toolID": "hd"},
    }
    trace = observation.get("trace", [])
    result = {
        "callbacks": len([row for row in trace if row.get("marker", "").endswith(":start")]) == 16
        and len([row for row in trace if row.get("marker", "").endswith(":end")]) == 16,
        "hookGroups": [row.get("hook") for row in trace]
        == [hook for hook in hooks for _ in range(4)],
        "inputsAndOrder": True,
        "outputs": observation.get("outputs")
        == {
            "chat": {"message": user, "parts": [part("A"), part("B")]},
            "command": {"parts": [part("A"), part("B")]},
            "before": {"args": {"order": "AB"}},
            "after": {"title": "hd", "output": "AB", "metadata": {"trusted": True}},
            "messages": {
                "messages": [
                    {"info": user, "parts": [part("A")]},
                    {"info": user, "parts": [part("B")]},
                ]
            },
            "compact": {"context": ["A", "B"]},
            "complete": {"text": "AB"},
            "definition": {"description": "AB", "parameters": {}},
        },
        "pluginSources": len(observation.get("pluginSources", [])) == 2,
    }
    expected_markers = ["A:start", "A:end", "B:start", "B:end"]
    for hook in hooks:
        rows = [row for row in trace if row.get("hook") == hook]
        result["inputsAndOrder"] = result["inputsAndOrder"] and len(rows) == 4
        if len(rows) != 4:
            continue
        result["inputsAndOrder"] = result["inputsAndOrder"] and [row.get("marker") for row in rows] == expected_markers
        result["inputsAndOrder"] = result["inputsAndOrder"] and all(row.get("input") == expected_inputs[hook] for row in rows)
        result["inputsAndOrder"] = result["inputsAndOrder"] and rows[1].get("output") == rows[2].get("output")
    for source in observation.get("pluginSources", []):
        path = Path(source.get("path", "/invalid")).resolve()
        result["pluginSources"] = result["pluginSources"] and path.is_relative_to(root)
        result["pluginSources"] = result["pluginSources"] and path.name in ("plugin-a.ts", "plugin-b.ts")
        result["pluginSources"] = result["pluginSources"] and source.get("bytes", 0) > 0
        result["pluginSources"] = result["pluginSources"] and bool(re.fullmatch(r"[0-9a-f]{64}", source.get("sha256", "")))
    return result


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
    expected_case = "plugin.trigger > dispatches eight legacy hooks through two loaded plugins in order"
    if len(binding["cases"]) != 1 or binding["cases"][0]["name"] != expected_case:
        raise ValueError("Unexpected bound legacy hook case")
    bound_paths = [Path(ref["path"]).as_posix() for ref in binding["pinnedSources"]]
    required_sources = (
        "test/plugin/trigger.test.ts",
        "src/plugin/index.ts",
        "src/plugin/loader.ts",
        "src/plugin/shared.ts",
        "packages/plugin/src/index.ts",
    )
    if any(not any(path.endswith(suffix) for path in bound_paths) for suffix in required_sources):
        raise ValueError("Required Original dispatcher and hook contract sources are not bound")
    package = Path(binding["cwd"]).resolve(strict=True)
    fixture = Path(__file__).with_name("hook-dispatch.fragment.ts").resolve(strict=True)
    source = fixture.read_text()
    imports = (
        ("@opencode-ai/core/cross-spawn-spawner", package / "node_modules/@opencode-ai/core/src/cross-spawn-spawner.ts"),
        ("@opencode-ai/core/npm", package / "node_modules/@opencode-ai/core/src/npm.ts"),
        ("../../src/account/account", package / "src/account/account.ts"),
        ("../../src/auth", package / "src/auth/index.ts"),
        ("../../src/effect/runtime-flags", package / "src/effect/runtime-flags.ts"),
        ("../../src/plugin/index", package / "src/plugin/index.ts"),
        ("../fixture/fixture", package / "test/fixture/fixture.ts"),
        ("../lib/effect", package / "test/lib/effect.ts"),
        ("../fake/account", package / "test/fake/account.ts"),
        ("../fake/auth", package / "test/fake/auth.ts"),
        ("../fake/npm", package / "test/fake/npm.ts"),
        ("@opencode-ai/core/effect/app-node-builder", package / "node_modules/@opencode-ai/core/src/effect/app-node-builder.ts"),
        ("@opencode-ai/core/effect/layer-node", package / "node_modules/@opencode-ai/core/src/effect/layer-node.ts"),
    )
    for module, target in imports:
        if not target.is_file():
            raise ValueError("Pinned Original import target is missing")
        specifier = f'"{module}"'
        if specifier not in source:
            raise ValueError("Owned fragment import differs from the frozen adapter")
        source = source.replace(specifier, json.dumps(target.resolve().as_uri()))
    dependency_link = root / "node_modules"
    if dependency_link.exists() or dependency_link.is_symlink():
        raise ValueError("Owned root already contains a dependency path")
    dependency_link.symlink_to(package / "node_modules", target_is_directory=True)
    generated = root / "hook-dispatch.test.ts"
    generated.write_text(source)
    result_path = root / "result.json"
    observation_path = root / "hook-dispatch-observation.json"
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
    refs = [binding["binary"], *binding["pinnedSources"]]
    for ref in refs:
        path = Path(ref["path"])
        if not path.is_absolute():
            path = repo / path
        observed = identity(path)
        if observed != {"bytes": ref["bytes"], "sha256": ref["sha256"]}:
            raise ValueError("Pinned input changed before test execution")
        report["inputIdentities"][str(path)] = observed
    for path in (fixture, Path(__file__).resolve()):
        report["inputIdentities"][str(path)] = identity(path)
    report["inputIdentities"][str(generated)] = identity(generated)
    version = subprocess.run([str(args.binary), "--version"], capture_output=True, timeout=5, check=True)
    if version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
        raise ValueError("Pinned Bun version mismatch")
    if Path(os.environ["TMPDIR"]).resolve() != (root / "tmp").resolve():
        raise ValueError("Legacy test temp directory is outside owned root")
    if not root in generated.parents or not root in result_path.parents or not root in observation_path.parents:
        raise ValueError("Generated evidence escaped owned root")
    env = {
        **os.environ,
        "HD_RESULT": str(observation_path),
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
        report["validated"] = validate(report["observations"], root)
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
