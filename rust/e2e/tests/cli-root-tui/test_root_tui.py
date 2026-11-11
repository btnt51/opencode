import base64
import codecs
import hashlib
import json
import os
import pty
import re
import select
import socket
import shutil
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pyte


STARTUP_TIMEOUT = 90
SHUTDOWN_TIMEOUT = 10
FRAME_SIZE = (120, 30)
ROOT_F_FRAME_SIZE = (160, 30)


class RootTUITests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="/tmp/op-"))
        self.cwd = self.root / "cwd"
        self.project = self.root / "project"
        self.home = self.root / "home"
        self.tmp = self.root / "tmp"
        for path in (self.cwd, self.project, self.home, self.tmp):
            path.mkdir(parents=True)
        self.expected_paths = (self.root / "xdg", self.root / "config")
        for path in self.expected_paths:
            path.mkdir()
        for name in ("config", "data", "state", "cache"):
            (self.root / "xdg" / name).mkdir(parents=True, exist_ok=True)
        self.artifacts = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"])
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        self.password = "test-" + os.urandom(18).hex()
        self.env = self._environment()
        self.server = None
        self.trap = None
        self.managed_test_started = False
        self.managed_public_stop_succeeded = False
        self.root_c_started = False
        self.root_c_service_may_be_running = False
        self.root_c_public_stop_succeeded = False
        self.root_d_started = False
        self.root_d_sentinel_may_be_running = False
        self.root_d_public_stop_succeeded = False
        self.case_id = self.id().replace(".", "_")
        self.evidence = {
            "case": self.id(),
            "observations": {},
            "missing_observations": [],
        }
        self._save_evidence()

    def tearDown(self):
        if self.managed_test_started and not self.managed_public_stop_succeeded:
            self._managed_command("failure_cleanup_public_stop", ["service", "stop"], timeout=90)
        if self.root_c_service_may_be_running and not self.root_c_public_stop_succeeded:
            self._root_c_command("failure_cleanup_public_stop", os.environ.get("ROOT_TUI_DEV_B", ""), ["service", "stop"], timeout=90)
        if self.root_d_sentinel_may_be_running and not self.root_d_public_stop_succeeded:
            self._managed_command("root_d_failure_cleanup_public_stop", ["service", "stop"], timeout=90)
        if hasattr(self, "runtime_fixture"):
            self._record_runtime_fixture("final")
            if self.id().endswith("test_g01_g02_continue_selects_latest_and_empty_location_home"):
                final_fixtures = {}
                for label, directory in (("cwd", self.cwd), ("empty", self.root / "empty")):
                    node_modules = directory / "node_modules"
                    final_fixtures[label] = {
                        "path": str(directory),
                        "bunfig_sha256": hashlib.sha256((directory / "bunfig.toml").read_bytes()).hexdigest() if (directory / "bunfig.toml").is_file() else None,
                        "tsconfig_sha256": hashlib.sha256((directory / "tsconfig.json").read_bytes()).hexdigest() if (directory / "tsconfig.json").is_file() else None,
                        "node_modules_is_symlink": node_modules.is_symlink(),
                        "node_modules_target": os.readlink(node_modules) if node_modules.is_symlink() else None,
                    }
                self.evidence["observations"]["rootg_source_runtime_fixtures_final"] = final_fixtures
        server_acceptance = None
        if self.server is not None:
            shutdown = {"natural_eof": False, "fallback_termination": False, "timeout": False}
            shutdown_started = time.monotonic()
            if self.server.stdin:
                self.server.stdin.close()
            try:
                shutdown["exit_code"] = self.server.wait(timeout=SHUTDOWN_TIMEOUT)
                shutdown["natural_eof"] = True
            except subprocess.TimeoutExpired:
                shutdown["timeout"] = True
                shutdown["fallback_termination"] = True
                self.server.terminate()
                try:
                    shutdown["exit_code"] = self.server.wait(timeout=SHUTDOWN_TIMEOUT)
                except subprocess.TimeoutExpired:
                    self.server.kill()
                    shutdown["exit_code"] = self.server.wait()
            shutdown["signal"] = -shutdown["exit_code"] if shutdown["exit_code"] < 0 else None
            shutdown["elapsed_seconds"] = round(time.monotonic() - shutdown_started, 3)
            shutdown["stdout_remaining_file"] = self._save_raw(
                "server-stdout-remaining.bin", self.server.stdout.read()
            )
            shutdown["stderr_file"] = self._save_raw("server-stderr.bin", self.server.stderr.read())
            self.evidence["observations"]["server_shutdown"] = shutdown
            server_acceptance = shutdown["natural_eof"] and shutdown["exit_code"] == 0 and shutdown["signal"] is None
            self._save_evidence()
            self.server.stdout.close()
            self.server.stderr.close()
        if self.trap is not None:
            self.evidence["observations"]["trap"] = {
                "host": self.trap.server_address[0],
                "port": self.trap.server_address[1],
                "requests": list(self.trap.RequestHandlerClass.request_list),
                "count": len(self.trap.RequestHandlerClass.request_list),
            }
            self._save_evidence()
            self.trap.shutdown()
            self.trap.server_close()
        if hasattr(self, "root_h_received"):
            self._root_h_provider_snapshot("post-shutdown")
        if hasattr(self, "root_h_fixture_server"):
            self.root_h_fixture_server.shutdown()
            self.root_h_fixture_server.server_close()
        if self.managed_test_started:
            required = (
                "service_set_hostname", "service_set_port", "service_set_password", "service_initial_status",
                "service_password", "service_password_match",
                "b01_client_process", "b01_service_status_open", "b01_service_status_after_quit",
                "b01_http_info_open", "b01_http_info_after_quit",
                "b02_client_process", "b02_service_status_open", "b02_service_status_after_quit",
                "b02_http_info_open", "b02_http_info_after_quit",
                "service_public_stop", "service_status_after_stop", "endpoint_after_stop", "b03_acceptance",
            )
            self.evidence["missing_observations"].extend(
                item for item in required
                if item not in self.evidence["observations"] and item not in self.evidence["missing_observations"]
            )
        elif self.root_d_started:
            required = (
                "root_d_preflight_source_status", "root_d_preflight_source_version",
                "root_d01_initial_status", "root_d01_client_process", "root_d01_lifecycle",
                "root_d01_status_after_quit", "root_d_set_hostname", "root_d_set_port",
                "root_d_set_password", "root_d_service_password", "root_d_service_password_match",
                "root_d_service_start", "root_d02_initial_status",
                "root_d02_http_info_initial", "root_d02_client_process", "root_d02_lifecycle",
                "root_d02_status_after_quit", "root_d02_http_info_after_quit",
                "root_d_public_stop", "root_d_status_after_stop", "root_d_endpoint_after_stop",
                "root_d_acceptance",
            )
            self.evidence["missing_observations"].extend(
                item for item in required
                if item not in self.evidence["observations"] and item not in self.evidence["missing_observations"]
            )
        elif self.root_c_started:
            self.evidence["observations"].setdefault("root_c_acceptance", {
                "c01_old_generation_preserved": False,
                "c02_replaced_old_generation": False,
                "configured_url_preserved": False,
                "public_stop_postconditions_passed": False,
                "external_generation_verification_pending": True,
                "final_accepted": False,
            })
            required = (
                "root_c_preflight_source_status", "root_c_preflight_dev_a_version", "root_c_preflight_dev_b_version",
                "root_c_preflight_dev_a_status", "root_c_preflight_dev_b_status",
                "root_c_set_hostname", "root_c_set_port", "root_c_set_password", "root_c_service_start",
                "root_c_service_status_initial", "root_c_service_password", "root_c_service_password_match",
                "root_c_http_info_initial", "root_c01_client_process", "root_c01_service_status_open",
                "root_c01_http_info_open", "root_c01_service_status_after_quit", "root_c01_http_info_after_quit",
                "root_c02_client_process", "root_c02_service_status_open", "root_c02_http_info_open",
                "root_c02_service_status_after_quit", "root_c02_http_info_after_quit",
                "root_c_public_stop", "root_c_service_status_after_stop", "root_c_endpoint_after_stop",
                "root_c_pid_observations", "root_c_acceptance",
            )
            self.evidence["missing_observations"].extend(
                item for item in required
                if item not in self.evidence["observations"] and item not in self.evidence["missing_observations"]
            )
        elif any(self.id().endswith(name) for name in (
            "test_h01_home_prompt_streams_answer", "test_h02_existing_session_prompt_streams_answer",
        )):
            case_prefix = "h01" if self.id().endswith("test_h01_home_prompt_streams_answer") else "h02"
            required = (
                f"{case_prefix}_config", f"{case_prefix}_preflight_source_status", f"{case_prefix}_preflight_source_version",
                "server_process", "http_info_before", f"root_h_{case_prefix}-catalog-agents",
                f"root_h_{case_prefix}-activation", f"root_h_{case_prefix}-plugin-inventory",
                f"{case_prefix}_provider_activation_snapshot", f"{case_prefix}_provider_post-plugin_snapshot",
                f"root_h_{case_prefix}-catalog-models", f"root_h_{case_prefix}-final-list",
                f"root_h_{case_prefix}-final-active", f"root_h_{case_prefix}-final-info",
                f"root_h_{case_prefix}-final-detail", f"root_h_{case_prefix}-final-messages",
                f"root_h_{case_prefix}-final-inbox", f"{case_prefix}_client_process",
                f"{case_prefix}_provider_preflight_snapshot", f"{case_prefix}_provider_pre-release_snapshot",
                f"{case_prefix}_provider_pre-client_snapshot", f"{case_prefix}_provider_final_snapshot",
                f"{case_prefix}_provider_post-shutdown_snapshot",
                "server_shutdown",
            )
            client = self.evidence["observations"].get(f"{case_prefix}_client_process", {})
            if client.get("partial_frame_found_at_monotonic") is not None:
                required += tuple(
                    f"root_h_{case_prefix}-pre-release-{suffix}"
                    for suffix in ("list", "active", "detail", "messages", "inbox", "info")
                )
            self.evidence["missing_observations"].extend(
                item for item in required
                if item not in self.evidence["observations"] and item not in self.evidence["missing_observations"]
            )
        elif self.id().endswith("test_f01_f02_explicit_session_selection_and_location"):
            required = (
                "rootf_preflight_source_status", "rootf_preflight_source_version", "server_process",
                "rootf_create-target", "rootf_create-other", "rootf_session_ids",
                "rootf_before_f01_snapshot", "rootf_f01_client_process", "rootf_after_f01_snapshot",
                "rootf_f02_client_process", "rootf_after_f02_snapshot", "rootf_acceptance",
                "server_shutdown",
            )
            self.evidence["missing_observations"].extend(
                item for item in required
                if item not in self.evidence["observations"] and item not in self.evidence["missing_observations"]
            )
        elif self.id().endswith("test_g01_g02_continue_selects_latest_and_empty_location_home"):
            required = (
                "rootg_preflight_source_status", "rootg_preflight_source_version", "server_process",
                "rootg_create-one", "rootg_create-two", "rootg_create-outside", "rootg_order_precondition",
                "rootg_before_g01_snapshot", "rootg_g01_client_process", "rootg_after_g01_snapshot",
                "rootg_empty-list", "rootg_empty-list-after", "rootg_g02_client_process", "rootg_after_g02_snapshot", "rootg_acceptance",
                "rootg_source_runtime_fixtures", "rootg_source_runtime_fixtures_final",
                "server_shutdown",
            )
            self.evidence["missing_observations"].extend(
                item for item in required
                if item not in self.evidence["observations"] and item not in self.evidence["missing_observations"]
            )
            for phase in ("g01", "g02"):
                process = self.evidence["observations"].get(f"rootg_{phase}_client_process", {})
                for key in ("spawn_started_at_monotonic", "spawn_completed_at_monotonic", "frame_found_at_monotonic",
                            "quit_requested_at_monotonic", "reaped_at_monotonic", "exit_code", "signal"):
                    if key not in process:
                        self.evidence["missing_observations"].append(f"rootg_{phase}_client_process.{key}")
        elif any(self.id().endswith(name) for name in (
            "test_e01_missing_password_rejected_by_real_server",
            "test_e02_wrong_password_rejected_by_real_server",
            "test_e03_refused_endpoint_fails_cleanly",
        )):
            if self.id().endswith("test_e01_missing_password_rejected_by_real_server"):
                required = (
                    "root_error_preflight_source_status", "root_error_preflight_source_version",
                    "http_info_before", "e01_no_auth_probe", "e01_client_process",
                    "http_info_e01_http_info_after", "e01_service_status_after", "server_shutdown",
                )
            elif self.id().endswith("test_e02_wrong_password_rejected_by_real_server"):
                required = (
                    "root_error_preflight_source_status", "root_error_preflight_source_version",
                    "http_info_before", "e02_wrong_auth_probe", "e02_client_process",
                    "http_info_e02_http_info_after", "e02_service_status_after", "server_shutdown",
                )
            else:
                required = (
                    "root_error_preflight_source_status", "root_error_preflight_source_version",
                    "e03_endpoint_reservation", "e03_transport_probe", "e03_transport_result",
                    "e03_client_process", "e03_service_status_after",
                )
            self.evidence["missing_observations"].extend(
                item for item in required
                if item not in self.evidence["observations"] and item not in self.evidence["missing_observations"]
            )
        else:
            success_case = any(self.id().endswith(name) for name in (
                "test_a01_server_uses_client_cwd",
                "test_a02_server_uses_absolute_project_argument",
                "test_a03_server_uses_relative_project_argument",
                "test_f01_f02_explicit_session_selection_and_location",
            ))
            if success_case:
                for label in ("before", "after"):
                    if f"http_info_{label}" not in self.evidence["observations"]:
                        self.evidence["missing_observations"].append(f"http_info_{label}")
                if "server_shutdown" not in self.evidence["observations"]:
                    self.evidence["missing_observations"].append("server_shutdown")
            if "client_process" not in self.evidence["observations"]:
                self.evidence["missing_observations"].append("client_process")
            if not success_case and "trap" not in self.evidence["observations"]:
                self.evidence["missing_observations"].append("trap")
        self._save_evidence()
        shutil.rmtree(self.root, ignore_errors=True)
        if server_acceptance is False:
            self.fail("server did not exit naturally with status 0 after stdin EOF")

    def _save_evidence(self):
        self.artifacts.mkdir(parents=True, exist_ok=True)
        (self.artifacts / f"{self.case_id}-evidence.json").write_text(
            json.dumps(self.evidence, indent=2, sort_keys=True), encoding="utf-8"
        )

    def _install_runtime_fixture(self):
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        bunfig = Path(runtime["bunfig_path"]).read_bytes()
        tsconfig = Path(runtime["tsconfig_path"]).read_bytes()
        bunfig_hash = hashlib.sha256(bunfig).hexdigest()
        tsconfig_hash = hashlib.sha256(tsconfig).hexdigest()
        self.assertEqual(bunfig_hash, runtime["bunfig_sha256"])
        self.assertEqual(tsconfig_hash, runtime["tsconfig_sha256"])
        (self.cwd / "bunfig.toml").write_bytes(bunfig)
        (self.cwd / "tsconfig.json").write_bytes(tsconfig)
        os.symlink(runtime["node_modules_path"], self.cwd / "node_modules", target_is_directory=True)
        self.runtime_fixture = {
            "expected": {
                "bunfig_sha256": runtime["bunfig_sha256"],
                "tsconfig_sha256": runtime["tsconfig_sha256"],
                "node_modules_target": runtime["node_modules_path"],
            },
            "source": {
                "bunfig_sha256": bunfig_hash,
                "tsconfig_sha256": tsconfig_hash,
            },
        }
        self._record_runtime_fixture("before")
        self.assertTrue(self.runtime_fixture["before"]["matches_expected"])

    def _record_runtime_fixture(self, label):
        bunfig_path = self.cwd / "bunfig.toml"
        tsconfig_path = self.cwd / "tsconfig.json"
        node_modules = self.cwd / "node_modules"
        observation = {
            "bunfig_sha256": hashlib.sha256(bunfig_path.read_bytes()).hexdigest() if bunfig_path.is_file() else None,
            "tsconfig_sha256": hashlib.sha256(tsconfig_path.read_bytes()).hexdigest() if tsconfig_path.is_file() else None,
            "node_modules_is_symlink": node_modules.is_symlink(),
            "node_modules_target": os.readlink(node_modules) if node_modules.is_symlink() else None,
        }
        expected = self.runtime_fixture["expected"]
        observation["matches_expected"] = (
            observation["bunfig_sha256"] == expected["bunfig_sha256"]
            and observation["tsconfig_sha256"] == expected["tsconfig_sha256"]
            and observation["node_modules_is_symlink"]
            and observation["node_modules_target"] == expected["node_modules_target"]
        )
        self.runtime_fixture[label] = observation
        self.evidence["observations"]["source_runtime_fixture"] = self.runtime_fixture
        self._save_evidence()
        return observation

    def _save_raw(self, name, payload):
        path = self.artifacts / f"{self.case_id}-{name}"
        if isinstance(payload, str):
            path.write_text(payload, encoding="utf-8", errors="replace")
        else:
            path.write_bytes(payload)
        return str(path)

    def _environment_description(self):
        return {
            key: "<fresh synthetic value redacted>" if key == "OPENCODE_PASSWORD" else value
            for key, value in sorted(self.env.items())
        }

    def _environment(self):
        env = {"HOME": os.environ["HOME"], "PATH": os.environ["PATH"]}
        env.update({
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TZ": "UTC",
            "TERM": "xterm-256color",
            "TMPDIR": str(self.tmp),
            "OPENCODE_TEST_HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.root / "xdg" / "config"),
            "XDG_DATA_HOME": str(self.root / "xdg" / "data"),
            "XDG_STATE_HOME": str(self.root / "xdg" / "state"),
            "XDG_CACHE_HOME": str(self.root / "xdg" / "cache"),
            "OPENCODE_CONFIG_DIR": str(self.root / "config"),
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_PASSWORD": self.password,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
        })
        return env

    def _start_server(self):
        command = self.prefix + ["serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"]
        self.evidence["observations"]["server_process"] = {
            "argv": command,
            "cwd": str(self.cwd),
            "environment": self._environment_description(),
        }
        self.server = subprocess.Popen(
            command,
            cwd=self.cwd,
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        server_started = time.monotonic()
        ready, _, _ = select.select([self.server.stdout], [], [], STARTUP_TIMEOUT)
        if not ready:
            self.evidence["observations"]["server_process"].update({
                "startup_timeout": True,
                "startup_elapsed_seconds": round(time.monotonic() - server_started, 3),
            })
            self._save_evidence()
            self.fail("server did not publish its stdio URL within startup limit")
        line = self.server.stdout.readline()
        if not line:
            self._save_raw("server-ready.jsonl", line)
            self.evidence["observations"]["server_process"].update({
                "startup_timeout": False,
                "startup_elapsed_seconds": round(time.monotonic() - server_started, 3),
                "startup_ready": False,
            })
            self._save_evidence()
            self.fail("server exited before publishing its stdio URL")
        self._save_raw("server-ready.jsonl", line)
        self.evidence["observations"]["server_process"].update({
            "stdout_ready_file": f"{self.case_id}-server-ready.jsonl",
            "startup_timeout": False,
            "startup_elapsed_seconds": round(time.monotonic() - server_started, 3),
            "startup_ready": False,
        })
        ready_message = json.loads(line.decode("utf-8"))
        self.evidence["observations"]["server_process"]["startup_ready"] = True
        self.assertIn("url", ready_message)
        self.url = ready_message["url"].rstrip("/")
        info = self._get("before")
        self.assertIn("pid", info)
        self.pid = info["pid"]
        self.assertIn("tmp", info["paths"])
        return info

    def _get(self, label):
        request = urllib.request.Request(self.url + "/api/info")
        token = base64.b64encode(f"opencode:{self.password}".encode()).decode()
        request.add_header("Authorization", "Basic " + token)
        observation = {"url": self.url + "/api/info", "status": None, "body": None}
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                observation["status"] = response.status
                observation["body"] = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            observation["status"] = error.code
            observation["body"] = error.read().decode("utf-8", errors="replace")
        except urllib.error.URLError as error:
            observation["error"] = str(error.reason)
            self.evidence["missing_observations"].append(f"http_info_{label}.status_and_body")
        body = observation["body"]
        self.evidence["observations"][f"http_info_{label}"] = observation
        self._save_raw(f"http-info-{label}.json", body or "")
        observation["body_file"] = f"{self.case_id}-http-info-{label}.json"
        observation["body"] = None
        self._save_evidence()
        self.assertEqual(observation["status"], 200)
        return json.loads(body)

    def _run_terminal(self, extra_args, expected_path):
        command = self.prefix + extra_args
        self.evidence["observations"]["client_process"] = {
            "argv": command,
            "cwd": str(self.cwd),
            "environment": self._environment_description(),
            "exit_code": None,
            "signal": None,
            "timeout": False,
            "fallback_termination": False,
            "decoded_frame": None,
        }
        self._save_evidence()
        master, slave = pty.openpty()
        self.assertTrue(os.isatty(slave))
        import fcntl
        import termios
        import struct

        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", FRAME_SIZE[1], FRAME_SIZE[0], 0, 0))
        process = subprocess.Popen(
            command,
            cwd=self.cwd,
            env=self.env,
            stdin=slave,
            stdout=slave,
            stderr=subprocess.PIPE,
            close_fds=True,
            start_new_session=True,
        )
        os.close(slave)
        screen = pyte.Screen(*FRAME_SIZE)
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        transcript = bytearray()
        deadline = time.monotonic() + STARTUP_TIMEOUT
        started_at = time.monotonic()
        sent_quit = False
        quit_at = None
        timed_out = True
        try:
            while True:
                now = time.monotonic()
                if not sent_quit and now >= deadline:
                    break
                if sent_quit and now - quit_at >= SHUTDOWN_TIMEOUT:
                    break
                readable, _, _ = select.select([master], [], [], 0.1)
                if readable:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        chunk = b""
                    if chunk:
                        transcript.extend(chunk)
                        decoded = decoder.decode(chunk)
                        stream.feed(decoded)
                        self._answer_terminal_queries(master, decoded)
                frame = "\n".join(screen.display)
                if not sent_quit and "Ask anything…" in frame and "commands" in frame and str(expected_path) in frame:
                    self.evidence["observations"]["client_process"]["decoded_frame"] = frame
                    os.write(master, b"\x18")
                    time.sleep(0.2)
                    os.write(master, b"q")
                    sent_quit = True
                    quit_at = time.monotonic()
                if process.poll() is not None:
                    timed_out = False
                    break
            if not sent_quit:
                frame = "\n".join(screen.display)
                self.evidence["observations"]["client_process"]["decoded_frame"] = frame
                self.fail("required public UI frame was not rendered")
            try:
                remaining = max(0, SHUTDOWN_TIMEOUT - (time.monotonic() - quit_at))
                code = process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                self.fail("TUI did not exit normally within shutdown limit")
            stderr = process.stderr.read().decode("utf-8", errors="replace")
            self.evidence["observations"]["client_process"].update({
                "exit_code": code,
                "signal": -code if code < 0 else None,
                "timeout": False,
                "startup_elapsed_seconds": round((quit_at or time.monotonic()) - started_at, 3),
                "shutdown_elapsed_seconds": round(time.monotonic() - quit_at, 3) if quit_at else None,
                "stderr_fatal_diagnostic": bool(re.search(r"fatal|panic|uncaught exception", stderr, re.I)),
                "pty_stdout_file": self._save_raw("client-pty.bin", bytes(transcript)),
                "stderr_file": self._save_raw("client-stderr.txt", stderr),
            })
            self._save_raw("client-frame.txt", self.evidence["observations"]["client_process"]["decoded_frame"] or "")
            self._save_evidence()
            process.stderr.close()
            self.assertEqual(code, 0, "TUI exit status must be zero")
            self.assertNotRegex(stderr.lower(), r"fatal|panic|uncaught exception")
        finally:
            if process.poll() is None:
                self.evidence["observations"]["client_process"]["timeout"] = timed_out
                self.evidence["observations"]["client_process"]["fallback_termination"] = True
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if process.poll() is not None and "pty_stdout_file" not in self.evidence["observations"]["client_process"]:
                code = process.returncode
                stderr = process.stderr.read().decode("utf-8", errors="replace")
                client = self.evidence["observations"]["client_process"]
                client.update({
                    "exit_code": code,
                    "signal": -code if code < 0 else None,
                    "timeout": timed_out,
                    "pty_stdout_file": self._save_raw("client-pty.bin", bytes(transcript)),
                    "stderr_file": self._save_raw("client-stderr.txt", stderr),
                    "decoded_frame": "\n".join(screen.display),
                })
                self._save_raw("client-frame.txt", client["decoded_frame"])
                self._save_evidence()
                process.stderr.close()
            os.close(master)
        info = self._get("after")
        self.assertEqual(info["pid"], self.pid, "client must keep using the same server process")

    def _answer_terminal_queries(self, master, text):
        if "\x1b[6n" in text:
            os.write(master, b"\x1b[1;1R")
        if "\x1b[c" in text or "\x1b[0c" in text:
            os.write(master, b"\x1b[?1;2c")

    def _root_h_request(self, label, method, path, payload=None):
        token = base64.b64encode(f"opencode:{self.password}".encode()).decode()
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(self.url + path, data=data, method=method)
        request.add_header("Authorization", "Basic " + token)
        if payload is not None:
            request.add_header("Content-Type", "application/json")
        observation = {"method": method, "path": path, "status": None, "started_at_monotonic": time.monotonic()}
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                observation["status"] = response.status
                body = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            observation["status"] = error.code
            body = error.read().decode("utf-8", errors="replace")
        except urllib.error.URLError as error:
            observation["transport_error"] = str(error.reason)
            body = ""
        observation["completed_at_monotonic"] = time.monotonic()
        observation["elapsed_seconds"] = round(observation["completed_at_monotonic"] - observation["started_at_monotonic"], 3)
        observation["body_file"] = self._save_raw(f"root-h-{label}.json", body)
        observation["body_sha256"] = hashlib.sha256(body.encode()).hexdigest()
        self.evidence["observations"][f"root_h_{label}"] = observation
        self._save_evidence()
        self.assertEqual(observation["status"], 200, f"{method} {path} must succeed")
        return json.loads(body)

    def _root_h_fixture(self):
        barrier = Event()
        first_chunk = Event()
        received = []
        valid_completions = []

        class Handler(BaseHTTPRequestHandler):
            def parse_request(handler):
                parsed = super().parse_request()
                if parsed:
                    handler.root_h_record = {
                        "method": handler.command,
                        "path": handler.path,
                        "headers": dict(handler.headers),
                        "body": "",
                        "stream": bytearray(),
                        "started_at_monotonic": time.monotonic(),
                    }
                    received.append(handler.root_h_record)
                return parsed

            def send_response(handler, code, message=None):
                if hasattr(handler, "root_h_record"):
                    handler.root_h_record["status"] = code
                super().send_response(code, message)

            def do_POST(handler):
                raw = handler.rfile.read(int(handler.headers.get("Content-Length", "0")))
                record = handler.root_h_record
                record["body"] = raw.decode("utf-8", errors="replace")
                if handler.path != "/v1/chat/completions":
                    handler.send_error(404)
                    record["completed_at_monotonic"] = time.monotonic()
                    return
                record["valid_completion"] = True
                handler.send_response(200)
                valid_completions.append(record)
                handler.send_header("Content-Type", "text/event-stream")
                handler.send_header("Cache-Control", "no-cache")
                handler.send_header("Connection", "close")
                handler.end_headers()
                first = b'data: {"id":"root-h","object":"chat.completion.chunk","created":1,"model":"local","choices":[{"index":0,"delta":{"role":"assistant","content":"STREAM_FIRST "},"finish_reason":null}]}\n\n'
                handler.wfile.write(first)
                handler.wfile.flush()
                record["stream"].extend(first)
                first_chunk.set()
                if not barrier.wait(10):
                    return
                for chunk in (
                    b'data: {"id":"root-h","object":"chat.completion.chunk","created":1,"model":"local","choices":[{"index":0,"delta":{"content":"STREAM_LAST"},"finish_reason":null}]}\n\n',
                    b'data: {"id":"root-h","object":"chat.completion.chunk","created":1,"model":"local","choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":4,"total_tokens":14}}\n\n',
                    b"data: [DONE]\n\n",
                ):
                    handler.wfile.write(chunk)
                    handler.wfile.flush()
                    record["stream"].extend(chunk)
                record["completed_at_monotonic"] = time.monotonic()

            def do_GET(handler):
                handler.send_error(405 if handler.path == "/v1/chat/completions" else 404)
                handler.root_h_record["completed_at_monotonic"] = time.monotonic()

            def __getattr__(handler, name):
                if name.startswith("do_"):
                    def reject_unsupported():
                        handler.send_error(405 if handler.path == "/v1/chat/completions" else 404)
                        handler.root_h_record["completed_at_monotonic"] = time.monotonic()
                    return reject_unsupported
                raise AttributeError(name)

            def log_message(handler, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.root_h_fixture_server = server
        self.root_h_received = received
        self.root_h_valid_completions = valid_completions
        return f"http://127.0.0.1:{server.server_port}", barrier, first_chunk, received

    def _root_h_provider_snapshot(self, phase):
        case_name = getattr(self, "root_h_case_name", "h01")
        received = getattr(self, "root_h_received", [])
        valid_completions = getattr(self, "root_h_valid_completions", [])
        records = [{**item, "stream": bytes(item["stream"]).decode("utf-8", errors="replace")} for item in received]
        private_path = self._save_raw(f"{case_name}-provider-{phase}-private.json", json.dumps(records, indent=2, sort_keys=True))
        self.evidence["observations"][f"{case_name}_provider_{phase}_snapshot"] = {
            "captured_at_monotonic": time.monotonic(),
            "total_request_count": len(received),
            "valid_completion_request_count": len(valid_completions),
            "other_request_count": len(received) - len(valid_completions),
            "private_requests_file": private_path,
            "requests": [{
                "method": item["method"], "path": item["path"], "status": item.get("status"),
                "valid_completion": bool(item.get("valid_completion")),
                "body_sha256": hashlib.sha256(item["body"].encode()).hexdigest(),
                "response_stream_sha256": hashlib.sha256(bytes(item["stream"])).hexdigest(),
                "started_at_monotonic": item["started_at_monotonic"],
                "completed_at_monotonic": item.get("completed_at_monotonic"),
            } for item in received],
        }
        self._save_evidence()

    def _root_h_activate_location(self, encoded):
        case_name = self.root_h_case_name
        path = f"/api/integration?location%5Bdirectory%5D={encoded}"
        activation = {"method": "GET", "path": path, "attempts": [], "result": "pending"}
        self.evidence["observations"][f"root_h_{case_name}-activation"] = activation
        self._save_evidence()
        for attempt_number in range(1, 6):
            request = urllib.request.Request(self.url + path)
            token = base64.b64encode(f"opencode:{self.password}".encode()).decode()
            request.add_header("Authorization", "Basic " + token)
            started = time.monotonic()
            attempt = {"number": attempt_number, "started_at_monotonic": started, "status": None, "headers": {}, "outcome": "pending"}
            response_body = bytearray()
            read_error = None
            response = None
            try:
                response = urllib.request.urlopen(request, timeout=10)
                attempt["status"] = response.status
                attempt["headers"] = dict(response.headers.items())
                while True:
                    try:
                        chunk = response.read1(65536) if hasattr(response, "read1") else response.read(65536)
                    except Exception as error:
                        read_error = error
                        partial = getattr(error, "partial", b"")
                        if isinstance(partial, str):
                            partial = partial.encode("utf-8", errors="replace")
                        if isinstance(partial, bytes):
                            response_body.extend(partial)
                        break
                    if not chunk:
                        break
                    response_body.extend(chunk)
            except urllib.error.HTTPError as error:
                attempt["status"] = error.code
                attempt["headers"] = dict(error.headers.items()) if error.headers else {}
                while True:
                    try:
                        chunk = error.read1(65536) if hasattr(error, "read1") else error.read(65536)
                    except Exception as read_failure:
                        read_error = read_failure
                        partial = getattr(read_failure, "partial", b"")
                        if isinstance(partial, str):
                            partial = partial.encode("utf-8", errors="replace")
                        if isinstance(partial, bytes):
                            response_body.extend(partial)
                        break
                    if not chunk:
                        break
                    response_body.extend(chunk)
                response = error
            except urllib.error.URLError as error:
                attempt["error_class"] = type(error).__name__
                attempt["error_phase"] = "response_open"
                attempt["outcome"] = "transport_failure"
                attempt["cause_error_class"] = type(error.reason).__name__ if getattr(error, "reason", None) is not None else None
                attempt["headers"] = dict(error.headers.items()) if getattr(error, "headers", None) else {}
            except Exception as error:
                attempt["error_class"] = type(error).__name__
                attempt["error_phase"] = "response_open"
                attempt["outcome"] = "transport_failure"
                attempt["status"] = getattr(error, "code", None)
                attempt["headers"] = dict(error.headers.items()) if getattr(error, "headers", None) else {}
            finally:
                if response is not None:
                    try:
                        response.close()
                    except Exception as close_error:
                        if read_error is None:
                            read_error = close_error
            if read_error is not None:
                attempt["error_class"] = type(read_error).__name__
                attempt["error_phase"] = "response_read"
                attempt["outcome"] = "read_failure"
            elif attempt["outcome"] == "pending":
                attempt["outcome"] = "response_complete"
            body = bytes(response_body)
            attempt["completed_at_monotonic"] = time.monotonic()
            attempt["elapsed_seconds"] = round(attempt["completed_at_monotonic"] - started, 3)
            attempt["body_file"] = self._save_raw(f"{case_name}-integration-attempt-{attempt_number}.json", body)
            attempt["body_bytes_read"] = len(body)
            attempt["body_sha256"] = hashlib.sha256(body).hexdigest()
            if attempt["outcome"] == "read_failure":
                attempt["partial_body_file"] = attempt["body_file"]
                attempt["partial_body_sha256"] = attempt["body_sha256"]
            try:
                parsed = json.loads(body) if body else None
                attempt["json_object"] = isinstance(parsed, dict)
            except (json.JSONDecodeError, UnicodeDecodeError):
                parsed = None
                attempt["json_object"] = False
            if isinstance(parsed, dict):
                attempt["response_json"] = parsed
            activation["attempts"].append(attempt)
            self._save_evidence()
            if attempt["outcome"] in ("transport_failure", "read_failure"):
                activation["result"] = "failed"
                activation["failure"] = "integration response transport failure"
                self._save_evidence()
                self.fail(activation["failure"])
            if attempt["status"] == 503:
                retry_code = parsed.get("code") if isinstance(parsed, dict) else None
                if retry_code not in ("service_starting", "service_stopping"):
                    activation["result"] = "failed"
                    activation["failure"] = "integration returned non-retryable or malformed 503"
                    self._save_evidence()
                    self.fail(activation["failure"])
                attempt["retry_code"] = retry_code
                self._save_evidence()
                if attempt_number == 5:
                    activation["result"] = "failed"
                    activation["failure"] = "integration activation exhausted five valid 503 attempts"
                    self._save_evidence()
                    self.fail(activation["failure"])
                time.sleep(0.2)
                continue
            if attempt["status"] != 200:
                activation["result"] = "failed"
                activation["failure"] = "integration returned unexpected status"
                self._save_evidence()
                self.fail(activation["failure"])
            location = parsed.get("location") if isinstance(parsed, dict) else None
            if not isinstance(parsed, dict) or not isinstance(location, dict) or location.get("directory") != str(self.cwd) or not isinstance(parsed.get("data"), list):
                activation["result"] = "failed"
                activation["failure"] = "integration returned malformed location inventory"
                self._save_evidence()
                self.fail(activation["failure"])
            activation["result"] = "active"
            activation["inventory"] = parsed["data"]
            activation["location"] = location
            self._save_evidence()
            return activation
        self.fail("integration activation did not complete")

    def _root_h_capture_public_state(self, phase="final"):
        if phase in getattr(self, "root_h_capture_stages", set()):
            return
        self.root_h_capture_stages = getattr(self, "root_h_capture_stages", set()) | {phase}
        case_name = getattr(self, "root_h_case_name", "h01")
        self._root_h_provider_snapshot(phase)
        if not hasattr(self, "url"):
            self.evidence["missing_observations"].extend(
                label for label in (f"root_h_{case_name}-{phase}-list", f"root_h_{case_name}-{phase}-active")
                if label not in self.evidence["missing_observations"]
            )
            self._save_evidence()
            return
        encoded = urllib.parse.quote(str(self.cwd), safe="")
        activation = self.evidence["observations"].get(f"root_h_{case_name}-activation", {})
        plugin_inventory = self.evidence["observations"].get(f"root_h_{case_name}-plugin-inventory", {})
        if activation.get("result") == "active" and plugin_inventory.get("validated_active") is True:
            for label, path in (
                (f"{case_name}-catalog-agents", f"/api/agent?location%5Bdirectory%5D={encoded}"),
                (f"{case_name}-catalog-models", f"/api/model?location%5Bdirectory%5D={encoded}"),
            ):
                if f"root_h_{label}" in self.evidence["observations"]:
                    continue
                try:
                    self._root_h_request(label, "GET", path)
                except Exception as error:
                    self.evidence["observations"].setdefault(f"{case_name}_capture_failures", []).append({"observation": f"root_h_{label}", "error_type": type(error).__name__})
        try:
            listing = self._root_h_request(f"{case_name}-{phase}-list", "GET", f"/api/session?directory={encoded}&parentID=null&order=desc&limit=20")["data"]
            chosen_id = getattr(self, "root_h_session_id", None)
            if not getattr(self, "root_h_seeded", False):
                candidates = [item for item in listing if item.get("id") not in getattr(self, "root_h_before_ids", set())]
                if len(candidates) == 1:
                    chosen_id = candidates[0].get("id")
                    self.root_h_session_id = chosen_id
            self.evidence["observations"][f"{case_name}_{phase}_session_summary"] = {"count": len(listing), "ids": [item.get("id") for item in listing], "selected_session_id": chosen_id}
        except Exception as error:
            self.evidence["observations"].setdefault(f"{case_name}_capture_failures", []).append({"observation": f"root_h_{case_name}-{phase}-list", "error_type": type(error).__name__})
            chosen_id = getattr(self, "root_h_session_id", None)
        try:
            active = self._root_h_request(f"{case_name}-{phase}-active", "GET", "/api/session/active")["data"]
            self.evidence["observations"][f"{case_name}_{phase}_active_summary"] = {"active": active}
        except Exception as error:
            self.evidence["observations"].setdefault(f"{case_name}_capture_failures", []).append({"observation": f"root_h_{case_name}-{phase}-active", "error_type": type(error).__name__})
        if chosen_id:
            for suffix, path in (
                ("detail", f"/api/session/{chosen_id}"),
                ("messages", f"/api/session/{chosen_id}/message?order=asc&limit=20"),
                ("inbox", f"/api/session/{chosen_id}/inbox"),
            ):
                try:
                    self._root_h_request(f"{case_name}-{phase}-{suffix}", "GET", path)
                except Exception as error:
                    self.evidence["observations"].setdefault(f"{case_name}_capture_failures", []).append({"observation": f"root_h_{case_name}-{phase}-{suffix}", "error_type": type(error).__name__})
        else:
            self.evidence["missing_observations"].extend(
                label for label in (f"root_h_{case_name}-{phase}-detail", f"root_h_{case_name}-{phase}-messages", f"root_h_{case_name}-{phase}-inbox")
                if label not in self.evidence["missing_observations"]
            )
        if hasattr(self, "root_h_identity"):
            try:
                final_info = self._root_h_request(f"{case_name}-{phase}-info", "GET", "/api/info")
                final_identity = {"version": final_info["version"], "pid": final_info["pid"], "urls": final_info["urls"]}
                self.evidence["observations"][f"{case_name}_server_identity_{phase}"] = {"identity": final_identity, "matches_initial": final_identity == self.root_h_identity}
            except Exception as error:
                self.evidence["observations"].setdefault(f"{case_name}_capture_failures", []).append({"observation": f"root_h_{case_name}-{phase}-info", "error_type": type(error).__name__})
        self._save_evidence()

    def _root_h_case(self, seeded):
        self.root_h_case_name = "h02" if seeded else "h01"
        self.root_h_seeded = seeded
        self.root_h_session_id = None
        self.root_h_before_ids = set()
        self.root_h_received = []
        try:
            self._root_h_case_run(seeded)
        except Exception:
            self._root_h_capture_public_state("pre-release")
            self._root_h_capture_public_state("final")
            raise

    def _root_h_case_run(self, seeded):
        case_name = "h02" if seeded else "h01"
        marker = "ROOTH_SESSION_INPUT" if seeded else "ROOTH_HOME_INPUT"
        title = "ROOTH_PROMPT"
        self._install_runtime_fixture()
        config = {
            "model": "rooth/local", "default_agent": "rooth", "compaction": {"auto": False},
            "agents": {"rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 1}, "title": {"disabled": True}},
            "providers": {"rooth": {"package": "@opencode/ai/providers/openai-compatible", "settings": {"apiKey": "synthetic-rooth-key", "baseURL": "LOCAL_PROVIDER_URL/v1", "transport": "http"}, "models": {"local": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}}}},
        }
        provider_url, barrier, first_chunk, received = self._root_h_fixture()
        config["providers"]["rooth"]["settings"]["baseURL"] = provider_url + "/v1"
        config_path = self.root / "config" / "opencode.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        config_bytes = config_path.read_bytes()
        self.evidence["observations"][f"{case_name}_config"] = {"path": str(config_path), "sha256": hashlib.sha256(config_bytes).hexdigest(), "provider_key": "synthetic; value retained only in private config artifact"}
        self._save_raw(f"{case_name}-config-private.json", config_bytes)
        preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        status = self._root_f_preflight(f"{case_name}_preflight_source_status", preflight)
        self.assertEqual(status["exit_code"], 0)
        self.assertEqual(status["signal"], None)
        self.assertEqual(status["stdout"], "stopped\n")
        self.assertEqual(status["stderr"], "")
        version = self._root_f_preflight(f"{case_name}_preflight_source_version", self.prefix + ["--version"])
        self.assertEqual(version["exit_code"], 0)
        self.assertEqual(version["signal"], None)
        self.assertEqual(version["stdout"], "opencode vlocal\n")
        self.assertEqual(version["stderr"], "")
        initial_info = self._start_server()
        self.assertEqual(initial_info["version"], "local")
        self.assertIsInstance(initial_info["pid"], int)
        self.assertGreater(initial_info["pid"], 0)
        self.assertIsInstance(initial_info["urls"], list)
        self.assertIn(self.url, initial_info["urls"])
        self.root_h_identity = {"version": initial_info["version"], "pid": initial_info["pid"], "urls": initial_info["urls"]}
        self.evidence["observations"][f"{case_name}_server_identity"] = self.root_h_identity
        self._save_evidence()
        encoded = urllib.parse.quote(str(self.cwd), safe="")
        activation = self._root_h_activate_location(encoded)
        self.assertEqual(activation["result"], "active")
        self._root_h_provider_snapshot("activation")
        self.assertEqual(received, [])
        plugin_path = f"/api/plugin?location%5Bdirectory%5D={encoded}"
        plugin_response = self._root_h_request(f"{case_name}-plugins", "GET", plugin_path)
        plugin_data = plugin_response.get("data")
        self.evidence["observations"][f"root_h_{case_name}-plugin-inventory"] = {
            "path": plugin_path,
            "location": plugin_response.get("location"),
            "inventory": plugin_data,
        }
        self._save_evidence()
        plugin_location = plugin_response.get("location")
        self.assertIsInstance(plugin_location, dict)
        self.assertEqual(plugin_location.get("directory"), str(self.cwd))
        self.assertIsInstance(plugin_data, list)
        self.assertTrue(all(isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("state"), dict) and isinstance(item.get("state", {}).get("status"), str) for item in plugin_data))
        plugin_states = {item["id"]: item["state"]["status"] for item in plugin_data}
        self.assertEqual(plugin_states.get("opencode.config.agent"), "active")
        self.assertEqual(plugin_states.get("opencode.config.provider"), "active")
        self.assertFalse(any(status == "failed" for status in plugin_states.values()))
        self.evidence["observations"][f"root_h_{case_name}-plugin-inventory"]["validated_active"] = True
        self._save_evidence()
        self._root_h_provider_snapshot("post-plugin")
        self.assertEqual(received, [])
        self.assertEqual(self.root_h_valid_completions, [])
        agent_url = f"/api/agent?location%5Bdirectory%5D={encoded}"
        model_url = f"/api/model?location%5Bdirectory%5D={encoded}"
        agents = self._root_h_request(f"{case_name}-catalog-agents", "GET", agent_url)["data"]
        models = self._root_h_request(f"{case_name}-catalog-models", "GET", model_url)["data"]
        self.assertTrue(any(item.get("id") == "rooth" and item.get("mode") == "primary" and item.get("hidden") is False and item.get("steps") == 1 and item.get("model") == {"providerID": "rooth", "id": "local"} for item in agents))
        self.assertFalse(any(item.get("id") == "title" for item in agents))
        self.assertTrue(any(item.get("id") == "local" and item.get("modelID") == "local" and item.get("providerID") == "rooth" and item.get("enabled") is True and item.get("capabilities", {}).get("tools") is False and item.get("capabilities", {}).get("input") == ["text"] and item.get("capabilities", {}).get("output") == ["text"] for item in models))
        self._root_h_provider_snapshot("preflight")
        self.assertEqual(received, [])
        self.assertEqual(self.root_h_valid_completions, [])
        session_id = None
        self.root_h_session_id = None
        before = self._root_h_request(f"{case_name}-sessions-before", "GET", f"/api/session?directory={encoded}&parentID=null&order=desc&limit=20")["data"]
        self.assertEqual(before, [])
        self.root_h_before_ids = {entry.get("id") for entry in before}
        if seeded:
            created = self._root_h_request("h02-seed", "POST", "/api/session", {"title": title, "agent": "rooth", "model": {"providerID": "rooth", "id": "local"}, "location": {"directory": str(self.cwd)}})["data"]
            session_id = created["id"]
            self.root_h_session_id = session_id
            self.assertEqual(created["title"], title)
        else:
            self.assertEqual(before, [])
        self._root_h_provider_snapshot("pre-client")
        self.assertEqual(received, [])
        command = self.prefix + (["--server", self.url, "--session", session_id, "--prompt", marker] if seeded else ["--server", self.url, "--prompt", marker])
        self.evidence["observations"][f"{case_name}_client_process"] = {"argv": command, "cwd": str(self.cwd), "environment": self._environment_description(), "spawn_started_at_monotonic": time.monotonic(), "spawn_completed_at_monotonic": None, "frame_found_at_monotonic": None, "partial_frame_found_at_monotonic": None, "quit_key_events": [], "quit_requested_at_monotonic": None, "exit_code": None, "signal": None, "timeout": False, "fallback_termination": False}
        self._save_evidence()
        master, slave = pty.openpty()
        import fcntl, termios, struct
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", FRAME_SIZE[1], FRAME_SIZE[0], 0, 0))
        try:
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdin=slave, stdout=slave, stderr=subprocess.PIPE, close_fds=True, start_new_session=True)
        except OSError as error:
            os.close(slave)
            client = self.evidence["observations"][f"{case_name}_client_process"]
            client.update({"launch_failed": True, "launch_error_type": type(error).__name__, "spawn_completed_at_monotonic": time.monotonic(), "exit_code": None, "signal": None, "timeout": False, "fallback_termination": False, "reaped_at_monotonic": None, "pty_file": self._save_raw(f"{case_name}-client-pty.bin", b""), "stderr_file": self._save_raw(f"{case_name}-client-stderr.txt", "")})
            self._save_evidence()
            os.close(master)
            raise
        self.evidence["observations"][f"{case_name}_client_process"]["spawn_completed_at_monotonic"] = time.monotonic()
        os.close(slave)
        screen, stream = pyte.Screen(*FRAME_SIZE), None
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        transcript = bytearray()
        deadline = time.monotonic() + STARTUP_TIMEOUT
        visible = False
        released = False
        quit_sent = False
        quit_at = None
        failure = None
        try:
            while time.monotonic() < deadline:
                readable, _, _ = select.select([master], [], [], 0.1)
                if readable:
                    try: chunk = os.read(master, 65536)
                    except OSError: chunk = b""
                    if chunk:
                        transcript.extend(chunk)
                        decoded = decoder.decode(chunk)
                        stream.feed(decoded)
                        self._answer_terminal_queries(master, decoded)
                frame = "\n".join(screen.display)
                if "Ask anything…" in frame:
                    self.evidence["observations"][f"{case_name}_client_process"].setdefault("prefilled_frame", frame)
                if first_chunk.is_set() and "STREAM_FIRST" in frame and not visible:
                    visible = True
                    self.evidence["observations"][f"{case_name}_client_process"]["partial_frame_found_at_monotonic"] = time.monotonic()
                    self.evidence["observations"][f"{case_name}_client_process"]["partial_frame"] = frame
                    self._root_h_capture_public_state("pre-release")
                    barrier.set()
                    released = True
                    self._save_evidence()
                if visible and "STREAM_FIRST" in frame and "STREAM_LAST" in frame and not quit_sent:
                    self.evidence["observations"][f"{case_name}_client_process"]["frame_found_at_monotonic"] = time.monotonic()
                    self.evidence["observations"][f"{case_name}_client_process"]["decoded_frame"] = frame
                    self.evidence["observations"][f"{case_name}_client_process"]["quit_requested_at_monotonic"] = time.monotonic()
                    self.evidence["observations"][f"{case_name}_client_process"]["quit_key_events"].append({"key": "ctrl-x", "requested_at_monotonic": self.evidence["observations"][f"{case_name}_client_process"]["quit_requested_at_monotonic"]})
                    self._save_evidence()
                    os.write(master, b"\x18")
                    time.sleep(0.2)
                    self.evidence["observations"][f"{case_name}_client_process"]["quit_key_events"].append({"key": "q", "requested_at_monotonic": time.monotonic()})
                    self._save_evidence()
                    os.write(master, b"q")
                    quit_sent = True
                    quit_at = time.monotonic()
                    self.evidence["observations"][f"{case_name}_client_process"]["quit_sent_at_monotonic"] = quit_at
                    self._save_evidence()
                if quit_sent and process.poll() is not None:
                    break
                if quit_sent and quit_at is not None and time.monotonic() - quit_at > SHUTDOWN_TIMEOUT:
                    failure = "client did not exit after normal quit"
                    break
                if process.poll() is not None and not quit_sent:
                    failure = "client exited before streaming response was visible"
                    break
            if first_chunk.wait(0):
                if not visible: failure = failure or "first stream chunk was not visible in the VT viewport"
            else:
                failure = failure or "provider did not receive a completion request"
            if not quit_sent and process.poll() is None and "Ask anything…" in "\n".join(screen.display):
                self.evidence["observations"][f"{case_name}_client_process"]["quit_requested_at_monotonic"] = time.monotonic()
                self.evidence["observations"][f"{case_name}_client_process"]["quit_key_events"].append({"key": "ctrl-x", "requested_at_monotonic": self.evidence["observations"][f"{case_name}_client_process"]["quit_requested_at_monotonic"]})
                self._save_evidence()
                os.write(master, b"\x18"); time.sleep(0.2)
                self.evidence["observations"][f"{case_name}_client_process"]["quit_key_events"].append({"key": "q", "requested_at_monotonic": time.monotonic()})
                self._save_evidence()
                os.write(master, b"q")
                quit_sent = True
                quit_at = time.monotonic()
                self.evidence["observations"][f"{case_name}_client_process"]["quit_sent_at_monotonic"] = quit_at
            if process.poll() is None:
                try: code = process.wait(timeout=SHUTDOWN_TIMEOUT)
                except subprocess.TimeoutExpired:
                    failure = failure or "client shutdown timed out"
                    code = None
            else: code = process.returncode
            stderr = process.stderr.read().decode("utf-8", errors="replace") if process.poll() is not None else None
            client = self.evidence["observations"][f"{case_name}_client_process"]
            client.update({"exit_code": code if code is not None else process.returncode, "signal": -process.returncode if process.returncode is not None and process.returncode < 0 else None, "timeout": code is None, "fallback_termination": False, "pty_file": self._save_raw(f"{case_name}-client-pty.bin", bytes(transcript)), "final_frame": "\n".join(screen.display)})
            if stderr is not None:
                client["stderr_file"] = self._save_raw(f"{case_name}-client-stderr.txt", stderr)
            self._save_evidence()
            if failure: self.fail(failure)
            self.assertEqual(process.returncode, 0)
            self.assertTrue(visible)
            self.assertEqual(code, 0)
            self.assertEqual(len(self.root_h_valid_completions), 1)
            self.assertEqual(len(received) - len(self.root_h_valid_completions), 0)
            request = received[0]
            request_body = json.loads(request["body"])
            self.assertEqual(request["method"], "POST")
            self.assertEqual(request["path"], "/v1/chat/completions")
            self.assertEqual(request_body.get("model"), "local")
            self.assertIs(request_body.get("stream"), True)
            self.assertTrue(any(message.get("role") == "user" and marker in str(message.get("content", "")) for message in request_body.get("messages", [])))
            public_request = {"method": request["method"], "path": request["path"], "body_sha256": hashlib.sha256(request["body"].encode()).hexdigest(), "response_stream_sha256": hashlib.sha256(bytes(request["stream"])).hexdigest(), "model": request_body.get("model"), "stream": request_body.get("stream"), "user_marker_present": True, "total_count": len(received), "valid_completion_count": len(self.root_h_valid_completions), "other_request_count": len(received) - len(self.root_h_valid_completions), "started_at_monotonic": request["started_at_monotonic"], "completed_at_monotonic": request.get("completed_at_monotonic")}
            self.evidence["observations"][f"{case_name}_provider"] = public_request
            self._save_evidence()
            if not seeded:
                after = self._root_h_request("h01-sessions-after", "GET", f"/api/session?directory={encoded}&parentID=null&order=desc&limit=20")["data"]
                added = [item for item in after if item.get("id") not in {entry.get("id") for entry in before}]
                self.assertEqual(len(added), 1)
                session_id = added[0]["id"]
                self.root_h_session_id = session_id
            detail = self._root_h_request(f"{case_name}-detail", "GET", f"/api/session/{session_id}")["data"]
            self.assertEqual(detail["id"], session_id)
            self.assertEqual(detail["location"]["directory"], str(self.cwd))
            self.assertEqual(detail["agent"], "rooth")
            self.assertIsInstance(detail["model"], dict)
            self.assertEqual(detail["model"].get("providerID"), "rooth")
            self.assertEqual(detail["model"].get("id"), "local")
            if "variant" in detail["model"]:
                self.assertIsInstance(detail["model"]["variant"], str)
            if seeded: self.assertEqual(detail["title"], title)
            messages = self._root_h_request(f"{case_name}-messages", "GET", f"/api/session/{session_id}/message?order=asc&limit=20")["data"]
            users = [message for message in messages if message.get("type") == "user"]
            assistants = [message for message in messages if message.get("type") == "assistant" and message.get("time", {}).get("completed") is not None]
            self.assertEqual(len(users), 1)
            self.assertEqual(users[0].get("text"), marker)
            self.assertEqual(len(assistants), 1)
            self.assertEqual(assistants[0].get("agent"), "rooth")
            self.assertIsInstance(assistants[0].get("model"), dict)
            self.assertEqual(assistants[0]["model"].get("providerID"), "rooth")
            self.assertEqual(assistants[0]["model"].get("id"), "local")
            if "variant" in assistants[0]["model"]:
                self.assertIsInstance(assistants[0]["model"]["variant"], str)
            self.assertEqual("".join(item.get("text", "") for item in assistants[0].get("content", []) if item.get("type") == "text"), "STREAM_FIRST STREAM_LAST")
            self.assertEqual(assistants[0].get("finish"), "stop")
            self.assertIsNone(assistants[0].get("error"))
            self.assertEqual(self._root_h_request(f"{case_name}-inbox", "GET", f"/api/session/{session_id}/inbox")["data"], [])
            self.assertEqual(self._root_h_request(f"{case_name}-active", "GET", "/api/session/active")["data"], {})
            info = self._get(f"{case_name}-final")
            self.assertEqual(info["version"], self.root_h_identity["version"])
            self.assertGreater(info["pid"], 0)
            self.assertIn(self.url, info["urls"])
            final_identity = {"version": info["version"], "pid": info["pid"], "urls": info["urls"]}
            self.assertEqual(final_identity, self.root_h_identity)
            self.evidence["observations"][f"{case_name}_acceptance"] = {"session_id": session_id, "user_count": len(users), "completed_assistant_count": len(assistants), "inbox_empty": True, "active_empty": True, "partial_visible_before_release": visible, "provider_request_count": len(received), "valid_completion_request_count": len(self.root_h_valid_completions), "other_provider_request_count": len(received) - len(self.root_h_valid_completions), "accepted": False, "pending_final_lifecycle_audit": True}
            self._save_evidence()
        finally:
            client = self.evidence["observations"][f"{case_name}_client_process"]
            client["pre_cleanup_frame"] = "\n".join(screen.display)
            client["pre_cleanup_observed_at_monotonic"] = time.monotonic()
            client["pre_cleanup_pty_file"] = self._save_raw(f"{case_name}-client-pre-cleanup-pty.bin", bytes(transcript))
            self._save_evidence()
            self._root_h_capture_public_state("pre-release")
            barrier.set()
            self._root_h_capture_public_state("final")
            if process.poll() is None:
                fallback_at = time.monotonic()
                process.terminate()
                try: process.wait(timeout=2)
                except subprocess.TimeoutExpired: process.kill(); process.wait()
                self.evidence["observations"][f"{case_name}_client_process"]["fallback_termination"] = True
                self.evidence["observations"][f"{case_name}_client_process"]["fallback_termination_at_monotonic"] = fallback_at
            if process.poll() is not None:
                client = self.evidence["observations"][f"{case_name}_client_process"]
                client.update({"exit_code": process.returncode, "signal": -process.returncode if process.returncode < 0 else None, "reaped_at_monotonic": time.monotonic()})
                if "pty_file" not in client:
                    client["pty_file"] = self._save_raw(f"{case_name}-client-pty.bin", bytes(transcript))
                    client["final_frame"] = "\n".join(screen.display)
                if "stderr_file" not in client:
                    stderr = process.stderr.read().decode("utf-8", errors="replace")
                    client["stderr_file"] = self._save_raw(f"{case_name}-client-stderr.txt", stderr)
                process.stderr.close()
                self._save_evidence()
            elif process.poll() is None:
                client = self.evidence["observations"][f"{case_name}_client_process"]
                client["exit_code"] = None
                client["signal"] = None
                client["reaped_at_monotonic"] = None
                client["timeout"] = True
                client["pty_file"] = self._save_raw(f"{case_name}-client-pty.bin", bytes(transcript))
                client["final_frame"] = "\n".join(screen.display)
            if hasattr(self, "root_h_fixture_server"):
                self.root_h_fixture_server.shutdown()
                self.root_h_fixture_server.server_close()
            self._root_h_provider_snapshot("final")

    def test_h01_home_prompt_streams_answer(self):
        self._root_h_case(False)

    def test_h02_existing_session_prompt_streams_answer(self):
        self._root_h_case(True)

    def _root_f_request(self, label, method, path, payload=None):
        token = base64.b64encode(f"opencode:{self.password}".encode()).decode()
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(self.url + path, data=data, method=method)
        request.add_header("Authorization", "Basic " + token)
        if payload is not None:
            request.add_header("Content-Type", "application/json")
        started = time.monotonic()
        observation = {"method": method, "path": path, "status": None, "started_at_monotonic": started}
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                observation["status"] = response.status
                body = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            observation["status"] = error.code
            body = error.read().decode("utf-8", errors="replace")
        except urllib.error.URLError as error:
            observation["transport_error"] = str(error.reason)
            body = ""
        observation["elapsed_seconds"] = round(time.monotonic() - started, 3)
        observation["completed_at_monotonic"] = time.monotonic()
        self._save_raw(f"rootf-{label}.json", body)
        observation["body_file"] = f"{self.case_id}-rootf-{label}.json"
        self.evidence["observations"][f"rootf_{label}"] = observation
        self._save_evidence()
        self.assertEqual(observation["status"], 200, f"{method} {path} must succeed")
        return json.loads(body)

    def _root_f_snapshot(self, label, sessions):
        observed = {}
        for name, expected in sessions.items():
            detail = self._root_f_request(f"{label}-{name}-detail", "GET", f"/api/session/{expected['id']}")["data"]
            self.assertEqual(detail["id"], expected["id"])
            self.assertEqual(detail["title"], expected["title"])
            self.assertEqual(detail["location"]["directory"], expected["directory"])
            message_response = self._root_f_request(f"{label}-{name}-messages", "GET", f"/api/session/{expected['id']}/message?limit=20")
            messages = message_response["data"]
            self.assertIn("cursor", message_response)
            inbox = self._root_f_request(f"{label}-{name}-inbox", "GET", f"/api/session/{expected['id']}/inbox")["data"]
            self.assertEqual(messages, [])
            self.assertEqual(inbox, [])
            observed[name] = {"id": detail["id"], "title": detail["title"], "location": detail["location"], "messages": messages, "inbox": inbox}
        list_response = self._root_f_request(f"{label}-list", "GET", "/api/session?limit=20")
        listing = list_response["data"]
        self.assertIn("cursor", list_response)
        self.assertTrue({item["id"] for item in listing}.issuperset(item["id"] for item in sessions.values()))
        active = self._root_f_request(f"{label}-active", "GET", "/api/session/active")["data"]
        self.assertEqual(active, {})
        info = self._get(f"rootf-{label}")
        self.assertEqual(info["version"], "local")
        self.assertIsInstance(info["pid"], int)
        self.assertGreater(info["pid"], 0)
        self.assertIsInstance(info["urls"], list)
        self.assertIn(self.url, info["urls"])
        self.assertEqual({"version": info["version"], "pid": info["pid"], "urls": info["urls"]}, self.rootf_identity)
        self.assertEqual(info["pid"], self.pid)
        self.evidence["observations"][f"rootf_{label}_snapshot"] = {
            "sessions": observed,
            "listed_ids": [item["id"] for item in listing],
            "active": active,
            "pid": info["pid"],
            "urls": info.get("urls"),
        }
        self._save_evidence()

    def _root_f_terminal(self, phase, session, expected_directory):
        command = self.prefix + ["--server", self.url, "--session", session["id"]]
        observation = {
            "argv": command,
            "cwd": str(self.cwd),
            "environment": self._environment_description(),
            "exit_code": None,
            "signal": None,
            "timeout": False,
            "fallback_termination": False,
            "decoded_frame": None,
            "frame_size": list(ROOT_F_FRAME_SIZE),
            "started_at_monotonic": time.monotonic(),
        }
        self.evidence["observations"][f"rootf_{phase}_client_process"] = observation
        self._save_evidence()
        master, slave = pty.openpty()
        import fcntl
        import termios
        import struct

        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROOT_F_FRAME_SIZE[1], ROOT_F_FRAME_SIZE[0], 0, 0))
        try:
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdin=slave, stdout=slave, stderr=subprocess.PIPE, close_fds=True, start_new_session=True)
        except OSError as error:
            observation.update({"launch_error": str(error), "launch_failed_at_monotonic": time.monotonic(), "exit_code": None, "signal": None})
            observation["stdout_file"] = self._save_raw(f"rootf-{phase}-stdout.txt", "")
            observation["stderr_file"] = self._save_raw(f"rootf-{phase}-stderr.txt", "")
            self._save_evidence()
            os.close(master)
            os.close(slave)
            raise
        os.close(slave)
        screen = pyte.Screen(*ROOT_F_FRAME_SIZE)
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        transcript = bytearray()
        deadline = time.monotonic() + STARTUP_TIMEOUT
        started = time.monotonic()
        sent_quit = False
        quit_at = None
        timed_out = True
        try:
            while True:
                now = time.monotonic()
                if not sent_quit and now >= deadline:
                    break
                if sent_quit and now - quit_at >= SHUTDOWN_TIMEOUT:
                    break
                readable, _, _ = select.select([master], [], [], 0.1)
                if readable:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        chunk = b""
                    if chunk:
                        transcript.extend(chunk)
                        decoded = decoder.decode(chunk)
                        stream.feed(decoded)
                        self._answer_terminal_queries(master, decoded)
                frame = "\n".join(screen.display)
                lines = screen.display
                footer = next((line[:118] for line in lines if "commands" in line[:118].lower()), "")
                title_visible = any(session["title"] in line[-42:] for line in lines)
                if not sent_quit and title_visible and expected_directory in footer:
                    observation["decoded_frame"] = frame
                    observation["selection_frame_found_at_monotonic"] = time.monotonic()
                    observation["selected_title_rightmost_42_columns"] = True
                    observation["footer_directory_and_commands_same_row"] = True
                    self._save_evidence()
                    observation["before_quit_at_monotonic"] = time.monotonic()
                    self._save_evidence()
                    os.write(master, b"\x18")
                    time.sleep(0.2)
                    os.write(master, b"q")
                    sent_quit = True
                    quit_at = time.monotonic()
                if process.poll() is not None:
                    timed_out = False
                    break
            if not sent_quit:
                observation["decoded_frame"] = "\n".join(screen.display)
                self.fail(f"{phase} public selection frame was not rendered")
            try:
                code = process.wait(timeout=max(0, SHUTDOWN_TIMEOUT - (time.monotonic() - quit_at)))
            except subprocess.TimeoutExpired:
                observation["shutdown_timeout_at_monotonic"] = time.monotonic()
                self.fail(f"{phase} TUI did not exit normally within shutdown limit")
            observation["client_exit_at_monotonic"] = time.monotonic()
            observation["exit_code"] = code
            observation["signal"] = -code if code < 0 else None
            self._save_evidence()
            stderr = process.stderr.read().decode("utf-8", errors="replace").replace(self.password, "<redacted>")
            observation.update({
                "exit_code": code,
                "signal": -code if code < 0 else None,
                "timeout": False,
                "startup_elapsed_seconds": round((quit_at or time.monotonic()) - started, 3),
                "shutdown_elapsed_seconds": round(time.monotonic() - quit_at, 3),
                "stderr_fatal_diagnostic": bool(re.search(r"fatal|panic|uncaught exception", stderr, re.I)),
                "pty_stdout_file": self._save_raw(f"rootf-{phase}-pty.bin", bytes(transcript)),
                "stderr_file": self._save_raw(f"rootf-{phase}-stderr.txt", stderr),
            })
            self._save_raw(f"rootf-{phase}-frame.txt", observation["decoded_frame"] or "")
            self.assertEqual(code, 0)
            self.assertIsNone(observation["signal"])
            self.assertFalse(observation["stderr_fatal_diagnostic"])
        finally:
            if process.poll() is None:
                observation["timeout"] = timed_out
                observation["fallback_termination"] = True
                observation["fallback_termination_at_monotonic"] = time.monotonic()
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                observation["fallback_reaped_at_monotonic"] = time.monotonic()
            if process.poll() is not None and observation["exit_code"] is None:
                code = process.returncode
                observation["client_exit_at_monotonic"] = time.monotonic()
                stderr = process.stderr.read().decode("utf-8", errors="replace").replace(self.password, "<redacted>")
                observation.update({"exit_code": code, "signal": -code if code < 0 else None, "pty_stdout_file": self._save_raw(f"rootf-{phase}-pty.bin", bytes(transcript)), "stderr_file": self._save_raw(f"rootf-{phase}-stderr.txt", stderr), "decoded_frame": "\n".join(screen.display)})
                self._save_raw(f"rootf-{phase}-frame.txt", observation["decoded_frame"])
            self._save_evidence()
            process.stderr.close()
            os.close(master)

    def _root_f_preflight(self, label, command):
        started = time.monotonic()
        observation = {"argv": command, "started_at_monotonic": started, "timed_out": False, "launch_failed": False}
        try:
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        except OSError as error:
            observation.update({"launch_failed": True, "failure": str(error), "completed_at_monotonic": time.monotonic(), "exit_code": None, "signal": None, "stdout": "", "stderr": "", "missing_process_output": True})
            self.evidence["observations"][label] = observation
            self._save_raw(f"{label}-stdout.txt", "")
            self._save_raw(f"{label}-stderr.txt", "")
            self._save_evidence()
            return observation
        try:
            stdout, stderr = process.communicate(timeout=STARTUP_TIMEOUT)
        except subprocess.TimeoutExpired as error:
            observation["timed_out"] = True
            partial_stdout = error.stdout or ""
            partial_stderr = error.stderr or ""
            if isinstance(partial_stdout, bytes):
                partial_stdout = partial_stdout.decode("utf-8", errors="replace")
            if isinstance(partial_stderr, bytes):
                partial_stderr = partial_stderr.decode("utf-8", errors="replace")
            observation.update({"timeout_at_monotonic": time.monotonic(), "partial_stdout": partial_stdout, "partial_stderr": partial_stderr})
            process.kill()
            stdout, stderr = process.communicate()
            observation["killed_for_timeout"] = True
            observation["reaped_after_timeout"] = process.poll() is not None
        observation.update({
            "exit_code": process.returncode,
            "signal": -process.returncode if process.returncode is not None and process.returncode < 0 else None,
            "stdout": stdout,
            "stderr": stderr,
            "completed_at_monotonic": time.monotonic(),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        })
        observation["stdout_file"] = self._save_raw(f"{label}-stdout.txt", stdout)
        observation["stderr_file"] = self._save_raw(f"{label}-stderr.txt", stderr)
        if observation["timed_out"]:
            observation["failure"] = "command timed out; captured partial output and killed/reaped process"
        self.evidence["observations"][label] = observation
        self._save_evidence()
        return observation

    def _root_g_request(self, label, method, path, payload=None):
        token = base64.b64encode(f"opencode:{self.password}".encode()).decode()
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(self.url + path, data=data, method=method)
        request.add_header("Authorization", "Basic " + token)
        if payload is not None:
            request.add_header("Content-Type", "application/json")
        observation = {"method": method, "path": path, "status": None}
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                observation["status"] = response.status
                body = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            observation["status"] = error.code
            body = error.read().decode("utf-8", errors="replace")
        except urllib.error.URLError as error:
            observation["transport_error"] = str(error.reason)
            body = ""
        self._save_raw(f"rootg-{label}.json", body)
        observation["body_file"] = f"{self.case_id}-rootg-{label}.json"
        self.evidence["observations"][f"rootg_{label}"] = observation
        self._save_evidence()
        self.assertEqual(observation["status"], 200, f"{method} {path} must succeed")
        return json.loads(body)

    def _root_g_snapshot(self, label, sessions):
        observed = {}
        for name, expected in sessions.items():
            detail = self._root_g_request(f"{label}-{name}-detail", "GET", f"/api/session/{expected['id']}")["data"]
            self.assertEqual((detail["id"], detail["title"], detail["location"]["directory"]),
                             (expected["id"], expected["title"], expected["directory"]))
            messages = self._root_g_request(f"{label}-{name}-messages", "GET", f"/api/session/{expected['id']}/message?limit=20")
            self.assertIn("cursor", messages)
            self.assertEqual(messages["data"], [])
            inbox = self._root_g_request(f"{label}-{name}-inbox", "GET", f"/api/session/{expected['id']}/inbox")["data"]
            self.assertEqual(inbox, [])
            observed[name] = {"id": detail["id"], "title": detail["title"], "location": detail["location"], "messages": messages["data"], "inbox": inbox}
        listing = self._root_g_request(f"{label}-list", "GET", "/api/session?limit=20")
        self.assertIn("cursor", listing)
        listed_by_id = {item["id"]: item for item in listing["data"]}
        for expected in sessions.values():
            self.assertIn(expected["id"], listed_by_id)
            self.assertEqual(listed_by_id[expected["id"]]["title"], expected["title"])
            self.assertEqual(listed_by_id[expected["id"]]["location"]["directory"], expected["directory"])
        active = self._root_g_request(f"{label}-active", "GET", "/api/session/active")["data"]
        self.assertEqual(active, {})
        info = self._get(f"rootg-{label}")
        self.assertEqual(info["version"], "local")
        self.assertIsInstance(info["pid"], int)
        self.assertGreater(info["pid"], 0)
        self.assertIsInstance(info["urls"], list)
        self.assertIn(self.url, info["urls"])
        self.assertEqual({"version": info["version"], "pid": info["pid"], "urls": info["urls"]}, self.rootg_identity)
        observed["active"] = active
        observed["listed_ids"] = list(listed_by_id)
        observed["pid"] = info["pid"]
        observed["urls"] = info["urls"]
        self.evidence["observations"][f"rootg_{label}_snapshot"] = observed
        self._save_evidence()

    def _root_g_terminal(self, phase, cwd, args, expected_title=None, expected_directory=None, home=False):
        command = self.prefix + ["--server", self.url] + args
        observation = {"argv": command, "cwd": str(cwd), "environment": self._environment_description(), "exit_code": None,
                       "signal": None, "timeout": False, "fallback_termination": False, "decoded_frame": None,
                       "frame_size": [160, 30], "intermediate_frames": []}
        self.evidence["observations"][f"rootg_{phase}_client_process"] = observation
        observation["spawn_started_at_monotonic"] = time.monotonic()
        self._save_evidence()
        master, slave = pty.openpty()
        import fcntl
        import termios
        import struct
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 160, 0, 0))
        try:
            process = subprocess.Popen(command, cwd=cwd, env=self.env, stdin=slave, stdout=slave, stderr=subprocess.PIPE,
                                       close_fds=True, start_new_session=True)
        except OSError as error:
            observation.update({"launch_failed_at_monotonic": time.monotonic(), "launch_error": str(error), "exit_code": None, "signal": None})
            observation["pty_stdout_file"] = self._save_raw(f"rootg-{phase}-pty.bin", b"")
            observation["stderr_file"] = self._save_raw(f"rootg-{phase}-stderr.txt", "")
            self._save_evidence()
            os.close(master)
            os.close(slave)
            raise
        observation["spawn_completed_at_monotonic"] = time.monotonic()
        self._save_evidence()
        os.close(slave)
        screen = pyte.Screen(160, 30)
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        transcript = bytearray()
        started = time.monotonic()
        deadline = started + STARTUP_TIMEOUT
        sent_quit = False
        quit_at = None
        timed_out = True
        previous_frame = ""
        try:
            while True:
                now = time.monotonic()
                if not sent_quit and now >= deadline:
                    break
                if sent_quit and now - quit_at >= SHUTDOWN_TIMEOUT:
                    break
                readable, _, _ = select.select([master], [], [], 0.1)
                if readable:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        chunk = b""
                    if chunk:
                        transcript.extend(chunk)
                        decoded = decoder.decode(chunk)
                        stream.feed(decoded)
                        self._answer_terminal_queries(master, decoded)
                frame = "\n".join(screen.display)
                if frame != previous_frame and frame.strip():
                    observation["intermediate_frames"].append({"frame": frame, "observed_at_monotonic": time.monotonic()})
                    self._save_raw(f"rootg-{phase}-intermediate-{len(observation['intermediate_frames']):04d}.txt", frame)
                    self._save_evidence()
                previous_frame = frame
                if not sent_quit:
                    lines = screen.display
                    footer = next((line for line in lines if "commands" in line.lower()), "")
                    if home:
                        accepted = "Ask anything…" in frame and "commands" in footer and expected_directory in footer
                    else:
                        accepted = (expected_title in "\n".join(line[-42:] for line in lines)
                                    and expected_directory in footer and "commands" in footer)
                    if accepted:
                        observation["decoded_frame"] = frame
                        observation["frame_found_at_monotonic"] = time.monotonic()
                        observation["frame_acceptance"] = "home" if home else "selected_session"
                        self._save_evidence()
                        observation["quit_requested_at_monotonic"] = time.monotonic()
                        self._save_evidence()
                        os.write(master, b"\x18")
                        time.sleep(0.2)
                        os.write(master, b"q")
                        observation["quit_sequence_completed_at_monotonic"] = time.monotonic()
                        self._save_evidence()
                        sent_quit = True
                        quit_at = time.monotonic()
                if process.poll() is not None:
                    timed_out = False
                    observation["reaped_at_monotonic"] = time.monotonic()
                    observation["exit_code"] = process.returncode
                    observation["signal"] = -process.returncode if process.returncode < 0 else None
                    self._save_evidence()
                    break
            if not sent_quit:
                observation["decoded_frame"] = "\n".join(screen.display)
                observation["frame_not_found_at_monotonic"] = time.monotonic()
                self._save_evidence()
                self.fail(f"{phase} required public UI state was not rendered")
            try:
                code = process.wait(timeout=max(0, SHUTDOWN_TIMEOUT - (time.monotonic() - quit_at)))
            except subprocess.TimeoutExpired:
                self.fail(f"{phase} TUI did not exit within shutdown limit")
            stderr = process.stderr.read().decode("utf-8", errors="replace").replace(self.password, "<redacted>")
            observation.update({"exit_code": code, "signal": -code if code < 0 else None, "timeout": False,
                                "reaped_at_monotonic": time.monotonic(),
                                "startup_elapsed_seconds": round((quit_at or time.monotonic()) - started, 3),
                                "shutdown_elapsed_seconds": round(time.monotonic() - quit_at, 3),
                                "pty_stdout_file": self._save_raw(f"rootg-{phase}-pty.bin", bytes(transcript)),
                                "stderr_file": self._save_raw(f"rootg-{phase}-stderr.txt", stderr)})
            self._save_raw(f"rootg-{phase}-frame.txt", observation["decoded_frame"] or "")
            self._save_evidence()
            self.assertEqual(code, 0)
            self.assertIsNone(observation["signal"])
        finally:
            if process.poll() is None:
                observation["timeout"] = timed_out
                observation["fallback_termination"] = True
                observation["fallback_termination_at_monotonic"] = time.monotonic()
                self._save_evidence()
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                observation["reaped_at_monotonic"] = time.monotonic()
            if process.poll() is not None and "pty_stdout_file" not in observation:
                code = process.returncode
                stderr = process.stderr.read().decode("utf-8", errors="replace").replace(self.password, "<redacted>")
                observation.update({"exit_code": code, "signal": -code if code < 0 else None,
                                    "reaped_at_monotonic": observation.get("reaped_at_monotonic", time.monotonic()),
                                    "pty_stdout_file": self._save_raw(f"rootg-{phase}-pty.bin", bytes(transcript)),
                                    "stderr_file": self._save_raw(f"rootg-{phase}-stderr.txt", stderr)})
                if observation["decoded_frame"] is None:
                    observation["decoded_frame"] = "\n".join(screen.display)
            self._save_evidence()
            process.stderr.close()
            os.close(master)

    def test_g01_g02_continue_selects_latest_and_empty_location_home(self):
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        empty_cwd = self.root / "empty"
        outside_directory = self.root / "other"
        empty_cwd.mkdir()
        outside_directory.mkdir()
        for directory in (self.cwd, empty_cwd):
            (directory / "bunfig.toml").write_bytes(Path(runtime["bunfig_path"]).read_bytes())
            (directory / "tsconfig.json").write_bytes(Path(runtime["tsconfig_path"]).read_bytes())
            os.symlink(runtime["node_modules_path"], directory / "node_modules", target_is_directory=True)
        self.runtime_fixture = {"expected": {"bunfig_sha256": runtime["bunfig_sha256"], "tsconfig_sha256": runtime["tsconfig_sha256"], "node_modules_target": runtime["node_modules_path"]}, "launch_directories": {}}
        for label, directory in (("cwd", self.cwd), ("empty", empty_cwd)):
            self.runtime_fixture["launch_directories"][label] = {"path": str(directory), "bunfig_sha256": hashlib.sha256((directory / "bunfig.toml").read_bytes()).hexdigest(),
                "tsconfig_sha256": hashlib.sha256((directory / "tsconfig.json").read_bytes()).hexdigest(), "node_modules_target": os.readlink(directory / "node_modules")}
        self.evidence["observations"]["rootg_source_runtime_fixtures"] = self.runtime_fixture
        self._save_evidence()
        for fixture in self.runtime_fixture["launch_directories"].values():
            self.assertEqual(fixture["bunfig_sha256"], runtime["bunfig_sha256"])
            self.assertEqual(fixture["tsconfig_sha256"], runtime["tsconfig_sha256"])
            self.assertEqual(fixture["node_modules_target"], runtime["node_modules_path"])
        version = self.prefix + ["--version"]
        status_result = self._root_f_preflight("rootg_preflight_source_status", preflight)
        self.assertEqual((status_result["exit_code"], status_result["stdout"], status_result["stderr"]), (0, "stopped\n", ""))
        version_result = self._root_f_preflight("rootg_preflight_source_version", version)
        self.assertEqual((version_result["exit_code"], version_result["stdout"], version_result["stderr"]), (0, "opencode vlocal\n", ""))
        initial = self._start_server()
        self.rootg_identity = {"version": initial["version"], "pid": initial["pid"], "urls": initial["urls"]}
        self.assertEqual(initial["version"], "local")
        sessions = {}
        for name, title, directory in (("one", "ROOTG_ONE", self.cwd), ("two", "ROOTG_TWO", self.cwd), ("outside", "ROOTG_OUTSIDE", outside_directory)):
            created = self._root_g_request(f"create-{name}", "POST", "/api/session", {"title": title, "location": {"directory": str(directory)}})["data"]
            self.assertEqual(created["title"], title)
            self.assertEqual(created["location"]["directory"], str(directory))
            sessions[name] = {"id": created["id"], "title": title, "directory": str(directory), "updated": created["time"]["updated"]}
        latest = max((sessions["one"], sessions["two"]), key=lambda item: (item["updated"], item["id"]))
        outside_is_newer = (sessions["outside"]["updated"], sessions["outside"]["id"]) > (latest["updated"], latest["id"])
        self.evidence["observations"]["rootg_order_precondition"] = {"selected_cwd_id": latest["id"], "selected_cwd_updated": latest["updated"],
            "outside_id": sessions["outside"]["id"], "outside_updated": sessions["outside"]["updated"], "outside_is_newer": outside_is_newer}
        self._save_evidence()
        self.assertTrue(outside_is_newer, "outside decoy must be newer than the expected cwd winner")
        query = urllib.parse.urlencode({"directory": str(self.cwd), "parentID": "null", "order": "desc", "limit": "20"})
        listed = self._root_g_request("cwd-list", "GET", "/api/session?" + query)
        self.assertIn("cursor", listed)
        self.assertEqual(listed["data"][0]["id"], latest["id"])
        self.assertNotIn(sessions["outside"]["id"], [item["id"] for item in listed["data"]])
        first_query = urllib.parse.urlencode({"directory": str(self.cwd), "parentID": "null", "order": "desc", "limit": "1"})
        first = self._root_g_request("cwd-first", "GET", "/api/session?" + first_query)
        self.assertEqual(first["data"][0]["id"], latest["id"])
        self.root_g_snapshot = {key: {k: value[k] for k in ("id", "title", "directory")} for key, value in sessions.items()}
        self._root_g_snapshot("before_g01", self.root_g_snapshot)
        self._root_g_terminal("g01", self.cwd, ["--continue"], latest["title"], str(self.cwd))
        self._root_g_snapshot("after_g01", self.root_g_snapshot)
        empty_query = urllib.parse.urlencode({"directory": str(self.root / "empty"), "parentID": "null", "order": "desc", "limit": "20"})
        empty = self._root_g_request("empty-list", "GET", "/api/session?" + empty_query)
        self.assertIn("cursor", empty)
        self.assertEqual(empty["data"], [])
        session_ids_before_g02 = set(self.evidence["observations"]["rootg_after_g01_snapshot"]["listed_ids"])
        self._root_g_terminal("g02", empty_cwd, ["--continue"], expected_directory=str(empty_cwd), home=True)
        self._root_g_snapshot("after_g02", self.root_g_snapshot)
        session_ids_after_g02 = set(self.evidence["observations"]["rootg_after_g02_snapshot"]["listed_ids"])
        self.assertEqual(session_ids_after_g02, session_ids_before_g02, "G02 must not create or remove sessions")
        empty_after = self._root_g_request("empty-list-after", "GET", "/api/session?" + empty_query)
        self.assertIn("cursor", empty_after)
        self.assertEqual(empty_after["data"], [])
        self.evidence["observations"]["rootg_acceptance"] = {"selected_latest_cwd_id": latest["id"], "outside_decoy_newer": outside_is_newer,
            "g01_frame": self.evidence["observations"]["rootg_g01_client_process"].get("frame_acceptance"),
            "g02_frame": self.evidence["observations"]["rootg_g02_client_process"].get("frame_acceptance"), "empty_list_before": empty["data"],
            "empty_list_after": empty_after["data"], "session_ids_before_g02": sorted(session_ids_before_g02),
            "session_ids_after_g02": sorted(session_ids_after_g02), "g02_created_no_session": session_ids_after_g02 == session_ids_before_g02}
        self._save_evidence()
        self.assertEqual(self.evidence["observations"]["rootg_acceptance"]["g01_frame"], "selected_session")
        self.assertEqual(self.evidence["observations"]["rootg_acceptance"]["g02_frame"], "home")
        self.assertTrue(self.evidence["observations"]["rootg_acceptance"]["g02_created_no_session"])
        final_fixtures = {}
        for label, directory in (("cwd", self.cwd), ("empty", empty_cwd)):
            node_modules = directory / "node_modules"
            final_fixtures[label] = {"path": str(directory),
                "bunfig_sha256": hashlib.sha256((directory / "bunfig.toml").read_bytes()).hexdigest(),
                "tsconfig_sha256": hashlib.sha256((directory / "tsconfig.json").read_bytes()).hexdigest(),
                "node_modules_is_symlink": node_modules.is_symlink(),
                "node_modules_target": os.readlink(node_modules) if node_modules.is_symlink() else None}
        self.evidence["observations"]["rootg_source_runtime_fixtures_final"] = final_fixtures
        self._save_evidence()
        for label, fixture in final_fixtures.items():
            self.assertEqual(fixture["bunfig_sha256"], runtime["bunfig_sha256"])
            self.assertEqual(fixture["tsconfig_sha256"], runtime["tsconfig_sha256"])
            self.assertTrue(fixture["node_modules_is_symlink"])
            self.assertEqual(fixture["node_modules_target"], runtime["node_modules_path"])

    def test_f01_f02_explicit_session_selection_and_location(self):
        self._install_runtime_fixture()
        preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        preflight_result = self._root_f_preflight("rootf_preflight_source_status", preflight)
        self.assertEqual(preflight_result["exit_code"], 0)
        self.assertEqual(preflight_result["stdout"], "stopped\n")
        self.assertEqual(preflight_result["stderr"], "")
        version_command = self.prefix + ["--version"]
        version_result = self._root_f_preflight("rootf_preflight_source_version", version_command)
        self.assertEqual(version_result["exit_code"], 0)
        self.assertEqual(version_result["stdout"], "opencode vlocal\n")
        self.assertEqual(version_result["stderr"], "")

        initial_info = self._start_server()
        self.assertEqual(initial_info["version"], "local")
        self.assertIsInstance(initial_info["pid"], int)
        self.assertGreater(initial_info["pid"], 0)
        self.assertIsInstance(initial_info["urls"], list)
        self.assertIn(self.url, initial_info["urls"])
        self.rootf_identity = {"version": initial_info["version"], "pid": initial_info["pid"], "urls": initial_info["urls"]}
        sessions = {}
        for key, title, directory in (
            ("target", "ROOTF_TARGET", self.project),
            ("other", "ROOTF_OTHER", self.cwd),
        ):
            created = self._root_f_request(
                f"create-{key}",
                "POST",
                "/api/session",
                {"title": title, "location": {"directory": str(directory)}},
            )["data"]
            self.assertEqual(created["title"], title)
            self.assertEqual(created["location"]["directory"], str(directory))
            sessions[key] = {"id": created["id"], "title": title, "directory": str(directory)}
        self.evidence["observations"]["rootf_session_ids"] = {key: value["id"] for key, value in sessions.items()}
        self._root_f_snapshot("before_f01", sessions)
        self.assertEqual(initial_info["pid"], self.pid)

        self._root_f_terminal("f01", sessions["target"], str(self.project))
        self._root_f_snapshot("after_f01", sessions)
        self._root_f_terminal("f02", sessions["other"], str(self.cwd))
        self._root_f_snapshot("after_f02", sessions)
        self.evidence["observations"]["rootf_acceptance"] = {
            "f01_selected_target": self.evidence["observations"].get("rootf_f01_client_process", {}).get("selected_title_rightmost_42_columns") is True,
            "f02_selected_other": self.evidence["observations"].get("rootf_f02_client_process", {}).get("selected_title_rightmost_42_columns") is True,
            "same_server_pid": self.evidence["observations"].get("rootf_after_f02_snapshot", {}).get("pid") == self.pid,
            "session_ids": {key: value["id"] for key, value in sessions.items()},
        }
        self._save_evidence()
        self.assertTrue(self.evidence["observations"]["rootf_acceptance"]["f01_selected_target"])
        self.assertTrue(self.evidence["observations"]["rootf_acceptance"]["f02_selected_other"])
        self.assertTrue(self.evidence["observations"]["rootf_acceptance"]["same_server_pid"])

    def _managed_command(self, label, args, timeout=10):
        command = self.prefix + args
        started = time.monotonic()
        try:
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            stdout, stderr = process.communicate(timeout=timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            timed_out = True
        stdout_text = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")
        safe_stdout = stdout_text.replace(self.password, "<redacted>")
        safe_stderr = stderr_text.replace(self.password, "<redacted>")
        self.evidence["observations"][label] = {
            "argv": [item.replace(self.password, "<redacted>") for item in command],
            "exit_code": process.returncode,
            "signal": -process.returncode if process.returncode < 0 else None,
            "timeout": timed_out,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "stdout": safe_stdout,
            "stderr": safe_stderr,
            "stdout_raw_file": self._save_raw(f"{label}-stdout.bin", stdout.replace(self.password.encode(), b"<redacted>")),
            "stderr_raw_file": self._save_raw(f"{label}-stderr.bin", stderr.replace(self.password.encode(), b"<redacted>")),
        }
        self._save_evidence()
        return process.returncode, stdout_text, stderr_text, timed_out

    def _managed_info(self, label, url):
        self.url = url.rstrip("/")
        token = base64.b64encode(f"opencode:{self.password}".encode()).decode()
        request = urllib.request.Request(self.url + "/api/info")
        request.add_header("Authorization", "Basic " + token)
        observation = {"url": self.url + "/api/info", "status": None, "body": None}
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                body = response.read().decode("utf-8", errors="replace")
                observation["status"] = response.status
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")
            observation["status"] = error.code
        except urllib.error.URLError as error:
            body = ""
            observation["error"] = str(error.reason)
        observation["body_file"] = self._save_raw(f"{label}-http-info.json", body)
        self.evidence["observations"][label] = observation
        self._save_evidence()
        self.assertEqual(observation["status"], 200)
        info = json.loads(body)
        self.assertEqual(info["version"], "local")
        self.assertIsInstance(info["pid"], int)
        self.assertGreater(info["pid"], 0)
        self.assertIsInstance(info["urls"], list)
        self.assertIsInstance(info["paths"]["tmp"], str)
        return info

    def _managed_terminal(self, label, expected_url):
        command = self.prefix
        client = {
            "argv": [item.replace(self.password, "<redacted>") for item in command],
            "cwd": str(self.cwd),
            "environment": self._environment_description(),
            "exit_code": None,
            "signal": None,
            "timeout": False,
            "fallback_termination": False,
            "decoded_frame": None,
        }
        self.evidence["observations"][f"{label}_client_process"] = client
        self._save_evidence()
        master, slave = pty.openpty()
        import fcntl
        import termios
        import struct

        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", FRAME_SIZE[1], FRAME_SIZE[0], 0, 0))
        process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdin=slave, stdout=slave, stderr=subprocess.PIPE, close_fds=True, start_new_session=True)
        os.close(slave)
        screen = pyte.Screen(*FRAME_SIZE)
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        transcript = bytearray()
        deadline = time.monotonic() + STARTUP_TIMEOUT
        started = time.monotonic()
        quit_at = None
        sent_quit = False
        try:
            while True:
                now = time.monotonic()
                if not sent_quit and now >= deadline:
                    break
                if sent_quit and now - quit_at >= SHUTDOWN_TIMEOUT:
                    break
                readable, _, _ = select.select([master], [], [], 0.1)
                if readable:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        chunk = b""
                    if chunk:
                        transcript.extend(chunk)
                        decoded = decoder.decode(chunk)
                        stream.feed(decoded)
                        self._answer_terminal_queries(master, decoded)
                frame = "\n".join(screen.display)
                if not sent_quit and "Ask anything…" in frame and "commands" in frame and str(self.cwd) in frame:
                    client["decoded_frame"] = frame
                    self._managed_info(f"{label}_http_info_open", expected_url)
                    code, status, _, timeout = self._managed_command(f"{label}_service_status_open", ["service", "status"])
                    self.assertFalse(timeout)
                    self.assertEqual(code, 0)
                    self.assertEqual(status, expected_url.rstrip("/") + "\n")
                    os.write(master, b"\x18")
                    time.sleep(0.2)
                    os.write(master, b"q")
                    sent_quit = True
                    quit_at = time.monotonic()
                if process.poll() is not None:
                    break
            if not sent_quit:
                client["decoded_frame"] = "\n".join(screen.display)
                client["timeout"] = time.monotonic() >= deadline
                self.fail(f"{label} required public UI frame was not rendered")
            try:
                code = process.wait(timeout=max(0, SHUTDOWN_TIMEOUT - (time.monotonic() - quit_at)))
            except subprocess.TimeoutExpired:
                client["timeout"] = True
                self.fail(f"{label} TUI did not exit within shutdown limit")
            stderr = process.stderr.read().decode("utf-8", errors="replace")
            raw_text = bytes(transcript).decode("utf-8", errors="replace")
            client.update({
                "exit_code": code,
                "signal": -code if code < 0 else None,
                "startup_elapsed_seconds": round((quit_at or time.monotonic()) - started, 3),
                "shutdown_elapsed_seconds": round(time.monotonic() - quit_at, 3),
                "startup_announcement_seen": "Starting background server..." in raw_text or "Starting background server..." in stderr,
                "restart_announcement_seen": "Starting background server..." in raw_text or "Starting background server..." in stderr,
                "pty_stdout_file": self._save_raw(f"{label}-client-pty.bin", bytes(transcript)),
                "stderr_file": self._save_raw(f"{label}-client-stderr.txt", stderr),
            })
            self._save_raw(f"{label}-client-frame.txt", client["decoded_frame"] or "")
            self._save_evidence()
            self.assertEqual(code, 0)
            self.assertIsNone(client["signal"])
        finally:
            if process.poll() is None:
                client["fallback_termination"] = True
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if process.poll() is not None and "pty_stdout_file" not in client:
                code = process.returncode
                stderr = process.stderr.read().decode("utf-8", errors="replace")
                client.update({"exit_code": code, "signal": -code if code < 0 else None,
                    "pty_stdout_file": self._save_raw(f"{label}-client-pty.bin", bytes(transcript)),
                    "stderr_file": self._save_raw(f"{label}-client-stderr.txt", stderr),
                    "decoded_frame": "\n".join(screen.display)})
                self._save_evidence()
            process.stderr.close()
            os.close(master)

    def _root_c_command(self, label, executable, args, timeout=10):
        command = [executable, *args]
        started = time.monotonic()
        try:
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            stdout, stderr = process.communicate(timeout=timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            timed_out = True
        stdout_text = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")
        safe = lambda value: value.replace(self.password, "<redacted>")
        self.evidence["observations"][label] = {
            "argv": [safe(item) for item in command],
            "cwd": str(self.cwd),
            "environment": self._environment_description(),
            "exit_code": process.returncode,
            "signal": -process.returncode if process.returncode < 0 else None,
            "timeout": timed_out,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "stdout": safe(stdout_text),
            "stderr": safe(stderr_text),
            "stdout_raw_file": self._save_raw(f"{label}-stdout.bin", stdout),
            "stderr_raw_file": self._save_raw(f"{label}-stderr.bin", stderr),
        }
        self._save_evidence()
        return process.returncode, stdout_text, stderr_text, timed_out

    def _root_c_info(self, label, url, expected_version, expected_info=None):
        request = urllib.request.Request(url.rstrip("/") + "/api/info")
        request.add_header("Authorization", "Basic " + base64.b64encode(f"opencode:{self.password}".encode()).decode())
        observation = {"url": url.rstrip("/") + "/api/info", "status": None}
        body = ""
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                body = response.read().decode("utf-8", errors="replace")
                observation["status"] = response.status
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")
            observation["status"] = error.code
        except urllib.error.URLError as error:
            observation["error"] = str(error.reason)
        observation["body_file"] = self._save_raw(f"{label}-http-info.json", body)
        self.evidence["observations"][label] = observation
        self._save_evidence()
        self.assertEqual(observation["status"], 200)
        info = json.loads(body)
        self.assertEqual(info["version"], expected_version)
        self.assertIsInstance(info["pid"], int)
        self.assertGreater(info["pid"], 0)
        observation["identity"] = {"version": info["version"], "pid": info["pid"], "urls": info["urls"]}
        if expected_info is not None:
            self.assertEqual(info["version"], expected_info["version"])
            self.assertEqual(info["pid"], expected_info["pid"])
            self.assertEqual(info["urls"], expected_info["urls"])
        self._save_evidence()
        return info

    def _root_c_terminal(self, label, command, service_cli, expected_url, expected_version, warning=None, expected_info=None):
        client = {"argv": command, "cwd": str(self.cwd), "environment": self._environment_description(),
                  "exit_code": None, "signal": None, "timeout": False, "fallback_termination": False,
                  "decoded_frame": None}
        self.evidence["observations"][f"{label}_client_process"] = client
        self._save_evidence()
        master, slave = pty.openpty()
        import fcntl
        import termios
        import struct
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", FRAME_SIZE[1], FRAME_SIZE[0], 0, 0))
        process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdin=slave, stdout=slave,
                                   stderr=subprocess.PIPE, close_fds=True, start_new_session=True)
        os.close(slave)
        screen = pyte.Screen(*FRAME_SIZE)
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        transcript = bytearray()
        started = time.monotonic()
        deadline = started + STARTUP_TIMEOUT
        quit_at = None
        sent_quit = False
        matched_frame = None
        last_frame = ""
        try:
            while True:
                now = time.monotonic()
                if not sent_quit and now >= deadline:
                    break
                if sent_quit and now - quit_at >= SHUTDOWN_TIMEOUT:
                    break
                readable, _, _ = select.select([master], [], [], 0.1)
                if readable:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        chunk = b""
                    if chunk:
                        transcript.extend(chunk)
                        decoded = decoder.decode(chunk)
                        stream.feed(decoded)
                        self._answer_terminal_queries(master, decoded)
                frame = "\n".join(screen.display)
                last_frame = frame
                if not sent_quit and "Ask anything…" in frame and "commands" in frame and str(self.cwd) in frame:
                    matched_frame = frame
                    client["decoded_frame"] = matched_frame
                    info = self._root_c_info(f"{label}_http_info_open", expected_url, expected_version,
                                             expected_info if label == "root_c01" else None)
                    if label == "root_c01" and expected_info is not None:
                        self.evidence["observations"][f"{label}_http_info_open"]["identity_matches_initial"] = (
                            info["version"] == expected_info["version"]
                            and info["pid"] == expected_info["pid"]
                            and info["urls"] == expected_info["urls"]
                        )
                        self._save_evidence()
                    code, status, _, timeout = self._root_c_command(f"{label}_service_status_open", service_cli, ["service", "status"])
                    self.assertFalse(timeout)
                    self.assertEqual(code, 0)
                    self.assertEqual(status, expected_url.rstrip("/") + "\n")
                    os.write(master, b"\x18")
                    time.sleep(0.2)
                    os.write(master, b"q")
                    sent_quit = True
                    quit_at = time.monotonic()
                if process.poll() is not None:
                    break
            client["decoded_frame"] = matched_frame or last_frame
            if not sent_quit:
                client["timeout"] = time.monotonic() >= deadline
                self.fail(f"{label} required public UI frame was not rendered")
            try:
                code = process.wait(timeout=max(0, SHUTDOWN_TIMEOUT - (time.monotonic() - quit_at)))
            except subprocess.TimeoutExpired:
                client["timeout"] = True
                client["shutdown_timeout"] = True
                self._save_evidence()
                self.fail(f"{label} TUI did not exit within shutdown limit")
            stderr = process.stderr.read().decode("utf-8", errors="replace")
            client.update({"exit_code": code, "signal": -code if code < 0 else None,
                           "startup_elapsed_seconds": round(quit_at - started, 3),
                           "shutdown_elapsed_seconds": round(time.monotonic() - quit_at, 3),
                           "pty_stdout_file": self._save_raw(f"{label}-client-pty.bin", bytes(transcript)),
                           "stderr_file": self._save_raw(f"{label}-client-stderr.txt", stderr)})
            self._save_raw(f"{label}-client-frame.txt", client["decoded_frame"] or "")
            if warning is not None:
                expected_warning = f"Warning: Server at {expected_url} has version 9.8.7; this client is local. Continuing anyway."
                client["version_warning_exact"] = expected_warning in stderr
                self.assertIn(expected_warning, stderr)
            self._save_evidence()
            self.assertEqual(code, 0)
            self.assertIsNone(client["signal"])
        finally:
            if process.poll() is None:
                client["fallback_termination"] = True
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if client.get("shutdown_timeout"):
                code = process.returncode
                client["exit_code"] = code
                client["signal"] = -code if code is not None and code < 0 else None
            if "pty_stdout_file" not in client:
                code = process.returncode
                stderr = process.stderr.read().decode("utf-8", errors="replace")
                client.update({"exit_code": code, "signal": -code if code < 0 else None,
                               "pty_stdout_file": self._save_raw(f"{label}-client-pty.bin", bytes(transcript)),
                               "stderr_file": self._save_raw(f"{label}-client-stderr.txt", stderr),
                               "decoded_frame": matched_frame or last_frame})
                self._save_raw(f"{label}-client-frame.txt", client["decoded_frame"] or "")
                self._save_evidence()
            process.stderr.close()
            os.close(master)

    def _standalone_terminal(self, phase):
        label = f"root_d{phase}"
        command = self.prefix + ["--standalone"]
        client = {
            "argv": command,
            "cwd": str(self.cwd),
            "environment": self._environment_description(),
            "exit_code": None,
            "signal": None,
            "timeout": False,
            "fallback_termination": False,
            "decoded_frame": None,
        }
        lifecycle = {"phase": phase, "cwd": str(self.cwd)}
        self.evidence["observations"][f"{label}_client_process"] = client
        self.evidence["observations"][f"{label}_lifecycle"] = lifecycle
        self._save_evidence()
        master, slave = pty.openpty()
        import fcntl
        import termios
        import struct
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", FRAME_SIZE[1], FRAME_SIZE[0], 0, 0))
        try:
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdin=slave, stdout=slave,
                                       stderr=subprocess.PIPE, close_fds=True, start_new_session=True)
        except OSError as error:
            lifecycle.update({
                "pid": None,
                "spawn_unix": time.time(),
                "client_exit_unix": None,
                "exit_code": None,
                "signal": None,
                "client_exit_missing": True,
                "missing_reason": "client process did not start",
            })
            client["launch_error"] = str(error)
            self._save_evidence()
            os.close(slave)
            os.close(master)
            self.fail(f"{label} client process did not start")
        os.close(slave)
        lifecycle.update({"pid": process.pid, "spawn_unix": time.time(), "client_exit_observation_pending": True})
        self._save_evidence()
        screen = pyte.Screen(*FRAME_SIZE)
        stream = pyte.Stream(screen)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        transcript = bytearray()
        deadline = time.monotonic() + STARTUP_TIMEOUT
        started = time.monotonic()
        matched_frame = None
        sent_quit = False
        quit_at = None
        try:
            while True:
                now = time.monotonic()
                if not sent_quit and now >= deadline:
                    client["timeout"] = True
                    break
                if sent_quit and now - quit_at >= SHUTDOWN_TIMEOUT:
                    client["timeout"] = True
                    break
                readable, _, _ = select.select([master], [], [], 0.1)
                if readable:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        chunk = b""
                    if chunk:
                        transcript.extend(chunk)
                        decoded = decoder.decode(chunk)
                        stream.feed(decoded)
                        self._answer_terminal_queries(master, decoded)
                frame = "\n".join(screen.display)
                if not sent_quit and "Ask anything…" in frame and "commands" in frame and str(self.cwd) in frame:
                    matched_frame = frame
                    client["decoded_frame"] = frame
                    lifecycle["home_unix"] = time.time()
                    self._save_evidence()
                    time.sleep(0.25)
                    lifecycle["before_quit_unix"] = time.time()
                    self._save_evidence()
                    os.write(master, b"\x18")
                    time.sleep(0.2)
                    os.write(master, b"q")
                    sent_quit = True
                    quit_at = time.monotonic()
                if process.poll() is not None:
                    break
            client["decoded_frame"] = matched_frame or "\n".join(screen.display)
            if not sent_quit:
                self.fail(f"{label} required public Home frame was not rendered")
            try:
                code = process.wait(timeout=max(0, SHUTDOWN_TIMEOUT - (time.monotonic() - quit_at)))
            except subprocess.TimeoutExpired:
                client["timeout"] = True
                self.fail(f"{label} TUI did not exit within shutdown limit")
            stderr = process.stderr.read().decode("utf-8", errors="replace")
            lifecycle.update({
                "client_exit_unix": time.time(),
                "exit_code": code,
                "signal": -code if code < 0 else None,
                "client_exit_missing": False,
                "client_exit_observation_pending": False,
            })
            client.update({
                "exit_code": code,
                "signal": -code if code < 0 else None,
                "startup_elapsed_seconds": round((quit_at or time.monotonic()) - started, 3),
                "shutdown_elapsed_seconds": round(time.monotonic() - quit_at, 3),
                "pty_stdout_file": self._save_raw(f"{label}-client-pty.bin", bytes(transcript)),
                "stderr_file": self._save_raw(f"{label}-client-stderr.txt", stderr),
            })
            self._save_raw(f"{label}-client-frame.txt", client["decoded_frame"] or "")
            self._save_evidence()
            self.assertEqual(code, 0)
            self.assertIsNone(client["signal"])
            self.assertFalse(client["timeout"])
            self.assertFalse(client["fallback_termination"])
        finally:
            if process.poll() is None:
                client["fallback_termination"] = True
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if lifecycle.get("client_exit_observation_pending"):
                code = process.returncode
                lifecycle.update({
                    "client_exit_unix": time.time(),
                    "exit_code": code,
                    "signal": -code if code is not None and code < 0 else None,
                    "client_exit_missing": False,
                    "client_exit_observation_pending": False,
                })
                self._save_evidence()
            if "pty_stdout_file" not in client:
                code = process.returncode
                stderr = process.stderr.read().decode("utf-8", errors="replace")
                client.update({
                    "exit_code": code,
                    "signal": -code if code is not None and code < 0 else None,
                    "pty_stdout_file": self._save_raw(f"{label}-client-pty.bin", bytes(transcript)),
                    "stderr_file": self._save_raw(f"{label}-client-stderr.txt", stderr),
                    "decoded_frame": matched_frame or "\n".join(screen.display),
                })
                self._save_evidence()
            process.stderr.close()
            os.close(master)

    def test_b01_b02_managed_service_and_public_stop(self):
        self._install_runtime_fixture()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        self.password = "secret-" + os.urandom(18).hex()
        self.env["OPENCODE_PASSWORD"] = self.password
        self.url = f"http://127.0.0.1:{port}"
        self.managed_test_started = True
        for label, args in (
            ("service_set_hostname", ["service", "set", "hostname", "127.0.0.1"]),
            ("service_set_port", ["service", "set", "port", str(port)]),
            ("service_set_password", ["service", "set", "password", self.password]),
        ):
            code, stdout, _, timeout = self._managed_command(label, args)
            self.assertFalse(timeout)
            self.assertEqual(code, 0)
            self.assertEqual(stdout, "")
        code, status, _, timeout = self._managed_command("service_initial_status", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, "stopped\n")
        code, password_output, _, timeout = self._managed_command("service_password", ["service", "get", "password"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        match = password_output == self.password + "\n"
        self.evidence["observations"]["service_password_match"] = {"matches_synthetic_secret": match, "value": "<redacted>"}
        self.assertTrue(match)

        self._managed_terminal("b01", self.url)
        code, status, _, timeout = self._managed_command("b01_service_status_after_quit", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, self.url + "\n")
        b01_open = json.loads(Path(self.artifacts / self.evidence["observations"]["b01_http_info_open"]["body_file"]).read_text(encoding="utf-8"))
        self.assertTrue(self.evidence["observations"]["b01_client_process"]["startup_announcement_seen"])
        b01_after = self._managed_info("b01_http_info_after_quit", status.strip())

        self._managed_terminal("b02", self.url)
        self.assertFalse(self.evidence["observations"]["b02_client_process"]["restart_announcement_seen"])
        code, status, _, timeout = self._managed_command("b02_service_status_after_quit", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, self.url + "\n")
        b02_open = json.loads(Path(self.artifacts / self.evidence["observations"]["b02_http_info_open"]["body_file"]).read_text(encoding="utf-8"))
        b02_after = self._managed_info("b02_http_info_after_quit", status.strip())
        for info in (b02_open, b02_after, b01_after):
            self.assertEqual((info["version"], info["pid"]), (b01_open["version"], b01_open["pid"]))

        code, stdout, _, timeout = self._managed_command("service_public_stop", ["service", "stop"], timeout=90)
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        code, stopped, _, timeout = self._managed_command("service_status_after_stop", ["service", "status"], timeout=10)
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(stopped, "stopped\n")
        try:
            urllib.request.urlopen(self.url + "/api/info", timeout=10)
            endpoint_down = False
        except urllib.error.HTTPError:
            endpoint_down = False
        except urllib.error.URLError:
            endpoint_down = True
        self.evidence["observations"]["endpoint_after_stop"] = {"unavailable": endpoint_down}
        self.evidence["observations"]["b03_acceptance"] = {
            "stop_exit_zero_and_empty_stdout": code == 0 and stdout == "",
            "status_stopped": stopped == "stopped\n",
            "endpoint_unavailable": endpoint_down,
            "public_stop_postconditions_passed": code == 0 and stdout == "" and stopped == "stopped\n" and endpoint_down,
            "external_generation_verification_pending": True,
            "final_accepted": False,
        }
        self._save_evidence()
        self.assertTrue(endpoint_down)
        self.managed_public_stop_succeeded = True
        final_fixture = self._record_runtime_fixture("after")
        self.assertTrue(final_fixture["matches_expected"])

    def test_root_c01_explicit_source_warning_and_c02_managed_replacement(self):
        self._install_runtime_fixture()
        dev_a = os.environ["ROOT_TUI_DEV_A"]
        dev_b = os.environ["ROOT_TUI_DEV_B"]
        source_preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        self.root_c_started = True

        preflights = (
            ("root_c_preflight_source_status", source_preflight, "stopped\n"),
            ("root_c_preflight_dev_a_version", [dev_a, "--version"], "opencode v9.8.7\n"),
            ("root_c_preflight_dev_b_version", [dev_b, "--version"], "opencode v9.8.8\n"),
            ("root_c_preflight_dev_a_status", [dev_a, "service", "status"], "stopped\n"),
            ("root_c_preflight_dev_b_status", [dev_b, "service", "status"], "stopped\n"),
        )
        for label, command, expected in preflights:
            started = time.monotonic()
            process = None
            launch_error = None
            try:
                process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                try:
                    stdout, stderr = process.communicate(timeout=10)
                    timed_out = False
                    fallback_termination = False
                except subprocess.TimeoutExpired:
                    process.kill()
                    stdout, stderr = process.communicate()
                    timed_out = True
                    fallback_termination = True
            except OSError as error:
                stdout, stderr = b"", b""
                timed_out = False
                fallback_termination = False
                launch_error = str(error)
            stdout_text = stdout.decode("utf-8", errors="replace")
            stderr_text = stderr.decode("utf-8", errors="replace")
            self.evidence["observations"][label] = {
                "argv": command,
                "cwd": str(self.cwd),
                "environment": self._environment_description(),
                "exit_code": process.returncode if process is not None else None,
                "signal": -process.returncode if process is not None and process.returncode < 0 else None,
                "timeout": timed_out,
                "fallback_termination": fallback_termination,
                "launch_error": launch_error,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "stdout": stdout_text,
                "stderr": stderr_text.replace(self.password, "<redacted>"),
                "stdout_raw_file": self._save_raw(f"{label}-stdout.bin", stdout),
                "stderr_raw_file": self._save_raw(f"{label}-stderr.bin", stderr.replace(self.password.encode(), b"<redacted>")),
            }
            self._save_evidence()
            self.assertFalse(timed_out)
            self.assertIsNotNone(process, launch_error)
            self.assertEqual(process.returncode, 0)
            self.assertEqual(stdout_text, expected)
            self.assertEqual(stderr_text, "")

        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        self.password = "secret-" + os.urandom(18).hex()
        self.env["OPENCODE_PASSWORD"] = self.password
        self.url = f"http://127.0.0.1:{port}"
        for label, args in (
            ("root_c_set_hostname", ["service", "set", "hostname", "127.0.0.1"]),
            ("root_c_set_port", ["service", "set", "port", str(port)]),
            ("root_c_set_password", ["service", "set", "password", self.password]),
        ):
            code, stdout, _, timeout = self._root_c_command(label, dev_a, args)
            self.assertFalse(timeout)
            self.assertEqual(code, 0)
            self.assertEqual(stdout, "")
        code, status, _, timeout = self._root_c_command("root_c_service_status_initial", dev_a, ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, "stopped\n")
        code, _, _, timeout = self._root_c_command("root_c_service_password", dev_a, ["service", "get", "password"])
        password_observation = self.evidence["observations"]["root_c_service_password"]
        password_observation["matches_synthetic_secret"] = password_observation["stdout"] == "<redacted>\n"
        self.evidence["observations"]["root_c_service_password_match"] = {
            "matches_synthetic_secret": password_observation["matches_synthetic_secret"], "value": "<redacted>"
        }
        self._save_evidence()
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(password_observation["stdout"], "<redacted>\n")
        self.assertTrue(password_observation["matches_synthetic_secret"])
        self.root_c_service_may_be_running = True
        code, stdout, _, timeout = self._root_c_command("root_c_service_start", dev_a, ["service", "start"], timeout=90)
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(stdout, self.url + "\n")
        initial = self._root_c_info("root_c_http_info_initial", self.url, "9.8.7")

        source_prefix = self.prefix
        self._root_c_terminal("root_c01", source_prefix + ["--server", self.url], dev_a,
                              self.url, "9.8.7", warning=True, expected_info=initial)
        code, status, _, timeout = self._root_c_command("root_c01_service_status_after_quit", dev_a, ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, self.url + "\n")
        old_after = self._root_c_info("root_c01_http_info_after_quit", status.strip(), "9.8.7")
        self.assertEqual(old_after["pid"], initial["pid"])
        c01_open = json.loads(Path(self.artifacts / self.evidence["observations"]["root_c01_http_info_open"]["body_file"]).read_text(encoding="utf-8"))

        self._root_c_terminal("root_c02", [dev_b], dev_b, self.url, "9.8.8")
        new_open = json.loads(Path(self.artifacts / self.evidence["observations"]["root_c02_http_info_open"]["body_file"]).read_text(encoding="utf-8"))
        self.assertNotEqual(new_open["pid"], initial["pid"])
        code, status, _, timeout = self._root_c_command("root_c02_service_status_after_quit", dev_b, ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, self.url + "\n")
        new_after = self._root_c_info("root_c02_http_info_after_quit", status.strip(), "9.8.8")
        self.assertEqual(new_after["pid"], new_open["pid"])

        code, stdout, _, timeout = self._root_c_command("root_c_public_stop", dev_b, ["service", "stop"], timeout=90)
        stop_ok = not timeout and code == 0 and stdout == ""
        self.assertTrue(stop_ok)
        code, stopped, _, timeout = self._root_c_command("root_c_service_status_after_stop", dev_b, ["service", "status"], timeout=10)
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(stopped, "stopped\n")
        try:
            urllib.request.urlopen(self.url + "/api/info", timeout=10)
            endpoint_down = False
        except urllib.error.HTTPError:
            endpoint_down = False
        except urllib.error.URLError:
            endpoint_down = True
        self.evidence["observations"]["root_c_endpoint_after_stop"] = {"unavailable": endpoint_down}
        self.evidence["observations"]["root_c_pid_observations"] = {
            "dev_a_initial": {"version": initial["version"], "pid": initial["pid"]},
            "c01_open": {"version": c01_open["version"], "pid": c01_open["pid"], "urls": c01_open["urls"]},
            "c01_after_quit": {"version": old_after["version"], "pid": old_after["pid"]},
            "c02_open": {"version": new_open["version"], "pid": new_open["pid"]},
            "c02_after_quit": {"version": new_after["version"], "pid": new_after["pid"]},
            "external_generation_witness": "pending coordinator verification",
        }
        self.evidence["observations"]["root_c_acceptance"] = {
            "c01_old_generation_preserved": (
                c01_open["pid"] == initial["pid"] and c01_open["version"] == "9.8.7"
                and c01_open["urls"] == initial["urls"]
                and old_after["pid"] == initial["pid"] and old_after["version"] == "9.8.7"
            ),
            "c02_replaced_old_generation": new_after["pid"] != initial["pid"] and new_after["version"] == "9.8.8",
            "configured_url_preserved": status.strip() == self.url,
            "public_stop_postconditions_passed": stop_ok and stopped == "stopped\n" and endpoint_down,
            "external_generation_verification_pending": True,
            "final_accepted": False,
        }
        self._save_evidence()
        self.assertTrue(endpoint_down)
        self.root_c_public_stop_succeeded = True
        self.root_c_service_may_be_running = False

    def test_root_d01_d02_standalone_generations_leave_managed_sentinel_unchanged(self):
        self.root_d_started = True
        self._install_runtime_fixture()
        source_preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        preflights = (
            ("root_d_preflight_source_status", source_preflight, "stopped\n"),
            ("root_d_preflight_source_version", self.prefix + ["--version"], "opencode vlocal\n"),
        )
        for label, command, expected in preflights:
            started = time.monotonic()
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                stdout, stderr = process.communicate(timeout=10)
                timed_out = False
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
                timed_out = True
            stdout_text = stdout.decode("utf-8", errors="replace")
            stderr_text = stderr.decode("utf-8", errors="replace")
            self.evidence["observations"][label] = {
                "argv": command,
                "cwd": str(self.cwd),
                "exit_code": process.returncode,
                "signal": -process.returncode if process.returncode < 0 else None,
                "timeout": timed_out,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "stdout": stdout_text,
                "stderr": stderr_text,
            }
            self._save_evidence()
            self.assertFalse(timed_out)
            self.assertEqual(process.returncode, 0)
            self.assertEqual(stdout_text, expected)
            self.assertEqual(stderr_text, "")

        code, status, _, timeout = self._managed_command("root_d01_initial_status", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, "stopped\n")
        self._standalone_terminal("01")
        code, d01_status, _, timeout = self._managed_command("root_d01_status_after_quit", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(d01_status, "stopped\n")

        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        self.password = "secret-" + os.urandom(18).hex()
        self.env["OPENCODE_PASSWORD"] = self.password
        self.url = f"http://127.0.0.1:{port}"
        for label, args in (
            ("root_d_set_hostname", ["service", "set", "hostname", "127.0.0.1"]),
            ("root_d_set_port", ["service", "set", "port", str(port)]),
            ("root_d_set_password", ["service", "set", "password", self.password]),
        ):
            code, stdout, stderr, timeout = self._managed_command(label, args)
            self.assertFalse(timeout)
            self.assertEqual(code, 0)
            self.assertEqual(stdout, "")
            self.assertEqual(stderr, "")
        code, status, _, timeout = self._managed_command("root_d02_initial_status", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, "stopped\n")
        code, password_output, _, timeout = self._managed_command("root_d_service_password", ["service", "get", "password"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        password_matches = password_output == self.password + "\n"
        self.evidence["observations"]["root_d_service_password_match"] = {
            "matches_synthetic_secret": password_matches,
            "value": "<redacted>",
        }
        self._save_evidence()
        self.assertTrue(password_matches)
        self.root_d_sentinel_may_be_running = True
        code, stdout, stderr, timeout = self._managed_command("root_d_service_start", ["service", "start"], timeout=90)
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(stdout, self.url + "\n")
        self.assertEqual(stderr, "")
        initial = self._managed_info("root_d02_http_info_initial", self.url)

        self._standalone_terminal("02")
        code, status, _, timeout = self._managed_command("root_d02_status_after_quit", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(status, self.url + "\n")
        after = self._managed_info("root_d02_http_info_after_quit", self.url)
        self.assertEqual((after["version"], after["pid"], after["urls"]),
                         (initial["version"], initial["pid"], initial["urls"]))

        code, stdout, _, timeout = self._managed_command("root_d_public_stop", ["service", "stop"], timeout=90)
        stop_ok = not timeout and code == 0 and stdout == ""
        self.assertTrue(stop_ok)
        code, stopped, _, timeout = self._managed_command("root_d_status_after_stop", ["service", "status"])
        self.assertFalse(timeout)
        self.assertEqual(code, 0)
        self.assertEqual(stopped, "stopped\n")
        try:
            urllib.request.urlopen(self.url + "/api/info", timeout=10)
            endpoint_down = False
        except urllib.error.HTTPError:
            endpoint_down = False
        except urllib.error.URLError:
            endpoint_down = True
        self.evidence["observations"]["root_d_endpoint_after_stop"] = {"unavailable": endpoint_down}
        self.evidence["observations"]["root_d_acceptance"] = {
            "d01_status_stayed_stopped": d01_status == "stopped\n",
            "d02_sentinel_identity_preserved": (after["version"], after["pid"], after["urls"])
            == (initial["version"], initial["pid"], initial["urls"]),
            "public_stop_postconditions_passed": stop_ok and stopped == "stopped\n" and endpoint_down,
            "external_generation_verification_pending": True,
            "final_accepted": False,
        }
        self._save_evidence()
        self.assertTrue(endpoint_down)
        self.root_d_public_stop_succeeded = True
        self.root_d_sentinel_may_be_running = False
        final_fixture = self._record_runtime_fixture("after")
        self.assertTrue(final_fixture["matches_expected"])

    def test_a01_server_uses_client_cwd(self):
        self._start_server()
        self._run_terminal(["--server", self.url], self.cwd)

    def test_a02_server_uses_absolute_project_argument(self):
        self._start_server()
        self._run_terminal(["--server", self.url, str(self.project)], self.project)

    def test_a03_server_uses_relative_project_argument(self):
        self._start_server()
        self._run_terminal(["--server", self.url, "../project"], self.project)

    def _root_error_preflight(self):
        self._install_runtime_fixture()
        commands = (
            ("root_error_preflight_source_status", json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"]), "stopped\n"),
            ("root_error_preflight_source_version", self.prefix + ["--version"], "opencode vlocal\n"),
        )
        for label, command, expected in commands:
            started = time.monotonic()
            process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                stdout, stderr = process.communicate(timeout=10)
                timed_out = False
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
                timed_out = True
            observation = {
                "argv": command,
                "cwd": str(self.cwd),
                "exit_code": process.returncode,
                "signal": -process.returncode if process.returncode < 0 else None,
                "timeout": timed_out,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
            }
            self.evidence["observations"][label] = observation
            self._save_evidence()
            self.assertFalse(timed_out)
            self.assertEqual(process.returncode, 0)
            self.assertEqual(observation["stdout"], expected)
            self.assertEqual(observation["stderr"], "")

    def _root_error_service_status(self, label):
        command = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        started = time.monotonic()
        process = subprocess.Popen(command, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            stdout, stderr = process.communicate(timeout=10)
            timed_out = False
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            timed_out = True
        stdout_text = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")
        self.evidence["observations"][label] = {
            "argv": command,
            "cwd": str(self.cwd),
            "exit_code": process.returncode,
            "signal": -process.returncode if process.returncode < 0 else None,
            "timeout": timed_out,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "stdout": stdout_text,
            "stderr": stderr_text,
        }
        self._save_evidence()
        self.assertFalse(timed_out)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(stdout_text, "stopped\n")
        self.assertEqual(stderr_text, "")

    def _root_error_authenticated_info(self, label, url):
        self.url = url.rstrip("/")
        info = self._get(label)
        observation = self.evidence["observations"][f"http_info_{label}"]
        observation["version"] = info["version"]
        observation["pid"] = info["pid"]
        observation["authentication"] = "correct synthetic Basic credential; independent HTTP probe"
        self._save_evidence()
        return info

    def _root_error_client_auth_probe(self, label, password):
        request = urllib.request.Request(self.url + "/api/info")
        if password is not None:
            token = base64.b64encode(f"opencode:{password}".encode()).decode()
            request.add_header("Authorization", "Basic " + token)
        observation = {
            "url": self.url + "/api/info",
            "authentication": "no client credentials" if password is None else "wrong synthetic Basic credential",
            "status": None,
            "body": None,
            "independent_http_probe": True,
        }
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                body = response.read()
                observation["status"] = response.status
        except urllib.error.HTTPError as error:
            body = error.read()
            observation["status"] = error.code
        except urllib.error.URLError as error:
            body = b""
            observation["transport_failure"] = str(error.reason)
        observation["body_length"] = len(body)
        observation["body_file"] = self._save_raw(f"{label}-http-body.bin", body)
        self.evidence["observations"][label] = observation
        self._save_evidence()
        self.assertEqual(observation["status"], 401)
        self.assertEqual(body, b"")

    def _root_error_cli(self, label, client_env, expected):
        command = self.prefix + ["--server", self.url]
        safe_env = {
            key: "<synthetic credential redacted>" if key in ("OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD") else value
            for key, value in sorted(client_env.items())
        }
        credential_environment_changes = {
            key: "removed" if key not in client_env else "set synthetic value redacted" if client_env.get(key) != self.env.get(key) else "unchanged"
            for key in ("OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD")
        }
        started = time.monotonic()
        process = subprocess.Popen(command, cwd=self.cwd, env=client_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            stdout, stderr = process.communicate(timeout=STARTUP_TIMEOUT)
            timed_out = False
            fallback = False
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            timed_out = True
            fallback = True
        stdout_text = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")
        wrong_password = client_env.get("OPENCODE_PASSWORD")
        sanitized_stdout = stdout
        redacted_stderr = stderr
        for password in (self.password, wrong_password):
            if not password:
                continue
            token = base64.b64encode(f"opencode:{password}".encode())
            for secret in (password.encode(), token, b"Basic " + token):
                sanitized_stdout = sanitized_stdout.replace(secret, b"<redacted>")
                redacted_stderr = redacted_stderr.replace(secret, b"<redacted>")
        self.evidence["observations"][label] = {
            "argv": command,
            "cwd": str(self.cwd),
            "environment": safe_env,
            "credential_environment_changes": credential_environment_changes,
            "exit_code": process.returncode,
            "signal": -process.returncode if process.returncode < 0 else None,
            "timeout": timed_out,
            "fallback_termination": fallback,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "stdout_file": self._save_raw(f"{label}-stdout.bin", sanitized_stdout),
            "stderr_private_redacted_file": self._save_raw(f"{label}-stderr-private.txt", redacted_stderr),
            "stdout_summary": stdout.decode("utf-8", errors="replace").replace(self.password, "<redacted>").replace(wrong_password, "<redacted>") if wrong_password else stdout.decode("utf-8", errors="replace").replace(self.password, "<redacted>"),
            "logical_stderr_summary": expected if expected.lower() in stderr_text.lower() else "expected logical diagnostic absent",
        }
        self._save_evidence()
        process.stdout.close()
        process.stderr.close()
        self.assertFalse(timed_out)
        self.assertIsNone(self.evidence["observations"][label]["signal"])
        self.assertEqual(process.returncode, 1)
        self.assertEqual(stdout, b"")
        self.assertIn(expected.lower(), stderr_text.lower())

    def test_e01_missing_password_rejected_by_real_server(self):
        try:
            self._root_error_preflight()
            initial = self._start_server()
            self.evidence["observations"]["http_info_before"]["authentication"] = "correct synthetic Basic credential; independent HTTP probe"
            self._save_evidence()
            self._root_error_client_auth_probe("e01_no_auth_probe", None)
            client_env = self.env.copy()
            client_env.pop("OPENCODE_PASSWORD", None)
            client_env.pop("OPENCODE_SERVER_PASSWORD", None)
            self._root_error_cli("e01_client_process", client_env, f"Server at {self.url} did not provide a compatible V2 health response")
            after = self._root_error_authenticated_info("e01_http_info_after", self.url)
            self.assertEqual((after["version"], after["pid"]), (initial["version"], initial["pid"]))
        finally:
            self._root_error_service_status("e01_service_status_after")

    def test_e02_wrong_password_rejected_by_real_server(self):
        try:
            self._root_error_preflight()
            initial = self._start_server()
            self.evidence["observations"]["http_info_before"]["authentication"] = "correct synthetic Basic credential; independent HTTP probe"
            self._save_evidence()
            wrong_password = "wrong-" + os.urandom(18).hex()
            client_env = self.env.copy()
            client_env["OPENCODE_PASSWORD"] = wrong_password
            client_env.pop("OPENCODE_SERVER_PASSWORD", None)
            self._root_error_client_auth_probe("e02_wrong_auth_probe", wrong_password)
            self._root_error_cli("e02_client_process", client_env, f"Server at {self.url} did not provide a compatible V2 health response")
            after = self._root_error_authenticated_info("e02_http_info_after", self.url)
            self.assertEqual((after["version"], after["pid"]), (initial["version"], initial["pid"]))
        finally:
            self._root_error_service_status("e02_service_status_after")

    def test_e03_refused_endpoint_fails_cleanly(self):
        reservation = None
        reservation_started = None
        transport_result = None
        url = None
        try:
            self._root_error_preflight()
            reservation = socket.socket()
            reservation.bind(("127.0.0.1", 0))
            host, port = reservation.getsockname()
            url = f"http://{host}:{port}"
            reservation_started = time.monotonic()
            client_env = self.env.copy()
            client_env.pop("OPENCODE_PASSWORD", None)
            client_env.pop("OPENCODE_SERVER_PASSWORD", None)
            self.url = url
            self.evidence["observations"]["e03_endpoint_reservation"] = {
                "host": host,
                "port": port,
                "bound_but_not_listening": True,
                "reservation_held_through_client": True,
            }
            probe = socket.socket()
            probe.settimeout(2)
            transport_result = probe.connect_ex((host, port))
            probe.close()
            # A socket bound without listen rejects connections while retaining the reservation.
            self.evidence["observations"]["e03_transport_probe"] = {
                "endpoint": url,
                "connect_ex_result": transport_result,
                "transport_failure_observed": transport_result != 0,
            }
            self._save_evidence()
            self._root_error_cli("e03_client_process", client_env, f"Could not reach server at {url}")
        finally:
            if reservation is not None:
                reservation_lifetime = round(time.monotonic() - reservation_started, 3) if reservation_started is not None else None
                reservation.close()
                self.evidence["observations"]["e03_transport_result"] = {
                    "endpoint": url,
                    "reservation_lifetime_seconds": reservation_lifetime,
                    "connection_refused": transport_result is not None and transport_result != 0,
                    "public_expectation": "transport failure; no HTTP status or body asserted",
                }
            self._save_evidence()
            self._root_error_service_status("e03_service_status_after")

    def _start_trap(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from threading import Thread

        class Handler(BaseHTTPRequestHandler):
            request_list = []

            def parse_request(self):
                parsed = super().parse_request()
                if parsed:
                    Handler.request_list.append({"method": self.command, "path": self.path})
                return parsed

            def do_GET(self):
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        self.trap = HTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=self.trap.serve_forever, daemon=True).start()
        self.evidence["observations"]["trap"] = {
            "url": f"http://127.0.0.1:{self.trap.server_port}",
            "host": self.trap.server_address[0],
            "port": self.trap.server_address[1],
            "requests": [],
            "count": 0,
        }
        return f"http://127.0.0.1:{self.trap.server_port}"

    def _assert_early_error(self, args, expected_message):
        trap_url = self._start_trap()
        command = self.prefix + args(trap_url)
        started = time.monotonic()
        process = subprocess.Popen(
            command,
            cwd=self.cwd,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            stdout, stderr = process.communicate(timeout=STARTUP_TIMEOUT)
            timed_out = False
            fallback = False
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            timed_out = True
            fallback = True
        output = (stdout + stderr).decode("utf-8", errors="replace")
        if timed_out:
            observation = self.evidence["observations"].setdefault("client_process", {})
            observation.update({
                "argv": command,
                "cwd": str(self.cwd),
                "environment": self._environment_description(),
                "exit_code": process.returncode,
                "signal": -process.returncode if process.returncode < 0 else None,
                "timeout": True,
                "fallback_termination": fallback,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "decoded_frame": "not applicable: early non-PTY CLI, no terminal frame",
                "stdout_file": self._save_raw("client-stdout.bin", stdout),
                "stderr_file": self._save_raw("client-stderr.txt", stderr),
            })
            self.evidence["observations"]["trap"].update({
                "requests": list(self.trap.RequestHandlerClass.request_list),
                "count": len(self.trap.RequestHandlerClass.request_list),
            })
            self._save_evidence()
            process.stdout.close()
            process.stderr.close()
            self.fail("early-error CLI exceeded startup timeout")
        observation = self.evidence["observations"].setdefault("client_process", {})
        observation.update({
            "argv": command,
            "cwd": str(self.cwd),
            "environment": self._environment_description(),
            "exit_code": process.returncode,
            "signal": -process.returncode if process.returncode < 0 else None,
            "timeout": timed_out,
            "fallback_termination": fallback,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "decoded_frame": "not applicable: early non-PTY CLI, no terminal frame",
            "stdout_file": self._save_raw("client-stdout.bin", stdout),
            "stderr_file": self._save_raw("client-stderr.txt", stderr),
        })
        self.evidence["observations"]["trap"].update({
            "requests": list(self.trap.RequestHandlerClass.request_list),
            "count": len(self.trap.RequestHandlerClass.request_list),
        })
        self._save_evidence()
        self.evidence["observations"]["client_process"]["stdout_diagnostic_contains_tui_marker"] = "Ask anything…" in output
        process.stdout.close()
        process.stderr.close()
        self.assertEqual(process.returncode, 1)
        if isinstance(expected_message, tuple):
            self.assertTrue(any(message.lower() in output.lower() for message in expected_message))
        else:
            self.assertIn(expected_message.lower(), output.lower())
        self.assertEqual(self.trap.RequestHandlerClass.request_list, [])
        self.assertNotIn("Ask anything…", output)

    def test_a04_missing_directory_fails_before_server_request_or_tui(self):
        missing = self.root / "missing"
        self.assertFalse(missing.exists())
        self._assert_early_error(
            lambda trap: ["--server", trap, str(missing)],
            ("enoent", "directory not found"),
        )

    def test_a05_server_and_standalone_conflict_fails_early(self):
        self._assert_early_error(
            lambda trap: ["--server", trap, "--standalone"],
            "--server and --standalone cannot be combined",
        )


if __name__ == "__main__":
    unittest.main()
