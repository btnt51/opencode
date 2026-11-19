#!/usr/bin/env python3
"""Execute the bound unchanged Original Core cases and retain their test receipt."""

import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path


def identity(path):
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def archive(data):
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "gzipBase64": base64.b64encode(gzip.compress(data, mtime=0)).decode("ascii"),
    }


def selected_cases(binding, logs):
    found = []
    for line in logs.splitlines():
        match = re.fullmatch(r"\s*\((pass|fail)\)\s+(.+?)(?:\s+\[[^\]]+\])?\s*", line)
        if not match:
            continue
        status, title = match.groups()
        case = next((entry for entry in binding["cases"] if title == entry["name"] or title.endswith(" > " + entry["name"])), None)
        found.append({**(case or {"id": None, "name": title}), "status": status})
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--owned-root", type=Path, required=True)
    args = parser.parse_args()
    binding = json.loads(args.binding.read_text())
    repo = args.binding.resolve().parents[3]
    cwd = repo / binding["cwd"]
    argv = [
        str(args.binary), "test", "--timeout", str(binding["testTimeoutMilliseconds"]),
        "--test-name-pattern", binding["filter"], *binding["testFiles"],
    ]
    report = {
        "schemaVersion": 1, "task": binding["task"], "status": "failed",
        "argv": argv, "cwd": str(cwd), "inputIdentities": {}, "providerMode": binding["providerMode"],
        "cases": [], "counts": {"passed": 0, "failed": 0}, "process": {}, "logs": {},
        "cleanup": {"owner": "isolated launcher", "receipt": "launch-exit.json"},
    }
    started = time.monotonic()
    try:
        for ref in [binding["binary"], *binding["pinnedSources"]]:
            observed = identity(repo / ref["path"])
            if observed != {"bytes": ref["bytes"], "sha256": ref["sha256"]}:
                raise ValueError("Pinned input changed")
            report["inputIdentities"][ref["path"]] = observed
        version = subprocess.run([str(args.binary), "--version"], capture_output=True, check=True, timeout=5)
        if version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
            raise ValueError("Bun version mismatch")
        env = dict(os.environ, NO_COLOR="1")
        env.pop("OPENCODE_PASSWORD", None)
        report["ownedConfiguration"] = {key: env[key] for key in (
            "HOME", "OPENCODE_TEST_HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
            "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR",
        )}
        with subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            try:
                stdout, stderr = child.communicate(timeout=binding["outerCapSeconds"] - 10)
                timed_out = False
            except subprocess.TimeoutExpired:
                child.kill()
                stdout, stderr = child.communicate()
                timed_out = True
            report["process"] = {
                "pid": child.pid, "exitCode": child.returncode if child.returncode >= 0 else None,
                "signal": -child.returncode if child.returncode < 0 else None, "timedOut": timed_out,
                "reaped": child.poll() is not None, "elapsedSeconds": time.monotonic() - started,
            }
        if len(stdout) + len(stderr) > 300_000:
            raise ValueError("Focused Core output exceeded retention limit")
        report["logs"] = {"stdout": archive(stdout), "stderr": archive(stderr)}
        logs = (stdout + b"\n" + stderr).decode("utf-8", "replace")
        report["cases"] = selected_cases(binding, logs)
        report["counts"] = {
            "passed": sum(case["status"] == "pass" for case in report["cases"]),
            "failed": sum(case["status"] == "fail" for case in report["cases"]),
        }
        report["summaryCounts"] = {
            status: [int(count) for count in re.findall(rf"(?m)^\s*(\d+) {status}\s*$", logs)]
            for status in ("pass", "fail")
        }
        if report["process"]["exitCode"] != 0 or report["process"]["timedOut"]:
            raise ValueError("Selected Original test invocation failed")
        expected = sorted(case["id"] for case in binding["cases"])
        actual = sorted(case["id"] or "" for case in report["cases"] if case["status"] == "pass")
        if actual != expected or report["counts"]["failed"] or report["summaryCounts"] != {"pass": [len(expected)], "fail": [0]}:
            raise ValueError("Selected case matrix or Bun summary mismatch")
        unchanged = all(identity(repo / path) == value for path, value in report["inputIdentities"].items())
        report["inputIdentitiesUnchanged"] = unchanged
        if not unchanged:
            raise ValueError("Original inputs changed during tests")
        report["status"] = "passed"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        report["failure"] = str(error)
    (args.owned_root / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
