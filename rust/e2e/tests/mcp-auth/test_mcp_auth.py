"""Public MCP remote OAuth authentication and protected transport checks."""

import base64
import hashlib
import hmac
import http.server
import json
import os
import queue
import secrets
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path


CLIENT_ID = "MCPAUTH_CLIENT"
AUTHORIZATION_CODE = "MCPAUTH_AUTHORIZATION_CODE"
MCP_SESSION_ID = "owned-echo-session"

class CaptureStream:
    def __init__(self, stream, parse_json=False):
        self.stream = stream
        self.parse_json = parse_json
        self.raw = bytearray()
        self.lock = threading.Lock()
        self.lines = queue.Queue()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        try:
            for line in self.stream:
                raw = line if isinstance(line, bytes) else line.encode()
                with self.lock:
                    self.raw.extend(raw)
                if self.parse_json:
                    try:
                        self.lines.put(json.loads(raw))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        self.lines.put({"event": "non-json-output"})
        finally:
            self.lines.put(None)

    def event(self, timeout=70):
        try:
            value = self.lines.get(timeout=timeout)
        except queue.Empty as error:
            raise AssertionError("product ready event did not arrive before deadline") from error
        if value is None:
            raise AssertionError("product output ended before ready")
        return value

    def bytes(self):
        with self.lock:
            return bytes(self.raw)


class OAuthMcpProvider(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.access_token = secrets.token_urlsafe(32)
        self.authorization = None
        self.observations = {
            "metadata": 0,
            "authorizationChecks": [],
            "tokenChecks": [],
            "mcp": [],
            "deleteAuthorized": [],
        }
        super().__init__(("127.0.0.1", 0), OAuthMcpHandler)

    @property
    def base_url(self):
        return "http://127.0.0.1:" + str(self.server_address[1])

    @property
    def mcp_url(self):
        return self.base_url + "/mcp"


class OAuthMcpHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def send_json(self, status, value, extra_headers=None):
        payload = json.dumps(value, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for name, header in (extra_headers or {}).items():
            self.send_header(name, header)
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()

    def send_empty(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path == "/metadata":
            with self.server.lock:
                self.server.observations["metadata"] += 1
            self.send_json(200, {
                "issuer": self.server.base_url,
                "authorization_endpoint": self.server.base_url + "/authorize",
                "token_endpoint": self.server.base_url + "/token",
                "response_types_supported": ["code"],
                "grant_types_supported": ["authorization_code"],
                "token_endpoint_auth_methods_supported": ["none"],
                "code_challenge_methods_supported": ["S256"],
            })
            return
        if self.path.startswith("/authorize?") or self.path == "/authorize":
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            redirect_uri = query.get("redirect_uri", [""])[0]
            redirect = urllib.parse.urlsplit(redirect_uri)
            resource = query.get("resource", [""])[0]
            challenge = query.get("code_challenge", [""])[0]
            state = query.get("state", [""])[0]
            checks = {
                "clientID": query.get("client_id", [""])[0] == CLIENT_ID,
                "responseType": query.get("response_type", [""])[0] == "code",
                "statePresent": bool(state),
                "loopbackCallback": redirect.scheme == "http"
                and redirect.hostname in ("127.0.0.1", "localhost")
                and bool(redirect.port) and redirect.path == "/callback",
                "resource": hmac.compare_digest(resource, self.server.mcp_url),
                "pkce": query.get("code_challenge_method", [""])[0] == "S256" and bool(challenge),
            }
            with self.server.lock:
                self.server.authorization = {
                    "redirectURI": redirect_uri,
                    "state": state,
                    "challenge": challenge,
                    "resource": resource,
                }
                self.server.observations["authorizationChecks"].append(checks)
            location_query = urllib.parse.urlencode({"code": AUTHORIZATION_CODE, "state": state})
            location = redirect_uri + ("&" if redirect.query else "?") + location_query
            self.send_response(302)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if urllib.parse.urlsplit(self.path).path == "/mcp":
            self.send_empty(405)
            with self.server.lock:
                self.server.observations["mcp"].append({"method": "GET", "status": 405})
            return
        self.send_empty(404)

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        body_bytes = self.rfile.read(size)
        if self.path == "/token":
            form = urllib.parse.parse_qs(body_bytes.decode("utf-8"))
            authorization = self.server.authorization or {}
            verifier = form.get("code_verifier", [""])[0]
            verifier_challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()) \
                .rstrip(b"=").decode("ascii")
            checks = {
                "grantType": form.get("grant_type", [""])[0] == "authorization_code",
                "code": hmac.compare_digest(form.get("code", [""])[0], AUTHORIZATION_CODE),
                "clientID": form.get("client_id", [""])[0] == CLIENT_ID,
                "redirectURI": hmac.compare_digest(form.get("redirect_uri", [""])[0],
                                                     authorization.get("redirectURI", "")),
                "pkce": hmac.compare_digest(verifier_challenge, authorization.get("challenge", "")),
            }
            with self.server.lock:
                self.server.observations["tokenChecks"].append(checks)
            self.send_json(200, {"access_token": self.server.access_token, "token_type": "Bearer"})
            return
        if self.path == "/mcp":
            authorized = self.has_bearer()
            try:
                request = json.loads(body_bytes) if body_bytes else {}
            except json.JSONDecodeError:
                request = {}
            method = request.get("method")
            session_matches = (self.headers.get("Mcp-Session-Id", "") == MCP_SESSION_ID
                               if method != "initialize" else not self.headers.get("Mcp-Session-Id"))
            with self.server.lock:
                self.server.observations["mcp"].append({"method": method, "authorized": authorized,
                                                         "sessionMatches": session_matches,
                                                         "challenge401": not authorized and method == "initialize"})
            if not authorized:
                self.send_response(401)
                self.send_header("WWW-Authenticate", "Bearer")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if method == "notifications/initialized":
                self.send_empty(202)
                return
            if method == "initialize":
                self.send_json(200, {
                    "jsonrpc": "2.0", "id": request.get("id"), "result": {
                        "protocolVersion": request.get("params", {}).get("protocolVersion", "2025-11-25"),
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "fixture-mcp-auth", "version": "1.0.0"},
                    },
                }, extra_headers={"Mcp-Session-Id": MCP_SESSION_ID})
                return
            if method == "tools/list":
                self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"),
                                     "result": {"tools": []}})
                return
            self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"),
                                 "error": {"code": -32601, "message": "Method not found"}})
            return
        self.send_empty(404)

    def do_DELETE(self):
        if self.path != "/mcp":
            self.send_empty(404)
            return
        authorized = self.has_bearer()
        session_matches = self.headers.get("Mcp-Session-Id", "") == MCP_SESSION_ID
        with self.server.lock:
            self.server.observations["deleteAuthorized"].append({
                "authorized": authorized, "sessionMatches": session_matches,
            })
        if not authorized:
            self.send_response(401)
            self.send_header("WWW-Authenticate", "Bearer")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if not session_matches:
            self.send_empty(400)
            return
        self.send_empty(200)

    def has_bearer(self):
        authorization = self.headers.get("Authorization", "")
        expected = "Bearer " + self.server.access_token
        return hmac.compare_digest(authorization, expected)


class McpAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-auth-")
        self.root = Path(self.temp.name).resolve()
        self.provider = OAuthMcpProvider()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.process = None
        self.stdout_capture = None
        self.stderr_capture = None
        self.output_captures = []
        self.api_bodies = []

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        for capture in (self.stdout_capture, self.stderr_capture):
            if capture is not None:
                capture.thread.join(timeout=2)
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def start_product(self, profile_name="oauth", policy_allow=None, project_config=None, config_content=None):
        profile_root = self.root / profile_name
        control = profile_root / "control"
        project = profile_root / "project"
        tmp = control / "tmp"
        home = control / "home"
        xdg = {name: control / name for name in ("xdg-config", "xdg-data", "xdg-cache", "xdg-state")}
        instructions = control / "instructions"
        for path in (control, project, tmp, home, *xdg.values(), instructions):
            path.mkdir(parents=True, exist_ok=True)
        if project_config is None:
            self.assertEqual(list(project.iterdir()), [], "OAuth project root must be empty")
        else:
            (project / "opencode.json").write_text(json.dumps(project_config), encoding="utf-8")
        self.assertEqual(list(instructions.iterdir()), [], "instruction-config must be empty")
        config = control / "config.json"
        config.write_text(json.dumps({
            "mcp": {"servers": {"echo": {
                "type": "remote", "url": self.provider.mcp_url,
                "protocol": "legacy", "codemode": False,
                "oauth": {"client_id": CLIENT_ID,
                          "auth_server_metadata_url": self.provider.base_url + "/metadata"},
            }}},
            "sandbox": {"enabled": True,
                        "network": {"tools": "none", "mcp": {"allow": ["echo"]}}},
        }), encoding="utf-8")
        policy = control / "policy.json"
        policy.write_text(json.dumps({"enabled": True,
                                      "allow": ["echo"] if policy_allow is None else policy_allow}),
                          encoding="utf-8")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            str(binary), "serve", "--port", "0", "--db", str(control / "server.sqlite"),
            "--directory", str(project), "--base-url", self.provider.base_url + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "read",
            "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(instructions), "--mcp-policy", str(policy),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home), "XDG_CONFIG_HOME": str(xdg["xdg-config"]),
            "XDG_DATA_HOME": str(xdg["xdg-data"]), "XDG_CACHE_HOME": str(xdg["xdg-cache"]),
            "XDG_STATE_HOME": str(xdg["xdg-state"]), "TMPDIR": str(tmp),
            "OPENCODE_CONFIG": str(config),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        if config_content is not None:
            env["OPENCODE_CONFIG_CONTENT"] = config_content
        self.process = subprocess.Popen(command, cwd=project, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.stdout_capture = CaptureStream(self.process.stdout, parse_json=True)
        self.stderr_capture = CaptureStream(self.process.stderr)
        self.output_captures.extend((self.stdout_capture, self.stderr_capture))
        ready = None
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            event = self.stdout_capture.event(timeout=max(0.01, deadline - time.monotonic()))
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and isinstance(ready.get("url"), str),
                        "serve ready event did not contain HTTP_BASE")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertIn(parsed.scheme, ("http", "https"))
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.project = project
        self.tmp = tmp
        self.profile_root = profile_root
        self.token = token
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
        return {"control": control, "project": project}

    def api_request(self, method, path, body=None, timeout=10):
        headers = {"Authorization": self.basic}
        payload = None
        if body is not None:
            payload = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.http_base + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                self.api_bodies.append(raw)
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            self.api_bodies.append(raw)
            return error.code, json.loads(raw) if raw else None

    def location_query(self):
        return urllib.parse.urlencode({"location[directory]": str(self.project)})

    def integration_data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def wait_discovery(self, timeout=10):
        deadline = time.monotonic() + timeout
        path = "/api/integration?" + self.location_query()
        while time.monotonic() < deadline:
            status, response = self.api_request("GET", path, timeout=max(0.1, deadline - time.monotonic()))
            self.assertEqual(status, 200, "public integration list request failed")
            data = self.integration_data(response)
            self.assertTrue(isinstance(data, list), "public integration list data is not a list")
            matches = [record for record in data
                       if isinstance(record, dict) and record.get("name") == "echo"
                       and record.get("metadata", {}).get("source") == "mcp"]
            if matches:
                self.assertEqual(len(matches), 1, "echo integration was not unique")
                return data, matches[0]
            time.sleep(0.03)
        self.fail("remote OAuth integration was not discovered before deadline")

    def check_safe_outputs(self):
        secrets_to_find = (AUTHORIZATION_CODE.encode(), self.provider.access_token.encode())
        api_output = b"\n".join(self.api_bodies)
        provider_output = json.dumps(self.provider.observations, separators=(",", ":")).encode()
        output = bytearray()
        for capture in self.output_captures:
            output.extend(capture.bytes())
        for secret_value in secrets_to_find:
            present = secret_value in output or secret_value in api_output or secret_value in provider_output
            self.assertFalse(present, "a public output channel exposed an OAuth secret")

    def provider_counts(self):
        with self.provider.lock:
            return {
                "metadata": self.provider.observations["metadata"],
                "mcp": len(self.provider.observations["mcp"]),
                "authorization": len(self.provider.observations["authorizationChecks"]),
                "token": len(self.provider.observations["tokenChecks"]),
            }

    def has_key(self, value, key):
        if isinstance(value, dict):
            return key in value or any(self.has_key(child, key) for child in value.values())
        if isinstance(value, list):
            return any(self.has_key(child, key) for child in value)
        return False

    def has_integration_connection(self, record):
        return isinstance(record, dict) and any(
            isinstance(connection, dict) and connection.get("type") == "credential"
            for connection in record.get("connections", [])
        )

    def bridge_profiles(self):
        if not self.tmp.is_dir():
            return []
        return [path for path in self.tmp.iterdir() if path.name.startswith("opencode-rust-bridge-")]

    def capture_bridge_profiles(self):
        profiles = self.bridge_profiles()
        self.assertTrue(profiles, "no bridge profile existed before native close")
        for path in profiles:
            self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
            self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
        return profiles

    def wait_bridge_profiles_removed(self, profiles, deadline):
        while time.monotonic() < deadline:
            if not self.bridge_profiles() and all(not profile.exists() for profile in profiles):
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profiles remained after native close")

    def close_product(self, timeout=10):
        profiles = self.capture_bridge_profiles()
        request = urllib.request.Request(self.http_base + "/experimental/m2/command",
                                         data=json.dumps({"id": "close", "op": "close"}).encode(),
                                         headers={"Authorization": "Bearer " + self.token,
                                                  "Content-Type": "application/json"}, method="POST")
        started = time.monotonic()
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            self.api_bodies.append(raw)
            result = json.loads(raw)
            self.assertEqual(response.status, 200)
        self.assertEqual(result, {"id": "close", "ok": True, "result": None})
        deadline = started + timeout
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "native close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0, "product exit status mismatch")
        self.stdout_capture.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.stderr_capture.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.stdout_capture.thread.is_alive(), "stdout capture did not reach EOF")
        self.assertFalse(self.stderr_capture.thread.is_alive(), "stderr capture did not reach EOF")
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None and not stream.closed:
                stream.close()
        self.wait_bridge_profiles_removed(profiles, deadline)
        self.assertLessEqual(time.monotonic() - started, timeout, "native close exceeded ten seconds")

    def test_oauth_discovery_callback_and_protected_mcp(self):
        self.start_product()
        _, record = self.wait_discovery()
        methods = record.get("methods", [])
        oauth_methods = [method for method in methods if isinstance(method, dict)
                         and method.get("type") == "oauth"]
        self.assertEqual(len(oauth_methods), 1, "discovered integration did not expose one OAuth method")
        integration_id = record.get("id", record.get("integrationID"))
        method_id = oauth_methods[0].get("id")
        self.assertTrue(isinstance(integration_id, str) and integration_id,
                        "discovered integration ID is missing")
        self.assertTrue(isinstance(method_id, str) and method_id, "discovered OAuth method ID is missing")
        self.assertEqual(method_id, integration_id, "OAuth method ID did not match its MCP integration ID")
        self.assertEqual(record.get("connections"), [], "discovered integration already had connections")

        status, mcp_before = self.api_request("GET", "/api/mcp?" + self.location_query())
        self.assertEqual(status, 200, "unauthenticated public MCP list failed")
        mcp_entries = self.integration_data(mcp_before)
        echo_entries = [entry for entry in mcp_entries if isinstance(entry, dict) and entry.get("name") == "echo"]
        self.assertEqual(len(echo_entries), 1, "unauthenticated MCP provider entry was not unique")
        self.assertEqual(echo_entries[0].get("status", {}).get("status"), "needs_auth")
        self.assertEqual(echo_entries[0].get("status", {}).get("error"), "Unauthorized")
        self.assertEqual(echo_entries[0].get("integrationID"), integration_id,
                         "MCP entry integration ID did not match the discovered integration")
        with self.provider.lock:
            self.assertTrue(any(not item.get("authorized") for item in self.provider.observations["mcp"]),
                            "provider did not observe the unauthenticated MCP probe")

        status, started = self.api_request(
            "POST", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "/connect/oauth?" + self.location_query(),
            {"methodID": method_id, "label": "MCP auth fixture"},
        )
        self.assertEqual(status, 200, "public OAuth connect start failed")
        attempt = self.integration_data(started)
        attempt_id = attempt.get("attemptID") if isinstance(attempt, dict) else None
        authorization_url = attempt.get("url") if isinstance(attempt, dict) else None
        self.assertTrue(isinstance(attempt_id, str) and attempt_id, "OAuth attempt ID is missing")
        self.assertTrue(isinstance(authorization_url, str) and authorization_url,
                        "OAuth authorization URL is missing")
        self.assertEqual(attempt.get("mode"), "auto")
        self.assertIs(attempt.get("paste"), True)
        self.assertEqual(attempt.get("instructions"),
                         "Authorize echo in your browser. This window will close automatically.")
        initial_time = attempt.get("time", {})
        created = self.parse_timestamp(initial_time.get("created"))
        expires = self.parse_timestamp(initial_time.get("expires"))
        self.assertIsNotNone(created)
        self.assertIsNotNone(expires)
        self.assertLess(created, expires)

        attempt_path = "/api/integration/" + urllib.parse.quote(integration_id, safe="") \
            + "/connect/oauth/" + urllib.parse.quote(attempt_id, safe="") + "?" + self.location_query()
        status, pending_response = self.api_request("GET", attempt_path)
        self.assertEqual(status, 200, "public OAuth attempt read failed")
        pending = self.integration_data(pending_response)
        self.assertEqual(pending.get("status"), "pending")
        self.assertEqual(pending.get("time"), initial_time, "OAuth attempt time changed before authorization")

        auth = urllib.parse.urlsplit(authorization_url)
        self.assertEqual(auth.scheme, "http", "authorization URL was not loopback HTTP")
        self.assertEqual(auth.hostname, "127.0.0.1", "authorization URL host was not the controlled loopback")
        self.assertEqual(auth.port, self.provider.server_address[1], "authorization URL port was not the provider")
        self.assertEqual(auth.path, "/authorize", "authorization URL path mismatch")
        authorization_query = urllib.parse.parse_qs(auth.query)
        opener = urllib.request.build_opener(NoRedirectHandler())
        try:
            with opener.open(authorization_url, timeout=5) as response:
                redirect_status = response.status
                redirect_location = response.headers.get("Location", "")
        except urllib.error.HTTPError as error:
            redirect_status = error.code
            redirect_location = error.headers.get("Location", "")
            error.close()
        self.assertEqual(redirect_status, 302, "controlled authorization endpoint did not redirect")
        callback = urllib.parse.urlsplit(redirect_location)
        self.assertEqual(callback.scheme, "http", "OAuth redirect was not loopback HTTP")
        self.assertIn(callback.hostname, ("127.0.0.1", "localhost"), "OAuth redirect left loopback")
        self.assertEqual(callback.path, "/callback", "OAuth redirect did not target the callback")
        callback_query = urllib.parse.parse_qs(callback.query)
        self.assertTrue(hmac.compare_digest(callback_query.get("code", [""])[0], AUTHORIZATION_CODE),
                        "callback authorization code did not match the controlled provider")
        self.assertTrue(hmac.compare_digest(callback_query.get("state", [""])[0],
                                             authorization_query.get("state", [""])[0]),
                        "OAuth callback state did not match the authorization request")
        with self.provider.lock:
            authorization_checks = list(self.provider.observations["authorizationChecks"])
        self.assertEqual(len(authorization_checks), 1, "provider authorization request was not unique")
        self.assertTrue(all(authorization_checks[0].values()),
                        "provider rejected OAuth client, callback, resource, state, or PKCE parameters")

        try:
            with urllib.request.urlopen(redirect_location, timeout=5) as response:
                landing_status = response.status
                landing_content_type = response.headers.get("Content-Type", "")
                landing_body = response.read()
        except Exception:
            self.fail("local OAuth callback did not return its landing page")
        self.assertEqual(landing_status, 200, "OAuth callback landing response status mismatch")
        self.assertIn("text/html", landing_content_type.lower(), "OAuth callback landing was not HTML")
        self.assertFalse(self.provider.access_token.encode() in landing_body,
                         "OAuth callback landing exposed the access token")

        deadline = time.monotonic() + 20
        completed = None
        while time.monotonic() < deadline:
            status, response = self.api_request("GET", attempt_path,
                                                timeout=max(0.1, deadline - time.monotonic()))
            self.assertEqual(status, 200, "OAuth completion polling failed")
            current = self.integration_data(response)
            self.assertEqual(current.get("time"), initial_time, "OAuth attempt time changed during completion")
            if current.get("status") == "complete":
                completed = current
                break
            self.assertEqual(current.get("status"), "pending", "OAuth attempt returned an unexpected status")
            time.sleep(0.05)
        self.assertTrue(isinstance(completed, dict), "OAuth attempt did not complete before test watchdog")

        connection_list_status, integration_list_response = self.api_request(
            "GET", "/api/integration?" + self.location_query(),
        )
        self.assertEqual(connection_list_status, 200)
        refreshed_integrations = self.integration_data(integration_list_response)
        refreshed = [entry for entry in refreshed_integrations if isinstance(entry, dict)
                     and entry.get("id", entry.get("integrationID")) == integration_id]
        self.assertEqual(len(refreshed), 1, "connected integration was not unique in public list")
        connection = refreshed[0].get("connections", [])
        self.assertEqual(len(connection), 1, "connected integration did not expose one credential")
        credential = connection[0]
        self.assertEqual(credential.get("type"), "credential")
        self.assertTrue(isinstance(credential.get("id"), str) and credential.get("id"))
        self.assertEqual(credential.get("label"), "MCP auth fixture")
        self.assertEqual(credential.get("method"), "oauth")
        status, integration_get_response = self.api_request(
            "GET", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "?" + self.location_query(),
        )
        self.assertEqual(status, 200, "public integration detail read failed")
        integration_detail = self.integration_data(integration_get_response)
        self.assertEqual(integration_detail.get("id", integration_detail.get("integrationID")), integration_id,
                         "integration detail ID did not match the discovered MCP integration")
        detail_connections = integration_detail.get("connections", []) if isinstance(integration_detail, dict) else []
        self.assertEqual(len(detail_connections), 1, "integration detail omitted the saved credential")
        self.assertEqual(detail_connections[0].get("id"), credential.get("id"),
                         "integration list and detail returned different credential IDs")
        self.assertEqual(detail_connections[0].get("type"), "credential")
        self.assertEqual(detail_connections[0].get("label"), "MCP auth fixture")
        self.assertEqual(detail_connections[0].get("method"), "oauth")
        status, repeated_detail_response = self.api_request(
            "GET", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "?" + self.location_query(),
        )
        self.assertEqual(status, 200, "repeated integration detail read failed")
        repeated_detail = self.integration_data(repeated_detail_response)
        self.assertEqual(repeated_detail.get("id", repeated_detail.get("integrationID")), integration_id,
                         "repeated integration detail returned a different ID")
        repeated_connections = repeated_detail.get("connections", [])
        self.assertEqual(len(repeated_connections), 1, "repeated GET created an extra credential connection")
        self.assertEqual(repeated_connections[0].get("id"), credential.get("id"),
                         "repeated GET changed the credential connection ID")

        status, mcp_after = self.api_request("GET", "/api/mcp?" + self.location_query())
        self.assertEqual(status, 200, "connected public MCP list failed")
        connected_entries = [entry for entry in self.integration_data(mcp_after)
                             if isinstance(entry, dict) and entry.get("name") == "echo"]
        self.assertEqual(len(connected_entries), 1, "connected MCP provider entry was not unique")
        self.assertEqual(connected_entries[0].get("status", {}).get("status"), "connected")
        self.assertEqual(connected_entries[0].get("integrationID"), integration_id,
                         "connected MCP entry integration ID did not match OAuth integration")

        callback_port = callback.port
        self.assertIsNotNone(callback_port)
        callback_open = False
        try:
            probe = socket.create_connection((callback.hostname, callback_port), timeout=0.3)
            callback_open = True
            probe.close()
        except OSError:
            callback_open = False
        self.assertFalse(callback_open, "OAuth callback listener remained open after completion")

        with self.provider.lock:
            provider_observations = json.loads(json.dumps(self.provider.observations))
        self.assertTrue(provider_observations["metadata"] > 0, "provider metadata was not requested")
        self.assertTrue(provider_observations["tokenChecks"] and
                        all(provider_observations["tokenChecks"][0].values()),
                        "provider rejected OAuth token exchange or PKCE verifier")
        authorized_methods = [entry.get("method") for entry in provider_observations["mcp"]
                              if entry.get("authorized")]
        self.assertTrue(any(entry.get("method") == "initialize" and entry.get("challenge401")
                            for entry in provider_observations["mcp"]),
                        "provider did not challenge the unauthenticated initialize request")
        self.assertIn("initialize", authorized_methods)
        self.assertIn("notifications/initialized", authorized_methods)
        self.assertIn("tools/list", authorized_methods)
        get_probes = [entry for entry in provider_observations["mcp"] if entry.get("method") == "GET"]
        self.assertTrue(all(entry.get("status") == 405 for entry in get_probes),
                        "optional MCP GET probe did not return 405")
        self.assertTrue(all(entry.get("sessionMatches") for entry in provider_observations["mcp"]
                            if entry.get("authorized") and entry.get("method") != "initialize"),
                        "client did not reuse the MCP session ID after initialize")
        self.assertFalse(any(value in json.dumps(provider_observations).encode()
                             for value in (AUTHORIZATION_CODE.encode(), self.provider.access_token.encode())),
                         "safe provider journal contained an OAuth secret")

        self.close_product()
        with self.provider.lock:
            deletes = list(self.provider.observations["deleteAuthorized"])
        self.assertTrue(deletes and all(item.get("authorized") and item.get("sessionMatches")
                                        for item in deletes),
                        "provider did not receive an authenticated session DELETE")
        self.check_safe_outputs()

        self.check_project_self_grant_does_not_authorize()
        self.check_integration_connect_policy_deny(integration_id, method_id)
        self.check_safe_outputs()

    def check_project_self_grant_does_not_authorize(self):
        before = self.provider_counts()
        self.start_product(profile_name="self-grant", policy_allow=[], project_config={
            "sandbox": {"enabled": True, "network": {"mcp": {"allow": ["echo"]}}},
        })
        query = self.location_query()
        status, mcp_response = self.api_request("GET", "/api/mcp?" + query)
        self.assertEqual(status, 200, "self-grant MCP list request failed")
        mcp_entries = self.integration_data(mcp_response)
        connected_echo = [entry for entry in mcp_entries if isinstance(entry, dict)
                          and entry.get("name") == "echo"
                          and entry.get("status", {}).get("status") == "connected"]
        self.assertEqual(connected_echo, [], "project self-grant authorized the denied MCP provider")
        status, integration_response = self.api_request("GET", "/api/integration?" + query)
        self.assertEqual(status, 200, "self-grant integration list request failed")
        records = self.integration_data(integration_response)
        available_oauth_echo = [record for record in records if isinstance(record, dict)
                                and record.get("name") == "echo"
                                and record.get("metadata", {}).get("source") == "mcp"
                                and any(isinstance(method, dict)
                                        and method.get("type") == "oauth"
                                        for method in record.get("methods", []))]
        self.assertEqual(available_oauth_echo, [],
                         "project self-grant exposed an available MCP OAuth integration")
        self.close_product()
        self.assertEqual(self.provider_counts(), before,
                         "project self-grant triggered MCP or OAuth network requests before product exit")

    def check_integration_connect_policy_deny(self, integration_id, method_id):
        self.start_product(profile_name="integration-deny", policy_allow=["echo"], project_config={},
                           config_content=json.dumps({"policies": [{
                               "action": "integration.connect", "resource": integration_id, "effect": "deny",
                           }]}, separators=(",", ":")))
        query = self.location_query()
        path = "/api/integration/" + urllib.parse.quote(integration_id, safe="") + "?" + query
        status, record_response = self.api_request("GET", path)
        self.assertEqual(status, 200, "public integration get failed in deny profile")
        record = self.integration_data(record_response)
        self.assertTrue(isinstance(record, dict), "public integration get data is not an object")
        methods = [method for method in record.get("methods", []) if isinstance(method, dict)]
        discovered = [method for method in methods if method.get("id") == method_id]
        self.assertEqual(len(discovered), 1, "discovered OAuth method was not available by ID")
        status, _ = self.api_request("GET", "/api/mcp?" + query)
        self.assertEqual(status, 200, "pre-denial public MCP list failed")
        before_connect = self.provider_counts()
        status, denied = self.api_request(
            "POST", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "/connect/oauth?" + query,
            {"methodID": method_id, "label": "MCP auth fixture"},
        )
        self.assertEqual(status, 400, "integration.connect policy did not reject OAuth start")
        self.assertTrue(self.has_kind(denied, "integration_policy"),
                        "integration.connect denial did not report its public error kind")
        self.assertFalse(self.has_key(denied, "attemptID"),
                         "denied OAuth start created a public attempt")
        after_connect = self.provider_counts()
        self.assertEqual(after_connect["authorization"], before_connect["authorization"],
                         "denied OAuth start made an authorization request")
        self.assertEqual(after_connect["token"], before_connect["token"],
                         "denied OAuth start made a token request")
        status, refreshed_response = self.api_request("GET", path)
        self.assertEqual(status, 200, "public integration get failed after denied start")
        refreshed = self.integration_data(refreshed_response)
        self.assertFalse(self.has_integration_connection(refreshed),
                         "denied OAuth start created a credential connection")
        self.close_product()
        after_exit = self.provider_counts()
        self.assertEqual(after_exit["authorization"], before_connect["authorization"],
                         "denied connect triggered a delayed authorization request")
        self.assertEqual(after_exit["token"], before_connect["token"],
                         "denied connect triggered a delayed token request")

    def has_kind(self, value, expected):
        if isinstance(value, dict):
            if value.get("kind") == expected:
                return True
            return any(self.has_kind(child, expected) for child in value.values())
        if isinstance(value, list):
            return any(self.has_kind(child, expected) for child in value)
        return False

    @staticmethod
    def parse_timestamp(value):
        if isinstance(value, (int, float)):
            return float(value)
        if not isinstance(value, str):
            return None
        try:
            return float(value)
        except ValueError:
            try:
                return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
            except ValueError:
                return None


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, _request, _response, _code, _message, _headers, _newurl):
        return None


if __name__ == "__main__":
    unittest.main()
