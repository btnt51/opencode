import base64
import datetime
import http.client
import json
import os
import re
import socket
import subprocess
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_list


class TestReload(unittest.TestCase):
    def setUp(self):
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(self.cleanup_inner)
        self.inner.setUp()
        self.inner.profile_roots = {"empty": self.inner.root / "project"}
        self.inner.bootstrap = self.inner.profile_roots["empty"]
        self.bootstrap = self.inner.bootstrap
        self.inner._configure_environment()
        self.inner._install_runtime()
        self.evidence = self.inner.evidence
        self.evidence.setdefault("reload", {"operations": []})
        self.evidence["reload"].setdefault("operations", [])
        self.evidence_path = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"]) / "reload-public-evidence.json"
        self.inner.evidence_path = self.evidence_path
        self.evidence["reload"]["evidence_path"] = str(self.evidence_path)
        self.config_path = self.bootstrap / "opencode.json"
        self.original_config = self.config_path.read_bytes()
        self.addCleanup(self.restore_config)
        self.old_config = json.dumps(
            {"agents": {"reload_probe": {"mode": "primary", "description": "RELOAD_OLD"}}},
            separators=(",", ":"),
        ).encode()
        self.new_config = json.dumps(
            {"agents": {"reload_probe": {"mode": "primary", "description": "RELOAD_NEW"}}},
            separators=(",", ":"),
        ).encode()
        self.config_path.write_bytes(self.old_config)
        self.record("config_snapshots", {
            "original": self.original_config,
            "old": self.old_config,
        })
        self.inner.environment["OPENCODE_FILEWATCHER_DISABLE"] = "1"
        self.service_maybe_started = False

    def save(self):
        self.inner._save_evidence()

    def cleanup_inner(self):
        try:
            result = self.inner.doCleanups()
        except Exception as exc:
            if hasattr(self, "evidence"):
                self.record("frozen_helper_cleanup", {"raised": repr(exc), "completed": False})
            raise
        if hasattr(self, "evidence"):
            self.record("frozen_helper_cleanup", {"returned": result, "completed": True})
        self.assertTrue(result)

    def record(self, operation, value):
        self.evidence["reload"]["operations"].append({"operation": operation, "result": self.json_safe(value)})
        self.save()
        return value

    def json_safe(self, value):
        if isinstance(value, bytes):
            return {"encoding": "base64", "data": base64.b64encode(value).decode("ascii")}
        if isinstance(value, Path):
            return str(value)
        if isinstance(value, dict):
            return {str(key): self.json_safe(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.json_safe(item) for item in value]
        return value

    def stream_text(self, value):
        return value.decode(errors="replace") if isinstance(value, bytes) else value or ""

    def restore_config(self):
        result = {"attempted": True}
        try:
            self.config_path.write_bytes(self.original_config)
            actual = self.config_path.read_bytes()
            result["restored"] = actual == self.original_config
            result["actual_bytes"] = actual
            result["original_bytes"] = self.original_config
        except Exception as exc:
            result["restored"] = False
            result["error"] = repr(exc)
        self.record("restore_original_config", result)
        self.assertTrue(result["restored"], "bootstrap config restoration failed")

    def command(self, argv, cwd, timeout=30, env=None, input_text=None):
        return self.inner._run(argv, cwd, timeout=timeout, extra_env=env, input_text=input_text)

    def request(self, method, path, body=None, timeout=10):
        url = self.base_url + path
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Authorization", "Basic " + base64.b64encode(b"opencode:mcp-list-test-password").decode())
        if data is not None:
            request.add_header("Content-Type", "application/json")
        started = time.monotonic()
        result = {"url": url, "method": method, "status": None, "body": b"", "read_error": None}
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result["status"] = response.status
                result["body"] = self.read_body(response, result)
        except urllib.error.HTTPError as exc:
            result["status"] = exc.code
            result["body"] = self.read_body(exc, result)
        except Exception as exc:
            result["read_error"] = repr(exc)
        result["elapsed_seconds"] = time.monotonic() - started
        try:
            result["json"] = json.loads(result["body"])
        except (ValueError, UnicodeDecodeError):
            result["json"] = None
        return result

    def read_body(self, response, result):
        chunks = []
        try:
            while True:
                chunk = response.read(4096)
                if not chunk:
                    break
                chunks.append(chunk)
        except http.client.IncompleteRead as exc:
            if exc.partial:
                chunks.append(exc.partial)
            result["read_error"] = repr(exc)
        except Exception as exc:
            result["read_error"] = repr(exc)
        return b"".join(chunks)

    def activate(self):
        query = urllib.parse.urlencode({"location[directory]": str(self.bootstrap)})
        deadline = time.monotonic() + 10
        result = None
        for attempt in range(5):
            result = self.record("integration_activation", self.request("GET", "/api/integration?" + query, timeout=min(10, max(0.1, deadline - time.monotonic()))))
            if result["status"] == 200:
                break
            payload = result["json"]
            if result["status"] != 503 or result["read_error"] or not isinstance(payload, dict) or payload.get("code") not in ("service_starting", "service_stopping") or time.monotonic() >= deadline or attempt == 4:
                break
            time.sleep(min(0.2, max(0, deadline - time.monotonic())))
        self.assertEqual(result["status"], 200)
        payload = result["json"]
        self.assertEqual(payload["location"]["directory"], str(self.bootstrap))
        self.assertIsInstance(payload["data"], list)
        plugins = self.record("plugin_activation", self.request("GET", "/api/plugin?" + query))
        self.assertEqual(plugins["status"], 200)
        plugin_data = plugins["json"]["data"]
        self.assertTrue(all(isinstance(item.get("state"), dict) for item in plugin_data))
        self.assertTrue(any(item.get("id") == "opencode.config.agent" and item["state"].get("status") == "active" for item in plugin_data))
        self.assertTrue(all(item["state"].get("status") != "failed" for item in plugin_data))

    def agent(self):
        query = urllib.parse.urlencode({"location[directory]": str(self.bootstrap)})
        result = self.record("agent_read", self.request("GET", "/api/agent?" + query))
        self.assertEqual(result["status"], 200)
        payload = result["json"]
        self.assertEqual(payload["location"]["directory"], str(self.bootstrap))
        agents = payload["data"]
        agent = next(item for item in agents if item.get("id") == "reload_probe")
        self.assertEqual(agent.get("mode"), "primary")
        return agent

    def check_preserved(self, sentinel, expected_pid):
        self.assertEqual(self.agent().get("description"), "RELOAD_NEW")
        health_result = self.record("managed_health", self.request("GET", "/api/info"))
        health = self.require_health(health_result)
        self.assertEqual(health["pid"], expected_pid)
        self.assertEqual(health["urls"], self.initial_health["urls"])
        self.assert_service_status("running_status_after_case")
        exported = self.record("session_export", self.request("GET", "/api/experimental/session/" + sentinel + "/export"))
        self.assertEqual(exported["status"], 200)
        self.assertEqual(exported["json"], self.canonical_export)
        inventory = self.record("session_inventory", self.request("GET", "/api/session?parentID=null&order=desc&limit=20"))
        self.assertEqual(inventory["status"], 200)
        self.assertEqual([item["id"] for item in inventory["json"]["data"]], [sentinel])
        active = self.record("active_session", self.request("GET", "/api/session/active"))
        self.assertEqual(active["status"], 200)
        self.assertEqual(active["json"], {"data": {}})
        actual = self.config_path.read_bytes()
        self.record("config_bytes", {"bytes": actual})
        self.assertEqual(actual, self.new_config)

    def require_health(self, result):
        self.assertEqual(result["status"], 200)
        self.assertIsNone(result["read_error"])
        health = result["json"]
        self.assertIsInstance(health, dict)
        self.assertEqual(health.get("version"), "local")
        self.assertIs(type(health.get("pid")), int)
        self.assertGreater(health["pid"], 0)
        self.assertIsInstance(health.get("urls"), list)
        self.assertTrue(all(isinstance(url, str) for url in health["urls"]))
        self.assertIn(self.base_url, health["urls"])
        self.assertIsInstance(health.get("paths"), dict)
        self.assertIsInstance(health["paths"].get("tmp"), str)
        return health

    def valid_health(self, health):
        return (
            isinstance(health, dict)
            and health.get("version") == "local"
            and type(health.get("pid")) is int
            and health["pid"] > 0
            and isinstance(health.get("urls"), list)
            and all(isinstance(url, str) for url in health["urls"])
            and self.base_url in health["urls"]
            and isinstance(health.get("paths"), dict)
            and isinstance(health["paths"].get("tmp"), str)
        )

    def wait_health(self):
        deadline = time.monotonic() + 90
        while True:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "service health readiness deadline expired")
            result = self.record("http_health", self.request("GET", "/api/info", timeout=min(10, remaining)))
            self.assertIsNone(result["read_error"])
            if result["status"] == 200:
                return self.require_health(result)
            self.assertEqual(result["status"], 503)
            self.assertTrue(self.valid_health(result["json"]))
            time.sleep(min(0.2, max(0, deadline - time.monotonic())))

    def assert_service_status(self, name):
        result = self.record(name, self.inner._service_status())
        self.assert_natural_process(result, 0, self.base_url + "\n", "", 90)

    def assert_natural_process(self, result, code, stdout, stderr, bound):
        self.assert_process_lifecycle(result, bound)
        self.assertEqual((result["exit"], result["stdout"], result["stderr"]), (code, stdout, stderr))

    def assert_process_lifecycle(self, result, bound):
        self.assertTrue(result["process_started"])
        self.assertFalse(result["timed_out"])
        self.assertTrue(result["reaped"])
        self.assertIsNone(result["signal"])
        self.assertLessEqual(result["elapsed_seconds"], bound)
        self.assertIsNotNone(result["completed_monotonic"])
        self.assertIsInstance(result["completed_at_utc"], str)
        self.assertTrue(all(not value for key, value in result.items() if "fallback" in key.lower()))
        self.assertTrue(all(not value for key, value in result.items() if "timeout" in key.lower() and any(word in key.lower() for word in ("action", "wait", "kill"))))

    def assert_natural_cli(self, result, code, stdout, stderr):
        self.assert_natural_process(result, code, stdout, stderr, 30)

    def test_reload(self):
        source_argv = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        source = self.record("source_preflight", self.command(source_argv, self.bootstrap))
        self.assert_natural_cli(source, 0, "stopped\n", "")
        p = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        version = self.record("version_preflight", self.command(p + ["--version"], self.bootstrap))
        self.assert_natural_cli(version, 0, "opencode vlocal\n", "")
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            port = reserved.getsockname()[1]
            for name, args in (
                ("set_hostname", ["set", "hostname", "127.0.0.1"]),
                ("set_port", ["set", "port", str(port)]),
                ("set_password", ["set", "password", "mcp-list-test-password"]),
            ):
                result = self.record(name, self.inner._service_command(args, timeout=90))
                self.assert_natural_process(result, 0, "", "", 90)
        self.inner.service_maybe_started = True
        start = self.record("service_start", self.inner._service_command(["start"], timeout=90))
        self.base_url = "http://127.0.0.1:" + str(port)
        self.assert_natural_process(start, 0, self.base_url + "\n", "", 90)
        self.assert_service_status("running_status_after_start")
        self.initial_health = self.wait_health()
        self.activate()
        self.assertEqual(self.agent().get("description"), "RELOAD_OLD")
        created = self.record("session_create", self.request("POST", "/api/session", {"title": "RELOAD_KEEP", "location": {"directory": str(self.bootstrap)}}))
        self.assertEqual(created["status"], 200)
        sentinel = created["json"]["data"]["id"]
        exported = self.record("session_export_initial", self.request("GET", "/api/experimental/session/" + sentinel + "/export"))
        self.assertEqual(exported["status"], 200)
        self.assertEqual(exported["json"]["data"]["messages"], [])
        self.canonical_export = exported["json"]
        self.config_path.write_bytes(self.new_config)
        self.record("config_new_bytes", {"bytes": self.new_config})
        self.assertEqual(self.agent().get("description"), "RELOAD_OLD")
        managed = self.record("reload_managed", self.command(p + ["reload", "--server", self.base_url], self.bootstrap, env={"OPENCODE_PASSWORD": "mcp-list-test-password"}))
        self.assert_natural_cli(managed, 0, "Configuration reloaded\n", "")
        self.activate()
        self.assertEqual(self.agent().get("description"), "RELOAD_NEW")
        self.check_preserved(sentinel, self.initial_health["pid"])

        standalone_argv = p + ["reload", "--standalone"]
        standalone_env = dict(self.inner.environment)
        standalone_started = time.monotonic()
        standalone_started_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        try:
            process = subprocess.Popen(standalone_argv, cwd=self.bootstrap, env=standalone_env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        except Exception as exc:
            failed_launch = {
                "process_started": False,
                "pid": None,
                "argv": standalone_argv,
                "cwd": str(self.bootstrap),
                "exit": None,
                "stdout": "",
                "stderr": repr(exc),
                "timed_out": False,
                "reaped": True,
                "signal": None,
                "elapsed_seconds": time.monotonic() - standalone_started,
                "completed_monotonic": time.monotonic(),
                "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            }
            self.record("reload_standalone_started", failed_launch)
            self.fail("standalone reload process did not start")
        self.addCleanup(self.reap_standalone, process, standalone_started)
        standalone_record = {"process_started": True, "pid": process.pid, "argv": standalone_argv, "cwd": str(self.bootstrap), "started_at_utc": standalone_started_at}
        self.record("reload_standalone_started", standalone_record)
        try:
            stdout, stderr = process.communicate(timeout=30)
            standalone_record.update(exit=process.returncode, stdout=stdout, stderr=stderr, timed_out=False, reaped=process.poll() is not None, signal=-process.returncode if process.returncode < 0 else None, fallback_waits=[], elapsed_seconds=time.monotonic() - standalone_started, completed_monotonic=time.monotonic(), completed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        except subprocess.TimeoutExpired as exc:
            initial_snapshot = {
                "stage": "initial_communicate_timeout",
                "stdout": self.stream_text(exc.stdout),
                "stderr": self.stream_text(exc.stderr),
                "elapsed_seconds": time.monotonic() - standalone_started,
                "completed_monotonic": time.monotonic(),
            }
            standalone_record.update(
                exit=None,
                stdout=initial_snapshot["stdout"],
                stderr=initial_snapshot["stderr"],
                timed_out=True,
                reaped=False,
                signal=None,
                fallback_waits=[],
                timeout_snapshots=[initial_snapshot],
                elapsed_seconds=time.monotonic() - standalone_started,
                completed_monotonic=None,
                completed_at_utc=None,
            )
            self.record("reload_standalone_timeout", standalone_record.copy())
            for _ in range(2):
                try:
                    stdout, stderr = process.communicate(timeout=2)
                    standalone_record["fallback_waits"].append({"stdout": stdout, "stderr": stderr, "reaped": process.poll() is not None})
                    standalone_record.update(exit=process.returncode, stdout=stdout, stderr=stderr, signal=-process.returncode if process.returncode is not None and process.returncode < 0 else None, completed_monotonic=time.monotonic(), completed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
                    break
                except subprocess.TimeoutExpired as fallback:
                    snapshot = {
                        "stage": "fallback_wait_" + str(len(standalone_record["fallback_waits"]) + 1) + "_timeout",
                        "stdout": self.stream_text(fallback.stdout),
                        "stderr": self.stream_text(fallback.stderr),
                        "elapsed_seconds": time.monotonic() - standalone_started,
                        "completed_monotonic": time.monotonic(),
                        "reaped": False,
                    }
                    standalone_record["timeout_snapshots"].append(snapshot)
                    standalone_record["fallback_waits"].append(snapshot.copy())
                    self.record("reload_standalone_fallback_timeout", snapshot)
            if process.poll() is None:
                standalone_record["signal_action"] = {"action": "kill", "monotonic": time.monotonic()}
                self.record("reload_standalone_signal_action", standalone_record["signal_action"].copy())
                process.kill()
                try:
                    stdout, stderr = process.communicate(timeout=2)
                    standalone_record["fallback_after_kill"] = {"stdout": stdout, "stderr": stderr, "reaped": process.poll() is not None}
                    standalone_record.update(exit=process.returncode, stdout=stdout, stderr=stderr, signal=-process.returncode if process.returncode is not None and process.returncode < 0 else None, completed_monotonic=time.monotonic(), completed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
                except subprocess.TimeoutExpired as fallback:
                    snapshot = {
                        "stage": "fallback_after_kill_timeout",
                        "stdout": self.stream_text(fallback.stdout),
                        "stderr": self.stream_text(fallback.stderr),
                        "elapsed_seconds": time.monotonic() - standalone_started,
                        "completed_monotonic": time.monotonic(),
                        "reaped": False,
                    }
                    standalone_record["timeout_snapshots"].append(snapshot)
                    standalone_record["fallback_after_kill"] = snapshot.copy()
                    self.record("reload_standalone_fallback_after_kill_timeout", snapshot)
            standalone_record["reaped"] = process.poll() is not None
        self.record("reload_standalone", standalone_record)
        self.assertEqual((standalone_record["exit"], standalone_record["stdout"], standalone_record["stderr"]), (0, "Configuration reloaded\n", ""))
        self.assert_process_lifecycle(standalone_record, 30)
        self.assertEqual(standalone_record["fallback_waits"], [])
        self.check_preserved(sentinel, self.initial_health["pid"])

        with socket.socket() as refused:
            refused.bind(("127.0.0.1", 0))
            refused_url = "http://127.0.0.1:" + str(refused.getsockname()[1])
            refused_record = self.record("refused_endpoint", {"url": refused_url, "bound_non_listening": True})
            failed = self.record("reload_refused", self.command(p + ["reload", "--server", refused_url], self.bootstrap, env={"OPENCODE_PASSWORD": "mcp-list-test-password"}))
            self.assertTrue(failed["process_started"])
            self.assertEqual(failed["exit"], 1)
            self.assertEqual(failed["stdout"], "")
            self.assert_process_lifecycle(failed, 30)
            self.assertEqual(re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", failed["stderr"].splitlines()[0]), "Error: Could not reach server at " + refused_url)
        self.check_preserved(sentinel, self.initial_health["pid"])

    def reap_standalone(self, process, started_monotonic):
        result = {"pid": process.pid, "already_exited": process.poll() is not None, "waited": False, "killed": False}
        try:
            stdout, stderr = process.communicate(timeout=2)
            result["waited"] = True
            result.update(exit=process.returncode, stdout=stdout, stderr=stderr)
        except subprocess.TimeoutExpired as exc:
            snapshot = {
                "stage": "cleanup_reap_initial_timeout",
                "stdout": self.stream_text(exc.stdout),
                "stderr": self.stream_text(exc.stderr),
                "elapsed_seconds": time.monotonic() - started_monotonic,
                "completed_monotonic": time.monotonic(),
            }
            result.setdefault("timeout_snapshots", []).append(snapshot)
            self.record("standalone_cleanup_reap_timeout", snapshot)
            result["timed_out_wait"] = True
            result["signal_action"] = {"action": "kill", "monotonic": time.monotonic()}
            self.record("standalone_cleanup_reap_signal_action", result["signal_action"].copy())
            process.kill()
            result["killed"] = True
            try:
                stdout, stderr = process.communicate(timeout=2)
                result["waited"] = True
                result.update(exit=process.returncode, stdout=stdout, stderr=stderr)
            except subprocess.TimeoutExpired as final:
                snapshot = {
                    "stage": "cleanup_reap_after_kill_timeout",
                    "stdout": self.stream_text(final.stdout),
                    "stderr": self.stream_text(final.stderr),
                    "elapsed_seconds": time.monotonic() - started_monotonic,
                    "completed_monotonic": time.monotonic(),
                }
                result["timeout_snapshots"].append(snapshot)
                self.record("standalone_cleanup_reap_after_kill_timeout", snapshot)
                result["wait_failed"] = True
        result["reaped"] = process.poll() is not None
        result["signal"] = -process.returncode if process.returncode is not None and process.returncode < 0 else None
        result["elapsed_seconds"] = time.monotonic() - started_monotonic
        result["completed_monotonic"] = time.monotonic() if result["reaped"] else None
        result["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat() if result["reaped"] else None
        self.record("standalone_cleanup_reap", result)


if __name__ == "__main__":
    unittest.main()
