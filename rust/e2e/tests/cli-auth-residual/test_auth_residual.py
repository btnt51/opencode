"""M0.24 public auth residual contract checks."""

import base64
import datetime
import errno
import fcntl
import hashlib
import http.client
import json
import os
import pty
import select
import socket
import stat
import struct
import subprocess
import termios
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import test_mcp_list


C = Path(__file__).resolve().parents[4]
SPECS = C / "specs"
FIXTURES = SPECS / "fixtures" / "rust-m0r1-auth-residual"
AUTH_ORACLES = SPECS / "rust-m0r1-auth-residual-public-oracles.json"
ACCEPTED_BINDINGS = FIXTURES / "accepted-bindings.json"
AUTH_MANIFEST = FIXTURES / "owned-auth-manifest.json"
ARTIFACT_MANIFEST = FIXTURES / "artifacts.json"
OPAQUE_FIXTURE = FIXTURES / "owned-auth"
ARTIFACT_NAME = "auth-residual-public-evidence.json"


class TestAuthResidual(unittest.TestCase):
    maxDiff = None

    def _check(self, predicate, message):
        if not predicate():
            raise self.failureException(message)

    def assertEqual(self, first, second, msg=None):
        self._check(lambda: first == second, msg or "values differ")

    def assertNotEqual(self, first, second, msg=None):
        self._check(lambda: first != second, msg or "values unexpectedly match")

    def assertTrue(self, expression, msg=None):
        self._check(lambda: bool(expression), msg or "expected true")

    def assertFalse(self, expression, msg=None):
        self._check(lambda: not expression, msg or "expected false")

    def assertIn(self, member, container, msg=None):
        self._check(lambda: member in container, msg or "expected member absent")

    def assertNotIn(self, member, container, msg=None):
        self._check(lambda: member not in container, msg or "unexpected member present")

    def assertIsNone(self, expression, msg=None):
        self._check(lambda: expression is None, msg or "expected None")

    def assertIsInstance(self, obj, cls, msg=None):
        self._check(lambda: isinstance(obj, cls), msg or "unexpected value type")

    def assertLessEqual(self, first, second, msg=None):
        self._check(lambda: first <= second, msg or "upper bound exceeded")

    def fail(self, msg=None):
        raise self.failureException(msg or "test failed")

    def test_auth_residual_contract(self):
        evidence_path = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"]) / ARTIFACT_NAME
        self._evidence_path = evidence_path
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        inner = test_mcp_list.TestMcpList("test_three_profiles")
        self._inner = inner
        self._fallback_evidence = {"auth_residual": {"task": "M0.24", "status": "setup-started", "observations": [], "operations": [], "setup_stage": "registered"}}
        self._pending_persistence_records = []
        self.addCleanup(self._cleanup_and_save, inner, evidence_path)
        self._write_canonical(inner, evidence_path)
        setup_stage = "setUp"
        try:
            self._fallback_evidence["auth_residual"]["setup_stage"] = setup_stage
            self._write_canonical(inner, evidence_path)
            inner.setUp()
            setup_stage = "profile_roots"
            self._fallback_evidence["auth_residual"]["setup_stage"] = setup_stage
            self._write_canonical(inner, evidence_path)
            inner.profile_roots = {"empty": inner.root / "project"}
            inner.bootstrap = inner.profile_roots["empty"]
            setup_stage = "configure_environment"
            self._fallback_evidence["auth_residual"]["setup_stage"] = setup_stage
            self._write_canonical(inner, evidence_path)
            inner._configure_environment()
            setup_stage = "install_runtime"
            self._fallback_evidence["auth_residual"]["setup_stage"] = setup_stage
            self._write_canonical(inner, evidence_path)
            inner._install_runtime()
        except BaseException as error:
            self._fallback_evidence["auth_residual"].update({"status": "setup-failed", "setup_failure_stage": setup_stage, "setup_failure_type": type(error).__name__})
            if hasattr(inner, "evidence"):
                inner.evidence.setdefault("auth_residual", {}).update(self._fallback_evidence["auth_residual"])
            try:
                self._write_canonical(inner, evidence_path)
            except BaseException:
                pass
            raise
        inner.evidence["auth_residual"] = {"task": "M0.24", "requirement_ids": ["AUTHR01", "AUTHR02", "AUTHR03", "AUTHR04", "AUTHR05", "AUTHR06"], "observations": [], "operations": [], "evidence_path": str(evidence_path), "invariants_requirement": "AUTHR05"}
        setup_save = self._save_evidence(inner, evidence_path, auxiliary=True)
        self._record(inner, evidence_path, {"id": "post-setup-save", "save_outcome": setup_save})
        self.assertTrue(setup_save["auxiliary"]["success"], "helper evidence save after setup")
        self.assertTrue(setup_save["canonical"]["success"], "canonical evidence save after setup")
        self._record(inner, evidence_path, {"id": "AUTHR05-invariants", "requirement": "AUTHR05", "checks": ["exact-streams", "U-before-G", "stable-bound-IDs", "location-envelope", "no-key-output", "independent-cleanup"]})

        oracle_bytes = AUTH_ORACLES.read_bytes()
        self._record(inner, evidence_path, {"id": "frozen-oracle", "sha256": hashlib.sha256(oracle_bytes).hexdigest()})
        self.assertEqual(hashlib.sha256(oracle_bytes).hexdigest(), "4807103300a95bb6863d43e513586dbebf1866eddcbd7d5d81b7e97230fc45a0")
        oracles = json.loads(oracle_bytes)
        self.assertFalse(oracles["login_pty"]["capability_pending"], "PTY capability gate resolved")
        bindings = json.loads(ACCEPTED_BINDINGS.read_text())
        self._record(inner, evidence_path, {"id": "accepted-bindings", "requirement": "AUTHR01", "accepted_reference": bindings["accepted_reference"], "bare_auth_case": bindings["reuse"]["bare_auth"]["case_id"]})
        auth_manifest_bytes = AUTH_MANIFEST.read_bytes()
        artifact_manifest_bytes = ARTIFACT_MANIFEST.read_bytes()
        self._record(inner, evidence_path, {"id": "frozen-input-identities", "requirement": "AUTHR01", "auth_manifest_sha256": hashlib.sha256(auth_manifest_bytes).hexdigest(), "artifact_manifest_sha256": hashlib.sha256(artifact_manifest_bytes).hexdigest(), "accepted_bindings_sha256": hashlib.sha256(ACCEPTED_BINDINGS.read_bytes()).hexdigest()})
        self.assertEqual(hashlib.sha256(auth_manifest_bytes).hexdigest(), "322f9e7d3c9b3684909d4aa816d0bcac250fb08a1d53e8c87a7cd91127ee444b")
        self.assertEqual(hashlib.sha256(artifact_manifest_bytes).hexdigest(), "4a749dcd827524467e1ad06d5c0ff0f60d94ad8117bf90cd771beee5e37d8f5a")
        self.assertEqual(hashlib.sha256(ACCEPTED_BINDINGS.read_bytes()).hexdigest(), "cec6945786d19baf94faef964fa39dfb443b409eb476d0f10074722006511657")
        auth_manifest = json.loads(auth_manifest_bytes)
        self.configuration_template = auth_manifest["configuration_template"]
        artifact_manifest = json.loads(artifact_manifest_bytes)
        self._record(inner, evidence_path, {"id": "selected-artifact-manifest", "requirement": "AUTHR01", "sha256": hashlib.sha256(artifact_manifest_bytes).hexdigest(), "artifacts": [{"channel": item["channel"], "version": item["version"], "path": item["path"], "sha256": item["sha256"], "size": item["size"], "mode": item["mode"]} for item in artifact_manifest["artifacts"]]})
        self.assertEqual(artifact_manifest["version"], "1.0.0")
        self.assertTrue(bindings["accepted_reference"]["accepted"])
        self.assertEqual(bindings["accepted_reference"]["qualification_sha256"], "12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0")
        self.assertEqual(bindings["accepted_reference"]["report_sha256"], "a61f52ea6270068dffd085060838cbccef87e511b27aab96ceaf55d3ad0cdf37")
        self.assertEqual(bindings["accepted_reference"]["fixture_manifest_sha256"], "234ecd3f7400f1aaddb73d782f9441fa753edd4221aadbf67d379fef2c7228f7")
        self.assertEqual([item["channel"] for item in artifact_manifest["artifacts"]], ["latest", "dev", "beta", "next", "local", "prod", "feature/a", "feature?a"])
        self.assertTrue(all(item["version"] == "9.8.9" for item in artifact_manifest["artifacts"]))
        for artifact in artifact_manifest["artifacts"]:
            artifact_path = Path(artifact["path"])
            digest = hashlib.sha256()
            with artifact_path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            metadata = artifact_path.stat()
            self._record(inner, evidence_path, {"id": "artifact-integrity", "requirement": "AUTHR01", "channel": artifact["channel"], "sha256": digest.hexdigest(), "size": metadata.st_size, "mode": stat.S_IMODE(metadata.st_mode)})
            self.assertEqual(digest.hexdigest(), artifact["sha256"], "selected artifact hash")
            self.assertEqual(metadata.st_size, artifact["size"], "selected artifact size")
            self.assertEqual(stat.S_IMODE(metadata.st_mode), artifact["mode"], "selected artifact mode")
        fixture_sources = {}
        fixture_modes = {}
        for item in auth_manifest["files"]:
            source = OPAQUE_FIXTURE / item["name"]
            data = source.read_bytes()
            self._record(inner, evidence_path, {"id": "fixture-integrity", "requirement": "AUTHR01", "name": item["name"], "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "mode": stat.S_IMODE(source.stat().st_mode)})
            self.assertEqual(len(data), item["size"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), item["sha256"])
            self.assertEqual(stat.S_IMODE(source.stat().st_mode), item["mode"])
            fixture_sources[item["name"]] = data
            fixture_modes[item["name"]] = item["mode"]
        self.fixture_sources = fixture_sources
        self.fixture_modes = fixture_modes

        self._preflight(inner, evidence_path)
        cases = [
            ("01", "AUTHR02", lambda: self._observe_unknown(inner, oracles, evidence_path)),
            ("02", "AUTHR03", lambda: self._observe_password(inner, oracles, evidence_path, "absent", "auth-residual-test-password")),
            ("03", "AUTHR03", lambda: self._observe_password(inner, oracles, evidence_path, "auth-residual-test-password", "wrong-owned-password")),
            ("04", "AUTHR03", lambda: self._observe_password(inner, oracles, evidence_path, "wrong-owned-password", "auth-residual-test-password")),
            ("05", "AUTHR03", lambda: self._observe_login(inner, oracles, evidence_path)),
            ("06", "AUTHR03", lambda: self._observe_switch(inner, oracles, evidence_path)),
            ("07", "AUTHR03", lambda: self._observe_logout(inner, oracles, evidence_path)),
        ]
        for observation, requirement, run in cases:
            with self.subTest(observation=observation):
                self._begin_observation(inner, evidence_path, observation, requirement)
                run()
        for index, logical_root in ((8, "/sandbox/config"), (9, "/sandbox/custom-config")):
            with self.subTest(observation=f"{index:02d}"):
                self._begin_observation(inner, evidence_path, f"{index:02d}", "AUTHR04")
                self._observe_config_root(inner, evidence_path, index, logical_root)
        for index, artifact in enumerate(artifact_manifest["artifacts"], start=10):
            with self.subTest(observation=f"{index:02d}"):
                self._begin_observation(inner, evidence_path, f"{index:02d}", "AUTHR04")
                self._observe_channel(inner, evidence_path, index, artifact)
        observation_ids = [item["observation"] for item in inner.evidence["auth_residual"]["observations"]]
        self._record(inner, evidence_path, {"id": "AUTHR06-accounting", "requirement": "AUTHR06", "observation_ids": observation_ids, "profile_observation_ids": observation_ids[1:], "profile_observation_count": 16, "residual_observation_id": "01", "original_owner_task": "M0.24", "missing_work_owner": "M0.29"})
        self.assertEqual(len(inner.evidence["auth_residual"]["observations"]), 17)

    def _cleanup_and_save(self, inner, evidence_path):
        failures = []
        try:
            cleanup = inner.doCleanups()
            cleanup_record = {"success": cleanup, "error": None}
        except BaseException as error:
            cleanup_record = {"success": False, "error": type(error).__name__}
            failures.append("helper-cleanup")
        if hasattr(inner, "evidence"):
            if "auth_residual" not in inner.evidence:
                inner.evidence["auth_residual"] = dict(self._fallback_evidence["auth_residual"])
            cleanup_namespace = inner.evidence["auth_residual"]
        else:
            cleanup_namespace = self._fallback_evidence["auth_residual"]
        operations = cleanup_namespace.setdefault("operations", [])
        for item in self._pending_persistence_records:
            if item not in operations:
                operations.append(item)
        cleanup_namespace["helper_cleanup"] = cleanup_record
        auxiliary = {"success": False, "error": None}
        try:
            inner._save_evidence()
            auxiliary["success"] = True
        except BaseException as error:
            auxiliary["error"] = type(error).__name__
            failures.append("auxiliary-save")
        cleanup_namespace["final_auxiliary_save"] = auxiliary
        canonical = {"success": False, "error": None}
        try:
            self._write_canonical(inner, evidence_path)
            canonical["success"] = True
        except BaseException as error:
            canonical["error"] = type(error).__name__
            failures.append("canonical-save")
        cleanup_namespace["final_canonical_save"] = canonical
        try:
            self._write_canonical(inner, evidence_path)
        except BaseException:
            failures.append("canonical-save-record")
        if not cleanup_record["success"]:
            failures.append("helper-cleanup-result")
        if failures:
            self.fail("final cleanup stages failed: " + ",".join(failures))

    def _write_canonical(self, inner, evidence_path):
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        evidence = inner.evidence if hasattr(inner, "evidence") else self._fallback_evidence
        if "auth_residual" not in evidence:
            evidence["auth_residual"] = dict(self._fallback_evidence["auth_residual"])
        evidence_path.write_text(json.dumps(evidence, separators=(",", ":")) + "\n")

    def _save_evidence(self, inner, evidence_path, auxiliary=False):
        outcomes = {"auxiliary": {"attempted": auxiliary, "success": not auxiliary, "error": None}, "canonical": {"success": False, "error": None}}
        if auxiliary:
            try:
                inner._save_evidence()
                outcomes["auxiliary"]["success"] = True
            except BaseException as error:
                outcomes["auxiliary"]["error"] = type(error).__name__
        try:
            self._write_canonical(inner, evidence_path)
            outcomes["canonical"]["success"] = True
        except BaseException as error:
            outcomes["canonical"]["error"] = type(error).__name__
        return outcomes

    def _record(self, inner, evidence_path, item):
        bucket = "observations" if item.get("observation") else "operations"
        inner.evidence["auth_residual"][bucket].append(item)
        self._write_canonical(inner, evidence_path)

    def _record_process(self, inner, evidence_path, identity, argv, result, env=None):
        item = {"id": identity, "argv": argv, "cwd": str(inner.bootstrap), "result": result}
        stream_hashes = {}
        for name in ("stdout", "stderr"):
            if isinstance(result.get(name), str):
                stream_hashes[name + "_sha256"] = hashlib.sha256(result[name].encode()).hexdigest()
        for name in ("stdout_base64", "stderr_base64"):
            if isinstance(result.get(name), str):
                stream_hashes[name.removesuffix("_base64") + "_sha256"] = hashlib.sha256(base64.b64decode(result[name])).hexdigest()
        item["stream_sha256"] = stream_hashes
        if env is not None:
            item["sanitized_env"] = self._sanitized_environment(env)
        try:
            self._record(inner, evidence_path, item)
        except BaseException:
            self._pending_persistence_records.append(item)
            raise

    def _sanitized_environment(self, env):
        keys = ("HOME", "PATH", "OPENCODE_TEST_HOME", "OPENCODE_CONFIG_DIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR", "TMP", "TEMP", "LANG", "LC_ALL", "TZ", "OPENCODE_DISABLE_AUTOUPDATE", "OPENCODE_DISABLE_MODELS_FETCH", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL")
        return {key: env[key] for key in keys if key in env} | {"OPENCODE_PASSWORD_present": "OPENCODE_PASSWORD" in env, "OPENCODE_SERVER_PASSWORD_present": "OPENCODE_SERVER_PASSWORD" in env, "OWNED_AUTH_TOKEN_present": "OWNED_AUTH_TOKEN" in env}

    def _assert_process(self, result, expected_exit, max_seconds=30):
        self.assertTrue(result["process_started"], "process started")
        self.assertTrue(result["reaped"], "process reaped")
        self.assertFalse(result["timed_out"], "process did not time out")
        self.assertIsNone(result["signal"], "process exited naturally")
        self.assertEqual(result["exit"], expected_exit, "process exit")
        self.assertLessEqual(result["elapsed_seconds"], max_seconds, "process duration bound")
        self.assertFalse(result.get("fallback_termination", False), "no fallback termination")
        self.assertFalse(result.get("fallback_cleanup_exhausted", False), "fallback cleanup completed")

    def _preflight(self, inner, evidence_path):
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        env = self._environment(inner)
        command = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        result = inner._run(command, cwd=inner.bootstrap, timeout=30, extra_env=env)
        self._record_process(inner, evidence_path, "preflight-source-status", command, result, env)
        self._assert_process(result, 0)
        self.assertEqual(result["stdout"], "stopped\n", "source preflight stdout")
        self.assertEqual(result["stderr"], "", "source preflight stderr")
        argv = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"]) + ["--version"]
        result = inner._run(argv, cwd=inner.bootstrap, timeout=30, extra_env=env)
        self._record_process(inner, evidence_path, "preflight-version", argv, result, env)
        self._assert_process(result, 0)
        self.assertEqual(result["stdout"], "opencode vlocal\n", "source version stdout")
        self.assertEqual(result["stderr"], "", "source version stderr")
        self._record(inner, evidence_path, {"id": "source-runtime-hashes", "runtime_hashes": {"bunfig_sha256": runtime["bunfig_sha256"], "tsconfig_sha256": runtime["tsconfig_sha256"]}})

    def _environment(self, inner, case_root=None, config_name="config"):
        env = dict(inner.environment)
        for key in ("OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD", "OPENCODE_SERVER", "OPENCODE_SERVER_URL", "OWNED_AUTH_TOKEN"):
            env.pop(key, None)
        root = Path(case_root) if case_root else Path(tempfile.mkdtemp(prefix="auth-residual-env-", dir=inner.root))
        values = {
            "OPENCODE_TEST_HOME": root / "test-home",
            "OPENCODE_CONFIG_DIR": root / config_name,
            "XDG_CONFIG_HOME": root / "xdg-config",
            "XDG_DATA_HOME": root / "xdg-data",
            "XDG_STATE_HOME": root / "xdg-state",
            "XDG_CACHE_HOME": root / "xdg-cache",
            "TMPDIR": root / "tmpdir",
            "TMP": root / "tmp",
            "TEMP": root / "temp",
        }
        for key, value in values.items():
            value.mkdir(parents=True, exist_ok=True)
            env[key] = str(value)
        for key, value in {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC", "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}.items():
            env[key] = value
        return env

    def _case(self, inner, observation, config_name="config"):
        case_root = Path(tempfile.mkdtemp(prefix=f"auth-residual-{observation}-", dir=inner.root))
        env = self._environment(inner, case_root, config_name)
        config_root = Path(env["OPENCODE_CONFIG_DIR"])
        config_root.mkdir(parents=True, exist_ok=True)
        env["OPENCODE_CONFIG_DIR"] = str(config_root)
        self._install_fixture(config_root)
        self._write_config(config_root)
        return case_root, config_root, env

    def _install_fixture(self, config_root):
        destination = config_root / "auth-fixture"
        destination.mkdir(parents=True, exist_ok=True)
        for name, data in self.fixture_sources.items():
            path = destination / name
            path.write_bytes(data)
            path.chmod(self.fixture_modes[name])

    def _write_config(self, config_root):
        path = config_root / "opencode.json"
        config = {"plugins": [self.configuration_template["plugins"][0].replace("{CONFIG_ROOT}", str(config_root))]}
        path.write_text(json.dumps(config, indent=2) + "\n")

    def _reserve_port(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1], sock

    def _service_file(self, config_root, filename, port):
        path = config_root / filename
        path.write_text(json.dumps({"hostname": "127.0.0.1", "port": port, "password": "auth-residual-test-password", "env": {"OWNED_AUTH_TOKEN": "owned-environment-token"}}, indent=2) + "\n")
        path.chmod(0o600)
        return path

    def _invoke(self, inner, evidence_path, prefix, args, env, identity, timeout=30):
        argv = list(prefix) + list(args)
        result = inner._run(argv, cwd=inner.bootstrap, timeout=timeout, extra_env=env)
        self._record_process(inner, evidence_path, identity, argv, result, env)
        return result

    @contextmanager
    def _service_case(self, inner, evidence_path, prefix, env, config_root, filename, port, reservation):
        start_armed = False
        start_result_received = False
        original_failure = False
        original_failure_type = None
        server_env = dict(env)
        server_env["OWNED_AUTH_TOKEN"] = "owned-environment-token"
        url = f"http://127.0.0.1:{port}"
        try:
            self._service_file(config_root, filename, port)
            self._record(inner, evidence_path, {"id": "service-case-context", "config_root": str(config_root), "service_config": str(config_root / filename), "registration_root": str(Path(env["XDG_STATE_HOME"]) / "opencode"), "port": port, "cleanup_armed_before_start": True, "sanitized_env": self._sanitized_environment(server_env)})
            reservation.close()
            start_armed = True
            self._record(inner, evidence_path, {"id": "service-start-armed", "port": port, "armed": start_armed})
            result = self._invoke(inner, evidence_path, prefix, ["service", "start"], server_env, "service-start", timeout=150)
            start_result_received = True
            self._assert_process(result, 0, 150)
            status = self._invoke(inner, evidence_path, prefix, ["service", "status"], server_env, "service-status")
            self._assert_process(status, 0)
            self.assertIn(status["stdout"], (url + "\n", url + "/\n"), "service status URL")
            self.assertEqual(status["stderr"], "", "service status stderr")
            yield url
        except BaseException as error:
            original_failure = True
            original_failure_type = type(error).__name__
            raise
        finally:
            failures = []
            if start_armed:
                try:
                    stopped = self._invoke(inner, evidence_path, prefix, ["service", "stop"], server_env, "service-stop", timeout=90)
                    if not stopped.get("process_started") or not stopped.get("reaped") or stopped.get("timed_out") or stopped.get("signal") is not None or stopped.get("exit") != 0 or stopped.get("elapsed_seconds", 91) > 90 or stopped.get("fallback_termination", False) or stopped.get("fallback_cleanup_exhausted", False):
                        failures.append("service-stop")
                except Exception:
                    failures.append("service-stop-exception")
            try:
                observed = self._listener_absent(port)
                self._record(inner, evidence_path, {"id": "post-stop-listener", "port": port, "absent": observed[0], "errno": observed[1], "elapsed_seconds": observed[2]})
                if not observed[0] or observed[2] > 10:
                    failures.append("listener-still-open")
            except Exception:
                failures.append("listener-observation-exception")
            finally:
                try:
                    if reservation.fileno() >= 0:
                        reservation.close()
                    closed = reservation.fileno() < 0
                except BaseException:
                    closed = False
                    failures.append("port-reservation-close")
                try:
                    self._record(inner, evidence_path, {"id": "case-reservation-closed", "port": port, "closed": closed})
                except BaseException:
                    failures.append("port-reservation-record")
            try:
                self._record(inner, evidence_path, {"id": "service-cleanup-summary", "port": port, "start_armed": start_armed, "start_result_received": start_result_received, "failed_stages": list(failures), "original_failure_preserved": original_failure, "original_failure_type": original_failure_type})
            except BaseException:
                failures.append("cleanup-summary-save")
            if failures and not original_failure:
                self.fail("owned service cleanup failed: " + ",".join(failures))

    def _listener_absent(self, port):
        started = time.monotonic()
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=10):
                return False, None, time.monotonic() - started
        except OSError as error:
            return error.errno == errno.ECONNREFUSED, error.errno, time.monotonic() - started

    def _http(self, inner, evidence_path, url, method, path, payload, identity):
        request = urllib.request.Request(url + path, data=None if payload is None else json.dumps(payload).encode(), method=method, headers={"Authorization": "Basic b3BlbmNvZGU6YXV0aC1yZXNpZHVhbC10ZXN0LXBhc3N3b3Jk", "Content-Type": "application/json"})
        started = time.monotonic()
        status = None
        headers = []
        raw = bytearray()
        body_complete = False
        error_name = None
        body_read_failed = False
        stream = None
        try:
            stream = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as exc:
            stream = exc
            status = exc.code
            headers = list(exc.headers.items()) if exc.headers else []
            error_name = type(exc).__name__
        except Exception as request_error:
            error_name = type(request_error).__name__
        if stream is not None and status is None:
            status = stream.status
            headers = list(stream.headers.items())
        if status is not None:
            self._record(inner, evidence_path, {"id": identity + "-headers", "method": method, "url": url + path, "stage": "headers-received", "status": status, "headers": headers})
        if stream is not None:
            read1 = getattr(stream, "read1", None)
            read_api = "read1" if callable(read1) else "read-one-byte"
            self._record(inner, evidence_path, {"id": identity + "-body-reader", "method": method, "url": url + path, "read_api": read_api, "chunk_size": 4096 if callable(read1) else 1})
            try:
                while True:
                    try:
                        chunk = read1(4096) if callable(read1) else stream.read(1)
                    except Exception as body_error:
                        partial_bytes = getattr(body_error, "partial", b"")
                        if isinstance(partial_bytes, bytes) and partial_bytes:
                            self._record_http_chunk(inner, evidence_path, identity, status, headers, len(raw), partial_bytes)
                            raw.extend(partial_bytes)
                        body_read_failed = True
                        error_name = type(body_error).__name__
                        break
                    if not chunk:
                        body_complete = True
                        break
                    self._record_http_chunk(inner, evidence_path, identity, status, headers, len(raw), chunk)
                    raw.extend(chunk)
            finally:
                try:
                    stream.close()
                except Exception as close_error:
                    body_read_failed = True
                    error_name = type(close_error).__name__
        elapsed = time.monotonic() - started
        result = {"status": status, "headers": headers, "read_api": read_api if stream is not None else None, "body_base64": base64.b64encode(raw).decode(), "body": raw.decode(errors="replace"), "body_sha256": hashlib.sha256(raw).hexdigest(), "partial": not body_complete, "error": error_name, "elapsed_seconds": elapsed}
        self._record(inner, evidence_path, {"id": identity + "-body", "method": method, "url": url + path, "stage": "body-read", "result": result})
        if body_read_failed:
            self.fail("HTTP response body read failed")
        self.assertFalse(result["partial"], "complete HTTP response body")
        self.assertLessEqual(elapsed, 10, "HTTP operation duration")
        self.assertEqual(status, 200 if method == "GET" else 204, "HTTP status")
        if status == 200:
            result["body_json"] = json.loads(result["body"])
            self._write_canonical(inner, evidence_path)
            self.assertEqual(result["body_json"]["location"]["directory"], str(inner.bootstrap), "HTTP location directory")
        else:
            self.assertEqual(len(raw), 0, "HTTP mutation body")
        return result

    def _record_http_chunk(self, inner, evidence_path, identity, status, headers, offset, chunk):
        self._record(inner, evidence_path, {"id": identity + "-body-chunk", "status": status, "headers": headers, "offset": offset, "size": len(chunk), "sha256": hashlib.sha256(chunk).hexdigest(), "bytes_base64": base64.b64encode(chunk).decode()})

    def _params(self, inner):
        return urllib.parse.urlencode({"location[directory]": str(inner.bootstrap)})

    def _prepare_accounts(self, inner, evidence_path, url):
        params = self._params(inner)
        model = self._http(inner, evidence_path, url, "GET", "/api/model/default?" + params, None, "model-ready")["body_json"]
        self.assertIn("data", model, "model response data")
        inventory = self._http(inner, evidence_path, url, "GET", "/api/integration?" + params, None, "integrations-ready")["body_json"]["data"]
        by_id = {item.get("id"): item for item in inventory}
        self.assertIn("owned-auth", by_id, "owned integration available")
        self.assertIn("owned-other", by_id, "other integration available")
        for integration_id in ("owned-auth", "owned-other"):
            methods = by_id[integration_id].get("methods")
            self.assertIsInstance(methods, list, "integration methods list")
            self.assertTrue(any(method.get("type") == "key" for method in methods), "key auth method available")
        initial_authenticated = [self._project_http_integration(item) for item in inventory if any(connection.get("type") in ("credential", "env") for connection in item.get("connections", []))]
        self.assertEqual(initial_authenticated, [{"id": "owned-auth", "name": "Owned Auth", "connections": [{"type": "env", "name": "OWNED_AUTH_TOKEN"}]}], "only declared G environment connection before key seeding")
        ids = {"a": self._seed_account(inner, evidence_path, url, params, "owned-auth", "owned-key-a", "Owned A")}
        ids["u"] = self._seed_account(inner, evidence_path, url, params, "owned-other", "owned-other-key", "Other Account")
        self.assertNotEqual(ids["a"], ids["u"], "A and U IDs are distinct")
        self._assert_http_state(inner, evidence_path, url, ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])
        return ids

    def _seed_account(self, inner, evidence_path, url, params, integration, key, label):
        self._http(inner, evidence_path, url, "POST", f"/api/integration/{integration}/connect/key?{params}", {"key": key, "label": label}, "seed-" + label)
        data = self._http(inner, evidence_path, url, "GET", f"/api/integration/{integration}?{params}", None, "bind-" + label)["body_json"]["data"]
        matches = [item for item in data["connections"] if item.get("type") == "credential" and item.get("label") == label and item.get("method") == "key"]
        self.assertEqual(len(matches), 1, "public credential binding count")
        self.assertTrue(matches[0].get("id"), "public credential ID is nonempty")
        return matches[0]["id"]

    def _read_http_state(self, inner, evidence_path, url):
        params = self._params(inner)
        all_data = self._http(inner, evidence_path, url, "GET", "/api/integration?" + params, None, "state-inventory")["body_json"]["data"]
        u_data = self._http(inner, evidence_path, url, "GET", "/api/integration/owned-other?" + params, None, "state-U")["body_json"]["data"]
        g_data = self._http(inner, evidence_path, url, "GET", "/api/integration/owned-auth?" + params, None, "state-G")["body_json"]["data"]
        return {"inventory": all_data, "u": u_data, "g": g_data}

    def _assert_http_state(self, inner, evidence_path, url, ids, expected_g_credentials, snapshot=None):
        snapshot = snapshot or self._read_http_state(inner, evidence_path, url)
        all_data = snapshot["inventory"]
        expected_u = {"id": "owned-other", "name": "Other Auth", "connections": [{"type": "credential", "id": ids["u"], "label": "Other Account", "method": "key"}]}
        expected_g = {"id": "owned-auth", "name": "Owned Auth", "connections": list(expected_g_credentials) + [{"type": "env", "name": "OWNED_AUTH_TOKEN"}]}
        actual_authenticated = [self._project_http_integration(item) for item in all_data if any(connection.get("type") in ("credential", "env") for connection in item.get("connections", []))]
        actual_u = self._project_http_integration(snapshot["u"])
        actual_g = self._project_http_integration(snapshot["g"])
        self.assertEqual(actual_authenticated, [expected_u, expected_g], "exact global authenticated HTTP U then G inventory")
        self.assertEqual([actual_u, actual_g], [expected_u, expected_g], "exact authenticated HTTP U then G projection")

    def _project_http_integration(self, integration):
        connections = []
        for connection in integration["connections"]:
            if connection.get("type") == "credential":
                connections.append({"type": "credential", "id": connection.get("id"), "label": connection.get("label"), "method": connection.get("method")})
            if connection.get("type") == "env":
                connections.append({"type": "env", "name": connection.get("name")})
            if connection.get("type") not in ("credential", "env"):
                connections.append({"type": connection.get("type")})
        return {"id": integration.get("id"), "name": integration.get("name"), "connections": connections}

    def _expected_list(self, ids, g_credentials):
        u = {"id": "owned-other", "name": "Other Auth", "connections": [{"type": "credential", "id": ids["u"], "label": "Other Account", "method": "key"}]}
        g = {"id": "owned-auth", "name": "Owned Auth", "connections": list(g_credentials) + [{"type": "env", "name": "OWNED_AUTH_TOKEN"}]}
        return [u, g]

    def _assert_list(self, stdout, ids, g_credentials):
        expected = self._expected_list(ids, g_credentials)
        self.assertEqual(stdout, json.dumps(expected, indent=2) + "\n", "exact U then G JSON and LF")

    def _observe_unknown(self, inner, oracles, evidence_path):
        env = self._environment(inner)
        argv = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"]) + ["auth", "m0r1-unknown-child"]
        result = inner._run(argv, cwd=inner.bootstrap, timeout=30, extra_env=env)
        self._record_process(inner, evidence_path, "AUTHR01-unknown-child", argv, result, env)
        self._record_observation(inner, evidence_path, "01", "AUTHR02", {"argv": argv, "result": result})
        self._assert_process(result, oracles["unknown"]["exit"])
        self.assertEqual(result["stdout"], oracles["unknown"]["stdout"], "unknown child stdout")
        self.assertEqual(result["stderr"], oracles["unknown"]["stderr"], "unknown child stderr")

    def _record_observation(self, inner, evidence_path, observation, requirement, payload):
        match = next((item for item in inner.evidence["auth_residual"]["observations"] if item["observation"] == observation), None)
        if match is None:
            match = {"observation": observation, "requirement": requirement}
            inner.evidence["auth_residual"]["observations"].append(match)
        match["requirement"] = requirement
        match.update(payload)
        match["status"] = "recorded"
        self._write_canonical(inner, evidence_path)

    def _begin_observation(self, inner, evidence_path, observation, requirement):
        self._record(inner, evidence_path, {"observation": observation, "requirement": requirement, "status": "started"})

    def _observe_password(self, inner, oracles, evidence_path, client_password, server_password):
        observation = "02" if client_password == "absent" else ("03" if client_password == "auth-residual-test-password" else "04")
        case_root, config_root, env = self._case(inner, observation)
        prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        port, reservation = self._reserve_port()
        with self._service_case(inner, evidence_path, prefix, env, config_root, "service-local.json", port, reservation) as url:
            ids = self._prepare_accounts(inner, evidence_path, url)
            client_env = {"OPENCODE_SERVER_PASSWORD": server_password}
            if client_password != "absent":
                client_env["OPENCODE_PASSWORD"] = client_password
            argv = prefix + ["auth", "list", "--server", url, "--format", "json"]
            result = inner._run(argv, cwd=inner.bootstrap, timeout=30, extra_env={**env, **client_env})
            self._record_process(inner, evidence_path, "password-overlay", argv, result, {**env, **client_env})
            self._record_observation(inner, evidence_path, observation, "AUTHR03", {"result": result, "server_url": url})
            self._assert_http_state(inner, evidence_path, url, ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])
            expected_exit = 1 if observation == "04" else 0
            self._assert_process(result, expected_exit)
            if observation == "04":
                self.assertEqual(result["stdout"], "", "wrong primary password stdout")
                self.assertEqual(result["stderr"], oracles["wrong_password"]["stderr_template"].format(OWN_URL=url), "wrong primary password stderr")
            else:
                self.assertEqual(result["stderr"], "", "password overlay stderr")
                self._assert_list(result["stdout"], ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])

    def _observe_login(self, inner, oracles, evidence_path):
        observation = "05"
        case_root, config_root, env = self._case(inner, observation)
        prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        port, reservation = self._reserve_port()
        with self._service_case(inner, evidence_path, prefix, env, config_root, "service-local.json", port, reservation) as url:
            ids = self._prepare_accounts(inner, evidence_path, url)
            argv = prefix + ["auth", "login", "owned-auth", "--method", "key"]
            result = self._run_pty(inner, evidence_path, argv, env)
            self._record_observation(inner, evidence_path, observation, "AUTHR03", {"process_record_id": "login-pty", "pty": {"rows": result["rows"], "columns": result["columns"], "term": result["term"], "echo": result["echo"], "echo_disabled": result["echo_disabled"], "input_event_count": len(result["input_events"])}})
            raw = base64.b64decode(result["stdout_base64"])
            snapshot = self._read_http_state(inner, evidence_path, url)
            after = snapshot["g"]
            old_ids = {ids["a"]}
            after_creds = [item for item in after["connections"] if item.get("type") == "credential"]
            new = [item for item in after_creds if item.get("id") not in old_ids]
            self.assertEqual(len(new), 1, "one new login credential")
            self.assertTrue(new[0].get("id"), "login credential ID is nonempty")
            self.assertEqual((new[0].get("label"), new[0].get("method")), ("Owned Auth", "key"), "login credential binding")
            self.assertNotIn(new[0]["id"], (ids["a"], ids["u"]), "login credential ID is distinct")
            ids["login"] = new[0]["id"]
            self.assertEqual([item.get("label") for item in after_creds], ["Owned Auth", "Owned A"], "login credential order")
            self.assertEqual([item.get("id") for item in after_creds], [ids["login"], ids["a"]], "login credential IDs")
            expected_login = [{"type": "credential", "id": ids["login"], "label": "Owned Auth", "method": "key"}, {"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}]
            self._assert_http_state(inner, evidence_path, url, ids, expected_login, snapshot)
            self._assert_process(result, 0)
            self.assertEqual(result["stderr"], oracles["login_pty"]["stderr"], "login stderr")
            self.assertEqual((result["rows"], result["columns"]), (oracles["login_pty"]["rows"], oracles["login_pty"]["columns"]), "login PTY geometry")
            self.assertEqual(result["term"], oracles["login_pty"]["term"], "login PTY TERM")
            self.assertFalse(result["echo"], "login PTY echo disabled")
            self.assertTrue(result["echo_disabled"], "login PTY ECHO cleared")
            self.assertTrue(result["prompt_seen"], "login prompt observed")
            self.assertTrue(result["key_sent"], "login key sent after prompt")
            self.assertEqual(result["input_events"][0]["written"], len(b"owned-key-b\r"), "full synthetic PTY input written")
            self.assertEqual(result["fallback_actions"], [], "login has no fallback actions")
            self.assertTrue(result["pty_eof"], "login PTY reached EOF")
            self.assertIn(b"Enter your Owned Auth API key", raw, "login prompt")
            self.assertIn(b"Connected to Owned Auth", raw, "login completion")
            self.assertIn(b"Done", raw, "login done")
            self.assertNotIn(b"owned-key-b", raw, "login key not echoed")
            self.assertNotIn(b"owned-key-b", result["stderr"].encode(), "login key absent from stderr")
            for predicate in oracles["login_pty"]["logical_stdout"]:
                self.assertIn(predicate.encode(), raw, "login logical output")

    def _run_pty(self, inner, evidence_path, argv, env):
        env["TERM"] = "xterm-256color"
        start = time.monotonic()
        master = None
        slave = None
        descriptor_state = {"pty_opened": False, "slave_closed": None, "master_closed": None, "stderr_pipe_closed": None}
        process = None
        output = bytearray()
        sent = False
        input_events = []
        fallback_actions = []
        stderr = b""
        rows = None
        columns = None
        echo = None
        echo_disabled = None
        timed_out = False
        eof = False
        stderr_drained = False
        deadline = start + 30
        capture = {"id": "login-pty-capture", "argv": argv, "cwd": str(inner.bootstrap), "requested_rows": 24, "requested_columns": 80, "term": "xterm-256color", "echo": None, "echo_disabled": None, "stdout_base64": "", "stderr_base64": "", "input_events": input_events, "fallback_actions": fallback_actions, "process_started": False, "reaped": None, "exit": None, "signal": None, "timed_out": False, "stage": "pty-open-pending", "cleanup": descriptor_state}
        original_failure = False
        result = None
        persistence_errors = []
        try:
            self._record(inner, evidence_path, capture)
            master, slave = pty.openpty()
            descriptor_state.update({"pty_opened": True, "slave_closed": False, "master_closed": False})
            capture["stage"] = "pty-opened"
            self._write_canonical(inner, evidence_path)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
            rows, columns, _, _ = struct.unpack("HHHH", fcntl.ioctl(slave, termios.TIOCGWINSZ, b"\0" * 8))
            capture["rows"] = rows
            capture["columns"] = columns
            capture["stage"] = "pty-geometry-configured"
            self._write_canonical(inner, evidence_path)
            flags = termios.tcgetattr(slave)
            flags[3] &= ~termios.ECHO
            termios.tcsetattr(slave, termios.TCSANOW, flags)
            flags = termios.tcgetattr(slave)
            echo = bool(flags[3] & termios.ECHO)
            echo_disabled = not echo
            capture["echo"] = echo
            capture["echo_disabled"] = echo_disabled
            capture["stage"] = "pty-termios-configured"
            self._write_canonical(inner, evidence_path)
            self.assertEqual((rows, columns), (24, 80), "login PTY geometry configured")
            self.assertFalse(echo, "login PTY echo must be disabled before launch")
            process = subprocess.Popen(argv, cwd=inner.bootstrap, env=env, stdin=slave, stdout=slave, stderr=subprocess.PIPE, close_fds=True)
            capture["process_started"] = True
            capture["stage"] = "process-started"
            self._write_canonical(inner, evidence_path)
            os.close(slave)
            descriptor_state["slave_closed"] = True
            while time.monotonic() < deadline:
                ready, _, _ = select.select([master], [], [], min(0.2, max(0, deadline - time.monotonic())))
                if ready:
                    try:
                        chunk = os.read(master, 4096)
                    except OSError as error:
                        if error.errno == errno.EIO:
                            eof = True
                            break
                        raise
                    if not chunk:
                        eof = True
                        break
                    output.extend(chunk)
                    capture["stdout_base64"] = base64.b64encode(output).decode()
                    capture["stage"] = "pty-output"
                    self._write_canonical(inner, evidence_path)
                    if not sent and b"Enter your Owned Auth API key" in output:
                        event = {"after": "Enter your Owned Auth API key", "bytes_base64": base64.b64encode(b"owned-key-b\r").decode(), "sha256": hashlib.sha256(b"owned-key-b\r").hexdigest(), "written": None, "monotonic": time.monotonic()}
                        input_events.append(event)
                        capture["stage"] = "pty-input-pending"
                        self._write_canonical(inner, evidence_path)
                        event["written"] = os.write(master, b"owned-key-b\r")
                        capture["stage"] = "pty-input-sent"
                        self._write_canonical(inner, evidence_path)
                        sent = True
                if process.poll() is not None and not ready and eof:
                    break
            if process.poll() is None:
                if time.monotonic() >= deadline:
                    timed_out = True
                    fallback_actions.append({"action": "kill", "reason": "30-second timeout", "monotonic": time.monotonic()})
                    capture["stage"] = "timeout-kill-requested"
                    self._write_canonical(inner, evidence_path)
                    process.kill()
                else:
                    try:
                        process.wait(timeout=max(0, deadline - time.monotonic()))
                    except subprocess.TimeoutExpired:
                        timed_out = True
                        fallback_actions.append({"action": "kill", "reason": "completion grace expired", "monotonic": time.monotonic()})
                        capture["stage"] = "completion-kill-requested"
                        self._write_canonical(inner, evidence_path)
                        process.kill()
            try:
                _, stderr = process.communicate(timeout=max(0.1, deadline - time.monotonic()))
                stderr_drained = True
            except subprocess.TimeoutExpired as timeout_error:
                timed_out = True
                timeout_stdout_partial = timeout_error.output or b""
                timeout_stderr_partial = timeout_error.stderr or b""
                capture["timeout_stdout_partial_base64"] = base64.b64encode(timeout_stdout_partial).decode()
                capture["timeout_stderr_partial_base64"] = base64.b64encode(timeout_stderr_partial).decode()
                capture["timeout_error_type"] = type(timeout_error).__name__
                stderr = timeout_stderr_partial
                fallback_actions.append({"action": "kill", "reason": "stderr pipe drain timeout", "monotonic": time.monotonic()})
                capture["fallback_actions"] = fallback_actions
                capture["stage"] = "stderr-drain-timeout"
                self._record(inner, evidence_path, {"id": "login-pty-timeout-partials", "stdout_base64": capture["timeout_stdout_partial_base64"], "stderr_base64": capture["timeout_stderr_partial_base64"]})
                self._write_canonical(inner, evidence_path)
                if process.poll() is None:
                    process.kill()
                _, final_stderr = process.communicate(timeout=5)
                stderr = final_stderr
                stderr_drained = True
            capture["stderr_base64"] = base64.b64encode(stderr).decode()
            capture["stage"] = "process-reaped"
            self._write_canonical(inner, evidence_path)
            while True:
                ready, _, _ = select.select([master], [], [], 0)
                if not ready:
                    break
                try:
                    chunk = os.read(master, 4096)
                except OSError as error:
                    if error.errno == errno.EIO:
                        eof = True
                        break
                    raise
                if not chunk:
                    eof = True
                    break
                output.extend(chunk)
                capture["stdout_base64"] = base64.b64encode(output).decode()
                capture["stage"] = "pty-trailing-output"
                self._write_canonical(inner, evidence_path)
            code = process.returncode
            end = time.monotonic()
            raw = bytes(output)
            result = {"process_started": True, "reaped": code is not None, "exit": code if code is not None and code >= 0 else None, "signal": -code if code is not None and code < 0 else None, "timed_out": timed_out, "elapsed_seconds": end - start, "completed_monotonic": end, "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "stdout_base64": base64.b64encode(raw).decode(), "stderr_base64": base64.b64encode(stderr).decode(), "stderr": stderr.decode(errors="replace"), "prompt_seen": b"Enter your Owned Auth API key" in raw, "key_sent": sent, "input_events": input_events, "fallback_actions": fallback_actions, "pty_eof": eof, "rows": rows, "columns": columns, "term": "xterm-256color", "echo": echo, "echo_disabled": echo_disabled}
            capture["result"] = result
            capture["stage"] = "result-captured"
            self._write_canonical(inner, evidence_path)
        except BaseException as error:
            original_failure = True
            capture["exception_type"] = type(error).__name__
            capture["stdout_base64"] = base64.b64encode(output).decode()
            capture["stderr_base64"] = base64.b64encode(stderr).decode()
            capture["stage"] = "exception"
            try:
                self._write_canonical(inner, evidence_path)
            except BaseException as save_error:
                persistence_errors.append(type(save_error).__name__)
            raise
        finally:
            cleanup_errors = []
            if process is not None and process.poll() is None:
                fallback_actions.append({"action": "kill", "reason": "exception cleanup", "monotonic": time.monotonic()})
                capture["fallback_actions"] = fallback_actions
                try:
                    self._write_canonical(inner, evidence_path)
                except BaseException as save_error:
                    persistence_errors.append(type(save_error).__name__)
                    cleanup_errors.append("fallback-stage-save")
                try:
                    process.kill()
                except BaseException as cleanup_error:
                    cleanup_errors.append(type(cleanup_error).__name__)
                try:
                    process.wait(timeout=5)
                except BaseException as cleanup_error:
                    cleanup_errors.append(type(cleanup_error).__name__)
            if process is not None and process.stderr is not None and not process.stderr.closed and not stderr_drained:
                try:
                    _, cleanup_stderr = process.communicate(timeout=5)
                    stderr = cleanup_stderr
                    stderr_drained = True
                    capture["stderr_base64"] = base64.b64encode(stderr).decode()
                    capture["stage"] = "cleanup-stderr-drained"
                    self._write_canonical(inner, evidence_path)
                except subprocess.TimeoutExpired as cleanup_error:
                    partial_stderr = cleanup_error.stderr or b""
                    capture["cleanup_stderr_partial_base64"] = base64.b64encode(partial_stderr).decode()
                    capture["cleanup_stderr_error_type"] = type(cleanup_error).__name__
                    cleanup_errors.append("stderr-drain-timeout")
                except BaseException as cleanup_error:
                    capture["cleanup_stderr_error_type"] = type(cleanup_error).__name__
                    cleanup_errors.append("stderr-drain-error")
            if original_failure and master is not None:
                drain_started = time.monotonic()
                drain_deadline = drain_started + 2
                drain = {"attempted": True, "eof": False, "read_error_type": None, "elapsed_seconds": None, "bytes_read": 0, "stage": "after-child-stop-before-close"}
                try:
                    while time.monotonic() < drain_deadline:
                        ready, _, _ = select.select([master], [], [], min(0.2, max(0, drain_deadline - time.monotonic())))
                        if not ready:
                            break
                        try:
                            chunk = os.read(master, 4096)
                        except OSError as read_error:
                            if read_error.errno == errno.EIO:
                                drain["eof"] = True
                                eof = True
                                break
                            raise
                        if not chunk:
                            drain["eof"] = True
                            eof = True
                            break
                        offset = len(output)
                        output.extend(chunk)
                        drain["bytes_read"] += len(chunk)
                        capture["stdout_base64"] = base64.b64encode(output).decode()
                        self._record(inner, evidence_path, {"id": "login-pty-exception-trailing", "offset": offset, "size": len(chunk), "sha256": hashlib.sha256(chunk).hexdigest(), "bytes_base64": base64.b64encode(chunk).decode()})
                except BaseException as drain_error:
                    drain["read_error_type"] = type(drain_error).__name__
                    cleanup_errors.append("pty-stdout-drain-error")
                drain["elapsed_seconds"] = time.monotonic() - drain_started
                capture["pty_exception_drain"] = drain
                capture["stdout_base64"] = base64.b64encode(output).decode()
                try:
                    self._write_canonical(inner, evidence_path)
                except BaseException as save_error:
                    persistence_errors.append(type(save_error).__name__)
                    cleanup_errors.append("pty-drain-save")
            if slave is not None and not descriptor_state["slave_closed"]:
                try:
                    os.close(slave)
                    descriptor_state["slave_closed"] = True
                except OSError as cleanup_error:
                    cleanup_errors.append(type(cleanup_error).__name__)
            try:
                if process is not None and process.stderr is not None and not process.stderr.closed:
                    process.stderr.close()
                descriptor_state["stderr_pipe_closed"] = process is None or process.stderr is None or process.stderr.closed
            except OSError as cleanup_error:
                cleanup_errors.append(type(cleanup_error).__name__)
            if master is not None and not descriptor_state["master_closed"]:
                try:
                    os.close(master)
                    descriptor_state["master_closed"] = True
                except OSError as cleanup_error:
                    cleanup_errors.append(type(cleanup_error).__name__)
            capture["cleanup"] = {**descriptor_state, "reaped": None if process is None else process.returncode is not None, "errors": cleanup_errors}
            process_code = None if process is None else process.returncode
            capture["process_started"] = process is not None
            capture["reaped"] = None if process is None else process_code is not None
            capture["exit"] = process_code if process_code is not None and process_code >= 0 else None
            capture["signal"] = -process_code if process_code is not None and process_code < 0 else None
            capture["timed_out"] = timed_out
            capture["elapsed_seconds"] = time.monotonic() - start
            capture["completed_monotonic"] = time.monotonic()
            capture["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            capture["stdout_base64"] = base64.b64encode(output).decode()
            capture["stderr_base64"] = base64.b64encode(stderr).decode()
            capture["input_events"] = input_events
            capture["fallback_actions"] = fallback_actions
            capture["stage"] = "cleanup-complete"
            capture["persistence_errors"] = persistence_errors
            try:
                self._write_canonical(inner, evidence_path)
            except BaseException as save_error:
                persistence_errors.append(type(save_error).__name__)
                cleanup_errors.append("canonical-save")
            if (cleanup_errors or persistence_errors) and not original_failure:
                raise self.failureException("PTY cleanup failed")
        if result is None:
            raise self.failureException("PTY result unavailable")
        self._record_process(inner, evidence_path, "login-pty", argv, result, env)
        return result

    def _observe_switch(self, inner, oracles, evidence_path):
        observation = "06"
        case_root, config_root, env = self._case(inner, observation)
        prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        port, reservation = self._reserve_port()
        with self._service_case(inner, evidence_path, prefix, env, config_root, "service-local.json", port, reservation) as url:
            ids = self._prepare_accounts(inner, evidence_path, url)
            ids["b"] = self._seed_account(inner, evidence_path, url, self._params(inner), "owned-auth", "owned-key-b", "Owned B")
            self.assertNotIn(ids["b"], (ids["a"], ids["u"]), "new B ID is distinct")
            credential_path = urllib.parse.quote(ids["a"], safe="")
            self._http(inner, evidence_path, url, "POST", f"/api/credential/{credential_path}/activate?{self._params(inner)}", {}, "activate-A")
            self._assert_http_state(inner, evidence_path, url, ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}, {"type": "credential", "id": ids["b"], "label": "Owned B", "method": "key"}])
            argv = prefix + ["auth", "switch", "owned-auth", ids["b"]]
            result = inner._run(argv, cwd=inner.bootstrap, timeout=30, extra_env=env)
            self._record_process(inner, evidence_path, "switch", argv, result, env)
            self._record_observation(inner, evidence_path, observation, "AUTHR03", {"result": result, "bound_ids": ids})
            self._assert_http_state(inner, evidence_path, url, ids, [{"type": "credential", "id": ids["b"], "label": "Owned B", "method": "key"}, {"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])
            self._assert_process(result, oracles["switch"]["exit"])
            self.assertEqual(result["stdout"], oracles["switch"]["stdout"], "switch stdout")
            self.assertEqual(result["stderr"], oracles["switch"]["stderr"], "switch stderr")

    def _observe_logout(self, inner, oracles, evidence_path):
        observation = "07"
        case_root, config_root, env = self._case(inner, observation)
        prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        port, reservation = self._reserve_port()
        with self._service_case(inner, evidence_path, prefix, env, config_root, "service-local.json", port, reservation) as url:
            ids = self._prepare_accounts(inner, evidence_path, url)
            argv = prefix + ["auth", "logout", "owned-auth", ids["a"]]
            result = inner._run(argv, cwd=inner.bootstrap, timeout=30, extra_env=env)
            self._record_process(inner, evidence_path, "logout", argv, result, env)
            self._record_observation(inner, evidence_path, observation, "AUTHR03", {"result": result, "bound_ids": ids})
            self._assert_http_state(inner, evidence_path, url, ids, [])
            self._assert_process(result, oracles["logout"]["exit"])
            self.assertEqual(result["stdout"], oracles["logout"]["stdout"], "logout stdout")
            self.assertEqual(result["stderr"], oracles["logout"]["stderr"], "logout stderr")

    def _observe_config_root(self, inner, evidence_path, index, logical_root):
        observation = f"{index:02d}"
        config_name = "config" if index == 8 else "custom-config"
        _, config_root, env = self._case(inner, observation, config_name)
        filename = "service-local.json"
        prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        port, reservation = self._reserve_port()
        with self._service_case(inner, evidence_path, prefix, env, config_root, filename, port, reservation) as url:
            ids = self._prepare_accounts(inner, evidence_path, url)
            argv = prefix + ["auth", "list", "--format", "json"]
            result = inner._run(argv, cwd=inner.bootstrap, timeout=30, extra_env=env)
            self._record_process(inner, evidence_path, "config-root-list", argv, result, env)
            self._record_observation(inner, evidence_path, observation, "AUTHR04", {"logical_root": logical_root, "actual_root": str(config_root), "result": result})
            self._assert_http_state(inner, evidence_path, url, ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])
            self._assert_process(result, 0)
            self.assertEqual(result["stderr"], "", "config root list stderr")
            self._assert_list(result["stdout"], ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])

    def _observe_channel(self, inner, evidence_path, index, artifact):
        observation = f"{index:02d}"
        case_root, config_root, env = self._case(inner, observation)
        binary = Path(artifact["path"])
        prefix = [str(binary)]
        names = {"latest": "service.json", "dev": "service.json", "beta": "service.json", "next": "service.json", "local": "service-local.json", "prod": "service-prod.json", "feature/a": "service-feature-a.json", "feature?a": "service-feature-a.json"}
        port, reservation = self._reserve_port()
        with self._service_case(inner, evidence_path, prefix, env, config_root, names[artifact["channel"]], port, reservation) as url:
            ids = self._prepare_accounts(inner, evidence_path, url)
            argv = prefix + ["auth", "list", "--format", "json"]
            result = inner._run(argv, cwd=inner.bootstrap, timeout=30, extra_env=env)
            self._record_process(inner, evidence_path, "compiled-channel-list", argv, result, env)
            self._record_observation(inner, evidence_path, observation, "AUTHR04", {"channel": artifact["channel"], "version": artifact["version"], "binary": str(binary), "result": result})
            self._assert_http_state(inner, evidence_path, url, ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])
            self._assert_process(result, 0)
            self.assertEqual(result["stderr"], "", "compiled channel list stderr")
            self._assert_list(result["stdout"], ids, [{"type": "credential", "id": ids["a"], "label": "Owned A", "method": "key"}])
