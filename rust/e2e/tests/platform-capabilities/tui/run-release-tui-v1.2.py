#!/usr/bin/env python3
"""Public black-box smoke runner for a supplied released CLI binary."""

import argparse
import base64
import codecs
import hashlib
import importlib.metadata
import json
import os
import pty
import select
import socket
import struct
import subprocess
import sys
import termios
import time
import tty
import urllib.error
import urllib.request
from pathlib import Path


def find_workspace_footer(lines, workspace_path, root_prefix, workspace_name):
    for line in lines:
        if "commands" not in line:
            continue
        label = line.strip()
        for token in label.split():
            token = token.strip("|│")
            if token == workspace_path:
                return label, token
            if token.startswith("/") and root_prefix in token and token.endswith("/" + workspace_name):
                return label, token
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding")
    parser.add_argument("--binary")
    parser.add_argument("--owned-root")
    parser.add_argument("--matcher-self-check", action="store_true")
    args = parser.parse_args()

    if args.matcher_self_check:
        root_name = "opencode-loopback-case-pz85cj96"
        prefix = root_name[:len(root_name) - len(root_name.rsplit("-", 1)[-1]) + 3]
        workspace = "/tmp/" + root_name + "/workspace"
        cases = {
            "compact": " /…/opencode-loopback-case-pz8…/workspace  shift+tab agents  ctrl+p commands",
            "full": workspace + "  shift+tab agents  ctrl+p commands",
            "wrong_owner": " /…/opencode-loopback-case-xx4…/workspace  shift+tab agents  ctrl+p commands",
            "basename_only": " workspace  shift+tab agents  ctrl+p commands",
            "trailing_suffix": " /…/opencode-loopback-case-pz8…/workspace-extra  shift+tab agents  ctrl+p commands",
        }
        matched = {name: find_workspace_footer([row], workspace, prefix, "workspace") for name, row in cases.items()}
        if matched["compact"] != (cases["compact"].strip(), cases["compact"].split()[0]):
            return 1
        if matched["full"] != (cases["full"].strip(), workspace):
            return 1
        if any(matched[name] is not None for name in ("wrong_owner", "basename_only", "trailing_suffix")):
            return 1
        return 0
    if not args.binding or not args.binary or not args.owned_root:
        parser.error("--binding, --binary and --owned-root are required")

    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    result_path = root / "result.json"
    binding = json.loads(Path(args.binding).read_text(encoding="utf-8"))
    binary = Path(args.binary).resolve()
    secret = os.environ.get("OPENCODE_PASSWORD", "")
    state = {
        "tupleId": binding.get("tupleId"),
        "binary": {"path": str(binary), "sha256": None, "bytes": None},
        "stage": "binding",
        "passed": False,
        "failure": None,
        "phasesSeconds": {},
        "server": {"argv": None, "cwd": None, "pid": None, "reaped": False, "pidAbsentAfterReap": False, "exitCode": None, "signal": None, "forcedCleanup": False},
        "client": {"argv": None, "cwd": None, "pid": None, "reaped": False, "pidAbsentAfterReap": False, "exitCode": None, "signal": None, "forcedCleanup": False},
        "apiBefore": None,
        "apiAfter": None,
        "listenerRefused": False,
        "frame": None,
        "workspaceFooterLabel": None,
        "workspaceFooterToken": None,
        "rawPtySha256": None,
        "rawPtyBytes": 0,
        "stderr": {"server": "", "client": ""},
    }
    server = None
    client = None
    client_master = None
    server_stderr = bytearray()
    client_stderr = bytearray()
    raw_pty_hash = hashlib.sha256()
    raw_pty_count = 0
    started = time.monotonic()

    def safe_text(data):
        value = data.decode("utf-8", errors="replace")
        if secret:
            value = value.replace(secret, "[REDACTED]")
            value = value.replace(base64.b64encode(("opencode:" + secret).encode()).decode(), "[REDACTED]")
        return value[-12000:]

    def save():
        state["rawPtySha256"] = raw_pty_hash.hexdigest()
        state["rawPtyBytes"] = raw_pty_count
        state["stderr"]["server"] = safe_text(bytes(server_stderr))
        state["stderr"]["client"] = safe_text(bytes(client_stderr))
        state["elapsedSeconds"] = round(time.monotonic() - started, 3)
        data = json.dumps(state, ensure_ascii=False, indent=2).encode("utf-8")
        result_path.write_bytes(data[:500000])

    def fail(stage, message):
        state["stage"] = stage
        state["failure"] = message
        raise RuntimeError(message)

    def api_info(url):
        auth = base64.b64encode(("opencode:" + secret).encode()).decode("ascii")
        request = urllib.request.Request(url.rstrip("/") + "/api/info", headers={"Authorization": "Basic " + auth})
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def pid_is_absent(pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        return False

    try:
        expected = binding["binary"]
        if not secret:
            fail("binding", "OPENCODE_PASSWORD is missing")
        if not binary.is_file() or str(Path(expected["path"]).resolve()) != str(binary):
            fail("binding", "binary path does not match binding")
        content = binary.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        state["binary"].update({"sha256": digest, "bytes": len(content)})
        if digest != expected["sha256"] or len(content) != expected["bytes"]:
            fail("binding", "binary identity does not match binding")
        terminal_deps = Path(binding["terminalDeps"])
        if not terminal_deps.is_absolute():
            fail("binding", "terminalDeps must be absolute")
        sys.path.insert(0, str(terminal_deps))
        if importlib.metadata.version("pyte") != "0.8.2" or importlib.metadata.version("wcwidth") != "0.9.4":
            fail("binding", "terminal dependency versions do not match contract")
        import pyte

        workspace = root / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        discriminator = root.name.rsplit("-", 1)[-1]
        if len(discriminator) < 3:
            fail("binding", "owned-root basename has fewer than three discriminator characters")
        root_prefix = root.name[:len(root.name) - len(discriminator) + 3]
        for name in ("home", "config", "data", "cache", "state"):
            (root / name).mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env.update({
            "HOME": str(root / "home"),
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "XDG_STATE_HOME": str(root / "state"),
            "OPENCODE_PASSWORD": secret,
        })

        state["stage"] = "server_startup"
        phase = time.monotonic()
        server_argv = [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"]
        server = subprocess.Popen(
            server_argv,
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            bufsize=0, start_new_session=True,
        )
        state["server"].update({"argv": server_argv, "cwd": str(workspace), "pid": server.pid})
        readiness = bytearray()
        selector = select.poll()
        selector.register(server.stdout, select.POLLIN | select.POLLHUP | select.POLLERR)
        selector.register(server.stderr, select.POLLIN | select.POLLHUP | select.POLLERR)
        ready = None
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and server.poll() is None and ready is None:
            for fd, _ in selector.poll(200):
                stream = server.stdout if fd == server.stdout.fileno() else server.stderr
                chunk = os.read(fd, 8192)
                if stream is server.stderr:
                    server_stderr.extend(chunk)
                    del server_stderr[:-24000]
                    continue
                readiness.extend(chunk)
                while b"\n" in readiness:
                    line, _, tail = readiness.partition(b"\n")
                    readiness = bytearray(tail)
                    try:
                        item = json.loads(line.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                    if isinstance(item, dict) and isinstance(item.get("url"), str):
                        ready = item
                        break
        if ready is None:
            fail("server_startup", "no JSON readiness record within 30 seconds")
        url = ready["url"]
        from urllib.parse import urlparse
        parsed = urlparse(url)
        if parsed.hostname not in ("127.0.0.1", "localhost", "::1") or not parsed.port:
            fail("server_startup", "readiness URL is not a loopback endpoint")
        if ready.get("hostname") not in (None, "127.0.0.1", "localhost", "::1"):
            fail("server_startup", "readiness hostname is not loopback")
        state["phasesSeconds"]["serverStartup"] = round(time.monotonic() - phase, 3)
        status, info = api_info(url)
        state["apiBefore"] = {"status": status, "version": info.get("version"), "pid": info.get("pid")}
        if status != 200 or info.get("version") != "2.0.16" or info.get("pid") != server.pid:
            fail("api_before", "authenticated /api/info did not identify the expected backend")

        state["stage"] = "client_render"
        phase = time.monotonic()
        master, slave = pty.openpty()
        client_master = master
        tty.setraw(slave)
        fcntl = __import__("fcntl")
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 120, 0, 0))
        client_argv = [str(binary), "--server", url, str(workspace)]
        client = subprocess.Popen(
            client_argv, cwd=workspace, env={**env, "TERM": "xterm-256color"},
            stdin=slave, stdout=slave, stderr=subprocess.PIPE, bufsize=0, close_fds=True, start_new_session=True,
        )
        state["client"].update({"argv": client_argv, "cwd": str(workspace), "pid": client.pid})
        os.close(slave)
        screen = pyte.Screen(120, 30)
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        pending = bytearray()
        frame = None
        workspace_footer = None
        output_deadline = time.monotonic() + 90
        queries = ((b"\x1b[6n", b"\x1b[1;1R"), (b"\x1b[0c", b"\x1b[?1;2c"), (b"\x1b[c", b"\x1b[?1;2c"))
        while time.monotonic() < output_deadline and client.poll() is None:
            readable, _, _ = select.select([master, client.stderr], [], [], 0.2)
            if not readable:
                continue
            if client.stderr in readable:
                try:
                    client_stderr.extend(os.read(client.stderr.fileno(), 8192))
                    del client_stderr[:-24000]
                except OSError:
                    pass
                readable.remove(client.stderr)
            if master not in readable:
                continue
            try:
                chunk = os.read(master, 65536)
            except OSError:
                break
            if not chunk:
                break
            raw_pty_hash.update(chunk)
            raw_pty_count += len(chunk)
            pending.extend(chunk)
            for query, response in queries:
                if query in pending:
                    os.write(master, response)
                    pending = pending.replace(query, b"")
            stream.feed(decoder.decode(chunk))
            frame = "\n".join(screen.display)
            workspace_footer = find_workspace_footer(screen.display, str(workspace), root_prefix, workspace.name)
            if "Ask anything…" in frame and "commands" in frame and workspace_footer is not None:
                break
        state["frame"] = frame
        state["workspaceFooterLabel"] = workspace_footer[0] if workspace_footer else None
        state["workspaceFooterToken"] = workspace_footer[1] if workspace_footer else None
        state["phasesSeconds"]["render"] = round(time.monotonic() - phase, 3)
        if not frame or "Ask anything…" not in frame or "commands" not in frame or workspace_footer is None:
            fail("client_render", "required initial TUI content was not rendered")
        os.write(master, b"\x18")
        time.sleep(0.2)
        os.write(master, b"q")
        try:
            client.wait(timeout=15)
        except subprocess.TimeoutExpired:
            fail("client_quit", "client did not exit naturally within 15 seconds")
        state["client"].update({"exitCode": client.returncode, "signal": -client.returncode if client.returncode < 0 else None})
        if client.returncode != 0:
            fail("client_quit", "client did not exit naturally with status 0")
        state["phasesSeconds"]["clientQuit"] = round(time.monotonic() - phase, 3)
        status_after, info_after = api_info(url)
        state["apiAfter"] = {"status": status_after, "version": info_after.get("version"), "pid": info_after.get("pid")}
        if status_after != 200 or info_after.get("version") != "2.0.16" or info_after.get("pid") != server.pid:
            fail("api_after", "backend identity changed after client exit")

        state["stage"] = "server_eof"
        phase = time.monotonic()
        server.stdin.close()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            fail("server_eof", "server did not exit naturally after stdin EOF")
        state["server"].update({"exitCode": server.returncode, "signal": -server.returncode if server.returncode < 0 else None})
        if server.returncode != 0:
            fail("server_eof", "server did not exit naturally with status 0")
        state["phasesSeconds"]["serverEof"] = round(time.monotonic() - phase, 3)
        try:
            with socket.create_connection((parsed.hostname, parsed.port), timeout=1):
                state["listenerRefused"] = False
        except ConnectionRefusedError:
            state["listenerRefused"] = True
        if not state["listenerRefused"]:
            fail("listener_check", "loopback listener accepted a connection after server exit")
        state["stage"] = "complete"
        state["passed"] = True
    except Exception as exc:
        if state["failure"] is None:
            state["failure"] = safe_text(str(exc).encode("utf-8", errors="replace"))
    finally:
        for proc, kind in ((client, "client"), (server, "server")):
            if proc is None:
                continue
            code = proc.poll()
            if code is None:
                state[kind]["forcedCleanup"] = True
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                state["passed"] = False
                if state["failure"] is None:
                    state["failure"] = kind + " required forced cleanup"
            state[kind]["exitCode"] = proc.returncode
            state[kind]["signal"] = -proc.returncode if proc.returncode is not None and proc.returncode < 0 else None
            state[kind]["reaped"] = proc.returncode is not None
            state[kind]["pidAbsentAfterReap"] = proc.returncode is not None and pid_is_absent(proc.pid)
        if client is not None and client.stderr is not None:
            client.stderr.close()
        if client_master is not None:
            try:
                os.set_blocking(client_master, False)
                drain_deadline = time.monotonic() + 0.2
                while time.monotonic() < drain_deadline and select.select([client_master], [], [], 0.02)[0]:
                    chunk = os.read(client_master, 65536)
                    if not chunk:
                        break
                    raw_pty_hash.update(chunk)
                    raw_pty_count += len(chunk)
            except OSError:
                pass
            finally:
                os.close(client_master)
        save()

    return 0 if state["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
