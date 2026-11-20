#!/usr/bin/env python3
"""Public end-to-end qualification for persistent PTY daemon restart."""

import argparse
import hashlib
import json
import os
import platform
import select
import socket
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import run as adapter


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def receive_json(ws):
    opcode, payload = ws.frame()
    require(opcode == 1, "expected a JSON WebSocket frame")
    return json.loads(payload)


def connect_terminal(base, password, ticket, pty_id, cursor):
    path = f"/api/experimental/persistent-pty/{pty_id}/connect?" + urllib.parse.urlencode(
        {"ticket": ticket, "cursor": cursor, "role": "controller", "attachment_id": f"restart-{cursor}"}
    )
    return adapter.WebSocket(base.replace("http://", "ws://", 1) + path, password)


def attach(base, password, pty_id, cursor):
    status, value = adapter.request(
        base,
        password,
        "POST",
        f"/api/experimental/persistent-pty/{pty_id}/connect-token",
        headers={"x-opencode-ticket": "1"},
        expected=200,
    )
    require(status == 200 and isinstance(value, dict), "connect-token response was not an object")
    ticket = value.get("data", {}).get("ticket")
    require(isinstance(ticket, str) and ticket, "connect-token response omitted data.ticket")
    return connect_terminal(base, password, ticket, pty_id, cursor)


def drain_replay(ws):
    binary = bytearray()
    attached = None
    while True:
        opcode, payload = ws.frame()
        if opcode == 2:
            binary.extend(payload)
            continue
        require(opcode == 1, "unexpected WebSocket frame during replay")
        event = json.loads(payload)
        if event.get("type") == "attached":
            attached = event
            continue
        if event.get("type") == "replay_complete":
            return attached, bytes(binary), event


def read_ready(server, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        require(server.poll() is None, "server exited before readiness")
        readable, _, _ = select.select([server.stdout], [], [], 0.1)
        if readable:
            return json.loads(server.stdout.readline())
    raise TimeoutError("timed out waiting for server readiness JSON")


def start_server(binary, workspace, password, daemon_path, runtime_dir, handoff=None):
    env = os.environ.copy()
    env.update(
        {
            "OPENCODE_PASSWORD": password,
            "OPENCODE_PTY_BIN": str(daemon_path),
            "OPENCODE_PTY_RUNTIME_DIR": str(runtime_dir),
        }
    )
    if handoff is not None:
        env["OPENCODE_PTY_HANDOFF"] = json.dumps(handoff, separators=(",", ":"))
    return subprocess.Popen(
        [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
        cwd=workspace,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )


def stop_server(server, expected_code):
    if server.poll() is None and server.stdin:
        server.stdin.close()
    try:
        return_code = server.wait(timeout=12)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=3)
        raise AssertionError("server did not stop within the bounded cleanup period")
    require(return_code == expected_code, f"server exit status was {return_code}, expected {expected_code}")
    return return_code


def refused(base):
    parsed = urllib.parse.urlsplit(base)
    try:
        with socket.create_connection((parsed.hostname, parsed.port), timeout=1):
            return False
    except ConnectionRefusedError:
        return True
    except OSError:
        return False


def daemon_identity(binary):
    expected = str(binary.resolve())
    identities = set()
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            executable = os.readlink(entry / "exe")
        except OSError:
            continue
        if executable == expected:
            identities.add((int(entry.name), executable))
    return identities


def daemon_listener_inodes(identities):
    pids = {str(pid) for pid, _ in identities}
    owned = set()
    for pid in pids:
        try:
            for fd in (Path("/proc") / pid / "fd").iterdir():
                try:
                    target = os.readlink(fd)
                except OSError:
                    continue
                if target.startswith("socket:[") and target.endswith("]"):
                    owned.add(target[8:-1])
        except OSError:
            continue
    listeners = set()
    try:
        rows = Path("/proc/net/unix").read_text().splitlines()[1:]
    except OSError:
        return listeners
    for row in rows:
        fields = row.split()
        if len(fields) >= 7 and int(fields[3], 16) & 0x10000 and fields[6] in owned:
            listeners.add(fields[6])
    return listeners


def all_listener_inodes():
    try:
        rows = Path("/proc/net/unix").read_text().splitlines()[1:]
    except OSError:
        return set()
    return {
        fields[6]
        for row in rows
        if len(fields := row.split()) >= 7 and int(fields[3], 16) & 0x10000
    }


def wait_process_gone(pid, timeout):
    require(type(pid) is int and pid > 0, "terminal PID was not a positive integer")
    proc_path = Path("/proc") / str(pid)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            if not proc_path.exists():
                return {"pid": pid, "killProcessLookupError": True, "procAbsent": True}
        time.sleep(0.1)
    raise AssertionError("terminal child process remained observable after bounded wait")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    binding = json.loads(args.binding.read_text())
    result = {
        "task": binding["task"],
        "story": binding["story"],
        "attempt": binding["attempt"],
        "checks": {},
        "observations": {},
    }
    args.owned_root.mkdir(parents=True, exist_ok=True)
    workspace = args.owned_root / "workspace"
    workspace.mkdir(exist_ok=True)
    runtime_dir = args.owned_root / "pty-runtime"
    runtime_dir.mkdir(exist_ok=True)
    password = "private-" + os.urandom(16).hex()
    servers = []
    listeners_before = set()
    daemon_before = set()
    initial_ws = None
    replay_ws = None
    split_ws = None
    phase = "binding"
    try:
        require(sys.platform == "linux" and platform.machine().lower() in ("aarch64", "arm64"), "runner requires Linux ARM64")
        require(binding["version"] == "2.0.16" and binding["daemon"]["packageVersion"] == "0.1.13", "binding versions differ from B01 contract")
        for name, path in (("binary", args.binary), ("daemon", Path(binding["daemon"]["path"]))):
            expected = binding[name]
            raw = path.read_bytes()
            require(len(raw) == expected["bytes"], f"{name} byte count differs from binding")
            digest = hashlib.sha256(raw).hexdigest()
            require(digest == expected["sha256"], f"{name} SHA-256 differs from binding")
            result["observations"][name] = {"bytes": len(raw), "sha256": digest}
        result["checks"]["PR01_binding"] = "pass"

        phase = "initial_server"
        script = "stty -echo -opost; printf 'PR_BEGIN\\n'; head -c 65536 /dev/zero | tr '\\000' X; printf '\\nPR_END\\n'; IFS= read -r first || exit 10; [ \"$first\" = PR_FIRST ] || exit 11; printf 'PR_ACK\\n'; IFS= read -r finish || exit 12; [ \"$finish\" = PR_EXIT ] || exit 13; exit 7"
        server = start_server(args.binary.resolve(), workspace, password, Path(binding["daemon"]["path"]), runtime_dir)
        servers.append(server)
        ready = read_ready(server, binding["requestTimeoutSeconds"])
        base = ready["url"].rstrip("/")
        require(urllib.parse.urlsplit(base).hostname == "127.0.0.1", "readiness URL was not loopback")
        info_status, info = adapter.request(base, password, "GET", "/api/info", expected=200)
        require(info_status == 200 and info["version"] == "2.0.16", "server info version differed from B01")
        result["observations"]["info"] = {"status": info_status, "version": info["version"]}

        phase = "create_and_capture"
        session_id = "ses_m042r03_test"
        create_status, created = adapter.request(
            base,
            password,
            "POST",
            f"/api/experimental/session/{session_id}/terminal",
            body={
                "command": "/bin/sh",
                "args": ["-c", script],
                "cwd": str(workspace),
                "title": "restart fixture",
                "env": {},
                "size": {"rows": 24, "cols": 80},
            },
            expected=200,
        )
        data = created["data"]
        pty_id = data["id"]
        attached_pid = data["pid"]
        require(type(attached_pid) is int and attached_pid > 0, "created PTY PID was not a positive integer")
        require(data["sessionID"] == session_id and data["status"] == "running", "created PTY did not match requested session/running state")
        result["observations"]["create"] = {"status": create_status, "ptyID": pty_id, "ptyPID": attached_pid}

        initial_ws = attach(base, password, pty_id, 0)
        attached, pre_restart_bytes, replay_complete = drain_replay(initial_ws)
        require(attached is not None, "initial attachment event was missing")
        pre_offset = replay_complete["endOffset"]
        require(pre_offset == len(pre_restart_bytes), "pre-restart byte boundary did not match replay bytes")
        require(pre_restart_bytes == b"PR_BEGIN\n" + b"X" * 65536 + b"\nPR_END\n", "pre-restart terminal bytes differed from the deterministic fixture")
        initial_ws.close()
        initial_ws = None
        result["observations"]["preRestart"] = {
            "endOffset": pre_offset,
            "bytes": len(pre_restart_bytes),
            "sha256": hashlib.sha256(pre_restart_bytes).hexdigest(),
        }
        result["checks"]["PR02_persistent_handoff"] = "pending"

        phase = "handoff"
        daemon_path = Path(binding["daemon"]["path"])
        daemon_before = daemon_identity(daemon_path)
        listeners_before = daemon_listener_inodes(daemon_before)
        require(daemon_before and listeners_before, "verified daemon process/listener was not observable before handoff")
        handoff_status, handoff_payload = adapter.request(
            base, password, "POST", "/api/experimental/persistent-pty/handoff", expected=200
        )
        handoff = handoff_payload["handoff"]
        require(all(handoff.get(key) for key in ("directory", "instanceID", "ticket", "expiresAt")), "handoff response omitted required fields")
        result["observations"]["handoff"] = {"status": handoff_status, "received": True}
        stop_server(server, 0)
        require(refused(base), "old server endpoint did not refuse TCP connections after natural exit")
        daemon_handoff = daemon_identity(daemon_path)
        listeners_handoff = daemon_listener_inodes(daemon_handoff)
        require(daemon_handoff == daemon_before, "verified daemon executable/PID changed after old backend EOF")
        require(listeners_before & listeners_handoff, "no daemon listening socket inode survived old backend EOF")

        phase = "restart_and_replay"
        replacement = start_server(args.binary.resolve(), workspace, password, daemon_path, runtime_dir, handoff)
        servers.append(replacement)
        ready2 = read_ready(replacement, binding["requestTimeoutSeconds"])
        base2 = ready2["url"].rstrip("/")
        get_status, revived = adapter.request(base2, password, "GET", f"/api/experimental/persistent-pty/{pty_id}", expected=200)
        require(revived["data"]["id"] == pty_id and revived["data"]["pid"] == attached_pid, "restarted PTY identity or PID changed")
        daemon_after = daemon_identity(daemon_path)
        listeners_after = daemon_listener_inodes(daemon_after)
        require(daemon_after == daemon_before, "verified daemon executable/PID changed across restart")
        require(listeners_before & listeners_after, "no daemon listening socket inode survived restart")
        result["observations"]["restart"] = {"status": get_status, "samePtyID": True, "samePtyPID": True, "sameDaemonIdentity": True}
        result["checks"]["PR02_persistent_handoff"] = "pass"

        replay_ws = attach(base2, password, pty_id, 0)
        attached2, replay_bytes, replay_end = drain_replay(replay_ws)
        require(attached2 is not None and attached2.get("info", {}).get("id") == pty_id, "restarted attachment identity was wrong")
        require(attached2["info"].get("pid") == attached_pid, "restarted attachment PTY PID was wrong")
        require(replay_end["endOffset"] == pre_offset and replay_bytes == pre_restart_bytes, "restart replay differed from pre-restart bytes/offset")
        replay_ws.close()
        replay_ws = None
        result["observations"]["fullReplay"] = {"requestedOffset": 0, "endOffset": replay_end["endOffset"], "bytes": len(replay_bytes), "sha256": hashlib.sha256(replay_bytes).hexdigest()}

        split_offset = len(b"PR_BEGIN\n") + 32768
        split_ws = attach(base2, password, pty_id, split_offset)
        attached_split, suffix, split_end = drain_replay(split_ws)
        expected_suffix = pre_restart_bytes[split_offset:]
        replay_info = attached_split.get("replay", {}) if attached_split else {}
        result["observations"]["splitReplay"] = {
            "requestedOffset": replay_info.get("requestedOffset"),
            "availableOffset": replay_info.get("availableOffset"),
            "endOffset": replay_info.get("endOffset"),
            "truncated": replay_info.get("truncated"),
            "bytes": len(suffix),
            "sha256": hashlib.sha256(suffix).hexdigest(),
        }
        require(replay_info.get("requestedOffset") == split_offset, "split replay reported the wrong requested offset")
        available_offset = replay_info.get("availableOffset")
        require(type(available_offset) is int and 0 <= available_offset <= split_offset, "split replay available offset was outside the retained prefix")
        require(replay_info.get("truncated") is False, "split replay was unexpectedly truncated")
        require(replay_info.get("endOffset") == pre_offset and split_end["endOffset"] == pre_offset, "split replay end offset was wrong")
        require(suffix == expected_suffix, "split replay bytes were not the exact expected suffix")
        split_ws.send_binary(b"PR_FIRST\n")
        live = bytearray()
        while b"PR_ACK\n" not in live:
            opcode, payload = split_ws.frame()
            if opcode == 2:
                live.extend(payload)
                continue
            require(opcode == 1, "unexpected WebSocket frame while waiting for live terminal output")
            json.loads(payload)
        require(bytes(live) == b"PR_ACK\n", "live input ACK bytes differed")
        split_ws.send_binary(b"PR_EXIT\n")
        exit_event = None
        while exit_event is None:
            opcode, payload = split_ws.frame()
            if opcode == 1:
                candidate = json.loads(payload)
                if candidate.get("type") == "exited":
                    exit_event = candidate
        require(exit_event.get("type") == "exited" and exit_event.get("exitCode") == 7, "attached PTY did not report exited with code 7")
        split_ws.close()
        split_ws = None
        def attached_exit_removed():
            current_status, _ = adapter.request(base2, password, "GET", f"/api/experimental/persistent-pty/{pty_id}")
            current_list_status, current_listing = adapter.request(base2, password, "GET", f"/api/experimental/session/{session_id}/terminal")
            return current_status == 404 and current_list_status == 200 and isinstance(current_listing, dict) and all(item["id"] != pty_id for item in current_listing["data"])

        adapter.wait_until(attached_exit_removed, 8, "attached exited PTY removal")
        attached_process_gone = wait_process_gone(attached_pid, 8)
        gone_status, list_status = 404, 200
        result["observations"]["attachedExit"] = {"exitCode": 7, "getStatus": gone_status, "listStatus": list_status, "processGone": attached_process_gone}
        result["checks"]["PR03_replay_and_live_input"] = "pass"
        result["checks"]["PR04_attached_exit"] = "pass"

        phase = "exit_lifetimes"
        unattended_script = "sleep 0.2; exit 9"
        _, unattended = adapter.request(
            base2,
            password,
            "POST",
            f"/api/experimental/session/{session_id}/terminal",
            body={"command": "/bin/sh", "args": ["-c", unattended_script], "cwd": str(workspace), "title": "unattended exit", "env": {}, "size": {"rows": 24, "cols": 80}},
            expected=200,
        )
        unattended_id = unattended["data"]["id"]
        unattended_pid = unattended["data"]["pid"]
        require(type(unattended_pid) is int and unattended_pid > 0, "created unattended PTY PID was not a positive integer")
        exited = adapter.wait_until(
            lambda: (lambda response: response[1]["data"] if response[0] == 200 and response[1]["data"].get("status") == "exited" else None)(
                adapter.request(base2, password, "GET", f"/api/experimental/persistent-pty/{unattended_id}")
            ),
            8,
            "unattended PTY exit",
        )
        require(exited.get("exitCode") == 9, "unattended PTY exit code was not retained as 9")
        _, listing2 = adapter.request(base2, password, "GET", f"/api/experimental/session/{session_id}/terminal", expected=200)
        require(any(item["id"] == unattended_id and item.get("status") == "exited" and item.get("exitCode") == 9 for item in listing2["data"]), "unattended exited PTY was not retained in session list")
        unattended_process_gone = wait_process_gone(unattended_pid, 8)
        delete_status, _ = adapter.request(base2, password, "DELETE", f"/api/experimental/persistent-pty/{unattended_id}", expected=204)
        after_delete, _ = adapter.request(base2, password, "GET", f"/api/experimental/persistent-pty/{unattended_id}")
        require(after_delete == 404, "deleted unattended PTY remained addressable")
        result["observations"]["unattendedExit"] = {"exitCode": 9, "deleteStatus": delete_status, "getAfterDelete": after_delete, "processGone": unattended_process_gone}
        result["checks"]["PR04_unattended_exit"] = "pass"

        phase = "cleanup"
        stop_server(replacement, 0)
        require(refused(base2), "replacement server endpoint did not refuse TCP connections after natural exit")
        adapter.wait_until(lambda: not daemon_identity(daemon_path), 8, "daemon process cleanup")
        require(not listeners_before & all_listener_inodes(), "a previously sampled daemon listening socket remained after replacement server exit")
        result["observations"]["cleanup"] = {"replacementExit": 0, "connectionRefused": True, "daemonPIDsRemaining": 0, "daemonSocketsRemaining": 0}
        result["checks"]["PR05_cleanup"] = "pass"
    except Exception as error:
        result["failure"] = {"phase": phase, "type": type(error).__name__, "message": "details omitted to protect private credentials"}
    finally:
        for ws in (initial_ws, replay_ws, split_ws):
            if ws:
                ws.close()
        for server in servers:
            if server.poll() is None:
                try:
                    stop_server(server, 0)
                except Exception:
                    pass
        result_path = args.owned_root / "result.json"
        result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 1 if "failure" in result else 0


if __name__ == "__main__":
    raise SystemExit(main())
