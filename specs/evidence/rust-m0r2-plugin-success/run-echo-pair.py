"""Run two unchanged plugin fixtures through the pinned public SDKs."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
BASELINE = REPO / "rust/target/v2-baseline"
BUN = Path("/home/btnt51/.bun/bin/bun")
RUNNER = REPO / "rust/e2e/tests/plugin-success/run-echo.ts"
PROOF = REPO / "rust/e2e/tests/local-discovery/launcher.py"
PROOF_SHA = "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460"
PATH = "/home/btnt51/.bun/bin:/usr/bin:/bin:/usr/sbin:/sbin"
MODES = ("promise", "effect")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def record(path, value):
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2)
        output.write("\n")


def source():
    args = ["/usr/bin/git", "-C", str(BASELINE)]
    revision = subprocess.check_output([*args, "rev-parse", "HEAD"], text=True)
    dirty = subprocess.check_output([*args, "status", "--porcelain", "--untracked-files=no"], text=True)
    if revision.strip() != PIN or dirty:
        raise RuntimeError("Pinned SDK tree does not match the clean baseline")
    return {
        name: sha((BASELINE / name).read_bytes()) for name in (
            "bun.lock", "packages/sdk/package.json", "packages/sdk/src/index.ts",
            "packages/sdk/src/promise.ts", "packages/sdk/src/effect/opencode.ts",
            "packages/plugin/package.json", "packages/client/package.json",
        )
    }


def run_case(evidence, mode, fixture, runner_hash):
    seed = REPO / fixture["path"]
    if sha(seed.read_bytes()) != fixture["sha256"]:
        raise RuntimeError("Fixture digest changed before setup")
    started = time.monotonic()
    receipt = {"mode": mode, "fixture": fixture, "runnerSHA256": runner_hash}
    root = None
    try:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix=f"opencode-plugin-echo-{mode}-") as directory:
            root = Path(directory)
            for name in ("workspace", "config", "data", "cache", "state", "home", "tmp", "node_modules/@opencode"):
                (root / name).mkdir(parents=True)
            dependencies = {
                "@opencode/sdk": BASELINE / "packages/sdk",
                "@opencode/plugin": BASELINE / "packages/plugin",
                "effect": (BASELINE / "packages/sdk/node_modules/effect").resolve(strict=True),
            }
            receipt["modules"] = {}
            for name, destination in dependencies.items():
                (root / "node_modules" / name).symlink_to(destination, target_is_directory=True)
                manifest = (destination / "package.json").read_bytes()
                receipt["modules"][name] = {
                    "path": str(destination), "packageJSONSHA256": sha(manifest),
                    "version": json.loads(manifest)["version"],
                }
            opaque = root / "fixture.ts"
            shutil.copyfile(seed, opaque)
            runner = root / "run-echo.ts"
            shutil.copyfile(RUNNER, runner)
            if sha(opaque.read_bytes()) != fixture["sha256"] or sha(runner.read_bytes()) != runner_hash:
                raise RuntimeError("Owned input copy digest changed")
            args = [str(BUN), "--no-env-file", "run", "run-echo.ts", mode]
            env = {
                "PATH": PATH,
                "HOME": str(root / "home"), "OPENCODE_TEST_HOME": str(root / "home"),
                "TMPDIR": str(root / "tmp"), "TZ": "UTC", "LANG": "C.UTF-8",
                **{f"XDG_{key.upper()}_HOME": str(root / key) for key in ("config", "cache", "data", "state")},
                "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1",
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
            }
            receipt["argv"] = args
            child = subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            receipt.update(pid=child.pid, timedOut=False)
            try:
                out, err = child.communicate(timeout=31)
            except subprocess.TimeoutExpired:
                receipt["timedOut"] = True
                os.killpg(child.pid, signal.SIGKILL)
                out, err = child.communicate(timeout=3)
            receipt.update(exitCode=child.returncode, reaped=child.returncode is not None,
                           stdoutSHA256=sha(out), stderrSHA256=sha(err))
            try:
                os.killpg(child.pid, 0)
            except ProcessLookupError:
                receipt["processGroupAbsent"] = True
            else:
                receipt["processGroupAbsent"] = False
                os.killpg(child.pid, signal.SIGKILL)

            if (root / "result.json").is_file():
                result = json.loads((root / "result.json").read_text())
                record(evidence / f"{mode}.observation.json", result)
            if (root / "lifecycle.jsonl").is_file():
                raw_markers = (root / "lifecycle.jsonl").read_bytes()
                if len(raw_markers) > 4096:
                    raise RuntimeError("Unexpected plugin lifecycle marker size")
                markers = [json.loads(line) for line in raw_markers.splitlines()]
                record(evidence / f"{mode}.scope.json", markers)
                if [marker["event"] for marker in markers] == ["before-app-disposal", "after-app-disposal"] and all(marker["pid"] == child.pid for marker in markers):
                    before, after = [datetime.fromisoformat(mark["at"].replace("Z", "+00:00")) for mark in markers]
                    receipt["disposalSeconds"] = (after - before).total_seconds()
            receipt["sourceSHA256After"] = sha(seed.read_bytes())
            receipt["copySHA256After"] = sha(opaque.read_bytes())
            cleanup = root / "workspace/cleanup-marker"
            receipt["cleanupMarkerDone"] = cleanup.is_file() and cleanup.read_bytes() == b"done"
            receipt["status"] = "passed" if (
                receipt["exitCode"] == 0 and receipt["processGroupAbsent"] and not receipt["timedOut"]
                and 0 <= receipt.get("disposalSeconds", -1) <= 10
                and receipt["cleanupMarkerDone"] and (root / "result.json").is_file()
                and receipt["sourceSHA256After"] == receipt["copySHA256After"] == fixture["sha256"]
            ) else "failed"
    finally:
        receipt.update(root=str(root), rootAbsent=root is not None and not root.exists(),
                       elapsedSeconds=time.monotonic() - started)
        record(evidence / f"{mode}.parent.json", receipt)
    if receipt.get("status") != "passed" or not receipt["rootAbsent"]:
        raise RuntimeError(f"Plugin echo case {mode} failed an observed gate")


def isolated(evidence):
    if sha(PROOF.read_bytes()) != PROOF_SHA:
        raise RuntimeError("Previously checked namespace proof helper has changed")
    spec = importlib.util.spec_from_file_location("sdk_namespace_proof", PROOF)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    record(evidence / "namespace.json", helper.proof(evidence))
    anchors = source()
    plan = json.loads((HERE / "plan-census-attempt1.json").read_text())
    runner_hash = sha(RUNNER.read_bytes())
    version = subprocess.check_output([str(BUN), "--version"], text=True).strip()
    if version != "1.4.2" or plan["baseline"] != PIN:
        raise RuntimeError("Unexpected SDK runtime binding")
    record(evidence / "binding.json", {
        "baseline": PIN, "source": anchors, "runnerSHA256": runner_hash,
        "bunVersion": version, "bunSHA256": sha(BUN.read_bytes()), "cases": plan["plannedCases"],
    })
    try:
        for mode in MODES:
            case = next(case for case in plan["plannedCases"] if case["id"] == f"echo-{mode}")
            run_case(evidence, mode, case["fixture"], runner_hash)
    finally:
        after = source()
        record(evidence / "source-after.json", {"source": after, "unchanged": after == anchors})
        if after != anchors:
            raise RuntimeError("Pinned SDK changed during qualification")


def launch(evidence):
    evidence.mkdir(parents=True, exist_ok=False)
    env = {
        "PATH": PATH, "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        **{f"DR_HOST_NS_{name.upper()}": os.readlink(f"/proc/self/ns/{name}")
           for name in ("user", "mnt", "pid", "net")},
    }
    argv = [
        "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork",
        "--kill-child=SIGTERM", "--net", "--mount-proc", "/bin/sh", "-c",
        'ip link set lo up && exec "$@"', "plugin-echo-namespace",
        sys.executable, "-B", str(Path(__file__).resolve()), "isolated", str(evidence),
    ]
    record(evidence / "launch-intent.json", {"argv": argv, "timeoutSeconds": 85, "namespaces": env})
    started = time.monotonic()
    outcome = {"timedOut": False, "exitCode": None}
    try:
        completed = subprocess.run(argv, env=env, capture_output=True, timeout=85)
        outcome.update(exitCode=completed.returncode, stdoutSHA256=sha(completed.stdout),
                       stderrSHA256=sha(completed.stderr))
        if completed.returncode and completed.stderr:
            (evidence / "launch-diagnostics.txt").write_text(
                completed.stderr.decode(errors="replace").splitlines()[-1] + "\n"
            )
    except subprocess.TimeoutExpired:
        outcome["timedOut"] = True
    record(evidence / "launch-exit.json", {**outcome, "elapsedSeconds": time.monotonic()-started})
    return 0 if outcome["exitCode"] == 0 else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "isolated":
        isolated(Path(sys.argv[2]))
    elif len(sys.argv) == 2:
        raise SystemExit(launch(Path(sys.argv[1]).resolve()))
    else:
        raise SystemExit("Supply a fresh output directory for the isolated echo pair")
