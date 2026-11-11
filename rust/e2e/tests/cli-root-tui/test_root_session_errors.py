import base64
import codecs
import hashlib
import json
import os
import pty
import select
import struct
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import fcntl
import pyte
import termios


class RootSessionErrorTests(unittest.TestCase):
    """Public TUI checks for explicit session selection errors (ROOTJ01–03)."""

    def test_unknown_and_invalid_session_errors_preserve_home(self):
        root = Path(tempfile.mkdtemp(prefix="op-rootj-"))
        artifacts = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"])
        artifacts.mkdir(parents=True, exist_ok=True)
        case = self.id().replace(".", "_")
        evidence = {"case": self.id(), "observations": {}, "missing_observations": []}
        cwd, home, tmp, config, xdg = (root / name for name in ("cwd", "home", "tmp", "config", "xdg"))
        for path in (cwd, home, tmp, config, xdg):
            path.mkdir(parents=True, exist_ok=True)
        for name in ("config", "data", "state", "cache"):
            (xdg / name).mkdir(parents=True, exist_ok=True)
        password = "rootj-" + os.urandom(18).hex()
        token = base64.b64encode(f"opencode:{password}".encode()).decode()
        prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        base_env = {
            "HOME": os.environ["HOME"], "PATH": os.environ["PATH"], "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "TZ": "UTC", "TERM": "xterm-256color", "TMPDIR": str(tmp),
            "OPENCODE_TEST_HOME": str(home), "XDG_CONFIG_HOME": str(xdg / "config"),
            "XDG_DATA_HOME": str(xdg / "data"), "XDG_STATE_HOME": str(xdg / "state"),
            "XDG_CACHE_HOME": str(xdg / "cache"), "OPENCODE_CONFIG_DIR": str(config),
            "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_PASSWORD": password, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        }
        server = None
        clients = []
        active_master = None

        def save():
            try:
                (artifacts / f"{case}-evidence.json").write_text(json.dumps(evidence, indent=2, sort_keys=True))
            except Exception as exc:
                evidence["evidence_write_failure"] = f"{type(exc).__name__}: {exc}"

        def raw(label, data):
            path = artifacts / f"{case}-{label}"
            try:
                path.write_bytes(data if isinstance(data, bytes) else str(data).encode())
                return str(path)
            except Exception as exc:
                evidence.setdefault("artifact_write_failures", []).append({
                    "label": label, "failure": f"{type(exc).__name__}: {exc}",
                })
                return None

        def command(label, argv, env, timeout=10):
            started = time.monotonic()
            item = {"argv": argv, "cwd": str(cwd), "started_monotonic": started, "timeout_seconds": timeout}
            evidence["observations"][label] = item
            save()
            try:
                result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
                item.update({"exit_code": result.returncode, "signal": -result.returncode if result.returncode < 0 else None,
                             "timeout": False, "elapsed_seconds": round(time.monotonic() - started, 3)})
                stdout, stderr = result.stdout, result.stderr
            except subprocess.TimeoutExpired as exc:
                stdout, stderr = exc.stdout or b"", exc.stderr or b""
                item.update({"exit_code": None, "signal": None, "timeout": True,
                             "elapsed_seconds": round(time.monotonic() - started, 3)})
            except Exception as exc:
                stdout, stderr = b"", b""
                item.update({"exit_code": None, "signal": None, "timeout": False,
                             "failure": f"{type(exc).__name__}: {exc}",
                             "elapsed_seconds": round(time.monotonic() - started, 3)})
            item["stdout_file"] = raw(f"{label}.stdout", stdout)
            item["stderr_file"] = raw(f"{label}.stderr", stderr)
            item["stdout"] = stdout.decode("utf-8", "replace")
            item["stderr"] = stderr.decode("utf-8", "replace")
            save()
            return item

        def request(label, method, path, body=None, expected=200):
            url = base_url + path
            payload = None if body is None else json.dumps(body).encode()
            req = urllib.request.Request(url, data=payload, method=method, headers={
                "Authorization": "Basic " + token,
                **({"Content-Type": "application/json"} if payload is not None else {}),
            })
            started = time.monotonic()
            failure = None
            try:
                with urllib.request.urlopen(req, timeout=10) as response:
                    status, content = response.status, response.read()
            except urllib.error.HTTPError as exc:
                status, content = exc.code, exc.read()
            except Exception as exc:
                status, content = None, b""
                failure = f"{type(exc).__name__}: {exc}"
            item = {"method": method, "url": url, "status": status,
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "body_file": raw(f"{label}.body", content),
                    "body": content.decode("utf-8", "replace"), "failure": failure}
            evidence["observations"][label] = item
            if failure is not None or status != expected:
                evidence["missing_observations"].append(label + "_successful_response")
            save()
            self.assertIsNone(failure, f"{label}: public HTTP request failed")
            self.assertEqual(status, expected, f"{label}: unexpected HTTP status")
            return json.loads(content) if content else None

        def snapshot(label, sentinel_id):
            listing = request(label + "_list", "GET", "/api/session?" + urllib.parse.urlencode({
                "directory": str(cwd), "parentID": "null", "order": "desc", "limit": "20",
            }))
            detail = request(label + "_sentinel", "GET", f"/api/session/{sentinel_id}")
            messages = request(label + "_messages", "GET", f"/api/session/{sentinel_id}/message?order=asc&limit=20")
            inbox = request(label + "_inbox", "GET", f"/api/session/{sentinel_id}/inbox")
            active = request(label + "_active", "GET", "/api/session/active")
            info = request(label + "_info", "GET", "/api/info")
            rows = listing["data"]
            summary = {
                "sessions": sorted((row["id"], row["title"], row["location"]["directory"]) for row in rows),
                "sentinel": (detail["data"]["id"], detail["data"]["title"], detail["data"]["location"]["directory"]),
                "messages": messages["data"], "inbox": inbox["data"], "active": active["data"],
                "server": {"version": info["version"], "pid": info["pid"], "urls": info["urls"]},
            }
            evidence["observations"][label + "_summary"] = summary
            save()
            self.assertEqual(summary["messages"], [])
            self.assertEqual(summary["inbox"], [])
            self.assertEqual(summary["active"], {})
            self.assertEqual(summary["server"]["version"], "local")
            self.assertIsInstance(summary["server"]["pid"], int)
            self.assertIn(base_url, summary["server"]["urls"])
            return summary

        try:
            bunfig = Path(runtime["bunfig_path"]).read_bytes()
            tsconfig = Path(runtime["tsconfig_path"]).read_bytes()
            self.assertEqual(hashlib.sha256(bunfig).hexdigest(), runtime["bunfig_sha256"])
            self.assertEqual(hashlib.sha256(tsconfig).hexdigest(), runtime["tsconfig_sha256"])
            (cwd / "bunfig.toml").write_bytes(bunfig)
            (cwd / "tsconfig.json").write_bytes(tsconfig)
            os.symlink(runtime["node_modules_path"], cwd / "node_modules", target_is_directory=True)
            evidence["observations"]["source_runtime_fixture"] = {
                "bunfig_sha256": runtime["bunfig_sha256"], "tsconfig_sha256": runtime["tsconfig_sha256"],
                "node_modules_target": runtime["node_modules_path"],
            }
            save()
            preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
            status = command("preflight_status", preflight, base_env)
            self.assertEqual((status["exit_code"], status["stdout"], status["stderr"], status["timeout"]), (0, "stopped\n", "", False))
            version = command("preflight_version", prefix + ["--version"], base_env)
            self.assertEqual((version["exit_code"], version["stdout"], version["stderr"], version["timeout"]), (0, "opencode vlocal\n", "", False))
            server_argv = prefix + ["serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"]
            evidence["observations"]["server_process"] = {"argv": server_argv, "cwd": str(cwd), "timeout_seconds": 90}
            save()
            try:
                server = subprocess.Popen(server_argv, cwd=cwd, env=base_env, stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                evidence["observations"]["server_process"].update({"launch_succeeded": True,
                                                                    "launched_monotonic": time.monotonic()})
            except Exception as exc:
                evidence["observations"]["server_process"].update({"launch_succeeded": False,
                                                                    "launch_failure": f"{type(exc).__name__}: {exc}",
                                                                    "launch_failed_monotonic": time.monotonic()})
                save()
                raise
            ready, _, _ = select.select([server.stdout], [], [], 90)
            evidence["observations"]["server_process"]["readiness_observed"] = bool(ready)
            evidence["observations"]["server_process"]["readiness_checked_monotonic"] = time.monotonic()
            self.assertTrue(ready, "server did not publish readiness")
            ready_line = server.stdout.readline()
            raw("server-ready.jsonl", ready_line)
            base_url = json.loads(ready_line)["url"].rstrip("/")
            evidence["observations"]["server_process"].update({"url": base_url, "ready_monotonic": time.monotonic()})
            save()
            info = request("initial_info", "GET", "/api/info")
            self.assertEqual(info["version"], "local")
            self.assertIsInstance(info["pid"], int)
            self.assertIn(base_url, info["urls"])
            created = request("create_sentinel", "POST", "/api/session", {
                "title": "ROOTJ_SENTINEL", "location": {"directory": str(cwd)},
            })
            sentinel_id = created["data"]["id"]
            evidence["observations"]["sentinel_id"] = sentinel_id
            save()
            baseline = snapshot("before_cases", sentinel_id)
            self.assertEqual(baseline["sentinel"][1:], ("ROOTJ_SENTINEL", str(cwd)))
            self.assertIn((sentinel_id, "ROOTJ_SENTINEL", str(cwd)), baseline["sessions"])

            scenarios = (
                ("rootj01_unknown", "ses_rootj_missing", 404,
                 {"_tag": "SessionNotFoundError", "sessionID": "ses_rootj_missing", "message": "Session not found: ses_rootj_missing"}),
                ("rootj02_invalid", "rootj-invalid", 400,
                 {"_tag": "InvalidRequestError", "message": 'Expected a string starting with "ses"\n  at ["sessionID"]', "kind": "Params"}),
            )
            for index, (name, session_id, expected_status, expected_error) in enumerate(scenarios):
                before = snapshot(name + "_before", sentinel_id)
                self.assertEqual(before, baseline)
                error = request(name + "_detail_error", "GET", f"/api/session/{session_id}", expected=expected_status)
                self.assertEqual(error, expected_error)
                state_dir = root / f"client-state-{index}"
                state_dir.mkdir()
                client_env = base_env.copy()
                client_env.update({
                    "OPENCODE_TEST_HOME": str(state_dir), "OPENCODE_CONFIG_DIR": str(state_dir / "config"),
                    "XDG_CONFIG_HOME": str(state_dir / "xdg-config"), "XDG_DATA_HOME": str(state_dir / "xdg-data"),
                    "XDG_STATE_HOME": str(state_dir / "xdg-state"), "XDG_CACHE_HOME": str(state_dir / "xdg-cache"),
                })
                for path in (state_dir / "config", state_dir / "xdg-config", state_dir / "xdg-data", state_dir / "xdg-state", state_dir / "xdg-cache"):
                    path.mkdir(parents=True, exist_ok=True)
                safe_env = {key: ("<synthetic credential redacted>" if key == "OPENCODE_PASSWORD" else value)
                            for key, value in sorted(client_env.items())}
                observation = {"argv": prefix + ["--server", base_url, "--session", session_id],
                               "cwd": str(cwd), "environment": safe_env, "started_monotonic": time.monotonic(),
                               "startup_timeout_seconds": 90, "quit_timeout_seconds": 10,
                               "http_error_probe": name + "_detail_error"}
                evidence["observations"][name + "_client"] = observation
                save()
                master, slave = pty.openpty()
                active_master = master
                fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 160, 0, 0))
                try:
                    client = subprocess.Popen(observation["argv"], cwd=cwd, env=client_env,
                                              stdin=slave, stdout=slave, stderr=subprocess.PIPE,
                                              close_fds=True, start_new_session=True)
                    clients.append(client)
                    observation["launched_monotonic"] = time.monotonic()
                except Exception as exc:
                    observation.update({"spawn_failure": f"{type(exc).__name__}: {exc}",
                                        "spawn_failed_monotonic": time.monotonic()})
                    evidence["missing_observations"].extend([name + "_error_frame", name + "_home_frame", name + "_quit"])
                    save()
                    raise
                finally:
                    os.close(slave)
                screen = pyte.Screen(160, 30)
                stream = pyte.Stream(screen)
                decoder = codecs.getincrementaldecoder("utf-8")("replace")
                transcript = bytearray()
                frames = []
                selected = None
                error_frame = None
                home_frame = None
                started = time.monotonic()
                try:
                    while time.monotonic() - started < 90:
                        ready, _, _ = select.select([master], [], [], 0.1)
                        if ready:
                            try:
                                chunk = os.read(master, 65536)
                            except OSError:
                                chunk = b""
                            if not chunk:
                                break
                            transcript.extend(chunk)
                            stream.feed(decoder.decode(chunk))
                            frame = "\n".join(screen.display)
                            if not frames or frames[-1] != frame:
                                frames.append(frame)
                            error_visible = all(part in frame for part in expected_error["message"].split("\n"))
                            home_rows = [row for row in frame.splitlines() if str(cwd) in row and "commands" in row]
                            home_visible = "Ask anything…" in frame and bool(home_rows)
                            if error_visible and error_frame is None:
                                error_frame = frame
                                observation["error_frame_monotonic"] = time.monotonic()
                            if home_visible and error_frame is not None and home_frame is None:
                                home_frame = frame
                                observation["home_frame_monotonic"] = time.monotonic()
                            if error_frame is not None and home_frame is not None:
                                selected = frame
                                break
                except Exception as exc:
                    observation["terminal_capture_failure"] = f"{type(exc).__name__}: {exc}"
                    observation["terminal_capture_failed_monotonic"] = time.monotonic()
                observation["startup_elapsed_seconds"] = round(time.monotonic() - started, 3)
                observation["complete_error_and_home_frame_observed"] = selected is not None
                observation["error_frame"] = error_frame
                observation["home_frame"] = home_frame
                observation["frames_file"] = raw(name + "-frames.txt", "\n\n--- FRAME ---\n\n".join(frames))
                observation["pty_transcript_file"] = raw(name + "-pty.bin", bytes(transcript))
                observation["selected_frame"] = selected
                save()

                quit_started = time.monotonic()
                observation["quit_started_monotonic"] = quit_started
                save()
                try:
                    os.write(master, b"\x18")
                    observation["ctrl_x_sent"] = True
                except OSError as exc:
                    observation["ctrl_x_send_failure"] = f"{type(exc).__name__}: {exc}"
                key_deadline = quit_started + 10
                try:
                    os.write(master, b"q")
                    observation["q_sent"] = True
                except OSError as exc:
                    observation["q_send_failure"] = f"{type(exc).__name__}: {exc}"
                observation["quit_keys_sent_monotonic"] = time.monotonic()
                observation["key_response_ack_required"] = False
                try:
                    remaining = max(0, key_deadline - time.monotonic())
                    exit_code = client.wait(timeout=remaining)
                    timed_out = False
                except subprocess.TimeoutExpired:
                    exit_code = None
                    timed_out = True
                fallback = False
                fallback_actions = []
                if timed_out:
                    fallback = True
                    try:
                        client.terminate()
                        fallback_actions.append("terminate")
                    except OSError as exc:
                        fallback_actions.append(f"terminate_failed:{type(exc).__name__}:{exc}")
                    try:
                        exit_code = client.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        try:
                            client.kill()
                            fallback_actions.append("kill")
                        except OSError as exc:
                            fallback_actions.append(f"kill_failed:{type(exc).__name__}:{exc}")
                        try:
                            exit_code = client.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            exit_code = None
                observation.update({"exit_code": exit_code,
                                    "signal": -exit_code if exit_code is not None and exit_code < 0 else None,
                                    "quit_timeout": timed_out,
                                    "fallback_termination": fallback,
                                    "fallback_actions": fallback_actions,
                                    "reaped_monotonic": time.monotonic() if exit_code is not None else None,
                                    "quit_elapsed_seconds": round(time.monotonic() - quit_started, 3),
                                    "pty_transcript_file": raw(name + "-pty.bin", bytes(transcript)),
                                    "frames_file": raw(name + "-frames.txt", "\n\n--- FRAME ---\n\n".join(frames))})
                if client.stderr:
                    if client.poll() is not None:
                        stderr = client.stderr.read()
                        observation["stderr_file"] = raw(name + "-stderr.bin", stderr)
                    else:
                        observation["stderr_unavailable"] = "process not reaped within bounded cleanup"
                    client.stderr.close()
                save()
                os.close(master)
                active_master = None
                after = snapshot(name + "_after", sentinel_id)
                self.assertEqual(after, baseline)
                self.assertIsNotNone(selected, f"{name}: visible error and Home state not observed within 90s")
                self.assertIn("Ask anything…", selected)
                self.assertTrue(any(str(cwd) in row and "commands" in row for row in selected.splitlines()))
                self.assertFalse(timed_out, f"{name}: client did not exit within shared 10s quit budget")
                self.assertEqual(exit_code, 0)

        finally:
            if active_master is not None:
                try:
                    os.close(active_master)
                except OSError:
                    pass
            for client in clients:
                if client.poll() is None:
                    try:
                        client.terminate()
                        evidence["observations"].setdefault("cleanup_actions", []).append("client terminate")
                    except OSError as exc:
                        evidence["observations"].setdefault("cleanup_failures", []).append(
                            f"client terminate: {type(exc).__name__}: {exc}")
                    try:
                        client.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        try:
                            client.kill()
                            evidence["observations"].setdefault("cleanup_actions", []).append("client kill")
                        except OSError as exc:
                            evidence["observations"].setdefault("cleanup_failures", []).append(
                                f"client kill: {type(exc).__name__}: {exc}")
                        try:
                            client.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            evidence["observations"].setdefault("cleanup_failures", []).append("client did not reap after kill")
                if client.stderr and not client.stderr.closed:
                    client.stderr.close()
            if server is not None:
                shutdown_started = time.monotonic()
                if server.stdin:
                    try:
                        server.stdin.close()
                    except OSError as exc:
                        evidence["observations"].setdefault("cleanup_failures", []).append(
                            f"server stdin close: {type(exc).__name__}: {exc}")
                try:
                    exit_code = server.wait(timeout=10)
                    natural = True
                    fallback = False
                except subprocess.TimeoutExpired:
                    natural = False
                    fallback = True
                    actions = ["EOF sent"]
                    try:
                        server.terminate()
                        actions.append("terminate")
                    except OSError as exc:
                        actions.append(f"terminate_failed:{type(exc).__name__}:{exc}")
                    try:
                        exit_code = server.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        try:
                            server.kill()
                            actions.append("kill")
                        except OSError as exc:
                            actions.append(f"kill_failed:{type(exc).__name__}:{exc}")
                        try:
                            exit_code = server.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            exit_code = None
                if not fallback:
                    actions = ["EOF sent"]
                stdout = server.stdout.read() if server.stdout and server.poll() is not None else b""
                stderr = server.stderr.read() if server.stderr and server.poll() is not None else b""
                evidence["observations"]["server_shutdown"] = {
                    "natural_eof": natural, "fallback_termination": fallback, "exit_code": exit_code,
                    "signal": -exit_code if exit_code is not None and exit_code < 0 else None,
                    "fallback_actions": actions,
                    "elapsed_seconds": round(time.monotonic() - shutdown_started, 3),
                    "stdout_remaining_file": raw("server-stdout-remaining.bin", stdout),
                    "stderr_file": raw("server-stderr.bin", stderr),
                    "streams_unavailable": server.poll() is None,
                }
                if server.stdout:
                    server.stdout.close()
                if server.stderr:
                    server.stderr.close()
            required = [
                "preflight_status", "preflight_version", "server_process", "initial_info",
                "create_sentinel", "sentinel_id", "before_cases_summary",
                "rootj01_unknown_before_summary", "rootj01_unknown_detail_error", "rootj01_unknown_client",
                "rootj01_unknown_after_summary", "rootj02_invalid_before_summary", "rootj02_invalid_detail_error",
                "rootj02_invalid_client", "rootj02_invalid_after_summary", "server_shutdown",
            ]
            for phase in ("before_cases", "rootj01_unknown_before", "rootj01_unknown_after",
                          "rootj02_invalid_before", "rootj02_invalid_after"):
                required.extend(phase + suffix for suffix in (
                    "_list", "_sentinel", "_messages", "_inbox", "_active", "_info",
                ))
            evidence["missing_observations"].extend(
                label for label in required
                if label not in evidence["observations"] and label not in evidence["missing_observations"]
            )
            for name in ("rootj01_unknown", "rootj02_invalid"):
                item = evidence["observations"].get(name + "_client", {})
                for key in ("error_frame", "home_frame", "exit_code", "reaped_monotonic"):
                    if item.get(key) is None:
                        missing = name + "_" + key
                        if missing not in evidence["missing_observations"]:
                            evidence["missing_observations"].append(missing)
            import shutil
            try:
                save()
            finally:
                shutil.rmtree(root, ignore_errors=True)
        shutdown = evidence["observations"].get("server_shutdown", {})
        self.assertTrue(shutdown.get("natural_eof"), "server did not exit naturally on stdin EOF")
        self.assertEqual(shutdown.get("exit_code"), 0)
        self.assertIsNone(shutdown.get("signal"))


if __name__ == "__main__":
    unittest.main()
