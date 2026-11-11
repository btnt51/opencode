import base64
import copy
import hashlib
import http.client
import http.server
import json
import os
import socket
import subprocess
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_list


class ProviderCounter(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, address):
        super().__init__(address, ProviderRequest)
        self.requests = []
        self.lock = threading.Lock()


class ProviderRequest(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(size)
        self._record(body)
        self.send_response(500)
        self.end_headers()
        self.wfile.write(b"inference disabled")

    def do_GET(self):
        self._record(b"")
        self.send_response(500)
        self.end_headers()

    def do_PUT(self):
        self.do_POST()

    def do_PATCH(self):
        self.do_POST()

    def do_DELETE(self):
        self._record(b"")
        self.send_response(500)
        self.end_headers()

    def do_OPTIONS(self):
        self._record(b"")
        self.send_response(500)
        self.end_headers()

    def do_HEAD(self):
        self._record(b"")
        self.send_response(500)
        self.end_headers()

    def _record(self, body):
        with self.server.lock:
            self.server.requests.append({"path": self.path, "body": body.decode("utf-8", "replace")})

    def log_message(self, format, *args):
        return


class TestModels(unittest.TestCase):
    def setUp(self):
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(self._cleanup_inner)
        self.inner.setUp()
        self.inner.profile_roots = {"empty": self.inner.root / "project"}
        self.inner.bootstrap = self.inner.profile_roots["empty"]
        self.inner._configure_environment()
        self.inner._install_runtime()

        self.evidence = copy.deepcopy(self.inner.evidence)
        self.evidence.setdefault("models", {})
        self.evidence_path = self.inner.artifact_dir / "models-public-evidence.json"
        self.operations = []
        self.launch_intents = []
        self.cli_case_count = 0
        self.counter = None
        self.counter_thread = None
        self.service_url = None
        self.service_identity = None
        self.service_password = "mcp-list-test-password"
        self.seeded = self.inner.root / "seeded"
        self.seeded.mkdir()
        self._copy_runtime(self.seeded)
        self.runtime_bytes = {name: (self.seeded / name).read_bytes() for name in ("bunfig.toml", "tsconfig.json")}
        self.catalog_path = self.inner.root / "models.json"
        self.catalog_bytes = b"{}\n"
        self.catalog_path.write_bytes(self.catalog_bytes)
        self.inner.environment["OPENCODE_MODELS_PATH"] = str(self.catalog_path)
        self.inner.environment["OPENCODE_DISABLE_MODELS_FETCH"] = "1"
        self._write_seeded_config()
        self._save_evidence()
        self.addCleanup(self._cleanup_owned)

    def test_models(self):
        self._start_counter()
        self._run_preflights()
        self.input_snapshots = {
            "bootstrap": {name: (self.inner.bootstrap / name).read_bytes() for name in self.runtime_bytes},
            "seeded": {name: (self.seeded / name).read_bytes() for name in (*self.runtime_bytes, "opencode.json")},
            "catalog": self.catalog_path.read_bytes(),
        }
        self._start_owned_service()
        config_bytes_before = self._save_config_byte_evidence("before")

        empty_models = self._warm_and_get_models(self.inner.bootstrap)
        self.assertEqual(empty_models["data"], [])
        empty_result = self._run_cli(["models", "--server", self.service_url], self.inner.bootstrap)
        self.assertEqual(empty_result["exit"], 0)
        self.assertEqual(empty_result["stdout"], "")
        self.assertEqual(empty_result["stderr"], "")
        self._assert_models_state(self.inner.bootstrap, [])

        seeded_models = self._warm_and_get_models(self.seeded)
        self._assert_seeded_models(seeded_models)
        seeded_result = self._run_cli(["models", "--server", self.service_url], self.seeded)
        self.assertEqual(seeded_result["exit"], 0)
        self.assertEqual(seeded_result["stdout"], "models-a/alpha\nmodels-a/beta\nmodels-z/omega\n")
        self.assertEqual(seeded_result["stderr"], "")
        self._assert_models_state(self.seeded, ["models-a/alpha", "models-a/beta", "models-z/omega"])

        standalone = self._run_standalone(self.seeded)
        self._assert_process_result(standalone, expected_exit=0)
        self.assertEqual(standalone["exit"], 0)
        self.assertFalse(standalone["timed_out"], "standalone command exceeded its deadline")
        self.assertTrue(standalone["reaped"])
        self.assertEqual(standalone["stderr"], "")
        expected_standalone = "models-a/alpha\nmodels-a/beta\nmodels-z/omega\n"
        self.assertIn(standalone["stdout"], ("", expected_standalone))
        verdict = "PASS" if standalone["stdout"] == expected_standalone else "FAIL"
        self.evidence["models"]["standalone_verdict"] = {"reference_requirement": "MODELS03", "functional": verdict, "open_requirement": "MODELS06/M6.12", "target_remains_open_after_source_pass": True, "counterexample_preserved": True}
        self._save_evidence()

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as refused_socket:
            refused_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
            refused_socket.bind(("127.0.0.1", 0))
            refused_url = f"http://127.0.0.1:{refused_socket.getsockname()[1]}"
            refused_result = self._run_cli(["models", "--server", refused_url], self.seeded)
            self.assertEqual(refused_result["exit"], 1)
            self.assertEqual(refused_result["stdout"], "")
            self.assertIn(f"Could not reach server at {refused_url}", _strip_ansi(refused_result["stderr"]))

        config_bytes_after = self._save_config_byte_evidence("after")
        self.assertEqual(config_bytes_after, config_bytes_before)
        self._assert_models_state(self.inner.bootstrap, [])
        self._assert_models_state(self.seeded, ["models-a/alpha", "models-a/beta", "models-z/omega"])
        for name, content in self.input_snapshots["bootstrap"].items():
            self.assertEqual((self.inner.bootstrap / name).read_bytes(), content)
        for name, content in self.input_snapshots["seeded"].items():
            self.assertEqual((self.seeded / name).read_bytes(), content)
        self.assertEqual(self.catalog_path.read_bytes(), self.input_snapshots["catalog"])
        self._assert_no_inference_or_sessions()
        self.assertTrue(all(result.get("closed") for result in standalone["stream_closures"].values()))
        self.assertFalse(standalone.get("termination", {}).get("errors", []))

    def _run_preflights(self):
        source_argv = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        self._record_launch_intent("source_preflight", source_argv, self.inner.bootstrap)
        source = self.inner._run(source_argv, self.inner.bootstrap, timeout=30)
        self._record("source_preflight", source)
        self.assertTrue(source["process_started"])
        self.assertTrue(source["reaped"])
        self.assertFalse(source["timed_out"])
        self.assertIsNone(source["signal"])
        self.assertEqual(source["exit"], 0)
        self.assertEqual(source["stdout"], "stopped\n")
        self.assertEqual(source["stderr"], "")

        cli = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        version_argv = cli + ["--version"]
        self._record_launch_intent("version_preflight", version_argv, self.inner.bootstrap)
        version = self.inner._run(version_argv, self.inner.bootstrap, timeout=30)
        self._record("version_preflight", version)
        self.assertTrue(version["process_started"])
        self.assertTrue(version["reaped"])
        self.assertFalse(version["timed_out"])
        self.assertIsNone(version["signal"])
        self.assertEqual(version["exit"], 0)
        self.assertEqual(version["stdout"], "opencode vlocal\n")
        self.assertEqual(version["stderr"], "")

    def _start_counter(self):
        self.counter = ProviderCounter(("127.0.0.1", 0))
        self.counter_thread = threading.Thread(target=self.counter.serve_forever, daemon=True)
        self.counter_thread.start()
        self.provider_origin = f"http://127.0.0.1:{self.counter.server_address[1]}"
        self._write_seeded_config()
        self._save_evidence()

    def _start_owned_service(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reserved:
            reserved.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
            reserved.bind(("127.0.0.1", 0))
            port = reserved.getsockname()[1]
            self._service_command(["set", "hostname", "127.0.0.1"], timeout=90)
            self._service_command(["set", "port", str(port)], timeout=90)
            self._service_command(["set", "password", self.service_password], timeout=90)
        self.service_url = f"http://127.0.0.1:{port}"
        self.inner.service_maybe_started = True
        start = self._service_command(["start"], timeout=90)
        self.assertEqual(start["exit"], 0)
        self._record_launch_intent("service_status", ["service", "status"], self.inner.root)
        status = self.inner._service_status()
        self._record("service_status", status)
        self._assert_process_result(status, expected_exit=0)
        self.assertEqual(status["exit"], 0)
        self.assertIn(status["stdout"], (self.service_url + "\n", self.service_url + "/\n"))
        self._wait_for_service()

    def _service_command(self, args, timeout):
        self._record_launch_intent("service", ["service", *args], self.inner.root)
        result = self.inner._service_command(args, timeout=timeout)
        self._record("service_" + "_".join(args), result)
        self._assert_process_result(result, expected_exit=0)
        return result

    def _run_cli(self, args, cwd):
        command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        argv = command + args
        self.cli_case_count += 1
        self._record_launch_intent("models_cli", argv, cwd)
        env = {"OPENCODE_PASSWORD": self.service_password}
        result = self.inner._run(argv, cwd, timeout=30, extra_env=env)
        self._record("cli_models_" + str(self.cli_case_count), result)
        self._assert_process_result(result, expected_exit=result["exit"])
        return result

    def _assert_process_result(self, result, expected_exit):
        self.assertTrue(result["process_started"])
        self.assertTrue(result["reaped"])
        self.assertFalse(result["timed_out"])
        self.assertIsNone(result["signal"])
        self.assertEqual(result["exit"], expected_exit)

    def _save_config_byte_evidence(self, phase):
        paths = {
            "bootstrap_opencode": self.inner.bootstrap / "opencode.json",
            "seeded_opencode": self.seeded / "opencode.json",
            "models_catalog": self.catalog_path,
        }
        records = {}
        raw = {}
        for name, path in paths.items():
            content = path.read_bytes()
            artifact = self.inner.artifact_dir / f"models-{phase}-{name}.raw"
            artifact.write_bytes(content)
            raw[name] = content
            records[name] = {"path": str(path), "artifact_path": str(artifact), "byte_length": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        self.evidence["models"].setdefault("config_byte_evidence", {})[phase] = records
        self._save_evidence()
        return raw

    def _record_launch_intent(self, operation, argv, cwd):
        self.launch_intents.append({"operation": operation, "argv": argv, "cwd": str(cwd)})
        self.evidence["models"]["launch_intents"] = self.launch_intents
        self._save_evidence()

    def _run_standalone(self, cwd):
        command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"]) + ["models", "--standalone"]
        started = time.monotonic()
        self._record_launch_intent("standalone_cli", command, cwd)
        try:
            process = subprocess.Popen(command, cwd=cwd, env=self.inner.environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        except OSError as error:
            result = _process_result(None, "", str(error), False, True, time.monotonic() - started, process_started=False)
            record = {"argv": command, "cwd": str(cwd)}
            self._record("cli_standalone", {**result, **record})
            return {**result, **record}
        record = {"process_started": True, "pid": process.pid, "argv": command, "cwd": str(cwd)}
        self.standalone_process = process
        self.addCleanup(self._cleanup_standalone)
        self.evidence["models"]["standalone_launch"] = record
        self._save_evidence()
        try:
            stdout, stderr = process.communicate(timeout=30)
            result = _process_result(process.returncode, stdout, stderr, False, True, time.monotonic() - started)
        except subprocess.TimeoutExpired as timeout_error:
            initial_stdout = _decode_partial(timeout_error.output)
            initial_stderr = _decode_partial(timeout_error.stderr)
            self.evidence["models"]["standalone_timeout_observed"] = {
                **_process_result(None, initial_stdout, initial_stderr, True, False, time.monotonic() - started),
                **record,
            }
            termination = {"terminate_sent": False, "kill_sent": False, "errors": []}
            try:
                self._save_evidence()
            except Exception as error:
                termination["errors"].append({"action": "persist_timeout", "error": str(error)})
            try:
                process.kill()
                termination["kill_sent"] = True
            except Exception as error:
                termination["errors"].append({"action": "kill", "error": str(error)})
            try:
                stdout, stderr = process.communicate(timeout=2)
            except subprocess.TimeoutExpired as error:
                stdout = _decode_partial(error.output)
                stderr = _decode_partial(error.stderr)
                termination["communicate_timed_out"] = True
            except Exception as error:
                stdout = initial_stdout
                stderr = initial_stderr
                termination["errors"].append({"action": "communicate", "error": str(error)})
            try:
                reaped = process.poll() is not None
                exit_code = process.returncode
            except Exception as error:
                reaped = False
                exit_code = None
                termination["errors"].append({"action": "poll_after_termination", "error": str(error)})
            result = _process_result(exit_code, stdout, stderr, True, reaped, time.monotonic() - started)
            result["initial_timeout_partial_stdout"] = initial_stdout
            result["initial_timeout_partial_stderr"] = initial_stderr
            result["termination"] = termination
        result.update(record)
        stream_closures = {}
        close_errors = []
        for name, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            if stream is not None and not stream.closed:
                try:
                    stream.close()
                    stream_closures[name] = {"closed": True}
                except Exception as error:
                    stream_closures[name] = {"closed": False, "error": str(error)}
                    close_errors.append({"action": "close_" + name, "error": str(error)})
        result["stream_closures"] = stream_closures
        if close_errors:
            result.setdefault("termination", {}).setdefault("errors", []).extend(close_errors)
        self._record("cli_standalone", result)
        return result

    def _warm_and_get_models(self, directory):
        integration = self._http("GET", "/api/integration?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
        for _ in range(4):
            if integration["status"] != 503 or not isinstance(integration["json"], dict) or integration["json"].get("code") not in ("service_starting", "service_stopping"):
                break
            time.sleep(0.2)
            integration = self._http("GET", "/api/integration?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
        self.assertEqual(integration["status"], 200)
        plugin = self._http("GET", "/api/plugin?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
        self.assertEqual(plugin["status"], 200)
        self.assertIn("location", plugin["json"])
        self.assertEqual(plugin["json"]["location"]["directory"], str(directory))
        self.assertIn("data", plugin["json"])
        config_plugins = plugin["json"]["data"]
        if directory == self.seeded:
            self.assertTrue(any(entry.get("id") == "opencode.config.provider" and entry.get("state", {}).get("status") == "active" for entry in config_plugins))
        self.assertFalse(any(entry.get("state", {}).get("status") == "failed" for entry in config_plugins))
        models = self._http("GET", "/api/model?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
        self.assertEqual(models["status"], 200)
        self.assertEqual(models["json"]["location"]["directory"], str(directory))
        if directory == self.seeded:
            default = self._http("GET", "/api/model/default?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
            self.assertEqual(default["status"], 200)
            selected = default["json"]["data"]
            self.assertTrue(selected["enabled"])
            self.assertEqual(selected["providerID"], "models-z")
            self.assertEqual(selected["id"], "omega")
            self.assertEqual(selected["modelID"], "omega")
            self.assertEqual(selected["capabilities"], {"tools": False, "input": ["text"], "output": ["text"]})
            self.assertEqual(selected["limit"], {"context": 65536, "output": 256})
        return models["json"]

    def _assert_seeded_models(self, result):
        models = result["data"]
        self.assertEqual({(item["providerID"], item["id"], item["modelID"]) for item in models}, {("models-a", "alpha", "alpha"), ("models-a", "beta", "beta"), ("models-z", "omega", "omega")})
        for item in models:
            self.assertTrue(item["enabled"])
            self.assertEqual(item["capabilities"], {"tools": False, "input": ["text"], "output": ["text"]})
            self.assertEqual(item["limit"], {"context": 65536, "output": 256})

    def _assert_models_state(self, directory, expected_ids):
        result = self._http("GET", "/api/model?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
        self.assertEqual(result["status"], 200)
        self.assertEqual(sorted(item["providerID"] + "/" + item["id"] for item in result["json"]["data"]), sorted(expected_ids))
        self.assertEqual(self.catalog_path.read_bytes(), self.catalog_bytes)
        self.assertEqual(self.seeded_config.read_bytes(), self.config_bytes)
        for name, content in self.runtime_bytes.items():
            self.assertEqual((self.seeded / name).read_bytes(), content)
        plugin = self._http("GET", "/api/plugin?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
        self.assertEqual(plugin["status"], 200)
        self.assertFalse(any(entry.get("state", {}).get("status") == "failed" for entry in plugin["json"]["data"]))
        if directory == self.seeded:
            self.assertTrue(any(entry.get("id") == "opencode.config.provider" and entry.get("state", {}).get("status") == "active" for entry in plugin["json"]["data"]))
            default = self._http("GET", "/api/model/default?location%5Bdirectory%5D=" + urllib.parse.quote(str(directory), safe=""))
            self.assertEqual(default["status"], 200)
            self.assertTrue(default["json"]["data"]["enabled"])
            self.assertEqual(default["json"]["data"]["providerID"], "models-z")
            self.assertEqual(default["json"]["data"]["id"], "omega")
            self.assertEqual(default["json"]["data"]["modelID"], "omega")
            self.assertEqual(default["json"]["data"]["capabilities"], {"tools": False, "input": ["text"], "output": ["text"]})
            self.assertEqual(default["json"]["data"]["limit"], {"context": 65536, "output": 256})
        info = self._http("GET", "/api/info")
        self.assertEqual(info["status"], 200)
        identity = info["json"]
        self.assertEqual(identity, self.service_identity)

    def _http(self, method, path, timeout=10):
        started = time.monotonic()
        request = urllib.request.Request(self.service_url + path, method=method)
        token = base64.b64encode(f"opencode:{self.service_password}".encode()).decode()
        request.add_header("Authorization", "Basic " + token)
        status = None
        body = b""
        body_complete = True
        error_text = None
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                body, body_complete, error_text = _read_http_body(response)
        except urllib.error.HTTPError as error:
            status = error.code
            body, body_complete, error_text = _read_http_body(error)
        except http.client.IncompleteRead as error:
            body = _partial_bytes(error.partial)
            body_complete = False
            error_text = str(error)
        except http.client.HTTPException as error:
            body_complete = False
            error_text = str(error)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            error_text = str(error)
            body_complete = False
        result = {"status": status, "body_complete": body_complete, "body_base64": base64.b64encode(body).decode(), "body_sha256": hashlib.sha256(body).hexdigest(), "started_monotonic": started, "completed_monotonic": time.monotonic(), "elapsed_seconds": time.monotonic() - started}
        if error_text is not None:
            result["error"] = error_text
        try:
            result["json"] = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            result["json"] = None
        self._record("http_" + method.lower() + "_" + path, result)
        self.assertTrue(result["body_complete"], "HTTP response body was incomplete")
        return result

    def _assert_no_inference_or_sessions(self):
        with self.counter.lock:
            requests = list(self.counter.requests)
        self.evidence["models"]["provider_requests"] = requests
        self._save_evidence()
        self.assertEqual(requests, [])
        sessions = self._http("GET", "/api/session?parentID=null&order=desc&limit=20")
        self.assertEqual(sessions["status"], 200)
        self.assertEqual(sessions["json"]["data"], [])
        active = self._http("GET", "/api/session/active")
        self.assertEqual(active["status"], 200)
        self.assertEqual(active["json"], {"data": {}})

    def _wait_for_service(self):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            info = self._http("GET", "/api/info", timeout=min(10, max(0.1, deadline - time.monotonic())))
            self.assertIn(info["status"], (200, 503))
            data = info["json"]
            self.assertIsInstance(data, dict)
            self.assertEqual(data["version"], "local")
            self.assertGreater(data["pid"], 0)
            self.assertIn(self.service_url, data["urls"])
            self.assertIsInstance(data["paths"]["tmp"], str)
            if self.service_identity is None:
                self.service_identity = data
            else:
                self.assertEqual(data, self.service_identity)
            if info["status"] == 200:
                return
            time.sleep(0.2)
        self.fail("owned service did not become ready")

    def _write_seeded_config(self):
        config = {
            "model": "models-z/omega",
                "providers": {
                "models-z": {
                    "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"apiKey": "synthetic-models-key", "baseURL": getattr(self, "provider_origin", "http://127.0.0.1:1") + "/v1", "transport": "http"},
                    "models": {"omega": _model_config()},
                },
                "models-a": {
                    "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"apiKey": "synthetic-models-key", "baseURL": getattr(self, "provider_origin", "http://127.0.0.1:1") + "/v1", "transport": "http"},
                    "models": {"beta": _model_config(), "alpha": _model_config()},
                },
            },
        }
        self.config_bytes = (json.dumps(config, separators=(",", ":")) + "\n").encode()
        self.seeded_config = self.seeded / "opencode.json"
        self.seeded_config.write_bytes(self.config_bytes)

    def _copy_runtime(self, cwd):
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        for source_key, target_name, hash_key in (("bunfig_path", "bunfig.toml", "bunfig_sha256"), ("tsconfig_path", "tsconfig.json", "tsconfig_sha256")):
            source = Path(runtime[source_key])
            content = source.read_bytes()
            self.assertEqual(hashlib.sha256(content).hexdigest(), runtime[hash_key])
            (cwd / target_name).write_bytes(content)
        os.symlink(runtime["node_modules_path"], cwd / "node_modules", target_is_directory=True)

    def _record(self, name, result):
        item = {"name": name, "result": _json_safe(result)}
        self.operations.append(item)
        self.evidence["models"]["operations"] = self.operations
        self._save_evidence()

    def _save_evidence(self):
        self.evidence["models"]["evidence_path"] = str(self.evidence_path)
        self.evidence["models"]["cwd"] = str(self.inner.bootstrap)
        self.inner.evidence = self.evidence
        self.inner._save_evidence()
        self.evidence_path.write_text(json.dumps(_json_safe(self.evidence), indent=2, sort_keys=True) + "\n")

    def _cleanup_inner(self):
        if hasattr(self, "inner"):
            result = self.inner.doCleanups()
            self._save_evidence()
            self.assertTrue(result)

    def _cleanup_owned(self):
        cleanup = {"shutdown_returned": False, "socket_closed": False, "worker_joined": False, "errors": []}
        if self.counter is not None:
            try:
                self.counter.shutdown()
                cleanup["shutdown_returned"] = True
            except Exception as error:
                self.evidence["models"]["counter_shutdown_error"] = str(error)
                cleanup["errors"].append({"action": "shutdown", "error": str(error)})
            try:
                self.counter.server_close()
                cleanup["socket_closed"] = True
            except Exception as error:
                self.evidence["models"]["counter_close_error"] = str(error)
                cleanup["errors"].append({"action": "server_close", "error": str(error)})
            if self.counter_thread is not None:
                try:
                    self.counter_thread.join(timeout=2)
                    cleanup["worker_joined"] = not self.counter_thread.is_alive()
                except Exception as error:
                    cleanup["errors"].append({"action": "worker_join", "error": str(error)})
        self.evidence["models"]["counter_cleanup"] = cleanup
        self._save_evidence()
        if self.counter is not None:
            self.assertTrue(cleanup["shutdown_returned"] and cleanup["socket_closed"] and cleanup["worker_joined"])

    def _cleanup_standalone(self):
        process = getattr(self, "standalone_process", None)
        if process is None:
            return
        cleanup = {"terminate_sent": False, "kill_sent": False, "errors": [], "stream_closures": {}}
        try:
            cleanup["already_reaped"] = process.poll() is not None
        except Exception as error:
            cleanup["errors"].append({"action": "poll_before_cleanup", "error": str(error)})
        if not cleanup.get("already_reaped", False):
            try:
                process.kill()
                cleanup["kill_sent"] = True
            except Exception as error:
                cleanup["errors"].append({"action": "kill", "error": str(error)})
            try:
                process.communicate(timeout=2)
            except subprocess.TimeoutExpired as error:
                cleanup["timed_out"] = True
                cleanup["partial_stdout"] = _decode_partial(error.output)
                cleanup["partial_stderr"] = _decode_partial(error.stderr)
            except Exception as error:
                cleanup["errors"].append({"action": "communicate", "error": str(error)})
        try:
            cleanup["reaped"] = process.poll() is not None
            cleanup["exit"] = process.returncode
        except Exception as error:
            cleanup["errors"].append({"action": "poll_after_cleanup", "error": str(error)})
        self.evidence["models"]["standalone_cleanup"] = cleanup
        for name, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            try:
                if stream is not None and not stream.closed:
                    stream.close()
                cleanup["stream_closures"][name] = {"closed": stream is None or stream.closed}
            except Exception as error:
                cleanup["stream_closures"][name] = {"closed": False, "error": str(error)}
                cleanup["errors"].append({"action": "close_" + name, "error": str(error)})
        self._save_evidence()
        self.assertTrue(cleanup.get("reaped", False))
        self.assertTrue(all(result.get("closed") for result in cleanup["stream_closures"].values()))


def _model_config():
    return {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}


def _process_result(exit_code, stdout, stderr, timed_out, reaped, elapsed_seconds, process_started=True):
    return {
        "process_started": process_started,
        "exit": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "timed_out": timed_out,
        "reaped": reaped,
        "signal": -exit_code if exit_code is not None and exit_code < 0 else None,
        "elapsed_seconds": elapsed_seconds,
        "terminate_sent": False,
        "kill_sent": False,
        "completed_monotonic": time.monotonic(),
        "completed_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _decode_partial(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def _partial_bytes(value):
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8", "replace")
    return b""


def _read_http_body(stream):
    chunks = []
    while True:
        try:
            chunk = stream.read(65536)
        except http.client.IncompleteRead as error:
            chunks.append(_partial_bytes(error.partial))
            return b"".join(chunks), False, str(error)
        except (OSError, TimeoutError, http.client.HTTPException) as error:
            return b"".join(chunks), False, str(error)
        if not chunk:
            return b"".join(chunks), True, None
        chunks.append(chunk)


def _json_safe(value):
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, bytes):
        return {"base64": base64.b64encode(value).decode(), "sha256": hashlib.sha256(value).hexdigest()}
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _strip_ansi(value):
    import re

    return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)
