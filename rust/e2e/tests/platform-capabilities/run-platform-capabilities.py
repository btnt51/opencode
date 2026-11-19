#!/usr/bin/env python3
"""Public black-box platform capability checker for a coordinator-bound CLI."""

import argparse
import base64
import errno
import hashlib
import ipaddress
import json
import os
import pathlib
import queue
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import socket
import urllib.request


ALLOWED = {"B01", "N01", "B04"}
DIMENSIONS = ("filesystem", "process", "network", "pty", "ui")


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    owned = pathlib.Path(args.owned_root).resolve()
    report_path = owned / "result.json"
    report = {"task": "M0.36.r03", "tupleId": None, "capabilities": {},
              "observations": [], "evidenceRefs": [], "setup": {"status": "pending"},
              "failure": None, "cleanup": {"status": "pending"}}
    for dimension in DIMENSIONS:
        report["capabilities"][dimension] = {"scope": "unresolved", "evidenceKind": "runtime", "result": "unresolved", "observations": [], "unresolved": "observation not completed"}
    proc = None
    listener_url = None
    listener_closed = False
    server_exit = None
    natural_exit = False
    cleanup_fallback = None
    child_pid = None
    operation_deadline = None

    def save():
        owned.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def fail(stage, error):
        report["failure"] = {"stage": stage, "status": "failed", "error": str(error)[:500]}
        raise RuntimeError(stage)

    try:
        binding = json.loads(pathlib.Path(args.binding).read_text(encoding="utf-8"))
        profile = binding.get("tupleId")
        report["tupleId"] = profile
        if binding.get("task") != "M0.36.r03" or profile not in ALLOWED:
            fail("binding", "task or tupleId is outside the public contract")
        if pathlib.Path(args.binary).resolve() != pathlib.Path(binding.get("binary", {}).get("path", "")).resolve():
            fail("binary_identity", "binary path does not match binding")
        if os.path.getsize(args.binary) != binding["binary"].get("bytes") or digest(args.binary) != binding["binary"].get("sha256"):
            fail("binary_identity", "binary digest or size does not match binding")
        owned.mkdir(parents=True, exist_ok=True)
        workspace = owned / "workspace"
        workspace.mkdir(exist_ok=True)
        report["evidenceRefs"] = binding.get("evidenceRefs", [])
        report["binary"] = binding["binary"]
        report["bunVersion"] = binding.get("bunVersion")
        report["runtimes"] = binding.get("runtimes")
        report["setup"] = {"status": "passed", "workspace": str(workspace)}

        stdout_lines = queue.Queue()
        proc = subprocess.Popen(
            [args.binary, "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=str(workspace), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )

        def collect_stdout():
            for line in proc.stdout:
                stdout_lines.put(line.rstrip("\r\n"))

        threading.Thread(target=collect_stdout, daemon=True).start()
        child_pid = proc.pid
        operation_deadline = time.monotonic() + min(float(binding.get("operationCapSeconds", 60)), 60)
        while time.monotonic() < operation_deadline:
            if proc.poll() is not None:
                fail("serve_readiness", "server exited before publishing a loopback readiness URL")
            try:
                line = stdout_lines.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                readiness = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue
            candidate = readiness.get("url") if isinstance(readiness, dict) else None
            if isinstance(candidate, str):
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
            fail("serve_readiness", "no explicit localhost readiness URL was published")
        report["observations"].append({"id": "PC02.readiness", "status": "passed", "url": listener_url})

        password = os.environ.get("OPENCODE_PASSWORD")
        if not password:
            fail("authentication", "private launcher credential is unavailable")
        auth = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()

        def request(method, path, *, query=None, body=None, content_type=None, expected=None, expected_type=None):
            url = listener_url.rstrip("/") + path
            if query:
                url += "?" + urllib.parse.urlencode(query)
            data = body
            headers = {"Authorization": auth}
            if content_type:
                headers["Content-Type"] = content_type
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            remaining = operation_deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError("overall operation deadline expired")
            timeout = min(float(binding.get("requestTimeoutSeconds", 2)), 2, remaining)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as response:
                    status = response.status
                    payload = response.read()
                    response_content_type = response.headers.get("Content-Type", "")
            except urllib.error.HTTPError as error:
                status, payload = error.code, error.read()
                response_content_type = error.headers.get("Content-Type", "")
            except Exception as error:
                raise RuntimeError("HTTP request failed: " + type(error).__name__) from None
            if expected is not None and status != expected:
                raise RuntimeError(f"{method} {path} returned HTTP {status}, expected {expected}")
            response_type = response_content_type.split(";", 1)[0].strip().lower()
            if expected_type is not None and response_type != expected_type:
                raise RuntimeError(f"{method} {path} returned unexpected response media type")
            return status, payload, response_content_type

        status, payload, _ = request("GET", "/api/info", expected=200)
        info = json.loads(payload)
        if info.get("version") != "2.0.16":
            raise RuntimeError("/api/info version did not equal 2.0.16")
        report["observations"].append({"id": "PC02.info", "status": "passed", "version": info["version"]})
        report["capabilities"]["network"] = {"scope": "owned loopback HTTP", "evidenceKind": "runtime", "result": "passed", "observations": ["PC02.readiness", "PC02.info"]}

        location = {"location[directory]": str(workspace)}
        fs_path = "pc/data.txt"
        marker = b"PC_FS\n"
        write_status, payload, write_content_type = request("POST", "/api/experimental/fs/write", query={**location, "path": fs_path}, body=marker, content_type="application/octet-stream", expected=200, expected_type="application/json")
        written = json.loads(payload)
        expected_path = str(workspace / fs_path)
        if written.get("data", {}).get("path") != expected_path:
            raise RuntimeError("filesystem write returned an unexpected data.path")
        read_status, payload, read_content_type = request("GET", "/api/fs/read/" + urllib.parse.quote(fs_path, safe="/"), query=location, expected=200, expected_type="text/plain")
        if payload != marker:
            raise RuntimeError("filesystem read bytes did not exactly match PC_FS followed by newline")
        report["observations"].append({"id": "PC03.filesystem", "status": "passed", "path": expected_path, "writeStatus": write_status, "writeContentType": write_content_type, "writeResponse": written, "readStatus": read_status, "readContentType": read_content_type, "readBytesUtf8": payload.decode("utf-8"), "readBytesHex": payload.hex()})
        report["capabilities"]["filesystem"] = {"scope": "owned workspace", "evidenceKind": "runtime", "result": "passed", "observations": ["PC03.filesystem"]}

        status, payload, _ = request("POST", "/api/shell", query=location, body=json.dumps({"command": "printf PC_SHELL; exit 7", "cwd": str(workspace), "timeout": 5000}).encode(), content_type="application/json", expected=200)
        shell_id = json.loads(payload).get("data", {}).get("id")
        if not shell_id:
            raise RuntimeError("shell creation response omitted data.id")
        shell_status = None
        while time.monotonic() < operation_deadline:
            _, payload, _ = request("GET", "/api/shell/" + urllib.parse.quote(str(shell_id), safe=""), query=location, expected=200)
            shell_status = json.loads(payload).get("data", {})
            if shell_status.get("status") == "exited":
                break
            time.sleep(0.1)
        if not shell_status or shell_status.get("status") != "exited" or shell_status.get("exit") != 7:
            raise RuntimeError("shell did not reach exited with exit=7")
        _, payload, _ = request("GET", "/api/shell/" + urllib.parse.quote(str(shell_id), safe="") + "/output", query=location, expected=200)
        output = json.loads(payload).get("data", {})
        if output.get("output") != "PC_SHELL" or output.get("cursor") != 8 or output.get("size") != 8 or output.get("truncated") is not False:
            raise RuntimeError("shell output did not match the public output contract")
        delete_status, _, _ = request("DELETE", "/api/shell/" + urllib.parse.quote(str(shell_id), safe=""), query=location, expected=204)
        missing_status, payload, missing_content_type = request("GET", "/api/shell/" + urllib.parse.quote(str(shell_id), safe=""), query=location, expected=404, expected_type="application/json")
        missing = json.loads(payload)
        if missing.get("_tag") != "ShellNotFoundError" or missing.get("id") != shell_id or not isinstance(missing.get("message"), str):
            raise RuntimeError("deleted shell lookup did not return the documented not-found JSON")
        report["observations"].append({"id": "PC03.process", "status": "passed", "shellId": str(shell_id), "shellStatus": shell_status.get("status"), "exit": shell_status.get("exit"), "output": output.get("output"), "cursor": output["cursor"], "size": output["size"], "truncated": output["truncated"], "deleteStatus": delete_status, "missingStatus": missing_status, "missingContentType": missing_content_type, "missingResponse": missing, "deleted": True})
        report["capabilities"]["process"] = {"scope": "owned workspace shell", "evidenceKind": "runtime", "result": "passed", "observations": ["PC03.process"]}
        report["capabilities"]["pty"] = {"scope": "owned workspace", "evidenceKind": "runtime", "result": "not_run", "observations": [], "unresolved": "includePty is false for initial B01 run"}
        report["capabilities"]["ui"] = {"scope": "packaged profile", "evidenceKind": "receipt", "result": "unresolved", "observations": [], "unresolved": "No matching consumer UI receipt was supplied to this checker"}
        report["cleanup"] = {"status": "pending", "server": "pending", "listener": "pending"}
    except Exception as error:
        if report["failure"] is None:
            report["failure"] = {"stage": "runtime", "status": "failed", "error": str(error)[:500]}
    finally:
        try:
            if proc and proc.poll() is None:
                proc.stdin.close()
                try:
                    server_exit = proc.wait(timeout=min(float(binding.get("cleanupCapSeconds", 15)) if "binding" in locals() else 15, 15))
                    natural_exit = True
                except subprocess.TimeoutExpired:
                    cleanup_fallback = "terminate"
                    proc.terminate()
                    try:
                        server_exit = proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        cleanup_fallback = "kill"
                        proc.kill()
                        server_exit = proc.wait(timeout=2)
            elif proc:
                server_exit = proc.returncode
            if listener_url and server_exit is not None:
                parsed_listener = urllib.parse.urlsplit(listener_url)
                try:
                    with socket.create_connection((parsed_listener.hostname, parsed_listener.port), timeout=1):
                        listener_closed = False
                        listener_status = "accepting_connections"
                except OSError as error:
                    if error.errno != errno.ECONNREFUSED:
                        listener_status = "check_error"
                        raise RuntimeError("independent listener closure check did not receive connection refusal") from None
                    listener_closed = True
                    listener_status = "connection_refused"
            else:
                listener_status = "not_checked"
            report["cleanup"] = {"status": "passed" if server_exit == 0 and natural_exit and listener_closed else "failed",
                                  "childPid": child_pid, "reaped": server_exit is not None,
                                  "serverExit": server_exit, "naturalExit": natural_exit, "fallback": cleanup_fallback,
                                  "listener": listener_status}
            if server_exit != 0 or not natural_exit or not listener_closed:
                report["failure"] = report["failure"] or {"stage": "cleanup", "status": "failed", "error": "server natural exit or independent listener closure check failed"}
        except Exception as error:
            report["cleanup"] = {"status": "failed", "error": type(error).__name__}
            report["failure"] = report["failure"] or {"stage": "cleanup", "status": "failed", "error": "cleanup operation failed"}
        save()
    return 1 if report["failure"] or report["cleanup"].get("status") != "passed" else 0


if __name__ == "__main__":
    sys.exit(main())
