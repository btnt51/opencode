"""Run the stock B04 binary in an owned Alpine root on the native host kernel."""

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import time


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BASE = HERE.parent / "rust-m0r2-platform-tuples/run-platform-lifecycle.py"
BASE_SHA = "911596c8df364a819a0db55f9d276b956d3792f5407fcf60b15ee511ec5f468e"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def isolate(evidence, deadline, root, template, artifact, artifact_sha):
    if digest(BASE) != BASE_SHA:
        raise RuntimeError("Frozen platform lifecycle helper changed")
    spec = importlib.util.spec_from_file_location("qualified_platform_lifecycle", BASE)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    for source, expected in base.HASHES.items():
        if digest(source) != expected:
            raise RuntimeError(f"Qualified runtime helper changed: {source.name}")
    base.RUNNER = REPO / "rust/e2e/tests/platform-tuples/run-info-b04.py"
    alpine = root / "alpine"
    shutil.copytree(template, alpine, symlinks=True, ignore=shutil.ignore_patterns("packages"))
    cli = alpine / "usr/local/bin/opencode"
    shutil.copy2(artifact, cli)
    if digest(cli) != artifact_sha:
        raise RuntimeError("Alpine CLI digest does not match the release build")
    for name in ("home", "config", "data", "cache", "state", "tmp"):
        (alpine / "work" / name).mkdir(parents=True)
    wrapper = root / "opencode-musl"
    wrapper.write_text(
        "#!/bin/sh\n"
        f"exec /usr/sbin/chroot {shlex.quote(str(alpine))} /bin/busybox env "
        "PATH=/usr/local/bin:/usr/bin:/bin HOME=/work/home OPENCODE_TEST_HOME=/work/home "
        "XDG_CONFIG_HOME=/work/config XDG_DATA_HOME=/work/data XDG_CACHE_HOME=/work/cache "
        "XDG_STATE_HOME=/work/state TMPDIR=/work/tmp /usr/local/bin/opencode \"$@\"\n"
    )
    wrapper.chmod(0o700)
    mounted = []
    try:
        for name in ("proc", "dev/null", "dev/urandom"):
            target = alpine / name
            if name.startswith("dev/"):
                target.touch()
            subprocess.run(["/usr/bin/mount", "--bind", f"/{name}", str(target)], check=True)
            mounted.append(target)
        runtime = subprocess.check_output([
            "/usr/sbin/chroot", str(alpine), "/bin/sh", "-c",
            "uname -m && cat /etc/alpine-release && /lib/ld-musl-aarch64.so.1 2>&1 | head -n 2",
        ], text=True, timeout=5)
        if not runtime.startswith("aarch64\n3.23.8\nmusl libc (aarch64)\n"):
            raise RuntimeError("Alpine version or native ABI mismatch")
        record(evidence / "runtime-binding.json", {
            "runtime": runtime.splitlines(), "artifactSHA256": artifact_sha,
            "wrapperSHA256": digest(wrapper), "runnerSHA256": digest(base.RUNNER),
            "BaseLauncherSHA256": BASE_SHA,
        })
        base.run_isolated(evidence, deadline, "B04", wrapper)
        if digest(cli) != artifact_sha:
            raise RuntimeError("CLI bytes changed during Alpine lifecycle")
    finally:
        for target in reversed(mounted):
            subprocess.run(["/usr/bin/umount", str(target)], check=True)


def launch(evidence):
    build = json.loads((HERE / "build6.json").read_text())
    artifact = Path(build["artifact"]["path"])
    template = artifact.parents[3] / "alpine"
    artifact_sha = build["artifact"]["sha256"]
    if build["exitCode"] != 0 or digest(artifact) != artifact_sha:
        raise RuntimeError("The stock B04 release artifact failed validation")
    evidence.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        **{f"DR_HOST_NS_{name.upper()}": os.readlink(f"/proc/self/ns/{name}")
           for name in ("user", "mnt", "pid", "net")},
    }
    result = {"exitCode": None, "timedOut": False}
    root = None
    try:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="opencode-b04-alpine-") as directory:
            root = Path(directory)
            command = [
                "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--pid", "--fork",
                "--kill-child=SIGTERM", "--net", "--mount-proc",
                "/bin/sh", "-c", 'ip link set lo up && exec "$@"', "platform-b04-alpine",
                sys.executable, "-B", str(Path(__file__).resolve()), "isolated",
                str(evidence), str(start + 82), str(root), str(template), str(artifact), artifact_sha,
            ]
            record(evidence / "launch-intent.json", {
                "argv": command, "start": datetime.now(timezone.utc).isoformat(),
                "monotonicStart": start, "deadlineSeconds": 85, "source": env,
            })
            with (evidence / "launch.stdout").open("wb") as out, (evidence / "launch.stderr").open("wb") as err:
                try:
                    completed = subprocess.run(command, env=env, stdout=out, stderr=err, timeout=85)
                    result["exitCode"] = completed.returncode
                except subprocess.TimeoutExpired:
                    result["timedOut"] = True
    finally:
        result.update(elapsedSeconds=time.monotonic() - start, alpineRoot=str(root),
                      alpineRootAbsent=root is not None and not root.exists())
        record(evidence / "launch-exit.json", result)
    return 0 if result["exitCode"] == 0 and result["alpineRootAbsent"] else 1


if __name__ == "__main__":
    if len(sys.argv) == 8 and sys.argv[1] == "isolated":
        isolate(Path(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]),
                Path(sys.argv[5]), Path(sys.argv[6]), sys.argv[7])
    elif len(sys.argv) == 2:
        raise SystemExit(launch(Path(sys.argv[1]).resolve()))
    else:
        raise SystemExit("Supply a fresh path for B04 runtime evidence")
