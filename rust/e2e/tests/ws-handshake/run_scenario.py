#!/usr/bin/env python3
"""Public WebSocket handshake checks for the WH01–06 qualification."""

import argparse
import errno
import base64
import hashlib
import http.client
import json
import os
import queue
import secrets
import socket
import struct
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path


GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
AUTH_MODES = ("basic", "query", "ticket")


def expected_accept(client_key):
    return base64.b64encode(hashlib.sha1((client_key + GUID).encode("ascii")).digest()).decode("ascii")


def encode_masked_frame(opcode, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    if len(payload) > 125:
        raise ValueError("test frame exceeds short-frame limit")
    mask = secrets.token_bytes(4)
    data = bytes(value ^ mask[index % 4] for index, value in enumerate(payload))
    return bytes((0x80 | opcode, 0x80 | len(payload))) + mask + data


def read_exact(sock, size, deadline):
    data = bytearray()
    while len(data) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("receipt timeout")
        sock.settimeout(remaining)
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError("connection closed before receipt")
        data.extend(chunk)
    return bytes(data)


def read_server_frame(sock, deadline):
    first, second = read_exact(sock, 2, deadline)
    if first & 0x70 or second & 0x80:
        raise ValueError("unsupported WebSocket frame")
    size = second & 0x7F
    if size == 126:
        size = struct.unpack("!H", read_exact(sock, 2, deadline))[0]
    elif size == 127:
        size = struct.unpack("!Q", read_exact(sock, 8, deadline))[0]
    return first & 0x0F, read_exact(sock, size, deadline)


def ordinary_attachment(opcode, payload):
    if opcode != 2 or not payload or payload[0] != 0:
        return False
    try:
        cursor = json.loads(payload[1:].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return isinstance(cursor, dict) and type(cursor.get("cursor")) is int and cursor["cursor"] >= 0


def persistent_attachment(opcode, payload):
    if opcode != 1:
        return False
    try:
        message = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return isinstance(message, dict) and message.get("type") == "attached"


def wait_attachment(sock, surface, deadline):
    while time.monotonic() < deadline:
        opcode, payload = read_server_frame(sock, deadline)
        if opcode == 8:
            return False
        if opcode == 9:
            sock.sendall(encode_masked_frame(10, payload))
            continue
        if ordinary_attachment(opcode, payload) if surface == "ordinary" else persistent_attachment(opcode, payload):
            return True
    return False


def http_json(base, method, path, auth, body=None, extra_headers=None, timeout=10):
    parsed = urllib.parse.urlsplit(base)
    conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=timeout)
    headers = {"Authorization": "Basic " + auth}
    if body is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(body, separators=(",", ":"))
    if extra_headers:
        headers.update(extra_headers)
    conn.request(method, path, body=body, headers=headers)
    response = conn.getresponse()
    raw = response.read()
    status = response.status
    conn.close()
    parsed_body = None
    if raw:
        try:
            parsed_body = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed_body = None
    return status, parsed_body


def location_query(workspace):
    return urllib.parse.urlencode({"location[directory]": workspace})


def require_resource(response, key="id"):
    if not isinstance(response, dict) or not isinstance(response.get("data"), dict):
        raise ValueError("unexpected public create response")
    value = response["data"].get(key)
    if not isinstance(value, str) or not value:
        raise ValueError("unexpected public resource identifier")
    return value


def ws_upgrade(base, path, auth_mode, auth, ticket, timeout):
    parsed = urllib.parse.urlsplit(base)
    host = parsed.hostname
    port = parsed.port
    key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    query = ""
    if auth_mode == "query":
        query = urllib.parse.urlencode({"auth_token": auth})
    elif auth_mode == "ticket":
        query = urllib.parse.urlencode({"ticket": ticket})
    target = path + (("&" if "?" in path else "?") + query if query else "")
    sock = socket.create_connection((host, port), timeout=timeout)
    request = (
        f"GET {target} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n"
    )
    if auth_mode == "basic":
        request += f"Authorization: Basic {auth}\r\n"
    request += "\r\n"
    sock.sendall(request.encode("ascii"))
    sock.settimeout(timeout)
    response = bytearray()
    while not response.endswith(b"\r\n\r\n"):
        chunk = sock.recv(1)
        if not chunk:
            sock.close()
            raise EOFError("upgrade response ended early")
        response.extend(chunk)
        if len(response) > 65536:
            sock.close()
            raise ValueError("upgrade response headers too large")
    head = bytes(response).split(b"\r\n\r\n", 1)[0].decode("iso-8859-1")
    lines = head.split("\r\n")
    status = int(lines[0].split(" ")[1])
    headers = {}
    for line in lines[1:]:
        if ":" in line:
            name, value = line.split(":", 1)
            headers[name.lower()] = value.strip()
    upgrade = {token.strip().lower() for token in headers.get("upgrade", "").split(",")}
    connection = {token.strip().lower() for token in headers.get("connection", "").split(",")}
    matched = (
        status == 101
        and "websocket" in upgrade
        and "upgrade" in connection
        and headers.get("sec-websocket-accept") == expected_accept(key)
    )
    return sock, status, matched


def stop_output_reader(proc, lines):
    try:
        for line in proc.stdout:
            lines.put(line.rstrip("\r\n"))
    finally:
        lines.put(None)


def wait_ready(proc, lines, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("server exited before readiness")
        try:
            line = lines.get(timeout=max(0.01, deadline - time.monotonic()))
        except queue.Empty:
            break
        if line is None:
            break
        try:
            value = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        url = value.get("url") if isinstance(value, dict) else None
        if isinstance(url, str):
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and parsed.port:
                return url
    raise TimeoutError("readiness deadline expired")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    binding = json.loads(Path(args.binding).read_text())
    root = Path(args.owned_root).resolve()
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "pty-read-marker").touch()
    result = {
        "status": "failed",
        "baseline": binding.get("baseline"),
        "profile": binding.get("profile"),
        "cases": [],
        "resources": [],
        "cleanup": {"exitCode": None, "reaped": False, "listenerRefused": False, "pid": None},
    }
    if not os.environ.get("OPENCODE_PASSWORD"):
        result["failure"] = {"phase": "setup", "reason": "synthetic credential unavailable"}
        (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        return 1
    password = os.environ["OPENCODE_PASSWORD"]
    auth = base64.b64encode(("opencode:" + password).encode()).decode("ascii")
    env = os.environ.copy()
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        directory = root / name.lower()
        directory.mkdir(parents=True, exist_ok=True)
        env[name] = str(directory)
    env["OPENCODE_PASSWORD"] = password
    proc = None
    lines = queue.Queue()
    sockets = []
    ordinary_ids = []
    persistent_ids = []
    session_ids = []
    base = None
    port = None
    phase = "spawn"
    deadline = time.monotonic() + binding.get("outerCapSeconds", 85)
    operation_started = None
    create_statuses = []
    delete_statuses = []
    shutdown_status = None
    mode_timings = {}
    try:
        proc = subprocess.Popen(
            [os.path.abspath(args.binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=str(workspace), env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        result["cleanup"]["pid"] = proc.pid
        threading.Thread(target=stop_output_reader, args=(proc, lines), daemon=True).start()
        phase = "readiness"
        base = wait_ready(proc, lines, binding.get("readyCapSeconds", 30))
        port = urllib.parse.urlsplit(base).port
        phase = "info"
        info_deadline = time.monotonic() + binding.get("readyCapSeconds", 30)
        while True:
            try:
                status, info = http_json(base, "GET", "/api/info", auth, timeout=2)
            except (OSError, http.client.HTTPException):
                status, info = None, None
            if status == 200 and isinstance(info, dict) and info.get("version") == "2.0.16" and info.get("pid") == proc.pid:
                break
            if time.monotonic() >= info_deadline or proc.poll() is not None:
                raise ValueError("authenticated public info check failed")
            time.sleep(0.1)
        operation_started = time.monotonic()
        deadline = operation_started + binding.get("operationCapSeconds", 35)
        result["status"] = "passed"
        workspace_url = str(workspace)
        location = location_query(workspace_url)
        identifiers = {}
        for surface in ("ordinary", "persistent"):
            phase = f"{surface}-create"
            if surface == "ordinary":
                status, response = http_json(base, "POST", "/api/pty?" + location, auth, {
                    "command": "/bin/sh", "args": ["-c", "read ignored"], "cwd": workspace_url, "title": "WH ordinary",
                })
                create_statuses.append({"surface": surface, "httpStatus": status})
                if status != 200:
                    raise ValueError("ordinary PTY create failed")
                identifiers[surface] = require_resource(response)
                ordinary_ids.append(identifiers[surface])
            else:
                status, response = http_json(base, "POST", "/api/session", auth, {
                    "location": {"directory": workspace_url}, "title": "WH session",
                })
                create_statuses.append({"surface": "session", "httpStatus": status})
                if status != 200:
                    raise ValueError("session create failed")
                session_id = require_resource(response)
                session_ids.append(session_id)
                status, response = http_json(base, "POST", f"/api/experimental/session/{urllib.parse.quote(session_id, safe='')}/terminal", auth, {
                    "command": "/bin/sh", "args": ["-c", "read ignored"], "cwd": workspace_url,
                    "title": "WH persistent", "env": {},
                })
                create_statuses.append({"surface": surface, "httpStatus": status})
                if status != 200:
                    raise ValueError("persistent PTY create failed")
                identifiers[surface] = require_resource(response)
                persistent_ids.append(identifiers[surface])
            result["resources"].append({"surface": surface, "created": True})
        for surface in ("ordinary", "persistent"):
            pty_id = identifiers[surface]
            if surface == "ordinary":
                path = f"/api/pty/{urllib.parse.quote(pty_id, safe='')}/connect?{location}"
                token_path = f"/api/pty/{urllib.parse.quote(pty_id, safe='')}/connect-token?{location}"
            else:
                path = f"/api/experimental/persistent-pty/{urllib.parse.quote(pty_id, safe='')}/connect?role=observer"
                token_path = f"/api/experimental/persistent-pty/{urllib.parse.quote(pty_id, safe='')}/connect-token"
            for mode in AUTH_MODES:
                mode_started = time.monotonic()
                ticket = None
                if mode == "ticket":
                    phase = f"{surface}-ticket"
                    status, response = http_json(base, "POST", token_path, auth, None, {"x-opencode-ticket": "1"})
                    data = response.get("data") if isinstance(response, dict) else None
                    if status != 200 or not isinstance(data, dict) or not isinstance(data.get("ticket"), str) or type(data.get("expires_in")) is not int or data["expires_in"] <= 0:
                        raise ValueError("public ticket mint failed")
                    ticket = data["ticket"]
                phase = f"{surface}-handshake"
                ws, http_status, accept = ws_upgrade(base, path, mode, auth, ticket, min(10, max(0.1, deadline - time.monotonic())))
                sockets.append(ws)
                row = {"id": f"{surface}-{mode}", "surface": surface, "authMode": mode,
                       "httpStatus": http_status, "acceptMatched": accept, "attachmentMatched": False,
                       "closeSent": False}
                result["cases"].append(row)
                if http_status != 101 or not accept:
                    raise ValueError("public WebSocket upgrade check failed")
                phase = f"{surface}-attachment"
                row["attachmentMatched"] = wait_attachment(ws, surface, min(deadline, time.monotonic() + 10))
                if not row["attachmentMatched"]:
                    raise ValueError("public attachment receipt check failed")
                ws.sendall(encode_masked_frame(8, struct.pack("!H", 1000)))
                row["closeSent"] = True
                ws.close()
                sockets.remove(ws)
                mode_timings[f"{surface}-{mode}"] = round(time.monotonic() - mode_started, 4)
                if time.monotonic() > deadline:
                    raise TimeoutError("positive-case operation cap expired")
        phase = "delete-ordinary"
        for pty_id in ordinary_ids:
            status, _ = http_json(base, "DELETE", f"/api/pty/{urllib.parse.quote(pty_id, safe='')}?{location}", auth)
            delete_statuses.append({"surface": "ordinary", "httpStatus": status})
            if status != 204:
                raise ValueError("ordinary PTY cleanup failed")
            ordinary_ids.remove(pty_id)
        phase = "delete-persistent"
        for pty_id in persistent_ids:
            status, _ = http_json(base, "DELETE", f"/api/experimental/persistent-pty/{urllib.parse.quote(pty_id, safe='')}", auth)
            delete_statuses.append({"surface": "persistent", "httpStatus": status})
            if status != 204:
                raise ValueError("persistent PTY cleanup failed")
            persistent_ids.remove(pty_id)
        phase = "persistent-shutdown"
        status, _ = http_json(base, "POST", "/api/experimental/persistent-pty/shutdown", auth)
        shutdown_status = status
        if status != 204:
            raise ValueError("persistent PTY shutdown failed")
        if time.monotonic() > deadline:
            raise TimeoutError("positive-case operation cap expired")
        phase = "stdin-eof"
        proc.stdin.close()
        phase = "daemon-exit"
        try:
            result["cleanup"]["exitCode"] = proc.wait(timeout=binding.get("disposalCapSeconds", 10))
        except subprocess.TimeoutExpired:
            proc.kill()
            result["cleanup"]["exitCode"] = proc.wait(timeout=2)
        result["cleanup"]["reaped"] = proc.poll() is not None
        phase = "listener-refusal"
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                result["cleanup"]["listenerRefused"] = False
        except OSError as error:
            result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
        if result["cleanup"]["exitCode"] != 0 or not result["cleanup"]["reaped"] or not result["cleanup"]["listenerRefused"]:
            raise ValueError("daemon disposal check failed")
        result["status"] = "passed"
    except Exception:
        result["status"] = "failed"
        result["failure"] = {"phase": phase, "reason": "public scenario assertion failed"}
    finally:
        for ws in sockets:
            try:
                ws.close()
            except OSError:
                pass
        if proc and proc.poll() is None and base and os.environ.get("OPENCODE_PASSWORD"):
            for pty_id in ordinary_ids:
                try:
                    status, _ = http_json(base, "DELETE", f"/api/pty/{urllib.parse.quote(pty_id, safe='')}?{location_query(str(workspace))}", auth)
                    delete_statuses.append({"surface": "ordinary", "httpStatus": status})
                except Exception:
                    delete_statuses.append({"surface": "ordinary", "httpStatus": None})
            for pty_id in persistent_ids:
                try:
                    status, _ = http_json(base, "DELETE", f"/api/experimental/persistent-pty/{urllib.parse.quote(pty_id, safe='')}", auth)
                    delete_statuses.append({"surface": "persistent", "httpStatus": status})
                except Exception:
                    delete_statuses.append({"surface": "persistent", "httpStatus": None})
            if persistent_ids:
                try:
                    shutdown_status, _ = http_json(base, "POST", "/api/experimental/persistent-pty/shutdown", auth)
                except Exception:
                    shutdown_status = None
        if proc and proc.poll() is None:
            try:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=binding.get("disposalCapSeconds", 10))
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        result["cleanup"]["reaped"] = bool(proc and proc.poll() is not None)
        if proc and proc.returncode is not None and result["cleanup"]["exitCode"] is None:
            result["cleanup"]["exitCode"] = proc.returncode
        result["operations"] = {
            "create": create_statuses,
            "delete": delete_statuses,
            "persistentShutdown": shutdown_status,
            "modeSeconds": mode_timings,
            "positiveCaseSeconds": round(time.monotonic() - operation_started, 4) if operation_started else None,
        }
        (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
