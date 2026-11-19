#!/usr/bin/env python3
"""Public black-box PTY capability checker for a coordinator-bound CLI."""

import argparse
import base64
import errno
import hashlib
import ipaddress
import json
import os
import pathlib
import queue
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    owned = pathlib.Path(args.owned_root).resolve()
    report_path = owned / "result.json"
    report = {"task": "M0.36.r03", "tupleId": None, "capabilities": {"pty": {
        "scope": "owned workspace", "evidenceKind": "runtime", "result": "unresolved",
        "observations": [], "unresolved": "observation not completed"}},
        "observations": [], "evidenceRefs": [], "setup": {"status": "pending"},
        "failure": None, "cleanup": {"status": "pending"}}
    proc = None
    listener_url = None
    child_pid = None
    server_exit = None
    natural_exit = False
    listener_closed = False
    fallback = None
    binding = None
    operation_deadline = None

    def save():
        owned.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def fail(stage, message):
        report["failure"] = {"stage": stage, "status": "failed", "error": message[:500]}
        raise RuntimeError(stage)

    try:
        binding = json.loads(pathlib.Path(args.binding).read_text(encoding="utf-8"))
        report["tupleId"] = binding.get("tupleId")
        if binding.get("task") != "M0.36.r03" or binding.get("tupleId") not in {"B01", "N01", "B04"}:
            fail("binding", "PC04 run requires task M0.36.r03 and a bound B01, N01, or B04 profile")
        binary = pathlib.Path(args.binary).resolve()
        if binary != pathlib.Path(binding.get("binary", {}).get("path", "")).resolve():
            fail("binary_identity", "binary path does not match binding")
        sha = hashlib.sha256()
        with binary.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                sha.update(block)
        if binary.stat().st_size != binding["binary"].get("bytes") or sha.hexdigest() != binding["binary"].get("sha256"):
            fail("binary_identity", "binary digest or size does not match binding")
        owned.mkdir(parents=True, exist_ok=True)
        workspace = owned / "workspace"
        workspace.mkdir(exist_ok=True)
        report["binary"] = binding["binary"]
        report["bunVersion"] = binding.get("bunVersion")
        report["runtimes"] = binding.get("runtimes")
        report["evidenceRefs"] = binding.get("evidenceRefs", [])
        report["setup"] = {"status": "passed", "workspace": str(workspace)}

        lines = queue.Queue()
        proc = subprocess.Popen(
            [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=str(workspace), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        server_pid = proc.pid

        def collect_stdout():
            for line in proc.stdout:
                lines.put(line.rstrip("\r\n"))

        threading.Thread(target=collect_stdout, daemon=True).start()
        operation_deadline = time.monotonic() + min(float(binding.get("operationCapSeconds", 60)), 60)
        while time.monotonic() < operation_deadline:
            if proc.poll() is not None:
                fail("serve_readiness", "server exited before publishing readiness")
            try:
                line = lines.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                readiness = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue
            candidate = readiness.get("url") if isinstance(readiness, dict) else None
            if not isinstance(candidate, str):
                continue
            try:
                parsed = urllib.parse.urlsplit(candidate)
                address = ipaddress.ip_address(parsed.hostname or "")
                port = parsed.port
            except ValueError:
                continue
            if parsed.scheme == "http" and address.version == 4 and address.is_loopback and port and not parsed.username and not parsed.password and parsed.path in ("", "/") and not parsed.query and not parsed.fragment:
                listener_url = f"http://{address}:{port}"
                break
        if not listener_url:
            fail("serve_readiness", "no valid JSON localhost readiness URL was published")
        report["observations"].append({"id": "PC02.readiness", "status": "passed", "url": listener_url})

        password = os.environ.get("OPENCODE_PASSWORD")
        if not password:
            fail("authentication", "private launcher credential is unavailable")
        auth = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()

        def request(method, path, *, query=None, body=None, content_type=None, expected=None, expected_type=None):
            url = listener_url.rstrip("/") + path
            if query:
                url += "?" + urllib.parse.urlencode(query)
            headers = {"Authorization": auth}
            if content_type:
                headers["Content-Type"] = content_type
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            remaining = operation_deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError("overall operation deadline expired")
            timeout = min(float(binding.get("requestTimeoutSeconds", 2)), 2, remaining)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as response:
                    status, payload = response.status, response.read()
                    response_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            except urllib.error.HTTPError as error:
                status, payload = error.code, error.read()
                response_type = error.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            except Exception as error:
                raise RuntimeError("HTTP request failed: " + type(error).__name__) from None
            if expected is not None and status != expected:
                raise RuntimeError(f"{method} {path} returned HTTP {status}, expected {expected}")
            if expected_type is not None and response_type != expected_type:
                raise RuntimeError(f"{method} {path} returned unexpected response media type")
            return status, payload

        _, payload = request("GET", "/api/info", expected=200)
        info = json.loads(payload)
        if info.get("version") != "2.0.16":
            fail("api_info", "/api/info version did not equal 2.0.16")
        report["observations"].append({"id": "PC02.info", "status": "passed", "version": info["version"]})

        location = {"location[directory]": str(workspace)}
        pty_request = {"command": "/bin/sh", "args": ["-c", "[ -t 0 ] && [ -t 1 ] && printf PC_PTY > pc-pty.txt"], "cwd": str(workspace)}
        _, payload = request("POST", "/api/pty", query=location, body=json.dumps(pty_request).encode(), content_type="application/json", expected=200)
        pty_data = json.loads(payload).get("data", {})
        pty_id = pty_data.get("id")
        child_pid = pty_data.get("pid")
        if not pty_id:
            fail("pty_create", "PTY creation response omitted data.id")
        pty_status = None
        while time.monotonic() < operation_deadline:
            _, payload = request("GET", "/api/pty/" + urllib.parse.quote(str(pty_id), safe=""), query=location, expected=200)
            pty_status = json.loads(payload).get("data", {})
            child_pid = child_pid or pty_status.get("pid")
            if pty_status.get("status") == "exited":
                break
            time.sleep(min(0.1, max(0, operation_deadline - time.monotonic())))
        if not pty_status or pty_status.get("status") != "exited" or pty_status.get("exitCode") != 0:
            fail("pty_exit", "PTY did not reach exited with exitCode=0")
        _, payload = request("GET", "/api/fs/read/pc-pty.txt", query=location, expected=200)
        if payload != b"PC_PTY":
            fail("pty_marker", "scoped filesystem read did not return exact PC_PTY bytes")
        delete_status, _ = request("DELETE", "/api/pty/" + urllib.parse.quote(str(pty_id), safe=""), query=location, expected=204)
        child_gone = None
        if isinstance(child_pid, int):
            try:
                os.kill(child_pid, 0)
                child_gone = False
            except ProcessLookupError:
                child_gone = True
            except PermissionError:
                child_gone = False
        report["observations"].append({"id": "PC04.pty", "status": "passed" if child_gone is not False else "failed", "ptyId": str(pty_id), "childPid": child_pid, "ptyStatus": pty_status.get("status"), "exitCode": pty_status.get("exitCode"), "marker": payload.decode("ascii"), "deleteStatus": delete_status, "childAbsentAfterDelete": child_gone, "interactiveIO": "not_observed"})
        report["capabilities"]["pty"] = {"scope": "owned workspace", "evidenceKind": "runtime", "result": "passed" if child_gone is True else "unresolved" if child_gone is None else "failed", "observations": ["PC02.readiness", "PC02.info", "PC04.pty"]}
        if child_gone is None:
            report["capabilities"]["pty"]["unresolved"] = "PTY child PID was unavailable for independent absence check"
        if child_gone is False:
            fail("pty_cleanup", "PTY child remained present after deletion")
    except Exception as error:
        if report["failure"] is None:
            report["failure"] = {"stage": "runtime", "status": "failed", "error": str(error)[:500]}
    finally:
        try:
            if proc and proc.poll() is None:
                proc.stdin.close()
                try:
                    server_exit = proc.wait(timeout=min(float(binding.get("cleanupCapSeconds", 15)) if binding else 15, 15))
                    natural_exit = True
                except subprocess.TimeoutExpired:
                    fallback = "terminate"
                    proc.terminate()
                    try:
                        server_exit = proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        fallback = "kill"
                        proc.kill()
                        server_exit = proc.wait(timeout=2)
            elif proc:
                server_exit = proc.returncode
            listener_status = "not_checked"
            if listener_url and server_exit is not None:
                parsed_listener = urllib.parse.urlsplit(listener_url)
                try:
                    with socket.create_connection((parsed_listener.hostname, parsed_listener.port), timeout=1):
                        listener_status = "accepting_connections"
                except OSError as error:
                    if error.errno == errno.ECONNREFUSED:
                        listener_closed = True
                        listener_status = "connection_refused"
                    else:
                        listener_status = "check_error"
            report["cleanup"] = {"status": "passed" if server_exit == 0 and natural_exit and listener_closed else "failed", "serverPid": server_pid if proc else None, "reaped": server_exit is not None, "serverExit": server_exit, "naturalExit": natural_exit, "fallback": fallback, "listener": listener_status}
            if server_exit != 0 or not natural_exit or not listener_closed:
                report["failure"] = report["failure"] or {"stage": "cleanup", "status": "failed", "error": "server natural exit or independent listener closure check failed"}
        except Exception as error:
            report["cleanup"] = {"status": "failed", "error": type(error).__name__}
            report["failure"] = report["failure"] or {"stage": "cleanup", "status": "failed", "error": "cleanup operation failed"}
        save()
    return 1 if report["failure"] or report["cleanup"].get("status") != "passed" or report["capabilities"]["pty"]["result"] != "passed" else 0


if __name__ == "__main__":
    sys.exit(main())
