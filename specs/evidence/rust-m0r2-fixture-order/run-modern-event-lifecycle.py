"""Execute the modern fixture migration and ordered SSE lifecycle using the previously qualified driver and watchdog."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DRIVER = REPO / "rust/e2e/tests/local-discovery/launcher.py"
WATCHDOG = REPO / "rust/e2e/tests/external-initial/test_adapter.py"
RUNNER = REPO / "rust/e2e/tests/fixture-order/test_runtime.py"
BINDING = HERE / "runtime-binding-attempt3.json"
CASE = "eo-modern-ordered-log"
HASHES = {
    DRIVER: "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460",
    WATCHDOG: "77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c",
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def persist(path, item):
    with path.open("x", encoding="utf-8") as output:
        json.dump(item, output, indent=2)
        output.write("\n")


def run_isolated(evidence, overall_deadline):
    driver = load("eo_accepted_driver", DRIVER)
    watchdog = load("eo_accepted_watchdog", WATCHDOG)
    persist(evidence / "namespace-proof.json", driver.proof(evidence))
    deadline = min(overall_deadline, time.monotonic() + 145)
    root = Path(tempfile.mkdtemp(prefix="opencode-local-eo-modern-ordered-log-", dir="/tmp"))
    root_case = root / CASE
    command = [
        "/bin/sh", "-c", 'cd "$1" && shift && exec "$@"', "platform-cwd",
        str(root_case), sys.executable, str(RUNNER), "--binding", str(BINDING), "--result", str(root_case / "result.json"),
        "--lifecycle", str(root_case / "lifecycle.jsonl"),
    ]
    stop = threading.Event()
    watch = {}

    def monitor():
        try:
            watch.update(watchdog.watch_lifecycle(
                evidence / f"{CASE}.spawn.json", CASE,
                root_case / "lifecycle.jsonl", deadline, stop,
                evidence / f"{CASE}.watchdog-failure.json",
            ))
        except Exception as error:
            watch["error"] = {"name": type(error).__name__, "message": str(error)}

    observer = threading.Thread(target=monitor, daemon=True)
    observer.start()
    try:
        result = driver.run_case(evidence, CASE, deadline, 1, owned_root=root, child_argv=command)
    finally:
        stop.set()
        observer.join(2)
        persist(evidence / "scope-watch.json", watch)
    child = result.get("child") or {}
    if observer.is_alive() or result.get("operationError") or result.get("cleanupErrors"):
        raise RuntimeError("Parent operation or cleanup failed")
    if child.get("exitCode") != 0 or not child.get("reaped") or not result["rootCleanup"]["removed"]:
        raise RuntimeError("Expected owned child exit, reap and root removal")
    watchdog.validate_markers(watch)
    if not (evidence / f"{CASE}.evidence" / "result.json").is_file():
        raise RuntimeError("Missing retained child result")


def launch(evidence):
    created = time.monotonic()
    deadline = created + 155
    for path, expected in HASHES.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"Accepted helper identity mismatch: {path.name}")
    tools = "/home/btnt51/.bun/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    env = {
        "PATH": tools,
        **{f"DR_HOST_NS_{name.upper()}": os.readlink(f"/proc/self/ns/{name}")
           for name in ("user", "mnt", "pid", "net")},
    }
    command = [
        "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--pid",
        "--fork", "--kill-child=SIGTERM", "--net", "--mount-proc",
        "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "eo-modern-ordered-log",
        sys.executable, str(Path(__file__).resolve()), "isolated", str(evidence), str(deadline),
    ]
    persist(evidence / "launch-intent.json", {
        "argv": command, "start_monotonic": created, "deadline_monotonic": deadline,
        "namespace_bindings": env,
        "runner": {"path": str(RUNNER), "sha256": hashlib.sha256(RUNNER.read_bytes()).hexdigest()},
        "binding": {"path": str(BINDING), "sha256": hashlib.sha256(BINDING.read_bytes()).hexdigest()},
    })
    try:
        result = subprocess.run(
            command, env=env, capture_output=True,
            timeout=max(0.1, deadline - time.monotonic()),
        )
    except subprocess.TimeoutExpired as error:
        (evidence / "launch.stdout").write_bytes(error.stdout or b"")
        (evidence / "launch.stderr").write_bytes(error.stderr or b"")
        persist(evidence / "launch-exit.json", {
            "exit_code": None,
            "timed_out": True,
            "elapsed_seconds": time.monotonic() - created,
        })
        return 1
    (evidence / "launch.stdout").write_bytes(result.stdout)
    (evidence / "launch.stderr").write_bytes(result.stderr)
    persist(evidence / "launch-exit.json", {"exit_code": result.returncode, "elapsed_seconds": time.monotonic() - created})
    return result.returncode


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "isolated":
        run_isolated(Path(sys.argv[2]), float(sys.argv[3]))
    elif len(sys.argv) == 2:
        evidence = Path(sys.argv[1]).resolve()
        evidence.mkdir(parents=True, exist_ok=False)
        raise SystemExit(launch(evidence))
    else:
        raise SystemExit("Supply an unused evidence directory")
