"""Run a bound public scenario in a private loopback namespace."""

import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PROOF = REPO / "rust/e2e/tests/local-discovery/launcher.py"
PROOF_SHA256 = "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, ensure_ascii=False)
        out.write("\n")


def isolate(evidence, root, binding_path, runner):
    if digest(PROOF) != PROOF_SHA256:
        raise RuntimeError("Qualified namespace proof helper changed")
    module = importlib.util.spec_from_file_location("sse_namespace_proof", PROOF)
    proof = importlib.util.module_from_spec(module)
    module.loader.exec_module(proof)
    write(evidence / "namespace.json", proof.proof(evidence))

    binding = json.loads(binding_path.read_text())
    binary = REPO / binding["binary"]["path"]
    expected = binding["binary"]["sha256"]
    if digest(binary) != expected:
        raise RuntimeError("Pinned baseline binary changed")
    for name in ("home", "config", "data", "cache", "state", "runtime", "tmp", "workspace",
                 *binding.get("ownedDirectories", [])):
        if Path(name).name != name or name in ("", ".", ".."):
            raise RuntimeError("Unsupported owned directory name")
        (root / name).mkdir()
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "TZ": "UTC",
        "HOME": str(root / "home"), "OPENCODE_TEST_HOME": str(root / "home"),
        "XDG_DATA_HOME": str(root / "data"), "XDG_STATE_HOME": str(root / "state"),
        "XDG_CACHE_HOME": str(root / "cache"), "XDG_CONFIG_HOME": str(root / "config"),
        "XDG_RUNTIME_DIR": str(root / "runtime"), "TMPDIR": str(root / "tmp"),
        "OPENCODE_CONFIG_CONTENT": "{}", "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "OPENCODE_DISABLE_MODELS_FETCH": "1", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null", "OPENCODE_PASSWORD": "owned-native-sse-2026",
        "PYTHONDONTWRITEBYTECODE": "1", "OPENCODE_TEST_ROOT": str(root),
    }
    argv = [
        sys.executable, "-B", str(runner), "--binding", str(binding_path),
        "--binary", str(binary), "--owned-root", str(root),
    ]
    projected = {}
    if binding.get("runtimeProfile") == "server-process-bun-persist":
        module_root = root / "node_modules"
        (module_root / "@opencode").mkdir(parents=True)
        for name, item in binding["modules"].items():
            destination = REPO / item["directory"]
            if digest(REPO / item["manifest"]["path"]) != item["manifest"]["sha256"]:
                raise RuntimeError("Pinned runtime module metadata changed")
            (module_root / name).symlink_to(destination, target_is_directory=True)
            projected[name] = str(destination)
        copied = root / "start-persistent-server.ts"
        shutil.copyfile(REPO / binding["entrypoint"]["path"], copied)
        if digest(copied) != binding["entrypoint"]["sha256"]:
            raise RuntimeError("Owned host entrypoint identity changed")
        for ref in binding["pinnedSources"]:
            if digest(REPO / ref["path"]) != ref["sha256"]:
                raise RuntimeError("Pinned server source changed")
        argv.extend(["--server-entrypoint", str(copied)])
    write(evidence / "dispatch.json", {
        "argv": argv, "bindingSHA256": digest(binding_path), "runnerSHA256": digest(runner),
        "binarySHA256": expected, "ownedRoot": str(root), "projectedModules": projected,
        "runtimeProfile": binding.get("runtimeProfile", binding.get("profile", "compiled-cli-default")),
    })
    completed = subprocess.run(argv, cwd=REPO / "rust/e2e", env=env, capture_output=True)
    captured = binding.get("captures", [])
    if any(Path(name).name != name or not name.endswith(".sse") for name in captured):
        raise RuntimeError("Unsupported evidence capture name")
    for name, cap in (("result.json", 500_000), ("host-scope.jsonl", 4096),
                      *((name, 2_000_000) for name in captured)):
        artifact = root / name
        if artifact.is_file():
            if artifact.stat().st_size > cap:
                raise RuntimeError(f"Evidence file exceeds declared size: {name}")
            shutil.copyfile(artifact, evidence / name)
    after = digest(binary)
    write(evidence / "child.json", {
        "exitCode": completed.returncode, "reaped": True, "binaryUnchanged": after == expected,
        "stdoutSHA256": hashlib.sha256(completed.stdout).hexdigest(),
        "stderrSHA256": hashlib.sha256(completed.stderr).hexdigest(),
    })
    if after != expected or any(digest(REPO / ref["path"]) != ref["sha256"]
                                for ref in binding.get("pinnedSources", [])):
        raise RuntimeError("Pinned runtime identity changed during native observation")
    if completed.returncode == 0 and projected:
        observation = json.loads((evidence / "result.json").read_text())
        markers = [json.loads(line) for line in (evidence / "host-scope.jsonl").read_text().splitlines()]
        if [item["event"] for item in markers] != ["before-app-disposal", "after-app-disposal"] or any(
            item["pid"] != observation["cleanup"]["pid"] for item in markers
        ):
            raise RuntimeError("Persistent host disposal markers did not match the server PID")
        stamps = [datetime.fromisoformat(item["at"].replace("Z", "+00:00")) for item in markers]
        seconds = (stamps[1] - stamps[0]).total_seconds()
        if not 0 <= seconds <= binding["disposalCapSeconds"]:
            raise RuntimeError("Persistent host scope disposal exceeded declared bound")
        write(evidence / "scope-verified.json", {"status": "passed", "pid": markers[0]["pid"], "disposalSeconds": seconds})
    return completed.returncode


def launch(evidence, binding_path, runner):
    evidence.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "PYTHONDONTWRITEBYTECODE": "1",
        **{f"DR_HOST_NS_{name.upper()}": os.readlink(f"/proc/self/ns/{name}")
           for name in ("user", "mnt", "pid", "net")},
    }
    outcome = {"exitCode": None, "timedOut": False}
    root = None
    outer_cap = json.loads(binding_path.read_text())["outerCapSeconds"]
    try:
        with tempfile.TemporaryDirectory(prefix="opencode-loopback-case-", dir="/tmp") as directory:
            root = Path(directory)
            argv = [
                "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork",
                "--kill-child=SIGTERM", "--net", "--mount-proc", "/bin/sh", "-c",
                'ip link set lo up && exec "$@"', "opencode-scenario-namespace",
                sys.executable, "-B", str(Path(__file__).resolve()), "isolated",
                str(evidence), str(root), str(binding_path), str(runner),
            ]
            write(evidence / "launch-intent.json", {
                "argv": argv, "namespaceBindings": env, "capSeconds": outer_cap,
            })
            try:
                completed = subprocess.run(argv, env=env, capture_output=True, timeout=outer_cap)
                outcome.update(
                    exitCode=completed.returncode,
                    stdoutSHA256=hashlib.sha256(completed.stdout).hexdigest(),
                    stderrSHA256=hashlib.sha256(completed.stderr).hexdigest(),
                )
            except subprocess.TimeoutExpired:
                outcome["timedOut"] = True
    finally:
        outcome.update(root=str(root), rootAbsent=root is not None and not root.exists(),
                       elapsedSeconds=time.monotonic() - started)
        write(evidence / "launch-exit.json", outcome)
    return 0 if outcome["exitCode"] == 0 and outcome["rootAbsent"] else 1


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "isolated":
        raise SystemExit(isolate(*(Path(argument) for argument in sys.argv[2:])))
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--runner", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(launch(args.output.resolve(), args.binding.resolve(strict=True), args.runner.resolve(strict=True)))
