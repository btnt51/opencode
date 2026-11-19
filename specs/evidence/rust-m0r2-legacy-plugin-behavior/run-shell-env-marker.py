"""Run the owned PTY shell.env marker case with a private devpts mount."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def active_mount(target):
    with Path("/proc/self/mountinfo").open() as stream:
        return next((row[0] for row in reversed([line.split() for line in stream]) if row[4] == str(target)), None)


def process_absent(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def verify_observation(observed, root, marker):
    project = Path(observed.get("projectDirectory", "/invalid")).resolve()
    cwd = Path(observed.get("childCwd", "/invalid")).resolve()
    marker_path = Path(observed.get("markerPath", "/invalid")).resolve()
    info = observed.get("request", {}).get("info") or {}
    pid = info.get("pid")
    plugin = observed.get("pluginSource", {})
    plugin_text = observed.get("pluginSourceText", "").encode()
    return {
        "created": observed.get("request", {}).get("status") == 200
        and observed.get("request", {}).get("location") == str(project)
        and bool(info.get("id"))
        and isinstance(pid, int)
        and pid > 0,
        "ownedPaths": root in project.parents and project in cwd.parents and project in marker_path.parents,
        "pluginSource": plugin.get("path") == str(project / "plugin.ts")
        and plugin.get("bytes") == len(plugin_text)
        and plugin.get("sha256") == hashlib.sha256(plugin_text).hexdigest(),
        "marker": marker.get("text") == f"caller|plugin|plugin|xterm-256color|{cwd}\n"
        and marker.get("bytes") == len(marker["text"].encode())
        and marker.get("base64") == base64.b64encode(marker["text"].encode()).decode()
        and marker.get("sha256") == hashlib.sha256(marker["text"].encode()).hexdigest(),
        "exitedGet": observed.get("exitedGet", {}).get("status") == 200
        and observed.get("exitedGet", {}).get("location") == str(project)
        and observed.get("exitedGet", {}).get("data", {}).get("status") == "exited"
        and observed.get("exitedGet", {}).get("data", {}).get("exitCode") == 0,
        "delete": observed.get("deletedStatus") == 204 and observed.get("afterDeleteStatus") == 404,
        "firstGetRecorded": len(observed.get("gets", [])) >= 1
        and observed["gets"][0].get("phase") == "before-marker",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    root = args.owned_root.resolve(strict=True)
    repo = args.binding.resolve().parents[3]
    binding = json.loads(args.binding.read_text())
    if binding["baseline"] != "e51fc3232e41bfaa73e7d324f0d40112337b04a0" or binding["runtimeProfile"] != "core-focused-bun-test":
        raise ValueError("Unexpected pinned Legacy Original profile")
    expected_case = "v2 pty HttpApi > observes plugin shell environment through a real PTY child marker"
    if len(binding["cases"]) != 1 or binding["cases"][0]["name"] != expected_case:
        raise ValueError("Unexpected bound shell.env marker case")
    bound_paths = [Path(ref["path"]).as_posix() for ref in binding["pinnedSources"]]
    required_sources = (
        "test/server/httpapi-v2-pty.test.ts",
        "src/server/routes/instance/httpapi/server.ts",
        "src/server/routes/instance/httpapi/handlers/pty.ts",
        "src/server/routes/instance/httpapi/groups/pty.ts",
        "src/server/routes/instance/httpapi/api.ts",
        "src/plugin/pty-environment.ts",
        "src/plugin/index.ts",
        "src/plugin/loader.ts",
        "src/plugin/shared.ts",
        "packages/server/src/handlers/pty.ts",
        "packages/server/src/api.ts",
        "packages/server/src/pty-environment.ts",
        "packages/opencode/node_modules/@opencode-ai/core/src/pty.ts",
        "packages/opencode/node_modules/@opencode-ai/core/src/pty/pty.bun.ts",
        "packages/opencode/node_modules/@opencode-ai/core/src/pty/schema.ts",
        "packages/opencode/node_modules/@opencode-ai/core/src/location.ts",
        "packages/opencode/node_modules/@opencode-ai/core/package.json",
        "node_modules/.bun/bun-pty@0.4.8/node_modules/bun-pty/package.json",
        "node_modules/.bun/bun-pty@0.4.8/node_modules/bun-pty/src/terminal.ts",
        "node_modules/.bun/bun-pty@0.4.8/node_modules/bun-pty/rust-pty/target/release/librust_pty.so",
        "node_modules/.bun/bun-pty@0.4.8/node_modules/bun-pty/rust-pty/target/release/librust_pty_arm64.so",
        "test/fixture/db.ts",
        "test/fixture/fixture.ts",
        "test/preload.ts",
        "bunfig.toml",
    )
    if any(not any(path.endswith(suffix) for path in bound_paths) for suffix in required_sources):
        raise ValueError("Required Original HTTP, PTY, plugin, or fixture source is not bound")
    package = Path(binding["cwd"]).resolve(strict=True)
    fixture = Path(__file__).with_name("shell-env-marker.fragment.ts").resolve(strict=True)
    source = fixture.read_text()
    imports = (
        ("@opencode-ai/core/location", package / "node_modules/@opencode-ai/core/src/location.ts"),
        ("@opencode-ai/core/pty", package / "node_modules/@opencode-ai/core/src/pty.ts"),
        ("../../src/server/routes/instance/httpapi/server", package / "src/server/routes/instance/httpapi/server.ts"),
        ("../fixture/db", package / "test/fixture/db.ts"),
        ("../fixture/fixture", package / "test/fixture/fixture.ts"),
    )
    for module, target in imports:
        if not target.is_file():
            raise ValueError("Pinned Original import target is missing")
        specifier = f'"{module}"'
        if specifier not in source:
            raise ValueError("Owned shell.env fragment import differs from frozen source")
        source = source.replace(specifier, json.dumps(target.resolve().as_uri()))
    dependency_link = root / "node_modules"
    if dependency_link.exists() or dependency_link.is_symlink():
        raise ValueError("Owned root already contains a dependency path")
    dependency_link.symlink_to(package / "node_modules", target_is_directory=True)
    generated = root / "shell-env-marker.test.ts"
    generated.write_text(source)
    result_path = root / "result.json"
    observation_path = root / "shell-env-marker-observation.json"
    argv = [str(args.binary), "test", "--timeout", str(binding["testTimeoutMilliseconds"]), str(generated)]
    report = {
        "schemaVersion": 1,
        "task": binding["task"],
        "status": "failed",
        "case": binding["cases"][0],
        "argv": argv,
        "cwd": str(package),
        "runtimeProfile": binding["runtimeProfile"],
        "inputIdentities": {},
        "generatedTest": {"path": str(generated), **identity(generated)},
        "observations": None,
        "validated": None,
        "summary": {"passed": None, "failed": None, "caseResults": []},
        "process": {},
        "privateDevpts": None,
        "cleanup": {},
    }
    for ref in [binding["binary"], *binding["pinnedSources"]]:
        path = Path(ref["path"])
        if not path.is_absolute():
            path = repo / path
        observed = identity(path)
        if observed != {"bytes": ref["bytes"], "sha256": ref["sha256"]}:
            raise ValueError("Pinned input changed before PTY test")
        report["inputIdentities"][str(path)] = observed
    for path in (fixture, Path(__file__).resolve(), generated):
        report["inputIdentities"][str(path)] = identity(path)
    version = subprocess.run([str(args.binary), "--version"], capture_output=True, timeout=5, check=True)
    if version.stdout.decode().strip() != binding["bunVersion"] or version.stderr:
        raise ValueError("Pinned Bun version mismatch")
    if Path(os.environ["TMPDIR"]).resolve() != (root / "tmp").resolve():
        raise ValueError("Legacy test temporary directory is outside owned root")
    if any(not root in path.parents for path in (generated, result_path, observation_path)):
        raise ValueError("Generated PTY evidence escaped owned root")
    host_mount_namespace = binding.get("hostMountNamespace")
    if not isinstance(host_mount_namespace, str) or not re.fullmatch(r"mnt:\[\d+\]", host_mount_namespace):
        raise ValueError("Bound parent mount namespace identity is malformed")
    isolated_mount_namespace = os.readlink("/proc/self/ns/mnt")
    if isolated_mount_namespace == host_mount_namespace:
        raise ValueError("Refusing devpts setup in the bound parent mount namespace")

    devpts = Path("/dev/pts")
    ptmx = Path("/dev/ptmx")
    previous_devpts_mount = active_mount(devpts)
    previous_ptmx_mount = active_mount(ptmx)
    devpts_mounted = False
    ptmx_mounted = False
    report["privateDevpts"] = {
        "hostMountNamespace": host_mount_namespace,
        "isolatedMountNamespace": isolated_mount_namespace,
        "previousDevptsMountId": previous_devpts_mount,
        "previousPtmxMountId": previous_ptmx_mount,
    }
    child = None
    stdout = b""
    stderr = b""
    timed_out = False
    try:
        if report["privateDevpts"]["isolatedMountNamespace"] == host_mount_namespace:
            raise RuntimeError("Refusing a devpts mount in the bound host mount namespace")
        subprocess.run(
            ["/usr/bin/mount", "-t", "devpts", "-o", "newinstance,ptmxmode=0666,mode=0620", "devpts", str(devpts)],
            check=True,
            capture_output=True,
            timeout=5,
        )
        devpts_mounted = True
        mounted_devpts = active_mount(devpts)
        private_ptmx = devpts / "ptmx"
        if mounted_devpts is None or mounted_devpts == previous_devpts_mount or not stat.S_ISCHR(private_ptmx.stat().st_mode):
            raise RuntimeError("Private devpts did not expose a fresh PTY master")
        if ptmx.resolve() != private_ptmx:
            if not stat.S_ISCHR(ptmx.stat().st_mode):
                raise RuntimeError("The existing /dev/ptmx is not a character device")
            subprocess.run(["/usr/bin/mount", "--bind", str(private_ptmx), str(ptmx)], check=True, capture_output=True, timeout=5)
            ptmx_mounted = True
            mounted_ptmx = active_mount(ptmx)
            if mounted_ptmx is None or mounted_ptmx == previous_ptmx_mount:
                raise RuntimeError("Private /dev/ptmx bind mount is inactive")
        report["privateDevpts"].update({
            "activeDevptsMountId": mounted_devpts,
            "privatePtmxIsCharacterDevice": stat.S_ISCHR(private_ptmx.stat().st_mode),
            "ptmxBindMounted": ptmx_mounted,
            "activePtmxMountId": active_mount(ptmx),
        })
        env = {
            **os.environ,
            "SL_RESULT": str(observation_path),
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
        }
        env.pop("OPENCODE_CONFIG_CONTENT", None)
        started = time.monotonic()
        with subprocess.Popen(argv, cwd=package, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            try:
                stdout, stderr = child.communicate(timeout=binding["outerCapSeconds"] - 25)
            except subprocess.TimeoutExpired:
                timed_out = True
                child.kill()
                stdout, stderr = child.communicate()
            report["process"] = {
                "pid": child.pid,
                "exitCode": child.returncode if child.returncode >= 0 else None,
                "signal": -child.returncode if child.returncode < 0 else None,
                "timedOut": timed_out,
                "reaped": child.poll() is not None,
                "elapsedSeconds": time.monotonic() - started,
            }
        for name, data in (("stdout", stdout), ("stderr", stderr)):
            entry = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            if len(data) <= 65536:
                entry["tail"] = data.decode("utf-8", "replace")[-8000:]
            report.setdefault("diagnostics", {})[name] = entry
        output = (stdout + b"\n" + stderr).decode("utf-8", "replace")
        cases = re.findall(r"(?m)^\s*\((pass|fail)\)\s+(.+?)(?:\s+\[[^\]]+\])?\s*$", output)
        pass_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) pass\s*$", output)]
        fail_counts = [int(value) for value in re.findall(r"(?m)^\s*(\d+) fail\s*$", output)]
        report["summary"] = {
            "passed": pass_counts[-1] if pass_counts else None,
            "failed": fail_counts[-1] if fail_counts else None,
            "caseResults": [{"status": status, "name": name.strip()} for status, name in cases],
        }
        if report["process"]["exitCode"] == 0 and report["process"]["reaped"] and not timed_out and observation_path.is_file():
            report["observations"] = json.loads(observation_path.read_text())
            observed = report["observations"]
            marker = observed.get("marker", {})
            report["validated"] = verify_observation(observed, root, marker)
            report["childPidAbsent"] = process_absent((observed.get("request", {}).get("info") or {}).get("pid"))
            expected_case = binding["cases"][0]["name"]
            if (
                all(report["validated"].values())
                and report["childPidAbsent"]
                and report["summary"]["caseResults"] == [{"status": "pass", "name": expected_case}]
                and report["summary"]["passed"] == 1
                and report["summary"]["failed"] == 0
            ):
                report["status"] = "passed"
    except (AssertionError, OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        report["failure"] = {"category": type(error).__name__, "message": str(error)[:300]}
    finally:
        cleanup = {}
        if ptmx_mounted:
            try:
                unmount = subprocess.run(["/usr/bin/umount", str(ptmx)], check=False, capture_output=True, timeout=5)
                cleanup["privatePtmx"] = {
                    "unmountExitCode": unmount.returncode,
                    "restoredMountId": active_mount(ptmx),
                    "removed": unmount.returncode == 0 and active_mount(ptmx) == previous_ptmx_mount,
                }
            except (OSError, subprocess.SubprocessError) as error:
                cleanup["privatePtmx"] = {"removed": False, "category": type(error).__name__}
        if devpts_mounted:
            try:
                unmount = subprocess.run(["/usr/bin/umount", str(devpts)], check=False, capture_output=True, timeout=5)
                cleanup["privateDevpts"] = {
                    "unmountExitCode": unmount.returncode,
                    "restoredMountId": active_mount(devpts),
                    "removed": unmount.returncode == 0 and active_mount(devpts) == previous_devpts_mount,
                }
            except (OSError, subprocess.SubprocessError) as error:
                cleanup["privateDevpts"] = {"removed": False, "category": type(error).__name__}
        report["cleanup"] = cleanup
        if report["status"] == "passed" and not (
            cleanup.get("privateDevpts", {}).get("removed")
            and (not ptmx_mounted or cleanup.get("privatePtmx", {}).get("removed"))
        ):
            report["status"] = "failed"
            report["failure"] = {"stage": "private devpts teardown"}
        report["inputsUnchanged"] = all(
            identity(Path(path)) == expected for path, expected in report["inputIdentities"].items()
        )
        if report["status"] == "passed" and not report["inputsUnchanged"]:
            report["status"] = "failed"
            report["failure"] = {"stage": "pinned input identity"}
        result_path.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
