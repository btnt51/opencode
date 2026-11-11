import base64
import codecs
import json
import os
import pty
import select
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import fcntl
import termios
from pathlib import Path

import pyte


class RootPermissionTests(unittest.TestCase):
    """Public black-box checks for root permission modes (ROOTI01–04)."""

    def test_root_permission_modes(self):
        root = Path(tempfile.mkdtemp(prefix="op-root-permission-"))
        artifacts = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"])
        artifacts.mkdir(parents=True, exist_ok=True)
        case = self.id().replace(".", "_")
        evidence = {"case": self.id(), "observations": {}, "missing_observations": []}
        cwd = root / "cwd"
        home = root / "home"
        tmp = root / "tmp"
        config = root / "config"
        xdg = root / "xdg"
        for path in (cwd, home, tmp, config, xdg):
            path.mkdir(parents=True, exist_ok=True)
        for name in ("config", "data", "state", "cache"):
            (xdg / name).mkdir(parents=True, exist_ok=True)
        password = "rooti-" + os.urandom(18).hex()
        token = base64.b64encode(f"opencode:{password}".encode()).decode()
        prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        env = {
            "HOME": os.environ["HOME"], "PATH": os.environ["PATH"],
            "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC", "TERM": "xterm-256color",
            "TMPDIR": str(tmp), "OPENCODE_TEST_HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg / "config"), "XDG_DATA_HOME": str(xdg / "data"),
            "XDG_STATE_HOME": str(xdg / "state"), "XDG_CACHE_HOME": str(xdg / "cache"),
            "OPENCODE_CONFIG_DIR": str(config), "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "OPENCODE_DISABLE_MODELS_FETCH": "1", "OPENCODE_PASSWORD": password,
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        }
        server = None
        client = None
        sse_response = None
        sse_thread = None
        sse_stop = threading.Event()
        sse_events = []
        sse_bytes = bytearray()
        sse_lifecycle = {"connect_started_monotonic": None, "connected_monotonic": None, "disconnected_monotonic": None, "failure": None}
        failures = []
        frames = {}
        phase_names = ("default", "auto", "yolo", "dangerously_skip")

        def save():
            (artifacts / f"{case}-evidence.json").write_text(json.dumps(evidence, indent=2, sort_keys=True))

        def raw(name, data):
            path = artifacts / f"{case}-{name}"
            path.write_bytes(data if isinstance(data, bytes) else str(data).encode())
            return str(path)

        def run_command(label, argv, timeout):
            started_at = time.monotonic()
            observation = {"argv": argv, "start_monotonic": started_at, "timeout_seconds": timeout}
            evidence["observations"][label] = observation
            save()
            try:
                result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
                observation.update({"exit_code": result.returncode, "signal": -result.returncode if result.returncode < 0 else None,
                    "elapsed_seconds": round(time.monotonic() - started_at, 3), "timed_out": False})
                stdout, stderr = result.stdout, result.stderr
            except subprocess.TimeoutExpired as exc:
                stdout = exc.stdout or b""
                stderr = exc.stderr or b""
                observation.update({"exit_code": None, "signal": None, "elapsed_seconds": round(time.monotonic() - started_at, 3),
                    "timed_out": True, "exception": "TimeoutExpired"})
            except OSError as exc:
                stdout, stderr = b"", b""
                observation.update({"exit_code": None, "signal": None, "elapsed_seconds": round(time.monotonic() - started_at, 3),
                    "timed_out": False, "exception": type(exc).__name__, "error": str(exc)})
            observation["stdout_file"] = raw(f"{label}.stdout", stdout)
            observation["stderr_file"] = raw(f"{label}.stderr", stderr)
            observation["stdout"] = stdout.decode("utf-8", "replace")
            observation["stderr"] = stderr.decode("utf-8", "replace")
            save()
            return observation

        def request(label, method, path, body=None, activation=False, expected_status=200):
            url = base_url + path
            data = None if body is None else json.dumps(body).encode()
            req = urllib.request.Request(url, data=data, method=method, headers={
                "Authorization": "Basic " + token,
                **({"Content-Type": "application/json"} if data is not None else {}),
            })
            attempts = []
            limit = 5 if activation else 1
            for attempt in range(limit):
                started = time.monotonic()
                try:
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        status, payload = resp.status, resp.read()
                except urllib.error.HTTPError as exc:
                    status, payload = exc.code, exc.read()
                except Exception as exc:
                    attempts.append({"status": None, "error": str(exc), "elapsed": round(time.monotonic()-started, 3)})
                    break
                item = {"status": status, "body": payload.decode("utf-8", "replace"), "elapsed": round(time.monotonic()-started, 3)}
                attempts.append(item)
                retry = activation and status == 503 and attempt < limit - 1 and _retryable(payload)
                if not retry:
                    evidence["observations"][label] = {"url": url, "method": method, "attempts": attempts}
                    raw(f"{label}.json", json.dumps(attempts, indent=2))
                    save()
                    if status != expected_status:
                        raise AssertionError(f"{label}: expected HTTP {expected_status}, got {status}")
                    return json.loads(payload) if payload else None
                time.sleep(0.2)
            evidence["observations"][label] = {"url": url, "method": method, "attempts": attempts}
            save()
            raise AssertionError(f"{label}: integration activation did not succeed")

        def _retryable(payload):
            try:
                body = json.loads(payload)
                return isinstance(body, dict) and body.get("code") in ("service_starting", "service_stopping")
            except (ValueError, TypeError):
                return False

        def api_info(label):
            result = request(label, "GET", "/api/info")
            evidence["observations"][label]["identity"] = {"version": result.get("version"), "pid": result.get("pid"), "urls": result.get("urls")}
            save()
            self.assertEqual(result.get("version"), "local")
            self.assertIsInstance(result.get("pid"), int)
            self.assertGreater(result["pid"], 0)
            self.assertIn(base_url, result.get("urls", []))
            return result["pid"]

        def sse_reader():
            try:
                while not sse_stop.is_set():
                    line = sse_response.readline()
                    if not line:
                        break
                    sse_bytes.extend(line)
                    if line.startswith(b"data:"):
                        try:
                            event = json.loads(line[5:].strip())
                            sse_events.append(event)
                            if event.get("type") == "server.connected":
                                sse_lifecycle["connected_monotonic"] = time.monotonic()
                        except ValueError:
                            failures.append("invalid SSE JSON event")
            except Exception as exc:
                sse_lifecycle["failure"] = str(exc)
                if not sse_stop.is_set():
                    failures.append(f"SSE read failed: {exc}")
            finally:
                sse_lifecycle["disconnected_monotonic"] = time.monotonic()

        try:
            fixture_bunfig = Path(runtime["bunfig_path"]).read_bytes()
            fixture_tsconfig = Path(runtime["tsconfig_path"]).read_bytes()
            self.assertEqual(__import__("hashlib").sha256(fixture_bunfig).hexdigest(), runtime["bunfig_sha256"])
            self.assertEqual(__import__("hashlib").sha256(fixture_tsconfig).hexdigest(), runtime["tsconfig_sha256"])
            (cwd / "bunfig.toml").write_bytes(fixture_bunfig)
            (cwd / "tsconfig.json").write_bytes(fixture_tsconfig)
            os.symlink(runtime["node_modules_path"], cwd / "node_modules", target_is_directory=True)
            (config / "cli.json").write_text('{"session":{"permissions":"prompt"}}')
            evidence["observations"]["source_runtime_fixture"] = {
                "bunfig_sha256": runtime["bunfig_sha256"], "tsconfig_sha256": runtime["tsconfig_sha256"],
                "node_modules_target": runtime["node_modules_path"],
            }
            save()

            preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
            check = run_command("preflight_status", preflight, 10)
            self.assertFalse(check["timed_out"])
            self.assertEqual((check["exit_code"], check["stdout"], check["stderr"]), (0, "stopped\n", ""))
            version = run_command("preflight_version", prefix + ["--version"], 10)
            self.assertFalse(version["timed_out"])
            self.assertEqual((version["exit_code"], version["stdout"], version["stderr"]), (0, "opencode vlocal\n", ""))

            command = prefix + ["serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"]
            evidence["observations"]["server_process"] = {"argv": command, "start_monotonic": time.monotonic(), "startup_timeout_seconds": 90}
            save()
            try:
                server = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                evidence["observations"]["server_process"]["launch_succeeded"] = True
                evidence["observations"]["server_process"]["launch_monotonic"] = time.monotonic()
            except OSError as exc:
                evidence["observations"]["server_process"].update({"launch_succeeded": False, "launch_error": str(exc),
                    "launch_monotonic": time.monotonic()})
                save()
                raise
            ready, _, _ = select.select([server.stdout], [], [], 90)
            evidence["observations"]["server_process"]["startup_ready"] = bool(ready)
            evidence["observations"]["server_process"]["startup_elapsed_seconds"] = round(time.monotonic() - evidence["observations"]["server_process"]["start_monotonic"], 3)
            self.assertTrue(ready, "server startup timed out")
            ready_line = server.stdout.readline()
            raw("server-ready.jsonl", ready_line)
            ready_json = json.loads(ready_line)
            base_url = ready_json["url"].rstrip("/")
            evidence["observations"]["server_process"].update({"ready_monotonic": time.monotonic(), "url": base_url})
            save()
            pid = api_info("initial_info")
            integration = "/api/integration?" + urllib.parse.urlencode({"location[directory]": str(cwd)})
            request("integration_activation", "GET", integration, activation=True)

            sse_req = urllib.request.Request(base_url + "/api/event", headers={"Authorization": "Basic " + token})
            sse_lifecycle["connect_started_monotonic"] = time.monotonic()
            try:
                sse_response = urllib.request.urlopen(sse_req, timeout=450)
                sse_lifecycle["connect_completed_monotonic"] = time.monotonic()
            except Exception as exc:
                sse_lifecycle["connect_failure"] = {"error": str(exc), "monotonic": time.monotonic()}
                save()
                raise
            sse_thread = threading.Thread(target=sse_reader, daemon=True)
            sse_thread.start()
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not any(e.get("type") == "server.connected" and e.get("data") == {} for e in sse_events):
                time.sleep(0.02)
            self.assertTrue(any(e.get("type") == "server.connected" and e.get("data") == {} for e in sse_events), "missing server.connected")

            identity = ("local", pid, base_url)
            for phase, flag in (("default", None), ("auto", "--auto"), ("yolo", "--yolo"), ("dangerously_skip", "--dangerously-skip-permissions")):
                title = "ROOTI_" + phase.upper()
                phase_observation = {"title": title, "flag": flag,
                    "milestones": {"phase_started_monotonic": time.monotonic()}}
                evidence["observations"][f"{phase}_phase"] = phase_observation
                save()
                created = request(f"{phase}_create_session", "POST", "/api/session", {
                    "title": title, "location": {"directory": str(cwd)}, "permissions": [
                        {"action": "rooti_ask", "resource": "*", "effect": "ask"},
                        {"action": "rooti_deny", "resource": "*", "effect": "deny"},
                    ]})
                session = created["data"]
                session_id = session["id"]
                phase_observation["session_id"] = session_id
                phase_observation["milestones"]["session_created_monotonic"] = time.monotonic()
                save()
                args = ["--server", base_url, "--session", session_id] + ([flag] if flag else [])
                master, slave = pty.openpty()
                fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 160, 0, 0))
                phase_observation["client"] = {"argv": prefix + args, "launch_started_monotonic": time.monotonic(), "launch_succeeded": False}
                save()
                try:
                    client = subprocess.Popen(prefix + args, cwd=cwd, env=env, stdin=slave,
                        stdout=slave, stderr=subprocess.PIPE, close_fds=True, start_new_session=True)
                    phase_observation["client"].update({"launch_succeeded": True, "launch_completed_monotonic": time.monotonic()})
                except OSError as exc:
                    phase_observation["client"].update({"launch_error": str(exc), "launch_completed_monotonic": time.monotonic(),
                        "exit_code": None, "signal": None, "pty_bytes_available": False, "stderr_bytes_available": False})
                    phase_observation["client_recorded"] = True
                    os.close(slave)
                    save()
                    raise
                os.close(slave)
                screen = pyte.Screen(160, 30)
                stream = pyte.Stream(screen)
                decoder = codecs.getincrementaldecoder("utf-8")("replace")
                started = time.monotonic()
                phase_observation["milestones"]["client_started_monotonic"] = started
                transcript = bytearray()
                first_frame = None
                while time.monotonic() - started < 90:
                    ready, _, _ = select.select([master], [], [], 0.1)
                    if ready:
                        try: chunk = os.read(master, 65536)
                        except OSError: chunk = b""
                        if not chunk: break
                        transcript.extend(chunk)
                        stream.feed(decoder.decode(chunk))
                        frame = "\n".join(screen.display)
                        if (any(title in row[-42:] for row in frame.splitlines())
                                and str(cwd) in frame and "commands" in frame):
                            first_frame = frame
                            phase_observation["milestones"]["selected_frame_monotonic"] = time.monotonic()
                            phase_observation["selected_frame"] = frame
                            save()
                            break
                phase_observation["milestones"]["selection_wait_ended_monotonic"] = time.monotonic()
                phase_observation["selection_wait_elapsed_seconds"] = round(time.monotonic() - started, 3)
                phase_observation["complete_selected_frame_observed"] = first_frame is not None
                save()
                self.assertIsNotNone(first_frame, f"{phase}: selected session frame not observed")
                self.assertIn(str(cwd), first_frame)
                self.assertIn("commands", first_frame)
                self.assertTrue(any(title in row[-42:] for row in first_frame.splitlines()))
                frames[f"{phase}_selected"] = first_frame
                phase_observation["milestones"]["selected_frame_complete_monotonic"] = time.monotonic()
                deny = request(f"{phase}_deny", "POST", f"/api/session/{session_id}/permission", {
                    "action": "rooti_deny", "resources": ["ROOTI_DENIED"]})
                self.assertIn("id", deny["data"])
                self.assertEqual(deny["data"]["effect"], "deny")
                pending = request(f"{phase}_pending_after_deny", "GET", f"/api/session/{session_id}/permission")
                self.assertEqual(pending["data"], [])
                ask = request(f"{phase}_ask", "POST", f"/api/session/{session_id}/permission", {
                    "action": "rooti_ask", "resources": ["ROOTI_ASK"]})
                self.assertEqual(ask["data"]["effect"], "ask")
                request_id = ask["data"]["id"]
                phase_observation["permission_request_id"] = request_id
                if flag is None:
                    listed = request(f"{phase}_pending", "GET", f"/api/session/{session_id}/permission")
                    matching_pending = any(item.get("id") == request_id and item.get("sessionID") == session_id
                        and item.get("action") == "rooti_ask" and item.get("resources") == ["ROOTI_ASK"]
                        for item in listed["data"])
                    phase_observation["default_pending_matches"] = matching_pending
                    save()
                    self.assertTrue(matching_pending)
                    frame_deadline = time.monotonic() + 10
                    while time.monotonic() < frame_deadline:
                        frame = "\n".join(screen.display)
                        if "Permission required" in frame and "Call tool rooti_ask" in frame: break
                        ready, _, _ = select.select([master], [], [], 0.1)
                        if ready:
                            try: chunk = os.read(master, 65536)
                            except OSError: chunk = b""
                            if not chunk: break
                            transcript.extend(chunk); stream.feed(decoder.decode(chunk))
                    frame = "\n".join(screen.display)
                    frames["default_permission"] = frame
                    phase_observation["milestones"]["permission_frame_monotonic"] = time.monotonic()
                    phase_observation["permission_frame"] = frame
                    save()
                    self.assertIn("Permission required", frame)
                    self.assertIn("Call tool rooti_ask", frame)
                    phase_observation["milestones"]["permission_ui_monotonic"] = time.monotonic()
                    reply = request("default_controller_reject", "POST", f"/api/session/{session_id}/permission/{request_id}/reply", {"decision": "reject"}, expected_status=204)
                    self.assertIsNone(reply)
                    event_deadline = time.monotonic() + 10
                    while time.monotonic() < event_deadline and not any(e.get("type") == "permission.replied" and e.get("data", {}).get("sessionID") == session_id and e.get("data", {}).get("requestID") == request_id and e.get("data", {}).get("reply") == "reject" for e in sse_events): time.sleep(0.02)
                    replied = any(e.get("type") == "permission.replied" and e.get("data", {}).get("sessionID") == session_id and e.get("data", {}).get("requestID") == request_id and e.get("data", {}).get("reply") == "reject" for e in sse_events)
                    phase_observation["reply_event_matches"] = replied
                    phase_observation["milestones"]["reply_event_monotonic"] = time.monotonic()
                    save()
                    self.assertTrue(replied)
                else:
                    event_deadline = time.monotonic() + 10
                    while time.monotonic() < event_deadline and not any(e.get("type") == "permission.replied" and e.get("data", {}).get("sessionID") == session_id and e.get("data", {}).get("requestID") == request_id for e in sse_events):
                        ready, _, _ = select.select([master], [], [], 0.1)
                        if ready:
                            try: chunk = os.read(master, 65536)
                            except OSError: chunk = b""
                            if not chunk: break
                            transcript.extend(chunk); stream.feed(decoder.decode(chunk))
                    matching = [e for e in sse_events if e.get("type") == "permission.replied" and e.get("data", {}).get("sessionID") == session_id and e.get("data", {}).get("requestID") == request_id]
                    self.assertTrue(matching, f"{phase}: missing permission.replied")
                    self.assertEqual(matching[-1]["data"].get("reply"), "once")
                    phase_observation["reply_event_matches"] = True
                    phase_observation["reply_value"] = matching[-1]["data"].get("reply")
                    phase_observation["milestones"]["reply_event_monotonic"] = time.monotonic()
                    frame = "\n".join(screen.display)
                    frames[f"{phase}_transient"] = frame
                    phase_observation["milestones"]["transient_frame_monotonic"] = time.monotonic()
                    phase_observation["transient_frame"] = frame
                    save()
                pending_after = request(f"{phase}_pending_after_reply", "GET", f"/api/session/{session_id}/permission")
                self.assertEqual(pending_after["data"], [])
                phase_observation["pending_empty_after_reply"] = True
                messages = request(f"{phase}_messages", "GET", f"/api/session/{session_id}/message?order=asc&limit=20")
                inbox = request(f"{phase}_inbox", "GET", f"/api/session/{session_id}/inbox")
                active = request(f"{phase}_active", "GET", "/api/session/active")
                self.assertEqual(messages["data"], [])
                self.assertIn("cursor", messages)
                self.assertEqual(inbox["data"], [])
                self.assertEqual(active["data"], {})
                phase_observation["empty_session_state"] = True
                now_pid = api_info(f"{phase}_info")
                self.assertEqual(("local", now_pid, base_url), identity)
                phase_observation["milestones"]["quit_requested_monotonic"] = time.monotonic()
                os.write(master, b"\x18")
                time.sleep(0.2)
                os.write(master, b"q")
                quit_at = phase_observation["milestones"]["quit_requested_monotonic"]
                shutdown_deadline = quit_at + 10
                try:
                    out, err = client.communicate(timeout=max(0, shutdown_deadline - time.monotonic()))
                    exit_code = client.returncode
                    signal = -exit_code if exit_code < 0 else None
                    timed_out = False
                except subprocess.TimeoutExpired:
                    timed_out = True
                    client.kill(); out, err = client.communicate(); exit_code = client.returncode
                    signal = -exit_code if exit_code < 0 else None
                reaped_at = time.monotonic()
                shutdown_elapsed = round(reaped_at - quit_at, 3)
                transcript.extend(out or b"")
                pty_file = raw(f"{phase}-client-stdout.bin", bytes(transcript))
                stderr_file = raw(f"{phase}-client-stderr.bin", err.replace(password.encode(), b"<redacted>").replace(token.encode(), b"<redacted>"))
                evidence["observations"][f"{phase}_client"] = {"argv": prefix + args, "selected_frame": f"{phase}_selected",
                    "launch_started_monotonic": phase_observation["client"]["launch_started_monotonic"],
                    "launch_completed_monotonic": phase_observation["client"]["launch_completed_monotonic"],
                    "quit_requested_at_monotonic": quit_at, "reaped_at_monotonic": reaped_at,
                    "shutdown_elapsed_seconds": shutdown_elapsed, "shutdown_deadline_seconds": 10,
                    "exit_code": exit_code, "signal": signal, "timeout": timed_out,
                    "pty_file": pty_file, "stderr_file": stderr_file}
                phase_observation["client_recorded"] = True
                save()
                self.assertFalse(timed_out)
                self.assertLessEqual(shutdown_elapsed, 10)
                self.assertIsNone(signal)
                self.assertEqual(exit_code, 0)
                phase_observation["milestones"]["client_exit_monotonic"] = time.monotonic()
                raw(f"{phase}-selected-frame.txt", first_frame)
                if phase_observation.get("permission_frame"):
                    raw(f"{phase}-permission-frame.txt", phase_observation["permission_frame"])
                if phase_observation.get("transient_frame"):
                    raw(f"{phase}-transient-frame.txt", phase_observation["transient_frame"])
                save()
                os.close(master)
                client = None

            evidence["observations"]["frames"] = frames
            evidence["observations"]["sse_events"] = list(sse_events)
            evidence["observations"]["sse_lifecycle"] = sse_lifecycle
        finally:
            if client is not None and client.poll() is None:
                client.kill(); client.wait()
            if client is not None and "phase" in locals() and not evidence["observations"].get(f"{phase}_phase", {}).get("client_recorded"):
                stderr = client.stderr.read() if client.stderr else b""
                transcript_bytes = bytes(transcript) if "transcript" in locals() else b""
                pty_file = raw(f"{phase}-client-stdout.bin", transcript_bytes)
                stderr_file = raw(f"{phase}-client-stderr.bin", stderr.replace(password.encode(), b"<redacted>").replace(token.encode(), b"<redacted>"))
                phase_data = evidence["observations"].get(f"{phase}_phase", {})
                phase_data["client_recorded"] = True
                phase_data["client_failure"] = {"argv": phase_data.get("client", {}).get("argv"),
                    "exit_code": client.returncode, "signal": -client.returncode if client.returncode is not None and client.returncode < 0 else None,
                    "pty_file": pty_file, "stderr_file": stderr_file,
                    "frame": "\n".join(screen.display) if "screen" in locals() else None,
                    "recorded_monotonic": time.monotonic()}
            if "master" in locals():
                try: os.close(master)
                except OSError: pass
            if sse_response is not None:
                sse_stop.set()
                sse_lifecycle["close_requested_monotonic"] = time.monotonic()
                def close_sse():
                    try:
                        sse_response.close()
                        sse_lifecycle["close_completed_monotonic"] = time.monotonic()
                    except Exception as exc:
                        sse_lifecycle["close_error"] = str(exc)
                closer = threading.Thread(target=close_sse, daemon=True)
                closer.start()
                closer.join(timeout=1)
                sse_lifecycle["close_bounded_wait_elapsed_seconds"] = round(time.monotonic() - sse_lifecycle["close_requested_monotonic"], 3)
                sse_lifecycle["close_completed_within_bound"] = not closer.is_alive()
            if server is not None:
                eof_started = time.monotonic()
                eof_requested = False
                eof_error = None
                try:
                    server.stdin.close()
                    eof_requested = True
                except Exception as exc:
                    eof_error = str(exc)
                try:
                    code = server.wait(timeout=10); natural = eof_requested; fallback = False
                except subprocess.TimeoutExpired:
                    natural = False; fallback = True; server.terminate()
                    try: code = server.wait(timeout=10)
                    except subprocess.TimeoutExpired: server.kill(); code = server.wait()
                stdout_rest = server.stdout.read(); stderr = server.stderr.read()
                raw("server-stdout-remaining.bin", stdout_rest.replace(password.encode(), b"<redacted>").replace(token.encode(), b"<redacted>"))
                raw("server-stderr.bin", stderr.replace(password.encode(), b"<redacted>").replace(token.encode(), b"<redacted>"))
                evidence["observations"]["server_shutdown"] = {"natural_eof": natural, "fallback_termination": fallback,
                    "attempted": True, "stdin_eof_requested": eof_requested, "stdin_eof_error": eof_error,
                    "start_monotonic": eof_started, "elapsed_seconds": round(time.monotonic() - eof_started, 3),
                    "exit_code": code, "signal": -code if code < 0 else None}
                if not natural or code != 0:
                    failures.append("server did not exit naturally with status 0")
            else:
                evidence["observations"]["server_shutdown"] = {"attempted": False, "natural_eof": False,
                    "reason": "source server was not launched"}
                failures.append("source server EOF could not be attempted")
            if sse_thread is not None:
                reader_join_started = time.monotonic()
                sse_thread.join(timeout=2)
                sse_lifecycle["reader_joined"] = not sse_thread.is_alive()
                sse_lifecycle["reader_join_elapsed_seconds"] = round(time.monotonic() - reader_join_started, 3)
                if sse_thread.is_alive():
                    sse_lifecycle["reader_termination"] = "observer thread remains daemonized after bounded join"
                else:
                    sse_lifecycle["reader_termination"] = "observer stopped"
            sse_lifecycle["cleanup_completed_monotonic"] = time.monotonic()
            raw("server-events.sse", bytes(sse_bytes))
            if "phase" in locals():
                phase_data = evidence["observations"].get(f"{phase}_phase", {})
                for name, frame_value in (("selected", phase_data.get("selected_frame")),
                        ("permission", phase_data.get("permission_frame")), ("transient", phase_data.get("transient_frame"))):
                    if frame_value is not None:
                        path = raw(f"{phase}-{name}-frame.txt", frame_value)
                        phase_data.setdefault("frame_files", {})[name] = path
            for phase_name in phase_names:
                phase_data = evidence["observations"].setdefault(f"{phase_name}_phase", {"phase_not_reached": True})
                required = [f"{phase_name}_create_session", f"{phase_name}_deny", f"{phase_name}_pending_after_deny",
                    f"{phase_name}_ask", f"{phase_name}_pending_after_reply", f"{phase_name}_messages",
                    f"{phase_name}_inbox", f"{phase_name}_active", f"{phase_name}_info"]
                for label in required:
                    if label not in evidence["observations"]:
                        marker = f"missing:{label}"
                        if marker not in evidence["missing_observations"]: evidence["missing_observations"].append(marker)
                if not phase_data.get("selected_frame"):
                    marker = f"missing:{phase_name}_complete_selected_frame"
                    if marker not in evidence["missing_observations"]: evidence["missing_observations"].append(marker)
                if phase_name == "default":
                    for field in ("default_pending_matches", "permission_frame", "reply_event_matches"):
                        if not phase_data.get(field):
                            marker = f"missing:{phase_name}_{field}"
                            if marker not in evidence["missing_observations"]: evidence["missing_observations"].append(marker)
                elif not phase_data.get("reply_value") == "once":
                    marker = f"missing:{phase_name}_reply_once_event"
                    if marker not in evidence["missing_observations"]: evidence["missing_observations"].append(marker)
                for field in ("pending_empty_after_reply", "empty_session_state", "client_exit_monotonic"):
                    if not phase_data.get(field) and field not in phase_data.get("milestones", {}):
                        marker = f"missing:{phase_name}_{field}"
                        if marker not in evidence["missing_observations"]: evidence["missing_observations"].append(marker)
            for label in ("initial_info", "integration_activation", "server_process"):
                if label not in evidence["observations"]:
                    marker = f"missing:{label}"
                    if marker not in evidence["missing_observations"]: evidence["missing_observations"].append(marker)
            if sse_lifecycle.get("connected_monotonic") is None:
                marker = "missing:server_connected_event"
                if marker not in evidence["missing_observations"]: evidence["missing_observations"].append(marker)
            evidence["observations"]["sse_events"] = list(sse_events)
            evidence["observations"]["sse_lifecycle"] = sse_lifecycle
            evidence["observations"]["frames"] = frames
            if failures: evidence["observations"]["cleanup_errors"] = failures
            save()
            shutil.rmtree(root, ignore_errors=True)
        self.assertFalse(failures, "; ".join(failures))


if __name__ == "__main__":
    unittest.main()
