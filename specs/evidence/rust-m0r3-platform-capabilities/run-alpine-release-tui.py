"""Run the public release TUI check against the qualified Alpine artifact."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys


def identity(path):
    path = Path(path)
    with path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": sha}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    binding = json.loads(args.binding.read_text())
    owned = args.owned_root.resolve(strict=True)
    repo = args.binding.resolve().parents[3]
    guest = owned / "alpine"
    workspace = owned / "workspace"
    result = owned / "result.json"
    mounts = []
    errors = []
    adapter = {"status": "failed", "tupleId": "B04", "mountsRemoved": False}

    try:
        if binding["tupleId"] != "B04" or os.readlink("/proc/self/ns/mnt") == binding["hostMountNamespace"]:
            raise ValueError("B04 preparation requires a separate private mount namespace")
        original = identity(args.binary)
        if original != binding["binary"]:
            raise ValueError("B04 release artifact identity mismatch")
        checker = repo / binding["publicChecker"]["path"]
        if identity(checker)["sha256"] != binding["publicChecker"]["sha256"]:
            raise ValueError("Public TUI checker identity mismatch")
        template = Path(binding["alpineTemplate"]).resolve(strict=True)
        shutil.copytree(template, guest, symlinks=True, ignore=shutil.ignore_patterns("packages"))
        binary = guest / "usr/local/bin/opencode"
        binary.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.binary, binary)
        copied = identity(binary)
        if {k: copied[k] for k in ("bytes", "sha256")} != {k: original[k] for k in ("bytes", "sha256")}:
            raise ValueError("Projected B04 CLI identity mismatch")
        for name in ("home", "config", "data", "cache", "state", "runtime", "tmp"):
            (guest / "work" / name).mkdir(parents=True)
        for source in (Path("/proc"), Path("/dev/null"), Path("/dev/urandom"), Path("/dev/tty"), Path("/dev/pts"), workspace):
            target = guest / source.relative_to("/")
            if source.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            elif not target.exists():
                target.touch()
            subprocess.run(["/usr/bin/mount", "--bind", str(source), str(target)], check=True, timeout=5, capture_output=True)
            mounts.append(target)
        abi = subprocess.check_output([
            "/usr/sbin/chroot", str(guest), "/bin/sh", "-c",
            "uname -m && cat /etc/alpine-release && /lib/ld-musl-aarch64.so.1 2>&1 | head -n 2",
        ], text=True, timeout=5).splitlines()
        if abi != ["aarch64", "3.23.8", "musl libc (aarch64)", "Version 1.2.5"]:
            raise ValueError("Unexpected native Alpine ABI")

        launcher = owned / "run-alpine-cli"
        env = ["PATH=/usr/local/bin:/usr/bin:/bin", "HOME=/work/home", "OPENCODE_TEST_HOME=/work/home",
               "XDG_CONFIG_HOME=/work/config", "XDG_DATA_HOME=/work/data", "XDG_CACHE_HOME=/work/cache",
               "XDG_STATE_HOME=/work/state", "XDG_RUNTIME_DIR=/work/runtime", "TMPDIR=/work/tmp", "SHELL=/bin/sh"]
        shell = "cd " + shlex.quote(str(workspace)) + ' && exec /usr/local/bin/opencode "$@"'
        command = ["/usr/sbin/chroot", str(guest), "/bin/busybox", "env", *env, "/bin/sh", "-c", shell, "opencode"]
        launcher.write_text("#!/bin/sh\nexec " + shlex.join(command) + ' "$@"\n')
        launcher.chmod(0o700)
        projected = owned / "public-alpine-tui-binding.json"
        projected.write_text(json.dumps({**binding, "binary": identity(launcher)}, indent=2) + "\n")
        adapter.update(nativeABI=abi, artifact=original, copiedArtifact=copied, launcher=identity(launcher), guestWorkspace=str(workspace))
        output = subprocess.run([sys.executable, "-B", str(checker), "--binding", str(projected),
            "--binary", str(launcher), "--owned-root", str(owned)], check=False, timeout=160, capture_output=True)
        adapter["checkerExitCode"] = output.returncode
        adapter["checkerOutputDigest"] = hashlib.sha256(output.stdout + output.stderr).hexdigest()
        adapter["originalUnchanged"] = identity(args.binary) == original and identity(binary) == copied
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        errors.append({"category": type(error).__name__, "errorCode": getattr(error, "returncode", None)})
    finally:
        unmounts = []
        for target in reversed(mounts):
            try:
                done = subprocess.run(["/usr/bin/umount", str(target)], capture_output=True, check=False, timeout=5)
                unmounts.append({"target": str(target.relative_to(guest)), "exitCode": done.returncode})
            except (OSError, subprocess.SubprocessError) as error:
                unmounts.append({"target": str(target.relative_to(guest)), "error": type(error).__name__})
        adapter["unmounts"] = unmounts
        adapter["mountsRemoved"] = bool(mounts) and all(item.get("exitCode") == 0 for item in unmounts)
        adapter["errors"] = errors
        evidence = json.loads(result.read_text()) if result.is_file() else {"tupleId": "B04", "stage": "alpine_setup", "passed": False}
        passed = bool(evidence["passed"] and adapter.get("checkerExitCode") == 0 and adapter.get("originalUnchanged")
                      and adapter["mountsRemoved"] and not errors)
        adapter["status"] = "passed" if passed else "failed"
        evidence["passed"] = passed
        evidence["nativeAlpineAdapter"] = adapter
        result.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
