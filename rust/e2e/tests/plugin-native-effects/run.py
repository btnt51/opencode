#!/usr/bin/env python3
"""Public black-box acceptance runner for native plugin effects on a published CLI."""

import argparse
import base64
import hashlib
import json
import os
import platform
import shutil
import socket
import struct
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


PLUGIN_A = "native-effects.a"
PLUGIN_B = "native-effects.b"
MARKER = "PE12_NATIVE_MARKER"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def request(base, password, method, route, body=None, timeout=5, headers=None):
    request_headers = {"Authorization": "Basic " + base64.b64encode(f"opencode:{password}".encode()).decode()}
    payload = None if body is None else json.dumps(body).encode()
    if payload is not None:
        request_headers["Content-Type"] = "application/json"
    request_headers.update(headers or {})
    req = urllib.request.Request(base + route, data=payload, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    try:
        parsed = json.loads(raw) if raw else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = raw.decode("utf-8", "replace")
    return status, parsed


def require_status(status, expected, description):
    require(status == expected, f"{description} returned HTTP {status}; expected {expected}")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def sanitized_server_log(path, password, replacements):
    try:
        raw = path.read_bytes()[-8192:].decode("utf-8", "replace")
    except OSError:
        return []
    output = []
    for line in raw.splitlines()[-40:]:
        lowered = line.lower()
        if " at " in line or ".mjs:" in line or "/node_modules/" in line or line.lstrip().startswith("^"):
            continue
        if not any(word in lowered for word in ("error", "failed", "failure", "plugin", "server listening", "warning")):
            continue
        for original, replacement in replacements:
            line = line.replace(original, replacement)
        line = line.replace(password, "[redacted]")
        output.append(line[:300])
    return output


def sanitize_public_string(value, replacements):
    for original, replacement in replacements:
        value = value.replace(original, replacement)
    return value.splitlines()[0][:300]


def sanitized_plugin_states(rows, replacements):
    states = []
    for item in rows:
        state = item.get("state") if isinstance(item, dict) else None
        if not isinstance(state, dict):
            continue
        source = item.get("source")
        source_fields = {}
        if isinstance(source, dict):
            for key in ("type", "path"):
                if isinstance(source.get(key), str):
                    source_fields[key] = sanitize_public_string(source[key], replacements)
        error = state.get("error")
        if isinstance(error, str):
            sanitized_error = sanitize_public_string(error, replacements)
        elif isinstance(error, dict):
            sanitized_error = {
                key: sanitize_public_string(error[key], replacements)
                for key in ("name", "message", "code") if isinstance(error.get(key), str)
            }
        else:
            sanitized_error = None
        states.append({
            "id": item.get("id") if isinstance(item.get("id"), str) else None,
            "status": state.get("status") if isinstance(state.get("status"), str) else None,
            "errorPresent": "error" in state,
            "error": sanitized_error,
            "source": source_fields,
        })
    return states


def start_server(cli, daemon, project, env, password, expected_plugins, expected_config_plugins, timeout, log_path, boot, result):
    port = free_port()
    with log_path.open("wb") as log:
        process = subprocess.Popen(
            [str(cli), "serve", "--hostname", "127.0.0.1", "--port", str(port)],
            cwd=project,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + timeout
    plugins = None
    last_plugin_status = None
    last_plugin_rows = []
    last_config_status = None
    last_config_plugins = []
    last_info = None
    transport_error = None
    try:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                break
            query = urllib.parse.urlencode({"location[directory]": str(project)})
            try:
                config_status, config_rows = request(base, password, "GET", f"/api/config?{query}", timeout=1)
                last_config_status = config_status
                last_config_plugins = []
                if config_status == 200 and isinstance(config_rows, list):
                    for row in config_rows:
                        if isinstance(row, dict) and isinstance(row.get("info"), dict) and isinstance(row["info"].get("plugins"), list):
                            last_config_plugins.extend(value for value in row["info"]["plugins"] if isinstance(value, str))
                config_matches = expected_config_plugins <= set(last_config_plugins)
                status, payload = request(base, password, "GET", f"/api/plugin?{query}", timeout=1)
                last_plugin_status = status
                if status == 200 and isinstance(payload, dict):
                    rows = payload.get("data")
                    if isinstance(rows, list):
                        active = set()
                        last_plugin_rows = []
                        for item in rows:
                            if not isinstance(item, dict):
                                continue
                            state = item.get("state")
                            if not isinstance(state, dict):
                                continue
                            plugin_id = item.get("id")
                            plugin_status = state.get("status")
                            last_plugin_rows.append(item)
                            if isinstance(plugin_id, str) and plugin_status == "active":
                                active.add(plugin_id)
                        info_status, info = request(base, password, "GET", "/api/info", timeout=1)
                        last_info = {"status": info_status, "version": info.get("version") if info_status == 200 and isinstance(info, dict) else None}
                        if config_matches and expected_plugins <= active and last_info["version"] == "2.3.2":
                            plugins = active
                            break
            except (OSError, TimeoutError, urllib.error.URLError) as error:
                transport_error = type(error).__name__
            time.sleep(0.1)
        if plugins is None:
            result["observations"].setdefault("readinessFailures", []).append({
                "boot": boot,
                "serverPID": process.pid,
                "serverExited": process.poll() is not None,
                "pluginListStatus": last_plugin_status,
                "pluginStates": sanitized_plugin_states(last_plugin_rows, [(str(project.parent), "[owned-root]"), (str(project), "[project]")]),
                "configStatus": last_config_status,
                "configPluginPaths": [sanitize_public_string(value, [(str(project.parent), "[owned-root]"), (str(project), "[project]")]) for value in last_config_plugins],
                "info": last_info,
                "transportError": transport_error,
                "sanitizedServerOutputTail": sanitized_server_log(
                    log_path,
                    password,
                    [(str(project.parent), "[owned-root]"), (str(project), "[project]")],
                ),
            })
            raise AssertionError("server did not report version 2.3.2 and both local plugins active before deadline")
        result["observations"].setdefault("readiness", []).append({
            "boot": boot,
            "configStatus": last_config_status,
            "configPluginPaths": [sanitize_public_string(value, [(str(project.parent), "[owned-root]"), (str(project), "[project]")]) for value in last_config_plugins],
            "pluginListStatus": last_plugin_status,
            "pluginStates": sanitized_plugin_states(last_plugin_rows, [(str(project.parent), "[owned-root]"), (str(project), "[project]")]),
            "info": last_info,
        })
        require(Path(env["OPENCODE_PTY_BIN"]).resolve() == daemon.resolve(), "native daemon path changed")
        return process, base
    except Exception:
        if process.poll() is None:
            stop_server(process, 15)
        raise


def stop_server(process, timeout):
    if process.poll() is None:
        process.terminate()
    try:
        return_code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3)
        raise AssertionError("server did not exit after bounded SIGTERM cleanup")
    return return_code


def stop_boot(process, boot, timeout, result):
    exit_code = stop_server(process, timeout)
    reaped = process.poll() is not None
    require(reaped, f"boot {boot} server PID remained after clean shutdown")
    result["cleanup"][f"boot{boot}_server_reaped"] = reaped
    result["observations"].setdefault("server_exit_codes", {})[f"boot{boot}"] = exit_code


def rpc(base, password, plugin, method, input_value, project):
    status, payload = request(
        base,
        password,
        "POST",
        f"/api/rpc/{plugin}/{method}",
        {"input": input_value, "location": {"directory": str(project)}},
    )
    require_status(status, 200, f"RPC {plugin}.{method}")
    require(isinstance(payload, dict) and "output" in payload, f"RPC {plugin}.{method} response omitted output")
    return payload["output"]


class WebSocket:
    def __init__(self, url, password, origin):
        parsed = urllib.parse.urlsplit(url)
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=15)
        self.sock.settimeout(15)
        key = base64.b64encode(os.urandom(16)).decode()
        auth = base64.b64encode(f"opencode:{password}".encode()).decode()
        target = urllib.parse.urlunsplit(("", "", parsed.path, parsed.query, ""))
        self.sock.sendall((
            f"GET {target} HTTP/1.1\r\nHost: {parsed.netloc}\r\nOrigin: {origin}\r\n"
            f"Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\nAuthorization: Basic {auth}\r\n\r\n"
        ).encode())
        response = bytearray()
        while b"\r\n\r\n" not in response:
            block = self.sock.recv(4096)
            require(block, "WebSocket handshake closed unexpectedly")
            response.extend(block)
        head, extra = response.split(b"\r\n\r\n", 1)
        require(head.split(b"\r\n", 1)[0].endswith(b" 101 Switching Protocols"), "WebSocket controller attachment was rejected")
        self.pending = bytearray(extra)

    def _read(self, count):
        while len(self.pending) < count:
            block = self.sock.recv(max(4096, count - len(self.pending)))
            require(block, "WebSocket closed before the expected attachment event")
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

    def close(self):
        try:
            self.send_frame(8, b"")
        except OSError:
            pass
        self.sock.close()


def assert_persisted_scan(actual, expected):
    require(actual == {"entries": [{"key": "persist", "value": expected}]}, "storage scan differed from the exact expected plugin-owned entry")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", required=True, type=Path)
    parser.add_argument("--daemon", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--build-label", required=True, choices=("published", "fork"))
    parser.add_argument("--plugin-package", type=Path, help="Pinned @opencode/plugin package directory")
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--cleanup-timeout", type=int, default=15)
    args = parser.parse_args()

    cli = args.cli.resolve()
    daemon = args.daemon.resolve()
    root = args.owned_root.resolve()
    result_path = args.result.resolve()
    result = {"task": "PE1.2 1-039", "checks": {}, "observations": {}, "cleanup": {}}
    servers = []
    terminal_ws = None
    terminal_pty_id = None
    terminal_base = None
    try:
        require(sys_platform_arm64(), "runner requires Linux ARM64")
        require(cli.is_file() and daemon.is_file(), "CLI and native daemon must be files")
        require(args.timeout > 0 and args.cleanup_timeout > 0, "timeouts must be positive")
        root.mkdir(parents=True, exist_ok=True)
        require(not any(root.iterdir()), "owned root must be fresh and empty")
        workspace = root / "project"
        home = root / "home"
        config = root / "config"
        xdg_config = home / ".config"
        xdg_data = root / "xdg-data"
        xdg_cache = root / "xdg-cache"
        xdg_state = root / "xdg-state"
        runtime = root / "runtime"
        temporary = root / "tmp"
        for path in (workspace, home, config, xdg_config, xdg_data, xdg_cache, xdg_state, runtime, temporary):
            path.mkdir(parents=True, exist_ok=True)

        plugins_dir = root / "plugins"
        plugins_dir.mkdir()
        plugin_a_fixture = Path(__file__).with_name("plugin-a.mjs").resolve()
        plugin_b_fixture = Path(__file__).with_name("plugin-b.mjs").resolve()
        plugin_a_dir = plugins_dir / "plugin-a"
        plugin_b_dir = plugins_dir / "plugin-b"
        plugin_a_dir.mkdir()
        plugin_b_dir.mkdir()
        plugin_a = plugin_a_dir / "index.mjs"
        plugin_b = plugin_b_dir / "index.mjs"
        shutil.copyfile(plugin_a_fixture, plugin_a)
        shutil.copyfile(plugin_b_fixture, plugin_b)
        for name, package_dir in (("native-effects-a", plugin_a_dir), ("native-effects-b", plugin_b_dir)):
            (package_dir / "package.json").write_text(json.dumps({
                "name": name,
                "version": "1.0.0",
                "type": "module",
                "exports": {".": "./index.mjs"},
            }))
        package_root = args.plugin_package.resolve() if args.plugin_package else None
        if package_root:
            require(package_root.is_dir(), "pinned plugin package directory does not exist")
            module_link = plugins_dir / "node_modules" / "@opencode" / "plugin"
            module_link.parent.mkdir(parents=True)
            module_link.symlink_to(package_root, target_is_directory=True)
        (config / "opencode.json").write_text(json.dumps({"plugins": [str(plugin_a_dir), str(plugin_b_dir)]}))

        password = "pe12-" + uuid.uuid4().hex
        env = {
            "PATH": os.environ.get("PATH", ""),
            "LANG": "C.UTF-8",
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_STATE_HOME": str(xdg_state),
            "XDG_RUNTIME_DIR": str(runtime),
            "TMPDIR": str(temporary),
            "OPENCODE_CONFIG_DIR": str(config),
            "OPENCODE_PASSWORD": password,
            "OPENCODE_PTY_BIN": str(daemon),
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "NO_COLOR": "1",
        }
        result["observations"]["artifacts"] = {
            "buildLabel": args.build_label,
            "cli": {"bytes": cli.stat().st_size, "sha256": sha256(cli)},
            "daemon": {"bytes": daemon.stat().st_size, "sha256": sha256(daemon)},
            "pluginA": {"bytes": plugin_a_fixture.stat().st_size, "sha256": sha256(plugin_a_fixture)},
            "pluginB": {"bytes": plugin_b_fixture.stat().st_size, "sha256": sha256(plugin_b_fixture)},
        }

        server, base = start_server(cli, daemon, workspace, env, password, {PLUGIN_A, PLUGIN_B}, {str(plugin_a_dir), str(plugin_b_dir)}, args.timeout, root / "server-1.log", 1, result)
        servers.append(server)
        result["observations"].setdefault("server_pids", []).append(server.pid)
        result["checks"]["boot1_plugins_active"] = "pass"
        require(rpc(base, password, PLUGIN_A, "get", {"key": "persist"}, workspace) == {"present": False}, "plugin A storage was not initially empty")
        require(rpc(base, password, PLUGIN_B, "get", {"key": "persist"}, workspace) == {"present": False}, "plugin B storage was not initially empty")
        rpc(base, password, PLUGIN_A, "set", {"key": "persist", "value": {"count": 1}}, workspace)
        rpc(base, password, PLUGIN_A, "set", {"key": "persist", "value": {"count": 2}}, workspace)
        rpc(base, password, PLUGIN_B, "set", {"key": "persist", "value": {"count": 9}}, workspace)
        require(rpc(base, password, PLUGIN_A, "get", {"key": "persist"}, workspace) == {"present": True, "value": {"count": 2}}, "plugin A get did not return the updated value")
        require(rpc(base, password, PLUGIN_B, "get", {"key": "persist"}, workspace) == {"present": True, "value": {"count": 9}}, "plugin B get did not return its independent value")
        assert_persisted_scan(rpc(base, password, PLUGIN_A, "scan", {"prefix": "persist", "limit": 10}, workspace), {"count": 2})
        assert_persisted_scan(rpc(base, password, PLUGIN_B, "scan", {"prefix": "persist", "limit": 10}, workspace), {"count": 9})
        result["checks"]["boot1_storage_isolated_and_scannable"] = "pass"
        first_pid = server.pid
        stop_boot(server, 1, args.cleanup_timeout, result)
        require(server.poll() is not None and server.pid == first_pid, "boot 1 server was not fully stopped before boot 2")

        server, base = start_server(cli, daemon, workspace, env, password, {PLUGIN_A, PLUGIN_B}, {str(plugin_a_dir), str(plugin_b_dir)}, args.timeout, root / "server-2.log", 2, result)
        servers.append(server)
        result["observations"]["server_pids"].append(server.pid)
        require(rpc(base, password, PLUGIN_A, "get", {"key": "persist"}, workspace) == {"present": True, "value": {"count": 2}}, "plugin A value did not survive restart")
        require(rpc(base, password, PLUGIN_B, "get", {"key": "persist"}, workspace) == {"present": True, "value": {"count": 9}}, "plugin B value did not survive restart")
        assert_persisted_scan(rpc(base, password, PLUGIN_A, "scan", {"prefix": "persist", "limit": 10}, workspace), {"count": 2})
        assert_persisted_scan(rpc(base, password, PLUGIN_B, "scan", {"prefix": "persist", "limit": 10}, workspace), {"count": 9})
        result["checks"]["boot2_persistence"] = "pass"
        rpc(base, password, PLUGIN_A, "remove", {"key": "persist"}, workspace)
        require(rpc(base, password, PLUGIN_A, "get", {"key": "persist"}, workspace) == {"present": False}, "plugin A remove did not clear its value")
        require(rpc(base, password, PLUGIN_A, "scan", {"prefix": "persist", "limit": 10}, workspace) == {"entries": []}, "plugin A scan was not empty after removal")
        result["checks"]["plugin_a_remove"] = "pass"
        second_pid = server.pid
        stop_boot(server, 2, args.cleanup_timeout, result)
        require(server.poll() is not None and server.pid == second_pid, "boot 2 server was not fully stopped before boot 3")

        server, base = start_server(cli, daemon, workspace, env, password, {PLUGIN_A, PLUGIN_B}, {str(plugin_a_dir), str(plugin_b_dir)}, args.timeout, root / "server-3.log", 3, result)
        servers.append(server)
        result["observations"]["server_pids"].append(server.pid)
        require(rpc(base, password, PLUGIN_A, "get", {"key": "persist"}, workspace) == {"present": False}, "plugin A value reappeared after restart")
        require(rpc(base, password, PLUGIN_A, "scan", {"prefix": "persist", "limit": 10}, workspace) == {"entries": []}, "plugin A scan was not empty after restart")
        require(rpc(base, password, PLUGIN_B, "get", {"key": "persist"}, workspace) == {"present": True, "value": {"count": 9}}, "plugin A removal changed plugin B storage")
        assert_persisted_scan(rpc(base, password, PLUGIN_B, "scan", {"prefix": "persist", "limit": 10}, workspace), {"count": 9})
        rpc(base, password, PLUGIN_B, "remove", {"key": "persist"}, workspace)
        require(rpc(base, password, PLUGIN_B, "get", {"key": "persist"}, workspace) == {"present": False}, "plugin B cleanup did not clear its value")
        require(rpc(base, password, PLUGIN_B, "scan", {"prefix": "persist", "limit": 10}, workspace) == {"entries": []}, "plugin B cleanup did not empty its scan")
        result["checks"]["boot3_removal_and_scope"] = "pass"
        result["checks"]["three_boots"] = "pass"

        status, session = request(base, password, "POST", "/api/session", {"location": {"directory": str(workspace)}})
        require_status(status, 200, "session create")
        require(isinstance(session, dict) and isinstance(session.get("data"), dict) and isinstance(session["data"].get("id"), str), "session create omitted data.id")
        session_id = session["data"]["id"]
        terminal_body = {
            "command": "/bin/sh",
            "args": ["-c", "printf '%s\\n' 'PE12_NATIVE_MARKER'; while IFS= read -r line; do :; done"],
            "cwd": str(workspace),
            "title": "PE12 terminal",
            "env": {},
            "size": {"cols": 80, "rows": 24},
        }
        status, created = request(base, password, "POST", f"/api/experimental/session/{session_id}/terminal", terminal_body)
        require_status(status, 200, "terminal create")
        require(isinstance(created, dict) and isinstance(created.get("data"), dict) and isinstance(created["data"].get("id"), str), "terminal create omitted data.id")
        pty_id = created["data"]["id"]
        terminal_pty_id = pty_id
        terminal_base = base
        result["observations"]["terminalDiagnostics"] = {"ptyID": pty_id, "attachment": None, "lastRead": None}

        token_status, token = request(
            base,
            password,
            "POST",
            f"/api/experimental/persistent-pty/{pty_id}/connect-token",
            headers={"x-opencode-ticket": "1", "Origin": base},
        )
        require_status(token_status, 200, "terminal connect token")
        require(isinstance(token, dict) and isinstance(token.get("data"), dict) and isinstance(token["data"].get("ticket"), str), "terminal connect token omitted data.ticket")
        attachment_id = "pe12-native-effects-controller"
        query = urllib.parse.urlencode({"ticket": token["data"]["ticket"], "cursor": "0", "role": "controller", "attachment_id": attachment_id})
        terminal_ws = WebSocket(base.replace("http://", "ws://", 1) + f"/api/experimental/persistent-pty/{pty_id}/connect?{query}", password, base)
        terminal_ws.sock.settimeout(min(10, args.timeout))
        events = []
        attached = None
        replay_complete = None
        attach_deadline = time.monotonic() + args.timeout
        while time.monotonic() < attach_deadline and replay_complete is None:
            opcode, payload = terminal_ws.frame()
            if opcode != 1:
                continue
            event = json.loads(payload)
            events.append(event)
            if event.get("type") == "attached":
                info = event.get("info") if isinstance(event.get("info"), dict) else {}
                attached = {
                    "type": "attached",
                    "attachmentID": event.get("attachmentID"),
                    "role": event.get("role"),
                    "ptyID": info.get("id"),
                }
                result["observations"]["terminalDiagnostics"]["attachment"] = attached
            if event.get("type") == "replay_complete":
                replay_complete = {"type": "replay_complete", "endOffsetPresent": "endOffset" in event}
        require(attached == {"type": "attached", "attachmentID": attachment_id, "role": "controller", "ptyID": pty_id}, "terminal controller attachment did not identify this PTY and role")
        require(replay_complete is not None and replay_complete["endOffsetPresent"], "terminal attachment omitted replay_complete endOffset")
        result["observations"]["terminalDiagnostics"]["replayComplete"] = replay_complete

        terminal = None
        terminal_deadline = time.monotonic() + args.timeout
        while time.monotonic() < terminal_deadline:
            value = rpc(base, password, PLUGIN_A, "readTerminal", {"sessionID": session_id, "lines": 24}, workspace)
            screen = value.get("screen") if isinstance(value, dict) else None
            screen_text = screen.get("text") if isinstance(screen, dict) else None
            if isinstance(value, dict) and isinstance(screen, dict):
                cursor = screen.get("cursor")
                result["observations"]["terminalDiagnostics"]["lastRead"] = {
                    "ptyID": value.get("ptyID"),
                    "title": value.get("title"),
                    "cwd": sanitize_public_string(value["cwd"], [(str(root), "[owned-root]")]) if isinstance(value.get("cwd"), str) else None,
                    "cols": screen.get("cols"),
                    "rows": screen.get("rows"),
                    "cursor": cursor if isinstance(cursor, dict) else None,
                    "markerObserved": isinstance(screen_text, str) and MARKER in screen_text,
                }
                if isinstance(screen_text, str) and MARKER in screen_text:
                    terminal = value
                    break
            time.sleep(0.1)
        require(terminal is not None, "controller attached but terminal read did not show the marker before deadline")
        screen = terminal["screen"]
        cursor = screen.get("cursor")
        require(terminal.get("ptyID") == pty_id, "terminal read returned the wrong PTY ID")
        require(terminal.get("title") == terminal_body["title"], "terminal read returned the wrong title")
        require(terminal.get("cwd") == str(workspace), "terminal read returned the wrong cwd")
        require(screen.get("cols") == 80 and screen.get("rows") == 24, "terminal read returned the wrong dimensions")
        require(isinstance(cursor, dict) and type(cursor.get("x")) is int and type(cursor.get("y")) is int, "terminal read omitted integer cursor coordinates")
        require(0 <= cursor["x"] <= 80 and 0 <= cursor["y"] <= 24, "terminal cursor was outside the requested dimensions")
        require(terminal.get("foregroundProcess") is None or isinstance(terminal.get("foregroundProcess"), str), "terminal foreground process had an unexpected value")
        result["observations"]["terminal"] = {
            "ptyID": pty_id,
            "title": terminal["title"],
            "cwd": sanitize_public_string(terminal["cwd"], [(str(root), "[owned-root]")]),
            "cols": screen["cols"],
            "rows": screen["rows"],
            "cursor": cursor,
            "markerObserved": MARKER in screen["text"],
            "foregroundProcessPresent": isinstance(terminal["foregroundProcess"], str),
        }
        terminal_ws.close()
        terminal_ws = None
        status, _ = request(base, password, "DELETE", f"/api/experimental/persistent-pty/{pty_id}")
        require_status(status, 204, "terminal delete")
        require(rpc(base, password, PLUGIN_A, "readTerminal", {"sessionID": session_id, "lines": 24}, workspace) is None, "terminal read did not return null after deletion")
        result["checks"]["native_terminal_read_and_delete"] = "pass"
        status, _ = request(base, password, "POST", "/api/experimental/persistent-pty/shutdown")
        require_status(status, 204, "native daemon shutdown")
        result["checks"]["native_daemon_shutdown"] = "pass"
        terminal_pty_id = None
        stop_boot(server, 3, args.cleanup_timeout, result)
        result["outcome"] = "pass"
    except Exception as error:
        result["outcome"] = "fail"
        result["failure"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        if terminal_ws is not None:
            terminal_ws.close()
            result["cleanup"]["terminal_controller_closed"] = True
        if terminal_pty_id and terminal_base:
            try:
                status, _ = request(terminal_base, password, "DELETE", f"/api/experimental/persistent-pty/{terminal_pty_id}")
                result["cleanup"]["terminal_delete_status"] = status
                shutdown_status, _ = request(terminal_base, password, "POST", "/api/experimental/persistent-pty/shutdown")
                result["cleanup"]["native_daemon_shutdown_status"] = shutdown_status
            except Exception as cleanup_error:
                result["cleanup"]["terminal_cleanup_error_type"] = type(cleanup_error).__name__
        for server in servers:
            if server.poll() is None:
                try:
                    stop_server(server, args.cleanup_timeout)
                except Exception:
                    result["cleanup"][f"pid_{server.pid}_reaped"] = server.poll() is not None
                    result["outcome"] = "fail"
            result["cleanup"][f"pid_{server.pid}_reaped"] = server.poll() is not None
        result_path.parent.mkdir(parents=True, exist_ok=True)
        result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0 if result.get("outcome") == "pass" else 1


def sys_platform_arm64():
    return platform.system() == "Linux" and platform.machine().lower() in ("aarch64", "arm64")


if __name__ == "__main__":
    raise SystemExit(main())
