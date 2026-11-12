"""M0.23.c finite public service-fault capture and acceptance tests."""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import socket
import stat
import subprocess
import threading
import time
import urllib.error
import urllib.request
import unittest
from pathlib import Path
from typing import Any

import test_mcp_list


class ServiceFaultsCapture:
    """Owns three isolated scenarios and saves public observations as they occur."""

    def __init__(self):
        self.inner: Any = None
        self.cleanup_owner: unittest.TestCase | None = None
        self.evidence: dict[str, Any] = {
            "service_faults": {
                "suite": "M0.23.c",
                "requirements": ["SERVICEC01", "SERVICEC02", "SERVICEC03", "SERVICEC04"],
                "scenarios": [],
            }
        }
        self.task: dict[str, Any] = self.evidence["service_faults"]
        self.evidence_path: Path | None = None
        self.root: Path | None = None
        self.environment: dict[str, str] = {}
        self.runtime: dict[str, Any] = {}
        self.public_oracles: dict[str, Any] = {}
        self.helper_cleanup_result: Any = None
        self.helper_cleanup_error: dict[str, str] | None = None
        self.reserved_sockets: list[socket.socket] = []
        self.save_lock = threading.Lock()
        self.closed = False

    def start(self):
        self.evidence_path = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"]) / "service-faults-public-evidence.json"
        self.task["artifact_dir"] = str(self.evidence_path.parent)
        self.save()
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.cleanup_owner = unittest.TestCase()
        self.cleanup_owner.addCleanup(self._cleanup_helper)
        try:
            self.inner.setUp()
            self._adopt_helper_evidence(self.inner.evidence)
            self.root = self.inner.root
            self.task.update({"suite": "M0.23.c", "requirements": ["SERVICEC01", "SERVICEC02", "SERVICEC03", "SERVICEC04"], "scenarios": [], "artifact_dir": str(self.inner.artifact_dir)})
            oracle_path = Path(__file__).parents[4] / "specs" / "rust-m0r1-service-faults-public-oracles.json"
            self.public_oracles = json.loads(oracle_path.read_text())
            self.inner.profile_roots = {"empty": self.inner.root / "project"}
            self.inner.bootstrap = self.inner.profile_roots["empty"]
            self.inner._configure_environment()
            self.inner._install_runtime()
            self.environment = dict(self.inner.environment)
            self.runtime = dict(self.inner.runtime)
            self.task["runtime"] = self.runtime
        except BaseException as error:
            helper_evidence = getattr(self.inner, "evidence", None)
            if isinstance(helper_evidence, dict):
                self._adopt_helper_evidence(helper_evidence)
            self.task["setup_failure"] = {"type": type(error).__name__, "message": str(error)}
        self.save()
        return self

    def _adopt_helper_evidence(self, helper_evidence):
        fallback_task = self.task
        self.evidence = helper_evidence
        self.task = self.evidence.setdefault("service_faults", {})
        for name, value in fallback_task.items():
            self.task.setdefault(name, value)

    def run_capture(self):
        if "setup_failure" in self.task:
            self.save()
            return self.task
        for case_id, operation in (("C01", self.capture_c01), ("C02", self.capture_c02), ("C03", self.capture_c03)):
            item = {"id": case_id, "operations": [], "cleanup": []}
            self.task["scenarios"].append(item)
            try:
                operation(item)
            except BaseException as error:
                item["capture_error"] = {"type": type(error).__name__}
                self.save()
            finally:
                for reserved in self.reserved_sockets:
                    try:
                        reserved.close()
                    except BaseException as error:
                        item.setdefault("cleanup", []).append({"port_reservation_close": {"error_type": type(error).__name__}})
                self.reserved_sockets.clear()
                self.save()
        self.save()
        return self.task

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.inner is not None:
                try:
                    self.cleanup_owner.doCleanups() if self.cleanup_owner is not None else False
                    self.task["helper_cleanup"] = {"returned_true": self.helper_cleanup_result is True, "error": self.helper_cleanup_error}
                except BaseException as error:
                    self.task["helper_cleanup"] = {"returned_true": False, "error_type": type(error).__name__}
        finally:
            if "c1_artifact_initial" in self.task:
                try:
                    final = self._manifest(final=True)
                    initial = self.task["c1_artifact_initial"]
                    self.task["c1_artifact_stable"] = all(final[key] == initial[key] for key in ("manifest_sha256", "actual_sha256", "actual_size", "actual_mode", "regular_file", "executable"))
                except BaseException as error:
                    self.task["c1_artifact_final_failure"] = {"type": type(error).__name__, "message": str(error)}
            self.task["capture_closed"] = True
            self.save()

    def _cleanup_helper(self):
        try:
            self.helper_cleanup_result = self.inner.doCleanups()
        except BaseException as error:
            self.helper_cleanup_error = {"type": type(error).__name__, "message": str(error)}
            raise

    def save(self):
        if self.evidence_path is None:
            return
        with self.save_lock:
            self.evidence_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.evidence_path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self.evidence, indent=2, sort_keys=True, default=str) + "\n")
            temporary.replace(self.evidence_path)

    def _operation(self, item, name, call):
        record = {"name": name, "started_monotonic": time.monotonic()}
        item["operations"].append(record)
        self.save()
        try:
            result = call()
            record["result"] = result
            return result
        except BaseException as error:
            record["error"] = {"type": type(error).__name__}
            raise
        finally:
            record["completed_monotonic"] = time.monotonic()
            self.save()

    def _attempt_cleanup(self, item, name, call):
        try:
            result = call()
            item["cleanup"].append({name: {"completed": True, "result": result}})
        except BaseException as error:
            item["cleanup"].append({name: {"completed": False, "error": {"type": type(error).__name__}}})
        self.save()

    def _case_environment(self, case_dir: Path):
        env = dict(self.environment)
        for name, path in {
            "OPENCODE_CONFIG_DIR": case_dir / "config",
            "XDG_STATE_HOME": case_dir / "state",
            "XDG_DATA_HOME": case_dir / "data",
            "XDG_CACHE_HOME": case_dir / "cache",
            "XDG_CONFIG_HOME": case_dir / "xdg-config",
            "OPENCODE_TEST_HOME": case_dir / "home",
            "TMPDIR": case_dir / "tmp",
            "TMP": case_dir / "tmp",
            "TEMP": case_dir / "tmp",
        }.items():
            Path(path).mkdir(parents=True, exist_ok=True)
            env[name] = str(path)
        env["M023_LEGACY_PASSWORD"] = "service-faults-test-password"
        return env

    def _reserve_port(self):
        reserved = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        reserved.bind(("127.0.0.1", 0))
        self.reserved_sockets.append(reserved)
        port = reserved.getsockname()[1]
        return reserved, port

    def _run(self, item, name, argv, cwd, timeout, env=None):
        def invoke():
            result = self.inner._run(argv, cwd=cwd, timeout=timeout, extra_env=env)
            result = {"argv": argv, "cwd": str(cwd), "timeout_seconds": timeout, **result}
            environment = env or self.environment
            visible = ("HOME", "PATH", "LANG", "LC_ALL", "TZ", "OPENCODE_CONFIG_DIR", "OPENCODE_TEST_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "TMPDIR", "TMP", "TEMP", "OPENCODE_DISABLE_AUTOUPDATE", "OPENCODE_DISABLE_MODELS_FETCH", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "M023_LEGACY_PASSWORD")
            result["sanitized_environment"] = {name: ("<synthetic-redacted>" if name == "M023_LEGACY_PASSWORD" else environment[name]) for name in visible if name in environment}
            raw_stdout = result.get("stdout", "").encode("utf-8")
            raw_stderr = result.pop("stderr", "").encode("utf-8")
            private_dir = self.evidence_path.parent / ".service-faults-private"
            private_dir.mkdir(parents=True, exist_ok=True)
            private_dir.chmod(0o700)
            fault_output = name in ("write_failure_pending_oracle", "source_start_clean_cwd_pending_oracle")
            if fault_output:
                stdout_path = private_dir / f"{item['id']}-{name}-stdout.bin"
                stdout_path.write_bytes(raw_stdout)
                stdout_path.chmod(0o600)
                result["stdout"] = ""
                result["stdout_private_path"] = str(stdout_path)
                result["stdout_raw_sha256"] = hashlib.sha256(raw_stdout).hexdigest()
                result["stdout_raw_bytes"] = len(raw_stdout)
            private_path = private_dir / f"{item['id']}-{name}-stderr.bin"
            private_path.write_bytes(raw_stderr)
            private_path.chmod(0o600)
            normalized = raw_stderr
            if name == "write_failure_pending_oracle":
                normalized = normalized.replace((item["config_seed"]["path"] + ".tmp").encode(), b"{CONFIG_TMP}")
            if name == "source_start_clean_cwd_pending_oracle":
                normalized = normalized.replace(self.public_oracles["baseline_root"].encode(), b"{BASELINE_ROOT}")
            result["stderr"] = ""
            result["stderr_raw_sha256"] = hashlib.sha256(raw_stderr).hexdigest()
            result["stderr_raw_bytes"] = len(raw_stderr)
            result["stderr_private_path"] = str(private_path)
            result["stderr_sha256_after_substitution"] = hashlib.sha256(normalized).hexdigest()
            result["stderr_utf8_bytes_after_substitution"] = len(normalized)
            return result
        return self._operation(item, name, invoke)

    def _http(self, item, name, url, password, timeout=10, method="GET"):
        record = {"name": name, "started_monotonic": time.monotonic(), "url": url, "method": method, "timeout": timeout}
        item["operations"].append(record)
        self.save()
        token = base64.b64encode(f"opencode:{password}".encode()).decode()
        headers = {"Authorization": f"Basic {token}", "Connection": "close"}
        data = None
        if method == "POST":
            headers["Content-Length"] = "0"
            data = b""
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        began = time.monotonic()
        response = None
        chunks = []
        try:
            try:
                response = urllib.request.urlopen(req, timeout=timeout)
            except urllib.error.HTTPError as error:
                response = error
            record["status"] = response.status if hasattr(response, "status") else response.code
            record["headers_received_monotonic"] = time.monotonic()
            self.save()
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                chunks.append(chunk)
            record["read_completed"] = True
        except http.client.IncompleteRead as error:
            if error.partial:
                chunks.append(error.partial)
            record["read_completed"] = False
            record["read_error"] = {"type": type(error).__name__, "message": str(error), "partial_bytes_available": len(error.partial or b"")}
        except BaseException as error:
            record["read_completed"] = False
            record["read_error"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            if response is not None:
                try:
                    response.close()
                except BaseException as error:
                    record["response_close_error"] = {"type": type(error).__name__, "message": str(error)}
            body = b"".join(chunks)
            record["body"] = body.decode(errors="replace")
            record["partial_bytes"] = len(body)
            record["body_raw_base64"] = base64.b64encode(body).decode()
            record["body_raw_sha256"] = hashlib.sha256(body).hexdigest()
            record["elapsed_seconds"] = time.monotonic() - began
            record["completed_monotonic"] = time.monotonic()
            self.save()
        result = {key: value for key, value in record.items() if key not in ("name", "started_monotonic")}
        record["result"] = result
        self.save()
        return result

    def _command_prefix(self):
        return json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])

    def _latest(self):
        return str(self.task["c1_artifact"]["artifact"]["path"])

    def _service(self, item, name, argv, env, timeout=30, cwd=None):
        return self._run(item, name, [self._latest(), "service", *argv], cwd or self.inner.bootstrap, timeout, env)

    def _source_service(self, item, name, argv, env, timeout=30, cwd=None):
        return self._run(item, name, [*self._command_prefix(), "service", *argv], cwd or self.inner.bootstrap, timeout, env)

    def _seed(self, case_dir, filename, port):
        config = Path(case_dir) / "config"
        state = Path(case_dir) / "state" / "opencode"
        config.mkdir(parents=True, exist_ok=True)
        state.mkdir(parents=True, exist_ok=True)
        value = {"hostname": "127.0.0.1", "port": port, "password": "service-faults-test-password"}
        data = (json.dumps(value, indent=2) + "\n").encode()
        config_file = config / filename
        config_file.write_bytes(data)
        config_file.chmod(0o600)
        return config_file, state / filename, data

    def _registration(self, item, name, path):
        def read_registration():
            value = json.loads(path.read_text())
            return {"exists": True, "path": str(path), "id": value["id"], "version": value["version"], "url": value["url"], "pid": value["pid"], "password_matches_seed": value["password"] == "service-faults-test-password", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        return self._operation(item, name, read_registration)

    def _registration_state(self, item, name, path):
        def read_state():
            if not path.exists():
                return {"exists": False, "id": None, "version": None, "url": None, "pid": None, "password_matches_seed": None, "sha256": None}
            raw = path.read_bytes()
            value = json.loads(raw)
            return {"exists": True, "id": value["id"], "version": value["version"], "url": value["url"], "pid": value["pid"], "password_matches_seed": value["password"] == "service-faults-test-password", "sha256": hashlib.sha256(raw).hexdigest(), "private_snapshot": self._private_snapshot(item["id"], "registration-after-denial", raw)}
        return self._operation(item, name, read_state)

    def _namespace_presence(self, item, case_dir, selected):
        config_dir = case_dir / "config"
        registration_dir = case_dir / "state" / "opencode"
        names = ("service.json", "service-local.json", "service-prod.json", "service-feature-a.json")
        return self._operation(item, "service_namespace_presence", lambda: {"selected": selected, "config": {name: (config_dir / name).exists() for name in names}, "registration": {name: (registration_dir / name).exists() for name in names}})

    def _record_seed(self, item, config_file, registration, original):
        seed = json.loads(original)
        item["config_seed"] = {"path": str(config_file), "mode": config_file.stat().st_mode & 0o777, "hostname": seed["hostname"], "port": seed["port"], "expected_url": f"http://{seed['hostname']}:{seed['port']}", **self._private_snapshot(item["id"], "config-seed", original)}
        item["registration_path"] = str(registration)
        self.save()

    def _private_snapshot(self, case_id, name, data):
        private_dir = self.evidence_path.parent / ".service-faults-private"
        private_dir.mkdir(parents=True, exist_ok=True)
        private_dir.chmod(0o700)
        path = private_dir / f"{case_id}-{name}.bin"
        path.write_bytes(data)
        path.chmod(0o600)
        return {"private_path": str(path), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}

    def _legacy_peer(self, item, case_dir, port, env):
        prefix = json.loads(os.environ["ROOT_SERVICE_FAULTS_LEGACY_COMMAND_JSON"])
        ready = case_dir / "peer-ready.json"
        transcript = case_dir / "peer-transcript.jsonl"
        stdout = case_dir / "peer.stdout"
        stderr = case_dir / "peer.stderr"
        argv = [*prefix, "--host", "127.0.0.1", "--port", str(port), "--ready-file", str(ready), "--transcript", str(transcript), "--password-env", "M023_LEGACY_PASSWORD"]
        out = stdout.open("wb")
        err = stderr.open("wb")
        peer_env = dict(env)
        peer_env["M023_LEGACY_PASSWORD"] = "service-faults-test-password"
        try:
            process = subprocess.Popen(argv, cwd=self.inner.bootstrap, env=peer_env, stdout=out, stderr=err, start_new_session=True)
        except BaseException:
            out.close()
            err.close()
            raise
        item["peer"] = {"argv": argv, "pid": process.pid, "process_started": True, "started_monotonic": time.monotonic(), "ready_path": str(ready), "transcript_path": str(transcript), "stdout_path": str(stdout), "stderr_path": str(stderr)}
        item["peer_cleanup_registered"] = True
        self.live_peer = process
        self.live_peer_item = item
        self.live_peer_handles = {"stdout": out, "stderr": err}
        self.save()
        ready_started = time.monotonic()
        deadline = ready_started + 10
        while time.monotonic() < deadline and not ready.exists() and process.poll() is None:
            time.sleep(0.05)
        item["peer"]["readiness_wait_seconds"] = time.monotonic() - ready_started
        if ready.exists():
            item["peer"]["ready"] = json.loads(ready.read_text())
        return process

    def _peer_reap(self, item, peer, force=False):
        try:
            did_terminate = False
            did_kill = False
            if force and peer.poll() is None:
                if hasattr(self, "live_peer_forced_termination"):
                    self.live_peer_forced_termination.set()
                peer.terminate()
                did_terminate = True
            try:
                code = peer.wait(timeout=10 if force else 0)
                record = {"exit": code, "reaped": True, "signal": -code if code < 0 else None, "forced_by_test": did_terminate, "test_kill_fallback": False}
            except subprocess.TimeoutExpired:
                if not force:
                    record = {"exit": None, "reaped": False, "signal": None, "forced_by_test": False, "test_kill_fallback": False}
                else:
                    self.live_peer_test_kill_fallback = True
                    peer.kill()
                    did_kill = True
                    code = peer.wait(timeout=10)
                    record = {"exit": code, "reaped": True, "signal": -code if code < 0 else None, "forced_by_test": did_terminate or did_kill, "test_kill_fallback": did_kill}
        except BaseException as error:
            record = {"reaped": False, "error_type": type(error).__name__, "forced_by_test": force}
        return record

    def _preserve_peer_output(self, item):
        peer = item.get("peer", {})
        output = {}
        private_dir = self.evidence_path.parent / ".service-faults-private"
        private_dir.mkdir(parents=True, exist_ok=True)
        private_dir.chmod(0o700)
        for stream in ("stdout", "stderr"):
            handle = getattr(self, "live_peer_handles", {}).get(stream)
            if handle is not None:
                try:
                    handle.close()
                except BaseException as error:
                    item.setdefault("cleanup", []).append({f"close_peer_{stream}": {"error_type": type(error).__name__}})
            source = Path(peer[f"{stream}_path"]) if f"{stream}_path" in peer else None
            data = source.read_bytes() if source is not None and source.exists() else b""
            target = private_dir / f"C01-peer-{stream}.bin"
            target.write_bytes(data)
            target.chmod(0o600)
            output[stream] = {"private_path": str(target), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        item["peer_output"] = output
        self.save()

    def _transcript(self, item, peer_info):
        path = Path(peer_info["transcript_path"])
        if path.exists():
            rows = [json.loads(line) for line in path.read_text().splitlines() if line]
            self.task["scenarios"][-1]["peer_transcript"] = rows
            self.save()
            return rows
        return []

    def _capture_preflight(self, item):
        source = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        source_result = self._run(item, "source_status_preflight", source, self.inner.bootstrap, 30, self.environment)
        source_version = self._run(item, "source_version_preflight", [*self._command_prefix(), "--version"], self.inner.bootstrap, 30, self.environment)
        compiled_version = self._run(item, "compiled_version_preflight", [self._latest(), "--version"], self.inner.bootstrap, 30, self.environment)
        return source_result, source_version, compiled_version

    def _manifest(self, final=False):
        path = Path(os.environ["ROOT_SERVICE_CHANNEL_ARTIFACTS_JSON_PATH"])
        manifest = json.loads(path.read_text())
        raw = path.read_bytes()
        expected = os.environ["ROOT_SERVICE_CHANNEL_ARTIFACTS_SHA256"]
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            raise AssertionError("service-channel manifest hash mismatch")
        artifact = next(a for a in manifest["artifacts"] if a["profile"] == "c1" and a["channel"] == "latest")
        binary = Path(artifact["path"])
        file_stat = binary.stat()
        actual_hash = hashlib.sha256(binary.read_bytes()).hexdigest()
        result = {"manifest_sha256": actual, "artifact": artifact, "actual_sha256": actual_hash, "actual_size": file_stat.st_size, "actual_mode": file_stat.st_mode & 0o777, "regular_file": stat.S_ISREG(file_stat.st_mode), "executable": os.access(binary, os.X_OK)}
        self.task.setdefault("c1_artifact_initial", result)
        self.task["c1_artifact"] = result
        if final:
            self.task["c1_artifact_final"] = result
        self.save()
        if not result["regular_file"] or not result["executable"] or actual_hash != artifact["sha256"] or file_stat.st_size != artifact["size"] or result["actual_mode"] != artifact["mode"]:
            raise AssertionError("c1 latest artifact does not match its public manifest")
        return result

    def capture_c01(self, item):
        artifact = self._manifest()
        self._capture_preflight(item)
        case_dir = self.root / "service-faults" / "C01"
        env = self._case_environment(case_dir)
        port_reservation, port = self._reserve_port()
        config_file, registration, original = self._seed(case_dir, "service.json", port)
        self._record_seed(item, config_file, registration, original)
        self.current_config_file = config_file
        config_file.write_bytes((json.dumps({"hostname": "127.0.0.1", "port": port, "password": "service-faults-test-password"}, indent=2) + "\n").encode())
        self._namespace_presence(item, case_dir, "service.json")
        peer = None
        try:
            port_reservation.close()
            peer = self._legacy_peer(item, case_dir, port, env)
            self._operation(item, "peer_ready", lambda: {"actual_pid": peer.pid, "ready": json.loads((case_dir / "peer-ready.json").read_text())})
            peer_base = f"http://127.0.0.1:{port}"
            legacy_routes = (("GET", "/api/info"), ("POST", "/api/experimental/persistent-pty/handoff"), ("POST", "/api/experimental/persistent-pty/shutdown"))
            for method, route in legacy_routes:
                self._http(item, f"preflight_{method}_{route}_correct", f"{peer_base}{route}", "service-faults-test-password", method=method)
                self._http(item, f"preflight_{method}_{route}_wrong", f"{peer_base}{route}", "wrong", method=method)
            registration.parent.mkdir(parents=True, exist_ok=True)
            registration.write_text(json.dumps({"id": "legacy-owned", "version": "9.8.9", "url": f"http://127.0.0.1:{port}", "pid": peer.pid, "password": "service-faults-test-password"}, indent=2) + "\n")
            registration_before = registration.read_bytes()
            item["legacy_registration_seed"] = self._private_snapshot("C01", "legacy-registration-seed", registration_before)
            self._registration(item, "legacy_registration", registration)
            self._operation(item, "peer_alive_before_initial_status", lambda: {"alive": peer.poll() is None, "actual_pid": peer.pid})
            reaped: dict[str, Any] = {}
            self.live_peer_forced_termination = threading.Event()
            self.live_peer_test_kill_fallback = False
            termination_path = case_dir / "peer-termination.json"
            item["peer"]["termination_path"] = str(termination_path)
            waiter = threading.Thread(target=self._wait_peer, args=(peer, reaped, termination_path), daemon=True)
            waiter.start()
            self.live_peer_waiter = waiter
            self.live_peer_reaped = reaped
            item["peer_waiter_started"] = True
            self.save()
            self._service(item, "initial_status", ["status"], env)
            self._service(item, "start_replace_peer", ["start"], env, 150)
            self._operation(item, "peer_waiter_reaped", lambda: self._join_peer_waiter(waiter, reaped))
            self._operation(item, "peer_observed_termination", lambda: json.loads(termination_path.read_text()))
            item["peer_observed_termination"] = json.loads(termination_path.read_text())
            self.save()
            self._operation(item, "peer_reap_after_start", lambda: self._peer_reap(item, peer, force=False))
            self._registration(item, "registration_path", registration)
            self._http(item, "live_health", f"http://127.0.0.1:{port}/api/info", "service-faults-test-password")
            self._operation(item, "peer_transcript_after_start", lambda: self._transcript(item, item["peer"]))
            self._service(item, "status_live", ["status"], env)
            self._service(item, "stop", ["stop"], env, 90)
            self._service(item, "final_status", ["status"], env)
            self._operation(item, "config_preserved", lambda: {"same_bytes": config_file.read_bytes() == original, "sha256": hashlib.sha256(config_file.read_bytes()).hexdigest(), "mode": config_file.stat().st_mode & 0o777})
        finally:
            port_reservation.close()
            peer = peer or getattr(self, "live_peer", None)
            if peer is not None:
                self._attempt_cleanup(item, "cleanup_stop", lambda: self._service(item, "cleanup_stop", ["stop"], env, 90))
                self._attempt_cleanup(item, "peer_reap", lambda: self._peer_reap(item, peer, force=peer.poll() is None))
                if hasattr(self, "live_peer_waiter"):
                    self._attempt_cleanup(item, "peer_waiter_join", lambda: self._join_peer_waiter(self.live_peer_waiter, self.live_peer_reaped))
                    self._attempt_cleanup(item, "peer_observed_termination", lambda: self._record_peer_termination(item))
                self._attempt_cleanup(item, "preserve_peer_output", lambda: self._preserve_peer_output(item))
            self._attempt_cleanup(item, "listener_refused", lambda: self._listener_refused(item, port))

    def _listener_refused(self, item, port):
        began = time.monotonic()
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=10):
                refused = False
                failure = None
        except ConnectionRefusedError:
            refused = True
            failure = None
        except OSError as error:
            refused = False
            failure = {"type": type(error).__name__, "message": str(error)}
        return self._operation(item, "listener_refused", lambda: {"refused": refused, "error": failure, "elapsed_seconds": time.monotonic() - began})

    def _wait_peer(self, peer, reaped, path):
        try:
            code = peer.wait()
            reaped.update({"exit": code, "reaped": True, "signal": -code if code < 0 else None, "forced_by_test": self.live_peer_forced_termination.is_set(), "test_kill_fallback": self.live_peer_test_kill_fallback, "completed_monotonic": time.monotonic()})
        except BaseException as error:
            reaped.update({"reaped": False, "error_type": type(error).__name__, "forced_by_test": self.live_peer_forced_termination.is_set(), "test_kill_fallback": self.live_peer_test_kill_fallback, "completed_monotonic": time.monotonic()})
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(reaped, sort_keys=True) + "\n")
        temporary.chmod(0o600)
        temporary.replace(path)

    def _record_peer_termination(self, item):
        path = Path(item["peer"]["termination_path"])
        result = json.loads(path.read_text())
        item["peer_observed_termination"] = result
        self.save()
        return result

    def _join_peer_waiter(self, waiter, reaped):
        waiter.join(timeout=10)
        return {"waiter_ended": not waiter.is_alive(), **reaped}

    def capture_c02(self, item):
        self._manifest()
        self._capture_preflight(item)
        case_dir = self.root / "service-faults" / "C02"
        env = self._case_environment(case_dir)
        port_reservation, port = self._reserve_port()
        config_file, registration, original = self._seed(case_dir, "service.json", port)
        self._record_seed(item, config_file, registration, original)
        self.current_config_file = config_file
        self._namespace_presence(item, case_dir, "service.json")
        mode = config_file.parent.stat().st_mode & 0o777
        item["effective_uid"] = os.geteuid()
        if item["effective_uid"] == 0:
            port_reservation.close()
            raise AssertionError("C02 requires a nonroot runtime UID")
        sentinel = case_dir / "data" / "service-faults-sentinel"
        sentinel.write_bytes(b"service-faults-sentinel\n")
        sentinel_bytes = sentinel.read_bytes()
        first_phase_completed = False
        try:
            port_reservation.close()
            self._service(item, "start_initial", ["start"], env, 150)
            self._registration(item, "registration_path_initial", registration)
            self._http(item, "health_initial", f"http://127.0.0.1:{port}/api/info", "service-faults-test-password")
            registration_before_failure = registration.read_bytes()
            item["registration_before_failure"] = self._private_snapshot("C02", "registration-before-failure", registration_before_failure)
            config_file.parent.chmod(0o555)
            self._operation(item, "config_parent_denied", lambda: {"mode_before": mode, "mode_denied": config_file.parent.stat().st_mode & 0o777})
            self._service(item, "write_failure_pending_oracle", ["set", "hostname", "127.0.0.2"], env)
            self._operation(item, "temporary_config_after_failure", lambda: {"exists": Path(str(config_file) + ".tmp").exists()})
            self._listener_refused(item, port)
            self._service(item, "status_after_write_failure", ["status"], env)
            self._registration_state(item, "registration_after_failure", registration)
            self._operation(item, "config_after_failure", lambda: {"same_bytes": config_file.read_bytes() == original, "sha256": hashlib.sha256(config_file.read_bytes()).hexdigest()})
            first_phase_completed = True
        finally:
            self._attempt_cleanup(item, "restore_config_mode", lambda: config_file.parent.chmod(mode))
            self._attempt_cleanup(item, "capture_restored_mode", lambda: config_file.parent.stat().st_mode & 0o777)
            self._attempt_cleanup(item, "cleanup_stop", lambda: self._service(item, "cleanup_stop", ["stop"], env, 90))
            if not first_phase_completed:
                self._attempt_cleanup(item, "early_failure_listener_closure", lambda: self._listener_refused(item, port))
        try:
            self._service(item, "recovery_set", ["set", "hostname", "127.0.0.1"], env)
            self._service(item, "recovery_start", ["start"], env, 150)
            self._registration(item, "registration_path_recovered", registration)
            item["registration_after_recovery"] = self._private_snapshot("C02", "registration-after-recovery", registration.read_bytes())
            self._http(item, "health_recovered", f"http://127.0.0.1:{port}/api/info", "service-faults-test-password")
            self._service(item, "recovery_live_status", ["status"], env)
            self._service(item, "recovery_stop", ["stop"], env, 90)
            self._service(item, "recovery_final_status", ["status"], env)
            self._operation(item, "config_final", lambda: {"sha256": hashlib.sha256(config_file.read_bytes()).hexdigest(), "mode": config_file.stat().st_mode & 0o777, "bytes": len(config_file.read_bytes())})
            self._operation(item, "sentinel_preserved", lambda: {"same_bytes": sentinel.read_bytes() == sentinel_bytes})
        finally:
            self._attempt_cleanup(item, "cleanup_stop", lambda: self._service(item, "cleanup_stop", ["stop"], env, 90))
            self._attempt_cleanup(item, "listener_refused", lambda: self._listener_refused(item, port))

    def capture_c03(self, item):
        self._manifest()
        self._capture_preflight(item)
        case_dir = self.root / "service-faults" / "C03"
        env = self._case_environment(case_dir)
        port_reservation, port = self._reserve_port()
        config_file, registration, original = self._seed(case_dir, "service-local.json", port)
        self._record_seed(item, config_file, registration, original)
        self.current_config_file = config_file
        self._namespace_presence(item, case_dir, "service-local.json")
        child_cwd = case_dir / "clean-child-cwd"
        child_cwd.mkdir(parents=True, exist_ok=True)
        self._operation(item, "clean_child_cwd", lambda: {"entries": sorted(path.name for path in child_cwd.iterdir())})
        peer = None
        try:
            port_reservation.close()
            self._source_service(item, "source_start_clean_cwd_pending_oracle", ["start"], env, 150, child_cwd)
            self._operation(item, "registration_after_source_failure", lambda: {"exists": registration.exists()})
            self._operation(item, "source_config_after_failure", lambda: {"same_bytes": config_file.read_bytes() == original, "sha256": hashlib.sha256(config_file.read_bytes()).hexdigest(), "mode": config_file.stat().st_mode & 0o777})
            self._source_service(item, "bootstrap_status_after_failure", ["status"], env)
            self._listener_refused(item, port)
        finally:
            if not any(operation["name"] == "bootstrap_status_after_failure" for operation in item["operations"]):
                self._attempt_cleanup(item, "bootstrap_status_after_failure", lambda: self._source_service(item, "bootstrap_status_after_failure", ["status"], env))
            self._attempt_cleanup(item, "bootstrap_stop", lambda: self._source_service(item, "bootstrap_stop", ["stop"], env, 90))
            self._attempt_cleanup(item, "bootstrap_final_status", lambda: self._source_service(item, "bootstrap_final_status", ["status"], env))
            if not any(operation["name"] == "source_config_after_failure" for operation in item["operations"]):
                self._attempt_cleanup(item, "source_config_after_failure", lambda: {"same_bytes": config_file.read_bytes() == original, "sha256": hashlib.sha256(config_file.read_bytes()).hexdigest()})
            if not any(operation["name"] == "listener_refused" for operation in item["operations"]):
                self._attempt_cleanup(item, "listener_refused", lambda: self._listener_refused(item, port))


class TestServiceFaults(unittest.TestCase):
    def test_service_faults(self):
        capture = ServiceFaultsCapture()
        try:
            capture.start()
            evidence = capture.run_capture()
            capture.close()
            self._capture = capture
            self._assert_suite(capture, evidence)
        finally:
            capture.close()

    def _assert_suite(self, capture, evidence):
        scenarios = {case["id"]: case for case in evidence["scenarios"]}
        self.assertEqual(set(scenarios), {"C01", "C02", "C03"})
        c01, c02, c03 = (scenarios[name] for name in ("C01", "C02", "C03"))
        self.assertNotIn("capture_error", c01)
        self.assertNotIn("capture_error", c02)
        self.assertNotIn("capture_error", c03)

        artifact = evidence["c1_artifact"]
        self.assertNotIn("c1_artifact_final_failure", evidence)
        self.assertTrue(evidence["c1_artifact_stable"])
        initial_artifact = evidence["c1_artifact_initial"]
        final_artifact = evidence["c1_artifact_final"]
        for field in ("manifest_sha256", "actual_sha256", "actual_size", "actual_mode", "regular_file", "executable"):
            self.assertEqual(final_artifact[field], initial_artifact[field], f"final c1 artifact {field}")
        self.assertEqual(artifact["artifact"]["version"], "9.8.9")
        self.assertEqual(artifact["artifact"]["channel"], "latest")
        self.assertTrue(artifact["regular_file"])
        self.assertTrue(artifact["executable"])
        self.assertEqual(artifact["actual_sha256"], artifact["artifact"]["sha256"])
        self.assertEqual(artifact["actual_size"], artifact["artifact"]["size"])
        self.assertEqual(artifact["actual_mode"], artifact["artifact"]["mode"])
        self.assertEqual(final_artifact["actual_sha256"], final_artifact["artifact"]["sha256"])
        self.assertEqual(final_artifact["actual_size"], final_artifact["artifact"]["size"])
        self.assertEqual(final_artifact["actual_mode"], final_artifact["artifact"]["mode"])
        self.assertTrue(final_artifact["regular_file"])
        self.assertTrue(final_artifact["executable"])

        for case in (c01, c02, c03):
            self._assert_private_snapshot(case["config_seed"])
            for operation in case["operations"]:
                if "result" not in operation or "process_started" not in operation["result"]:
                    continue
                result = operation["result"]
                self.assertTrue(result["process_started"], operation["name"])
                self.assertTrue(result["reaped"], operation["name"])
                self.assertFalse(result["timed_out"], operation["name"])
                self.assertIsNone(result["signal"], operation["name"])
                self.assertGreaterEqual(result["elapsed_seconds"], 0, operation["name"])
                self.assertIsInstance(result["completed_monotonic"], (int, float), operation["name"])
                self.assertIsInstance(result["completed_at_utc"], str, operation["name"])
                self.assertLessEqual(result["elapsed_seconds"], operation["result"]["timeout_seconds"], operation["name"])
                self.assertFalse(result.get("fallback_termination"), operation["name"])
                self.assertFalse(result.get("fallback_cleanup_exhausted", False), operation["name"])
            for cleanup in case["cleanup"]:
                for name, result in cleanup.items():
                    self.assertTrue(result.get("completed", False), f"{case['id']} cleanup {name}")

        for case in (c01, c02, c03):
            for source_name, oracle_name in (("source_status_preflight", "source_preflight"), ("source_version_preflight", "source_version"), ("compiled_version_preflight", "latest_version")):
                self._assert_cli(case, source_name, capture.public_oracles["healthy"][oracle_name])

        url01 = c01["config_seed"]["expected_url"]
        self._assert_cli(c01, "initial_status", capture.public_oracles["healthy"]["stopped"])
        self._assert_cli(c01, "start_replace_peer", capture.public_oracles["healthy"]["legacy_replace"], url01)
        self._assert_cli(c01, "status_live", capture.public_oracles["healthy"]["live"], url01)
        self._assert_cli(c01, "stop", capture.public_oracles["healthy"]["stop"])
        self._assert_cli(c01, "cleanup_stop", capture.public_oracles["healthy"]["stop"])
        self._assert_cli(c01, "final_status", capture.public_oracles["healthy"]["stopped"])
        for method, route in (("GET", "/api/info"), ("POST", "/api/experimental/persistent-pty/handoff"), ("POST", "/api/experimental/persistent-pty/shutdown")):
            self._assert_http(self._result(c01, f"preflight_{method}_{route}_correct"), 404, "", method, route)
            self._assert_http(self._result(c01, f"preflight_{method}_{route}_wrong"), 401, "", method, route)
        transcript = c01["peer_transcript"]
        start_op = self._operation(c01, "start_replace_peer")
        for method, route in (("GET", "/api/info"), ("POST", "/api/experimental/persistent-pty/handoff"), ("POST", "/api/experimental/persistent-pty/shutdown")):
            self.assertTrue(any(row.get("method") == method and row.get("path") == route and row.get("status") == 404 and row.get("authenticated") is True and start_op["started_monotonic"] <= row.get("monotonic", -1) <= start_op["completed_monotonic"] for row in transcript), f"C01 missing authenticated {method} {route} 404 within start interval")
        self.assertEqual(c01["peer"]["ready"]["pid"], c01["peer"]["pid"])
        self.assertTrue(c01["peer"]["process_started"])
        self.assertEqual(c01["peer"]["ready"]["port"], c01["config_seed"]["port"])
        self.assertLessEqual(c01["peer"]["readiness_wait_seconds"], 10)
        peer_reap = self._result(c01, "peer_reap_after_start")
        peer_terminal = capture.public_oracles["legacy_peer_terminal"]
        self.assertTrue(c01["peer_waiter_started"])
        self.assertTrue(c01["peer_observed_termination"]["reaped"])
        observed_termination = c01["peer_observed_termination"]
        cleanup_peer_reap = self._cleanup_result(c01, "peer_reap")
        for termination in (peer_reap, observed_termination, cleanup_peer_reap):
            for field in ("exit", "signal", "reaped", "forced_by_test", "test_kill_fallback"):
                self.assertEqual(termination[field], peer_terminal[field], f"C01 peer terminal {field}")
        self.assertGreaterEqual(observed_termination["completed_monotonic"], start_op["started_monotonic"])
        self.assertLessEqual(c01["peer_observed_termination"]["completed_monotonic"], start_op["completed_monotonic"])
        self.assertTrue(self._result(c01, "peer_waiter_reaped")["waiter_ended"])
        self.assertTrue(self._result(c01, "config_preserved")["same_bytes"])
        self.assertEqual(self._result(c01, "config_preserved")["mode"], c01["config_seed"]["mode"])
        self.assertTrue(self._result(c01, "listener_refused")["refused"])
        self.assertLessEqual(self._result(c01, "listener_refused")["elapsed_seconds"], 10)
        self.assertTrue(self._result(c01, "peer_alive_before_initial_status")["alive"])
        legacy_registration = self._result(c01, "legacy_registration")
        self._assert_private_snapshot(c01["legacy_registration_seed"])
        self.assertEqual(legacy_registration["id"], "legacy-owned")
        self.assertEqual(legacy_registration["version"], "9.8.9")
        self.assertEqual(legacy_registration["url"], url01)
        self.assertEqual(legacy_registration["pid"], c01["peer"]["pid"])
        self.assertTrue(legacy_registration["password_matches_seed"])
        for stream in ("stdout", "stderr"):
            output = c01["peer_output"][stream]
            self.assertTrue(Path(output["private_path"]).is_file())
            self.assertEqual(hashlib.sha256(Path(output["private_path"]).read_bytes()).hexdigest(), output["sha256"])
        registration01 = self._result(c01, "registration_path")
        self.assertTrue(registration01["id"] and registration01["id"] != "legacy-owned")
        self.assertEqual(registration01["version"], "9.8.9")
        self.assertEqual(registration01["url"], url01)
        self.assertTrue(registration01["password_matches_seed"])
        self.assertNotEqual(registration01["pid"], c01["peer"]["pid"])
        self.assertGreater(registration01["pid"], 0)
        self._assert_health(self._result(c01, "live_health"), url01, c01, "registration_path")
        self._assert_namespaces(c01, "service.json")

        self.assertNotEqual(c02["effective_uid"], 0)
        self.assertEqual(self._result(c02, "config_parent_denied")["mode_denied"], 0o555)
        url02_initial = c02["config_seed"]["expected_url"]
        self._assert_cli(c02, "start_initial", capture.public_oracles["healthy"]["live"], url02_initial)
        fault02 = self._result(c02, "write_failure_pending_oracle")
        self._assert_fault(c02, "C02", fault02)
        self._assert_cli(c02, "status_after_write_failure", capture.public_oracles["healthy"]["stopped"])
        self.assertTrue(self._result(c02, "listener_refused")["refused"])
        failure_op = self._operation(c02, "write_failure_pending_oracle")
        listener_op = self._operation(c02, "listener_refused")
        self.assertLessEqual(listener_op["started_monotonic"] - failure_op["completed_monotonic"], 10)
        registration_after_failure = self._result(c02, "registration_after_failure")
        self.assertIsInstance(registration_after_failure["exists"], bool)
        if registration_after_failure["exists"]:
            self._assert_private_snapshot(registration_after_failure["private_snapshot"])
            before = self._result(c02, "registration_path_initial")
            self.assertEqual(registration_after_failure["id"], before["id"])
            self.assertEqual(registration_after_failure["version"], before["version"])
            self.assertEqual(registration_after_failure["url"], before["url"])
            self.assertEqual(registration_after_failure["pid"], before["pid"])
            self.assertEqual(registration_after_failure["password_matches_seed"], before["password_matches_seed"])
        self.assertFalse(self._result(c02, "temporary_config_after_failure")["exists"])
        self.assertTrue(self._result(c02, "config_after_failure")["same_bytes"])
        self.assertTrue(self._result(c02, "sentinel_preserved")["same_bytes"])
        self.assertEqual(self._cleanup_result(c02, "capture_restored_mode"), self._result(c02, "config_parent_denied")["mode_before"])
        url02 = c02["config_seed"]["expected_url"]
        self.assertEqual(url02_initial, url02)
        self._assert_cli(c02, "recovery_set", capture.public_oracles["healthy"]["set"])
        self._assert_cli(c02, "recovery_start", capture.public_oracles["healthy"]["live"], url02)
        self._assert_cli(c02, "recovery_live_status", capture.public_oracles["healthy"]["live"], url02)
        self._assert_cli(c02, "recovery_stop", capture.public_oracles["healthy"]["stop"])
        self._assert_cli(c02, "recovery_final_status", capture.public_oracles["healthy"]["stopped"])
        initial_registration = self._result(c02, "registration_path_initial")
        recovered_registration = self._result(c02, "registration_path_recovered")
        self.assertTrue(initial_registration["id"])
        self.assertTrue(recovered_registration["id"])
        self.assertEqual(initial_registration["version"], "9.8.9")
        self.assertEqual(recovered_registration["version"], "9.8.9")
        self.assertEqual(initial_registration["url"], url02)
        self.assertEqual(recovered_registration["url"], url02)
        self.assertTrue(initial_registration["password_matches_seed"])
        self.assertTrue(recovered_registration["password_matches_seed"])
        self._assert_private_snapshot(c02["registration_before_failure"])
        self._assert_private_snapshot(c02["registration_after_recovery"])
        self.assertNotEqual(initial_registration["id"], recovered_registration["id"])
        self.assertNotEqual(initial_registration["pid"], recovered_registration["pid"])
        self._assert_health(self._result(c02, "health_initial"), url02, c02, "registration_path_initial")
        self._assert_health(self._result(c02, "health_recovered"), url02, c02, "registration_path_recovered")
        self.assertEqual(self._result(c02, "config_final")["sha256"], c02["config_seed"]["sha256"])
        self.assertEqual(self._result(c02, "config_final")["bytes"], c02["config_seed"]["bytes"])
        self.assertEqual(self._result(c02, "config_final")["mode"], c02["config_seed"]["mode"])
        for cleanup_stop in [operation for operation in c02["operations"] if operation["name"] == "cleanup_stop"]:
            self._assert_cli_result(cleanup_stop["result"], capture.public_oracles["healthy"]["stop"], "cleanup_stop")
        listeners = [operation for operation in c02["operations"] if operation["name"] == "listener_refused"]
        self.assertGreaterEqual(len(listeners), 2)
        self.assertGreater(listeners[-1]["started_monotonic"], self._operation(c02, "recovery_stop")["completed_monotonic"])
        for listener in listeners:
            self.assertTrue(listener["result"]["refused"])
            self.assertLessEqual(listener["result"]["elapsed_seconds"], 10)
        self._assert_namespaces(c02, "service.json")

        self.assertEqual(self._result(c03, "clean_child_cwd")["entries"], [])
        self._assert_fault(c03, "C03", self._result(c03, "source_start_clean_cwd_pending_oracle"))
        self._assert_cli(c03, "bootstrap_status_after_failure", capture.public_oracles["healthy"]["stopped"])
        self._assert_cli(c03, "bootstrap_stop", capture.public_oracles["healthy"]["stop"])
        self._assert_cli(c03, "bootstrap_final_status", capture.public_oracles["healthy"]["stopped"])
        self.assertFalse(self._result(c03, "registration_after_source_failure")["exists"])
        self.assertTrue(self._result(c03, "source_config_after_failure")["same_bytes"])
        self.assertEqual(self._result(c03, "source_config_after_failure")["sha256"], c03["config_seed"]["sha256"])
        self.assertEqual(self._result(c03, "source_config_after_failure")["mode"], c03["config_seed"]["mode"])
        self.assertTrue(self._result(c03, "listener_refused")["refused"])
        source_failure = self._operation(c03, "source_start_clean_cwd_pending_oracle")
        listener_after_source_failure = self._operation(c03, "listener_refused")
        self.assertLessEqual(listener_after_source_failure["started_monotonic"] - source_failure["completed_monotonic"], 10)
        self.assertLessEqual(self._result(c03, "listener_refused")["elapsed_seconds"], 10)
        self._assert_namespaces(c03, "service-local.json")
        self.assertTrue(evidence.get("helper_cleanup", {}).get("returned_true"))
        self.assertTrue(evidence.get("capture_closed"))

    def _operation(self, case, name):
        return next(operation for operation in case["operations"] if operation["name"] == name)

    def _result(self, case, name):
        return self._operation(case, name)["result"]

    def _assert_cli(self, case, name, expected, url=None):
        result = self._result(case, name)
        stdout = expected["stdout"].replace("{URL}", url) if url else expected["stdout"]
        self._assert_cli_result(result, {**expected, "stdout": stdout}, name)

    def _assert_cli_result(self, result, expected, name):
        self.assertEqual(result["exit"], expected["exit"], name)
        self.assertEqual(result["stdout"], expected["stdout"], name)
        self.assertEqual(result["stderr_raw_bytes"], len(expected["stderr"].encode()), name)
        self.assertEqual(result["stderr_raw_sha256"], hashlib.sha256(expected["stderr"].encode()).hexdigest(), name)
        self.assertFalse(result["timed_out"], name)
        self.assertIsNone(result["signal"], name)

    def _assert_fault(self, case, case_id, result):
        expected = self._capture.public_oracles["faults"][case_id]
        self.assertEqual(result["exit"], expected["exit"], case_id)
        stdout = Path(result["stdout_private_path"]).read_bytes()
        stdout_hash = hashlib.sha256(stdout).hexdigest()
        self.assertEqual(len(stdout), result["stdout_raw_bytes"], case_id)
        self.assertEqual(stdout_hash, result["stdout_raw_sha256"], case_id)
        self.assertEqual(len(stdout), 0, f"{case_id} stdout bytes={len(stdout)} sha256={stdout_hash}")
        expected_pairs = [(variant["sha256"], variant["utf8_bytes"]) for variant in expected["stderr_variants"]] if case_id == "C03" else [(expected["stderr_sha256"], expected["stderr_utf8_bytes_after_substitution"])]
        recorded_pair = (result["stderr_sha256_after_substitution"], result["stderr_utf8_bytes_after_substitution"])
        self.assertTrue(recorded_pair in expected_pairs, f"{case_id} stderr bytes={recorded_pair[1]} sha256={recorded_pair[0]}")
        raw = Path(result["stderr_private_path"]).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), result["stderr_raw_sha256"], case_id)
        self.assertEqual(len(raw), result["stderr_raw_bytes"], case_id)
        if case_id == "C02":
            source = (case["config_seed"]["path"] + ".tmp").encode()
        else:
            source = self._capture.public_oracles["baseline_root"].encode()
        normalized = raw.replace(source, expected["literal_substitution"]["replacement"].encode())
        normalized_hash = hashlib.sha256(normalized).hexdigest()
        normalized_pair = (normalized_hash, len(normalized))
        self.assertEqual(normalized_pair, recorded_pair, f"{case_id} stderr bytes={normalized_pair[1]} sha256={normalized_pair[0]}")
        self.assertTrue(normalized_pair in expected_pairs, f"{case_id} stderr bytes={normalized_pair[1]} sha256={normalized_pair[0]}")
        logical_fragments_present = all(fragment.encode() in normalized for fragment in expected["required_logical_fragments"])
        self.assertTrue(logical_fragments_present, f"{case_id} stderr bytes={len(normalized)} sha256={normalized_hash} logical fragment missing")
        self.assertFalse(result["timed_out"], case_id)
        self.assertIsNone(result["signal"], case_id)

    def _assert_http(self, result, status, body, method=None, route=None):
        self.assertLessEqual(result["elapsed_seconds"], 10)
        self.assertEqual(result["status"], status)
        if method is not None:
            self.assertEqual(result["method"], method)
        if route is not None:
            from urllib.parse import urlsplit
            self.assertEqual(urlsplit(result["url"]).path, route)
        self.assertTrue(result["read_completed"])
        self.assertIsNone(result.get("read_error"))
        self.assertEqual(result["body"], body)
        self.assertEqual(result["partial_bytes"], len(body.encode()))

    def _assert_health(self, result, url, case, registration_name):
        self.assertLessEqual(result["elapsed_seconds"], 10)
        self.assertEqual(result["status"], 200)
        self.assertTrue(result["read_completed"])
        payload = json.loads(result["body"])
        self.assertEqual(payload["version"], "9.8.9")
        self.assertNotIn("data", payload)
        self.assertIsInstance(payload["pid"], int)
        self.assertGreater(payload["pid"], 0)
        self.assertIn(url, payload["urls"])
        self.assertIsInstance(payload["paths"]["tmp"], str)
        registration_path = self._result(case, registration_name)
        self.assertEqual(payload["pid"], registration_path["pid"])
        self.assertEqual(payload["version"], registration_path["version"])
        self.assertEqual(registration_path["url"], url)

    def _cleanup_result(self, case, name):
        entry = next(entry[name] for entry in case["cleanup"] if name in entry)
        self.assertTrue(entry["completed"], name)
        return entry["result"]

    def _assert_namespaces(self, case, selected):
        facts = self._result(case, "service_namespace_presence")
        self.assertEqual(facts["selected"], selected)
        for name, exists in facts["config"].items():
            self.assertEqual(exists, name == selected, f"{case['id']} config {name}")
        for name, exists in facts["registration"].items():
            self.assertFalse(exists, f"{case['id']} registration {name}")

    def _assert_private_snapshot(self, snapshot):
        path = Path(snapshot["private_path"])
        data = path.read_bytes()
        self.assertEqual(len(data), snapshot["bytes"])
        self.assertEqual(hashlib.sha256(data).hexdigest(), snapshot["sha256"])
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
