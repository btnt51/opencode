"""Run the public replay/framing scenario in a private loopback namespace."""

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
BINDING = HERE / "runtime-binding.json"
RUNNER = REPO / "rust/e2e/tests/sse-live/run_scenario.py"
PROOF = REPO / "rust/e2e/tests/local-discovery/launcher.py"
PROOF_SHA256 = "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, ensure_ascii=False)
        out.write("\n")


def isolate(evidence, root):
    if digest(PROOF) != PROOF_SHA256:
        raise RuntimeError("Qualified namespace proof helper changed")
    module = importlib.util.spec_from_file_location("sse_namespace_proof", PROOF)
    proof = importlib.util.module_from_spec(module)
    module.loader.exec_module(proof)
    write(evidence / "namespace.json", proof.proof(evidence))

    binding = json.loads(BINDING.read_text())
    binary = REPO / binding["binary"]["path"]
    expected = binding["binary"]["sha256"]
    if digest(binary) != expected:
        raise RuntimeError("Pinned baseline binary changed")
    for name in ("home", "config", "data", "cache", "state", "runtime", "tmp", "workspace"):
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
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    argv = [
        sys.executable, "-B", str(RUNNER), "--binding", str(BINDING),
        "--binary", str(binary), "--owned-root", str(root),
    ]
    write(evidence / "dispatch.json", {
        "argv": argv, "bindingSHA256": digest(BINDING), "runnerSHA256": digest(RUNNER),
        "binarySHA256": expected, "ownedRoot": str(root),
    })
    completed = subprocess.run(argv, cwd=REPO / "rust/e2e", env=env, capture_output=True)
    for name, cap in (("result.json", 500_000), ("durable.sse", 2_000_000), ("volatile.sse", 2_000_000)):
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
    if after != expected:
        raise RuntimeError("Pinned baseline binary changed during native observation")
    return completed.returncode


def launch(evidence):
    evidence.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "PYTHONDONTWRITEBYTECODE": "1",
        **{f"DR_HOST_NS_{name.upper()}": os.readlink(f"/proc/self/ns/{name}")
           for name in ("user", "mnt", "pid", "net")},
    }
    outcome = {"exitCode": None, "timedOut": False}
    root = None
    outer_cap = json.loads(BINDING.read_text())["outerCapSeconds"]
    try:
        with tempfile.TemporaryDirectory(prefix="opencode-sse-follow-", dir="/tmp") as directory:
            root = Path(directory)
            argv = [
                "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork",
                "--kill-child=SIGTERM", "--net", "--mount-proc", "/bin/sh", "-c",
                'ip link set lo up && exec "$@"', "sse-follow-namespace",
                sys.executable, "-B", str(Path(__file__).resolve()), "isolated",
                str(evidence), str(root),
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
    if len(sys.argv) == 4 and sys.argv[1] == "isolated":
        raise SystemExit(isolate(Path(sys.argv[2]), Path(sys.argv[3])))
    if len(sys.argv) == 2:
        raise SystemExit(launch(Path(sys.argv[1]).resolve()))
    raise SystemExit("Supply a fresh directory for shared SSE evidence")
