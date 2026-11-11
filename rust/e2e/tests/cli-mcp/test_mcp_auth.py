"""Public black-box coverage for the MCP OAuth CLI flow."""

from __future__ import annotations

import base64
import hashlib
import http.client
import ipaddress
import json
import os
import os
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from fixture_mcp_oauth import start as start_fixture


INSTRUCTIONS = b"Authorize owned in your browser. This window will close automatically.\n"
SUCCESS = b"Authenticated with owned\n"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class MCPAuthPublicTests(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        self.temp = Path(tempfile.mkdtemp(prefix="mcp-auth-"))
        self.artifact_dir = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"])
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        self.run_id = f"mcp-auth-{self._testMethodName}-{os.getpid()}-{time.time_ns()}"
        self.private_dir = self.artifact_dir / (self.run_id + "-private")
        self.private_dir.mkdir(mode=0o700)
        self.public_path = self.artifact_dir / (self.run_id + ".json")
        self.env = self._clean_environment()
        self.p = json.loads(self.env["ROOT_TUI_COMMAND_JSON"])
        self.preflight = json.loads(self.env["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        self.service_running = False
        self.fixture = None
        self.client_process = None
        self.callback = None
        self.public = {
            "test": self._testMethodName,
            "runtime": {
                "environment": {
                    key: self.env[key] for key in (
                        "OPENCODE_TEST_HOME", "OPENCODE_CONFIG_DIR", "XDG_CONFIG_HOME",
                        "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR",
                        "LANG", "LC_ALL", "TZ", "OPENCODE_DISABLE_AUTOUPDATE",
                        "OPENCODE_DISABLE_MODELS_FETCH", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL",
                    )
                }
            },
            "commands": [],
            "http": [],
            "fixture": [],
            "readbacks": [],
            "callback": [],
            "cleanup": {},
        }
        self.addCleanup(self._cleanup)
        self._prepare_cwd()
        self._run_preflight()
        self.fixture = start_fixture(self._fixture_mode())
        self._configure_service()

    def _fixture_mode(self) -> str:
        return {"test_accept_persist": "accept", "test_reject": "reject", "test_pending_sigint": "pending"}[self._testMethodName]

    def _clean_environment(self) -> dict[str, str]:
        env = {key: os.environ[key] for key in ("HOME", "PATH") if key in os.environ}
        for key in ("ROOT_TUI_COMMAND_JSON", "ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON", "ROOT_TUI_SOURCE_RUNTIME_JSON", "ROOT_TUI_ARTIFACT_DIR", "OPENCODE_BUN"):
            env[key] = os.environ[key]
        roots = self.temp / "state"
        for key, name in (
            ("OPENCODE_TEST_HOME", "home"),
            ("OPENCODE_CONFIG_DIR", "config"),
            ("XDG_CONFIG_HOME", "xdg-config"),
            ("XDG_DATA_HOME", "xdg-data"),
            ("XDG_STATE_HOME", "xdg-state"),
            ("XDG_CACHE_HOME", "xdg-cache"),
            ("TMPDIR", "tmp"),
        ):
            path = roots / name
            path.mkdir(parents=True, exist_ok=True)
            env[key] = str(path)
        env.update({
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TZ": "UTC",
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
        })
        return env

    def _prepare_cwd(self) -> None:
        runtime = json.loads(self.env["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        self.public["runtime"].update({
            "bunfig_sha256": runtime["bunfig_sha256"],
            "tsconfig_sha256": runtime["tsconfig_sha256"],
        })
        for name, key in (("bunfig.toml", "bunfig_path"), ("tsconfig.json", "tsconfig_path")):
            source = Path(runtime[key])
            content = source.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            expected = runtime["bunfig_sha256" if name == "bunfig.toml" else "tsconfig_sha256"]
            if digest != expected:
                raise AssertionError(f"provided {name} hash does not match its public runtime manifest")
            (self.temp / name).write_bytes(content)
        (self.temp / "node_modules").symlink_to(runtime["node_modules_path"], target_is_directory=True)
        self.cwd = self.temp

    def _run_preflight(self) -> None:
        result = self._preflight_command("source_status_preflight", self.preflight)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"stopped\n")
        self.assertEqual(result.stderr, b"")
        version_argv = self.p + ["--version"]
        result = self._preflight_command("version_preflight", version_argv)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"opencode vlocal\n")
        self.assertEqual(result.stderr, b"")

    def _run_capture(self, argv: list[str], timeout: float) -> tuple[subprocess.CompletedProcess, bool, bool]:
        process = subprocess.Popen(argv, cwd=self.cwd, env=self.env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
            timed_out = False
            forced_kill = False
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                process.kill()
            except ProcessLookupError:
                pass
            stdout, stderr = process.communicate(timeout=2)
            forced_kill = process.returncode == -signal.SIGKILL
        return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr), timed_out, forced_kill

    def _preflight_command(self, name: str, argv: list[str], timeout: float = 90) -> subprocess.CompletedProcess:
        started = time.monotonic()
        try:
            result, timed_out, forced_kill = self._run_capture(argv, timeout)
        except OSError as error:
            self._private_file(name + ".stdout", b"")
            self._private_file(name + ".stderr", b"")
            self._failure_evidence("process_not_started", name, started, error, argv=argv)
            raise
        self._command_record(name, argv, result, timeout, started, timed_out, forced_kill)
        if timed_out:
            raise AssertionError(f"{name} exceeded its public {timeout}s deadline")
        return result

    def _command(self, name: str, args: list[str], timeout: float = 90) -> subprocess.CompletedProcess:
        started = time.monotonic()
        argv = self.p + args
        try:
            result, timed_out, forced_kill = self._run_capture(argv, timeout)
        except OSError as error:
            self._private_file(name + ".stdout", b"")
            self._private_file(name + ".stderr", b"")
            self._failure_evidence("process_not_started", name, started, error, argv=argv)
            raise
        self._command_record(name, argv, result, timeout, started, timed_out, forced_kill)
        if timed_out:
            raise AssertionError(f"{name} exceeded its public {timeout}s deadline")
        return result

    def _command_record(self, name: str, argv: list[str], result: subprocess.CompletedProcess, timeout: float,
                        started: float | None = None, timed_out: bool = False, forced_kill: bool = False) -> None:
        self.public["commands"].append({
            "name": name,
            "argv": argv,
            "cwd": str(self.cwd),
            "timeout_seconds": timeout,
            "started_monotonic": round(started, 6) if started is not None else None,
            "duration_seconds": round(time.monotonic() - started, 3) if started is not None else None,
            "exit_code": result.returncode if result.returncode >= 0 else None,
            "signal": -result.returncode if result.returncode < 0 else None,
            "timed_out": timed_out,
            "fallback_termination": forced_kill,
            "termination": "forced_kill" if forced_kill else "timeout_process_exited" if timed_out else "normal_completion",
            "reaped": result.returncode is not None,
            "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
            "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
        })
        self._private_file(name + ".stdout", result.stdout)
        self._private_file(name + ".stderr", result.stderr)
        self._write_public()

    def _write_public(self) -> None:
        temporary = self.public_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(self.public, indent=2, sort_keys=True) + "\n")
        temporary.chmod(0o600)
        os.replace(temporary, self.public_path)

    def _private_file(self, name: str, content: bytes) -> None:
        path = self.private_dir / name
        path.write_bytes(content)
        path.chmod(0o600)

    def _failure_evidence(self, classification: str, operation: str, started: float, error: BaseException, **details: object) -> None:
        self.public.setdefault("failures", []).append({
            "classification": classification,
            "operation": operation,
            "error_type": type(error).__name__,
            "started_monotonic": round(started, 6),
            "duration_seconds": round(time.monotonic() - started, 3),
            **details,
        })
        try:
            self._write_public()
        except Exception as artifact_error:
            self.public["artifact_write_error"] = type(artifact_error).__name__

    def _http_failure(self, path: str, started: float, error: BaseException, classification: str,
                      status: int | None = None, headers: bytes = b"", body: bytes = b"") -> None:
        response_id = f"http-{len(self.public['http']) + 1:03d}"
        self._private_file(response_id + ".headers", headers)
        self._private_file(response_id + ".body", body)
        self.public["http"].append({
            "path": path, "status": status, "classification": classification,
            "body_sha256": hashlib.sha256(body).hexdigest(), "body_bytes": len(body),
            "started_monotonic": round(started, 6),
            "duration_seconds": round(time.monotonic() - started, 3),
        })
        self._failure_evidence(classification, path, started, error, status=status, body_bytes=len(body))

    def _configure_service(self) -> None:
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        self.assertGreaterEqual(port, 1)
        self.assertLessEqual(port, 65535)
        for name, args in (
            ("service_set_hostname", ["service", "set", "hostname", "127.0.0.1"]),
            ("service_set_port", ["service", "set", "port", str(port)]),
            ("service_set_password", ["service", "set", "password", "SYNTHETIC"]),
        ):
            result = self._command(name, args)
            self.assertEqual(result.returncode, 0)
        config_dir = Path(self.env["OPENCODE_CONFIG_DIR"])
        config_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = config_dir / "opencode.json"
        config = {
            "mcp": {
                "servers": {
                    "owned": {
                        "type": "remote",
                        "url": "ORIGIN/mcp",
                        "disabled": True,
                        "oauth": {
                            "client_id": "MCPAUTH_CLIENT",
                            "auth_server_metadata_url": "ORIGIN/metadata",
                        },
                    }
                }
            }
        }
        config_text = json.dumps(config, separators=(",", ":")).replace("ORIGIN", self.fixture.origin)
        self.config_path.write_text(config_text + "\n")
        self.config_before = self.config_path.read_bytes()
        self.config_hash = hashlib.sha256(self.config_before).hexdigest()
        self.public["runtime"]["config_sha256_before"] = self.config_hash
        self.service_running = True
        result = self._command("service_start", ["service", "start"])
        self.assertEqual(result.returncode, 0)
        self._discover_service()
        self._info()

    def _discover_service(self) -> None:
        status = self._command("service_status", ["service", "status"])
        self.assertEqual(status.returncode, 0)
        self.assertTrue(status.stdout.endswith(b"\n"))
        self.assertFalse(status.stdout.endswith(b"\n\n"))
        status_url = status.stdout[:-1].decode()
        parsed = urlsplit(status_url)
        self.assertEqual(parsed.scheme, "http")
        self.assertIsNotNone(parsed.hostname)
        self.assertTrue(parsed.hostname == "localhost" or ipaddress.ip_address(parsed.hostname).is_loopback)
        self.assertIsNotNone(parsed.port)
        self.assertGreaterEqual(parsed.port, 1)
        self.assertLessEqual(parsed.port, 65535)
        self.assertIn(parsed.path, {"", "/"})
        self.assertFalse(parsed.query or parsed.fragment or parsed.username or parsed.password)
        self.service_url = f"http://{parsed.netloc}/"
        self.public["runtime"]["service_url"] = self.service_url
        password = self._command("service_get_password", ["service", "get", "password"])
        self.assertEqual(password.returncode, 0)
        self.assertTrue(password.stdout.endswith(b"\n"))
        self.assertFalse(password.stdout.endswith(b"\n\n"))
        self.password = password.stdout[:-1].decode()
        self.assertTrue(self.password)
        self._private_file("service-password", password.stdout)

    def _basic_headers(self) -> dict[str, str]:
        encoded = base64.b64encode(("opencode:" + self.password).encode()).decode()
        return {"Authorization": "Basic " + encoded, "Accept": "application/json"}

    def _api(self, path: str, query: str, retry_startup: bool = False) -> dict:
        url = self.service_url.rstrip("/") + path + ("?" + query if query else "")
        attempts = 5 if retry_startup else 1
        for attempt in range(attempts):
            request_started = time.monotonic()
            status = None
            headers = b""
            request = Request(url, headers=self._basic_headers())
            try:
                with urlopen(request, timeout=10) as response:
                    status = response.status
                    headers = response.headers.as_bytes()
                    try:
                        body = response.read()
                    except http.client.IncompleteRead as error:
                        body = error.partial
                        self._private_file(f"http-{len(self.public['http']) + 1:03d}.headers", headers)
                        self._private_file(f"http-{len(self.public['http']) + 1:03d}.body", body)
                        self.public["http"].append({
                            "path": path, "status": status, "classification": "partial_response_received",
                            "read_error": type(error).__name__,
                            "body_sha256": hashlib.sha256(body).hexdigest(), "body_bytes": len(body),
                            "attempt": attempt + 1, "started_monotonic": round(request_started, 6),
                            "duration_seconds": round(time.monotonic() - request_started, 3),
                        })
                        self._failure_evidence("partial_response_received", path, request_started, error,
                                               status=status, body_bytes=len(body), attempt=attempt + 1)
                        raise AssertionError(f"public API {path} returned a partial response") from error
            except HTTPError as response:
                status = response.code
                headers = response.headers.as_bytes()
                try:
                    body = response.read()
                except http.client.IncompleteRead as error:
                    body = error.partial
                    self._private_file(f"http-{len(self.public['http']) + 1:03d}.headers", headers)
                    self._private_file(f"http-{len(self.public['http']) + 1:03d}.body", body)
                    self.public["http"].append({
                        "path": path, "status": status, "classification": "partial_response_received",
                        "read_error": type(error).__name__,
                        "body_sha256": hashlib.sha256(body).hexdigest(), "body_bytes": len(body),
                        "attempt": attempt + 1, "started_monotonic": round(request_started, 6),
                        "duration_seconds": round(time.monotonic() - request_started, 3),
                    })
                    self._failure_evidence("partial_response_received", path, request_started, error,
                                           status=status, body_bytes=len(body), attempt=attempt + 1)
                    raise AssertionError(f"public API {path} returned a partial response") from error
                except OSError as error:
                    self._http_failure(path, request_started, error, "response_unavailable", status, headers)
                    self.public["http"][-1]["attempt"] = attempt + 1
                    self._write_public()
                    raise
            except (URLError, OSError) as error:
                self._http_failure(path, request_started, error, "response_unavailable", status, headers)
                self.public["http"][-1]["attempt"] = attempt + 1
                self._write_public()
                raise
            response_id = f"http-{len(self.public['http']) + 1:03d}"
            self._private_file(response_id + ".headers", headers)
            self._private_file(response_id + ".body", body)
            record = {
                "path": path, "status": status, "body_sha256": hashlib.sha256(body).hexdigest(),
                "body_bytes": len(body), "attempt": attempt + 1,
                "started_monotonic": round(request_started, 6),
                "duration_seconds": round(time.monotonic() - request_started, 3),
            }
            self.public["http"].append(record)
            self._write_public()
            if status == 503 and retry_startup:
                try:
                    response_json = json.loads(body)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise AssertionError("activation returned a malformed 503 body")
                if not isinstance(response_json, dict) or response_json.get("code") not in {"service_starting", "service_stopping"}:
                    raise AssertionError("activation returned an unapproved 503 code")
                if attempt + 1 < attempts:
                    time.sleep(0.2)
                    continue
            if status < 200 or status >= 300:
                raise AssertionError(f"public API {path} returned HTTP {status}")
            parsed = json.loads(body)
            if not isinstance(parsed, dict):
                raise AssertionError(f"public API {path} did not return an object")
            return parsed
        raise AssertionError("activation did not become ready after five permitted retries")

    def _location_query(self) -> str:
        return urlencode({"location[directory]": str(self.cwd)})

    def _activate_and_read(self) -> dict:
        query = self._location_query()
        activation = self._api("/api/integration", query, retry_startup=True)
        mcp = self._api("/api/mcp", query)
        servers = mcp.get("data")
        self.assertIsInstance(servers, list)
        owned = next((item for item in servers if isinstance(item, dict) and item.get("name") == "owned"), None)
        self.assertIsNotNone(owned)
        integration_id = owned.get("integrationID")
        self.assertIsInstance(integration_id, str)
        detail = self._api("/api/integration/" + quote(integration_id, safe=""), query)
        body = detail.get("data")
        self.assertIsInstance(body, dict)
        methods = body.get("methods")
        self.assertIsInstance(methods, list)
        method = next((item for item in methods if isinstance(item, dict) and item.get("type") == "oauth" and item.get("label") == "owned"), None)
        self.assertIsNotNone(method)
        self.assertTrue(method.get("id"))
        connections = body.get("connections")
        self.assertIsInstance(connections, list)
        self.public["readbacks"].append({
            "activation_location": activation.get("location"),
            "mcp_owned": {"name": owned.get("name"), "integrationID": integration_id},
            "oauth_method": {"id": "<OPAQUE>", "type": method.get("type"), "label": method.get("label")},
            "connections": [self._connection_summary(item) for item in connections if isinstance(item, dict)],
        })
        self._write_public()
        return {"integration_id": integration_id, "detail": body, "method": method, "connections": connections}

    @staticmethod
    def _connection_summary(item: dict) -> dict:
        return {
            "type": item.get("type"),
            "id": "<OPAQUE>" if item.get("id") else None,
            "id_sha256": hashlib.sha256(str(item.get("id")).encode()).hexdigest() if item.get("id") else None,
            "label": item.get("label"),
            "method": item.get("method"),
        }

    def _info(self) -> dict:
        info = self._api("/api/info", "")
        self.public["readbacks"].append({
            "info": {key: info.get(key) for key in ("pid", "version", "url", "urls") if key in info}
        })
        self._write_public()
        return info

    def _start_auth(self) -> tuple[subprocess.Popen, bytes, str]:
        import select
        self.client_started = time.monotonic()
        auth_record = {
            "name": "mcp_auth_owned",
            "argv": self.p + ["mcp", "auth", "owned"],
            "cwd": str(self.cwd),
            "started_monotonic": round(self.client_started, 6),
        }
        self.public["commands"].append(auth_record)
        self._write_public()
        try:
            process = subprocess.Popen(self.p + ["mcp", "auth", "owned"], cwd=self.cwd, env=self.env,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        except OSError as error:
            self._private_file("mcp-auth.stdout", b"")
            self._private_file("mcp-auth.stderr", b"")
            auth_record.update({"classification": "process_not_started", "reaped": False,
                                "duration_seconds": round(time.monotonic() - self.client_started, 3)})
            self._failure_evidence("process_not_started", "mcp_auth_owned", self.client_started, error,
                                   argv=self.p + ["mcp", "auth", "owned"])
            raise
        self.client_process = process
        assert process.stdout is not None
        lines: list[bytes] = []
        partial = bytearray()
        deadline = self.client_started + 90
        try:
            while len(lines) < 2 and time.monotonic() < deadline:
                ready, _, _ = select.select([process.stdout], [], [], max(0, deadline - time.monotonic()))
                if not ready:
                    break
                chunk = os.read(process.stdout.fileno(), 1)
                if not chunk:
                    break
                partial.extend(chunk)
                if chunk == b"\n":
                    lines.append(bytes(partial))
                    partial.clear()
        except OSError as error:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            tail_out, stderr = process.communicate(timeout=2)
            forced_kill = process.returncode == -signal.SIGKILL
            captured = b"".join(lines) + bytes(partial) + tail_out
            self._private_file("mcp-auth.stdout", captured)
            self._private_file("mcp-auth.stderr", stderr)
            auth_record.update({
                "classification": "partial_response_received" if captured else "response_unavailable",
                "read_error": type(error).__name__,
                "exit_code": process.returncode if process.returncode >= 0 else None,
                "signal": -process.returncode if process.returncode < 0 else None,
                "fallback_termination": forced_kill,
                "termination": "forced_kill" if forced_kill else "exited_after_read_error",
                "reaped": process.poll() is not None,
                "duration_seconds": round(time.monotonic() - self.client_started, 3),
                "stdout_sha256": hashlib.sha256(captured).hexdigest(),
                "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
            })
            self._failure_evidence("partial_response_received" if captured else "response_unavailable",
                                   "authorization_url_read", self.client_started, error,
                                   captured_bytes=len(captured), forced_kill=forced_kill)
            raise
        if len(lines) < 2:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            tail_out, stderr = process.communicate(timeout=2)
            forced_kill = process.returncode == -signal.SIGKILL
            captured = b"".join(lines) + bytes(partial) + tail_out
            timed_out = time.monotonic() >= deadline
            self._private_file("mcp-auth.stdout", captured)
            self._private_file("mcp-auth.stderr", stderr)
            auth_record.update({
                "classification": "partial_response_received" if captured else "response_unavailable",
                "timed_out": timed_out,
                "exit_code": process.returncode if process.returncode >= 0 else None,
                "signal": -process.returncode if process.returncode < 0 else None,
                "fallback_termination": forced_kill,
                "termination": "forced_kill" if forced_kill else "timeout_process_exited" if timed_out else "process_exited_without_url",
                "reaped": process.poll() is not None,
                "duration_seconds": round(time.monotonic() - self.client_started, 3),
                "stdout_sha256": hashlib.sha256(captured).hexdigest(),
                "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
            })
            self._write_public()
            raise AssertionError("CLI did not print the complete authorization URL within 90 seconds")
        auth_url = lines[1].decode().rstrip("\n")
        parsed = urlsplit(auth_url)
        auth_record.update({
            "authorization_url": "<REDACTED>",
            "authorization_url_sha256": hashlib.sha256(lines[1]).hexdigest(),
            "instructions_seen": lines[0] == INSTRUCTIONS,
        })
        self._private_file("authorization-url", lines[1])
        self._write_public()
        self.assertEqual(lines[0], INSTRUCTIONS)
        self.assertIn(parsed.scheme, {"http", "https"})
        self.assertEqual(f"{parsed.scheme}://{parsed.netloc}", self.fixture.origin)
        auth_query = parse_qs(parsed.query)
        redirect_uri = auth_query.get("redirect_uri", [""])[0]
        self.callback = urlsplit(redirect_uri)
        self.assertIn(self.callback.hostname, {"127.0.0.1", "localhost", "::1"})
        self.assertIsNotNone(self.callback.port)
        return process, b"".join(lines), auth_url

    def _drive_authorization(self, auth_url: str) -> None:
        opener = build_opener(NoRedirect)
        request = Request(auth_url)
        started = time.monotonic()
        try:
            response = opener.open(request, timeout=15)
        except HTTPError as response:
            status = response.code
            headers = response.headers.as_bytes()
            try:
                body = response.read()
            except http.client.IncompleteRead as error:
                self._http_failure("/authorize", started, error, "partial_response_received", status, headers, error.partial)
                raise
            except OSError as error:
                self._http_failure("/authorize", started, error, "response_unavailable", status, headers)
                raise
            self._private_file("authorize-response.headers", headers)
            self._private_file("authorize-response.body", body)
            location = response.headers.get("Location", "")
            response.close()
        except (URLError, OSError) as error:
            self._http_failure("/authorize", started, error, "response_unavailable")
            raise
        else:
            status = response.status
            headers = response.headers.as_bytes()
            try:
                body = response.read()
            except http.client.IncompleteRead as error:
                self._http_failure("/authorize", started, error, "partial_response_received", status, headers, error.partial)
                raise
            except OSError as error:
                self._http_failure("/authorize", started, error, "response_unavailable", status, headers)
                raise
            self._private_file("authorize-response.headers", headers)
            self._private_file("authorize-response.body", body)
            location = response.headers.get("Location", "")
            response.close()
        self.public["http"].append({
            "path": "/authorize", "status": status, "classification": "response_received",
            "body_sha256": hashlib.sha256(body).hexdigest(), "body_bytes": len(body),
            "started_monotonic": round(started, 6),
            "duration_seconds": round(time.monotonic() - started, 3),
        })
        self._write_public()
        self.assertEqual(status, 302)
        self.assertTrue(location)
        callback = urlsplit(location)
        callback_query = parse_qs(callback.query)
        authorization_query = parse_qs(urlsplit(auth_url).query)
        self.assertEqual(callback_query.get("state"), authorization_query.get("state"))
        if self._fixture_mode() == "accept":
            self.assertTrue(callback_query.get("code", [""])[0])
            self.assertNotIn("error", callback_query)
        else:
            self.assertEqual(callback_query.get("error"), ["access_denied"])
            self.assertEqual(callback_query.get("error_description"), ["MCPAUTH_REJECTED"])
        callback_started = time.monotonic()
        callback_status = None
        callback_headers = b""
        try:
            with urlopen(Request(location), timeout=15) as response:
                callback_status = response.status
                callback_headers = response.headers.as_bytes()
                try:
                    callback_body = response.read()
                except http.client.IncompleteRead as error:
                    self._http_failure("callback", callback_started, error, "partial_response_received",
                                       callback_status, callback_headers, error.partial)
                    raise
                self._private_file("callback-response.headers", callback_headers)
                self._private_file("callback-response.body", callback_body)
        except HTTPError as response:
            callback_status = response.code
            callback_headers = response.headers.as_bytes()
            try:
                callback_body = response.read()
            except http.client.IncompleteRead as error:
                self._http_failure("callback", callback_started, error, "partial_response_received",
                                   callback_status, callback_headers, error.partial)
                raise
            except OSError as error:
                self._http_failure("callback", callback_started, error, "response_unavailable",
                                   callback_status, callback_headers)
                raise
            self._private_file("callback-response.headers", callback_headers)
            self._private_file("callback-response.body", callback_body)
        except (URLError, OSError) as error:
            self._http_failure("callback", callback_started, error, "response_unavailable",
                               callback_status, callback_headers)
            raise
        self.public["http"].append({
            "path": "callback", "status": callback_status, "classification": "response_received",
            "body_sha256": hashlib.sha256(callback_body).hexdigest(), "body_bytes": len(callback_body),
            "started_monotonic": round(callback_started, 6),
            "duration_seconds": round(time.monotonic() - callback_started, 3),
        })
        self._write_public()
        self.assertEqual(callback_status, 200 if self._fixture_mode() == "accept" else 400)

    def _finish_process(self, process: subprocess.Popen, expected_code: int, expected_lines: list[bytes], stderr_empty: bool) -> tuple[bytes, bytes]:
        try:
            tail_out, stderr = process.communicate(timeout=15)
            timed_out = False
        except subprocess.TimeoutExpired:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            tail_out, stderr = process.communicate(timeout=2)
            forced_kill = process.returncode == -signal.SIGKILL
            timed_out = True
        else:
            forced_kill = False
        stdout = self._pending_stdout_prefix + tail_out
        self._private_file("mcp-auth.stdout", stdout)
        self._private_file("mcp-auth.stderr", stderr)
        actual_lines = stdout.splitlines(keepends=True)
        self.public["commands"][-1].update({
            "exit_code": process.returncode if process.returncode >= 0 else None,
            "signal": -process.returncode if process.returncode < 0 else None,
            "fallback_termination": forced_kill,
            "termination": "forced_kill" if forced_kill else "timeout_process_exited" if timed_out else "normal_completion",
            "timed_out": timed_out,
            "classification": "process_timeout" if timed_out else "process_completed",
            "reaped": process.poll() is not None,
            "duration_seconds": round(time.monotonic() - self.client_started, 3),
            "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
            "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
            "stdout_lines": ["<AUTHORIZATION_URL>" if line.startswith(b"http") else line.decode("utf-8", "replace").rstrip("\n") for line in actual_lines],
        })
        self._write_public()
        self.assertFalse(timed_out, "CLI did not complete within callback deadline")
        self.assertTrue(process.poll() is not None, "CLI process was not reaped")
        self.assertEqual(process.returncode, expected_code)
        self.assertEqual(actual_lines, expected_lines)
        if stderr_empty:
            self.assertEqual(stderr, b"")
        return stdout, stderr

    def _fixture_transcript(self) -> list[dict]:
        transcript = self.fixture.transcript()
        self.public["fixture"] = transcript
        self._write_public()
        return transcript

    def _callback_open(self) -> bool:
        if self.callback is None:
            return False
        parsed = self.callback
        if parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.port is None:
            return False
        family = socket.AF_INET6 if parsed.hostname == "::1" else socket.AF_INET
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            probe.settimeout(0.5)
            return probe.connect_ex((parsed.hostname, parsed.port)) == 0

    def _record_callback(self, label: str) -> bool:
        opened = self._callback_open()
        self.public["callback"].append({"observation": label, "open": opened, "timestamp_monotonic": round(time.monotonic(), 6)})
        self._write_public()
        return opened

    def _restart_service(self) -> dict:
        before = self._info()
        stop = self._command("service_stop_for_restart", ["service", "stop"])
        self.assertEqual(stop.returncode, 0)
        stopped = self._command("service_status_after_restart_stop", ["service", "status"])
        self.assertEqual(stopped.returncode, 0)
        self.assertEqual(stopped.stdout, b"stopped\n")
        self.assertEqual(stopped.stderr, b"")
        self.service_running = False
        self.service_running = True
        start = self._command("service_restart", ["service", "start"])
        self.assertEqual(start.returncode, 0)
        self._discover_service()
        after = self._info()
        before_pid = int(before.get("pid", 0))
        after_pid = int(after.get("pid", 0))
        self.assertGreater(before_pid, 0)
        self.assertGreater(after_pid, 0)
        self.assertNotEqual(before_pid, after_pid)
        self.public["readbacks"].append({
            "managed_restart": {
                "before": {key: before.get(key) for key in ("pid", "version", "url", "urls") if key in before},
                "after": {key: after.get(key) for key in ("pid", "version", "url", "urls") if key in after},
            }
        })
        return self._activate_and_read()

    def test_accept_persist(self) -> None:
        initial = self._activate_and_read()
        self.assertEqual(initial["connections"], [])
        process, prefix, auth_url = self._start_auth()
        self._pending_stdout_prefix = prefix
        self._drive_authorization(auth_url)
        self._finish_process(process, 0, [INSTRUCTIONS, self._private_file_bytes("authorization-url"), SUCCESS], True)
        connected = self._activate_and_read()
        credentials = [item for item in connected["connections"] if isinstance(item, dict) and item.get("type") == "credential" and item.get("method") == "oauth"]
        self.assertEqual(len(credentials), 1)
        credential = credentials[0]
        original_id = credential.get("id")
        self.assertTrue(original_id)
        self.assertFalse(self._record_callback("after_accept"))
        expected_transcript = [
            {"method": "POST", "path": "/mcp", "status": 401, "initialize_method": True},
            {"method": "GET", "path": "/metadata", "status": 200},
            {"method": "GET", "path": "/authorize", "status": 302, "client_id_valid": True, "response_type_valid": True, "state_present": True, "redirect_loopback": True, "pkce_s256_valid": True},
            {"method": "POST", "path": "/token", "status": 200, "grant_valid": True, "code_valid": True, "client_id_valid": True, "redirect_uri_valid": True, "verifier_matches_challenge": True},
        ]
        self.assertEqual(self._fixture_transcript(), expected_transcript)
        after_restart = self._restart_service()
        persisted = [item for item in after_restart["connections"] if isinstance(item, dict) and item.get("type") == "credential" and item.get("method") == "oauth"]
        self.assertEqual(len(persisted), 1)
        same = persisted[0]
        self.assertEqual(same.get("id"), original_id)
        self.assertEqual(self._fixture_transcript(), expected_transcript)
        self.public["readbacks"].append({"credential_persisted_after_restart": True,
                                          "credential_id_sha256": hashlib.sha256(str(original_id).encode()).hexdigest()})
        self.assertEqual(hashlib.sha256(self.config_path.read_bytes()).hexdigest(), self.config_hash)

    def test_reject(self) -> None:
        initial = self._activate_and_read()
        self.assertEqual(initial["connections"], [])
        process, prefix, auth_url = self._start_auth()
        self._pending_stdout_prefix = prefix
        self._drive_authorization(auth_url)
        stdout, stderr = self._finish_process(process, 1, [INSTRUCTIONS, self._private_file_bytes("authorization-url")], False)
        self.assertNotIn(SUCCESS, stdout)
        self.assertIn(b"Error: Authentication failed: MCPAUTH_REJECTED\n", stderr.splitlines(keepends=True))
        self.public["commands"][-1]["logical_error_line"] = "Error: Authentication failed: MCPAUTH_REJECTED"
        self._write_public()
        result = self._activate_and_read()
        self.assertEqual(result["connections"], [])
        self.assertFalse(self._record_callback("after_reject"))
        self.assertEqual(self._fixture_transcript(), [
            {"method": "POST", "path": "/mcp", "status": 401, "initialize_method": True},
            {"method": "GET", "path": "/metadata", "status": 200},
            {"method": "GET", "path": "/authorize", "status": 302, "client_id_valid": True, "response_type_valid": True, "state_present": True, "redirect_loopback": True, "pkce_s256_valid": True},
        ])
        self.assertEqual(hashlib.sha256(self.config_path.read_bytes()).hexdigest(), self.config_hash)

    def test_pending_sigint(self) -> None:
        initial = self._activate_and_read()
        self.assertEqual(initial["connections"], [])
        process, prefix, _auth_url = self._start_auth()
        self._pending_stdout_prefix = prefix
        signal_sent = False
        try:
            process.send_signal(signal.SIGINT)
            signal_sent = True
        except ProcessLookupError:
            pass
        timed_out = False
        try:
            tail_out, stderr = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                process.kill()
            except ProcessLookupError:
                pass
            tail_out, stderr = process.communicate(timeout=2)
            forced_kill = process.returncode == -signal.SIGKILL
        else:
            forced_kill = False
        stdout = prefix + tail_out
        self._private_file("mcp-auth.stdout", stdout)
        self._private_file("mcp-auth.stderr", stderr)
        self.public["commands"][-1].update({
            "sigint_sent": signal_sent,
            "exit_code": process.returncode if process.returncode >= 0 else None,
            "signal": -process.returncode if process.returncode < 0 else None,
            "fallback_termination": forced_kill,
            "termination": "forced_kill" if forced_kill else "timeout_process_exited" if timed_out else "normal_completion",
            "timed_out": timed_out,
            "classification": "process_timeout" if timed_out else "process_completed",
            "reaped": process.poll() is not None,
            "duration_seconds": round(time.monotonic() - self.client_started, 3),
            "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
            "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
            "stdout_lines": ["Authorize owned in your browser. This window will close automatically.", "<AUTHORIZATION_URL>"],
        })
        self._write_public()
        self.assertFalse(timed_out, "CLI did not exit within SIGINT deadline")
        self.assertTrue(process.poll() is not None, "CLI process was not reaped")
        self.assertEqual(process.returncode, 130)
        self.assertEqual(stdout.splitlines(keepends=True), [INSTRUCTIONS, self._private_file_bytes("authorization-url")])
        self.assertEqual(stderr, b"")
        self.assertTrue(self._record_callback("after_pending_sigint"))
        self.assertEqual(self._fixture_transcript(), [
            {"method": "POST", "path": "/mcp", "status": 401, "initialize_method": True},
            {"method": "GET", "path": "/metadata", "status": 200},
        ])
        result = self._activate_and_read()
        self.assertEqual(result["connections"], [])
        self.assertEqual(hashlib.sha256(self.config_path.read_bytes()).hexdigest(), self.config_hash)

    def _private_file_bytes(self, name: str) -> bytes:
        return (self.private_dir / name).read_bytes()

    def _cleanup(self) -> None:
        failures = []
        if self.fixture is not None:
            try:
                self.fixture.stop()
            except Exception as error:
                failures.append(f"fixture stop: {type(error).__name__}")
        if getattr(self, "client_process", None) is not None and self.client_process.poll() is None:
            try:
                try:
                    self.client_process.kill()
                except ProcessLookupError:
                    pass
                stdout, stderr = self.client_process.communicate(timeout=2)
                forced_kill = self.client_process.returncode == -signal.SIGKILL
                self._private_file("mcp-auth-cleanup.stdout", stdout)
                self._private_file("mcp-auth-cleanup.stderr", stderr)
                self.public["cleanup"]["client_termination"] = {
                    "fallback_termination": forced_kill,
                    "exit_code": self.client_process.returncode if self.client_process.returncode >= 0 else None,
                    "signal": -self.client_process.returncode if self.client_process.returncode < 0 else None,
                    "reaped": self.client_process.poll() is not None,
                }
                self._write_public()
            except Exception as error:
                failures.append(f"client cleanup: {type(error).__name__}")
        if getattr(self, "service_running", False):
            try:
                result = self._command("service_stop_cleanup", ["service", "stop"], timeout=10)
                stop_returned = time.monotonic()
                self.service_running = result.returncode != 0
                self.public["cleanup"]["stop_exit_code"] = result.returncode
                self.public["cleanup"]["stop_returned_monotonic"] = stop_returned
                if result.returncode != 0:
                    failures.append("service stop command failed")
            except Exception as error:
                stop_returned = time.monotonic()
                failures.append(f"service stop: {type(error).__name__}")
        else:
            stop_returned = time.monotonic()
        deadline = stop_returned + 10
        if getattr(self, "p", None) and hasattr(self, "cwd"):
            try:
                status = self._command("service_status_after_stop", ["service", "status"], timeout=max(0.1, deadline - time.monotonic()))
                self.public["cleanup"]["status_after_stop"] = {
                    "exit_code": status.returncode,
                    "stdout_sha256": hashlib.sha256(status.stdout).hexdigest(),
                    "stderr_sha256": hashlib.sha256(status.stderr).hexdigest(),
                    "timestamp_monotonic": round(time.monotonic(), 6),
                }
                self._private_file("service-status-after-stop.stdout", status.stdout)
                self._private_file("service-status-after-stop.stderr", status.stderr)
                if status.returncode != 0 or status.stdout != b"stopped\n" or status.stderr:
                    failures.append("service status did not report stopped cleanly")
            except Exception as error:
                failures.append(f"post-stop service status: {type(error).__name__}")
        elif getattr(self, "p", None):
            self.public["cleanup"]["status_after_stop"] = {"classification": "not_attempted_no_owned_cwd"}
        if self.callback is not None:
            try:
                closed = False
                while time.monotonic() < deadline:
                    if not self._callback_open():
                        closed = True
                        break
                    time.sleep(0.05)
                self.public["cleanup"]["callback_closed"] = closed
                self.public["cleanup"]["post_stop_deadline_seconds"] = 10
                self.public["cleanup"]["callback_checked_monotonic"] = round(time.monotonic(), 6)
                if not closed:
                    failures.append("callback listener remained open after service stop")
            except Exception as error:
                failures.append(f"post-stop callback check: {type(error).__name__}")
        config_path = getattr(self, "config_path", None)
        try:
            if config_path is not None and config_path.exists():
                after_hash = hashlib.sha256(config_path.read_bytes()).hexdigest()
                self.public["cleanup"]["config_sha256_after"] = after_hash
                if hasattr(self, "config_hash") and after_hash != self.config_hash:
                    failures.append("owned config bytes changed during the scenario")
        except Exception as error:
            failures.append(f"owned config evidence: {type(error).__name__}")
        if self.fixture is not None:
            try:
                self.public["fixture"] = self.fixture.transcript()
            except Exception as error:
                failures.append(f"fixture evidence: {type(error).__name__}")
        self.public["cleanup"]["failures"] = failures
        try:
            self._write_public()
        except Exception as error:
            failures.append(f"public evidence write: {type(error).__name__}")
        finally:
            shutil.rmtree(self.temp, ignore_errors=True)
        if failures:
            raise AssertionError("cleanup evidence: " + "; ".join(failures))


if __name__ == "__main__":
    unittest.main(verbosity=2)
