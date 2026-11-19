"""Run one isolated Original Electron Desktop Session-read scenario."""

from __future__ import annotations

import argparse
import base64
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit


APP_VERSION = "2.0.16"
ELECTRON_VERSION = "44.4.3"
SEED_ID = "ses_desktop_consumer"
SEED_TITLE = "DESKTOP_CONSUMER_SEEDED"
APP_TIMEOUT_SECONDS = 20
SERVICE_TIMEOUT_SECONDS = 20
XSERVER_TIMEOUT_SECONDS = 10
FLOW_TIMEOUT_SECONDS = 60
PR_SET_CHILD_SUBREAPER = 36
ADAPTER_PROGRESS = {"start", "launched", "window", "seeded", "reload", "home-click",
                    "heading", "api-read", "quit", "closed"}


class XvfbStartError(RuntimeError):
    def __init__(self, category: str, exit_code: int | None):
        super().__init__("isolated display startup failed")
        self.category = category
        self.exit_code = exit_code


def identity(path: Path) -> dict[str, int | str]:
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify(repo: Path, value: dict, label: str) -> Path:
    path = Path(value["path"])
    if not path.is_absolute():
        path = repo / path
    observed = identity(path)
    if observed != {"bytes": value["bytes"], "sha256": value["sha256"]}:
        raise RuntimeError(f"{label} identity changed")
    return path.resolve()


def reference_path(repo: Path, value: dict | str) -> Path:
    raw = value["path"] if isinstance(value, dict) else value
    path = Path(raw)
    return path if path.is_absolute() else repo / path


def safe_process_stop(process: subprocess.Popen, seconds: int) -> dict:
    if process.poll() is None:
        try:
            process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
    return {"pid": process.pid, "exitCode": process.returncode, "reaped": process.poll() is not None}


def listener_refused(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.3):
            return False
    except OSError:
        return True


def process_absent(pid: int | None) -> bool:
    if not pid:
        return True
    try:
        os.kill(pid, 0)
        return False
    except ProcessLookupError:
        return True
    except PermissionError:
        return False


def enable_child_subreaper():
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "could not enable child-process reaping")


def reap_known_child(pid: int | None, timeout: float) -> bool:
    if not pid:
        return False
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            waited, _ = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                return True
        except ChildProcessError:
            if process_absent(pid):
                return True
        time.sleep(0.05)
    return process_absent(pid)


def wait_for(predicate, timeout: float, description: str):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise TimeoutError(description)


def adapter_progress(stderr: bytes) -> list[str]:
    observed = []
    for line in stderr.decode("utf-8", "replace").splitlines():
        match = re.fullmatch(r"DL_STAGE ([A-Za-z0-9_-]{1,32})", line.strip())
        if match and match.group(1) in ADAPTER_PROGRESS:
            observed.append(match.group(1))
    return observed


def adapter_failure(stdout: bytes) -> str | None:
    for line in stdout.decode("utf-8", "replace").splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        stage = value.get("failedStage") if isinstance(value, dict) else None
        if isinstance(stage, str) and re.fullmatch(r"[A-Za-z0-9 _-]{1,80}", stage):
            return stage
    return None


def run_helper(node: Path, helper: Path, env: dict, owned_root: Path, workspace: Path, mode: str) -> dict:
    argv = [str(node), str(helper), "--owned-root", str(owned_root), "--mode", mode]
    if mode == "seed":
        argv.extend(["--workspace", str(workspace)])
    result = subprocess.run(argv, cwd=env["DESKTOP_QUALIFICATION_REPO"], env=env,
                            capture_output=True, text=True, timeout=SERVICE_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise RuntimeError(f"public service {mode} helper failed")
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if len(lines) != 1:
        raise RuntimeError(f"public service {mode} helper returned an invalid result")
    data = json.loads(lines[0])
    if mode == "seed":
        if data.get("seed") != {"status": 200, "id": SEED_ID, "title": SEED_TITLE}:
            raise RuntimeError("public service seed did not return the expected Session")
        if not data.get("authorization") or not isinstance(data.get("serverPid"), int):
            raise RuntimeError("public service seed omitted private connection details")
    if mode == "stop" and (data.get("stopped") is not True or data.get("registrationRemoved") is not True):
        raise RuntimeError("public service did not remove its owned registration")
    return data


def copy_build(binding: dict, launch_root: Path, repo: Path) -> list[dict]:
    build = binding["appBuild"]
    source_root = Path(build["root"])
    if not source_root.is_absolute():
        source_root = repo / source_root
    destination = launch_root / "out"
    destination.mkdir()
    copied = []
    files = build.get("files", [])
    if not files:
        raise RuntimeError("desktop build receipt has no files")
    for item in files:
        source = Path(item["path"])
        if not source.is_absolute():
            source = source_root / source
        rel = Path(item.get("relative", source.relative_to(source_root)))
        if rel.is_absolute() or ".." in rel.parts:
            raise RuntimeError("desktop build path escaped its owned output")
        observed = identity(source)
        if observed != {"bytes": item["bytes"], "sha256": item["sha256"]}:
            raise RuntimeError("desktop build output identity changed")
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if identity(target) != observed:
            raise RuntimeError("owned desktop build copy changed")
        copied.append({"path": str(rel), **observed})
    for required in ("main/index.js", "preload/index.cjs", "renderer/index.html"):
        if not (destination / required).is_file():
            raise RuntimeError("desktop build omitted a required entry")
    return copied


def start_xvfb(binary: Path, xauth: Path, owned_root: Path):
    display_number = next((number for number in range(140, 240)
                           if not Path(f"/tmp/.X11-unix/X{number}").exists()), None)
    if display_number is None:
        raise RuntimeError("no isolated X display number is available")
    display = f":{display_number}"
    socket_path = Path(f"/tmp/.X11-unix/X{display_number}")
    authority = owned_root / "Xauthority"
    cookie = os.urandom(16).hex()
    record = f"add {display} MIT-MAGIC-COOKIE-1 {cookie}\n"
    added = subprocess.run([str(xauth), "-f", str(authority), "-q"], input=record,
                           text=True, capture_output=True, timeout=3)
    if added.returncode != 0 or not authority.is_file() or authority.stat().st_size == 0:
        raise RuntimeError("owned Xauthority could not be created")
    argv = [str(binary), display, "-auth", str(authority), "-nolisten", "tcp",
            "-screen", "0", "1280x800x24", "-noreset"]
    stderr_path = owned_root / "xvfb.stderr"
    stderr_stream = stderr_path.open("wb")
    process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=stderr_stream, start_new_session=True)
    stderr_stream.close()
    try:
        deadline = time.monotonic() + XSERVER_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if socket_path.exists() and process.poll() is None:
                return process, display, authority, socket_path
            if process.poll() is not None:
                break
            time.sleep(0.05)
        diagnostic = stderr_path.read_bytes()[:32_768].decode("utf-8", "replace").lower()
        category = "startup"
        if "xkb" in diagnostic or "keyboard" in diagnostic or "keymap" in diagnostic:
            category = "xkb"
        elif "authorization" in diagnostic or "xauthority" in diagnostic or "auth file" in diagnostic:
            category = "authorization"
        elif "already active" in diagnostic or "lock" in diagnostic or "address already in use" in diagnostic:
            category = "display-lock"
        elif "font" in diagnostic:
            category = "font"
        raise XvfbStartError(category, process.poll())
    except BaseException:
        safe_process_stop(process, 1)
        raise


def shell_wrapper(path: Path):
    path.write_text("#!/bin/sh\nexec /bin/sh -c \"$3\"\n")
    path.chmod(0o700)


def run(binding_path: Path, binary_arg: Path, owned_root: Path, runner_path: Path) -> int:
    repo = binding_path.resolve().parents[3]
    binding = json.loads(binding_path.read_text())
    started = time.monotonic()
    enable_child_subreaper()
    if binding.get("runtimeProfile") != "desktop-original-electron":
        raise RuntimeError("unexpected desktop runtime profile")

    binary = verify(repo, binding["binary"], "Electron")
    node = verify(repo, binding["nodeBinary"], "Node")
    bun = verify(repo, binding["bunBinary"], "Bun")
    electron_vite = verify(repo, binding["electronVite"], "electron-vite")
    adapter = verify(repo, binding["testerAdapter"], "Desktop tester adapter")
    helper = verify(repo, binding["serviceHelper"], "Desktop service helper")
    client_service = verify(repo, binding["clientServiceEntry"], "public Service API")
    xvfb_binary = verify(repo, binding["xvfb"], "Xvfb")
    xauth = verify(repo, binding["xauth"], "Xauthority utility")
    pinned_sources = [verify(repo, item, "Desktop source") for item in binding["pinnedSources"]]
    desktop_root = reference_path(repo, binding["desktopRoot"]).resolve()
    desktop_package = verify(repo, binding["desktopPackage"], "Desktop package manifest")
    desktop_resources = reference_path(repo, binding["desktopResources"]).resolve()
    desktop_icon = verify(repo, binding["desktopIcon"], "Desktop icon")
    playwright = verify(repo, binding["playwrightEntry"], "Playwright")
    desktop_manifest = json.loads(desktop_package.read_text())
    if desktop_manifest.get("version") != APP_VERSION or desktop_manifest.get("type") != "module":
        raise RuntimeError("Desktop package version did not match")
    if binary.name != "electron" or not os.access(binary, os.X_OK):
        raise RuntimeError("provisioned Electron executable is invalid")
    if not desktop_resources.is_dir():
        raise RuntimeError("pinned Desktop resources directory is unavailable")
    if not (repo / "rust/target/v2-baseline/packages/cli/src/index.ts").is_file():
        raise RuntimeError("pinned CLI development entry is unavailable")

    desktop_home = owned_root / "home"
    desktop_data = owned_root / "data"
    desktop_state = owned_root / "state"
    desktop_cache = owned_root / "cache"
    desktop_config = owned_root / "config"
    desktop_runtime = owned_root / "runtime"
    desktop_tmp = owned_root / "tmp"
    launch_root = owned_root / "desktop-app"
    desktop_user_root = owned_root / "desktop-root"
    workspace = owned_root / "workspace"
    for directory in (desktop_home, desktop_data, desktop_state, desktop_cache, desktop_config,
                      desktop_runtime, desktop_tmp, launch_root, desktop_user_root, workspace):
        directory.mkdir(exist_ok=True)

    xserver = None
    app_proc = None
    app_result = None
    service_result = None
    xserver_result = None
    listener_closed = None
    stage = "desktop fixture assembly"
    failure = None
    failure_code = None
    failure_exit_code = None
    service_file = desktop_user_root / "desktop" / "opencode" / "service-local.json"
    service_pid = None
    failed_stage = None
    api_url = None
    process_env = {
        "PATH": f"{bun.parent}:{node.parent}:/usr/local/bin:/usr/bin:/bin",
        "HOME": str(desktop_home),
        "OPENCODE_TEST_HOME": str(desktop_home),
        "TMPDIR": str(desktop_tmp),
        "XDG_DATA_HOME": str(desktop_data),
        "XDG_STATE_HOME": str(desktop_state),
        "XDG_CONFIG_HOME": str(desktop_config),
        "XDG_CACHE_HOME": str(desktop_cache),
        "XDG_RUNTIME_DIR": str(desktop_runtime),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "SHELL": str(owned_root / "clean-shell"),
        "OPENCODE_VERSION": APP_VERSION,
        "OPENCODE_CHANNEL": "local",
        "OPENCODE_DESKTOP_CHANNEL": "local",
        "OPENCODE_DESKTOP_CLI_DEV": str(repo / "rust/target/v2-baseline/packages/cli"),
        "OPENCODE_DESKTOP_ISOLATED_SERVER": "1",
        "OPENCODE_DESKTOP_SERVER_CHANNEL": "local",
        "OPENCODE_DESKTOP_DISABLE_PROTOCOL_REGISTRATION": "1",
        "OPENCODE_DESKTOP_TEST_ROOT": str(desktop_user_root),
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "OPENCODE_CONFIG_CONTENT": "{}",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "PYTHONDONTWRITEBYTECODE": "1",
        "DESKTOP_QUALIFICATION_BUN": str(bun),
        "DESKTOP_QUALIFICATION_CLIENT_SERVICE": str(client_service),
        "DESKTOP_QUALIFICATION_REPO": str(repo),
    }
    shell_wrapper(owned_root / "clean-shell")
    desktop_app_pid = None
    adapter_summary = None
    processes = {}
    screen_info = {}
    cleanup = {}
    try:
        stage = "desktop app assembly"
        shutil.copyfile(desktop_package, launch_root / "package.json")
        copied_build = copy_build(binding, launch_root, repo)
        resources_copy = launch_root / "resources"
        shutil.copytree(desktop_resources, resources_copy)
        icon_dir = resources_copy / "icons"
        icon_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(desktop_icon, icon_dir / "icon.png")
        desktop_node_modules = reference_path(repo, binding["desktopNodeModules"]).resolve()
        (launch_root / "node_modules").symlink_to(desktop_node_modules, target_is_directory=True)

        stage = "isolated desktop display startup"
        xserver, display, authority, socket_path = start_xvfb(xvfb_binary, xauth, owned_root)
        process_env.update({"DISPLAY": display, "XAUTHORITY": str(authority)})
        screen_info = {"display": display, "xvfbPid": xserver.pid,
                       "xauthoritySHA256": identity(authority)["sha256"], "socketPath": f"X{display[1:]}"}

        stage = "Electron desktop and owned service flow"
        app_started = time.monotonic()
        app_timed_out = False
        progress_stages: list[str] = []
        app_proc = subprocess.Popen(
            [str(node), str(adapter),
             "--electron", str(binary),
             "--playwright", str(playwright),
             "--launch-root", str(launch_root),
             "--opencode-root", str(desktop_user_root),
             "--service-helper", str(helper),
             "--node", str(node),
             "--workspace", str(workspace),
             "--screenshot", str(owned_root / "screenshot.png")],
            cwd=repo / "rust/e2e",
            env=process_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        try:
            stdout, stderr = app_proc.communicate(timeout=90 + FLOW_TIMEOUT_SECONDS + APP_TIMEOUT_SECONDS + 5)
        except subprocess.TimeoutExpired:
            app_timed_out = True
            os.killpg(app_proc.pid, signal.SIGTERM)
            try:
                stdout, stderr = app_proc.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(app_proc.pid, signal.SIGKILL)
                stdout, stderr = app_proc.communicate(timeout=2)
        progress_stages = adapter_progress(stderr)
        failed_stage = adapter_failure(stdout) or (progress_stages[-1] if progress_stages else None)
        app_result = {"pid": app_proc.pid, "exitCode": app_proc.returncode,
                      "reaped": app_proc.poll() is not None,
                      "elapsedSeconds": time.monotonic() - app_started,
                      "timedOut": app_timed_out,
                      "stdoutSHA256": hashlib.sha256(stdout).hexdigest(),
                      "stderrSHA256": hashlib.sha256(stderr).hexdigest()}
        if app_timed_out:
            raise TimeoutError("Desktop consumer exceeded its lifecycle bound")
        if app_proc.returncode != 0:
            raise RuntimeError("Desktop public consumer adapter failed")
        lines = [line for line in stdout.decode("utf-8", "replace").splitlines() if line.strip()]
        if len(lines) != 1:
            raise RuntimeError("Desktop public consumer returned invalid result count")
        adapter_summary = json.loads(lines[0])
        if adapter_summary.get("caseID") != "DL-SESSION-READ":
            raise RuntimeError("Desktop public consumer case did not match")
        desktop_result = adapter_summary.get("desktop", {})
        if desktop_result.get("exitCode") != 0 or not isinstance(desktop_result.get("pid"), int):
            raise RuntimeError("Electron Desktop did not exit naturally")
        if not process_absent(desktop_result["pid"]):
            raise RuntimeError("Electron Desktop process remained after application quit")
        if not (adapter_summary.get("consumer", {}).get("titleVisible") is True):
            raise RuntimeError("Desktop renderer did not display the seeded Session")
        screenshot_path = owned_root / "screenshot.png"
        if not screenshot_path.is_file():
            raise RuntimeError("Desktop screenshot was not saved")
        screenshot_bytes = screenshot_path.read_bytes()
        if len(screenshot_bytes) > 220_000:
            raise RuntimeError("Desktop screenshot exceeded the evidence limit")
        screenshot = {"path": "screenshot.png", "bytes": len(screenshot_bytes),
                      "sha256": hashlib.sha256(screenshot_bytes).hexdigest(),
                      "base64": base64.b64encode(screenshot_bytes).decode("ascii")}

        stage = "owned desktop service stop"
        service_result = run_helper(node, helper, process_env, desktop_user_root, workspace, "stop")
        service_pid = service_result.get("serverPid")
        if not service_result.get("stopped") or not service_result.get("registrationRemoved"):
            raise RuntimeError("owned Desktop service stop was incomplete")
        seed = adapter_summary.get("seed", {})
        consumer = adapter_summary.get("consumer", {})
        service_url = service_result.get("baseUrl")
        parsed_url = urlsplit(service_url or "")
        if parsed_url.scheme != "http" or parsed_url.hostname != "127.0.0.1" or not parsed_url.port:
            raise RuntimeError("owned service URL is not loopback")
        api_url = (parsed_url.hostname, parsed_url.port)
        if seed != {"status": 200, "id": SEED_ID, "title": SEED_TITLE}:
            raise RuntimeError("Desktop service seed was not observed")
        observed_request = consumer.get("request", {})
        if (observed_request.get("status") != 200 or observed_request.get("authorizationPresent") is not True
                or observed_request.get("id") != SEED_ID or observed_request.get("title") != SEED_TITLE):
            raise RuntimeError("Desktop Session read did not match the public seed")

    except BaseException as error:
        failure = f"{stage}: {type(error).__name__}"
        if isinstance(error, XvfbStartError):
            failure_code = error.category
            failure_exit_code = error.exit_code
    finally:
        if service_result is None and service_file.exists():
            try:
                service_result = run_helper(node, helper, process_env, desktop_user_root, workspace, "stop")
                service_pid = service_result.get("serverPid")
            except BaseException:
                service_result = {"stopped": False}
        if service_result is not None and service_pid is None:
            service_pid = service_result.get("serverPid")
        if service_pid and not process_absent(service_pid):
            deadline = time.monotonic() + SERVICE_TIMEOUT_SECONDS
            while time.monotonic() < deadline and not process_absent(service_pid):
                time.sleep(0.05)
        if api_url:
            listener_closed = listener_refused(*api_url)
        if xserver is not None:
            xserver_result = safe_process_stop(xserver, XSERVER_TIMEOUT_SECONDS)
            socket_path = Path(f"/tmp/.X11-unix/{screen_info.get('socketPath','')}")
            try:
                socket_closed = wait_for(lambda: not socket_path.exists(), 3,
                                         "isolated display socket remained after Xvfb exit")
            except TimeoutError:
                socket_closed = False
            cleanup["displaySocketClosed"] = bool(socket_closed)
        else:
            cleanup["displaySocketClosed"] = True

    if service_file.exists():
        failure = failure or "owned service registration remains after shutdown"
    service_reaped = reap_known_child(service_pid, SERVICE_TIMEOUT_SECONDS)
    service_gone = process_absent(service_pid)
    if service_pid and not service_gone:
        failure = failure or "owned backend process remains after public stop"
    if service_pid and not service_reaped:
        failure = failure or "owned backend process was not reaped after public stop"
    if api_url and listener_closed is not True:
        failure = failure or "owned backend listener remained after public stop"
    if xserver_result is not None and (xserver_result.get("exitCode") != 0 or not xserver_result.get("reaped")):
        failure = failure or "isolated X server did not exit naturally"
    if cleanup.get("displaySocketClosed") is not True:
        failure = failure or "isolated X display socket remained"

    if adapter_summary is not None:
        desktop_result = adapter_summary.get("desktop", {})
        adapter_summary = {
            "caseID": "DL-SESSION-READ",
            "versions": adapter_summary.get("versions", {}),
            "desktop": {"version": desktop_result.get("version"), "pid": desktop_result.get("pid"),
                        "exitCode": desktop_result.get("exitCode"),
                        "reaped": process_absent(desktop_result.get("pid"))},
            "seed": {k: adapter_summary.get("seed", {}).get(k) for k in ("status", "id", "title")},
            "consumer": {
                "request": adapter_summary.get("consumer", {}).get("request"),
                "titleVisible": adapter_summary.get("consumer", {}).get("titleVisible"),
            },
        }

    result = {
        "schemaVersion": 1,
        "task": binding.get("task"),
        "caseID": "DL-SESSION-READ",
        "status": "failed" if failure else "passed",
        "runtime": {"profile": binding["runtimeProfile"], "appVersion": APP_VERSION,
                    "electronVersion": ELECTRON_VERSION, "nodeVersion": binding.get("nodeVersion"),
                    "playwrightVersion": binding.get("playwrightVersion"),
                    "electronViteVersion": binding.get("electronViteVersion"),
                    "buildFilesCopied": len(copied_build) if 'copied_build' in locals() else 0},
        "display": {"xvfb": {"pid": xserver_result.get("pid"), "exitCode": xserver_result.get("exitCode"),
                              "reaped": xserver_result.get("reaped")} if xserver_result else None,
                    "isolated": True, "socketClosed": cleanup.get("displaySocketClosed")},
        "appAdapterProcess": app_result,
        "adapterProgress": progress_stages,
        "observed": adapter_summary,
        "screenshot": screenshot if 'screenshot' in locals() else None,
        "backend": {"serverPid": service_pid, "publicStop": service_result,
                    "registrationRemoved": not service_file.exists(),
                    "processAbsent": service_gone, "processReaped": service_reaped,
                    "listenerRefused": listener_closed},
        "cleanup": {"ownedRoot": "removed by isolated launcher", "serviceFile": str(service_file),
                    "elapsedSeconds": time.monotonic() - started},
        "inputIdentities": {str(path): identity(path) for path in pinned_sources},
    }
    if failure:
        result["failure"] = re.sub(r"(?:https?://|opencode:)[^\s]+", "[redacted]", failure)
    if failure_code:
        result["failureCode"] = failure_code
        result["xvfbExitCode"] = failure_exit_code
        stderr_path = owned_root / "xvfb.stderr"
        if stderr_path.is_file():
            result["xvfbStderrSHA256"] = identity(stderr_path)["sha256"]
    if failed_stage:
        result["failedStage"] = failed_stage
    (owned_root / "result.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
    return 0 if not failure else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    parser.add_argument("--server-entrypoint", type=Path)
    arguments = parser.parse_args()
    try:
        if arguments.server_entrypoint is not None:
            raise RuntimeError("Desktop profile does not accept a server entrypoint")
        return run(arguments.binding.resolve(strict=True), arguments.binary.resolve(strict=True),
                   arguments.owned_root.resolve(strict=True), Path(__file__).resolve())
    except Exception as error:
        root = arguments.owned_root.resolve()
        result = {"schemaVersion": 1, "task": None, "caseID": "DL-SESSION-READ",
                  "status": "failed", "failure": f"harness startup: {type(error).__name__}"}
        (root / "result.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
