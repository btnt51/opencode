"""Run the exact D06 production AppImage and observe its owned backend FS and PTY."""

import argparse
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import signal
import socket
import stat
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    binding = json.loads(args.binding.read_text())
    repo = args.binding.resolve().parents[3]
    root = args.owned_root.resolve(strict=True)
    result = root / "result.json"
    report = {"task": binding["task"], "tupleId": "D06", "target": "AppImage", "status": "failed"}
    phase = "inputs"
    helpers = None
    xserver = None
    socket_path = None
    backend = None
    adapter = None
    devpts_mounted = False
    ptmx_mounted = False
    devpts = Path("/dev/pts")
    ptmx = Path("/dev/ptmx")
    capability_file = root / "d06-capabilities.json"
    try:
        path = repo / binding["displayHelpers"]["path"]
        spec = importlib.util.spec_from_file_location("accepted_display_helpers", path)
        helpers = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helpers)
        verify = lambda key: helpers.verify(repo, binding[key], key)
        assert verify("displayHelpers") == path.resolve()
        assert verify("binary") == args.binary.resolve()
        appimage = verify("appimage")
        bundled = verify("bundledCli")
        metadata = verify("bundledVersion")
        assert metadata.read_text().strip() == "2.0.16"
        assert verify("appAsar").parent == bundled.parent == metadata.parent
        xvfb, xauth, bun, node = (verify(k) for k in ("xvfb", "xauth", "bunBinary", "nodeBinary"))
        public, service_source, playwright = (verify(k) for k in ("publicAdapter", "serviceHelper", "playwrightEntry"))
        client = verify("clientServiceEntry")
        if verify("capabilityChecker") != public.with_name("checker.mjs"):
            raise RuntimeError("Public capability checker differs from the bound adapter sibling")
        helpers.enable_child_subreaper()

        phase = "private devpts"
        if os.readlink("/proc/self/ns/mnt") == binding["hostMountNamespace"]:
            raise RuntimeError("Refusing devpts mount in the original host mount namespace")
        previous_mount = active_mount(devpts)
        previous_ptmx_mount = active_mount(ptmx)
        subprocess.run(["/usr/bin/mount", "-t", "devpts", "-o", "newinstance,ptmxmode=0666,mode=0620",
                        "devpts", str(devpts)], check=True, capture_output=True, timeout=5)
        devpts_mounted = True
        mounted = active_mount(devpts)
        if mounted is None or previous_mount == mounted or not stat.S_ISCHR((devpts / "ptmx").stat().st_mode):
            raise RuntimeError("The private devpts mount is inactive")
        if ptmx.resolve() != devpts / "ptmx":
            if not stat.S_ISCHR(ptmx.stat().st_mode):
                raise RuntimeError("The existing /dev/ptmx is not a character device")
            subprocess.run(["/usr/bin/mount", "--bind", str(devpts / "ptmx"), str(ptmx)],
                           check=True, capture_output=True, timeout=5)
            ptmx_mounted = True
            if active_mount(ptmx) in (None, previous_ptmx_mount):
                raise RuntimeError("The private ptmx bind mount is inactive")
        report["privateDevpts"] = {"previousMountId": previous_mount, "activeMountId": mounted,
                                   "device": "/dev/pts/ptmx", "ptmxBindMounted": ptmx_mounted,
                                   "previousPtmxMountId": previous_ptmx_mount, "activePtmxMountId": active_mount(ptmx)}

        phase = "display"
        xserver, display, authority, socket_path = helpers.start_xvfb(xvfb, xauth, root)
        shell = root / "owned-login-shell"
        helpers.shell_wrapper(shell)
        helper = root / "owned-service"
        helper.write_text("#!/bin/sh\nexec " + shlex.quote(str(bun)) + " " + shlex.quote(str(service_source)) + " \"$@\"\n")
        helper.chmod(0o700)
        env = dict(os.environ)
        env.update(
            DISPLAY=display, XAUTHORITY=str(authority), SHELL=str(shell),
            PATH=f"{bun.parent}:{node.parent}:/usr/bin:/bin", APPIMAGE=str(appimage),
            APPDIR=str(args.binary.parent), D06_CLIENT_SERVICE=str(client),
            D06_BUNDLED_SHA256=binding["bundledCli"]["sha256"], DEBUG="pw:browser",
        )
        phase = "packaged consumer"
        adapter = subprocess.Popen([
            str(node), str(public), "--electron", str(args.binary), "--playwright", str(playwright),
            "--workspace", str(root / "workspace"), "--service-helper", str(helper), "--owned-root", str(root),
            "--client-service", str(client),
        ], cwd=root / "workspace", env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        adapter_timeout = False
        try:
            stdout, stderr = adapter.communicate(timeout=222)
        except subprocess.TimeoutExpired as error:
            adapter_timeout = True
            stdout = error.stdout or b""
            stderr = error.stderr or b""
        report["adapter"] = {"pid": adapter.pid, "exitCode": adapter.returncode, "reaped": not adapter_timeout, "timedOut": adapter_timeout}
        report["adapterCapture"] = {
            "stdoutBytes": len(stdout), "stdoutSHA256": hashlib.sha256(stdout).hexdigest(),
            "stderrBytes": len(stderr), "stderrSHA256": hashlib.sha256(stderr).hexdigest(),
            "stderrTail": stderr.decode("utf-8", "replace")[-12_000:],
        }
        if adapter_timeout:
            raise TimeoutError("Packaged adapter exceeded 222 seconds including owned failure cleanup")
        output = json.loads(stdout)
        report["observation"] = output
        backend_record = root / "backend-live.json"
        if backend_record.is_file():
            backend = json.loads(backend_record.read_text())
            report["backend"] = backend
        if adapter.returncode != 0 or output.get("status") != "passed" or not backend:
            raise RuntimeError("The packaged consumer did not pass")
        phase = "desktop PID proof"
        desktop_pid = output["desktop"]["pid"]
        report["desktopPidAbsent"] = helpers.process_absent(desktop_pid)
        if not report["desktopPidAbsent"]:
            raise RuntimeError("Observed Electron process still present after adapter exit")
        phase = "capability observation"
        capabilities = json.loads(capability_file.read_text())
        report["capabilityObservation"] = capabilities
        if capabilities.get("status") != "passed" or output.get("capabilities", {}).get("status") != "passed":
            raise RuntimeError("The public packaged backend capability checks did not pass")
        phase = "original file identities"
        for name in ("binary", "appimage", "bundledCli", "appAsar"):
            verify(name)
        report["artifactUnchanged"] = True
        report["status"] = "passed"
    except (AssertionError, ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        report["failure"] = {"stage": phase, "category": type(error).__name__, "message": str(error)[:280]}
    finally:
        cleanup = {}
        if adapter is not None and adapter.poll() is None and helpers is not None:
            cleanup["forcedAdapter"] = helpers.safe_process_stop(adapter, 0)
        if xserver is not None and helpers is not None:
            try:
                request = subprocess.run([str(helper), "stop", str(root)], env=env, capture_output=True,
                                         timeout=17, check=False)
                cleanup["publicStop"] = json.loads(request.stdout) if request.returncode == 0 else {"stopped": False}
                if backend:
                    cleanup["backendReaped"] = helpers.reap_known_child(backend["pid"], 5)
                    cleanup["backendPidAbsent"] = helpers.process_absent(backend["pid"])
                    try:
                        with socket.create_connection(("127.0.0.1", backend["port"]), timeout=1):
                            cleanup["listenerRefused"] = False
                    except OSError as error:
                        cleanup["listenerRefused"] = error.errno == errno.ECONNREFUSED
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                cleanup["serviceError"] = type(error).__name__
            if xserver.poll() is None:
                xserver.send_signal(signal.SIGTERM)
            cleanup["display"] = helpers.safe_process_stop(xserver, 3)
            try:
                cleanup["displaySocketClosed"] = bool(helpers.wait_for(lambda: not socket_path.exists(), 3, "display socket remained"))
            except TimeoutError:
                cleanup["displaySocketClosed"] = False
        if capability_file.is_file() and "capabilityObservation" not in report:
            try:
                report["capabilityObservation"] = json.loads(capability_file.read_text())
            except (ValueError, OSError):
                report["capabilityObservation"] = {"status": "invalid-or-incomplete"}
        if ptmx_mounted:
            try:
                unbind = subprocess.run(["/usr/bin/umount", str(ptmx)], check=False, capture_output=True, timeout=5)
                after_ptmx = active_mount(ptmx)
                cleanup["privatePtmx"] = {"unmountExitCode": unbind.returncode, "restoredMountId": after_ptmx,
                                          "removed": unbind.returncode == 0 and after_ptmx == previous_ptmx_mount}
            except (OSError, subprocess.SubprocessError) as error:
                cleanup["privatePtmx"] = {"removed": False, "category": type(error).__name__}
        if devpts_mounted:
            try:
                unmount = subprocess.run(["/usr/bin/umount", str(devpts)], check=False, capture_output=True, timeout=5)
                after_mount = active_mount(devpts)
                cleanup["privateDevpts"] = {"unmountExitCode": unmount.returncode, "restoredMountId": after_mount,
                                            "removed": unmount.returncode == 0 and after_mount == previous_mount}
            except (OSError, subprocess.SubprocessError) as error:
                cleanup["privateDevpts"] = {"removed": False, "category": type(error).__name__}
        logs = sorted(
            log for directory in (root / "data", root / "config", root / "state")
            for log in directory.rglob("*.log") if log.is_file()
        )[:12]
        report["ownedLogs"] = [
            {"path": str(log.relative_to(root)), "tail": log.read_bytes()[-4_000:].decode("utf-8", "replace")}
            for log in logs if log.stat().st_size <= 512_000
        ]
        report["cleanup"] = cleanup
        if report["status"] == "passed" and not (
            cleanup.get("publicStop", {}).get("stopped") and cleanup["publicStop"].get("registrationRemoved")
            and cleanup.get("backendReaped") and cleanup.get("backendPidAbsent") and cleanup.get("listenerRefused")
            and cleanup.get("display", {}).get("exitCode") == 0 and cleanup["display"].get("reaped")
            and cleanup.get("displaySocketClosed") and cleanup.get("privateDevpts", {}).get("removed")
            and (not ptmx_mounted or cleanup.get("privatePtmx", {}).get("removed"))
        ):
            report["status"] = "failed"
            report["failure"] = {"stage": "cleanup", "category": "incomplete"}
        result.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["status"] == "passed" else 1


def active_mount(target):
    with Path("/proc/self/mountinfo").open() as stream:
        return next((row[0] for row in reversed([line.split() for line in stream]) if row[4] == str(target)), None)


if __name__ == "__main__":
    raise SystemExit(main())
