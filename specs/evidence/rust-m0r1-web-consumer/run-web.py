"""Run one production web session-read scenario inside the frozen loopback launcher."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from urllib.request import Request, urlopen
from urllib.parse import urlparse


SESSION_ID = "ses_web_consumer"
SESSION_TITLE = "WEB_CONSUMER_SEEDED"
APP_VERSION = "2.0.16"
PASSWORD_ENV = "OPENCODE_PASSWORD"
WEB_READY = re.compile(r"^WEB_VITE_READY (\{.*\})$")


def identity(path: Path) -> dict[str, int | str]:
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify_reference(repo: Path, value: dict, key: str) -> Path:
    path = Path(value["path"])
    if not path.is_absolute():
        path = repo / path
    observed = identity(path)
    if observed != {"bytes": value["bytes"], "sha256": value["sha256"]}:
        raise RuntimeError(f"Bound input changed: {key}")
    return path


def read_line(lines: queue.Queue, process: subprocess.Popen, limit: float, name: str) -> str:
    try:
        item = lines.get(timeout=limit)
    except queue.Empty as error:
        raise TimeoutError(f"{name} did not become ready") from error
    if item is None:
        raise RuntimeError(f"{name} exited before readiness with status {process.poll()}")
    if item.startswith("WEB_VITE_ERROR "):
        raise RuntimeError(f"{name} failed to start")
    return item


def pipe_lines(stream, output: queue.Queue | None = None, digest=None) -> None:
    for line in iter(stream.readline, ""):
        if digest is not None:
            digest.update(line.encode("utf-8", "replace"))
        if output is not None:
            try:
                output.put_nowait(line.rstrip("\r\n"))
            except queue.Full:
                pass
    stream.close()
    if output is not None:
        try:
            output.put_nowait(None)
        except queue.Full:
            pass


def start_service(argv: list[str], cwd: Path, env: dict, ready_timeout: int, name: str):
    process = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        start_new_session=True,
    )
    lines: queue.Queue = queue.Queue(maxsize=64)
    stdout_hash = hashlib.sha256()
    stdout_thread = threading.Thread(target=pipe_lines, args=(process.stdout, lines, stdout_hash), daemon=True)
    stderr_hash = hashlib.sha256()
    stderr_thread = threading.Thread(target=pipe_lines, args=(process.stderr, None, stderr_hash), daemon=True)
    stdout_thread.start()
    stderr_thread.start()

    try:
        deadline = time.monotonic() + ready_timeout
        while time.monotonic() < deadline:
            line = read_line(lines, process, max(0.05, deadline - time.monotonic()), name)
            if name == "Vite":
                match = WEB_READY.fullmatch(line)
                if match:
                    return process, json.loads(match.group(1)), stdout_thread, stderr_thread, stdout_hash, stderr_hash
                continue
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if isinstance(data, dict) and data.get("url") and data.get("profile") == "server-process-bun-persist":
                return process, data, stdout_thread, stderr_thread, stdout_hash, stderr_hash
        raise TimeoutError(f"{name} startup exceeded its bound")
    except Exception:
        if process.stdin and not process.stdin.closed:
            process.stdin.close()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
        raise


def request_json(url: str, method: str, password: str, body: dict | None = None) -> tuple[int, dict]:
    raw = json.dumps(body).encode() if body is not None else None
    headers = {"authorization": "Basic " + base64.b64encode(f"opencode:{password}".encode()).decode()}
    if raw is not None:
        headers["content-type"] = "application/json"
    request = Request(url, data=raw, headers=headers, method=method)
    with urlopen(request, timeout=20) as response:
        data = json.loads(response.read())
        return response.status, data


def listener_refused(port: int) -> bool:
    with socket.socket() as connection:
        connection.settimeout(0.25)
        return connection.connect_ex(("127.0.0.1", port)) != 0


def stop_server(process: subprocess.Popen, scope_path: Path, timeout: int, expected_pid: int) -> dict:
    before = time.monotonic()
    if process.stdin and not process.stdin.closed:
        process.stdin.close()
    try:
        exit_code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            exit_code = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            exit_code = process.wait(timeout=2)
    elapsed = time.monotonic() - before

    markers = []
    if scope_path.is_file():
        for line in scope_path.read_text().splitlines():
            try:
                markers.append(json.loads(line))
            except ValueError:
                pass
    if len(markers) != 2:
        raise RuntimeError("Native server disposal markers are missing")
    if [marker.get("event") for marker in markers] != ["before-app-disposal", "after-app-disposal"]:
        raise RuntimeError("Native server disposal marker order is invalid")
    if any(marker.get("pid") != expected_pid for marker in markers):
        raise RuntimeError("Native server disposal markers identify another process")
    first = datetime.fromisoformat(markers[0]["at"].replace("Z", "+00:00"))
    second = datetime.fromisoformat(markers[1]["at"].replace("Z", "+00:00"))
    disposal_seconds = (second - first).total_seconds()
    if exit_code != 0 or elapsed > timeout or not 0 <= disposal_seconds <= 10:
        raise RuntimeError("Native server did not close naturally within its bound")
    return {"pid": expected_pid, "exitCode": exit_code, "reaped": process.poll() is not None,
            "disposeSeconds": disposal_seconds, "processWaitSeconds": elapsed}


def stop_vite(process: subprocess.Popen, timeout: int) -> dict:
    before = time.monotonic()
    if process.stdin and not process.stdin.closed:
        process.stdin.close()
    try:
        exit_code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            exit_code = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            exit_code = process.wait(timeout=2)
    return {"pid": process.pid, "exitCode": exit_code, "reaped": process.poll() is not None,
            "processWaitSeconds": time.monotonic() - before}


def wait_refused(port: int, timeout: float = 3) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if listener_refused(port):
            return True
        time.sleep(0.05)
    return listener_refused(port)


def stop_child(process: subprocess.Popen, timeout: int) -> dict:
    before = time.monotonic()
    try:
        exit_code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            exit_code = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            exit_code = process.wait(timeout=2)
    return {"pid": process.pid, "exitCode": exit_code, "reaped": process.poll() is not None,
            "processWaitSeconds": time.monotonic() - before}


def sanitize_failure(stage: str, error: Exception | str, password: str | None = None) -> str:
    message = str(error)
    if password:
        message = message.replace(password, "[credential]")
        encoded = base64.b64encode(f"opencode:{password}".encode()).decode()
        message = message.replace(encoded, "[credential]")
    message = re.sub(r"https?://\S+", "[url]", message)
    message = re.sub(r"auth_token=[^&\s]+", "auth_token=[redacted]", message)
    message = re.sub(r"opencode:[^\s]+", "[credential]", message)
    message = re.sub(r"[\r\n\t]+", " ", message)[:180]
    return f"{stage}: {message or type(error).__name__}"


def run(binding_path: Path, binary_arg: Path, owned_root: Path, server_entrypoint: Path) -> int:
    repo = binding_path.resolve().parents[3]
    binding = json.loads(binding_path.read_text())
    result_path = owned_root / "result.json"
    app_root = Path(binding["appRoot"]["path"])
    if not app_root.is_absolute():
        app_root = repo / app_root
    app_root = app_root.resolve()
    node = verify_reference(repo, binding["nodeBinary"], "Node")
    vite_entry = verify_reference(repo, binding["viteEntry"], "Vite entry")
    browser_adapter = verify_reference(repo, binding["browserAdapter"], "browser adapter")
    chromium = verify_reference(repo, binding["chromium"], "Chromium wrapper")
    playwright = verify_reference(repo, binding["playwrightEntry"], "Playwright")
    verify_reference(repo, binding["webServer"], "Vite controller")
    verify_reference(repo, binding["entrypoint"], "native entrypoint")
    input_identities = {}
    for reference in binding.get("pinnedSources", []):
        path = verify_reference(repo, reference, reference["path"])
        input_identities[reference["path"]] = identity(path)
    if Path(binary_arg).resolve() != Path("/home/btnt51/.bun/bin/bun"):
        raise RuntimeError("Unexpected Bun executable")
    if app_root != (repo / "rust/target/v2-baseline/packages/app").resolve():
        raise RuntimeError("Unexpected pinned app directory")
    if binding["applicationVersion"] != APP_VERSION:
        raise RuntimeError("Unexpected app version")
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or later is required")
    node_version = subprocess.run([str(node), "--version"], capture_output=True, text=True, check=True, timeout=5)
    if node_version.stdout.strip() != binding["nodeVersion"] or node_version.stderr:
        raise RuntimeError("Bound Node version did not match")

    password = os.environ.get(PASSWORD_ENV)
    if not password or password != "owned-native-sse-2026":
        raise RuntimeError("Expected synthetic launcher credential is unavailable")
    workspace = owned_root / "workspace"
    workspace.mkdir(exist_ok=True)
    config_dir = owned_root / "config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "opencode.json").write_text(json.dumps({
        "model": "fixture/fixture-model",
        "compaction": {"auto": False},
        "providers": {"fixture": {
            "package": "@opencode/ai/providers/openai",
            "settings": {"apiKey": "fixture", "baseURL": "http://127.0.0.1:9/v1", "transport": "http"},
            "models": {"fixture-model": {
                "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
                "limit": {"context": 200000, "output": 32000},
            }},
        }},
    }, separators=(",", ":")) + "\n")

    runtime_env = dict(os.environ)
    runtime_env.update({"VITE_OPENCODE_SERVER_HOST": "127.0.0.1", "NO_COLOR": "1"})
    for name in ("VITE_OPENCODE_TEST_FIXTURES", "VITE_OPENCODE_SERVER_MODE",
                 "SENTRY_AUTH_TOKEN", "SENTRY_ORG", "SENTRY_PROJECT", "VITE_SENTRY_DSN"):
        runtime_env.pop(name, None)

    native = None
    vite = None
    runtime_procs = {}
    observations = {}
    ports = {}
    readiness = {"native": False, "sessionSeeded": False, "vite": False, "browser": False}
    browser_process = None
    browser_diagnostic = None
    failed = None
    stage = "native server startup"
    started = time.monotonic()
    try:
        native, server_info, native_out, native_err, native_stdout_hash, native_stderr_hash = start_service(
            [str(binary_arg), "run", str(server_entrypoint)],
            repo / "rust/e2e",
            runtime_env,
            binding["readyCapSeconds"],
            "native server",
        )
        api_origin = server_info["url"].rstrip("/")
        server_pid = int(server_info["pid"])
        readiness["native"] = True
        native_port = urlparse(api_origin).port
        if not native_port or server_info["version"] != APP_VERSION:
            raise RuntimeError("Unexpected native server address or version")
        ports["api"] = native_port

        stage = "native Session setup"
        setup_status, setup = request_json(
            api_origin + "/api/session", "POST", password,
            {"id": SESSION_ID, "title": SESSION_TITLE, "location": {"directory": str(workspace)}},
        )
        info = setup.get("data")
        if setup_status != 200 or not isinstance(info, dict) or info.get("id") != SESSION_ID or info.get("title") != SESSION_TITLE:
            raise RuntimeError("Native session setup did not return the expected public Session")
        readiness["sessionSeeded"] = True

        runtime_env["VITE_OPENCODE_SERVER_PORT"] = str(native_port)
        runtime_env.pop(PASSWORD_ENV, None)
        runtime_env.pop("OPENCODE_CONFIG_CONTENT", None)
        web_port = 3000
        ports["app"] = web_port
        stage = "pinned Vite startup"
        vite, vite_info, vite_out, vite_err, vite_stdout_hash, vite_stderr_hash = start_service(
            [str(node), str(verify_reference(repo, binding["webServer"], "Vite controller")),
             "--app-root", str(app_root), "--vite-entry", str(vite_entry),
             "--cache-dir", str(owned_root / "vite-cache"), "--host", "127.0.0.1",
             "--port", str(web_port)],
            app_root,
            runtime_env,
            binding["viteReadyCapSeconds"],
            "Vite",
        )
        if vite_info.get("version") != binding["viteVersion"]:
            raise RuntimeError("Bound Vite version did not match")
        readiness["vite"] = True
        ports["app"] = int(vite_info["port"])
        app_origin = f"http://127.0.0.1:{ports['app']}"
        observations["setup"] = {"method": "POST", "path": "/api/session", "status": setup_status,
                                "id": SESSION_ID, "title": SESSION_TITLE}
        browser_env = dict(runtime_env, OPENCODE_PASSWORD=password)
        stage = "real browser Session read"
        browser = subprocess.Popen(
            [str(node), str(browser_adapter), "--app-origin", app_origin, "--api-origin", api_origin,
             "--chromium", str(chromium), "--playwright", str(playwright),
             "--screenshot", str(owned_root / "screenshot.png")],
            cwd=repo / "rust/e2e",
            env=browser_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        browser_process = {"pid": browser.pid}
        try:
            browser_stdout, browser_stderr = browser.communicate(timeout=binding["browserCapSeconds"] + 5)
        except subprocess.TimeoutExpired as error:
            os.killpg(browser.pid, signal.SIGTERM)
            try:
                browser.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(browser.pid, signal.SIGKILL)
            browser_stdout, browser_stderr = browser.communicate(timeout=2)
            browser_process.update({"exitCode": browser.returncode, "reaped": browser.poll() is not None,
                                    "stderrSHA256": hashlib.sha256(browser_stderr.encode()).hexdigest()})
            browser_diagnostic = sanitize_failure("browser flow", browser_stderr.splitlines()[0]
                                                   if browser_stderr.splitlines() else "timed out",
                                                   password)
            raise TimeoutError("Browser flow exceeded its bound") from error
        browser_process.update({"exitCode": browser.returncode, "reaped": browser.poll() is not None,
                                "stderrSHA256": hashlib.sha256(browser_stderr.encode()).hexdigest()})
        if browser.returncode != 0:
            browser_diagnostic = sanitize_failure("browser adapter", browser_stderr.splitlines()[0]
                                                   if browser_stderr.splitlines() else "exited unsuccessfully",
                                                   password)
            raise RuntimeError("Production web browser flow failed")
        lines = [line for line in browser_stdout.splitlines() if line.strip()]
        if len(lines) != 1:
            raise RuntimeError("Browser adapter returned an unexpected result count")
        browser_result = json.loads(lines[0])
        expected_browser_version = binding["chromium"].get("version")
        if expected_browser_version and browser_result.get("browserVersion") != expected_browser_version:
            raise RuntimeError("Bound Chromium version did not match")
        readiness["browser"] = True
        screenshot = owned_root / "screenshot.png"
        screenshot_raw = screenshot.read_bytes()
        if len(screenshot_raw) > 220_000:
            raise RuntimeError("Browser screenshot exceeded the sanitized evidence size")
        observations["browser"] = browser_result
        observations["screenshot"] = {"path": "screenshot.png", "sha256": hashlib.sha256(screenshot_raw).hexdigest(),
                                      "bytes": len(screenshot_raw),
                                      "base64": base64.b64encode(screenshot_raw).decode("ascii")}
        observations["processStart"] = {
            "native": {"pid": server_pid, "profile": server_info["profile"], "version": server_info["version"]},
            "vite": {"pid": int(vite_info["pid"]), "version": binding["viteVersion"],
                     "origin": app_origin},
            "browser": {"version": browser_result.get("browserVersion")},
        }
    except Exception as error:
        failed = sanitize_failure(stage, error, password)
    finally:
        if vite is not None:
            try:
                runtime_procs["vite"] = stop_vite(vite, binding["disposalCapSeconds"])
                vite_out.join(timeout=1)
                vite_err.join(timeout=1)
                runtime_procs["vite"]["stdoutSHA256"] = vite_stdout_hash.hexdigest()
                runtime_procs["vite"]["stderrSHA256"] = vite_stderr_hash.hexdigest()
            except Exception:
                runtime_procs["vite"] = {"pid": vite.pid, "reaped": vite.poll() is not None, "exitCode": vite.poll()}
                failed = failed or "Vite did not close cleanly"
        if native is not None:
            try:
                runtime_procs["native"] = stop_server(
                    native, owned_root / "host-scope.jsonl", binding["disposalCapSeconds"], server_pid,
                )
                native_out.join(timeout=1)
                native_err.join(timeout=1)
                runtime_procs["native"]["stdoutSHA256"] = native_stdout_hash.hexdigest()
                runtime_procs["native"]["stderrSHA256"] = native_stderr_hash.hexdigest()
            except Exception:
                runtime_procs["native"] = {"pid": native.pid, "reaped": native.poll() is not None, "exitCode": native.poll()}
                failed = failed or "Native server did not close cleanly"

    listeners = {name: wait_refused(port) for name, port in ports.items()}
    if any(not value for value in listeners.values()):
        failed = failed or "A scoped loopback listener remained after shutdown"
    try:
        scope = [json.loads(line) for line in (owned_root / "host-scope.jsonl").read_text().splitlines()]
    except Exception:
        scope = []
        failed = failed or "Native process disposal markers are unavailable"
    if runtime_procs.get("native", {}).get("exitCode") != 0:
        failed = failed or "Native server did not exit naturally"
    if runtime_procs.get("vite", {}).get("exitCode") != 0:
        failed = failed or "Vite did not exit naturally"

    result = {
        "schemaVersion": 1,
        "task": binding["task"],
        "caseID": "WC-SESSION-READ",
        "versions": {"application": APP_VERSION, "node": binding["nodeVersion"], "vite": binding["viteVersion"],
                     "playwright": binding["playwrightVersion"]},
        "setup": observations.get("setup"),
        "browser": observations.get("browser"),
        "screenshot": observations.get("screenshot"),
        "readiness": readiness,
        "browserProcess": browser_process,
        "browserDiagnostic": browser_diagnostic,
        "processes": runtime_procs,
        "cleanup": {"pid": runtime_procs.get("native", {}).get("pid"),
                    "nativeMarkers": scope, "listenersRefused": listeners,
                    "inputIdentities": input_identities, "elapsedSeconds": time.monotonic() - started},
        "status": "failed" if failed else "passed",
    }
    if failed:
        result["failure"] = failed
    raw_result = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(raw_result) > 450_000:
        result.pop("screenshot", None)
        result["failure"] = result.get("failure") or "Evidence receipt exceeded output size"
        result["status"] = "failed"
        raw_result = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    result_path.write_bytes(raw_result)
    return 0 if result["status"] == "passed" else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    parser.add_argument("--server-entrypoint", required=True, type=Path)
    arguments = parser.parse_args()
    try:
        return run(arguments.binding.resolve(strict=True), arguments.binary.resolve(strict=True),
                   arguments.owned_root.resolve(strict=True), arguments.server_entrypoint.resolve(strict=True))
    except Exception as error:
        root = arguments.owned_root.resolve()
        result = {"schemaVersion": 1, "task": None, "caseID": "WC-SESSION-READ",
                  "status": "failed", "failure": sanitize_failure("harness startup", error, os.environ.get(PASSWORD_ENV))}
        (root / "result.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
