"""Project the qualified B04 native Alpine environment for public PTY capability checks."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys


def identity(path):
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
    root = args.owned_root.resolve(strict=True)
    checker = args.binding.resolve().parents[3] / binding["publicChecker"]["path"]
    result_path = root / "result.json"
    alpine = root / "alpine"
    workspace = root / "workspace"
    mounts = []
    server_stderr = workspace / ".b04-owned-server.stderr"
    runtime = {"qualifiedArtifact": identity(args.binary), "namespace": "outer isolated launcher",
               "mountsRemoved": False, "artifactUnchanged": False, "ownedAlpine": str(alpine)}
    exit_code = 1
    failures = []
    try:
        checker = checker.resolve(strict=True)
        if runtime["qualifiedArtifact"] != binding["binary"] or identity(checker)["sha256"] != binding["publicChecker"]["sha256"]:
            raise ValueError("Input identity mismatch")
        template = Path(binding["alpineTemplate"]).resolve(strict=True)
        shutil.copytree(template, alpine, symlinks=True, ignore=shutil.ignore_patterns("packages"))
        cli = alpine / "usr/local/bin/opencode"
        shutil.copy2(args.binary, cli)
        if identity(cli)["sha256"] != binding["binary"]["sha256"]:
            raise ValueError("Copied release artifact mismatch")
        for name in ("home", "config", "data", "cache", "state", "runtime", "tmp"):
            (alpine / "work" / name).mkdir(parents=True)
        mapped_workspace = alpine / workspace.relative_to("/")
        mapped_workspace.mkdir(parents=True)
        for source in (Path("/proc"), Path("/dev/null"), Path("/dev/urandom"), workspace):
            target = alpine / source.relative_to("/")
            if source.parent == Path("/dev"):
                target.touch()
            subprocess.run(["/usr/bin/mount", "--bind", str(source), str(target)], check=True)
            mounts.append(target)
        pts = alpine / "dev/pts"
        pts.mkdir(exist_ok=True)
        subprocess.run([
            "/usr/bin/mount", "-t", "devpts", "-o", "newinstance,ptmxmode=0666,mode=0620",
            "devpts", str(pts),
        ], check=True)
        mounts.append(pts)
        ptmx = alpine / "dev/ptmx"
        ptmx.unlink(missing_ok=True)
        ptmx.symlink_to("pts/ptmx")
        runtime["ownedDevpts"] = {"path": str(pts), "newInstance": True, "ptmx": "pts/ptmx"}
        abi = subprocess.check_output([
            "/usr/sbin/chroot", str(alpine), "/bin/sh", "-c",
            "uname -m && cat /etc/alpine-release && /lib/ld-musl-aarch64.so.1 2>&1 | head -n 2",
        ], text=True, timeout=5).splitlines()
        if abi != ["aarch64", "3.23.8", "musl libc (aarch64)", "Version 1.2.5"]:
            raise ValueError("Unexpected Alpine or musl identity")
        passwd = alpine / "etc/passwd"
        if not passwd.is_file():
            raise ValueError("Alpine passwd fixture missing")
        runtime["nativeABI"] = abi
        runtime["samePathWorkspace"] = str(workspace)
        runtime["guestCLI"] = "/usr/local/bin/opencode"
        command = (
            "cd " + shlex.quote(str(workspace)) + " && exec /usr/local/bin/opencode \"$@\"" + " 2>" + shlex.quote(str(server_stderr))
        )
        wrapper = root / "run-musl-release"
        wrapper.write_text(
            "#!/bin/sh\nexec /usr/sbin/chroot " + shlex.quote(str(alpine)) + " /bin/busybox env "
            "PATH=/usr/local/bin:/usr/bin:/bin HOME=/work/home OPENCODE_TEST_HOME=/work/home "
            "XDG_CONFIG_HOME=/work/config XDG_DATA_HOME=/work/data XDG_CACHE_HOME=/work/cache "
            "XDG_STATE_HOME=/work/state XDG_RUNTIME_DIR=/work/runtime TMPDIR=/work/tmp "
            "/bin/busybox sh -c " + shlex.quote(command) + " opencode \"$@\"\n"
        )
        wrapper.chmod(0o700)
        projected = root / "public-checker-binding.json"
        projected.write_text(json.dumps({**binding, "binary": identity(wrapper)}, indent=2) + "\n")
        runtime["wrapper"] = identity(wrapper)
        runtime["checkerBinding"] = identity(projected)
        completed = subprocess.run([
            sys.executable, "-B", str(checker), "--binding", str(projected), "--binary", str(wrapper),
            "--owned-root", str(root),
        ], env=dict(os.environ), timeout=78, check=False)
        exit_code = completed.returncode
        runtime["artifactUnchanged"] = identity(cli)["sha256"] == binding["binary"]["sha256"] and identity(args.binary) == binding["binary"]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        failures.append(f"{type(error).__name__}: {error}")
    finally:
        for target in reversed(mounts):
            completed = subprocess.run(["/usr/bin/umount", str(target)], capture_output=True, text=True, timeout=4, check=False)
            if completed.returncode != 0:
                failures.append("Mount teardown failed at " + str(target.relative_to(alpine)))
        runtime["mountsRemoved"] = not any(reason.startswith("Mount teardown") for reason in failures)
        runtime["mountCount"] = len(mounts)
        runtime["adapterFailures"] = failures
        data = json.loads(result_path.read_text()) if result_path.is_file() else {"task": binding["task"], "tupleId": "B04"}
        if server_stderr.is_file():
            diagnostic = identity(server_stderr)
            if diagnostic["bytes"] <= 64 * 1024:
                diagnostic["base64"] = base64.b64encode(server_stderr.read_bytes()).decode("ascii")
            runtime["serverStderr"] = diagnostic
        data["nativeAlpineAdapter"] = runtime
        result_path.write_text(json.dumps(data, indent=2) + "\n")
    return 0 if exit_code == 0 and runtime["artifactUnchanged"] and not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
