"""Dispatch the public PTY handshake tests on private loopback."""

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
RUNNER = REPO / "rust/e2e/tests/ws-handshake/run_scenario.py"
PROOF = REPO / "rust/e2e/tests/local-discovery/launcher.py"
PROOF_SHA = "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460"
PATH = "/usr/sbin:/usr/bin:/sbin:/bin"


def binding():
    return json.loads(BINDING.read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def verify(ref):
    path = REPO / ref["path"]
    if path.stat().st_size != ref["bytes"] or digest(path) != ref["sha256"]:
        raise RuntimeError("Bound application artifact changed")
    return path


def isolate(evidence, root):
    if digest(PROOF) != PROOF_SHA:
        raise RuntimeError("Qualified namespace helper changed")
    spec = importlib.util.spec_from_file_location("wh_namespace_proof", PROOF)
    proof = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(proof)
    write(evidence / "namespace.json", proof.proof(evidence))
    config = binding()
    binary = verify(config["binary"])
    companion = config["companion"]
    verified = verify(companion)
    verify(companion["manifest"])
    verify(companion["lock"])
    for name in ("home", "workspace", "config", "cache", "data", "state", "runtime", "tmp"):
        (root / name).mkdir()
    installed = Path(shutil.copy2(verified, root / "opencode-pty"))
    if digest(installed) != companion["sha256"]:
        raise RuntimeError("Owned companion changed")
    env = {
        "PATH": PATH, "LANG": "C.UTF-8", "TZ": "UTC",
        "HOME": str(root / "home"), "OPENCODE_TEST_HOME": str(root / "home"),
        **{f"XDG_{name.upper()}_HOME": str(root / name) for name in ("config", "cache", "data", "state")},
        "XDG_RUNTIME_DIR": str(root / "runtime"), "TMPDIR": str(root / "tmp"),
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "OPENCODE_CONFIG_CONTENT": "{}", "OPENCODE_PASSWORD": "owned-wh-loopback-password",
        "OPENCODE_PTY_BIN": str(installed), "PYTHONDONTWRITEBYTECODE": "1",
    }
    command = [
        sys.executable, "-B", str(RUNNER), "--binding", str(BINDING),
        "--binary", str(binary), "--owned-root", str(root),
    ]
    write(evidence / "dispatch.json", {
        "argv": command, "runnerSHA256": digest(RUNNER), "bindingSHA256": digest(BINDING),
        "companionSHA256": companion["sha256"], "companionVersion": companion["version"],
    })
    child = subprocess.run(command, cwd=REPO / "rust/e2e", env=env, capture_output=True)
    receipt = root / "result.json"
    if receipt.is_file() and receipt.stat().st_size <= 500_000:
        shutil.copyfile(receipt, evidence / "result.json")
    remaining = []
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if (p / "comm").read_text().strip() == "opencode-pty":
                remaining.append(int(p.name))
        except (FileNotFoundError, ProcessLookupError):
            continue
    unchanged = digest(installed) == companion["sha256"] and digest(binary) == config["binary"]["sha256"]
    write(evidence / "child.json", {
        "exitCode": child.returncode, "reaped": True, "binaryAndCompanionUnchanged": unchanged,
        "persistentDaemonPIDsAfterShutdown": remaining,
        "stdoutSHA256": hashlib.sha256(child.stdout).hexdigest(),
        "stderrSHA256": hashlib.sha256(child.stderr).hexdigest(),
    })
    return 0 if child.returncode == 0 and not remaining and unchanged and receipt.is_file() else 1


def launch(evidence):
    evidence.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    cap = binding()["outerCapSeconds"]
    env = {
        "PATH": PATH, "PYTHONDONTWRITEBYTECODE": "1",
        **{f"DR_HOST_NS_{name.upper()}": os.readlink(f"/proc/self/ns/{name}")
           for name in ("user", "mnt", "pid", "net")},
    }
    result = {"exitCode": None, "timedOut": False}
    root = None
    try:
        with tempfile.TemporaryDirectory(prefix="opencode-wh-native-", dir="/tmp") as directory:
            root = Path(directory)
            argv = [
                "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--pid",
                "--fork", "--kill-child=SIGTERM", "--net", "--mount-proc",
                "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "wh-namespace",
                sys.executable, "-B", str(Path(__file__).resolve()), "isolated",
                str(evidence), str(root),
            ]
            write(evidence / "launch-intent.json", {"argv": argv, "capSeconds": cap, "namespaces": env})
            try:
                execution = subprocess.run(argv, env=env, capture_output=True, timeout=cap)
                result.update(
                    exitCode=execution.returncode,
                    stdoutSHA256=hashlib.sha256(execution.stdout).hexdigest(),
                    stderrSHA256=hashlib.sha256(execution.stderr).hexdigest(),
                )
            except subprocess.TimeoutExpired:
                result["timedOut"] = True
    finally:
        result.update(root=str(root), rootAbsent=root is not None and not root.exists(),
                      elapsedSeconds=time.monotonic() - start)
        write(evidence / "launch-exit.json", result)
    return 0 if result["exitCode"] == 0 and result["rootAbsent"] else 1


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "isolated":
        raise SystemExit(isolate(Path(sys.argv[2]), Path(sys.argv[3])))
    if len(sys.argv) == 2:
        raise SystemExit(launch(Path(sys.argv[1]).resolve()))
    raise SystemExit("Supply a fresh directory for native WebSocket evidence")
