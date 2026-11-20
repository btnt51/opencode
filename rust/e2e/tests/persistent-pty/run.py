#!/usr/bin/env python3
"""Black-box persistent PTY acceptance runner for the bound Linux ARM64 build."""

import argparse
import base64
import errno
import hashlib
import json
import os
import platform
import select
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def wait_until(predicate, timeout, description):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise TimeoutError(f"timed out waiting for {description}")


def daemon_pids(executable):
    expected = str(executable.resolve())
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if str((entry / "exe").resolve()) == expected:
                found.append(int(entry.name))
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    return found


def daemon_socket_inodes(pids):
    inodes = set()
    for pid in pids:
        for fd in Path(f"/proc/{pid}/fd").iterdir():
            try:
                target = os.readlink(fd)
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
            if target.startswith("socket:[") and target.endswith("]"):
                inodes.add(target[8:-1])
    if not inodes:
        return set()
    try:
        return {columns[6] for line in Path("/proc/net/unix").read_text().splitlines()[1:] if len(columns := line.split()) > 6 and columns[6] in inodes}
    except OSError:
        return set()


def unix_socket_inodes():
    try:
        return {columns[6] for line in Path("/proc/net/unix").read_text().splitlines()[1:] if len(columns := line.split()) > 6}
    except OSError:
        return set()


def normalized_lines(data):
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n").decode("utf-8", "replace").splitlines()


def has_line(data, expected):
    return expected in normalized_lines(data)


def request(base, password, method, path, body=None, headers=None, expected=None):
    data = None if body is None else json.dumps(body).encode()
    req_headers = {"Authorization": "Basic " + base64.b64encode(f"opencode:{password}".encode()).decode()}
    if data is not None:
        req_headers["Content-Type"] = "application/json"
    req_headers.update(headers or {})
    request_obj = urllib.request.Request(base + path, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(request_obj, timeout=15) as response:
            status = response.status
            payload = response.read()
    except urllib.error.HTTPError as error:
        status, payload = error.code, error.read()
    if expected is not None:
        require(status == expected, f"{method} {path} returned HTTP {status}, expected {expected}")
    try:
        parsed = json.loads(payload) if payload else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = payload.decode("utf-8", "replace")
    return status, parsed


class WebSocket:
    def __init__(self, url, password):
        parsed = urllib.parse.urlsplit(url)
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=15)
        self.sock.settimeout(15)
        key = base64.b64encode(os.urandom(16)).decode()
        auth = base64.b64encode(f"opencode:{password}".encode()).decode()
        target = urllib.parse.urlunsplit(("", "", parsed.path, parsed.query, ""))
        self.sock.sendall((f"GET {target} HTTP/1.1\r\nHost: {parsed.netloc}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nAuthorization: Basic {auth}\r\n\r\n").encode())
        response = b""
        while b"\r\n\r\n" not in response:
            block = self.sock.recv(4096)
            require(block, "WebSocket handshake closed unexpectedly")
            response += block
        head, extra = response.split(b"\r\n\r\n", 1)
        require(head.split(b"\r\n", 1)[0].endswith(b" 101 Switching Protocols"), "WebSocket upgrade was rejected")
        self.handshake_status = 101
        self.pending = bytearray(extra)

    def _read(self, count):
        while len(self.pending) < count:
            block = self.sock.recv(max(4096, count - len(self.pending)))
            require(block, "WebSocket closed before expected output")
            self.pending.extend(block)
        result = bytes(self.pending[:count])
        del self.pending[:count]
        return result

    def frame(self):
        first, second = self._read(2)
        opcode = first & 0x0F
        size = second & 0x7F
        if size == 126:
            size = struct.unpack("!H", self._read(2))[0]
        elif size == 127:
            size = struct.unpack("!Q", self._read(8))[0]
        mask = self._read(4) if second & 0x80 else None
        payload = self._read(size)
        if mask:
            payload = bytes(value ^ mask[index % 4] for index, value in enumerate(payload))
        if opcode == 8:
            raise EOFError("WebSocket close frame received")
        if opcode == 9:
            self.send_frame(10, payload)
            return self.frame()
        return opcode, payload

    def send_frame(self, opcode, payload):
        mask = os.urandom(4)
        size = len(payload)
        header = bytes([0x80 | opcode])
        if size < 126:
            header += bytes([0x80 | size])
        elif size <= 65535:
            header += bytes([0x80 | 126]) + struct.pack("!H", size)
        else:
            header += bytes([0x80 | 127]) + struct.pack("!Q", size)
        self.sock.sendall(header + mask + bytes(value ^ mask[index % 4] for index, value in enumerate(payload)))

    def send_text(self, value):
        self.send_frame(1, value.encode())

    def send_binary(self, value):
        self.send_frame(2, value)

    def close(self):
        try:
            self.send_frame(8, b"")
            self.sock.settimeout(3)
            while True:
                try:
                    self.frame()
                except EOFError:
                    break
                except (OSError, socket.timeout):
                    break
        except OSError:
            pass
        self.sock.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    binding = json.loads(args.binding.read_text())
    result = {"task": binding["task"], "story": binding["story"], "attempt": binding["attempt"], "checks": {}, "observations": {}}
    server = None
    ws = None
    args.owned_root.mkdir(parents=True, exist_ok=True)
    workspace = args.owned_root / "workspace"
    workspace.mkdir(exist_ok=True)
    runtime_dir = args.owned_root / ("r-" + uuid.uuid4().hex[:8])
    runtime_dir.mkdir()
    password = "pp-" + uuid.uuid4().hex
    try:
        require(sys.platform == "linux" and platform.machine().lower() in ("aarch64", "arm64"), "runner requires Linux ARM64")
        for name, path in (("binary", args.binary), ("daemon", Path(binding["daemon"]["path"]))):
            expected = binding[name]
            raw = path.read_bytes()
            require(len(raw) == expected["bytes"], f"{name} byte count differs from binding")
            require(hashlib.sha256(raw).hexdigest() == expected["sha256"], f"{name} SHA-256 differs from binding")
            result["observations"][name] = {"bytes": len(raw), "sha256": expected["sha256"]}
        result["checks"]["PP01_binding"] = "pass"
        fixture = workspace / "fixture.sh"
        fixture.write_text("#!/bin/sh\nif [ ! -t 0 ] || [ ! -t 1 ]; then printf 'PP_TTY_FAIL\\n'; exit 10; fi\nstty -echo\nprintf 'PP_TTY_OK\\nPP_READY\\n'\nIFS= read -r first || exit 11\n[ \"$first\" = PP_FIRST ] || exit 12\nprintf 'PP_ACK_FIRST\\n'\ntrigger=\"$PP_DETACHED_TRIGGER\"\nwhile [ ! -e \"$trigger\" ]; do sleep 0.05; done\nprintf 'PP_DETACHED\\n'\nIFS= read -r second || exit 13\n[ \"$second\" = PP_SECOND ] || exit 14\nprintf 'PP_ACK_SECOND\\n'\nwhile IFS= read -r ignored; do :; done\n")
        fixture.chmod(0o755)
        env = os.environ.copy()
        env.update({"OPENCODE_PASSWORD": password, "OPENCODE_PTY_BIN": str(binding["daemon"]["path"]), "OPENCODE_PTY_RUNTIME_DIR": str(runtime_dir), "PP_DETACHED_TRIGGER": str(args.owned_root / "detached.trigger")})
        server = subprocess.Popen([str(args.binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"], cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        ready_deadline = time.monotonic() + binding["requestTimeoutSeconds"]
        while True:
            remaining = ready_deadline - time.monotonic()
            require(remaining > 0, "timed out waiting for server readiness JSON")
            readable, _, _ = select.select([server.stdout], [], [], min(0.1, remaining))
            if readable:
                line = server.stdout.readline().strip()
                break
            require(server.poll() is None, "server exited before readiness")
        ready = json.loads(line)
        base = ready["url"].rstrip("/")
        info_status, info = request(base, password, "GET", "/api/info", expected=200)
        require(info["version"] == "2.0.16", "server version differs from binding contract")
        result["observations"]["server_info_status"] = info_status
        result["checks"]["server_ready"] = "pass"
        session_id = "ses_m042r02_test"
        body = {"command": "/bin/sh", "args": ["-c", str(fixture)], "cwd": str(workspace), "title": "persistent fixture", "env": {"PP_DETACHED_TRIGGER": str(args.owned_root / "detached.trigger")}, "size": {"cols": 80, "rows": 24}}
        status, created = request(base, password, "POST", f"/api/experimental/session/{session_id}/terminal", body, expected=200)
        pty_id = created["data"]["id"]
        pty = created["data"]
        require(pty["sessionID"] == session_id and pty["status"] == "running" and pty["size"] == body["size"], "created PTY fields do not match requested running session")
        listing_status, listing = request(base, password, "GET", f"/api/experimental/session/{session_id}/terminal", expected=200)
        get_status, got = request(base, password, "GET", f"/api/experimental/persistent-pty/{pty_id}", expected=200)
        require(got["data"]["id"] == pty_id and any(item["id"] == pty_id for item in listing["data"]), "PTY status and session list do not agree")
        result["observations"].update({"create_status": status, "get_status": get_status, "list_status": listing_status, "pty_id": pty_id, "pid": pty["pid"], "initial_status": pty["status"]})
        require(wait_until(lambda: daemon_pids(Path(binding["daemon"]["path"])), binding["requestTimeoutSeconds"], "bound daemon process") is not None, "PTY daemon process did not start")
        result["observations"]["daemon_pids_after_create"] = daemon_pids(Path(binding["daemon"]["path"]))
        daemon_sockets = daemon_socket_inodes(result["observations"]["daemon_pids_after_create"])
        result["observations"]["daemon_socket_inodes_after_create"] = sorted(daemon_sockets)
        result["observations"]["runtime_sockets_after_create"] = [str(path.relative_to(args.owned_root)) for path in runtime_dir.rglob("*") if path.is_socket()]
        result["checks"]["PP02_create_and_list"] = "pass"

        def attach(label, cursor):
            token_status, token = request(base, password, "POST", f"/api/experimental/persistent-pty/{pty_id}/connect-token", headers={"x-opencode-ticket": "1"}, expected=200)
            result["observations"][f"{label}_ticket_status"] = token_status
            ticket = token["data"]["ticket"]
            query = urllib.parse.urlencode({"ticket": ticket, "cursor": str(cursor), "role": "controller", "attachment_id": label})
            conn = WebSocket(base.replace("http://", "ws://") + f"/api/experimental/persistent-pty/{pty_id}/connect?{query}", password)
            result["observations"][f"{label}_websocket_status"] = conn.handshake_status
            events = []
            replay_bytes = bytearray()
            result["observations"]["stage"] = f"{label}_awaiting_replay_complete"
            while True:
                opcode, payload = conn.frame()
                if opcode == 1:
                    event = json.loads(payload)
                    events.append(event)
                    result["observations"][f"{label}_event_types"] = [item.get("type") for item in events]
                    if event.get("type") == "replay_complete":
                        break
                elif opcode == 2:
                    replay_bytes.extend(payload)
                    result["observations"][f"{label}_replay_lines"] = normalized_lines(replay_bytes)[:30]
            require(any(event.get("type") == "attached" and event.get("attachmentID") == label and event.get("role") == "controller" and event.get("info", {}).get("id") == pty_id and event.get("info", {}).get("pid") == pty["pid"] and "replay" in event for event in events), "attachment event did not match public contract")
            require(events[-1].get("type") == "replay_complete" and "endOffset" in events[-1], "replay_complete omitted endOffset")
            result["observations"][f"{label}_event_types"] = [event.get("type") for event in events]
            return conn, events, bytes(replay_bytes), token_status

        ws, events, initial_replay, _ = attach("first", 0)
        output = bytearray(initial_replay)
        result["observations"]["first_replay_lines"] = normalized_lines(output)[:20]
        result["observations"]["stage"] = "awaiting_first_ready"
        deadline = time.monotonic() + binding["requestTimeoutSeconds"]
        while not has_line(output, "PP_READY") and time.monotonic() < deadline:
            opcode, payload = ws.frame()
            if opcode == 2:
                output.extend(payload)
                result["observations"]["first_output_lines"] = normalized_lines(output)[:30]
        require(has_line(output, "PP_READY"), "child did not report readiness")
        require(has_line(output, "PP_TTY_OK") and not has_line(output, "PP_TTY_FAIL"), "child did not confirm terminal stdin/stdout")
        result["observations"]["stage"] = "first_ready"
        ws.send_binary(b"PP_FIRST\n")
        while not has_line(output, "PP_ACK_FIRST") and time.monotonic() < deadline:
            opcode, payload = ws.frame()
            if opcode == 2:
                output.extend(payload)
                result["observations"]["first_output_lines"] = normalized_lines(output)[:30]
        require(has_line(output, "PP_ACK_FIRST") and not has_line(output, "PP_FIRST"), "first input was not acknowledged with terminal echo disabled")
        result["observations"]["first_output_lines"] = normalized_lines(output)[:30]
        result["observations"]["stage"] = "first_acknowledged"
        result["checks"]["PP03_ticket_attach_and_io"] = "pass"
        ws.close()
        ws = None
        time.sleep(0.25)
        args.owned_root.joinpath("detached.trigger").touch()
        status, detached = request(base, password, "GET", f"/api/experimental/persistent-pty/{pty_id}", expected=200)
        require(detached["data"]["id"] == pty_id and detached["data"]["pid"] == pty["pid"] and detached["data"]["status"] == "running", "PTY identity or running status changed after WebSocket close")
        _, listed = request(base, password, "GET", f"/api/experimental/session/{session_id}/terminal", expected=200)
        require(any(item["id"] == pty_id and item["pid"] == pty["pid"] for item in listed["data"]), "PTY identity disappeared from session list after disconnect")
        ws, replay, replay_bytes, _ = attach("second", 0)
        require(has_line(replay_bytes, "PP_ACK_FIRST"), "reattachment replay omitted first acknowledgement")
        result["observations"]["replay_lines"] = normalized_lines(replay_bytes)[:30]
        result["observations"]["stage"] = "reattached_replay_verified"
        ws.send_binary(b"PP_SECOND\n")
        second_output = bytearray()
        deadline = time.monotonic() + binding["requestTimeoutSeconds"]
        result["observations"]["stage"] = "awaiting_second_ack"
        while not has_line(second_output, "PP_ACK_SECOND") and time.monotonic() < deadline:
            opcode, payload = ws.frame()
            if opcode == 2:
                second_output.extend(payload)
                result["observations"]["second_output_lines"] = normalized_lines(second_output)[:20]
        require(has_line(second_output, "PP_ACK_SECOND") and not has_line(second_output, "PP_SECOND"), "second live input was not acknowledged with terminal echo disabled")
        result["observations"].update({"disconnected_status": status, "disconnected_pty_id": detached["data"]["id"], "disconnected_pty_pid": detached["data"]["pid"], "disconnected_pty_status": detached["data"]["status"], "second_output_lines": normalized_lines(second_output)[:20]})
        result["observations"]["stage"] = "second_acknowledged"
        result["checks"]["PP04_reconnect_replay"] = "pass"
        ws.close()
        ws = None

        delete_status, _ = request(base, password, "DELETE", f"/api/experimental/persistent-pty/{pty_id}", expected=204)
        missing_status, _ = request(base, password, "GET", f"/api/experimental/persistent-pty/{pty_id}", expected=404)
        _, final_list = request(base, password, "GET", f"/api/experimental/session/{session_id}/terminal", expected=200)
        require(not any(item["id"] == pty_id for item in final_list["data"]), "deleted PTY remains in session list")
        result["observations"].update({"delete_status": delete_status, "after_delete_status": missing_status, "pty_pid_absent_after_delete": wait_until(lambda: not Path(f"/proc/{pty['pid']}").exists(), binding["cleanupCapSeconds"], "PTY child exit")})
        result["checks"]["PP05_delete_and_shutdown"] = "pass"
        shutdown_status, _ = request(base, password, "POST", "/api/experimental/persistent-pty/shutdown", expected=204)
        result["observations"]["daemon_shutdown_status"] = shutdown_status
        wait_until(lambda: not daemon_pids(Path(binding["daemon"]["path"])), binding["cleanupCapSeconds"], "bound daemon process exit")
        wait_until(lambda: not (daemon_sockets & unix_socket_inodes()), binding["cleanupCapSeconds"], "daemon Unix socket closure")
        result["observations"]["daemon_pids_after_shutdown"] = daemon_pids(Path(binding["daemon"]["path"]))
        result["observations"]["daemon_socket_inodes_after_shutdown"] = sorted(daemon_sockets & unix_socket_inodes())
        server.stdin.close()
        server.wait(timeout=binding["cleanupCapSeconds"])
        require(server.returncode == 0, f"server exited with status {server.returncode} after stdio EOF")
        try:
            socket.create_connection((urllib.parse.urlsplit(base).hostname, urllib.parse.urlsplit(base).port), timeout=1).close()
            raise AssertionError("server still accepts connections after EOF")
        except OSError as error:
            require(error.errno == errno.ECONNREFUSED, f"server listener failed with errno {error.errno}, expected ECONNREFUSED")
        result["observations"].update({"server_exit_status": server.returncode, "server_listener_errno": errno.ECONNREFUSED, "runtime_root_exists_for_launcher_cleanup": runtime_dir.exists()})
        result["checks"]["server_eof_cleanup"] = "pass"
        result["outcome"] = "pass"
    except Exception as error:
        result["outcome"] = "fail"
        result["failure"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        if ws:
            ws.close()
        if server and server.poll() is None and "base" in locals():
            try:
                request(base, password, "POST", "/api/experimental/persistent-pty/shutdown", expected=204)
            except Exception:
                pass
        for process in (server,):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        result_path = args.owned_root / "result.json"
        result_path.parent.mkdir(parents=True, exist_ok=True)
        result_path.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"persistent-pty acceptance failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
