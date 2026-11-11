"""Public end-to-end reference for `mcp list` with local stdio servers."""

import base64
import datetime
import datetime
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


EMPTY_OUTPUT = "No MCP servers configured\n"
CONNECTED_OUTPUT = "✓ a     connected\n✓ zulu  connected\n"
FAILED_OUTPUT = "✗ broken  failed: Connection closed\n"
SYNTHETIC_PASSWORD = "mcp-list-test-password"
FIXTURE = Path(__file__).with_name("fixture_mcp_list.py").resolve()


class TestMcpList(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="mcp-list-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.artifact_dir = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"]).resolve()
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifact_dir / "mcp-list-public-evidence.json"
        self.evidence = {
            "format": "mcp-list-public-evidence-v1",
            "profiles": {},
            "preflights": {},
            "service": {"commands": [], "observations": [], "cleanup": []},
            "http": [],
            "runtime": {},
        }
        self.service_maybe_started = False
        self.base_url = None
        self.profile_roots = {name: self.root / name for name in ("empty", "connected", "failed")}
        self.transcripts = {}
        self.expected_configs = {}
        self.environment = {}
        self.command = []
        self.runtime = {}
        self.bootstrap = self.profile_roots["empty"]
        self.addCleanup(self._cleanup)
        self._save_evidence()

    def _save_evidence(self):
        self.evidence_path.write_text(json.dumps(self.evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _run(self, argv, cwd, *, timeout=30, input_text=None, extra_env=None, immediate_kill_on_timeout=False):
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                argv,
                cwd=cwd,
                env={**self.environment, **(extra_env or {})},
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as error:
            return {
                "argv": argv,
                "cwd": str(cwd),
                "process_started": False,
                "launch_error": str(error),
                "stdout": "",
                "stderr": "",
                "exit": None,
                "signal": None,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "completed_monotonic": time.monotonic(),
                "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "timed_out": False,
                "reaped": False,
            }
        try:
            stdout, stderr = process.communicate(input=input_text, timeout=timeout)
            return {
                "argv": argv,
                "cwd": str(cwd),
                "process_started": True,
                "stdout": stdout,
                "stderr": stderr,
                "exit": process.returncode,
                "signal": -process.returncode if process.returncode is not None and process.returncode < 0 else None,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "completed_monotonic": time.monotonic(),
                "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "timed_out": False,
                "reaped": True,
            }
        except subprocess.TimeoutExpired as error:
            def as_text(value):
                return value.decode() if isinstance(value, bytes) else (value or "")

            stream_observations = [{"stage": "initial_timeout", "stdout": as_text(error.stdout), "stderr": as_text(error.stderr)}]
            fallback = []
            if process.poll() is None:
                if immediate_kill_on_timeout:
                    try:
                        process.kill()
                        fallback.append({"action": "kill", "sent": True})
                    except OSError as kill_error:
                        fallback.append({"action": "kill", "sent": False, "error": str(kill_error), "observed_exit": process.poll()})
                else:
                    try:
                        process.terminate()
                        fallback.append({"action": "terminate", "sent": True})
                    except OSError as terminate_error:
                        fallback.append({"action": "terminate", "sent": False, "error": str(terminate_error), "observed_exit": process.poll()})
            else:
                fallback.append({"action": "not_needed", "observed_exit": process.returncode})

            output = None
            for wait_seconds in ((2,) if immediate_kill_on_timeout else (2, 2)):
                try:
                    output = process.communicate(timeout=wait_seconds)
                    fallback.append({"action": "communicate_reap", "completed": True, "wait_seconds": wait_seconds})
                    break
                except subprocess.TimeoutExpired as fallback_error:
                    stream_observations.append({
                        "stage": f"fallback_timeout_{len(stream_observations)}",
                        "stdout": as_text(fallback_error.stdout),
                        "stderr": as_text(fallback_error.stderr),
                    })
                    if not immediate_kill_on_timeout and not any(item["action"] == "kill" for item in fallback):
                        try:
                            process.kill()
                            fallback.append({"action": "kill", "sent": True})
                        except OSError as kill_error:
                            fallback.append({"action": "kill", "sent": False, "error": str(kill_error), "observed_exit": process.poll()})
                    fallback.append({"action": "communicate_reap", "completed": False, "wait_seconds": wait_seconds})

            final_stdout, final_stderr = output if output is not None else (stream_observations[-1]["stdout"], stream_observations[-1]["stderr"])
            return {
                "argv": argv,
                "cwd": str(cwd),
                "process_started": True,
                "stdout": final_stdout,
                "stderr": final_stderr,
                "stream_observations": stream_observations,
                "exit": process.returncode,
                "signal": -process.returncode if process.returncode is not None and process.returncode < 0 else None,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "completed_monotonic": time.monotonic(),
                "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "timed_out": True,
                "fallback_termination": fallback,
                "reaped": process.returncode is not None,
                "fallback_cleanup_exhausted": output is None,
            }

    def _save_command(self, result, *, collection):
        collection.append(result)
        self._save_evidence()

    def _service_command(self, args, *, timeout=30, immediate_kill_on_timeout=False):
        result = self._run([*self.command, "service", *args], self.bootstrap, timeout=timeout, extra_env={"OPENCODE_SERVER_PASSWORD": SYNTHETIC_PASSWORD}, immediate_kill_on_timeout=immediate_kill_on_timeout)
        self._save_command(result, collection=self.evidence["service"]["commands"])
        return result

    def _service_status(self, *, timeout=10, immediate_kill_on_timeout=False):
        result = self._service_command(["status"], timeout=timeout, immediate_kill_on_timeout=immediate_kill_on_timeout)
        result["observed_at_utc"] = result["completed_at_utc"]
        self.evidence["service"]["observations"].append(result)
        self._save_evidence()
        return result

    def _api_request(self, base_url, endpoint, directory, *, activate=False, profile=None):
        query = urllib.parse.urlencode({"location[directory]": str(directory)})
        url = f"{base_url}{endpoint}?{query}"
        request = urllib.request.Request(
            url,
            headers={"Authorization": "Basic " + base64.b64encode(f"opencode:{SYNTHETIC_PASSWORD}".encode()).decode()},
        )
        observations = []
        status_code = None
        body = b""
        for attempt in range(5 if activate else 1):
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    status_code, body = response.status, response.read()
            except urllib.error.HTTPError as error:
                status_code, body = error.code, error.read()
            except Exception as error:
                item = {"url": url, "attempt": attempt + 1, "transport_error": str(error)}
                observations.append(item)
                self.evidence["http"].append(item)
                bucket = "activation" if activate else "mcp" if endpoint == "/api/mcp" else None
                if profile is not None and bucket is not None:
                    self.evidence["profiles"][profile]["http"][bucket].append(item)
                self._save_evidence()
                raise
            item = {"url": url, "attempt": attempt + 1, "status": status_code, "body": body.decode("utf-8", errors="replace")}
            observations.append(item)
            self.evidence["http"].append(item)
            bucket = "activation" if activate else "mcp" if endpoint == "/api/mcp" else None
            if profile is not None and bucket is not None:
                self.evidence["profiles"][profile]["http"][bucket].append(item)
            self._save_evidence()
            if not activate or status_code != 503:
                break
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                break
            if not isinstance(payload, dict) or payload.get("code") not in ("service_starting", "service_stopping"):
                break
            if attempt < 4:
                time.sleep(0.2)
        return status_code, json.loads(body), observations

    def _install_runtime(self):
        self.command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        self.runtime = runtime
        python = shutil.which("python3") or shutil.which("python")
        self.assertIsNotNone(python)
        python = str(Path(python).resolve())
        source_files = {
            "bunfig.toml": (Path(runtime["bunfig_path"]), runtime["bunfig_sha256"]),
            "tsconfig.json": (Path(runtime["tsconfig_path"]), runtime["tsconfig_sha256"]),
        }
        for profile, root in self.profile_roots.items():
            root.mkdir()
            profile_runtime = {}
            for name, (source, expected_hash) in source_files.items():
                content = source.read_bytes()
                actual_hash = hashlib.sha256(content).hexdigest()
                self.assertEqual(actual_hash, expected_hash)
                (root / name).write_bytes(content)
                profile_runtime[name] = actual_hash
            dependencies = Path(runtime["node_modules_path"]).resolve()
            self.assertTrue(dependencies.is_absolute())
            (root / "node_modules").symlink_to(dependencies, target_is_directory=True)
            profile_runtime["node_modules_path"] = str(dependencies)
            self.evidence["runtime"][profile] = profile_runtime

            if profile == "empty":
                config = {"mcp": {"servers": {}}}
            elif profile == "connected":
                config = {"mcp": {"servers": {
                    "zulu": {"type": "local", "command": [python, str(FIXTURE), "connected", str(root / "zulu.jsonl")]},
                    "a": {"type": "local", "command": [python, str(FIXTURE), "connected", str(root / "a.jsonl")]},
                }}}
            else:
                config = {"mcp": {"servers": {
                    "broken": {"type": "local", "command": [python, str(FIXTURE), "failed", str(root / "broken.jsonl")]},
                }}}
            content = (json.dumps(config, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
            config_path = root / "opencode.json"
            config_path.write_bytes(content)
            self.expected_configs[profile] = {"path": config_path, "bytes": content, "json": config}
            self.transcripts[profile] = [root / f"{name}.jsonl" for name in ({"empty": [], "connected": ["a", "zulu"], "failed": ["broken"]}[profile])]
            self.evidence["profiles"][profile] = {
                "cwd": str(root),
                "config_path": str(config_path),
                "config_bytes_before": content.decode(),
                "config_sha256_before": hashlib.sha256(content).hexdigest(),
                "expected_json": config,
                "commands": [],
                "http": {"activation": [], "mcp": [], "settled": None},
                "api_info": None,
                "fixtures": [],
                "transcript_paths": [str(path) for path in self.transcripts[profile]],
            }
        self._save_evidence()

    def _configure_environment(self):
        env_root = self.root / "env"
        env_root.mkdir()
        self.environment = {
            "HOME": os.environ["HOME"],
            "PATH": os.environ["PATH"],
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TZ": "UTC",
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "OPENCODE_TEST_HOME": str(env_root / "test-home"),
            "OPENCODE_CONFIG_DIR": str(env_root / "opencode-config"),
            "XDG_CONFIG_HOME": str(env_root / "xdg-config"),
            "XDG_DATA_HOME": str(env_root / "xdg-data"),
            "XDG_STATE_HOME": str(env_root / "xdg-state"),
            "XDG_CACHE_HOME": str(env_root / "xdg-cache"),
            "TMPDIR": str(env_root / "tmp"),
        }
        for key in ("OPENCODE_TEST_HOME", "OPENCODE_CONFIG_DIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR"):
            Path(self.environment[key]).mkdir(parents=True, exist_ok=True)
        self.evidence["sanitized_environment"] = {
            key: "<actual HOME>" if key == "HOME" else "<approved PATH>" if key == "PATH" else value
            for key, value in self.environment.items()
        }

    def _capture_transcripts(self):
        for profile, paths in self.transcripts.items():
            entries = []
            for path in paths:
                if path.exists():
                    entries.append({"path": str(path), "text": path.read_text(encoding="utf-8")})
            self.evidence["profiles"].setdefault(profile, {"cwd": str(self.profile_roots[profile]), "fixtures": []})["fixtures"] = entries
        self._save_evidence()

    def _cleanup(self):
        errors = []
        if self.service_maybe_started:
            try:
                stopped = self._service_command(["stop"], timeout=90)
                stop_returned_at = stopped["completed_at_utc"]
                stop_returned = stopped["completed_monotonic"]
                stop_ok = stopped["process_started"] and not stopped["timed_out"] and stopped["exit"] == 0 and stopped["stderr"] == ""
                self.evidence["service"]["cleanup"].append({"stop": stopped, "stop_returned_at_utc": stop_returned_at, "stop_returned_monotonic": stop_returned, "stop_succeeded": stop_ok})
                if not stop_ok:
                    errors.append("public service stop command was unsuccessful")
                deadline = stop_returned + 10
                witness = None
                witness_at = None
                while time.monotonic() < deadline:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    witness = self._service_status(timeout=remaining, immediate_kill_on_timeout=True)
                    witness_at = witness["completed_at_utc"]
                    if witness["exit"] == 0 and witness["stdout"] == "stopped\n" and witness["stderr"] == "":
                        break
                    time.sleep(min(0.2, max(0, deadline - time.monotonic())))
                final_ok = witness is not None and witness["exit"] == 0 and witness["stdout"] == "stopped\n" and witness["stderr"] == ""
                self.evidence["service"]["cleanup"].append({"stopped_witness": witness, "witness_at_utc": witness_at, "passed": final_ok, "deadline_seconds_after_stop_return": 10})
                if not final_ok:
                    errors.append("public service did not report exactly stopped\n within ten seconds after stop returned")
            except Exception as error:
                self.evidence["service"]["cleanup"].append({"cleanup_error": str(error)})
                errors.append("public service stop or status cleanup failed")
        try:
            self._capture_transcripts()
        except Exception as error:
            self.evidence["service"]["cleanup"].append({"transcript_capture_error": str(error)})
            errors.append("fixture transcript capture failed")
        for profile in ("connected",):
            profile_evidence = self.evidence["profiles"].get(profile, {})
            entries = profile_evidence.get("fixtures", [])
            attempted = bool(profile_evidence.get("commands"))
            closure_ok = not attempted
            try:
                closure_ok = closure_ok or (bool(entries) and all(
                    any(record.get("event") == "stdin_closed" for record in (json.loads(line) for line in entry["text"].splitlines()))
                    for entry in entries
                ))
            except Exception as error:
                self.evidence["service"]["cleanup"].append({"profile": profile, "transcript_parse_error": str(error)})
                closure_ok = False
            self.evidence["service"]["cleanup"].append({"profile": profile, "stdin_closed_after_stop": closure_ok, "fixture_invoked": attempted})
            if self.service_maybe_started and attempted and not closure_ok:
                errors.append("connected fixture stdin did not close after service stop")
        for profile, expected in self.expected_configs.items():
            try:
                actual = expected["path"].read_bytes()
                unchanged = actual == expected["bytes"]
                self.evidence["profiles"][profile]["config_bytes_after"] = actual.decode(errors="replace")
                self.evidence["profiles"][profile]["config_sha256_after"] = hashlib.sha256(actual).hexdigest()
                self.evidence["profiles"][profile]["config_unchanged"] = unchanged
                if not unchanged:
                    errors.append(f"{profile} configuration bytes changed")
            except Exception as error:
                self.evidence["profiles"].setdefault(profile, {})["config_cleanup_error"] = str(error)
                errors.append(f"{profile} configuration cleanup observation failed")
        try:
            self._save_evidence()
        except Exception:
            errors.append("public evidence artifact could not be saved")
        if errors:
            raise AssertionError("; ".join(errors))

    def test_three_profiles(self):
        self._configure_environment()
        self._install_runtime()

        source_preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        status = self._run(source_preflight, self.bootstrap)
        self.evidence["preflights"]["source_service_status"] = status
        self._save_evidence()
        self.assertEqual((status["exit"], status["stdout"], status["stderr"]), (0, "stopped\n", ""))

        version = self._run([*self.command, "--version"], self.bootstrap)
        self.evidence["preflights"]["version"] = version
        self._save_evidence()
        self.assertEqual((version["exit"], version["stdout"], version["stderr"]), (0, "opencode vlocal\n", ""))

        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        for args in (["set", "hostname", "127.0.0.1"], ["set", "port", str(port)], ["set", "password", SYNTHETIC_PASSWORD]):
            result = self._service_command(args)
            self.assertEqual((result["exit"], result["stderr"]), (0, ""))

        self.service_maybe_started = True
        started = self._service_command(["start"], timeout=90)
        self.assertEqual((started["exit"], started["stderr"]), (0, ""))
        start_deadline = time.monotonic() + 90
        while time.monotonic() < start_deadline:
            current = self._service_status()
            match = re.search(r"https?://(?:127\.0\.0\.1|localhost):\d+/?", current["stdout"])
            if current["exit"] == 0 and current["stderr"] == "" and match:
                self.base_url = match.group(0).rstrip("/")
                break
            time.sleep(0.2)
        self.assertIsNotNone(self.base_url)

        previous_info = None
        for profile, root in self.profile_roots.items():
            record = self.evidence["profiles"][profile]
            info_status, info, _ = self._api_request(self.base_url, "/api/info", root, profile=profile)
            self.assertEqual(info_status, 200)
            if previous_info is not None:
                self.assertEqual(info, previous_info)
            previous_info = info
            record["api_info"] = info
            self._save_evidence()

            activation_status, _, _ = self._api_request(self.base_url, "/api/integration", root, activate=True, profile=profile)
            self.assertEqual(activation_status, 200)
            self._save_evidence()

            expected_names = {"empty": set(), "connected": {"a", "zulu"}, "failed": {"broken"}}[profile]
            observations = []
            settled = None
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                status_code, payload, request_observations = self._api_request(self.base_url, "/api/mcp", root, profile=profile)
                observations.extend(request_observations)
                self.assertEqual(status_code, 200)
                self.assertEqual(payload["location"]["directory"], str(root))
                entries = payload["data"]
                if profile == "empty" and entries == []:
                    settled = payload
                    break
                if profile == "connected" and {entry["name"] for entry in entries} == expected_names and all(isinstance(entry["status"], dict) and entry["status"].get("status") == "connected" for entry in entries):
                    settled = payload
                    break
                if profile == "failed" and len(entries) == 1 and entries[0]["name"] == "broken" and isinstance(entries[0]["status"], dict) and entries[0]["status"].get("status") == "failed" and isinstance(entries[0]["status"].get("error"), str):
                    settled = payload
                    break
                time.sleep(0.2)
            record["http"]["settled"] = settled
            self._save_evidence()
            self.assertIsNotNone(settled)

            result = self._run([*self.command, "mcp", "list"], root, timeout=30, extra_env={"OPENCODE_SERVER_PASSWORD": SYNTHETIC_PASSWORD})
            record["commands"].append(result)
            self._save_evidence()
            expected_output = {"empty": EMPTY_OUTPUT, "connected": CONNECTED_OUTPUT, "failed": FAILED_OUTPUT}[profile]
            self.assertEqual((result["exit"], result["stdout"], result["stderr"]), (0, expected_output, ""))
            self.assertLessEqual(result["elapsed_seconds"], 30)

            saved_config_bytes = self.expected_configs[profile]["path"].read_bytes()
            self.assertEqual(saved_config_bytes, self.expected_configs[profile]["bytes"])
            parsed = self._run(
                [os.environ["OPENCODE_BUN"], "--no-env-file", "-e", 'const text = await Bun.stdin.text(); console.log(JSON.stringify(Bun.JSONC.parse(text)))'],
                root,
                input_text=saved_config_bytes.decode(),
            )
            record["parsed_config"] = parsed
            self._save_evidence()
            self.assertEqual((parsed["exit"], parsed["stderr"]), (0, ""))
            self.assertEqual(json.loads(parsed["stdout"]), self.expected_configs[profile]["json"])
            self.assertEqual(self.expected_configs[profile]["path"].read_bytes(), self.expected_configs[profile]["bytes"])
            self._assert_fixture_prefix(profile)

    def _assert_fixture_prefix(self, profile):
        expected_methods = {"connected": ["initialize", "notifications/initialized", "tools/list"], "failed": ["initialize"]}.get(profile)
        if expected_methods is None:
            return
        self._capture_transcripts()
        entries = self.evidence["profiles"][profile]["fixtures"]
        expected_count = 2 if profile == "connected" else 1
        self.assertEqual(len(entries), expected_count)
        for entry in entries:
            records = [json.loads(line) for line in entry["text"].splitlines()]
            methods = [item["request"].get("method") for item in records if item["event"] == "request"]
            self.assertEqual(methods, expected_methods)
            if profile == "failed":
                self.assertIn({"event": "intentional_exit", "code": 23}, records)


if __name__ == "__main__":
    unittest.main()
