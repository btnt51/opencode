"""Prove plugin storage survives three independent Linux processes."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[4]
RELEASE = ROOT / "rust/target/v2-base-upgrade"
BUN = ROOT / "rust/target/opencode-231-tools/bun"
SOURCE = ROOT / "rust/e2e/tests/embedded-instance-v232/storage-restart.test.ts"
REVISION = "ec718a9f9ea590753fd6c88721eff165a9c8a7b7"


def binding(path):
    return {
        "path": str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def run_phase(phase, root, stage, shared, output):
    profile = root / phase
    profile.mkdir()
    env = {
        "PATH": os.pathsep.join([str(BUN.parent), "/usr/sbin", "/usr/bin", "/sbin", "/bin"]),
        "HOME": str(profile),
        "TMPDIR": str(profile),
        "LANG": "C.UTF-8",
        "XDG_CONFIG_HOME": str(profile / "config"),
        "XDG_CACHE_HOME": str(profile / "cache"),
        "XDG_STATE_HOME": str(profile / "state"),
        "XDG_DATA_HOME": str(profile / "data"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "INSTANCE_STORAGE_PHASE": phase,
        "INSTANCE_STORAGE_ROOT": str(shared),
    }
    command = [
        "unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork",
        "--kill-child=SIGKILL", "--net", "--mount-proc", "/bin/sh", "-c",
        'ip link set lo up && ip -j link && exec "$@"', "storage-phase",
        str(BUN), "test", "--timeout", "60000", "./" + SOURCE.name,
    ]
    started = time.monotonic()
    with subprocess.Popen(command, cwd=stage, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        try:
            raw = proc.communicate(timeout=80)[0]
        except subprocess.TimeoutExpired:
            proc.kill()
            raw = proc.communicate()[0]
        ended = time.monotonic()
    text = raw.decode(errors="replace")
    interfaces = json.loads(text.splitlines()[0]) if text.startswith("[") else []
    loopback = len(interfaces) == 1 and interfaces[0]["ifname"] == "lo" and "UP" in interfaces[0]["flags"]
    log = output.with_name(f"{output.stem}-{phase}.log.gz")
    log.write_bytes(gzip.compress(raw, mtime=0))
    return {
        "phase": phase, "instanceStorageRoot": str(shared), "databasePath": str(shared / "database.sqlite"),
        "databaseExistsAtEnd": (shared / "database.sqlite").is_file(), "testProcessProfile": str(profile),
        "argv": command, "startedMonotonic": started, "reapedMonotonic": ended, "networkNamespacePID": proc.pid,
        "reaped": proc.returncode is not None, "exitCode": proc.returncode, "seconds": round(ended - started, 2),
        "loopbackOnly": loopback, "passed": proc.returncode == 0 and loopback and " 1 pass" in text and " 0 fail" in text,
        "log": binding(log),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output.resolve()
    if output.exists():
        raise ValueError("Supply an unused output path.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=RELEASE, text=True).strip()
    if revision != REVISION or subprocess.check_output(["git", "diff", "--name-only", "HEAD"], cwd=RELEASE):
        raise ValueError("The checkout must match the pinned release.")
    if (platform.system(), platform.machine()) != ("Linux", "aarch64"):
        raise ValueError("The supported runtime is Linux ARM64.")
    boots = []
    with tempfile.TemporaryDirectory(prefix="oc-instance-restart-") as directory:
        root = Path(directory)
        shared = root / "persisted"
        stage = root / "stage"
        modules = stage / "node_modules/@opencode"
        modules.mkdir(parents=True)
        shared.mkdir()
        for package in ["sdk", "plugin"]:
            (modules / package).symlink_to(RELEASE / "packages" / package)
        (stage / "package.json").write_text('{"private":true,"type":"module"}')
        shutil.copyfile(SOURCE, stage / SOURCE.name)
        assert SOURCE.read_bytes() == (stage / SOURCE.name).read_bytes()
        for phase in "ABC":
            boot = run_phase(phase, root, stage, shared, output)
            boots.append(boot)
            if not boot["passed"]:
                break
    same_database = len({boot["databasePath"] for boot in boots}) == 1
    sequential = all(earlier["reapedMonotonic"] <= later["startedMonotonic"] for earlier, later in zip(boots, boots[1:]))
    passed = (
        len(boots) == 3 and all(boot["passed"] and boot["reaped"] and boot["databaseExistsAtEnd"] for boot in boots)
        and len({boot["networkNamespacePID"] for boot in boots}) == 3 and same_database and sequential and not root.exists()
    )
    report = {
        "revision": REVISION, "platform": "linux-arm64", "status": "passed" if passed else "failed",
        "source": binding(SOURCE), "launcher": binding(Path(__file__).resolve()), "bunSha256": binding(BUN)["sha256"],
        "rootRemoved": not root.exists(), "oneSQLitePath": same_database, "sequentialProcessWait": sequential, "boots": boots,
    }
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(report["status"], [boot["exitCode"] for boot in boots])
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
